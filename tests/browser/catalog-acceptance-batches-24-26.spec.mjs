import { expect, test } from "@playwright/test";

test("grant recipients stay searchable without invented points or missions", async ({ page }) => {
  const response = await page.request.get("/api/assets.geojson");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const points = new Map(features.map(f => [f.properties.slug, f.geometry]));
  for (const recipient of ["southampton-county", "town-of-chilhowie", "town-of-chincoteague", "town-of-new-market"]) {
    const slug = `${recipient}-first-responder-uas-capability`;
    expect(points.get(slug), slug).toBeNull();
    await page.goto(`/assets/${slug}/`);
    await expect(page.locator(".focus-section")).toContainText("Public safety and emergency response");
    await expect(page.locator(".focus-section")).not.toContainText("Surveying and mapping");
    await expect(page.locator(".contact-section")).not.toContainText("DCJS");
  }
  expect(points.get("smyth-county-first-responder-uas-capability").coordinates).toEqual([-81.530061, 36.827024]);
  await page.goto("/directory/?q=Smyth%20County");
  await expect(page.locator(".directory-row").filter({ hasText: "Smyth County Sheriff's Office Drone Program" })).toHaveCount(1);
});

test("the U.S. contact office is distinct from a proposed development site", async ({ page }) => {
  await page.goto("/assets/subsea-craft-virginia-beach-operations/");
  await expect(page.locator(".location-section")).toContainText("160 Newtown Road");
  await expect(page.locator(".location-section dd")).not.toContainText(["2517 Squadron Court"]);
  await expect(page.locator("main")).toContainText("2517 Squadron Court");
  await expect(page.locator("main")).not.toContainText("No specific Virginia facility address");
});

test("published administrative routes replace generic reports and dispatch numbers", async ({ page }) => {
  const contact = page.locator(".contact-section");
  await page.goto("/assets/staunton-police-department-uas-program/");
  await expect(contact).toContainText("540-332-3845");
  await expect(contact).not.toContainText("540-332-3842");
  await page.goto("/assets/robin-radar-usa-sterling-operations-center/");
  await expect(contact.locator('a[href="mailto:info.USA@robinradar.com"]')).toBeVisible();
  await page.goto("/assets/sentinel-robotic-solutions/");
  await expect(contact.locator('a[href="https://www.srsgrp.com/"]')).toBeVisible();
  await expect(contact.locator('a[href="mailto:info@srsgrp.com"]')).toBeVisible();
  await page.goto("/assets/radford-university-unmanned-aerial-systems-minor/");
  await expect(contact.locator('a[href="mailto:registrar@radford.edu"]')).toBeVisible();
  await page.goto("/assets/radford-university-first-responder-uas-capability/");
  await expect(contact.locator('a[href="mailto:police@radford.edu"]')).toBeVisible();
  await expect(page.locator(".overview-section")).toContainText("does not name the operating unit");
});

test("older reports are not used as profile contact destinations", async ({ page }) => {
  const routes = [
    ["richmond-police-suav-program", "https://rva.gov/police/police-faqs"],
    ["roanoke-county-fire-and-rescue-drone-program", "https://www.roanokecountyva.gov/Directory.aspx?DID=21"],
    ["southwest-virginia-drone-soccer-program", "https://www.swcenter.edu/contact/"],
    ["torc-robotics", "https://torc.ai/about-us/blacksburg/"],
  ];
  for (const [slug, url] of routes) {
    await page.goto(`/assets/${slug}/`);
    await expect(page.locator(".contact-section").getByRole("link", { name: "Open contact information" }))
      .toHaveAttribute("href", url);
  }
});
