import { expect, test } from "@playwright/test";

function typography(locator) {
  return locator.evaluate(element => {
    const style = getComputedStyle(element);
    return [style.fontFamily, style.fontSize, style.fontWeight, style.lineHeight];
  });
}

test("toolbar labels use the same medium-weight typography and fit their controls", async ({ page }, testInfo) => {
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/map/?q=Adaptive%20Aerospace%20Group");
    const reset = page.getByRole("button", { name: "Reset map view", exact: true });
    await expect(reset).toHaveCSS("font-weight", "500");
    const style = await typography(reset);
    const tools = page.locator(".map-tools > .button:visible, .map-tool-details > summary");
    for (const tool of await tools.all()) {
      expect(await typography(tool)).toEqual(style);
      expect(await tool.evaluate(el => el.scrollWidth <= el.clientWidth
        && el.scrollHeight <= el.clientHeight)).toBe(true);
    }
    await page.locator(".map-toolbar").screenshot({ path: testInfo.outputPath(`toolbar-${width}.png`) });
  }
});

test("form values and labels follow the same typography across site tools", async ({ page }) => {
  await page.goto("/map/");
  const filters = page.locator("#asset-filters");
  const field = await typography(filters.locator('input[name="q"]'));
  const label = await typography(filters.locator(".search-field > span"));
  const widget = filters.locator(".filter-select").first();
  await expect(widget).toHaveClass(/is-enhanced/);
  expect(await typography(widget.locator("select"))).toEqual(field);
  expect(await typography(widget.locator(".filter-select-value"))).toEqual(field);
  const compareFont = async (selector, expected) => {
    const items = await page.locator(selector).all();
    expect(items.length).toBeGreaterThan(0);
    for (const item of items) expect(await typography(item)).toEqual(expected);
  };

  await page.goto("/directory/");
  await compareFont("#directory-filters .search-field > span", label);
  await compareFont('#directory-filters :is(input[type="search"], select)', field);
  await page.goto("/compare/");
  await page.getByRole("button", { name: "Add assets", exact: true }).click();
  await compareFont(".asset-picker-filters label", label);
  await compareFont(".asset-picker-filters :is(input, select)", field);
  for (const path of ["/test-sites/", "/manufacturing/"]) {
    await page.goto(path);
    await compareFont(".test-site-field label", label);
    await compareFont(".test-site-field :is(input, select)", field);
  }
  await page.goto("/login/");
  await compareFont('.account-panel input:is([name="login"], [name="password"])', field);
});

test("navigation, disclosures and quiet actions stay distinct from supporting text", async ({ page }) => {
  const readStyle = (locator) => locator.evaluate(element => {
    const { color, fontFamily, fontSize, fontWeight, lineHeight, textDecorationLine } =
      getComputedStyle(element);
    return { color, fontFamily, fontSize, fontWeight, lineHeight, textDecorationLine };
  });
  const tokens = (locator) => locator.evaluate(element => {
    const computed = getComputedStyle(element);
    const color = (name) => {
      const value = computed.getPropertyValue(name).trim();
      const hex = value.slice(1);
      return `rgb(${[0, 2, 4].map(index => parseInt(hex.slice(index, index + 2), 16)).join(", ")})`;
    };
    return { ink: color("--ink"), muted: color("--ink-muted"), accent: color("--brand-dark") };
  });

  await page.goto("/map/?q=Adaptive%20Aerospace%20Group");
  const { ink, muted, accent } = await tokens(page.locator("body"));
  const result = page.locator(".result-row").first();
  await expect(result.locator("h3")).toHaveCSS("color", ink);
  await expect(result.locator("p")).toHaveCSS("color", muted);
  await expect(result.locator(".row-footer")).toHaveCSS("color", muted);
  await expect(page.locator(".primary-nav a[aria-current=page]"))
    .toHaveCSS("color", page.viewportSize().width > 1100 ? accent : ink);
  const compactAction = await readStyle(page.locator("[data-clear-active-filters]"));
  expect(compactAction).toMatchObject({ color: ink, textDecorationLine: "underline" });
  const exportAction = page.locator("#export-link");
  if (await exportAction.count()) expect(await readStyle(exportAction)).toEqual(compactAction);

  const drawer = page.getByRole("button", { name: "Open filters", exact: true });
  if (await drawer.isVisible()) await drawer.click();
  const mapFilters = page.locator("#asset-filters");
  const filterToggle = mapFilters.locator("summary").filter({ hasText: "Strategic category" });
  await expect(filterToggle).toHaveCSS("color", ink);
  await expect(mapFilters.locator(".search-field > span")).toHaveCSS("color", muted);
  const filterStyle = await readStyle(filterToggle);
  await filterToggle.press("Enter");
  await expect(filterToggle.locator("..")).toHaveAttribute("open", "");
  await expect(filterToggle).toHaveCSS("outline-style", "solid");
  if (await drawer.isVisible() && await drawer.getAttribute("aria-expanded") === "true") {
    await page.keyboard.press("Escape");
  }

  const mapActions = page.locator(".map-actions");
  await mapActions.locator("summary").click();
  const actionStyle = await readStyle(page.locator("#copy-view-link"));
  expect(actionStyle).toMatchObject({ color: ink, textDecorationLine: "underline" });

  await page.goto("/directory/?q=Adaptive%20Aerospace%20Group");
  expect(await readStyle(
    page.locator("#directory-filters summary").filter({ hasText: "Strategic category" }),
  )).toEqual(filterStyle);
  await expect(page.locator(".v2-record-purpose > p").first()).toHaveCSS("color", muted);
  await page.locator(".directory-asset-heading h3 a").first().click();
  await expect(page.locator(".detail-header .lead")).toHaveCSS("color", muted);
  for (const action of await page.locator(".profile-actions .text-link").all()) {
    await expect(action).toBeEnabled();
    expect(await readStyle(action)).toEqual(actionStyle);
  }

  await page.goto("/directory/");
  expect(await readStyle(page.getByRole("link", { name: "Next", exact: true }))).toEqual(compactAction);

  await page.goto("/compare/?asset=adaptive-aerospace-group");
  expect(await readStyle(page.getByRole("link", { name: "Export comparison CSV" }))).toEqual(compactAction);
  await page.getByRole("button", { name: "Add assets", exact: true }).click();
  for (const selector of [".asset-picker-clear", "[data-picker-next]"]) {
    expect(await readStyle(page.locator(selector))).toEqual(compactAction);
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth))
    .toBeLessThanOrEqual(page.viewportSize().width);
});

