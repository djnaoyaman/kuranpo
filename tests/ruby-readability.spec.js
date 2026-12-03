const {test,expect}=require('./local-fixture');
for(const [name,checks] of Object.entries({
  basics:{鎌倉幕府:'かまくらばくふ',六波羅探題:'ろくはらたんだい',御朱印:'ごしゅいん',鎌倉石:'かまくらいし'},
  changelog:{修:'しゅう',履:'り',御足参り:'みあしまいり',時宗:'ときむね'},
  persons:{北条守時:'ほうじょうもりとき',尊氏:'たかうじ',北条時宗:'ほうじょうときむね'},
  timeline:{鎌倉幕府:'かまくらばくふ',襲来:'しゅうらい'},
}))for(const width of [320,1440])test(`readings and viewport: ${name} ${width}`,async({page})=>{
  await page.setViewportSize({width,height:900});
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.goto('/'+name+'.html');
  const rubies=await page.locator('ruby').evaluateAll(nodes=>nodes.map(node=>[
    [...node.childNodes].filter(n=>n.nodeType===Node.TEXT_NODE).map(n=>n.textContent).join(''),
    node.querySelector('rt')?.textContent
  ]));
  for(const key in checks)expect(rubies).toContainEqual([key,checks[key]]);
  for(const theme of ['monochrome','traditional']){
    await page.getByLabel('サイトのデザイン').selectOption(theme);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width+2);
  }
});
