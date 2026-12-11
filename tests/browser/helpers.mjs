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
    for (const { name, after } of corrections) {
      if (path === batches[start] || profiles.has(name)) {
        profiles.set(name, { ...profiles.get(name), ...after });
      }
    }
  }
  return [...profiles].map(([name, after]) => ({ name, after }));
}

export async function publicAssetCount(page) {
  const response = await page.request.get("/api/assets/?limit=1");
  expect(response.ok()).toBeTruthy();
  return (await response.json()).result_count;
}
