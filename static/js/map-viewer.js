import { bindMapPrint } from "./map-print.js?v=20261201-1";
import { fetchAssets } from "./api.js?v=20261202-1";
import { refreshComparisonControls } from "./asset-shortlist.js?v=20261203-1";
import { sitePath } from "./geography.js?v=20261117-1";
import {
  bindFilterDrawer,
  bindFilterIndicators,
  filterPickerIsOpen,
  withoutFilterValue,
} from "./filters.js?v=20261214-2";
import {
  downloadFeatureCsv,
  featuresWithinBounds,
  featuresWithinPolygon,
  featuresWithinRadius,
  summarizeRegion,
} from "./map-analysis.js?v=20261124-4";
import { createMap } from "./map.js?v=20261214-2";
import {
  analysisStateFromParams,
  filterParamsFromMapUrl,
  mapStateFromParams,
  paramsWithMapState,
  serializePolygonAnalysis,
  serializeRadiusAnalysis,
  serializeRectangleAnalysis,
} from "./map-state.js?v=20261214-2";
import { bindPanelResizers } from "./panel-resize.js?v=20260821-1";
import { captureResultOrigin, restoreResultOrigin } from "./result-navigation.js?v=20261203-1";
import { bindResultBreakdown, renderResults, selectResult } from "./results.js?v=20261214-1";
import { hydrateForm, paramsFromForm, updateUrl } from "./state.js?v=20261207-2";

const root = document.querySelector("[data-map-app]");
const form = document.querySelector("#asset-filters");
const list = document.querySelector("#result-list");
const resultsScroller = list.closest(".results-scroll") || list;
const compareButton = document.querySelector("#map-result-compare").content.firstElementChild;
const resultBreakdown = document.querySelector("[data-result-breakdown]");
const count = document.querySelector("#result-count");
const countSummary = document.querySelector("[data-result-count-summary]");
const assetsLoadingLabel = document.querySelector("[data-assets-loading]");
const status = document.querySelector("#map-status");
const directoryLink = document.querySelector("#directory-link");
const exportLink = document.querySelector("#export-link");
const saveViewLink = document.querySelector("#save-view-link");
const copyViewButton = document.querySelector("#copy-view-link");
const manualViewLink = document.querySelector("#manual-view-link");
const printViewButton = document.querySelector("#print-view");
const presentationButton = document.querySelector("#presentation-view");
const exitPresentationButton = document.querySelector("#exit-presentation");
const viewActionStatus = document.querySelector("#view-action-status");
const printMapSummary = document.querySelector("#print-map-summary");
const printReportTitle = document.querySelector("#print-report-title");
const printReportContext = document.querySelector("#print-report-context");
const printReportRows = document.querySelector("#print-report-rows");
const assetLayerToggle = document.querySelector("#asset-layer-toggle");
const countyLayerToggle = document.querySelector("#county-layer-toggle");
const localityLayerToggle = document.querySelector("#locality-layer-toggle");
const regionLayerToggle = document.querySelector("#region-layer-toggle");
const mpzLayerToggle = document.querySelector("#mpz-layer-toggle");
const heliportLayerToggle = document.querySelector("#heliport-layer-toggle");
const controlledAirspaceToggle = document.querySelector("#controlled-airspace-toggle");
const uasFacilityMapToggle = document.querySelector("#uas-facility-map-toggle");
const flightConstraintsToggle = document.querySelector("#flight-constraints-toggle");
const uasTestSitesToggle = document.querySelector("#uas-test-sites-toggle");
const maapFlightAreasToggle = document.querySelector("#maap-flight-areas-toggle");
const stateBoundaryToggle = document.querySelector("#state-boundary-toggle");
const precisionLayerToggle = document.querySelector("#precision-layer-toggle");
const basemapInputs = [...document.querySelectorAll('input[name="map-basemap"]')];
const legendItems = [...document.querySelectorAll("[data-legend-toggle]")];
const legendEmpty = document.querySelector("[data-legend-empty]");
const nearbyRadius = document.querySelector("#nearby-radius");
const nearbySearchButton = document.querySelector("#nearby-search");
const selectAreaButton = document.querySelector("#select-area");
const selectPolygonButton = document.querySelector("#select-polygon");
const finishPolygonButton = document.querySelector("#finish-polygon");
const cancelPolygonButton = document.querySelector("#cancel-polygon");
const polygonDrawingActions = document.querySelector("[data-polygon-drawing-actions]");
const selectExtentButton = document.querySelector("#select-extent");
const exportAreaButton = document.querySelector("#export-area");
const clearAnalysisButton = document.querySelector("#clear-analysis");
const analysisStatus = document.querySelector("#analysis-status");
const summaryRegion = document.querySelector("#summary-region");
const showRegionSummaryButton = document.querySelector("#show-region-summary");
const mapToolDetails = [...document.querySelectorAll(".map-tool-details")];
const mapAnalysisDetails = document.querySelector(".map-analysis");
const mapLegendDetails = document.querySelector(".map-legend");
const activeFilterBar = document.querySelector("[data-active-filter-bar]");
const activeFilterChips = document.querySelector("[data-active-filter-chips]");
const activeFilterCount = document.querySelector("[data-applied-filter-count]");
const toolbarFilterCount = document.querySelector("[data-toolbar-filter-count]");
const clearActiveFiltersButton = document.querySelector("[data-clear-active-filters]");
const resultsPanel = document.querySelector("#map-results-panel");
const assetResultsView = document.querySelector("#asset-results-view");
const assetResultsTitle = document.querySelector("#asset-results-title");
const insightPanel = document.querySelector("#map-insight-panel");
const insightTitle = document.querySelector("#map-insight-title");
const insightContent = document.querySelector("#map-insight-content");
const closeInsightButton = document.querySelector("#close-map-insight");
const initialResultOrigin = restoreResultOrigin();
const initialPageParams = pageMapParams(initialResultOrigin);
const defaultBasemap = root.dataset.basemapDefault || "street";
const initialMapState = mapStateFromParams(initialPageParams, defaultBasemap);
const initialAnalysisState = analysisStateFromParams(initialPageParams);
const initialFilterParams = viewerFilters(initialPageParams);
const defaultVisibleLayers = ["assets", "state"];
const breakdown = bindResultBreakdown(root, (type) => applyQuickFilter("record_type", type));
const explorer = root.querySelector("[data-explorer-v3]")
  ? (await import("./experience-v3.js?v=20261202-1")).bindExplorer(root, applyQuickFilter) : null;

