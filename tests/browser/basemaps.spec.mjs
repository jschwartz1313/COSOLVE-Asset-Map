import { expect, test } from "@playwright/test";

const radio = (page, value) => page.locator(`input[name="map-basemap"][value="${value}"]`);
const statefulMap = "/map/?q=airport&map_lat=37.2&map_lon=-80.4&map_zoom=9"
  + "&map_layers=assets,state&map_layers_v=5&map_basemap=topo";

test.beforeEach(async ({ page }) => {
  // Provider availability must not change these control and saved-view tests.
  await page.route("**/*basemaps.cartocdn.com/**", route => route.fulfill({
    contentType: "image/png",
    body: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=", "base64"),
  }));
});

async function expectDefault(page) {
  const value = await page.locator("[data-map-app]").getAttribute("data-basemap-default");
  await expect(radio(page, value)).toBeChecked();
}

test("grey remains the default after browser history restores an older link", async ({ page }) => {
  await page.route(/\/map\/(?:\?.*)?$/, async route => {
    const response = await route.fetch();
    const body = (await response.text()).replace(/data-basemap-default="[^"]*"/, 'data-basemap-default="light"');
    await route.fulfill({ response, body });
  });
  await page.goto("/map/?map_lat=37&map_lon=-77&map_zoom=8");
  await expect(page.locator("[data-map-app]")).toHaveAttribute("aria-busy", "false");
  await expect(radio(page, "light")).toBeChecked();
  await page.evaluate(() => {
    history.pushState(null, "", "?map_basemap=street");
    dispatchEvent(new PopStateEvent("popstate"));
  });
  await expect(radio(page, "street")).toBeChecked();
  await page.goBack();
  await expect(radio(page, "light")).toBeChecked();
  await expect(page.locator("[data-map-app]")).toHaveAttribute("data-basemap", "light");
});

test("four thumbnail basemaps are available directly on the map", async ({ page }) => {
  await page.goto("/map/");
  await expect(page.locator(".result-row").first()).toBeVisible();
  const total = await page.locator("#result-count").textContent();
  const picker = page.getByRole("group", { name: "Basemap", exact: true });
  await expect(picker).toBeVisible();
  await expect(picker.getByRole("radio")).toHaveCount(4);
  await expect(page.locator(".map-layers input[name='map-basemap']")).toHaveCount(0);
  await expectDefault(page);

  for (const [value, provider, attribution] of [
    ["light", "basemaps.cartocdn.com", "CARTO"],
    ["topo", "USGSTopo", "USGS The National Map"],
    ["imagery", "USGSImageryOnly", "Orthoimagery"],
    ["street", "tile.openstreetmap.org", "OpenStreetMap"],
  ]) {
    await radio(page, value).check();
    await expect(page.locator("[data-map-app]")).toHaveAttribute("data-basemap", value);
    await expect(page.locator(".leaflet-tile-pane img").first()).toHaveAttribute("src", new RegExp(provider));
    await expect(page.locator(".leaflet-control-attribution")).toContainText(attribution);
    await expect(page.locator("#result-count")).toHaveText(total);
  }
});

test("topographic shared views preserve position, filters, and overlays", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto(statefulMap);
  await expect(page.locator(".result-row").first()).toBeVisible();
  await expect(radio(page, "topo")).toBeChecked();
  await expect(page.locator("[data-map-app]")).toHaveAttribute("data-basemap", "topo");
  await page.locator(".map-actions summary").click();
  await page.locator("#copy-view-link").click();
  await expect(page.locator("#copy-view-link")).toHaveText("Link copied");
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  const params = new URL(copied).searchParams;
  expect(params.get("map_basemap")).toBe("topo");
  expect(params.get("q")).toBe("airport");
  expect(params.get("map_layers")).toBe("assets,state");
  expect(Number(params.get("map_lat"))).toBeCloseTo(37.2, 1);
  expect(Number(params.get("map_lon"))).toBeCloseTo(-80.4, 1);
  expect(params.get("map_zoom")).toBe("9");
  await page.goto(copied);
  await expect(radio(page, "topo")).toBeChecked();
  await expect(page.locator('input[name="q"]')).toHaveValue("airport");
});

test("native radio keys switch basemaps and the chooser is omitted from print", async ({ page }) => {
  await page.goto("/map/");
  await radio(page, "street").focus();
  await radio(page, "street").press("ArrowDown");
  await expect(radio(page, "light")).toBeChecked();
  await radio(page, "light").press("ArrowDown");
  await expect(radio(page, "topo")).toBeChecked();
  await expect(page.locator("[data-map-app]")).toHaveAttribute("data-basemap", "topo");
  await page.emulateMedia({ media: "print" });
  await expect(page.locator(".basemap-picker")).toBeHidden();
});

