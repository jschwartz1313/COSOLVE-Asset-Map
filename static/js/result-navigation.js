import { sitePath } from "./geography.js?v=20261117-1";

const RESTORE_HASH = "#return-to-results";
const KEY = sitePath("/result-origin");
const pagePath = () => location.pathname + location.search;
const validSource = (url) => url.origin === location.origin &&
  ["/", "/map/", "/directory/"].some(path => url.pathname === sitePath(path));

function readOrigin() {
  try { return JSON.parse(sessionStorage.getItem(KEY)); }
  catch { return null; }
}

export function captureResultOrigin(event, link, position = {}) {
  if (event.defaultPrevented || event.button !== 0 || event.altKey || event.ctrlKey ||
      event.metaKey || event.shiftKey || (link.target && link.target !== "_self")) return;
  const target = new URL(link.href);
  if (target.origin !== location.origin || !target.pathname.startsWith(sitePath("/assets/"))) return;

  const origin = { ...position, source: pagePath(), target: target.pathname, windowY: window.scrollY };
  history.replaceState({ ...history.state, resultOrigin: origin }, "");
  try { sessionStorage.setItem(KEY, JSON.stringify(origin)); } catch { /* Browser Back still works. */ }
}

export function resultReturnLink() {
  const origin = readOrigin();
  if (origin?.target !== location.pathname || !document.referrer) return null;
  const source = new URL(document.referrer);
  if (!validSource(source) || source.pathname + source.search !== origin.source) return null;
  source.hash = RESTORE_HASH;
  return source.href;
}

export function restoreResultOrigin() {
  let origin = history.state?.resultOrigin;
  if (location.hash === RESTORE_HASH) {
    origin = readOrigin();
    history.replaceState({ ...history.state, resultOrigin: origin }, "", pagePath());
  }
  return origin?.source === pagePath() ? origin : null;
}
