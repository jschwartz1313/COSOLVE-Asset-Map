export async function switchBeta(page, enabled = true) {
  await page.locator('.navigation-menu > summary').click();
  await page.getByRole('button', {name:enabled ? 'Beta version' : 'Exit beta', exact:true}).click();
}