test("the picker yields to asset popups and returns when they close", async ({ page }) => {
  await page.goto("/map/?q=Adaptive%20Aerospace%20Group");
  await page.locator(".asset-marker-shell").click();
  await expect(page.locator(".leaflet-popup")).toBeVisible();
  await expect(page.locator(".basemap-picker")).toBeHidden();
  await page.locator(".leaflet-popup-close-button").click();
  await expect(page.locator(".basemap-picker")).toBeVisible();
  await expectDefault(page);
});

test("thumbnail controls match the zoom buttons and leave other controls clear", async ({ page }, testInfo) => {
  await page.goto("/map/");
  await radio(page, "topo").check();
  await expect(page.locator("#map .leaflet-tile-pane")).toHaveCSS("filter", "none");
  const layout = await page.evaluate(() => {
    const box = (selector) => document.querySelector(selector).getBoundingClientRect();
    const stage = box(".map-stage");
    const picker = box(".basemap-picker");
    const zoom = box(".leaflet-control-zoom");
    const zoomButtons = [box(".leaflet-control-zoom-in"), box(".leaflet-control-zoom-out")];
    const sources = box(".map-source-disclosure");
    const tiles = [...document.querySelectorAll(".basemap-picker label")]
      .map(el => el.getBoundingClientRect());
    const overlaps = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
    return {
      inside: picker.left >= stage.left && picker.right <= stage.right && picker.top >= stage.top && picker.bottom <= stage.bottom,
      zoomOverlap: overlaps(picker, zoom), sourcesOverlap: overlaps(picker, sources),
      sizeMatches: tiles.every(tile => zoomButtons.every(button => tile.width === button.width && tile.height === button.height)),
      aligned: picker.right === zoomButtons[0].right,
      labelsFit: [...document.querySelectorAll(".basemap-picker span")]
        .every(el => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight),
    };
  });
  expect(layout).toEqual({inside:true, zoomOverlap:false, sourcesOverlap:false, sizeMatches:true, aligned:true, labelsFit:true});
  await page.screenshot({path:testInfo.outputPath("basemaps-light.png"), animations:"disabled"});
});

test("short landscape maps use a compact two-by-two picker", async ({ page }, testInfo) => {
  await page.setViewportSize({width:844, height:390});
  await page.goto("/map/");
  const picker = page.locator(".basemap-picker");
  await expect(page.locator(".leaflet-control-zoom-in")).toBeVisible();
  const zoom = await page.locator(".leaflet-control-zoom-in").boundingBox();
  const tiles = await picker.locator("label").evaluateAll(labels => labels.map(el => {
    const { x, y, width, height } = el.getBoundingClientRect();
    return { x, y, width, height };
  }));
  expect(tiles[0].y).toBe(tiles[1].y);
  expect(tiles[2].y).toBe(tiles[3].y);
  expect(tiles[0].x).toBe(tiles[2].x);
  expect(tiles[1].x).toBeGreaterThan(tiles[0].x);
  expect(tiles[2].y).toBeGreaterThan(tiles[0].y);
  expect(tiles.every(tile => tile.width === zoom.width && tile.height === zoom.height)).toBe(true);
  const withinMap = await picker.evaluate(el => {
    const picker = el.getBoundingClientRect();
    const map = document.querySelector(".map-stage").getBoundingClientRect();
    return picker.top >= map.top && picker.bottom <= map.bottom;
  });
  expect(withinMap).toBe(true);
  await page.screenshot({path:testInfo.outputPath("basemaps-landscape.png"), animations:"disabled"});
});

test("expanded legends leave all basemap choices accessible on small screens", async ({ page }) => {
  for (const viewport of [{width:390,height:844}, {width:844,height:390}]) {
    await page.setViewportSize(viewport);
    await page.goto("/map/");
    await expect(page.locator("[data-map-app]")).toHaveAttribute("aria-busy", "false");
    await expect(page.locator(".map-legend")).toHaveAttribute("open", "");
    const clear = await page.locator(".basemap-picker label").evaluateAll(labels => labels.every(label => {
      const rect = label.getBoundingClientRect();
      return label.contains(document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2));
    }));
    expect(clear).toBe(true);
    const overlap = await page.evaluate(() => {
      const picker = document.querySelector(".basemap-picker").getBoundingClientRect();
      const legend = document.querySelector(".map-legend").getBoundingClientRect();
      return picker.left < legend.right && picker.right > legend.left && picker.top < legend.bottom && picker.bottom > legend.top;
    });
    expect(overlap).toBe(false);
    await radio(page, "topo").check();
    await expect(page.locator("[data-map-app]")).toHaveAttribute("data-basemap", "topo");
  }
});
