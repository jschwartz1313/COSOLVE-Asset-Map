import { expect, test } from "@playwright/test";

test("Wrap development status is visible in search and the asset profile", async ({ page }) => {
  const path = "/assets/wrap-technologies-norton-manufacturing-headquarters/";
  await page.goto("/directory/?q=Wrap%20Technologies%20Norton");
  const row = page.locator(".directory-row").filter({ has: page.locator(`a[href="${path}"]`) });
  await expect(row).toContainText("Counter-drone program in development");
  await page.goto(path);
  await expect(page.locator(".overview-section")).toContainText("In development:");
  await expect(page.locator(".overview-section")).toContainText("Norton is an operating");
  await expect(page.locator(".overview-section")).toContainText("do not confirm an active drone production line");
});

test("the historical lab is searchable under Virginia Tech without a separate listing", async ({ page }) => {
  const old = "/assets/virginia-tech-autonomous-systems-and-control-laboratory/";
  const parent = "/assets/virginia-tech/";
  await page.goto(old);
  await expect(page).toHaveURL(parent);
  await expect(page.locator(".overview-section")).toContainText("Historical research: Virginia Tech's Autonomous Systems and Control Laboratory");
  await page.goto("/directory/?q=Virginia%20Tech%20Autonomous%20Systems%20and%20Control%20Laboratory");
  await expect(page.locator(`.directory-row a[href="${parent}"]`).first()).toBeVisible();
  await expect(page.locator(`.directory-row a[href="${old}"]`)).toHaveCount(0);
});
