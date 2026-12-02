const PAGE_SIZE = 50;
const states = new WeakMap();

function textElement(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = text;
  return node;
}

function resultRow(feature, container, onSelect) {
  const props = feature.properties;
  const entry = document.createElement("article");
  entry.className = "result-entry";
  const row = document.createElement("div");
  row.className = "result-row";
  row.dataset.assetId = feature.id;
  const heading = document.createElement("h3");
  const button = textElement("button", "result-map-select", props.name);
  button.type = "button";
  button.setAttribute("aria-pressed", "false");
  heading.append(button);
  const meta = document.createElement("div");
  meta.className = "result-meta";
  const labels = document.createElement("div");
  labels.className = "result-labels";
  labels.append(textElement("span", `type-pill type-${props.record_type}`, props.record_type_label));
  if (props.activity_status_label) labels.append(textElement("span", "activity-label", props.activity_status_label));
  if (props.vipc_portfolio_label) labels.append(textElement("span", "affiliation-tag", props.vipc_portfolio_label));
  const footer = textElement("div", "row-footer", "");
  const locality = props.location.city
    ? [props.location.city, props.location.state].filter(Boolean).join(", ")
    : props.location.region || props.location.state;
  footer.append(textElement("span", "", locality));
  footer.append(textElement("span", "", props.location.precision_label || ""));
  button.addEventListener("click", () => {
    selectResult(container, feature.id, { scroll: false });
    onSelect(feature.id);
  });
  const profile = textElement("a", "result-profile-link", "View asset");
  profile.href = props.detail_url;
  profile.setAttribute("aria-label", `View asset: ${props.name}`);
  meta.append(labels, profile);
  row.append(heading, meta, textElement("p", "", props.short_description), footer);
  entry.append(row);
  return entry;
}

export function bindResultBreakdown(root, applyType) {
  const breakdown = root.querySelector("[data-result-breakdown]");
  if (!breakdown) return null;
  const summary = breakdown.querySelector("summary");
  const bar = breakdown.querySelector("[data-breakdown-bar]");
  const options = breakdown.querySelector("[data-breakdown-options]");

  return {
    setLoading(active) {
      options.inert = active;
    },
    render(features, activeType) {
      const groups = new Map();
      for (const { properties } of features) {
        const { record_type: type, record_type_label: label } = properties;
        if (!groups.has(type)) groups.set(type, { type, label, count: 0 });
        groups.get(type).count += 1;
      }
      if (!groups.size && breakdown.contains(document.activeElement)) {
        root.querySelector("#asset-results-title").focus({ preventScroll: true });
      }
      breakdown.hidden = !groups.size;
      bar.replaceChildren();
      options.replaceChildren();
      for (const { type, label, count } of [...groups.values()].sort((a, b) => b.count - a.count)) {
        const segment = document.createElement("span");
        segment.className = `breakdown-segment type-${type}`;
        segment.style.flexGrow = count;
        bar.append(segment);
        const button = textElement("button", `breakdown-option type-${type}`, "");
        button.type = "button";
        button.setAttribute("aria-pressed", String(activeType === type));
        button.append(textElement("span", "", label), textElement("strong", "", count.toLocaleString()));
        button.addEventListener("click", () => {
          summary.focus({ preventScroll: true });
          applyType(activeType === type ? "" : type);
        });
        options.append(button);
      }
    },
  };
}

function appendPage(container) {
  const state = states.get(container);
  if (!state) return;
  state.moreButton?.remove();
  const end = Math.min(state.rendered + PAGE_SIZE, state.features.length);
  for (const feature of state.features.slice(state.rendered, end)) {
    container.append(resultRow(feature, container, state.onSelect));
  }
  state.rendered = end;
  if (state.rendered < state.features.length) {
    const remaining = state.features.length - state.rendered;
    const button = textElement(
      "button",
      "button secondary results-more",
      `Show ${Math.min(PAGE_SIZE, remaining)} more`,
    );
    button.type = "button";
    button.addEventListener("click", () => appendPage(container));
    state.moreButton = button;
    container.append(button);
  }
}

export function renderResults(container, features, onSelect) {
  container.replaceChildren();
  states.set(container, { features, onSelect, rendered: 0, moreButton: null });
  if (!features.length) {
    const empty = textElement(
      "div",
      "empty-state",
      "No public asset listings match these filters.",
    );
    container.append(empty);
    return;
  }
  appendPage(container);
}

export function selectResult(container, id, { scroll = true } = {}) {
  let row = container.querySelector(`[data-asset-id="${CSS.escape(id)}"]`);
  const state = states.get(container);
  if (!row && state) {
    const index = state.features.findIndex((feature) => feature.id === id);
    while (index >= state.rendered && state.rendered < state.features.length) {
      appendPage(container);
    }
    row = container.querySelector(`[data-asset-id="${CSS.escape(id)}"]`);
  }
  if (!row) return;
  for (const item of container.querySelectorAll(".result-row")) {
    item.classList.toggle("is-selected", item === row);
    item.querySelector(".result-map-select").setAttribute("aria-pressed", String(item === row));
  }
  if (scroll) {
    const reducedMotion = globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    row.scrollIntoView({ block: "nearest", behavior: reducedMotion ? "auto" : "smooth" });
  }
}
