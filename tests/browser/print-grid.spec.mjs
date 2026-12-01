import { expect, test } from "@playwright/test";
import { printMapFixture, printTile } from "./helpers/print-map.mjs";

async function openPrint(page, zoom, provider = "street") {
  await printMapFixture(page);
  await page.route("**/MapServer/tile/**", (route) => route.fulfill(printTile));
  await page.goto(`/map/?map_lat=0&map_lon=0&map_zoom=${zoom}&map_basemap=${provider}`);
  await expect(page.locator("[data-map-app]")).toHaveAttribute("aria-busy", "false");
  await page.locator(".map-actions > summary").click();
}

// Exercise native zoom and coverage options with the real Leaflet grid, without a remote provider.
async function configureGrid(page, options, mapOptions = {}) {
  await page.route("**/static/vendor/leaflet/leaflet.js", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, body: (await response.text()) +
      `\nL.TileLayer.mergeOptions(${JSON.stringify(options)}); L.Map.mergeOptions(${JSON.stringify(mapOptions)});` });
  });
}

test("low-zoom print accepts wrapped columns and skips rows beyond the projected world", async ({ page }, info) => {
  await page.exposeFunction("saveWorldPdf", () => page.pdf({
    path: info.outputPath("world.pdf"), preferCSSPageSize: true, printBackground: true,
  }).then(() => true));
  await page.addInitScript(() => { window.print = async () => {
    await window.saveWorldPdf();
    document.documentElement.dataset.worldPrinted = "true";
  }; });
  await openPrint(page, 1);
  await expect(page.locator('#map .leaflet-tile[src*="/1/"]').first()).toBeVisible();
  await page.locator("#print-view").click();
  await expect(page.locator("html")).toHaveAttribute("data-world-printed", "true");
});

for (const [description, zoom, tileZoom, options, provider] of [
  ["overzoomed tiles", 10, 9, { maxNativeZoom: 9 }, "street"],
  ["underzoomed tiles", 9, 10, { minNativeZoom: 10 }, "street"],
  ["imagery above its configured maximum", 19, 16, {}, "imagery"],
]) {
  test(`print checks the active grid for ${description}`, async ({ page }) => {
    if (Object.keys(options).length) await configureGrid(page, options);
    await page.addInitScript(() => { window.print = () => { document.documentElement.dataset.printed = "true"; }; });
    await openPrint(page, zoom, provider);
    await expect(page.locator(`#map .leaflet-tile-loaded[src*="/${tileZoom}/"]`).first()).toBeVisible();
    await page.locator("#print-view").click();
    await expect(page.locator("html")).toHaveAttribute("data-printed", "true");
  });
}

for (const [description, options, mapOptions, zoom, provider] of [
  ["outside geographic coverage", { bounds: [[45, 40], [46, 41]] }, {}, 10, "street"],
  ["outside provider zoom limits", {}, { maxZoom: 19 }, 19, "imagery"],
]) {
  test(`print rejects a view ${description} without timing out`, async ({ page }) => {
    await configureGrid(page, options, mapOptions);
    await page.addInitScript(() => { window.print = () => { document.documentElement.dataset.printed = "true"; }; });
    await openPrint(page, zoom, provider);
    await page.locator("#print-view").click();
    await expect(page.getByRole("dialog")).toContainText("Map not printed", { timeout: 2000 });
    await expect(page.locator("html")).not.toHaveAttribute("data-printed", "true");
  });
}
