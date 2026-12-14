import { expect, test } from "@playwright/test";

test("practical-use searches find the relevant facilities and suppliers", async ({ page }) => {
  for (const [query, name] of [
    ["jib crane", "ODU Maritime Autonomous Systems Test Site"],
    ["AL1000", "Blue Vigil"],
    ["crashworthiness", "NASA Langley Landing and Impact Research Facility"],
    ["sensor degradation", "Global Center for Automotive Performance Simulation"],
  ]) {
    await page.goto(`/directory/?q=${encodeURIComponent(query)}`);
    await expect(page.locator(".directory-row")).toContainText([name]);
  }
});

test("historical corridor evidence and a published business contact remain distinct", async ({ page }) => {
  await page.goto("/assets/longbow-unmanned-systems-research-and-test-center/");
  await expect(page.locator(".activity-section")).toContainText("2021");
  await expect(page.locator(".activity-section")).toContainText("No current service");
  await expect(page.locator(".activity-section")).not.toContainText("Active");
  await expect(page.locator(".detail-sidebar").getByRole("link", { name: "info@thelongbowgroup.com" }))
    .toHaveAttribute("href", "mailto:info@thelongbowgroup.com");
  await expect(page.locator(".detail-sidebar")).toContainText("2025 NASA award");
  await expect(page.locator(".detail-sidebar")).toContainText("901-336-6551");
});

test("new testing profiles fit desktop and mobile", async ({ page }, testInfo) => {
  test.setTimeout(120_000);
  const profiles = [
    ["nasa-langley-landing-and-impact-research-facility", "crash-test"],
    ["virginia-tech-stability-wind-tunnel", "aeroacoustic"],
    ["global-center-for-automotive-performance-simulation", "high-fidelity tire models"],
    ["nasa-wallops-uas-test-and-integration-facility", "bench checkout"],
  ];
  for (const [slug, use] of profiles) {
    await page.goto(`/assets/${slug}/`);
    await expect(page.locator(".overview-section")).toContainText(use);
    await expect(page.locator(".test-specifications")).toContainText("Testing and access");
    await expect(page.getByRole("link", {name:"Operator specification source", exact:true}))
      .toHaveAttribute("href", /^https:\/\//);
    const overflow = await page
      .locator("h1, .detail-main p, .test-spec-list dd, .detail-sidebar dd")
      .evaluateAll(elements => elements
        .filter(el => el.scrollWidth > el.clientWidth + 1)
        .map(el => el.textContent));
    expect(overflow).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(page.viewportSize().width);
  }
  await page.screenshot({
    path: testInfo.outputPath("testing-profiles-light.png"),
    fullPage: true, animations: "disabled",
  });
});

test("Luray preserves its historical listing without offering unsupported test specifications", async ({ page }) => {
  await page.goto("/assets/xelevate-luray-mountain-range/");
  await expect(page.locator("main")).toContainText("Current access and operating limits are unconfirmed");
  await expect(page.locator(".overview-section")).toContainText("does not establish that the site closed");
  await expect(page.locator(".test-specifications")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Open contact information" }))
    .toHaveAttribute("href", "https://xelevateus.com/contact/");
  await page.goto("/test-sites/?access=commercial");
  await expect(page.getByRole("heading", { name: "Xelevate Leesburg Unmanned Systems Facility" }))
    .toBeVisible();
  await expect(page.getByRole("heading", { name: "Xelevate Luray Mountain Range" })).toHaveCount(0);
});
