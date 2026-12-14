import { expect, test } from "@playwright/test";

const api = "**/api/assets.geojson*";

function asset(id, longitude = -77, type = "company") {
  return {
    id, type: "Feature", geometry: { type: "Point", coordinates: [longitude, 37] },
    properties: {
      name: `Learning <K-12> ${id}`, slug: `school-${id}`, detail_url: `/assets/school-${id}/`,
      record_type: type, record_type_label: type === "company" ? "Company" : "Facility",
      location: { city: "Example", precision_label: "Site or campus" }, short_description: "Training center",
    },
  };
}

async function openMap(page, query, assets) {
  await page.route(api, route => {
    const type = new URL(route.request().url()).searchParams.get("record_type");
    const features = assets.filter(item => !type || item.properties.record_type === type);
    return route.fulfill({ json: {
      type: "FeatureCollection", features, result_count: features.length,
      returned_count: features.length, truncated: false,
    } });
  });
  await page.goto(`/map/?${query}`);
  await expect(page.locator("[data-map-app]")).toHaveAttribute("aria-busy", "false");
}

test("removing a type chip and reapplying filters keep the saved area and its counts", async ({ page }) => {
  const query = new URLSearchParams({
    map_analysis: "rectangle|36,-78,38,-76", record_type: "company", min_runway: "2500",
  });
  await openMap(page, query, [asset(1), asset(2, -77.1, "facility"), asset(3, -80)]);
  await expect(page.locator("#asset-results-title")).toHaveText("1 asset");
  await page.locator(".active-filter-chip").filter({ hasText: "Company" }).click();
  await expect(page.locator("#asset-results-title")).toHaveText("2 assets");
  await expect(page.locator("[data-breakdown-options] strong")).toHaveText(["1", "1"]);
  await expect(page.locator("[data-applied-filter-count]")).toHaveText("1");
  await expect(page).toHaveURL(/map_analysis=rectangle/);

  if (await page.locator(".filter-open").isVisible()) await page.locator(".filter-open").click();
  await page.locator('[name="record_type"]').selectOption("facility");
  await page.locator("#asset-filters button[type=submit]").click();
  await expect(page).toHaveURL(/record_type=facility.*min_runway=2500.*map_analysis=rectangle/);
  await expect(page.locator("#asset-results-title")).toHaveText("1 asset");
  await expect(page.locator(".result-map-select")).toHaveText("Learning <K-12> 2");
  await page.locator("[data-clear-active-filters]").click();
  await expect(page.locator("#asset-results-title")).toHaveText("3 assets");
  await expect(page).toHaveURL(/\/map\/$/);
});

test("a new search retires old rows, pins and popups before a failure and retry", async ({ page }) => {
  await openMap(page, "q=school&record_type=company", [asset(1), asset(2, -80, "facility")]);
  await page.locator(".result-map-select").click();
  await expect(page.locator(".map-popup h3")).toHaveText("Learning <K-12> 1");
  let release;
  const pending = new Promise(resolve => { release = resolve; });
  await page.route(api, async route => {
    await pending;
    await route.fulfill({ status: 503, body: "Unavailable" });
  }, { times: 1 });
  try {
    await page.locator(".active-filter-chip").filter({ hasText: "Company" }).click();
    await expect(page.locator("[data-assets-loading]")).toHaveText("Loading assets...");
    await expect(page.locator(".result-row, .asset-marker-shell, .map-popup, .breakdown-option")).toHaveCount(0);
  } finally {
    release();
  }
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.locator("#asset-results-title")).toHaveText("2 assets");
  await expect(page.locator(".result-row")).toHaveCount(2);
  await expect(page).toHaveURL(/\/map\/\?q=school$/);
  await expect(page.locator("#map-status")).toBeHidden();
});

test("a failed form submission leaves retry reachable with the requested filters", async ({ page }) => {
  await openMap(page, "category=retired-category", [asset(1)]);
  await expect(page.locator(".active-filter-chip")).toContainText("retired-category");
  await page.route(api, route => route.fulfill({ status: 503, body: "Unavailable" }), { times: 1 });
  if (await page.locator(".filter-open").isVisible()) await page.locator(".filter-open").click();
  await page.locator('#asset-filters [name="q"]').fill("learning");
  await page.locator("#asset-filters button[type=submit]").click();
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page).toHaveURL(/\/map\/\?q=learning$/);
  await expect(page.locator('#asset-filters [name="q"]')).toHaveValue("learning");
  await expect(page.locator("#asset-results-title")).toHaveText("1 asset");
});

test("Back from a popup restores a numeric result beyond the first page", async ({ page }) => {
  const rows = Array.from({ length: 53 }, (_, i) => asset(i + 1));
  await page.route("**/assets/school-53/", route => route.fulfill({ body: "Profile" }));
  await openMap(page, "", rows);
  await page.locator(".results-more").click();
  await page.locator(".result-map-select").last().click();
  await page.locator(".map-popup a").click();
  await expect(page).toHaveURL(/\/assets\/school-53\/$/);
  await page.goBack();
  const selected = page.locator('.result-row.is-selected[data-asset-id="53"]');
  await expect(selected.locator(".result-profile-link")).toBeFocused();
  await expect(selected.locator(".map-result-compare")).toHaveAttribute("data-compare-asset", "school-53");
});

test("search labels show the same literal name as the result and popup", async ({ page }) => {
  await openMap(page, "q=learning", [asset(1)]);
  const name = "Learning <K-12> 1";
  await expect(page.locator(".asset-search-label")).toHaveText(name);
  await page.locator(".result-map-select").click();
  await expect(page.locator(".map-popup h3")).toHaveText(name);
});

test("a restored radius is still selected when searching around the map center again", async ({ page }) => {
  await openMap(page, new URLSearchParams({
    map_analysis: "radius|37,-77,15", map_lat: "37", map_lon: "-77", map_zoom: "9",
  }), [asset(1), asset(2, -77.1), asset(3, -80)]);
  await expect(page.locator("#result-count")).toHaveText("2");
  await page.locator(".map-analysis > summary").click();
  await expect(page.locator("#nearby-radius")).toHaveValue("15");
  await page.locator("#nearby-search").click();
  await expect(page.locator("#analysis-status")).toHaveText("2 assets within 15 miles");
  await expect(page.locator("#result-count")).toHaveText("2");
});
