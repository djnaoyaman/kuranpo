const {test, expect} = require('./local-fixture');

function frame(page) {
  return page.evaluate(() => {
    const selectors = ['.topbar-inner','.brand-logo','.hamburger','.theme-switch select','.co-in','.co-links','.editor-mark-section'];
    const layout = selectors.map(selector => {
      const el = document.querySelector(selector);
      const s = getComputedStyle(el);
      return [selector, s.width, s.padding, s.fontFamily, s.backgroundColor];
    });
    const links = [...document.querySelectorAll('.topbar a,.drawer a,.colophon a,.editor-mark')].map(a => {
      const url = new URL(a.href);
      return [a.textContent.trim(), url.pathname.replace(/index\.html$/, ''), url.hash];
    });
    return {layout, links};
  });
}

for (const width of [390, 1280]) {
  test('吾妻鏡のロゴ、メニュー、奥付がトップと一致する '+width, async ({page}) => {
    await page.setViewportSize({width, height:800});
    for (const theme of ['monochrome','traditional']) {
      await page.goto('/index.html');
      await page.locator('.theme-switch select').selectOption(theme);
      const homepage = await frame(page);
      for (const path of ['/azumakagami/','/azumakagami/003.html']) {
        await page.goto(path);
        await expect(page.locator('.theme-switch select')).toHaveValue(theme);
        expect(await frame(page)).toEqual(homepage);
        await page.locator('#hamburgerBtn').click();
        await expect(page.locator('#drawer')).toHaveAttribute('aria-hidden','false');
        await page.keyboard.press('Escape');
        await expect(page.locator('#hamburgerBtn')).toBeFocused();
      }
    }
  });
}

for (const width of [320, 402, 430]) {
  test('スマートフォンの連載扉に不要な背景・余白・画像切れがない '+width, async ({page}) => {
    await page.setViewportSize({width, height:780});
    await page.goto('/azumakagami/');
    for (const theme of ['monochrome', 'traditional']) {
      await page.locator('.theme-switch select').selectOption(theme);
      await page.evaluate(() => window.scrollTo(0, 0));
      const cover = page.locator('.series-cover');
      const image = cover.locator('img');
      await image.evaluate(el => el.decode());
      await expect(cover).toHaveCSS('margin-top', '0px');
      await expect(cover).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
      await expect(page.locator('#main')).toHaveCSS('padding-inline-start', '0px');
      const ratioError = await image.evaluate(el => Math.abs(el.clientWidth/el.clientHeight-el.naturalWidth/el.naturalHeight));
      expect(ratioError).toBeLessThan(0.02);
      const bar = page.locator('.topbar');
      const links = page.locator('.series-tools');
      const header = await bar.boundingBox();
      if (await links.isVisible()) {
        expect((await links.boundingBox()).y).toBeGreaterThanOrEqual(header.y+header.height-1);
      } else {
        // The enhanced mobile reader consolidates these links in its bottom bar.
        await expect(page.locator('.reader-bar')).toBeVisible();
        expect((await page.locator('.reader-bar').boundingBox()).y).toBeGreaterThanOrEqual(header.y+header.height-1);
      }
      expect((await cover.locator('h1').boundingBox()).y).toBeGreaterThanOrEqual(header.y+header.height-1);
      expect((await cover.locator('h1').boundingBox()).y).toBeLessThan(205);
      await page.evaluate(() => window.scrollTo(0, 70));
      await expect(bar).toHaveCSS('background-color', theme === 'monochrome' ? 'rgb(255, 255, 255)' : 'rgb(244, 241, 234)');
      expect(Math.abs((await bar.boundingBox()).y)).toBeLessThan(1);
      expect(await page.evaluate(() => document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    }
  });
}
