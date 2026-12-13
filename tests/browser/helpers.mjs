import { expect } from "@playwright/test";
import { readFileSync } from "node:fs";

// Keep the cohort from the original batch, but verify the last approved copy
// for each field, independently of the database the browser is exercising.
export function currentProfiles(batch) {
  const root = new URL("../../", import.meta.url);
  const ledger = readFileSync(new URL("release.sh", root), "utf8");
  const batches = [...ledger.matchAll(/^python manage\.py apply_catalog_corrections --corrections (data\/\S+\.json)$/gm)]
    .map(match => match[1]);
  const start = batches.indexOf("data/" + batch);
  if (start < 0) throw new Error("Missing release batch: " + batch);
  const profiles = new Map();
  for (const path of batches.slice(start)) {
    const { corrections } = JSON.parse(readFileSync(new URL(path, root)));
    for (const { name, after, archive_out_of_scope } of corrections) {
      if (path === batches[start] || profiles.has(name)) {
        const prior = profiles.get(name);
        profiles.set(name, {
          name,
          after: { ...prior?.after, ...after },
          archived: Boolean(prior?.archived || archive_out_of_scope),
        });
      }
    }
  }
  return [...profiles.values()];
}

export async function expectContactRoute(page, expectedURL) {
  const links = page.locator(".contact-section a[target='_blank']");
  await expect(links.first()).toBeVisible();
  const destinations = await links.evaluateAll(elements => elements.map(el => el.href));
  const normalize = url => /[?#]/.test(url) ? url : url.replace(/\/+$/, "");
  const unique = destinations.map(normalize);
  expect(new Set(unique).size).toBe(unique.length);
  if (expectedURL) expect(unique).toContain(normalize(expectedURL));
}

export async function publicAssetCount(page) {
  const response = await page.request.get("/api/assets/?limit=1");
  expect(response.ok()).toBeTruthy();
  return (await response.json()).result_count;
}
