export const FILTER_KEYS = ["q", "purpose", "record_type", "region", "locality", "verification", "category", "domain", "capability", "mission", "activity", "test_specs", "min_runway", "access", "portfolio"];

export function paramsFromEntries(entries) {
  const params = new URLSearchParams();
  const values = [...entries];
  for (const facet of FILTER_KEYS) {
    for (const [name, value] of values) {
      if (name !== facet) continue;
      if (String(value).trim()) params.append(facet, String(value).trim());
    }
  }
  return params;
}

export function paramsFromForm(form) {
  return paramsFromEntries(new FormData(form).entries());
}

export function hydrateForm(form, params = new URLSearchParams(window.location.search)) {
  for (const element of form.elements) {
    if (!element.name) continue;
    const values = params.getAll(element.name);
    if (element.type === "checkbox") element.checked = values.includes(element.value);
    else if (element.type !== "submit" && element.type !== "reset") {
      const value = values[0] || "";
      element.value = element.name === "locality" && element.tagName === "SELECT"
        ? [...element.options].find((option) => option.value.toLowerCase() === value.toLowerCase())?.value || ""
        : value;
    }
  }
}

export function updateUrl(params, { replace = false } = {}) {
  const url = params.toString() ? `${window.location.pathname}?${params}` : window.location.pathname;
  window.history[replace ? "replaceState" : "pushState"]({}, "", url);
}
