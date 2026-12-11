import { expect, test } from "@playwright/test";

test("CACI uses the newer SEC office address rather than its former address", async ({ page, request }) => {
  await page.goto("/assets/caci-international/");
  await expect(page.locator("main")).toContainText("11487 Sunset Hills Road");
  await expect(page.locator("main")).toContainText("not a confirmed Virginia production or test facility");
  const response = await request.get("/api/assets.geojson?q=CACI%20International");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const caci = features.find(({ properties }) => properties.slug === "caci-international");
  expect(caci?.geometry?.coordinates).toEqual([-77.344781, 38.95223]);
});

test("a replacement grant alone does not create an operating location", async ({ page, request }) => {
  await page.goto("/assets/buchanan-county-first-responder-uas-capability/");
  await expect(page.locator("main")).toContainText("the operating department and current use are unconfirmed");
  const response = await request.get("/api/assets.geojson?q=Buchanan%20County");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const county = features.find(({ properties }) => properties.slug === "buchanan-county-first-responder-uas-capability");
  expect(county?.geometry).toBeNull();
});

test("Charles City links to the actual Sheriff's Office", async ({ page }) => {
  await page.goto("/assets/charles-city-county-sheriffs-office-drone-operations-team/");
  await expect(page.getByRole("link", { name: "Visit website" }))
    .toHaveAttribute("href", "https://www.charlescityva.us/m/directory/department?did=20");
});

test("the Hampton Roads chapter has its own public membership contact", async ({ page }) => {
  await page.goto("/assets/auvsi-hampton-roads-chapter/");
  await expect(page.getByRole("link", { name: "info@hrauvsi.org" }))
    .toHaveAttribute("href", "mailto:info@hrauvsi.org");
});

test("Chesterfield has distinct countywide and Fire and EMS programs", async ({ page }) => {
  await page.goto("/assets/chesterfield-police-drone-as-first-responder-program/");
  await expect(page.getByRole("heading", { name: "Chesterfield County Drone as First Responder Program", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "PDDFRAdmin@Chesterfield.gov" }))
    .toHaveAttribute("href", "mailto:PDDFRAdmin@Chesterfield.gov");
  await page.goto("/assets/chesterfield-fire-and-ems-suas-program/");
  await expect(page.locator("main")).toContainText("distinct from the county's multiagency Drone as First Responder initiative");
});
