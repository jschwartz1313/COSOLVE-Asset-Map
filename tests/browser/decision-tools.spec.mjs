import {expect,test} from '@playwright/test';

async function assertPageFits(page) {
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize().width);
  const overflow=await page.locator('main h1,main h2,main p,main label,main button,main li').evaluateAll(
    els=>els.filter(el=>el.getClientRects().length&&getComputedStyle(el).textOverflow!=='ellipsis'&&el.scrollWidth>el.clientWidth+1).map(el=>el.textContent));
  expect(overflow).toEqual([]);
}

test('select assets from directory and compare without leaving the inventory',async({page},testInfo)=>{
  await page.goto('/directory/?q=Allocortech');
  await page.getByRole('checkbox',{name:'Compare Allocortech',exact:true}).check();
  await expect(page.locator('[data-comparison-tray]')).toContainText('1 selected');
  await page.goto('/directory/?q=Kollmorgen');
  await page.locator('[data-compare-asset]').first().click();
  await expect(page.locator('[data-comparison-tray]')).toContainText('2 selected');
  await assertPageFits(page);
  await page.getByRole('link',{name:'Compare selected assets'}).click();
  await expect(page.locator('.asset-comparison')).toContainText('Allocortech');
  await expect(page.locator('.asset-comparison')).toContainText('Kollmorgen');
  const fields=page.locator('.asset-comparison tbody th');
  await expect(fields.nth(0)).toHaveText('What it offers');
  await expect(fields.nth(1)).toHaveText('Location');
  await expect(fields.filter({hasText:'Location represents'})).toHaveCount(0);
  const location=page.locator('.asset-comparison tbody tr').nth(1);
  await expect(location.locator('td .comparison-location-note')).toHaveCount(2);
  const hasRoom=await location.locator('td').evaluateAll(cells=>cells.every(cell=>cell.scrollWidth<=cell.clientWidth+1));
  expect(hasRoom).toBe(true);
  await expect(page.getByRole('link',{name:'Export comparison CSV'})).toBeVisible();
  await assertPageFits(page);
  await page.screenshot({path:testInfo.outputPath('asset-comparison.png'),fullPage:true});
  await page.getByRole('link',{name:'Remove Allocortech from comparison',exact:true}).click();
  await page.goto('/directory/?q=Allocortech');
  await expect(page.locator('[data-comparison-tray]')).toContainText('1 selected');
  await expect(page.locator('[data-compare-asset="allocortech"]')).not.toBeChecked();
});

test('directory uses a single quiet fact only on records where it adds useful information',async({page},testInfo)=>{
  await page.goto('/directory/?q=Kollmorgen');
  const factory=page.locator('.directory-row').filter({hasText:'Kollmorgen Radford Motion Systems'});
  await expect(factory.locator('.v2-record-fact')).toHaveText('Manufacturing: Motor manufacturing');
  await assertPageFits(page);
  await page.goto('/directory/?q=xelevate');
  const testSite=page.locator('.directory-row').filter({hasText:'Xelevate Leesburg Unmanned Systems Facility'});
  await expect(testSite.locator('.v2-record-fact')).toHaveText('Test access: Commercial inquiries');
  await assertPageFits(page);
  await testSite.screenshot({path:testInfo.outputPath('directory-test-access.png')});
  await page.goto('/directory/?q=Accomack%20County%20Airport');
  const airport=page.locator('.directory-row').filter({has:page.getByRole('link',{name:'Accomack County Airport',exact:true})});
  await expect(airport).toHaveCount(1);
  await expect(airport.locator('.v2-record-fact')).toHaveCount(0);
  await expect(page.locator('.v2-record-focus')).toHaveCount(0);
});

