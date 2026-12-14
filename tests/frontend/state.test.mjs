import assert from "node:assert/strict";
import test from "node:test";

import {
  analysisStateFromParams,
  filterParamsFromMapUrl,
  mapStateFromParams,
  paramsWithMapState,
  serializePolygonAnalysis,
  serializeRadiusAnalysis,
  serializeRectangleAnalysis,
} from "../../static/js/map-state.js";
import { hydrateForm, paramsFromEntries } from "../../static/js/state.js";

test("URLSearchParams preserves repeated facet values", () => {
  const params = new URLSearchParams();
  params.append("category", "test-operational-environments");
  params.append("category", "research-technical-depth");
  params.set("region", "hampton-roads");
  assert.deepEqual(params.getAll("category"), [
    "test-operational-environments",
    "research-technical-depth",
  ]);
  assert.equal(params.get("region"), "hampton-roads");
});

test("resource and test-site filters survive URL and saved-map round trips", () => {
  const filters = paramsFromEntries([
    ["purpose", "testing"], ["activity", "pilot"], ["test_specs", "1"], ["min_runway", "2500"],
  ]);
  const saved = paramsWithMapState(filters, { latitude: 37, longitude: -77, zoom: 8, layers: ["assets", "state"], basemap: "street" });
  assert.equal(filterParamsFromMapUrl(saved).toString(), filters.toString());
  const elements = [
    { name: "purpose", type: "select-one", value: "" },
    { name: "test_specs", type: "checkbox", value: "1", checked: false },
    { name: "min_runway", type: "number", value: "" },
  ];
  hydrateForm({ elements }, filters);
  assert.equal(elements[0].value, "testing");
  assert.equal(elements[1].checked, true);
  assert.equal(elements[2].value, "2500");
});

test("clear-all state has no query string", () => {
  assert.equal(new URLSearchParams().toString(), "");
});

test("VIPC portfolio filter survives saved and shared map links", () => {
  const filters = paramsFromEntries([["portfolio", "vipc"], ["region", "hampton-roads"]]);
  const saved = paramsWithMapState(filters, { latitude: 37, longitude: -77, zoom: 8, layers: ["assets", "state"], basemap: "street" });
  assert.equal(filterParamsFromMapUrl(saved).toString(), filters.toString());
  const field = { name: "portfolio", type: "checkbox", value: "vipc", checked: false };
  hydrateForm({ elements: [field] }, saved);
  assert.equal(field.checked, true);
});

test("directory paging, sorting, tracking parameters and empty values are not map filters", () => {
  assert.equal(filterParamsFromMapUrl(new URLSearchParams(
    "q=airport&sort=type&page=2&utm_source=email&category=&map_zoom=8",
  )).toString(), "q=airport");
});

test("saved filters count each checkbox once without dropping other choices", () => {
  const filters = filterParamsFromMapUrl(new URLSearchParams(
    "category=research&category=test&category=+research+&domain=research",
  ));
  assert.equal(filters.toString(), "category=research&category=test&domain=research");
});

test("legacy checkbox lists split on commas without splitting a search or locality", () => {
  const filters = filterParamsFromMapUrl(new URLSearchParams(
    "domain=air,+ground&domain=air&category=one,two&q=power,+water&locality=Town,+VA",
  ));
  assert.deepEqual(filters.getAll("domain"), ["air", "ground"]);
  assert.deepEqual(filters.getAll("category"), ["one", "two"]);
  assert.equal(filters.get("q"), "power, water");
  assert.equal(filters.get("locality"), "Town, VA");
});

test("saved views restore both ends of the map zoom controls", () => {
  for (const [basemap, zoom] of [["street", 0], ["light", 20]]) {
    const saved = paramsWithMapState(new URLSearchParams(), {
      latitude: 37, longitude: -77, zoom, basemap, layers: ["assets"],
    });
    const restored = mapStateFromParams(saved);
    assert.equal(restored.hasValidCenter, true);
    assert.equal(restored.zoom, zoom);
  }
  const invalid = new URLSearchParams("map_lat=37&map_lon=-77&map_zoom=21&map_basemap=light");
  assert.equal(mapStateFromParams(invalid).hasValidCenter, false);
});