function viewerFilters(params) {
  const filters = filterParamsFromMapUrl(params);
  const verification = filters.get("verification");
  if (root.hasAttribute("data-allow-verification-filter") && ["verified", "pending"].includes(verification)) {
    filters.set("verification", verification);
  } else {
    filters.delete("verification");
  }
  return filters;
}

function applyQuickFilter(key, value) {
  const next = new URLSearchParams(activeFilterParams);
  if (value) next.set(key, value);
  else next.delete(key);
  applyFilters(next);
}

function applyFilters(next) {
  hydrateForm(form, next);
  updateFilterIndicators();
  const mapParams = analysisActive ? currentMapParams() : null;
  load(next, mapParams ? {
    analysisState: analysisStateFromParams(mapParams),
    viewState: mapStateFromParams(mapParams, defaultBasemap),
  } : undefined);
}

function selectedBasemap() {
  return basemapInputs.find((input) => input.checked)?.value || defaultBasemap;
}

function applyLayerToggleState(state) {
  const layers = state?.layers || defaultVisibleLayers;
  assetLayerToggle.checked = layers.includes("assets");
  stateBoundaryToggle.checked = layers.includes("state");
  regionLayerToggle.checked = layers.includes("regions");
  mpzLayerToggle.checked = layers.includes("mpz");
  countyLayerToggle.checked = layers.includes("counties");
  if (localityLayerToggle) localityLayerToggle.checked = layers.includes("localities");
  heliportLayerToggle.checked = layers.includes("heliports");
  controlledAirspaceToggle.checked = layers.includes("controlled-airspace");
  uasFacilityMapToggle.checked = layers.includes("uas-facility-map");
  flightConstraintsToggle.checked = layers.includes("flight-constraints");
  uasTestSitesToggle.checked = layers.includes("uas-test-sites");
  maapFlightAreasToggle.checked = layers.includes("maap-flight-areas");
  precisionLayerToggle.checked = layers.includes("precision");
  for (const input of root.querySelectorAll("input[data-unavailable-layer]")) input.checked = false;
  const basemap = state?.basemap || defaultBasemap;
  for (const input of basemapInputs) input.checked = input.value === basemap;
}

applyLayerToggleState(initialMapState);
const mapController = createMap(root);
mapController.setBasemap(selectedBasemap());
if (explorer) {
  new ResizeObserver(() => mapController.refresh()).observe(mapController.map.getContainer());
} else {
  bindPanelResizers(root, { onResize: () => mapController.refresh() });
}
const closeDrawer = bindFilterDrawer(root, { alwaysDrawer: Boolean(explorer) });
// A permitted review filter has a removable chip but no visible form control.
if (root.hasAttribute("data-allow-verification-filter")) {
  const verification = document.createElement("input");
  verification.type = "hidden";
  verification.name = "verification";
  form.append(verification);
}
const updateFilterIndicators = bindFilterIndicators(form);
let activeFilterParams = initialFilterParams;
let allFeatures = [];
let fullResultCount = 0;
let analysisFeatures = [];
let analysisActive = false;
let analysisDefinition = null;
let polygonDrawing = false;
let loadRequestId = 0;
let activeMapTool = null;
let assetDataReady = false;
let assetRequestController;
let assetStatus = "";
let currentResults = new Map();
const layerErrors = new Map();

function pageMapParams(origin) {
  return new URLSearchParams(origin?.mapQuery ?? window.location.search);
}

function highlightResult(id, { scroll = true } = {}) {
  // History stores data-asset-id as text, but GeoJSON IDs can be numbers.
  const feature = currentResults.get(String(id));
  if (!feature) return;
  const row = selectResult(list, feature.id);
  const asset = feature.properties;
  if (!row) return;
  if (asset?.slug) {
    compareButton.dataset.compareAsset = asset.slug;
    compareButton.dataset.compareName = asset.name;
    row.append(compareButton);
    refreshComparisonControls();
  }
  if (scroll) {
    // Scroll only the list; on phones the map and list are stacked.
    const viewport = resultsScroller.getBoundingClientRect();
    const entry = row.parentElement.getBoundingClientRect();
    if (entry.top < viewport.top || entry.bottom > viewport.bottom) {
      resultsScroller.scrollTop += entry.top < viewport.top || entry.height > viewport.height
        ? entry.top - viewport.top : entry.bottom - viewport.bottom;
    }
  }
  return row;
}

