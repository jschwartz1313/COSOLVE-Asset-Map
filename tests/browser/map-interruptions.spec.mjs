import { expect, test } from "@playwright/test";

const airspaceView = "/map/?map_layers=assets,state,controlled-airspace&map_layers_v=5";

test("an unavailable state outline can be retried without losing the results", async ({ page }) => {
  await page.route("**/virginia-state-boundary.geojson*", route => route.fulfill({ status: 503 }), { times: 1 });
  await page.goto("/map/");
  await expect(page.locator(".result-row").first()).toBeVisible();
  await expect(page.locator("#map-status")).toContainText(/boundary could not be loaded/i);
  await expect(page.locator('[data-legend-toggle="state-boundary-toggle"]')).toBeHidden();
  await page.locator(".map-layers > summary").click();
  const toggle = page.locator("#state-boundary-toggle");
  await expect(toggle).not.toBeChecked();
  await toggle.check();
  await expect(page.locator(".leaflet-state-boundary-pane path").first()).toBeAttached();
  await expect(page.locator("#map-status")).toBeHidden();
});

test("a stalled overlay times out and can be loaded again", async ({ page }) => {
  await page.clock.install();
  await page.addInitScript(() => {
    const fetch = window.fetch.bind(window);
    window.fetch = (url, options) => {
      if (!String(url).includes("virginia-surface-controlled-airspace")) return fetch(url, options);
      window.fetch = fetch;
      return new Promise((_, reject) => {
        options.signal?.addEventListener("abort", () => reject(options.signal.reason));
      });
    };
  });
  await page.goto(airspaceView);
  const toggle = page.locator("#controlled-airspace-toggle");
  await expect(toggle).toBeDisabled();
  await expect(page.locator(".result-row").first()).toBeVisible();
  await page.clock.fastForward(31_000);
  await expect(toggle).toBeEnabled();
  await expect(toggle).not.toBeChecked();
  await expect(page.locator("#map-status")).toContainText("airspace could not be loaded");
  await page.locator(".map-layers > summary").click();
  await toggle.check();
  await expect(page.locator(".leaflet-controlled-airspace-pane path")).toHaveCount(33);
  await expect(page.locator("#map-status")).toBeHidden();
});

test("an empty layer does not appear as ready in the legend", async ({ page }) => {
  await page.route("**/virginia-state-boundary.geojson*", route => route.fulfill({
    json: { type: "FeatureCollection", features: [] },
  }));
  await page.goto("/map/");
  await expect(page.locator("#map-status")).toContainText(/boundary could not be loaded/i);
  await expect(page.locator("#state-boundary-toggle")).not.toBeChecked();
  await expect(page.locator('[data-legend-toggle="state-boundary-toggle"]')).toBeHidden();
});

test("a late overlay response cannot change a newer history entry", async ({ page }) => {
  await page.addInitScript(() => {
    const fetch = window.fetch.bind(window);
    window.fetch = (url, options) => {
      if (!String(url).includes("virginia-surface-controlled-airspace")) return fetch(url, options);
      // Even a response that finished downloading before abort must not be drawn.
      return new Promise(resolve => {
        window.releaseOverlay = async () => {
          const data = await (await fetch(url)).json();
          resolve({ ok: true, json: async () => data });
        };
      });
    };
  });
  await page.goto("/map/");
  await expect(page.locator(".result-row").first()).toBeVisible();
  await page.locator(".map-layers > summary").click();
  await page.evaluate(url => {
    history.pushState({}, "", url);
    window.dispatchEvent(new PopStateEvent("popstate"));
  }, airspaceView);
  const toggle = page.locator("#controlled-airspace-toggle");
  await expect(toggle).toBeDisabled();
  await page.goBack();
  await expect(toggle).not.toBeChecked();
  await page.evaluate(() => window.releaseOverlay());
  await expect(toggle).toBeEnabled();
  await expect(page.locator(".leaflet-controlled-airspace-pane path")).toHaveCount(0);
});

