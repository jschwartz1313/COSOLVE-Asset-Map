import { resultReturnLink } from "./result-navigation.js?v=20261203-1";

const breadcrumb = document.querySelector("[data-results-return]");
const returnLink = resultReturnLink();
if (breadcrumb && returnLink) {
  breadcrumb.href = returnLink;
  breadcrumb.textContent = "Back to results";
}

const disclosures = [...document.querySelectorAll(".detail-page details")];
let printState;

window.addEventListener("beforeprint", () => {
  if (printState) return;
  printState = disclosures.map((details) => details.open);
  for (const details of disclosures) details.open = true;
});

window.addEventListener("afterprint", () => {
  if (!printState) return;
  disclosures.forEach((details, index) => { details.open = printState[index]; });
  printState = undefined;
});