root.addEventListener("click", event => {
  const link = event.target.closest(".result-profile-link, .map-popup a");
  if (!link || !assetDataReady) return;
  const row = link.closest(".result-row") || list.querySelector(".result-row.is-selected");
  captureResultOrigin(event, link, {
    mapQuery: currentMapParams().toString(),
    rowId: row?.dataset.assetId,
    scrollTop: resultsScroller.scrollTop,
    openBreakdown: Boolean(resultBreakdown?.open),
  });
}, { capture: true });

function restoreResultPosition(origin) {
  if (!origin) return;
  if (resultBreakdown) resultBreakdown.open = origin.openBreakdown;
  const row = origin.rowId ? highlightResult(origin.rowId, { scroll: false }) : null;
  resultsScroller.scrollTop = origin.scrollTop;
  if (row) row.querySelector(".result-profile-link").focus({ preventScroll: true });
  window.scrollTo(0, origin.windowY);
}

function setAssetDataReady(ready) {
  assetDataReady = ready;
  root.setAttribute("aria-busy", String(!ready));
  for (const button of [
    printViewButton, nearbySearchButton, selectAreaButton, selectPolygonButton,
    selectExtentButton, showRegionSummaryButton,
  ]) button.disabled = !ready;
  updateViewActions();
}

function setAssetsLoading(active) {
  if (active) {
    list.replaceChildren();
    if (currentResults.size) {
      currentResults.clear();
      mapController.draw([], highlightResult, { fit: false });
    }
  }
  breakdown?.setLoading(active);
  countSummary.hidden = active || !assetDataReady;
  assetsLoadingLabel.textContent = active ? "Loading assets..." : assetDataReady ? "" : "Assets unavailable";
  assetsLoadingLabel.hidden = !countSummary.hidden;
}

function showStatus(message) {
  assetStatus = message;
  renderStatus();
}

function showLayerError(toggle, message = "") {
  if (message) layerErrors.set(toggle.id, message);
  else layerErrors.delete(toggle.id);
  renderStatus();
}

function renderStatus() {
  const messages = [assetStatus, ...layerErrors.values()].filter(Boolean);
  status.textContent = messages.join(" ");
  status.hidden = !messages.length;
}

function assetCountLabel(value) {
  return `${value} ${Number(value) === 1 ? "asset" : "assets"}`;
}

function setPolygonDrawing(active) {
  polygonDrawing = active;
  mapAnalysisDetails.classList.toggle("is-polygon-drawing", active);
  polygonDrawingActions.hidden = !active;
  selectAreaButton.hidden = active;
  selectPolygonButton.hidden = active;
  selectExtentButton.hidden = active;
}

function currentLayers() {
  const layers = [];
  if (assetLayerToggle.checked) layers.push("assets");
  if (stateBoundaryToggle.checked) layers.push("state");
  if (regionLayerToggle.checked) layers.push("regions");
  if (mpzLayerToggle.checked) layers.push("mpz");
  if (countyLayerToggle.checked) layers.push("counties");
  if (localityLayerToggle?.checked) layers.push("localities");
  if (heliportLayerToggle.checked) layers.push("heliports");
  if (controlledAirspaceToggle.checked) layers.push("controlled-airspace");
  if (uasFacilityMapToggle.checked) layers.push("uas-facility-map");
  if (flightConstraintsToggle.checked) layers.push("flight-constraints");
  if (uasTestSitesToggle.checked) layers.push("uas-test-sites");
  if (maapFlightAreasToggle.checked) layers.push("maap-flight-areas");
  if (precisionLayerToggle.checked) layers.push("precision");
  return layers;
}

function currentMapParams() {
  const center = mapController.getViewState();
  return paramsWithMapState(activeFilterParams, {
    ...center,
    basemap: selectedBasemap(),
    layers: currentLayers(),
    analysis: analysisDefinition?.serialized || "",
  });
}

function currentMapUrl() {
  const url = new URL(window.location.pathname, window.location.origin);
  url.search = currentMapParams().toString();
  return url.toString();
}

function updateLegendVisibility() {
  for (const item of legendItems) {
    const toggle = document.getElementById(item.dataset.legendToggle);
    const needsAssets = item.hasAttribute("data-legend-requires-assets");
    item.hidden = !toggle.checked || toggle.disabled || (needsAssets && !assetLayerToggle.checked);
  }
  legendEmpty.hidden = legendItems.some((item) => !item.hidden);
}

