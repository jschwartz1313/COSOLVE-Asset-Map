import { FILTER_KEYS } from "./state.js?v=20261207-2";

const MAP_LAYER_STATE_VERSION = "5";
export const MAP_LAYER_ORDER = [
  "assets",
  "state",
  "regions",
  "mpz",
  "counties",
  "localities",
  "heliports",
  "controlled-airspace",
  "uas-facility-map",
  "flight-constraints",
  "uas-test-sites",
  "maap-flight-areas",
  "precision",
];
export const MAP_BASEMAPS = ["street", "light", "topo", "imagery"];

function validNumber(value, minimum, maximum) {
  if (value == null || !String(value).trim()) return null;
  const number = Number(value);
  return Number.isFinite(number) && number >= minimum && number <= maximum
    ? number
    : null;
}

const CHECKBOX_FACETS = new Set(["category", "domain", "capability", "mission"]);

export function filterParamsFromMapUrl(params) {
  const filters = new URLSearchParams();
  for (const [key, value] of params) {
    if (!FILTER_KEYS.includes(key)) continue;
    const values = CHECKBOX_FACETS.has(key) ? value.split(",") : [value];
    for (const part of values) {
      const trimmed = part.trim();
      if (trimmed && !filters.getAll(key).includes(trimmed)) filters.append(key, trimmed);
    }
  }
  return filters;
}

export function mapStateFromParams(params, defaultBasemap = "street") {
  const hasCenter = ["map_lat", "map_lon", "map_zoom"].every((key) => params.has(key));
  const hasLayers = params.has("map_layers");
  const hasBasemap = params.has("map_basemap");
  if (!hasCenter && !hasLayers && !hasBasemap) return null;

  const latitude = hasCenter ? validNumber(params.get("map_lat"), -90, 90) : null;
  const longitude = hasCenter ? validNumber(params.get("map_lon"), -180, 180) : null;
  let layers = hasLayers
    ? params
        .get("map_layers")
        .split(",")
        .filter((layer) => MAP_LAYER_ORDER.includes(layer))
    : null;
  const layerVersion = Number(params.get("map_layers_v") || "1");
  if (layers && layerVersion < 2 && !layers.includes("assets")) {
    layers = ["assets", ...layers];
  }
  const requestedBasemap = params.get("map_basemap");
  const fallback = MAP_BASEMAPS.includes(defaultBasemap) ? defaultBasemap : "street";
  const basemap = MAP_BASEMAPS.includes(requestedBasemap) ? requestedBasemap : fallback;
  const zoom = hasCenter ? validNumber(params.get("map_zoom"), 0, basemap === "light" ? 20 : 19) : null;

  return {
    latitude,
    longitude,
    zoom,
    layers,
    basemap,
    hasValidCenter: latitude !== null && longitude !== null && zoom !== null,
  };
}

function coordinatePair(value) {
  const [latitudeValue, longitudeValue, extra] = value.split(",");
  if (extra !== undefined) return null;
  const lat = validNumber(latitudeValue, -90, 90);
  const lng = validNumber(longitudeValue, -180, 180);
  return lat === null || lng === null ? null : { lat, lng };
}

export function analysisStateFromParams(params) {
  const raw = params.get("map_analysis");
  if (!raw) return null;
  const separator = raw.indexOf("|");
  if (separator === -1) return null;
  const type = raw.slice(0, separator);
  const payload = raw.slice(separator + 1);
  if (type === "radius") {
    const values = payload.split(",");
    if (values.length !== 3) return null;
    const center = coordinatePair(values.slice(0, 2).join(","));
    const radius = validNumber(values[2], 1, 100);
    return center && radius !== null ? { type, center, radius } : null;
  }
  if (type === "rectangle") {
    if (payload.split(",").some((value) => !value.trim())) return null;
    const values = payload.split(",").map(Number);
    if (
      values.length !== 4 ||
      values.some((value) => !Number.isFinite(value)) ||
      values[0] < -90 ||
      values[2] > 90 ||
      values[1] < -180 ||
      values[3] > 180 ||
      values[0] > values[2] ||
      values[1] > values[3]
    ) {
      return null;
    }
    return {
      type,
      bounds: {
        south: values[0],
        west: values[1],
        north: values[2],
        east: values[3],
      },
    };
  }
  if (type === "polygon") {
    const vertices = payload.split(";").map(coordinatePair);
    if (vertices.length < 3 || vertices.some((vertex) => vertex === null)) return null;
    return { type, vertices };
  }
  return null;
}

export function serializeRectangleAnalysis(bounds) {
  return `rectangle|${[
    bounds.south,
    bounds.west,
    bounds.north,
    bounds.east,
  ]
    .map((value) => Number(value).toFixed(5))
    .join(",")}`;
}

export function serializePolygonAnalysis(vertices) {
  return `polygon|${vertices
    .map((vertex) => `${Number(vertex.lat).toFixed(5)},${Number(vertex.lng).toFixed(5)}`)
    .join(";")}`;
}

export function serializeRadiusAnalysis(center, radius) {
  return `radius|${Number(center.lat).toFixed(5)},${Number(center.lng).toFixed(5)},${radius}`;
}

export function paramsWithMapState(filters, state) {
  const params = filterParamsFromMapUrl(filters);
  params.set("map_lat", Number(state.latitude).toFixed(5));
  params.set("map_lon", Number(state.longitude).toFixed(5));
  params.set("map_zoom", String(Math.round(Number(state.zoom))));
  params.set(
    "map_layers",
    MAP_LAYER_ORDER.filter((layer) => state.layers.includes(layer)).join(","),
  );
  params.set("map_layers_v", MAP_LAYER_STATE_VERSION);
  params.set(
    "map_basemap",
    MAP_BASEMAPS.includes(state.basemap) ? state.basemap : "street",
  );
  if (state.analysis) params.set("map_analysis", state.analysis);
  return params;
}
