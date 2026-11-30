import {expect, test} from '@playwright/test';

test.skip(!process.env.COSOLVE_MULTISTATE_QA_USERNAME || !process.env.COSOLVE_MULTISTATE_QA_PASSWORD,
  'Requires the isolated owner preview account.');

async function enterExplorer(page) {
  await page.goto('/login/');
  await page.locator('input[name="login"]').fill(process.env.COSOLVE_MULTISTATE_QA_USERNAME);
  await page.locator('input[name="password"]').fill(process.env.COSOLVE_MULTISTATE_QA_PASSWORD);
  await page.getByRole('button', {name:'Sign in', exact:true}).click();
  await page.getByRole('button', {name:'3.0', exact:true}).click();
  await expect(page.locator('body')).toHaveClass(/\bis-v3\b/);
  await ready(page);
}

async function ready(page) {
  await expect(page.locator('[data-map-app]')).toHaveAttribute('aria-busy', 'false');
}

async function fits(page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(await page.locator('h1,h2,h3,.button,.v3-presets button,.experience-switch button')
    .evaluateAll(elements => elements.filter(element => element.getClientRects().length
      && element.scrollWidth > element.clientWidth + 2).map(element => element.textContent))).toEqual([]);
}

test('explorer layout is separate and preserves state, query and selected basemap on switch', async ({page}, info) => {
  await enterExplorer(page);
  await expect(page.getByRole('radio', {name:'Street', exact:true})).toBeChecked();
  await expect.poll(() => page.locator('.leaflet-tile-loaded').evaluateAll(tiles =>
    tiles.some(tile => Number(getComputedStyle(tile).opacity) >= 0.99))).toBe(true);
  const boxes = await page.locator('.map-tools > button, .map-tools > details > summary')
    .evaluateAll(controls => controls.map(control => control.getBoundingClientRect().toJSON()));
  for (let i = 1; i < boxes.length; i++) expect(boxes[i - 1].right).toBeLessThan(boxes[i].left);
  const legend = await page.locator('.map-legend').boundingBox();
  const basemaps = await page.locator('.basemap-picker').boundingBox();
  expect(legend.y + legend.height).toBeLessThan(basemaps.y);
  await fits(page);
  await page.screenshot({path:info.outputPath('explorer.png'), animations:'disabled'});
  await page.getByRole('combobox', {name:'State inventory'}).selectOption('ohio');
  await expect(page).toHaveURL(/\/states\/ohio\/map\//);
  await ready(page);
  await expect(page.getByRole('radio', {name:'Street', exact:true})).toBeChecked();
  await page.goto('/states/ohio/map/?q=airport&map_basemap=topo');
  await ready(page);
  await expect(page.getByRole('searchbox', {name:'Search assets'})).toHaveValue('airport');
  for (const [name, design] of [['2.0', /is-v2/], ['Current', /map-page/]]) {
    await page.getByRole('button', {name, exact:true}).click();
    await ready(page);
    await expect(page.locator('body')).toHaveClass(design);
    await expect(page.locator('[data-explorer-v3]')).toHaveCount(0);
    await expect(page.locator('link[href*="experience-v3.css"]')).toHaveCount(0);
    await expect(page).toHaveURL(/\/states\/ohio\/map\/\?q=airport&map_basemap=topo/);
    await expect(page.getByRole('radio', {name:'Topo', exact:true})).toBeChecked();
    await fits(page);
  }
});

test('search, quick lenses, breakdown and filters use the same applied inventory', async ({page}) => {
  await enterExplorer(page);
  const mix = page.locator('[data-v3-mix]');
  await mix.locator('summary').click();
  const counts = await mix.locator('button strong').allTextContents();
  const resultCount = Number(await page.locator('#result-count').innerText());
  expect(counts.reduce((total, count) => total + Number(count.replaceAll(',', '')), 0)).toBe(resultCount);
  await mix.getByRole('button', {name:/^Infrastructure /}).click();
  await expect(page).toHaveURL(/record_type=infrastructure/);
  await ready(page);
  await expect(mix.getByRole('button', {name:/^Infrastructure /})).toHaveAttribute('aria-pressed', 'true');
  await mix.getByRole('button', {name:/^Infrastructure /}).click();
  await expect(page).not.toHaveURL(/record_type=/);
  await ready(page);
  await mix.locator('summary').click();
  const search = page.getByRole('searchbox', {name:'Search assets'});
  await search.fill('airport');
  await search.press('Enter');
  await expect(page).toHaveURL(/q=airport/);
  await ready(page);
  await expect(page.locator('#result-count')).not.toHaveText(String(resultCount));
  await page.getByRole('button', {name:'Test sites', exact:true}).click();
  await expect(page).toHaveURL(/q=airport.*purpose=testing/);
  await ready(page);
  await expect(page.getByRole('button', {name:'Test sites', exact:true})).toHaveAttribute('aria-pressed', 'true');
  const trigger = page.getByRole('button', {name:'Open filters'});
  await trigger.click();
  await expect(trigger).toHaveAttribute('aria-expanded', 'true');
  await expect(page.getByRole('button', {name:'Close filters'})).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(trigger).toBeFocused();
  await trigger.click();
  await page.getByRole('button', {name:'Clear all', exact:true}).first().click();
  await expect(page).toHaveURL(/\/map\/$/);
  await ready(page);
  await expect(search).toHaveValue('');
  await expect(page.locator('#result-count')).toHaveText(String(resultCount));
  await search.fill('airport');
  await search.press('Enter');
  await expect(page).toHaveURL(/q=airport/);
  await page.getByRole('button', {name:'Current', exact:true}).click();
  await expect(page).toHaveURL(/q=airport/);
  await expect(page.locator('body')).not.toHaveClass(/is-v3/);
});

test('explorer controls fit a narrow phone and a short window', async ({page}) => {
  await enterExplorer(page);
  for (const [width, height] of [[320, 740], [720, 450], [1366, 768]]) {
    await page.setViewportSize({width, height});
    await page.goto('/states/north-carolina/map/');
    await ready(page);
    await fits(page);
    const legend = await page.locator('.map-legend').boundingBox();
    const basemaps = await page.locator('.basemap-picker').boundingBox();
    expect(legend.y + legend.height).toBeLessThan(basemaps.y);
  }
});

test('open filters resize the map without covering it or the toolbar', async ({page}, info) => {
  await enterExplorer(page);
  await expect(page.locator('.leaflet-tile-loaded').first()).toBeVisible();
  const map = page.locator('#map');
  const trigger = page.getByRole('button', {name:'Open filters'});
  const before = await map.boundingBox();
  const results = await page.locator('#map-results-panel').boundingBox();
  await trigger.click();
  await expect(trigger).toHaveAttribute('aria-expanded', 'true');
  const panel = await page.locator('#asset-filters-panel').boundingBox();
  const after = await map.boundingBox();
  const toolbar = await page.locator('.map-toolbar').boundingBox();
  if (page.viewportSize().width >= 900) {
    expect(after.x).toBeGreaterThan(before.x);
    expect(after.width).toBeLessThan(before.width);
    expect(panel.x + panel.width).toBeLessThanOrEqual(toolbar.x + 1);
    expect((await page.locator('#map-results-panel').boundingBox()).x).toBe(results.x);
  } else {
    expect(toolbar.y).toBeGreaterThan(before.y);
    expect(panel.y + panel.height).toBeLessThanOrEqual(toolbar.y + 1);
    expect(after.width).toBe(before.width);
  }
  expect(toolbar.y + toolbar.height).toBeLessThanOrEqual(after.y + 1);
  await fits(page);
  await page.screenshot({path:info.outputPath('filters-open.png'), animations:'disabled'});
  await trigger.click();
  await expect(trigger).toHaveAttribute('aria-expanded', 'false');
  await expect(page.locator('#asset-filters-panel')).toBeHidden();
  const restored = await map.boundingBox();
  expect(restored.width).toBe(before.width);
  expect(restored.y + await page.evaluate(() => window.scrollY)).toBeCloseTo(before.y, 0);
});

test('directory cards support comparison and a readable profile', async ({page}, info) => {
  await enterExplorer(page);
  await page.getByRole('link', {name:'Directory', exact:true}).first().click();
  const cards = page.locator('.v3-directory-record');
  await expect(cards.first()).toBeVisible();
  await fits(page);
  await cards.first().getByRole('checkbox').check();
  await cards.nth(1).getByRole('checkbox').check();
  await expect(page.locator('[data-comparison-assets] li')).toHaveCount(2);
  await page.screenshot({path:info.outputPath('directory.png'), animations:'disabled'});
  await page.getByRole('link', {name:'Compare selected assets'}).click();
  await expect(page.locator('.asset-comparison')).toBeVisible();
  await fits(page);
  await page.goBack();
  await cards.nth(1).getByRole('heading').getByRole('link').click();
  await expect(page.getByRole('navigation', {name:'Profile sections'})).toBeVisible();
  await page.getByRole('link', {name:'Contact and location', exact:true}).click();
  await expect(page).toHaveURL(/#contact-location-heading$/);
  await expect(page.getByRole('heading', {name:'Contact and location'})).toBeInViewport();
  await fits(page);
});

test('map tools, polygon controls, presentation and print remain usable', async ({page}, info) => {
  await enterExplorer(page);
  await page.locator('.map-layers > summary').click();
  await expect(page.getByLabel('County boundaries', {exact:true})).toBeVisible();
  await expect(page.locator('.map-layer-options .layer-freshness time').first()).toBeVisible();
  await expect(page.getByText('Refresh review due', {exact:true})).toHaveCount(0);
  await expect(page.locator('.layer-reference-note')).toContainText('not live flight permissions');
  await page.locator('.map-layers > summary').click();
  await page.locator('.map-analysis > summary').click();
  await page.locator('#select-polygon').click();
  await expect(page.locator('#cancel-polygon')).toBeVisible();
  await page.locator('#cancel-polygon').click();
  await page.locator('.map-analysis > summary').click();
  await page.locator('.map-actions > summary').click();
  await page.locator('#presentation-view').click();
  await expect(page.locator('[data-explorer-v3]')).toBeHidden();
  expect(await page.locator('#map').boundingBox()).toMatchObject({x:0, y:0});
  await page.locator('#exit-presentation').click();
  await expect(page.locator('[data-explorer-v3]')).toBeVisible();
  await page.emulateMedia({media:'print'});
  await page.evaluate(() => window.dispatchEvent(new Event('beforeprint')));
  await expect(page.locator('[data-explorer-v3]')).toBeHidden();
  const legend = await page.locator('.map-legend').boundingBox();
  const map = await page.locator('#map').boundingBox();
  expect(legend.y).toBeGreaterThanOrEqual(map.y);
  expect(legend.y + legend.height).toBeLessThanOrEqual(map.y + map.height);
  await page.screenshot({path:info.outputPath('print.png'), animations:'disabled'});
});
