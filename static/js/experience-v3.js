export function bindExplorer(root, applyFilter) {
  const lookup = root.querySelector("[data-v3-lookup]");
  const search = lookup.querySelector('input[type="search"]');
  const presets = root.querySelectorAll("[data-v3-purpose]");
  const mix = root.querySelector("[data-v3-mix]");
  const bar = mix.querySelector("[data-v3-mix-bar]");
  const options = mix.querySelector("[data-v3-mix-options]");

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
      options.inert = true;
    },
    renderMix(features, activeType) {
      const groups = new Map();
      for (const {properties} of features) {
        const {record_type: type, record_type_label: label} = properties;
        if (!groups.has(type)) groups.set(type, {type, label, count: 0});
        groups.get(type).count += 1;
      }
      mix.hidden = !groups.size;
      bar.replaceChildren();
      options.replaceChildren();
      options.inert = false;
      for (const {type, label, count} of [...groups.values()].sort((a, b) => b.count - a.count)) {
        const segment = document.createElement("span");
        segment.className = `v3-mix-segment type-${type}`;
        segment.style.flexGrow = count;
        bar.append(segment);
        const button = document.createElement("button");
        button.type = "button";
        button.className = `v3-mix-option type-${type}`;
        button.setAttribute("aria-pressed", String(activeType === type));
        const title = document.createElement("span");
        const total = document.createElement("strong");
        title.textContent = label;
        total.textContent = count.toLocaleString();
        button.append(title, total);
        button.addEventListener("click", () => {
          mix.querySelector("summary").focus();
          applyFilter("record_type", activeType === type ? "" : type);
        });
        options.append(button);
      }
    },
  };
}
