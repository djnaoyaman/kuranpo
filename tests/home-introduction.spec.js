const {test,expect}=require('./local-fixture');

test('homepage concept and course guidance are distinct, with both themes intact',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.goto('/kuranpo/');
  const concept=page.locator('.type-statement p');
  const lead=page.locator('.hero-lead');
  await expect(concept).toContainText('およそ150〜160の神社仏閣');
  await expect(lead).toBeVisible();
  await expect(lead).not.toHaveText(await concept.innerText());
  await expect(lead).toContainText('出発点と解散点、歩く時間');
  await expect(page.locator('.hero-go')).toHaveAttribute('href','#chapters');
  const select=page.getByLabel('サイトのデザイン');
  await select.selectOption('traditional');
  await expect(concept).toHaveCount(0);
  await expect(lead).toBeVisible();
  await select.selectOption('monochrome');
  await expect(concept).toHaveCount(1);
  await expect(lead).toHaveCount(1);
});
