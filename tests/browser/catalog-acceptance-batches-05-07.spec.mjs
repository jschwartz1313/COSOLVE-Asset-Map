import { expect, test } from "@playwright/test";

test("consolidated records keep their links and searchable names", async ({ page }) => {
  for (const [oldSlug, newSlug, alias] of [
    ["nasa-langley-uas-test-range", "nasa-langley-certain", "NASA Langley UAS Test Range"],
    ["norfolk-state-tactical-autonomy-research-program", "norfolk-state-university", "Norfolk State Tactical Autonomy Research Program"],
    ["vcu-arvl-robotic-drone-system", "vcu-autonomous-robots-and-vehicles-laboratory", "VCU ARVL Robotic Drone System"],
  ]) {
    await page.goto(`/assets/${oldSlug}/`);
    await expect(page).toHaveURL(`/assets/${newSlug}/`);
    await page.goto(`/directory/?q=${encodeURIComponent(alias)}`);
    await expect(page.locator(`.directory-row a[href="/assets/${newSlug}/"]`).first()).toBeVisible();
    await expect(page.locator(`.directory-row a[href="/assets/${oldSlug}/"]`)).toHaveCount(0);
  }
});

test("ODU lab uses the published director contact instead of the facility page", async ({ page }) => {
  await page.goto("/assets/odu-unmanned-and-autonomous-vehicle-laboratory/");
  const contact = page.getByRole("link", { name: "Open contact information" });
  await expect(contact).toHaveAttribute("href", "https://www.odu.edu/directory/drew-landman");
});
