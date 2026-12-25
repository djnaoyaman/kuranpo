const {test,expect}=require('./local-fixture');
for(const width of [320,390,768,1440])for(const theme of ['traditional','monochrome'])test(`profile origin ${width} ${theme}`,async({page})=>{
 await page.setViewportSize({width,height:900});await page.emulateMedia({reducedMotion:'reduce'});await page.route('https://www.googletagmanager.com/**',r=>r.abort());await page.addInitScript(t=>localStorage.setItem('kuranpo-design',t),theme);await page.goto('/profile.html');
 await expect(page.getByRole('heading',{name:'「くらんぽ」のはじまり',exact:true})).toBeVisible();await expect(page.locator('section[aria-labelledby="kuranpo-origin"] time')).toBeVisible();await expect(page.getByRole('link',{name:'作者について',exact:true})).toHaveAttribute('href','https://djnaoyaman.github.io/profile.html');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width+2);await page.screenshot({path:`test-results/profile-${theme}-${width}.png`,fullPage:true});
});

for(const width of [320,390,1440])test(`home operator information ${width}`,async({page})=>{
 await page.setViewportSize({width,height:900});
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.goto('/');
 const menu=page.locator('.drawer-link[href="profile.html#operator"]');
 await expect(menu).toHaveText('運営者情報');
 const link=page.locator('footer nav a[href="profile.html#operator"]');
 await expect(link).toHaveText('運営者情報');
 await link.click();
 await expect(page).toHaveURL(/profile\.html#operator$/);
 const detail=page.locator('#operator');
 await expect(detail.getByRole('heading',{name:'運営者情報'})).toBeVisible();
 await expect(detail).toContainText('株式会社フライング・ブレイン');
 await expect(detail).toContainText('神奈川県藤沢市辻堂元町5-5-25');
 await expect(detail).toContainText('無料で提供');
 await expect(detail.locator('a[href^="tel:"]')).toHaveCount(0);
 expect(await detail.innerText()).not.toContain('電話');
 const header=await page.locator('.topbar').boundingBox();
 const heading=await detail.getByRole('heading').boundingBox();
 expect(heading.y).toBeGreaterThanOrEqual(header.y+header.height-2);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width+2);
});
