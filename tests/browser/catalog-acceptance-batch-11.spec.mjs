import { expect, test } from "@playwright/test";

test("ANRA uses the filed Chantilly office and a direct platform inquiry", async ({ page, request }) => {
  await page.goto("/assets/anra-technologies/");
  await expect(page.locator("main")).toContainText("25050 Riding Plaza, Suite 130-190");
  await expect(page.getByRole("link", { name: "Open contact information" }))
    .toHaveAttribute("href", "https://www.anratechnologies.com/home/request-platform-demo/");
  const response = await request.get("/api/assets.geojson?q=ANRA%20Technologies");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const anra = features.find(({ properties }) => properties.slug === "anra-technologies");
  expect(anra.geometry.coordinates).toEqual([-77.521181, 38.924379]);
});

test("Amherst county evidence does not imply a named operator or location", async ({ page, request }) => {
  await page.goto("/assets/amherst-county-fire-and-ems-drone-program/");
  await expect(page.getByRole("heading", { name: "Amherst County UAS Capability" })).toBeVisible();
  await expect(page.locator("main")).toContainText("operating department and current use have not been confirmed");
  const response = await request.get("/api/assets.geojson?q=Amherst%20County%20UAS%20Capability");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const amherst = features.find(({ properties }) => properties.slug === "amherst-county-fire-and-ems-drone-program");
  expect(amherst.geometry).toBeNull();
});