function updateViewActions() {
  updateLegendVisibility();
  const params = currentMapParams();
  if (!manualViewLink.hidden) manualViewLink.value = currentMapUrl();
  if (saveViewLink) {
    saveViewLink.href = sitePath(`/saved-views/?view_type=map&query=${encodeURIComponent(params)}`);
  }
  if (exportLink) {
    if (analysisActive) {
      exportLink.href = "#";
      exportLink.textContent = `Export ${analysisFeatures.length} selected`;
      exportLink.setAttribute(
        "aria-label",
        `Export ${analysisFeatures.length} selected assets as CSV`,
      );
      exportLink.setAttribute("aria-disabled", String(analysisFeatures.length === 0));
    } else {
      exportLink.href = sitePath(
        activeFilterParams.toString()
          ? `/admin/imports/export/?${activeFilterParams}`
          : "/admin/imports/export/",
      );
      exportLink.textContent = "Export CSV";
      exportLink.removeAttribute("aria-label");
      exportLink.removeAttribute("aria-disabled");
    }
    if (!assetDataReady) exportLink.setAttribute("aria-disabled", "true");
  }
  if (printMapSummary) {
    const filterState = activeFilterParams.toString() ? "Filtered view" : "Statewide view";
    printMapSummary.textContent = `${filterState} · ${assetCountLabel(count.textContent || "0")} · ${new Date().toLocaleDateString()}`;
  }
}

function closeMapTools({ restoreResults = false } = {}) {
  activeMapTool = null;
  for (const details of mapToolDetails) details.open = false;
  if (restoreResults) {
    assetResultsView.hidden = false;
    insightPanel.hidden = true;
    resultsPanel.setAttribute("aria-label", "Filtered assets");
  }
}

function showAssetResults({ focus = false } = {}) {
  closeMapTools();
  assetResultsView.hidden = false;
  insightPanel.hidden = true;
  resultsPanel.setAttribute("aria-label", "Filtered assets");
  if (focus) assetResultsTitle.focus();
}

for (const details of mapToolDetails) {
  const summary = details.querySelector(":scope > summary");
  summary.setAttribute("aria-expanded", "false");
  summary.addEventListener("click", (event) => {
    if (!polygonDrawing) return;
    if (details === mapAnalysisDetails && details.open) {
      event.preventDefault();
      return;
    }
    if (details !== mapAnalysisDetails) {
      event.preventDefault();
      analysisStatus.textContent = "Finish or cancel the polygon before opening another tool";
    }
  });
  details.addEventListener("toggle", () => {
    summary.setAttribute("aria-expanded", String(details.open));
    if (details.open) {
      activeMapTool = details;
      for (const other of mapToolDetails) {
        if (other !== details) other.open = false;
      }
      assetResultsView.hidden = true;
      insightPanel.hidden = true;
      resultsPanel.setAttribute(
        "aria-label",
        `${details.dataset.mapToolLabel || summary.textContent.trim()} map tools`,
      );
    } else if (activeMapTool === details) {
      activeMapTool = null;
      assetResultsView.hidden = false;
      insightPanel.hidden = true;
      resultsPanel.setAttribute("aria-label", "Filtered assets");
    }
  });
}

function renderFeatureCollection(
  features,
  { fit = false, resultCount = features.length, showSearchLabels = false, revealResults = true } = {},
) {
  if (revealResults) showAssetResults();
  currentResults = new Map(features.map(feature => [String(feature.id), feature]));
  compareButton.remove();
  const selectOnMap = (id) => {
    mapController.select(id);
    highlightResult(id, { scroll: false });
  };
  mapController.draw(features, highlightResult, {
    fit,
    showLabels: showSearchLabels,
  });
  renderResults(list, features, selectOnMap);
  breakdown?.render(features, activeFilterParams.get("record_type"));
  count.textContent = String(resultCount);
  document.querySelector("[data-result-count-label]").textContent = resultCount === 1 ? "asset" : "assets";
  updateViewActions();
}

function clearAnalysis({ render = true } = {}) {
  const clearedSelection = render && analysisActive;
  mapController.clearAnalysisGraphics();
  analysisFeatures = [];
  analysisActive = false;
  analysisDefinition = null;
  setPolygonDrawing(false);
  exportAreaButton.disabled = true;
  clearAnalysisButton.hidden = true;
  analysisStatus.textContent = "";
  if (render && allFeatures.length) {
    renderFeatureCollection(allFeatures, {
      resultCount: fullResultCount,
      showSearchLabels: Boolean(activeFilterParams.get("q")?.trim()),
    });
  } else {
    updateViewActions();
  }
  if (clearedSelection) updateUrl(currentMapParams(), { replace: true });
}

function applyAnalysisSelection(features, definition = null, { revealResults = true } = {}) {
  analysisFeatures = features;
  analysisActive = true;
  analysisDefinition = definition;
  renderFeatureCollection(analysisFeatures, { revealResults });
  exportAreaButton.disabled = analysisFeatures.length === 0;
  clearAnalysisButton.hidden = false;
  analysisStatus.textContent = `${assetCountLabel(analysisFeatures.length)} selected`;
  if (revealResults) updateUrl(currentMapParams(), { replace: true });
}

function applyAreaSelection(bounds) {
  applyAnalysisSelection(featuresWithinBounds(allFeatures, bounds), {
    type: "rectangle",
    label: "Drawn rectangle",
    serialized: serializeRectangleAnalysis(bounds),
  });
}

function applyPolygonSelection(vertices) {
  setPolygonDrawing(false);
  closeMapTools();
  applyAnalysisSelection(featuresWithinPolygon(allFeatures, vertices), {
    type: "polygon",
    label: "Drawn polygon",
    serialized: serializePolygonAnalysis(vertices),
  });
}

