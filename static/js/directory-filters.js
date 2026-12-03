import { bindFilterSelects } from "./filters.js?v=20261021-2";
import { captureResultOrigin, restoreResultOrigin } from "./result-navigation.js?v=20261203-1";

const form = document.querySelector("#directory-filters");
if (form) bindFilterSelects(form);

const results = document.querySelector(".directory-list");
results?.addEventListener("click", event => {
  const link = event.target.closest("a[data-results-profile]");
  if (link) captureResultOrigin(event, link);
});

const origin = restoreResultOrigin();
if (origin && results) {
  const link = [...results.querySelectorAll("h3 a[data-results-profile]")]
    .find(candidate => candidate.pathname === origin.target);
  link?.focus({ preventScroll: true });
  window.scrollTo(0, origin.windowY);
}