test("blank coordinates do not become zero-valued map centers or polygons", () => {
  assert.equal(mapStateFromParams(new URLSearchParams(
    "map_lat=&map_lon=&map_zoom=8",
  )).hasValidCenter, false);
  for (const value of ["polygon|,-77;37,-77;38,-78", "rectangle|,-77,38,-76"]) {
    assert.equal(analysisStateFromParams(new URLSearchParams({ map_analysis: value })), null);
  }
});

test("nearby analysis round trips the original center and radius", () => {
  const serialized = serializeRadiusAnalysis({ lat: 36.91234, lng: -76.30123 }, 25);
  assert.deepEqual(analysisStateFromParams(new URLSearchParams({ map_analysis: serialized })), {
    type: "radius", center: { lat: 36.91234, lng: -76.30123 }, radius: 25,
  });
  for (const value of ["radius|37,-77,0", "radius|37,-77,101", "radius|,-77,25",
    "radius|37,-77,NaN", "radius|37,-77,25,5"]) {
    assert.equal(analysisStateFromParams(new URLSearchParams({ map_analysis: value })), null);
  }
});

test("empty form entries produce no active filters", () => {
  const params = paramsFromEntries([
    ["q", ""],
    ["record_type", ""],
    ["region", "  "],
  ]);
  assert.equal(params.toString(), "");
});

test("form entries preserve supported repeated filters and ignore unrelated fields", () => {
  const params = paramsFromEntries([
    ["category", "research-technical-depth"],
    ["category", "workforce-talent"],
    ["page", "4"],
    ["q", "  autonomy  "],
  ]);
  assert.equal(
    params.toString(),
    "q=autonomy&category=research-technical-depth&category=workforce-talent",
  );
});

test("hydrateForm restores text, select, and checkbox state", () => {
  const elements = [
    { name: "q", type: "search", value: "old" },
    { name: "region", type: "select-one", value: "" },
    { name: "category", type: "checkbox", value: "research", checked: false },
    { name: "category", type: "checkbox", value: "workforce", checked: true },
  ];
  hydrateForm(
    { elements },
    new URLSearchParams("q=autonomy&region=hampton-roads&category=research"),
  );
  assert.equal(elements[0].value, "autonomy");
  assert.equal(elements[1].value, "hampton-roads");
  assert.equal(elements[2].checked, true);
  assert.equal(elements[3].checked, false);
});

test("saved map state preserves filters, center, zoom, and layers", () => {
  const params = paramsWithMapState(
    new URLSearchParams("region=hampton-roads&record_type=university"),
    {
      latitude: 36.912345,
      longitude: -76.301234,
      zoom: 11,
      layers: [
        "assets",
        "state",
        "mpz",
        "counties",
        "heliports",
        "controlled-airspace",
        "uas-facility-map",
        "flight-constraints",
        "uas-test-sites",
        "maap-flight-areas",
      ],
      basemap: "light",
    },
  );
  const state = mapStateFromParams(params);

  assert.equal(
    filterParamsFromMapUrl(params).toString(),
    "region=hampton-roads&record_type=university",
  );
  assert.deepEqual(state, {
    latitude: 36.91235,
    longitude: -76.30123,
    zoom: 11,
    layers: [
      "assets",
      "state",
      "mpz",
      "counties",
      "heliports",
      "controlled-airspace",
      "uas-facility-map",
      "flight-constraints",
      "uas-test-sites",
      "maap-flight-areas",
    ],
    basemap: "light",
    hasValidCenter: true,
  });
  assert.equal(params.get("map_layers_v"), "5");
});

test("legacy saved map layers retain asset points", () => {
  const state = mapStateFromParams(
    new URLSearchParams("map_layers=regions,unknown"),
  );
  assert.deepEqual(state.layers, ["assets", "regions"]);
  assert.equal(state.basemap, "street");
});

