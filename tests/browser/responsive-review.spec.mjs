import { expect, test } from "@playwright/test";

test("initial map markers are reachable with the legend open", async ({ page, isMobile }) => {
  const sizes = isMobile
    ? [[320, 640], [375, 812], [390, 844], [393, 852], [667, 375], [736, 414], [844, 390]]
    : [[900, 600], [1024, 768], [1280, 720], [1440, 900]];
  for (const [width, height] of sizes) {
    await page.setViewportSize({ width, height });
    await page.goto("/map/");
    await expect(page.locator("[data-map-app]")).toHaveAttribute("aria-busy", "false");
    await expect(page.locator(".map-legend")).toHaveJSProperty("open", true);
    const markers = page.locator(".leaflet-marker-icon:visible");
    await expect(markers.first()).toBeVisible();
    await expect.poll(() => markers.evaluateAll(nodes => nodes.filter(marker => {
      const r = marker.getBoundingClientRect();
      const target = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return !marker.contains(target);
    }).map(marker => marker.title || marker.textContent)), {
      message: `Covered marker at ${width}x${height}`,
    }).toEqual([]);
  }
});

test("directory titles have room at tablet widths", async ({ page }) => {
  for (const width of [768, 820, 880]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/directory/");
    const names = await page.locator(".directory-row-main h3").evaluateAll((elements) =>
      elements.map((element) => ({ width: element.clientWidth, scroll: element.scrollWidth })),
    );
    expect(names.length).toBeGreaterThan(0);
    for (const name of names) {
      expect(name.width).toBeGreaterThan(200);
      expect(name.scroll).toBeLessThanOrEqual(name.width + 1);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(width);
  }
});

test("expanded legend does not cover toolbar controls", async ({ page }) => {

  for (const width of [320, 390, 651, 768, 881, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/map/");
    await expect(page.locator(".result-row").first()).toBeVisible();
    await expect(page.locator(".map-legend")).toHaveAttribute("open", "");
    const covered = await page.locator(".map-toolbar").evaluate((toolbar) => {
      const legend = toolbar.querySelector(".map-legend").getBoundingClientRect();
      return [...toolbar.querySelectorAll(
        ".map-tools > button, .map-tools > details:not([open]) > summary",
      )].filter((control) => {
        const bounds = control.getBoundingClientRect();
        return bounds.width && bounds.height
          && Math.min(bounds.right, legend.right) > Math.max(bounds.left, legend.left)
          && Math.min(bounds.bottom, legend.bottom) > Math.max(bounds.top, legend.top);
      }).map((control) => control.textContent.trim());
    });
    expect(covered, `at ${width}px`).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(width);
  }
});
