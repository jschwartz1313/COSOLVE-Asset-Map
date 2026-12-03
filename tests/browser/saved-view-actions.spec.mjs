import { expect, test } from "@playwright/test";

test("saved view controls align and can copy, open, and delete the view", async ({ context, page }, info) => {
  test.skip(!process.env.COSOLVE_MULTISTATE_QA_USERNAME || !process.env.COSOLVE_MULTISTATE_QA_PASSWORD,
    "Requires an isolated signed-in account.");
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/login/");
  await page.locator('input[name="login"]').fill(process.env.COSOLVE_MULTISTATE_QA_USERNAME);
  await page.locator('input[name="password"]').fill(process.env.COSOLVE_MULTISTATE_QA_PASSWORD);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.waitForURL(/\/map\/$/);
  await page.goto("/about/");
  await page.getByRole("link", { name: "Screen manufacturing facilities" }).click();
  await expect(page.locator("[data-map-app]")).toHaveAttribute("aria-busy", "false");
  await page.getByText("Save / export", { exact: true }).click();
  await page.getByRole("link", { name: "Save to my views" }).click();
  const name = `Manufacturing map ${info.project.name}`;
  await page.getByRole("textbox", { name: "Name", exact: true }).fill(name);
  await page.getByRole("button", { name: "Save view", exact: true }).click();
  const row = page.locator(".saved-view-row").filter({ has: page.getByRole("heading", { name, exact: true }) });
  await expect(row).toBeVisible();

  for (const width of [320, 390, 820, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    const boxes = await row.locator(".saved-view-actions .button").evaluateAll(actions => actions.map(action => {
      const { y, height } = action.getBoundingClientRect();
      return { y, height };
    }));
    expect(boxes).toHaveLength(3);
    expect(boxes.every(({ y, height }) => y === boxes[0].y && height === boxes[0].height)).toBe(true);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  await page.setViewportSize({ width: info.project.name.startsWith("mobile") ? 320 : 1440, height: 900 });
  await row.screenshot({ path: info.outputPath("aligned-saved-view.png"), animations: "disabled", scale: "css" });

  const copy = row.getByRole("button", { name: "Copy link", exact: true });
  const shareUrl = await row.getByRole("textbox", { name: `Link for ${name}` }).inputValue();
  await copy.click();
  await expect(row.getByRole("button", { name: "Copied", exact: true })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(shareUrl);
  await row.getByRole("link", { name: "Open map", exact: true }).click();
  await expect(page).toHaveURL(/\/map\/\?purpose=manufacturing(?:&|$)/);
  await page.goto("/saved-views/");
  await row.getByRole("button", { name: "Delete", exact: true }).click();
  await expect(row).toHaveCount(0);
});