function restoreAnalysis(state) {
  if (state?.type === "rectangle") {
    mapController.showAreaSelection(state.bounds);
    applyAnalysisSelection(featuresWithinBounds(allFeatures, state.bounds), {
      type: state.type,
      label: "Saved rectangle",
      serialized: serializeRectangleAnalysis(state.bounds),
    }, { revealResults: false });
  } else if (state?.type === "polygon") {
    mapController.showPolygonSelection(state.vertices);
    applyAnalysisSelection(featuresWithinPolygon(allFeatures, state.vertices), {
      type: state.type,
      label: "Saved polygon",
      serialized: serializePolygonAnalysis(state.vertices),
    }, { revealResults: false });
  } else if (state?.type === "radius") {
    applyNearbySelection(state.center, state.radius, { revealResults: false });
  }
}

function applyNearbySelection(center, radius, { revealResults = true } = {}) {
  applyAnalysisSelection(featuresWithinRadius(allFeatures, center, radius), {
    type: "radius",
    label: `${radius}-mile radius`,
    serialized: serializeRadiusAnalysis(center, radius),
  }, { revealResults });
  mapController.showNearbyRadius(radius, center);
  nearbyRadius.querySelector("[data-restored-radius]")?.remove();
  nearbyRadius.value = String(radius);
  const distance = `${radius} ${radius === 1 ? "mile" : "miles"}`;
  if (!nearbyRadius.value) {
    // Saved links allow distances between the preset choices.
    const option = new Option(distance, String(radius), false, true);
    option.dataset.restoredRadius = "";
    nearbyRadius.add(option);
  }
  analysisStatus.textContent = `${assetCountLabel(analysisFeatures.length)} within ${distance}`;
}

function filterDescription(key, value) {
  if (key === "portfolio" && value === "vipc") return "VIPC portfolio listings";
  if (key === "verification") return value === "verified" ? "Editorially verified" : "Editorial review pending";
  const fields = [...form.querySelectorAll(`[name="${CSS.escape(key)}"]`)];
  const match = fields.find((candidate) => candidate.value === value);
  const field = match || fields[0];
  const fallbackLabel = key.replaceAll("_", " ");
  if (!field) return `${fallbackLabel}: ${value}`;

  if (field.type === "checkbox" || field.type === "radio") {
    const details = field.closest("details");
    const summary = details?.querySelector(":scope > summary");
    const groupLabel = summary?.childNodes[0]?.textContent?.trim() || fallbackLabel;
    const valueLabel = match?.closest("label")?.querySelector("span")?.textContent?.trim() || value;
    return `${groupLabel}: ${valueLabel}`;
  }

  const groupLabel = field.closest("label")?.querySelector(":scope > span")?.textContent?.trim()
    || fallbackLabel;
  const displayValue = field.tagName === "SELECT"
    ? [...field.options].find((option) => option.value === value)?.textContent || value
    : value;
  return `${groupLabel}: ${displayValue}`;
}

function renderActiveFilters() {
  const entries = [...activeFilterParams];
  activeFilterBar.hidden = entries.length === 0;
  activeFilterCount.textContent = String(entries.length);
  document.querySelector("[data-applied-filter-label]").textContent = entries.length === 1
    ? "active filter" : "active filters";
  toolbarFilterCount.textContent = String(entries.length);
  toolbarFilterCount.hidden = entries.length === 0;
  activeFilterChips.replaceChildren();

  for (const [key, value] of entries) {
    const description = filterDescription(key, value);
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "active-filter-chip";
    chip.setAttribute("aria-label", `Remove ${description} filter`);
    chip.append(document.createTextNode(description));
    const removeIcon = document.createElement("span");
    removeIcon.setAttribute("aria-hidden", "true");
    removeIcon.textContent = "×";
    chip.append(removeIcon);
    chip.addEventListener("click", () => {
      applyFilters(withoutFilterValue(activeFilterParams, key, value));
    });
    activeFilterChips.append(chip);
  }
}

function selectedFilterSummary() {
  if (!activeFilterParams.toString()) return "No catalog filters applied";
  return [...activeFilterParams]
    .map(([key, value]) => filterDescription(key, value))
    .join(" · ");
}

function populatePrintReport() {
  const features = analysisActive ? analysisFeatures : allFeatures;
  printReportTitle.textContent = analysisActive
    ? `${analysisDefinition?.label || "Selected area"} asset report`
    : "Current map asset report";
  printReportContext.textContent = `${selectedFilterSummary()} · ${assetCountLabel(features.length)} · Generated ${new Date().toLocaleString()}`;
  printReportRows.replaceChildren();
  for (const feature of features) {
    const row = document.createElement("tr");
    for (const value of [
      feature.properties.name,
      feature.properties.record_type_label,
      feature.properties.location.region || "Unassigned",
      feature.properties.location.precision_label,
    ]) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    printReportRows.append(row);
  }
}