test("map and list share one clear selection, including keyboard selection", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/map/?q=Hampton");
  const row = page.locator(".result-row").filter({ hasText: "Adaptive Aerospace Group" });
  const selectAsset = row.getByRole("button", { name: "Adaptive Aerospace Group", exact: true });
  await row.click();
  const id = await row.getAttribute("data-asset-id");
  const marker = page.locator(`.asset-marker-shell[data-asset-id="${id}"]`);
  await expect(marker).toHaveClass(/is-selected/);
  await expect(marker).toHaveAttribute("aria-pressed", "true");
  await expect(selectAsset).toHaveAttribute("aria-pressed", "true");
  await expect(row.getByRole("button", { name: "Add to comparison", exact: true }))
    .toHaveAttribute("aria-pressed", "false");
  await expect(page.locator(".result-row.is-selected")).toHaveCount(1);
  await expect(page.locator(".asset-marker-shell.is-selected")).toHaveCount(1);
  await page.locator(".leaflet-popup-close-button").click();
  await marker.focus();
  await marker.press("Enter");
  await expect(page.locator(".leaflet-popup-content")).toContainText("Adaptive Aerospace Group");
  await expect(row).toHaveClass(/is-selected/);
  await page.locator(".map-layers summary").click();
  await page.locator("#precision-layer-toggle").check();
  await expect(marker).toHaveClass(/is-selected/);
  await page.locator(".map-layers summary").click();
  const next = page.locator(".result-row").filter({ hasText: "Advanced Aircraft Company" });
  await next.click();
  await expect(selectAsset).toHaveAttribute("aria-pressed", "false");
  await expect(next.getByRole("button", { name: "Advanced Aircraft Company", exact: true }))
    .toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".asset-marker-shell.is-selected")).toHaveCount(1);
  const regional = page.locator(".result-row").filter({ hasText: "AUVSI Hampton Roads Chapter" });
  const selectRegional = regional.getByRole("button", { name: "AUVSI Hampton Roads Chapter", exact: true });
  await selectRegional.press("Enter");
  await expect(selectRegional).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".asset-marker-shell.is-selected")).toHaveCount(0);
  await expect(page.locator(".leaflet-popup")).toHaveCount(0);
});

test("a failed grey provider falls back to Street and keeps the picker synchronized", async ({ page }) => {
  let failedRequests = 0;
  await page.route("**/*basemaps.cartocdn.com/**", route => {
    failedRequests += 1;
    return route.abort();
  });
  await page.goto("/map/?map_basemap=light");
  await expect.poll(() => failedRequests).toBeGreaterThanOrEqual(3);
  await expect(page.locator("[data-map-app]")).toHaveAttribute("aria-busy", "false");
  await expect(page.locator("[data-map-app]")).toHaveAttribute("data-basemap", "street");
  await expect(page.locator('input[name="map-basemap"][value="street"]')).toBeChecked();
  await expect(page.locator(".leaflet-control-attribution")).toContainText("OpenStreetMap");
  await expect(page.locator(".result-row").first()).toBeVisible();
});

