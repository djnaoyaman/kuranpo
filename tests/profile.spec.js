const {test,expect}=require('./local-fixture');
for(const width of [320,390,768,1440])for(const theme of ['traditional','monochrome'])test(`profile origin ${width} ${theme}`,async({page})=>{
 await page.setViewportSize({width,height:900});await page.emulateMedia({reducedMotion:'reduce'});await page.route('https://www.googletagmanager.com/**',r=>r.abort());await page.addInitScript(t=>localStorage.setItem('kuranpo-design',t),theme);await page.goto('/profile.html');
 await expect(page.getByRole('heading',{name:'「くらんぽ」のはじまり',exact:true})).toBeVisible();await expect(page.locator('section[aria-labelledby="kuranpo-origin"] time')).toBeVisible();await expect(page.getByRole('link',{name:'作者について',exact:true})).toHaveAttribute('href','https://djnaoyaman.github.io/profile.html');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width+2);await page.screenshot({path:`test-results/profile-${theme}-${width}.png`,fullPage:true});
});
