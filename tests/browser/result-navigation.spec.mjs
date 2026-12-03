import { expect, test } from "@playwright/test";

test("returning to map results restores the area, filters, basemap, zoom and result position", async ({ page }, info) => {
  const params = new URLSearchParams({
    record_type: "infrastructure", map_lat: "37.5", map_lon: "-79", map_zoom: "7",
    map_basemap: "topo", map_layers: "assets,state,counties", map_layers_v: "5",
    map_analysis: "polygon|36.5,-83.7;39.6,-83.7;39.6,-75.1;36.5,-75.1",
  });
  await page.goto(`/map/?${params}`);
  await expect(page.locator("[data-map-app]")).toHaveAttribute("aria-busy", "false");
  await page.getByRole("button", { name: "Zoom in" }).click();
  await expect(page.locator("#analysis-status")).toHaveText(/^\d+ assets selected$/);
  const total = await page.locator("#result-count").textContent();
  await page.locator(".results-more").first().click();
  const profile = page.locator(".result-profile-link").nth(55);
  const href = await profile.getAttribute("href");
  await profile.scrollIntoViewIfNeeded();
  const readScroll = () => page.evaluate(() => [document.querySelector(".results-scroll").scrollTop, window.scrollY]);
  const before = await readScroll();
  expect(before[0] + before[1]).toBeGreaterThan(0);
  await profile.click();
  await expect(page.locator("[data-results-return]")).toHaveText("Back to results");
  await page.getByRole("link", { name: "Back to results" }).click();
  const restored = page.locator(`.result-profile-link[href="${href}"]`);
  await expect(restored).toBeFocused();
  await expect(restored).toBeInViewport();
  await expect(page.locator("#result-count")).toHaveText(total);
  await expect(page.locator("#analysis-status")).toHaveText(`${total} assets selected`);
  await expect(page.locator("input[name=map-basemap][value=topo]")).toBeChecked();
  await expect(page.locator("#county-layer-toggle")).toBeChecked();
  const [panelScroll, pageScroll] = await readScroll();
  expect(Math.abs(panelScroll - before[0])).toBeLessThan(24);
  expect(Math.abs(pageScroll - before[1])).toBeLessThan(24);
  await page.screenshot({ path: info.outputPath("restored-map-results.png"), scale: "css" });

  await restored.press("Enter");
  await page.goBack();
  await expect(restored).toBeFocused();
  const state = await page.evaluate(() => history.state.resultOrigin.mapQuery);
  const saved = new URLSearchParams(state);
  expect(saved.get("map_zoom")).toBe("8");
  expect(saved.get("record_type")).toBe("infrastructure");
  expect(saved.get("map_analysis")).toMatch(/^polygon\|/);
});

test("directory return restores the same query and result, and a direct profile still links to the directory", async ({ page }) => {
  const path = "/directory/?q=airport&sort=name&page=2";
  await page.goto(path);
  const profile = page.locator(".directory-list h3 [data-results-profile]").nth(3);
  const href = await profile.getAttribute("href");
  await profile.click();
  await page.getByRole("link", { name: "Back to results" }).click();
  await expect(page).toHaveURL(path);
  await expect(page.locator(`.directory-list h3 a[href="${href}"]`)).toBeFocused();
  await page.goto(href);
  await expect(page.locator("[data-results-return]")).toHaveText("Directory");
});

test("only the selected map result has a compare action and it feeds the existing shortlist", async ({ page }, info) => {
  await page.goto("/map/?q=757%20Collab");
  const selected = page.getByRole("button", { name: "757 Collab", exact: true });
  await expect(page.locator(".map-result-compare")).toHaveCount(0);
  await selected.click();
  const action = page.getByRole("button", { name: "Add to comparison", exact: true });
  await expect(action).toBeVisible();
  await action.click();
  await expect(page.getByRole("button", { name: "Remove from comparison", exact: true })).toHaveAttribute("aria-pressed", "true");
  const open = page.getByRole("link", { name: "Compare 1 selected asset" });
  await expect(open).toHaveAttribute("href", "/compare/?asset=757-collab");
  await page.locator(".results-panel").screenshot({ path: info.outputPath("map-result-comparison.png"), scale: "css" });
  await open.click();
  await expect(page).toHaveURL(/\/compare\/\?asset=757-collab/);
  await expect(page.getByRole("columnheader", { name: "757 Collab" })).toBeVisible();
});

test("About starting views open scoped, filtered maps", async ({ page }) => {
  for (const [label, purpose] of [
    ["Find test sites and operating environments", "testing"],
    ["Screen manufacturing facilities", "manufacturing"],
    ["Find workforce and training resources", "workforce"],
  ]) {
    await page.goto("/about/");
    await page.getByRole("link", { name: label }).click();
    await expect(page).toHaveURL(`/map/?purpose=${purpose}`);
    await expect(page.locator("[data-map-app]")).toHaveAttribute("aria-busy", "false");
    await expect(page.locator("select[name=purpose]")).toHaveValue(purpose);
    expect(Number(await page.locator("#result-count").textContent())).toBeGreaterThan(0);
  }
});