test("restrained directory styles retain borders, readable text and responsive controls", async ({ page }, testInfo) => {
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/directory/");
    const rows = page.locator(".directory-row");
    await expect(rows.first().locator("h3")).toHaveCSS("font-size", width <= 650 ? "15px" : "16px");
    await expect(page.locator(".directory-list")).toHaveCSS("border-left-width", "2px");
    await expect(rows.first()).toHaveCSS("border-bottom-width", "2px");
    await expect(rows.last()).toHaveCSS("border-bottom-width", "0px");
    const filters = page.locator(".directory-filters");
    await expect(filters).toHaveCSS(width <= 880 ? "border-bottom-width" : "border-right-width", "2px");
    await expect(filters.locator(".project-site-filters")).toHaveCSS("border-top-width", "2px");
    const backgrounds = await rows.evaluateAll(elements => elements.slice(0, 2).map(el => getComputedStyle(el).backgroundColor));
    expect(backgrounds[0]).not.toBe(backgrounds[1]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    const overflows = await page.locator(".directory-filters label, .directory-row h3, .directory-row .type-pill, .directory-heading button")
      .evaluateAll(elements => elements.filter(el => el.getClientRects().length && el.scrollWidth > el.clientWidth + 1).map(el => el.textContent));
    expect(overflows).toEqual([]);
    if ([390, 1440].includes(width)) await page.screenshot({ path: testInfo.outputPath(`directory-${width}.png`), fullPage: true });
  }
});

test("asset profiles use consistent dividers in sections, detail rows, and the footer", async ({ page }, info) => {
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/assets/757-collab/");
    for (const selector of [".detail-header", ".detail-page > .detail-sidebar"]) {
      await expect(page.locator(selector)).toHaveCSS("border-bottom-width", "2px");
    }
    await expect(page.locator(".detail-supporting")).toHaveCSS("border-top-width", "2px");
    await expect(page.locator(".contact-section")).toHaveCSS("border-bottom-width", width <= 650 ? "2px" : "0px");
    const readiness = page.locator(".site-readiness-section");
    await expect(readiness.locator(".test-spec-list > div").first()).toHaveCSS("border-bottom-width", "2px");
    await expect(readiness.locator(".test-spec-list > div").last()).toHaveCSS("border-bottom-width", "2px");
    await expect(page.locator(".site-footer-inner")).toHaveCSS("border-top-width", "2px");
    await expect(page.locator(".footer-meta")).toHaveCSS("border-top-width", "2px");
    await page.locator(".supporting-disclosure summary").click();
    await expect(page.locator(".source-list > div").first()).toHaveCSS("border-bottom-width", "2px");
    await expect(page.locator(".relationship-list > a").first()).toHaveCSS("border-bottom-width", "2px");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await readiness.screenshot({ path: info.outputPath(`readiness-dividers-${width}.png`), scale: "css" });
  }
  await page.goto("/assets/nasa-langley-roam-uas-operations-center/");
  await expect(page.locator(".overview-section + .focus-section")).toHaveCSS("border-top-width", "2px");
});

test("actual facility photos stay confined to their profiles with clear credits", async ({ page }, testInfo) => {
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const slug of ["nasa-flight-dynamics-research-facility", "nasa-langley-roam-uas-operations-center"]) {
      await page.goto(`/assets/${slug}/`);
      const figure = page.locator(".profile-photo");
      await expect(figure).toBeVisible();
      await expect(figure.locator("img")).toHaveJSProperty("complete", true);
      expect(await figure.locator("img").evaluate(el => el.naturalWidth)).toBe(1024);
      await expect(figure).toContainText("NASA");
      await expect(figure.getByRole("link", { name: "Photo source" })).toHaveAttribute("target", "_blank");
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      if (width === 390 || width === 1440) await page.screenshot({ path: testInfo.outputPath(`${slug}-${width}.png`), fullPage: true });
    }
  }
  await page.goto("/directory/");
  await expect(page.locator(".profile-photo")).toHaveCount(0);
});

test("reduced motion disables decorative transitions without disabling selection", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/map/?q=Adaptive%20Aerospace%20Group");
  await page.locator(".result-row").click();
  await expect(page.locator(".asset-marker-shell.is-selected")).toHaveCount(1);
  const seconds = await page.locator(".asset-marker").evaluate(el => parseFloat(getComputedStyle(el, "::before").transitionDuration));
  expect(seconds).toBeLessThan(0.001);
});
