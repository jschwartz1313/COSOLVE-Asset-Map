export function bindExplorer(root, applyFilter) {
  const lookup = root.querySelector("[data-v3-lookup]");
  const search = lookup.querySelector('input[type="search"]');
  const presets = root.querySelectorAll("[data-v3-purpose]");

  lookup.addEventListener("submit", (event) => {
    event.preventDefault();
    applyFilter("q", search.value.trim());
  });
  for (const button of presets) {
    button.addEventListener("click", () => applyFilter("purpose", button.dataset.v3Purpose));
  }

  return {
    syncFilters(params) {
      search.value = params.get("q") || "";
      const purpose = params.get("purpose") || "";
      for (const button of presets) {
        button.setAttribute("aria-pressed", String(button.dataset.v3Purpose === purpose));
      }
    },
  };
}
