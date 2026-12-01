import { expect, test } from "@playwright/test";

test("a stalled asset request ends with a retry, not a false maintenance notice", async ({ page }) => {
  await page.clock.install();
  await page.addInitScript(() => {
    const fetch = window.fetch.bind(window);
    window.fetch = (url, options) => String(url).includes("/api/assets.geojson")
      ? new Promise((_, reject) => options.signal.addEventListener("abort", () => reject(options.signal.reason)))
      : fetch(url, options);
  });
  await page.goto("/map/");
  await expect(page.locator("#map-status")).toHaveText("Loading public asset listings...");
  await page.clock.fastForward(61_000);
  await expect(page.getByRole("button", { name: "Try again", exact: true })).toBeVisible();
  await expect(page.locator("#map-status")).not.toContainText(/maintenance/i);
  await expect(page.locator("[data-result-count-summary]")).toBeHidden();
});

test("planned maintenance is not reported as zero matches and retry preserves the search", async ({ page }) => {
  const api = "**/api/assets.geojson*";
  await page.route(api, route => route.fulfill({ status: 503, json: { code: "maintenance" } }));
  await page.goto("/map/?q=airport");
  await expect(page.locator("#asset-results-title")).toHaveText(/Assets unavailable/);
  await expect(page.locator("[data-result-count-summary]")).toBeHidden();
  await expect(page.locator("#map-status")).toHaveText(/down for maintenance/i);
  await expect(page.locator("#result-list")).toContainText("Please try again in a few minutes.");
  await page.unroute(api);
  await page.getByRole("button", { name: "Try again", exact: true }).click();
  await expect(page.locator(".result-row").first()).toBeVisible();
  await expect(page.locator("input[name=q]")).toHaveValue("airport");
  await expect(page.locator("[data-result-count-summary]")).toBeVisible();
  await expect(page.locator("#map-status")).toBeHidden();
});

test("an expired map session offers sign-in back to the requested view", async ({ page }) => {
  // Use a real login redirect: browser engines do not all follow synthetic 302s.
  await page.route("**/api/assets.geojson*", route => route.continue({
    url: new URL("/saved-views/", route.request().url()).href,
  }));
  await page.goto("/map/?q=airport");
  const signIn = page.locator("#result-list").getByRole("link", { name: "Sign in" });
  await expect(signIn).toBeVisible();
  expect(new URL(await signIn.getAttribute("href"), page.url()).searchParams.get("next")).toBe("/map/?q=airport");
  await expect(page.locator("#map-status")).toContainText("Sign in again");
});
