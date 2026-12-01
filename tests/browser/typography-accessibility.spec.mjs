import { expect, test } from "@playwright/test";
import { switchBeta } from "./helpers/beta.mjs";

async function expectPageFits(page) {
  expect(await page.evaluate(() =>
    document.documentElement.scrollWidth - document.documentElement.clientWidth
  )).toBeLessThanOrEqual(1);
}

test("password recovery is reachable by keyboard and has a full click target", async ({ page }) => {
  await page.goto("/login/");
  const signIn = page.getByRole("button", { name: "Sign in", exact: true });
  const recovery = page.getByRole("link", { name: "Forgot your password?" });
  await signIn.focus();
  // An optional organization sign-in link may precede recovery.
  await page.keyboard.press("Tab");
  if (await page.getByRole("link", { name: "Sign in with your organization" }).isVisible()) {
    await page.keyboard.press("Tab");
  }
  await expect(recovery).toBeFocused();
  await expect(recovery).toHaveCSS("outline-style", "solid");
  expect((await recovery.boundingBox()).height).toBeGreaterThanOrEqual(24);
  await recovery.click({ position: { x: 1, y: 1 } });
  await expect(page).toHaveURL(/\/password\/reset\/$/);
});

test("feedback controls keep help and validation messages separate from their names", async ({ page }) => {
  await page.goto("/suggest-update/");
  const email = page.getByRole("textbox", { name: "Email address", exact: true });
  await expect(email).toHaveAccessibleDescription("Used only to follow up about this submission.");
  await expect(page.getByRole("textbox", { name: "Supporting source URL", exact: true }))
    .toHaveAccessibleDescription(/public source/);
  // Exercise server-side validation with an empty form; never create a submission.
  await page.locator(".update-form").evaluate(form => form.noValidate = true);
  await page.getByRole("button", { name: "Submit for review" }).click();
  await expect(email).toHaveAttribute("aria-invalid", "true");
  await expect(email).toHaveAccessibleDescription(/follow up.*This field is required/);
  await expectPageFits(page);
});

test("picker paging keeps keyboard focus inside the dialog", async ({ page }) => {
  await page.goto("/compare/");
  const opener = page.getByRole("button", { name: "Add assets", exact: true });
  await opener.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Add assets" });
  const next = dialog.getByRole("button", { name: "Next page" });
  await expect(next).toBeEnabled();
  await next.press("Enter");
  await expect(dialog.locator("[data-picker-page]")).toContainText("Page 2 of");
  await expect(dialog.getByRole("status")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(dialog.getByRole("checkbox").first()).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(opener).toBeFocused();
});

for (const beta of [false, true]) {
  test(`${beta ? "Beta" : "Default"} directory and profile actions have usable hit targets`, async ({ page, baseURL }) => {
    if (beta) {
      test.skip(!["localhost", "127.0.0.1"].includes(new URL(baseURL).hostname)
        || !process.env.COSOLVE_MULTISTATE_QA_USERNAME || !process.env.COSOLVE_MULTISTATE_QA_PASSWORD,
      "Requires a local preview account.");
      await page.goto("/login/?next=/directory/");
      await page.locator("input[name=login]").fill(process.env.COSOLVE_MULTISTATE_QA_USERNAME);
      await page.locator("input[name=password]").fill(process.env.COSOLVE_MULTISTATE_QA_PASSWORD);
      await page.getByRole("button", { name: "Sign in", exact: true }).click();
      await switchBeta(page);
      await expect(page.locator("body")).toHaveClass(/is-v3/);
    } else {
      await page.goto("/directory/");
    }
    const row = page.locator("article:has(.directory-compare-control)").first();
    const target = row.locator(".directory-compare-control");
    const box = await target.boundingBox();
    expect(box.width).toBeGreaterThanOrEqual(24);
    expect(box.height).toBeGreaterThanOrEqual(24);
    await target.click({ position: { x: 1, y: 1 } });
    await expect(row.getByRole("checkbox")).toBeChecked();
    await expectPageFits(page);
    await row.getByRole("heading").getByRole("link").click();
    const actions = page.locator(".profile-actions");
    await expect(actions.locator("a,button")).toHaveCount(3);
    const type = await actions.locator("a,button").evaluateAll(elements => elements.map(el => {
      const { fontFamily, fontSize, lineHeight } = getComputedStyle(el);
      return [fontFamily, fontSize, lineHeight].join(" / ");
    }));
    expect(new Set(type).size).toBe(1);
    for (const action of await actions.locator("a,button").all()) {
      expect((await action.boundingBox()).height).toBeGreaterThanOrEqual(24);
    }
    const toggle = actions.getByRole("button");
    await expect(toggle).toHaveAttribute("aria-pressed", "true");
    await toggle.press("Space");
    await expect(toggle).toHaveAttribute("aria-pressed", "false");
    await expect(toggle).toBeFocused();
    await expectPageFits(page);
  });
}