function renderRegionSummary(regionSlug, regionName) {
  const summary = summarizeRegion(allFeatures, regionSlug);
  closeMapTools();
  insightTitle.textContent = regionName;
  insightContent.replaceChildren();

  const metrics = document.createElement("div");
  metrics.className = "insight-metrics";
  for (const [value, label] of [
    [summary.total, "Assets"],
    [summary.siteLevel, "Site-level pins"],
  ]) {
    const item = document.createElement("span");
    const strong = document.createElement("strong");
    strong.textContent = String(value);
    item.append(strong, label);
    metrics.append(item);
  }
  insightContent.append(metrics);

  if (summary.types.length) {
    const heading = document.createElement("h3");
    heading.textContent = "Asset mix";
    const listNode = document.createElement("dl");
    for (const [label, value] of summary.types) {
      const term = document.createElement("dt");
      term.textContent = label;
      const definition = document.createElement("dd");
      definition.textContent = String(value);
      listNode.append(term, definition);
    }
    insightContent.append(heading, listNode);
  }
  if (summary.capabilities.length) {
    const heading = document.createElement("h3");
    heading.textContent = "Leading capabilities";
    const listNode = document.createElement("ol");
    for (const [label, value] of summary.capabilities) {
      const item = document.createElement("li");
      item.textContent = `${label} (${value})`;
      listNode.append(item);
    }
    insightContent.append(heading, listNode);
  }
  assetResultsView.hidden = true;
  insightPanel.hidden = false;
  resultsPanel.setAttribute("aria-label", `${regionName} regional summary`);
  insightContent.scrollTop = 0;
  closeInsightButton.focus();
}

document.querySelector("#reset-view").addEventListener("click", () => mapController.reset());
assetLayerToggle.addEventListener("change", () => {
  mapController.setAssetLayerVisible(assetLayerToggle.checked);
  updateViewActions();
});
precisionLayerToggle.addEventListener("change", () => {
  mapController.setPrecisionLayerVisible(precisionLayerToggle.checked);
  updateViewActions();
});
for (const input of basemapInputs) {
  input.addEventListener("change", () => {
    if (!input.checked) return;
    mapController.setBasemap(input.value);
    updateViewActions();
  });
}
root.addEventListener("cosolve:basemap-fallback", () => {
  for (const input of basemapInputs) input.checked = input.value === root.dataset.basemap;
  updateViewActions();
});

function bindReferenceLayer({ toggle, setVisible, failureMessage }) {
  let revision = 0;
  async function updateLayer() {
    if (toggle.hasAttribute("data-unavailable-layer")) return;
    const current = ++revision;
    toggle.disabled = toggle.checked;
    updateLegendVisibility();
    try {
      await setVisible(toggle.checked);
      if (current === revision) showLayerError(toggle);
    } catch (error) {
      if (current !== revision) return;
      toggle.checked = false;
      showLayerError(toggle, failureMessage);
      console.error(error);
    } finally {
      if (current === revision) {
        toggle.disabled = false;
        updateViewActions();
      }
    }
  }
  toggle.addEventListener("change", updateLayer);
  return updateLayer;
}

const updateStateLayer = bindReferenceLayer({
  toggle: stateBoundaryToggle,
  setVisible: mapController.setStateBoundaryVisible,
  failureMessage: `${root.dataset.stateName} boundary could not be loaded. Retry in Layers.`,
});
const updateCountyLayer = bindReferenceLayer({
  toggle: countyLayerToggle,
  setVisible: (visible) => mapController.setCountyLayerVisible(visible),
  failureMessage: "County boundaries could not be loaded.",
});
const updateLocalityLayer = localityLayerToggle ? bindReferenceLayer({
  toggle: localityLayerToggle,
  setVisible: (visible) => mapController.setLocalityLayerVisible(visible),
  failureMessage: "Locality boundaries could not be loaded.",
}) : null;
const updateRegionLayer = bindReferenceLayer({
  toggle: regionLayerToggle,
  setVisible: (visible) => mapController.setRegionLayerVisible(visible),
  failureMessage: "Ecosystem region shading could not be loaded.",
});
const updateMpzLayer = bindReferenceLayer({
  toggle: mpzLayerToggle,
  setVisible: (visible) => mapController.setMpzLayerVisible(visible),
  failureMessage: "Potential Maritime Prosperity Zone tracts could not be loaded.",
});
const updateHeliportLayer = bindReferenceLayer({
  toggle: heliportLayerToggle,
  setVisible: (visible) => mapController.setHeliportLayerVisible(visible),
  failureMessage: "FAA heliport reference points could not be loaded.",
});
const updateControlledAirspaceLayer = bindReferenceLayer({
  toggle: controlledAirspaceToggle,
  setVisible: (visible) => mapController.setControlledAirspaceVisible(visible),
  failureMessage: "FAA surface controlled airspace could not be loaded.",
});
const updateUasFacilityMapLayer = bindReferenceLayer({
  toggle: uasFacilityMapToggle,
  setVisible: (visible) => mapController.setUasFacilityMapVisible(visible),
  failureMessage: "FAA authorization-ceiling data could not be loaded.",
});
const updateFlightConstraintsLayer = bindReferenceLayer({
  toggle: flightConstraintsToggle,
  setVisible: (visible) => mapController.setFlightConstraintsVisible(visible),
  failureMessage: "FAA flight-constraint data could not be loaded.",
});
const updateUasTestSitesLayer = bindReferenceLayer({
  toggle: uasTestSitesToggle,
  setVisible: (visible) => mapController.setUasTestSitesVisible(visible),
  failureMessage: "UAS test-facility data could not be loaded.",
});
const updateMaapFlightAreasLayer = bindReferenceLayer({
  toggle: maapFlightAreasToggle,
  setVisible: (visible) => mapController.setMaapFlightAreasVisible(visible),
  failureMessage: "MAAP supplied flight-area outlines could not be loaded.",
});