test("configured default basemaps never override a saved choice", () => {
  const layers = new URLSearchParams("map_layers=assets,state&map_layers_v=5");
  assert.equal(mapStateFromParams(layers, "light").basemap, "light");
  assert.equal(mapStateFromParams(layers, "invalid").basemap, "street");
  layers.set("map_basemap", "street");
  assert.equal(mapStateFromParams(layers, "light").basemap, "street");
  layers.set("map_basemap", "topo");
  assert.equal(mapStateFromParams(layers, "light").basemap, "topo");
  layers.set("map_basemap", "unknown");
  assert.equal(mapStateFromParams(layers, "light").basemap, "light");
});

test("invalid saved map coordinates are ignored safely", () => {
  const state = mapStateFromParams(
    new URLSearchParams(
      "map_lat=200&map_lon=-76&map_zoom=8&map_layers=regions&map_layers_v=2",
    ),
  );
  assert.equal(state.hasValidCenter, false);
  assert.deepEqual(state.layers, ["regions"]);
  assert.equal(state.basemap, "street");
});

test("versioned saved map state can hide asset points", () => {
  const state = mapStateFromParams(
    new URLSearchParams("map_layers=state&map_layers_v=2"),
  );
  assert.deepEqual(state.layers, ["state"]);
});

test("saved map state restores imagery and precision but ignores retired verification layers", () => {
  const state = mapStateFromParams(
    new URLSearchParams(
      "map_layers=assets,verification,precision,relationships&map_layers_v=3&map_basemap=imagery",
    ),
  );
  assert.deepEqual(state.layers, [
    "assets",
    "precision",
  ]);
  assert.equal(state.basemap, "imagery");
});

test("topographic basemap round-trips without changing filters or layer choices", () => {
  const params = paramsWithMapState(new URLSearchParams("q=drone&region=hampton-roads"), {
    latitude: 36.9, longitude: -76.3, zoom: 9,
    layers: ["assets", "state", "counties"], basemap: "topo",
  });
  assert.equal(params.get("map_basemap"), "topo");
  const restored = mapStateFromParams(params);
  assert.equal(restored.basemap, "topo");
  assert.deepEqual(restored.layers, ["assets", "state", "counties"]);
  assert.equal(filterParamsFromMapUrl(params).toString(), "q=drone&region=hampton-roads");
});

test("saved map state preserves and restores rectangle analysis geometry", () => {
  const serialized = serializeRectangleAnalysis({
    south: 36.7,
    west: -76.5,
    north: 37.1,
    east: -76.1,
  });
  const params = paramsWithMapState(new URLSearchParams("region=hampton-roads"), {
    latitude: 36.9,
    longitude: -76.3,
    zoom: 9,
    layers: ["assets", "state"],
    basemap: "street",
    analysis: serialized,
  });

  assert.deepEqual(analysisStateFromParams(params), {
    type: "rectangle",
    bounds: { south: 36.7, west: -76.5, north: 37.1, east: -76.1 },
  });
  assert.equal(filterParamsFromMapUrl(params).toString(), "region=hampton-roads");
});

test("saved polygon geometry validates coordinates and rejects malformed state", () => {
  const serialized = serializePolygonAnalysis([
    { lat: 36.8, lng: -76.4 },
    { lat: 36.8, lng: -76.2 },
    { lat: 37, lng: -76.3 },
  ]);
  assert.deepEqual(
    analysisStateFromParams(new URLSearchParams({ map_analysis: serialized })),
    {
      type: "polygon",
      vertices: [
        { lat: 36.8, lng: -76.4 },
        { lat: 36.8, lng: -76.2 },
        { lat: 37, lng: -76.3 },
      ],
    },
  );
  assert.equal(
    analysisStateFromParams(
      new URLSearchParams({ map_analysis: "polygon|36.8,-76.4;invalid" }),
    ),
    null,
  );
});
