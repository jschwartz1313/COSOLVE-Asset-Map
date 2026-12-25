import { expect, test } from "@playwright/test";

const certificate = "/assets/new-river-community-college-suas-remote-pilot-ground-school/";

test("profiles group descriptions and focus without oversized headings or boxed tags", async ({ page }) => {
  await page.goto(certificate);
  await expect(page.locator(".detail-header h1")).toHaveCSS(
    "font-size", page.viewportSize().width <= 650 ? "27px" : "34px",
  );
  expect((await page.locator(".detail-header").boundingBox()).height).toBeLessThan(300);
  await expect(page.locator(".overview-section h2")).toHaveText("About this asset");
  await expect(page.locator(".overview-section"))
    .toContainText("formal college training pathway");
  await expect(page.locator(".focus-section"))
    .toContainText("Operations, maintenance, and sustainment");
  await expect(page.locator(".focus-section"))
    .toContainText("Training and experimentation");
  await expect(page.locator(".focus-section .tag-list")).toHaveCount(0);
  const supporting = page.locator(".supporting-disclosure");
  await expect(page.locator(".detail-page details")).toHaveCount(1);
  await expect(supporting).not.toHaveAttribute("open");
  await expect(page.locator(".classification-section")).toBeHidden();
  await supporting.locator("summary").press("Enter");
  await expect(supporting.getByText("Platform domains", { exact: true })).toBeVisible();
  await expect(page.locator(".location-section")).toContainText("Regional; no single site");
  await expect(page.getByRole("link", { name: "Visit website", exact: true })).toBeVisible();
  expect(await page.locator(".detail-page h2").allTextContents())
    .toEqual(["Contact and location", "About this asset", "Capabilities and uses"]);
});

test("short and detailed profiles wrap cleanly at desktop, tablet and phone sizes", async ({ page }, testInfo) => {
  for (const width of [320, 390, 768, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const slug of [
      "new-river-community-college-suas-remote-pilot-ground-school",
      "xelevate-leesburg-unmanned-systems-facility",
      "norfolk-intl",
    ]) {
      await page.goto(`/assets/${slug}/`);
      if (width <= 1100) {
        const pageBox = await page.locator(".detail-page").boundingBox();
        const available = await page.evaluate(() => document.documentElement.clientWidth);
        expect(Math.abs(pageBox.x - (available - pageBox.x - pageBox.width))).toBeLessThanOrEqual(1);
      }
      if (width <= 390 && slug.startsWith("new-river")) {
        expect((await page.locator(".detail-header").boundingBox()).height).toBeLessThan(300);
      }
      await page.locator(".supporting-disclosure summary").click();
      const emptyFields = await page.locator(".detail-page dl, .detail-page dd")
        .evaluateAll(elements => elements.filter(el => !el.textContent.trim())
          .map(el => el.previousElementSibling?.textContent.trim() || el.tagName));
      expect(emptyFields, `${slug} at ${width}px`).toEqual([]);
      const overflow = await page.locator(".detail-page h1, .detail-page h2, .detail-page p, .detail-page li, .detail-page dd, .detail-page summary")
        .evaluateAll(elements => elements.filter(el => el.getClientRects().length > 0
          && el.scrollWidth > el.clientWidth + 1).map(el => el.textContent));
      expect(overflow, `${slug} at ${width}px`).toEqual([]);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      if (slug.startsWith("new-river") && [390, 1280].includes(width)) {
        await page.screenshot({ path: testInfo.outputPath(`profile-${width}.png`), fullPage: true });
      }
    }
  }
});

test("contact and location appear before the overview without a long sidebar", async ({ page }) => {
  for (const width of [390, 768, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const slug of [
      "new-river-community-college-suas-remote-pilot-ground-school",
      "xelevate-leesburg-unmanned-systems-facility",
    ]) {
      await page.goto(`/assets/${slug}/`);
      const main = await page.locator(".detail-main").boundingBox();
      const details = await page.locator(".detail-sidebar").boundingBox();
      const contact = await page.locator(".contact-section").boundingBox();
      const location = await page.locator(".location-section").boundingBox();
      const supporting = await page.locator(".detail-supporting").boundingBox();
      expect(main.y).toBeGreaterThanOrEqual(details.y + details.height);
      expect(Math.abs(details.width - main.width)).toBeLessThan(2);
      expect(supporting.y).toBeGreaterThanOrEqual(main.y + main.height);
      if (width > 650) {
        expect(Math.abs(contact.y - location.y)).toBeLessThan(2);
        expect(location.x).toBeGreaterThanOrEqual(contact.x + contact.width);
      } else {
        expect(location.y).toBeGreaterThanOrEqual(contact.y + contact.height);
      }
    }
  }
});

