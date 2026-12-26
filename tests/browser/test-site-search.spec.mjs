import {test, expect} from '@playwright/test';

test('indoor lab evidence is searchable without implying commercial access', async ({page}) => {
  await page.goto('/test-sites/?activity=enclosed&outcome=match');
  for (const name of [
    'CNU Autonomous Systems and Drone Lab',
    'Virginia Tech Advanced Control Systems Lab',
    'Virginia Tech Alexandria Drone Testing Cage',
    'NASA Autonomy Lab for Intelligent Flight Systems',
  ]) {
    const lab = page.locator('.test-site-result').filter({hasText:name});
    await expect(lab.getByRole('link', {name:'Criteria source'})).toHaveAttribute('href', /^https:\/\//);
    await expect(lab).not.toContainText('Commercial inquiries');
  }
  await page.goto('/test-sites/?activity=enclosed&access=commercial&outcome=match');
  await expect(page.locator('.test-site-result h3')).toHaveText(['Virginia Tech Drone Park']);
});

test('aircraft criteria distinguish documented matches, strict conflicts and unknowns', async ({page},testInfo) => {
  await page.goto('/test-sites/');
  await expect(page.getByRole('heading', {name:'Find a test site'})).toBeVisible();
  await page.getByLabel('Aircraft weight (lb)', {exact:true}).fill('54.99');
  await page.getByLabel('Results', {exact:true}).selectOption('match');
  await page.getByRole('button', {name:'Compare sites',exact:true}).click();
  await expect(page.locator('.test-site-result')).toHaveCount(1);
  await expect(page.locator('.test-site-result')).toContainText('Xelevate Leesburg');
  await expect(page.locator('.test-site-result')).toContainText('Documented criteria match');
  if (testInfo.project.name === 'mobile-chromium') {
    await expect(page.locator('#test-results-heading')).toBeInViewport();
    await expect(page.getByRole('link',{name:'Edit requirements'})).toBeVisible();
  }
  await page.getByLabel('Aircraft weight (lb)', {exact:true}).fill('55');
  await page.getByLabel('Results', {exact:true}).selectOption('conflict');
  await page.getByRole('button', {name:'Compare sites',exact:true}).click();
  await expect(page.locator('.test-site-result')).toHaveCount(1);
  await expect(page.locator('.test-site-result')).toContainText('Published limit conflict');
  const download = page.waitForEvent('download');
  await page.getByRole('link', {name:'Export comparison CSV'}).click();
  expect((await download).suggestedFilename()).toBe('cosolve-test-site-comparison.csv');
  await page.getByRole('link', {name:'Clear',exact:true}).click();
  await page.getByLabel('Aircraft span / width (ft)', {exact:true}).fill('12');
  await page.getByLabel('Results', {exact:true}).selectOption('unknown');
  await page.getByRole('button', {name:'Compare sites',exact:true}).click();
  await expect(page.locator('.test-site-result').first()).toContainText('Needs confirmation');
});

test('criteria and long labels fit narrow and wide screens', async ({page}, testInfo) => {
  for (const width of [320,390,720,880,1280]) {
    await page.setViewportSize({width,height:900});
    await page.goto('/test-sites/?weight=55&span=12&launch=vertical&activity=counter-uas&access=commercial');
    const overflow = await page.locator('.test-sites-page h1,.test-sites-page h2,.test-sites-page h3,.test-sites-page p,.test-sites-page dd,.filter-select-value,.test-outcome').evaluateAll(elements => elements.filter(el => el.getClientRects().length && el.scrollWidth > el.clientWidth + 1).map(el=>el.textContent));
    expect(overflow).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await expect(page.locator('.test-site-result').first()).toBeVisible();
    await page.screenshot({path:testInfo.outputPath(`test-sites-${width}.png`),fullPage:true});
  }
});

test('map access filter survives URL reload and clearing', async ({page}) => {
  const inventory = await page.request.get('/api/assets.geojson?limit=1');
  expect(inventory.ok()).toBeTruthy();
  const { result_count: unfilteredCount } = await inventory.json();
  expect(unfilteredCount).toBeGreaterThan(4);
  await page.goto('/map/?access=partnership');
  await expect(page.locator('#asset-results-title')).toContainText('4 assets');
  for (const name of ['MITRE National Range','Kentland Experimental Aerial Systems Laboratory','Virginia Tech Counter UAS Research and Testing Center','NASA Langley CERTAIN']) {
    await expect(page.locator('.result-list')).toContainText(name);
  }
  await page.reload();
  await expect(page.locator('#asset-results-title')).toContainText('4 assets');
  await page.locator('[data-clear-active-filters]').click();
  await expect(page.locator('#asset-results-title')).toHaveText(`${unfilteredCount} assets`);
  await expect(page.locator('[data-active-filter-bar]')).toBeHidden();
});

test('access filter is also a directory control and new links do not replace the site', async ({page}) => {
  const inventory = await page.request.get('/api/assets.geojson?access=restricted');
  expect(inventory.ok()).toBeTruthy();
  const {features} = await inventory.json();
  const names = features.map(feature => feature.properties.name);
  expect(names).toEqual(expect.arrayContaining([
    'MARS Unmanned Aircraft Systems Airfield',
    'Hanover RC Club Drone Field',
    'Northern Virginia Radio Control Poplar Ford Quinn Field',
  ]));
  expect(names).not.toContain('Virginia Tech Drone Park');
  await page.goto('/directory/?access=restricted');
  await expect(page.locator('.directory-row h3')).toHaveText(names);
  await expect(page.getByLabel('Documented test-site access')).toHaveValue('restricted');
  await page.getByRole('link',{name:'Compare aircraft requirements'}).click();
  await expect(page).toHaveURL(/\/test-sites\/$/);
});