let copyStatusTimeout;
async function copyCurrentView() {
  const url = currentMapUrl();
  window.clearTimeout(copyStatusTimeout);
  try {
    await navigator.clipboard.writeText(url);
  } catch {
    manualViewLink.value = url;
    manualViewLink.hidden = false;
    manualViewLink.focus();
    manualViewLink.select();
    let copied = false;
    try {
      copied = document.execCommand("copy");
    } catch {
      // Some browsers block both ways of copying a link.
    }
    if (!copied) {
      copyViewButton.textContent = "Copy view link";
      viewActionStatus.textContent = "Copy blocked. The map link is selected for manual copying.";
      return;
    }
    copyViewButton.focus();
  }
  manualViewLink.hidden = true;
  copyViewButton.textContent = "Link copied";
  viewActionStatus.textContent = "A link to this exact map view was copied.";
  copyStatusTimeout = window.setTimeout(() => {
    copyViewButton.textContent = "Copy view link";
    viewActionStatus.textContent = "";
  }, 1800);
}

function setPresentationMode(enabled) {
  document.body.classList.toggle("presentation-mode", enabled);
  exitPresentationButton.hidden = !enabled;
  if (enabled) {
    closeMapTools();
    mapLegendDetails.open = true;
  } else {
    closeMapTools({ restoreResults: true });
  }
  window.requestAnimationFrame(() => mapController.refresh());
}

copyViewButton.addEventListener("click", copyCurrentView);
bindMapPrint({
  root, map: mapController.map, button: printViewButton, legend: mapLegendDetails, populatePrintReport,
  layerState: () => !assetDataReady || root.querySelector(".map-layer-options input:checked:disabled")
    ? "pending" : mapController.printLayerState(),
  selection: () => [selectedBasemap(), ...currentLayers()].join(","),
});
presentationButton.addEventListener("click", () => setPresentationMode(true));
exitPresentationButton.addEventListener("click", () => setPresentationMode(false));
mapController.onViewChange(updateViewActions);

nearbySearchButton.addEventListener("click", () => {
  clearAnalysis({ render: false });
  const radius = Number(nearbyRadius.value);
  const center = mapController.map.getCenter();
  applyNearbySelection(center, radius);
});

selectAreaButton.addEventListener("click", () => {
  clearAnalysis();
  analysisStatus.textContent = "Drawing selection";
  closeMapTools();
  mapController.beginAreaSelection(applyAreaSelection);
});

selectPolygonButton.addEventListener("click", () => {
  clearAnalysis();
  setPolygonDrawing(true);
  mapAnalysisDetails.open = true;
  analysisStatus.textContent = "Drawing polygon";
  mapController.beginPolygonSelection(applyPolygonSelection);
});

finishPolygonButton.addEventListener("click", () => {
  if (!mapController.finishPolygonSelection()) {
    analysisStatus.textContent = "Polygon needs at least 3 points";
  }
});

cancelPolygonButton.addEventListener("click", () => {
  mapController.cancelSelection();
  clearAnalysis();
});

selectExtentButton.addEventListener("click", () => {
  clearAnalysis();
  mapController.selectVisibleExtent(applyAreaSelection);
});

exportAreaButton.addEventListener("click", () => {
  if (!analysisFeatures.length) return;
  downloadFeatureCsv(analysisFeatures, "cosolve-selected-assets.csv");
});
exportLink?.addEventListener("click", (event) => {
  if (!assetDataReady) {
    event.preventDefault();
    return;
  }
  if (!analysisActive) return;
  event.preventDefault();
  if (!analysisFeatures.length) return;
  downloadFeatureCsv(analysisFeatures, "cosolve-selected-assets.csv");
});

clearAnalysisButton.addEventListener("click", () => clearAnalysis());
showRegionSummaryButton.addEventListener("click", () => {
  const option = summaryRegion.selectedOptions[0];
  renderRegionSummary(option.value, option.textContent);
});
mapController.onRegionSelect((properties) => {
  if (!assetDataReady) return;
  summaryRegion.value = properties.region_slug;
  renderRegionSummary(properties.region_slug, properties.region_name);
});
closeInsightButton.addEventListener("click", () => {
  showAssetResults({ focus: true });
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || event.defaultPrevented || filterPickerIsOpen()) return;
  if (polygonDrawing) {
    mapController.cancelSelection();
    clearAnalysis();
  } else if (document.body.classList.contains("presentation-mode")) {
    setPresentationMode(false);
  } else if (activeMapTool) {
    const summary = activeMapTool.querySelector(":scope > summary");
    activeMapTool.open = false;
    summary.focus();
  } else if (mapLegendDetails.open) {
    mapLegendDetails.open = false;
    mapLegendDetails.querySelector(":scope > summary").focus();
  } else if (!insightPanel.hidden) {
    showAssetResults({ focus: true });
  }
});

async function syncLayerVisibility() {
  mapController.setAssetLayerVisible(assetLayerToggle.checked);
  mapController.setPrecisionLayerVisible(precisionLayerToggle.checked);
  updateLegendVisibility();
  mapController.setBasemap(selectedBasemap());
  await Promise.all([
    updateStateLayer(),
    updateRegionLayer(),
    updateMpzLayer(),
    updateCountyLayer(),
    updateLocalityLayer?.(),
    updateHeliportLayer(),
    updateControlledAirspaceLayer(),
    updateUasFacilityMapLayer(),
    updateFlightConstraintsLayer(),
    updateUasTestSitesLayer(),
    updateMaapFlightAreasLayer(),
  ]);
}

