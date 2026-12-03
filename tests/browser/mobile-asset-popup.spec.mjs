import { expect, test } from "@playwright/test";

const title = "Regional Community College Center for Environmental Education and Teacher Training";
const profilePath = "/assets/qa-education-center/";
const feature = {
  type: "Feature", id: 1, geometry: { type: "Point", coordinates: [0, 0] },
  properties: {
    name: title, slug: "qa-education-center", record_type: "university", record_type_label: "University",
    activity_status_label: "Active", detail_url: profilePath,
    location: { city: "Example City", role_label: "Main campus", precision_label: "Site or campus" },
    short_description: "Community college students and teachers study local water quality, design classroom experiments, and share their findings at public workshops.",
  },
};

async function checkAssetPopup(page) {
  await page.route("**/api/assets.geojson*", (route) => route.fulfill({
    json: { type: "FeatureCollection", features: [feature], result_count: 1, returned_count: 1, truncated: false },
  }));
  await page.route(`**${profilePath}`, (route) => route.fulfill({ body: "QA profile" }));
  // Offset the synthetic origin so its marker can be tapped beside the open legend.
  await page.goto("/map/?map_lat=0&map_lon=0.016&map_zoom=12");
  const legend = page.locator(".map-legend");
  await expect(legend).toHaveJSProperty("open", true);
  await page.locator(`.asset-marker-shell[title="${title}"]`).click();
  const popup = page.locator(".leaflet-popup");
  await expect(popup).toHaveCSS("opacity", "1");
  const heading = popup.getByRole("heading", { name: title, exact: true });
  await expect.poll(() => heading.evaluate((element) => {
    const range = document.createRange();
    range.selectNodeContents(element);
    const lines = [...range.getClientRects()];
    const content = element.closest(".leaflet-popup-content");
    const bounds = content.getBoundingClientRect();
    return content.scrollTop === 0 && lines.length > 1 && lines.every((line) =>
      line.top >= bounds.top && line.bottom <= bounds.bottom &&
      [line.left + 1, line.right - 1].every((x) =>
        element.contains(document.elementFromPoint(x, line.top + line.height / 2))));
  })).toBe(true);
  await expect(legend).toHaveJSProperty("open", true);
  const zoom = await page.locator(".leaflet-control-zoom").boundingBox();
  await expect.poll(() => popup.evaluate((e) => e.getBoundingClientRect().right)).toBeLessThanOrEqual(zoom.x);
  await popup.locator(".leaflet-popup-close-button").click({ trial: true });
  await expect(page.locator(".result-entry").getByRole("button", { name: "Add to comparison" })).toHaveCount(1);
  await popup.getByRole("link", { name: "View asset" }).click();
  await expect(page).toHaveURL((url) => url.pathname === profilePath);
  await page.goBack();
  await expect(page.getByRole("link", { name: `View asset: ${title}` })).toBeFocused();
}

for (const viewport of [{ width: 390, height: 844 }, { width: 320, height: 568 }]) {
  test(`mobile asset popup shows the whole title with the default legend open at ${viewport.width}px`, async ({ page, isMobile }) => {
    test.skip(!isMobile, "Mobile map layout");
    await page.setViewportSize(viewport);
    await checkAssetPopup(page);
  });
}
