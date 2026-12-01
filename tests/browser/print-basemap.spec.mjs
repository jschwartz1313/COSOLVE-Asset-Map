import { execFileSync, spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { printMapFixture, printTile } from "./helpers/print-map.mjs";

const view = "/map/?map_lat=0&map_lon=0&map_zoom=10&map_basemap=street";

async function openActions(page) {
  await page.goto(view, { waitUntil: "domcontentloaded" });
  await expect(page.locator(".asset-marker.university")).toHaveCount(1);
  await page.locator(".map-legend > summary").click();
  await page.locator(".map-actions > summary").click();
}

async function interactiveState(page) {
  return page.evaluate(() => {
    const map = document.querySelector("#map").getBoundingClientRect();
    const pin = document.querySelector(".asset-marker.university").getBoundingClientRect();
    return [map.width, map.height, Math.round(pin.x - map.x), Math.round(pin.y - map.y),
      document.querySelector(".map-actions").open, document.querySelector(".map-legend").open, location.search];
  });
}

test("site print covers the PDF map and restores the interactive view", async ({ page, context }, info) => {
  test.skip(spawnSync("pdftoppm", ["-v"]).error?.code === "ENOENT", "PDF pixel checks require Poppler");
  await printMapFixture(page);
  const path = info.outputPath("college-map.pdf");
  let finish;
  const printed = new Promise((resolve) => { finish = resolve; });
  await page.exposeFunction("exportTestPdf", async () => {
    try {
      await page.pdf({ path, preferCSSPageSize: true, printBackground: true });
    } finally { finish(); }
  });
  await page.addInitScript(() => { window.print = () => window.exportTestPdf(); });
  await openActions(page);
  const before = await interactiveState(page);
  await page.locator("#print-view").click();
  await printed;
  const prefix = info.outputPath("printed-map");
  execFileSync("pdftoppm", ["-f", "1", "-l", "1", "-singlefile", "-r", "96", "-png", path, prefix]);
  const raster = await context.newPage();
  const counts = await raster.evaluate(async (png) => {
    const img = new Image();
    img.src = "data:image/png;base64," + png;
    await img.decode();
    const canvas = document.createElement("canvas");
    canvas.width = img.width; canvas.height = img.height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(img, 0, 0);
    const { data } = ctx.getImageData(0, 0, img.width, img.height);
    // Letter landscape at 96 dpi: exclude only the legend and attribution.
    let sampled = 0, tile = 0, university = 0, boundary = 0, blank = 0;
    for (let y = 96; y < 760; y += 2) for (let x = 38; x < 1020; x += 2) {
      if ((x > 840 && y < 322) || (x > 875 && y > 738)) continue;
      const i = (y * img.width + x) * 4;
      const [r,g,b] = data.subarray(i, i + 3);
      sampled++;
      if (r === 151 && g === 205 && b === 180) tile++;
      if (r === 226 && g === 231 && b === 228) blank++;
      // At zoom 10 the college is 58px east and 29px north of the paper map's center.
      if (x > 570 && x < 602 && y > 383 && y < 413 && r === 139 && g === 63 && b === 86) university++;
      if (x > 304 && x < 316 && Math.abs(r-92) < 12 && Math.abs(g-104) < 12 && Math.abs(b-111) < 12) boundary++;
    }
    return { coverage: tile/sampled, university, boundary, blank };
  }, readFileSync(prefix + ".png").toString("base64"));
  await raster.close();
  expect(counts.coverage).toBeGreaterThan(0.96);
  expect(counts.blank).toBe(0);
  expect(counts.university).toBeGreaterThan(5);
  expect(counts.boundary).toBeGreaterThan(50);
  await expect.poll(() => interactiveState(page)).toEqual(before);
});

function gate() {
  let release;
  const promise = new Promise((resolve) => { release = resolve; });
  return { promise, release };
}

test("print waits for a paper-only tile and a selected overlay", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const tile = gate(), overlay = gate();
  let requested = false, prints = 0;
  await printMapFixture(page, async (route) => {
    if (route.request().url().includes("/10/510/512")) { requested = true; await tile.promise; }
    await route.fulfill(printTile);
  });
  await page.route("**/*-boundary.geojson*", async (route) => {
    await overlay.promise;
    await route.fallback();
  });
  await page.exposeFunction("countPrint", () => { prints++; });
  await page.addInitScript(() => { window.print = () => window.countPrint(); });
  try {
    await openActions(page);
    expect(requested).toBe(false);
    await page.locator("#print-view").click();
    await expect.poll(() => requested).toBe(true);
    expect(prints).toBe(0);
    tile.release();
    await expect(page.locator('.leaflet-tile-loaded[src*="/10/510/512"]')).toHaveCount(1);
    expect(prints).toBe(0);
    overlay.release();
    await expect.poll(() => prints).toBe(1);
  } finally { tile.release(); overlay.release(); }
});

