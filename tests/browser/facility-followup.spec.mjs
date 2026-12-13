import {expect,test} from '@playwright/test';
import {readFileSync} from 'node:fs';
import {currentProfiles, expectContactRoute} from './helpers.mjs';

const changes=currentProfiles('facility_profiles_2026_11_10_followup.json');
const merged=['2026_12_01', '2026_12_11'].flatMap(date =>
  JSON.parse(readFileSync(new URL(`../../data/catalog_consolidations_${date}.json`,import.meta.url))));
const slug=name=>name.toLowerCase().replace(/[^\w\s-]/g,'').trim().replace(/[-\s]+/g,'-');

test('30 remaining facility profiles render practical detail and fit desktop and phone',async({page},testInfo)=>{
  test.setTimeout(180_000);
  for(const change of changes){
    await page.goto(`/assets/${slug(change.name)}/`);
    const parent=merged.find(item=>item.name===change.name);
    if(parent){
      expect(new URL(page.url()).pathname).toBe(`/assets/${parent.parent}/`);
      // VMI now summarizes both cadet projects in one institutional profile.
      const evidence = parent.parent === 'virginia-military-institute'
        ? 'In 2026 VMI also profiled a summer research survey of drone detection methods'
        : parent.summary;
      await expect(page.locator('.overview-section')).toContainText(evidence);
      continue;
    }
    await expect(page.locator('.overview-section')).toContainText(change.after.overview.split('\n\n')[0]);
    await expect(page.locator('.contact-section')).toContainText(change.after.contact_text);
    await expectContactRoute(page, change.after.contact_url);
    const overflow=await page.locator('main h1,main h2,main p,main dd,main li').evaluateAll(
      els=>els.filter(el=>el.getClientRects().length&&el.scrollWidth>el.clientWidth+1).map(el=>el.textContent));
    expect(overflow,change.name).toEqual([]);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize().width);
    await expect(page.locator('main')).not.toContainText('Catalog updated');
    if(['Institute for Advanced Learning and Research','JMU X-Labs'].includes(change.name)){
      await page.screenshot({path:testInfo.outputPath(`${slug(change.name)}.png`),fullPage:true});
    }
  }
});

test('specific manufacturing and equipment terms find enriched profiles',async({page})=>{
  for(const [query,name] of [
    ['traceable calibration','Industrial Control Specialties'],
    ['low-noise voltage regulators','Polaris Semiconductor'],
    ['FlexBE','CNU Capable Humanitarian Robotics and Intelligent Systems Lab'],
  ]){
    await page.goto(`/directory/?q=${encodeURIComponent(query)}`);
    await expect(page.locator('.directory-row')).toContainText([name]);
  }
});