test("denied clipboard access offers the selected link instead of a false success", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: async () => { throw new Error("Denied"); } },
    });
    document.execCommand = () => false;
  });
  await page.goto("/map/?q=airport");
  await expect(page.locator(".result-row").first()).toBeVisible();
  await page.locator(".map-actions > summary").click();
  await page.locator("#copy-view-link").click();
  await expect(page.locator("#copy-view-link")).not.toHaveText("Link copied");
  const field = page.getByRole("textbox", { name: "Map view link" });
  await expect(field).toBeFocused();
  await expect(field).toHaveValue(/q=airport/);
  expect(await field.evaluate(el => el.selectionEnd - el.selectionStart === el.value.length)).toBe(true);
});

const radiusQuery = new URLSearchParams({ map_analysis: "radius|36.9,-76.3,25" });

test("clearing a restored search area survives reload", async ({ page }) => {
  await page.goto(`/map/?q=airport&${radiusQuery}`);
  await expect(page.locator("#analysis-status")).toContainText("within 25 miles");
  await page.locator(".map-analysis > summary").click();
  await page.locator("#clear-analysis").click();
  await page.reload();
  await expect(page.locator(".result-row").first()).toBeVisible();
  await expect(page.locator("#analysis-status")).toHaveText("");
  await expect(page.locator("input[name=q]")).toHaveValue("airport");
});

test("signing back in after a filter change retains both the filter and area", async ({ page }) => {
  await page.goto(`/map/?${radiusQuery}`);
  await expect(page.locator("#analysis-status")).toContainText("within 25 miles");
  await page.route("**/api/assets.geojson*", route => route.continue({
    url: new URL("/saved-views/", route.request().url()).href,
  }));
  if (await page.locator(".filter-open").isVisible()) await page.locator(".filter-open").click();
  await page.locator("input[name=q]").fill("airport");
  await page.locator("#asset-filters button[type=submit]").click();
  const link = page.locator("#result-list").getByRole("link", { name: "Sign in" });
  const next = new URL(await link.getAttribute("href"), page.url()).searchParams.get("next");
  const query = new URL(next, page.url()).searchParams;
  expect(query.get("q")).toBe("airport");
  expect(query.get("map_analysis")).toMatch(/^radius\|36\.90*,-76\.30*,25$/);
});

test("mobile filter keyboard navigation stays inside and resets on resize", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto("/map/");
  await page.locator(".filter-open").click();
  const close = page.locator(".filter-close");
  await expect(close).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(page.locator("#asset-filters button[type=reset]")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(close).toBeFocused();
  await page.setViewportSize({ width: 1152, height: 700 });
  await expect(page.locator(".filter-open")).toBeHidden();
  await page.setViewportSize({ width: 360, height: 640 });
  await expect(page.locator(".filter-open")).toHaveAttribute("aria-expanded", "false");
  await expect(page.locator("#asset-filters-panel")).toHaveAttribute("inert", "");
});

test("compound links keep both domain selections on the map and in the directory", async ({ page }) => {
  const domains = ["advanced-air-mobility", "unmanned-aircraft-systems"];
  for (const path of ["/map/", "/directory/"]) {
    await page.goto(`${path}?domain=${domains.join(",")}`);
    const checked = page.locator("input[name=domain]:checked");
    await expect(checked).toHaveCount(2);
    expect(await checked.evaluateAll(fields => fields.map(field => field.value).sort())).toEqual(domains);
    if (await page.locator(".filter-open").isVisible()) await page.locator(".filter-open").click();
    await page.locator("#asset-filters button[type=submit], #directory-filters button[type=submit]").click();
    await expect(page).toHaveURL(/domain=.+&domain=/);
    expect(new URL(page.url()).searchParams.getAll("domain").sort()).toEqual(domains);
  }
});