for (const failure of ["missing tile", "stalled provider", "cancel preparation"]) {
  test(`print restores the view without opening a dialog for ${failure}`, async ({ page }) => {
    const held = gate();
    let prints = 0;
    await printMapFixture(page, async (route) => {
      if (!route.request().url().includes("/10/512/512")) return route.fulfill(printTile);
      if (failure === "missing tile") return route.fulfill({ status: 404, body: "" });
      await held.promise;
      return route.fulfill(printTile);
    });
    await page.exposeFunction("countPrint", () => { prints++; });
    await page.addInitScript(() => { window.print = () => window.countPrint(); });
    try {
      await openActions(page);
      const before = await interactiveState(page);
      await page.locator("#print-view").click();
      if (failure === "cancel preparation") {
        await expect(page.getByRole("button", { name: "Cancel", exact: true })).toBeVisible();
        await page.keyboard.press("Escape");
      }
      else {
        await expect(page.getByRole("dialog")).toContainText("Map not printed", { timeout: 10000 });
        await page.getByRole("button", { name: "Close", exact: true }).click();
      }
      await expect.poll(() => interactiveState(page)).toEqual(before);
      expect(prints).toBe(0);
    } finally { held.release(); }
  });
}

test("native PDF labels an unavailable map and restores screen state", async ({ page }, info) => {
  test.skip(spawnSync("pdftotext", ["-v"]).error?.code === "ENOENT", "PDF content checks require Poppler");
  await printMapFixture(page, (route) => route.fulfill({ status: 503, body: "" }));
  await openActions(page);
  const before = await interactiveState(page);
  const path = info.outputPath("native-unavailable.pdf");
  await page.pdf({ path, preferCSSPageSize: true, printBackground: true });
  const pdf = execFileSync("pdftotext", [path, "-"], { encoding: "utf8" });
  expect(pdf).toContain("Map omitted");
  expect(pdf).toContain("Example Community College");
  await expect.poll(() => interactiveState(page)).toEqual(before);
});

test("native print uses already loaded coverage when the paper extent fits on screen", async ({ page, isMobile }, info) => {
  test.skip(isMobile || spawnSync("pdftotext", ["-v"]).error?.code === "ENOENT", "Requires a large screen and Poppler");
  await page.setViewportSize({ width: 2100, height: 1200 });
  await printMapFixture(page);
  await openActions(page);
  await expect.poll(() => page.locator("#map .leaflet-tile:not(.leaflet-tile-loaded)").count()).toBe(0);
  const before = await interactiveState(page);
  const path = info.outputPath("native-ready.pdf");
  await page.pdf({ path, preferCSSPageSize: true, printBackground: true });
  const pdf = execFileSync("pdftotext", [path, "-"], { encoding: "utf8" });
  expect(pdf).toContain("Example Community College");
  expect(pdf).not.toContain("Map omitted");
  await expect.poll(() => interactiveState(page)).toEqual(before);
});