test('directory comparison stays above records and selection uses compact checkboxes',async({page},testInfo)=>{
  await page.goto('/directory/');
  const controls=page.locator('[data-comparison-tray]');
  const firstRow=page.locator('.directory-row').first();
  expect((await controls.boundingBox()).y+(await controls.boundingBox()).height).toBeLessThan((await firstRow.boundingBox()).y);
  expect(await controls.evaluate(el=>getComputedStyle(el).position)).toBe('static');
  await expect(page.locator('.directory-row .shortlist-toggle')).toHaveCount(0);
  const selectors=page.locator('.directory-row input[data-compare-asset]');
  for(let i=0;i<5;i++) await selectors.nth(i).check();
  await expect(controls).toContainText('5 selected');
  await expect(selectors.nth(5)).toBeDisabled();
  await selectors.nth(0).uncheck();
  await expect(selectors.nth(5)).toBeEnabled();
  await controls.getByRole('button',{name:'Clear selection',exact:true}).click();
  await expect(selectors.first()).not.toBeChecked();
  await expect(controls).toContainText('0 selected');
  await expect(controls.locator('[data-comparison-clear]')).toBeHidden();
  await selectors.nth(0).check();
  await selectors.nth(1).check();
  await assertPageFits(page);
  await page.evaluate(()=>window.scrollTo(0,0));
  await page.screenshot({path:testInfo.outputPath('directory-comparison-header.png'),fullPage:true});
});

test('inquiry creates a private draft and download, with contact details and no automatic email',async({page},testInfo)=>{
  await page.goto('/assets/allocortech/inquiry/');
  await page.getByLabel('Project or intended use').fill('Evaluate avionics for a coastal inspection aircraft.');
  await page.getByLabel('Aircraft, part or technical requirements').fill('Flight-control integration, environmental tests and a pilot production batch.');
  await page.getByLabel('Timing and quantities').fill('10 units, next quarter');
  await page.getByRole('button',{name:'Prepare draft',exact:true}).click();
  await expect(page.getByLabel('Message',{exact:true})).toHaveValue(/coastal inspection/);
  await expect(page.locator('main')).toContainText('Nothing is sent or saved');
  await assertPageFits(page);
  const downloadPromise=page.waitForEvent('download');
  await page.getByRole('button',{name:'Download draft',exact:true}).click();
  const download=await downloadPromise;
  expect(download.suggestedFilename()).toBe('cosolve-inquiry.txt');
  await page.screenshot({path:testInfo.outputPath('inquiry-draft.png'),fullPage:true});
});

test('comparison picker adds an asset without an existing browser selection',async({page})=>{
  await page.goto('/compare/');
  await page.getByRole('button',{name:'Add assets',exact:true}).click();
  const picker=page.getByRole('dialog',{name:'Add assets',exact:true});
  await picker.getByLabel('Search assets',{exact:true}).fill('Allocortech');
  await picker.getByRole('checkbox',{name:'Allocortech',exact:true}).check();
  await picker.getByRole('button',{name:/^Add selected assets/}).click();
  await expect(page.locator('.asset-comparison')).toContainText('Allocortech');
  await page.getByRole('link',{name:'Remove Allocortech from comparison',exact:true}).click();
  await expect(page.locator('main')).toContainText('No assets selected.');
});

test('manufacturing search distinguishes documented processes and unknown materials',async({page},testInfo)=>{
  await page.goto('/manufacturing/');
  await page.getByLabel('Process',{exact:true}).selectOption('cnc-machining');
  await page.getByLabel('Results',{exact:true}).selectOption('match');
  await page.getByRole('button',{name:'Compare capabilities',exact:true}).click();
  await expect(page.locator('.test-site-results')).toContainText('Institute for Advanced Learning and Research');
  await expect(page.locator('.test-site-results')).toContainText('Fulcrum Concepts Newport News Machine Shop');
  await expect(page.locator('.test-site-results')).not.toContainText('Kollmorgen Radford Motion Systems');
  await assertPageFits(page);
  await page.screenshot({path:testInfo.outputPath('manufacturing-search.png'),fullPage:true});
  await page.getByLabel('Material',{exact:true}).selectOption('titanium');
  await page.getByRole('button',{name:'Compare capabilities',exact:true}).click();
  await expect(page.locator('.empty-state')).toBeVisible();
  await page.getByLabel('Results',{exact:true}).selectOption('unknown');
  await page.getByRole('button',{name:'Compare capabilities',exact:true}).click();
  await expect(page.locator('.test-site-results')).toContainText('Needs confirmation');
  await assertPageFits(page);
});

test('invalid operator invitations do not expose assets or private data',async({page})=>{
  const response=await page.goto('/operator-review/not-a-valid-invitation/');
  expect(response.status()).toBe(404);
  await expect(page.locator('main')).toContainText('Invitation unavailable');
  expect(response.headers()['referrer-policy']).toBe('strict-origin');
  await assertPageFits(page);
});