async function load(
  params,
  { changeUrl = true, viewState = null, analysisState = null, resultOrigin = null, resumeQuery = null } = {},
) {
  const requestId = ++loadRequestId;
  assetRequestController?.abort();
  const controller = new AbortController();
  assetRequestController = controller;
  const requestedFilterParams = viewerFilters(params);
  activeFilterParams = requestedFilterParams;
  // Capture the requested area before clearing the previous drawing, including on retries.
  const signInQuery = resumeQuery ?? (changeUrl && analysisState ? currentMapParams().toString() : null);
  explorer?.syncFilters(activeFilterParams);
  setAssetsLoading(true);
  setAssetDataReady(false);
  directoryLink.href = requestedFilterParams.toString()
    ? sitePath(`/directory/?${requestedFilterParams}`)
    : sitePath("/directory/");
  renderActiveFilters();
  clearAnalysis({ render: false });
  showAssetResults();
  showStatus("Loading public asset listings...");
  const timeout = window.setTimeout(() => controller.abort(), 60000);
  try {
    const data = await fetchAssets(requestedFilterParams, { signal: controller.signal });
    if (requestId !== loadRequestId) return;
    allFeatures = data.features;
    fullResultCount = data.result_count;
    renderFeatureCollection(data.features, {
      fit: true,
      resultCount: data.result_count,
      showSearchLabels: Boolean(requestedFilterParams.get("q")?.trim()),
      revealResults: false,
    });
    mapController.setViewState(viewState);
    restoreAnalysis(analysisState);
    setAssetDataReady(true);
    restoreResultPosition(resultOrigin);
    showStatus(
      data.truncated
        ? `Showing ${data.returned_count} of ${data.result_count} matching assets. Narrow the filters to see every result.`
        : "",
    );
    if (changeUrl) updateUrl(analysisState ? currentMapParams() : requestedFilterParams);
  } catch (error) {
    if (requestId !== loadRequestId) return;
    allFeatures = [];
    fullResultCount = 0;
    renderFeatureCollection([], { revealResults: false });
    const maintenance = error.code === "maintenance";
    const signIn = error.code === "login";
    const limited = error.code === "rate_limited";
    const empty = list.querySelector(".empty-state");
    empty.textContent = maintenance
      ? "The asset map is down for maintenance. Please try again in a few minutes."
      : signIn ? "Your session has ended. Sign in to continue."
        : limited ? "Too many requests. Wait a moment before trying again."
          : "Asset results are temporarily unavailable.";
    const action = document.createElement(signIn ? "a" : "button");
    action.className = "button secondary";
    if (signIn) {
      const next = new URL(window.location.href);
      if (changeUrl) next.search = signInQuery ?? currentMapParams().toString();
      action.href = `/login/?${new URLSearchParams({ next: next.pathname + next.search })}`;
      action.textContent = "Sign in";
    } else {
      action.type = "button";
      action.textContent = "Try again";
      action.addEventListener("click", () => {
        action.disabled = true;
        assetResultsTitle.focus({ preventScroll: true });
        load(params, { changeUrl, viewState, analysisState, resultOrigin, resumeQuery: signInQuery });
      }, { once: true });
    }
    empty.append(document.createElement("br"), action);
    root.setAttribute("aria-busy", "false");
    showStatus(maintenance ? "Down for maintenance. Please try again shortly."
      : signIn ? "Sign in again to load the map."
        : limited ? "Wait a moment before trying again." : "The map data could not be loaded. Please try again.");
    console.error(error);
  } finally {
    window.clearTimeout(timeout);
    // A canceled older search must not clear the current request's indicator.
    if (requestId === loadRequestId) {
      setAssetsLoading(false);
      if (changeUrl) closeDrawer({ restoreFocus: form.contains(document.activeElement) });
    }
  }
}

hydrateForm(form, initialFilterParams);
updateFilterIndicators();
syncLayerVisibility();
load(initialFilterParams, {
  changeUrl: false,
  viewState: initialMapState,
  analysisState: initialAnalysisState,
  resultOrigin: initialResultOrigin,
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  applyFilters(paramsFromForm(form));
});
form.addEventListener("reset", (event) => {
  event.preventDefault();
  const emptyFilters = new URLSearchParams();
  hydrateForm(form, emptyFilters);
  for (const details of form.querySelectorAll("details")) details.open = false;
  updateFilterIndicators();
  load(emptyFilters);
});
clearActiveFiltersButton.addEventListener("click", () => {
  const emptyFilters = new URLSearchParams();
  hydrateForm(form, emptyFilters);
  for (const details of form.querySelectorAll("details")) details.open = false;
  updateFilterIndicators();
  load(emptyFilters);
});
window.addEventListener("popstate", () => {
  const resultOrigin = restoreResultOrigin();
  const pageParams = pageMapParams(resultOrigin);
  const filters = viewerFilters(pageParams);
  const viewState = mapStateFromParams(pageParams, defaultBasemap);
  const analysisState = analysisStateFromParams(pageParams);
  applyLayerToggleState(viewState);
  syncLayerVisibility();
  hydrateForm(form, filters);
  updateFilterIndicators();
  load(filters, { changeUrl: false, viewState, analysisState, resultOrigin });
});
