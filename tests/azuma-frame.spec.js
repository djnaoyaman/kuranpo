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
