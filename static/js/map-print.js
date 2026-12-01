const timeoutMs = 8000;
const nativeWarning = "Map omitted: the full print map was not ready. Cancel and use Print / save PDF in the map actions.";

function waitForPaint(deadline) {
  return new Promise((resolve) => {
    let frame;
    const timer = setTimeout(() => { cancelAnimationFrame(frame); resolve(false); }, deadline - performance.now());
    frame = requestAnimationFrame(() => {
      frame = requestAnimationFrame(() => { clearTimeout(timer); resolve(true); });
    });
  });
}

export function bindMapPrint({ root, map, button, legend, populatePrintReport, layerState, selection }) {
  const container = map.getContainer();
  const media = window.matchMedia("print");
  const dialog = document.createElement("dialog");
  dialog.className = "map-print-progress";
  dialog.setAttribute("aria-label", "Print map");
  const message = document.createElement("p");
  message.setAttribute("role", "status");
  const dismiss = document.createElement("button");
  dismiss.type = "button";
  dismiss.className = "button secondary";
  dialog.append(message, dismiss);
  document.body.append(dialog);
  let session = null;

  function begin() {
    if (session) return session;
    map.stop();
    session = {
      center: map.getCenter(), zoom: map.getZoom(), selection: selection(), legend: legend.open,
      x: window.scrollX, y: window.scrollY, focus: document.activeElement, enteredPrint: false,
    };
    root.classList.add("map-print-sizing");
    legend.open = true;
    map.invalidateSize({ animate: false });
    map.setView(session.center, session.zoom, { animate: false });
    return session;
  }

  function restore() {
    if (!session) return;
    const previous = session;
    session = null;
    dialog.close();
    root.classList.remove("map-print-sizing");
    delete container.dataset.printWarning;
    legend.open = previous.legend;
    map.invalidateSize({ animate: false });
    map.setView(previous.center, previous.zoom, { animate: false });
    previous.focus?.focus({ preventScroll: true });
    window.scrollTo(previous.x, previous.y);
  }

  function state() {
    if (selection() !== session.selection) return "failed";
    if (container.querySelector(".leaflet-cluster-anim") || container.classList.contains("leaflet-zoom-anim")) return "pending";
    return layerState();
  }

  function cancel() {
    restore();
    dialog.close();
  }
  dismiss.addEventListener("click", cancel);
  dialog.addEventListener("keydown", (event) => {
    if (event.key === "Escape") event.stopPropagation();
  });
  dialog.addEventListener("cancel", (event) => { event.preventDefault(); cancel(); });

  button.addEventListener("click", async () => {
    if (session) return;
    const job = begin();
    message.textContent = "Preparing the map for print...";
    dismiss.textContent = "Cancel";
    dialog.showModal();
    const deadline = performance.now() + timeoutMs;
    while (session === job && !job.enteredPrint) {
      const status = state();
      if (status === "failed" || performance.now() >= deadline) break;
      if (status === "ready" && await waitForPaint(deadline) && session === job && !job.enteredPrint && state() === "ready") {
        job.painted = true;
        dialog.close();
        populatePrintReport();
        try { await window.print(); }
        finally { if (session === job && !job.enteredPrint) restore(); }
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
    if (session !== job || job.enteredPrint) return;
    restore();
    message.textContent = "Map not printed. The basemap or a selected layer could not be prepared. Check the connection or choose another basemap, then try again.";
    dismiss.textContent = "Close";
    dialog.showModal();
  });

  window.addEventListener("beforeprint", () => {
    begin().enteredPrint = true;
    dialog.close();
    populatePrintReport();
    // Native print cannot await requests. Never present partial coverage as a map.
    if (state() !== "ready" || (!session.painted && container.querySelector("canvas"))) {
      container.dataset.printWarning = nativeWarning;
    }
    else delete container.dataset.printWarning;
  });
  window.addEventListener("afterprint", restore);
  media.addEventListener("change", ({ matches }) => {
    if (!matches && session?.enteredPrint) restore();
  });
}
