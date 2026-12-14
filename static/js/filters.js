export function filterPickerIsOpen() {
  return CSS.supports("selector(select:open)") && Boolean(document.querySelector(".filter-select select:open"));
}

export function bindFilterDrawer(root, { alwaysDrawer = false } = {}) {
  const panel = root.querySelector(".filters-panel");
  const openButton = root.querySelector(".filter-open");
  const closeButton = root.querySelector(".filter-close");
  const compactLayout = window.matchMedia("(max-width: 880px)");
  const usesDrawer = () => alwaysDrawer || compactLayout.matches;
  let isOpen = false;

  function syncAccessibility() {
    openButton?.setAttribute("aria-expanded", String(isOpen));
    if (usesDrawer()) {
      if (isOpen) panel.removeAttribute("inert");
      else panel.setAttribute("inert", "");
      panel.setAttribute("aria-hidden", String(!isOpen));
    } else {
      panel.removeAttribute("inert");
      panel.removeAttribute("aria-hidden");
    }
  }

  function openDrawer() {
    isOpen = true;
    panel.classList.add("is-open");
    syncAccessibility();
    closeButton?.focus();
  }

  function closeDrawer({ restoreFocus = false } = {}) {
    isOpen = false;
    panel.classList.remove("is-open");
    syncAccessibility();
    if (restoreFocus && usesDrawer()) openButton?.focus();
  }

  openButton?.addEventListener("click", () => {
    if (alwaysDrawer && isOpen) closeDrawer({ restoreFocus: true });
    else openDrawer();
  });
  closeButton?.addEventListener("click", () => closeDrawer({ restoreFocus: true }));
  panel.addEventListener("keydown", (event) => {
    if (!isOpen || !compactLayout.matches || event.key !== "Tab" || event.defaultPrevented) return;
    const last = panel.querySelector('button[type="reset"]');
    if (event.shiftKey && event.target === closeButton) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && event.target === last) {
      event.preventDefault();
      closeButton.focus();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && isOpen && !filterPickerIsOpen()) {
      event.preventDefault();
      closeDrawer({ restoreFocus: true });
    }
  });
  compactLayout.addEventListener("change", () => {
    if (alwaysDrawer) syncAccessibility();
    else closeDrawer({ restoreFocus: panel.contains(document.activeElement) });
  });
  syncAccessibility();
  return closeDrawer;
}

export function bindFilterSelects(form) {
  // Preserve native keyboard/mobile pickers while allowing the visible value to wrap.
  const fields = [...form.querySelectorAll(".filter-select select")].map((select) => {
    const wrapper = select.closest(".filter-select");
    const value = form.ownerDocument.createElement("span");
    value.className = "filter-select-value";
    value.setAttribute("aria-hidden", "true");
    wrapper.append(value);
    wrapper.classList.add("is-enhanced");
    return { select, wrapper, value };
  });
  function update() {
    for (const { select, wrapper, value } of fields) {
      const label = select.selectedOptions[0]?.label || "";
      value.textContent = label;
      wrapper.title = label;
    }
  }
  form.addEventListener("change", update);
  form.addEventListener("input", update);
  form.addEventListener("reset", () => queueMicrotask(update));
  form.ownerDocument.defaultView?.addEventListener("pageshow", update);
  update();
  return update;
}

export function bindFilterIndicators(form) {
  const updateSelects = bindFilterSelects(form);
  function update() {
    updateSelects();
    let activeCount = 0;
    for (const element of form.elements) {
      if (!element.name || ["submit", "reset"].includes(element.type)) continue;
      if (element.type === "checkbox") activeCount += Number(element.checked);
      else activeCount += Number(Boolean(element.value.trim()));
    }
    const activeBadge = form.querySelector("[data-active-filter-count]");
    if (activeBadge) {
      activeBadge.textContent = String(activeCount);
      activeBadge.hidden = activeCount === 0;
    }
    for (const badge of form.querySelectorAll("[data-filter-count-for]")) {
      const name = badge.dataset.filterCountFor;
      const count = form.querySelectorAll(`[name="${CSS.escape(name)}"]:checked`).length;
      badge.textContent = String(count);
      badge.hidden = count === 0;
      if (count) badge.closest("details").open = true;
    }
  }

  form.addEventListener("change", update);
  form.addEventListener("input", update);
  update();
  return update;
}

export function withoutFilterValue(params, name, value) {
  const next = new URLSearchParams();
  for (const [entryName, entryValue] of params) {
    if (entryName === name && entryValue === value) continue;
    next.append(entryName, entryValue);
  }
  return next;
}
