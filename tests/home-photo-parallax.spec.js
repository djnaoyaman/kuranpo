const {test,expect}=require('./local-fixture');

for (const width of [390,1440]){
  test(`seasonal photograph stays inside its frame while scrolling at ${width}px`,async({page})=>{
    await page.setViewportSize({width,height:840});
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.goto('/kuranpo/');
    const image=page.locator('.home-photo-window img');
    await expect(image).toBeVisible();
    const position=async y=>{
      await image.evaluate(async(el,y)=>{
        const frame=el.parentElement;
        window.scrollTo(0,scrollY+frame.getBoundingClientRect().top-y);
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      },y);
      return image.evaluate(el=>{
        const r=el.getBoundingClientRect(), frame=el.parentElement.getBoundingClientRect();
        const transform=getComputedStyle(el).transform;
        return {transform,offset:transform==='none'?0:new DOMMatrixReadOnly(transform).m42,
          covered:r.top<=frame.top&&r.bottom>=frame.bottom};
      });
    };
    for(const theme of ['monochrome','traditional']){
      await page.getByLabel('サイトのデザイン').selectOption(theme);
      await expect(page.locator(theme==='monochrome'?'.type-hero > .home-color-photo':'.home-cover > .home-color-photo')).toBeVisible();
      const first=await position(900);
      const h=await image.evaluate(el=>el.parentElement.clientHeight);
      const last=await position(-h*.48);
      expect(first.offset).toBeLessThan(0);
      expect(last.offset-first.offset).toBeGreaterThan(width===390?100:220);
      expect(first.covered&&last.covered).toBe(true);
      await expect(image).toHaveCount(1);
    }
    await page.emulateMedia({reducedMotion:'reduce'});
    expect((await position(600)).transform).toBe('none');
    expect((await position(20)).transform).toBe('none');
    await expect(page.locator('.home-color-photo figcaption a').first()).toBeVisible();
  });
}