test("testing and site-readiness information remain visible inside capabilities", async ({ page }) => {
  await page.goto("/assets/xelevate-leesburg-unmanned-systems-facility/");
  await expect(page.locator(".focus-section .test-specifications")).toContainText("66-acre");
  await expect(page.locator(".focus-section .test-specifications")).toContainText("This acreage does not describe a flight boundary");
  await expect(page.locator(".supporting-disclosure")).not.toHaveAttribute("open");
  await expect(page.getByRole("link", { name: "Operator specification source", exact: true })).toBeVisible();
  await page.goto("/assets/shenandoah-valley-aviation-technology-park/");
  await expect(page.locator(".focus-section .site-readiness-section")).toContainText("58 acres");
  await expect(page.locator(".focus-section .activity-section")).toBeVisible();
  await expect(page.locator(".detail-sidebar .site-readiness-section")).toHaveCount(0);
  expect(await page.locator(".detail-page h2").allTextContents())
    .toEqual(["Contact and location", "About this asset", "Capabilities and uses"]);
});

test("asset corrections have a separate bottom action outside classifications", async ({ page }) => {
  await page.goto(certificate);
  await expect(page.locator(".detail-sidebar .profile-update-link")).toHaveCount(0);
  await expect(page.locator(".classification-section a")).toHaveCount(0);
  const update = page.locator(".profile-actions .profile-update-link");
  await expect(update).toHaveText("Suggest an update");
  await expect(update).toHaveAttribute("href", `${certificate}suggest-update/`);
  const supporting = await page.locator(".detail-supporting").boundingBox();
  const action = await update.boundingBox();
  expect(action.y).toBeGreaterThanOrEqual(supporting.y + supporting.height);
  await update.click();
  await expect(page).toHaveURL(`${certificate}suggest-update/`);
  await expect(page.getByRole("heading", { name: "Suggest an update", exact: true })).toBeVisible();
});

test("directory entries have a continuous outline and single row dividers", async ({ page }, testInfo) => {
  for (const width of [320, 390, 768, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/directory/?portfolio=vipc");
    const list = page.locator(".directory-list");
    for (const side of ["top", "right", "bottom", "left"]) {
      await expect(list).toHaveCSS(`border-${side}-width`, "2px");
      await expect(list).toHaveCSS(`border-${side}-style`, "solid");
    }
    await expect(page.locator(".directory-row").first()).toHaveCSS("border-bottom-width", "2px");
    await expect(page.locator(".directory-row").last()).toHaveCSS("border-bottom-width", "0px");
    const row = await page.locator(".directory-row").first().boundingBox();
    const content = await page.locator(".directory-row-main").first().boundingBox();
    expect(content.x - row.x).toBeGreaterThanOrEqual(12);
    const truncatedTypes = await page.locator(".directory-classification .type-pill")
      .evaluateAll(elements => elements.filter(el => el.scrollWidth > el.clientWidth + 1).map(el => el.textContent));
    expect(truncatedTypes).toEqual([]);
    const squeezedTags = await page.locator(".directory-classification .affiliation-tag")
      .evaluateAll(elements => elements.filter(el => {
        const style = getComputedStyle(el);
        return el.clientHeight > Number.parseFloat(style.lineHeight) * 2
          + Number.parseFloat(style.paddingTop) + Number.parseFloat(style.paddingBottom) + 1;
      }).map(el => el.textContent));
    expect(squeezedTags).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    if ([390, 1280].includes(width)) {
      await page.screenshot({ path: testInfo.outputPath(`outlined-directory-${width}.png`), fullPage: true });
    }
  }
});

test("printing includes supporting details and restores the reader's open sections", async ({ page }) => {
  await page.goto(certificate);
  const supporting = page.locator(".supporting-disclosure");
  const sources = page.locator(".sources-section");
  await expect(supporting).not.toHaveAttribute("open");
  const before = await page.locator(".detail-page details").evaluateAll(elements => elements.map(el => el.open));
  await page.evaluate(() => window.dispatchEvent(new Event("beforeprint")));
  await expect(page.locator(".detail-page details:not([open])")).toHaveCount(0);
  await page.emulateMedia({ media: "print" });
  await expect(page.locator(".classification-section dl")).toBeVisible();
  await expect(sources.locator(".source-list")).toBeVisible();
  await expect(page.locator(".profile-update-link")).toBeHidden();
  await page.emulateMedia({ media: "screen" });
  await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
  expect(await page.locator(".detail-page details").evaluateAll(elements => elements.map(el => el.open))).toEqual(before);
});

test("supporting profile details remain accessible without JavaScript", async ({ browser, baseURL }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, baseURL });
  const page = await context.newPage();
  try {
    await page.goto(certificate);
    await page.locator(".supporting-disclosure summary").click();
    await expect(page.locator(".classification-section dl")).toBeVisible();
    await expect(page.locator(".source-list")).toBeVisible();
  } finally {
    await context.close();
  }
});

test("college course bookmarks open the institution and search shows the parent only", async ({ page }) => {
  await page.goto("/assets/blue-ridge-community-college-unmanned-systems-courses/");
  await expect(page).toHaveURL("/assets/blue-ridge-community-college/");
  await expect(page.getByRole("heading", { name: "Blue Ridge Community College", exact: true })).toBeVisible();
  await expect(page.locator(".overview-section")).toContainText("UMS 107 Remote Pilot Ground School");
  await page.goto("/map/?q=Blue%20Ridge%20Community%20College%20Unmanned%20Systems%20Courses");
  await expect(page.locator(".result-row h3")).toHaveText(["Blue Ridge Community College"]);
});
