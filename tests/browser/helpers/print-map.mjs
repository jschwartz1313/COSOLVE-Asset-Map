export const printTile = {
  contentType: "image/svg+xml",
  body: '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"><rect width="256" height="256" fill="#97cdb4"/><path d="M0 128h256M128 0v256" stroke="#79ac96"/></svg>',
};

export async function printMapFixture(page, tile = (route) => route.fulfill(printTile)) {
  await page.route(/\/\d+\/\d+\/\d+(?:@2x)?\.png(?:\?|$)/, tile);
  await page.route("**/api/assets.geojson*", (route) => route.fulfill({ json: {
    type: "FeatureCollection", result_count: 1, returned_count: 1, truncated: false,
    features: [{ type: "Feature", id: 1, geometry: { type: "Point", coordinates: [0.08, 0.04] },
      properties: { name: "Example Community College", record_type: "university", record_type_label: "University",
        location: { city: "Example City", precision_label: "Campus" }, short_description: "Education programs.",
        detail_url: "/assets/example-college/" } }],
  } }));
  await page.route("**/*-boundary.geojson*", (route) => route.fulfill({ json: {
    type: "Polygon", coordinates: [[[-0.3,-0.2], [0.3,-0.2], [0.3,0.2], [-0.3,0.2], [-0.3,-0.2]]],
  } }));
}
