import { expect, test } from "@playwright/test";

test("the result breakdown counts and filters only the selected area", async ({ page }, info) => {
  const params = new URLSearchParams({ map_analysis: "rectangle|36.6,-77.1,37.3,-75.8" });
  await page.goto(`/map/?${params}`);
  await expect(page.locator("[data-map-app]")).toHaveAttribute("aria-busy", "false");
  const breakdown = page.locator("[data-result-breakdown]");
  const summary = breakdown.getByText("Result breakdown", { exact: true });
  await expect(breakdown).not.toHaveAttribute("open");
  await summary.click();
  const count = page.locator("#result-count");
  const areaTotal = Number(await count.innerText());
  const counts = await breakdown.locator("button strong").allTextContents();
  expect(counts.reduce((total, n) => total + Number(n.replaceAll(",", "")), 0)).toBe(areaTotal);
  const infrastructure = breakdown.getByRole("button", { name: /^Infrastructure / });
  const infrastructureCount = Number((await infrastructure.locator("strong").innerText()).replaceAll(",", ""));
  expect(infrastructureCount).toBeLessThan(areaTotal);
  await infrastructure.click();
  await expect(page).toHaveURL(/record_type=infrastructure.*map_analysis=/);
  await expect(count).toHaveText(String(infrastructureCount));
  await expect(infrastructure).toHaveAttribute("aria-pressed", "true");
  await expect(breakdown.locator("summary")).toBeFocused();
  await infrastructure.click();
  await expect(page).not.toHaveURL(/record_type=/);
  await expect(page).toHaveURL(/map_analysis=/);
  await expect(count).toHaveText(String(areaTotal));
  await page.locator(".results-panel").screenshot({ path: info.outputPath("result-breakdown.png") });
});

test("result links open profiles for mapped and regional assets", async ({ page }) => {
  for (const [name, slug] of [
    ["Accomack County Airport", "accomack-county"],
    ["757 Collab", "757-collab"],
    ["Wing Christiansburg Drone Delivery Program", "wing-christiansburg-drone-delivery-program"],
  ]) {
    await page.goto(`/map/?${new URLSearchParams({ q: name })}`);
    const entry = page.locator(".result-entry").filter({ has: page.getByRole("heading", { name, exact: true }) });
    const link = entry.getByRole("link", { name: `View asset: ${name}` });
    await expect(link).toHaveAttribute("href", `/assets/${slug}/`);
    if (slug === "757-collab") await expect(entry).toContainText("Site or campus");
    if (slug === "wing-christiansburg-drone-delivery-program") {
      await expect(entry).toContainText("Regional; no single site");
    }
    const badge = await entry.locator(".type-pill").boundingBox();
    const action = await link.boundingBox();
    expect(action.x).toBeGreaterThanOrEqual(badge.x + badge.width);
    expect(action.y).toBeCloseTo(badge.y, 0);
    expect(action.height).toBeCloseTo(badge.height, 0);
    await link.focus();
    await link.press("Enter");
    await expect(page).toHaveURL(new RegExp(`/assets/${slug}/$`));
    await expect(page.getByRole("heading", { name, exact: true, level: 1 })).toBeVisible();
    await page.goBack();
    await expect(page).toHaveURL(/\/map\/\?q=/);
    await expect(link).toBeVisible();
  }
});

test("map and directory filters put search first and advanced fields below Region", async ({ page }) => {
  for (const path of ["/map/", "/directory/"]) {
    await page.goto(path);
    const open = page.getByRole("button", { name: "Open filters", exact: true });
    if (await open.isVisible()) await open.click();
    const firstFields = await page.locator(".search-field, label:has(> span > select[name=purpose]), label:has(> span > select[name=region]), label:has(> span > select[name=locality]), .asset-type-filter, .project-site-filters, .portfolio-filter")
      .evaluateAll(fields => fields.map(field => field.firstElementChild.nodeName === "INPUT"
        ? field.querySelector("span").textContent.trim() : field.firstElementChild.textContent.trim()));
    expect(firstFields).toEqual(["Search", "Find", "Region", "Locality", "VIPC portfolio listings", "More filters", "Project and site details"]);
    await expect(page.locator(".asset-type-filter")).toHaveJSProperty("open", false);
    await expect(page.locator('select[name="record_type"]')).toBeHidden();
    const color = await page.locator("label:has(select[name=purpose]) > .filter-select")
      .evaluate(field => getComputedStyle(field).backgroundColor);
    await expect(page.getByRole("searchbox", { name: "Search", exact: true })).toHaveCSS("background-color", color);
    const portfolioText = page.locator(".portfolio-filter > span");
    const divider = await page.locator(".project-site-filters").evaluate(field => getComputedStyle(field).borderTop);
    expect(divider).toMatch(path === "/directory/" ? /^2px solid / : /^1px solid /);
    await expect(page.locator(".portfolio-filter")).toHaveCSS("border-top", divider);
    expect(await portfolioText.evaluate(label => label.offsetHeight <= parseFloat(getComputedStyle(label).lineHeight) + 1)).toBe(true);
  }
});
