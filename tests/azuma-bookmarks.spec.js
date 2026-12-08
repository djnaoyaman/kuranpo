// Reader behaviour contracts. These tests use disposable local browser storage.
// WebKit coverage is engine-level; it is not a physical iPhone/Safari test.
const {test, expect} = require('./local-fixture');
const {webkit} = require('playwright');

const ORIGIN = 'http://127.0.0.1:4173';
const SERIES = '/azumakagami/';
const PREFIX = 'kuranpo:azumakagami:v1:';
const firstMark = {
  page: '001.html', id: 'p-02', title: '第一話　三条高倉の夜',
  date: '巻一・治承四年四月九日',
  sample: '夜に入ると、頼政は、息子で伊豆守の仲綱らを連れ、', at: 1700000000000,
};
const thirdProgress = {
  page: '003.html', id: 'p-03', title: '第三話　床板をはがした朝',
  date: '巻一・治承四年五月十五日',
  sample: '夜、戌の刻。検非違使の兼綱、光長らが、兵を率いて', at: 1700000001000,
};

async function seed(page, records) {
  // Do not reseed on navigation: later assertions must see actual persistence.
  await page.addInitScript(({records}) => {
    if (sessionStorage.getItem('azuma-reader-test-seeded')) return;
    for (const [key, value] of Object.entries(records)) {
      localStorage.setItem(key, JSON.stringify(value));
    }
    sessionStorage.setItem('azuma-reader-test-seeded', '1');
  }, {records});
}

async function ready(page, path) {
  await page.goto(SERIES + path);
  await expect(page.locator('body')).toHaveClass(/reader-ready/);
}

async function openBookmarks(page) {
  const trigger = page.locator('.reader-bar [data-open-bookmarks]');
  await trigger.click();
  const dialog = page.locator('.reader-dialog');
  await expect(dialog).toBeVisible();
  return {dialog, trigger};
}

async function expectPassageInView(page, id, {highlight = true} = {}) {
  const passage = page.locator('#' + id);
  if (highlight) await expect(passage).toHaveClass(/reader-target/);
  await expect.poll(async () => {
    const target = await passage.boundingBox();
    const header = await page.locator('.topbar').boundingBox();
    return target && header && target.y >= header.y + header.height - 1
      && target.y < page.viewportSize().height * 0.6;
  }).toBe(true);
}

async function readAt(page, id) {
  // Allow the arrival scroll to finish before simulating further reading.
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await page.locator('#' + id).evaluate(el => el.scrollIntoView({block: 'start', behavior: 'instant'}));
  await expect.poll(() => page.evaluate(prefix => {
    const last = JSON.parse(localStorage.getItem(prefix + 'last'));
    return last && [last.page, last.id];
  }, PREFIX)).toEqual(['001.html', id]);
}

async function referenceRoundTrip(page) {
  await seed(page, {
    [PREFIX + 'last']: thirdProgress,
    [PREFIX + 'mark:001.html#p-02']: firstMark,
  });
  await ready(page, '003.html');
  await page.locator('.reader-resume .reader-primary').click();
  await expectPassageInView(page, 'p-03');
  const {dialog} = await openBookmarks(page);
  await dialog.locator('.reader-mark-row a[href*="001.html"][href$="#p-02"]').click();
  await expect(page).toHaveURL(/\/001\.html\?reading=bookmark#p-02$/);
  await expectPassageInView(page, 'p-02');
  await expect(page.locator('#p-02 .mark')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.reader-return-link')).toBeVisible();
  await page.locator('.reader-return-link').click();
  await expect(page).toHaveURL(/\/003\.html\?reading=resume#p-03$/);
  await expectPassageInView(page, 'p-03');
  await expect(page.locator('.reader-return-link')).toBeHidden();
}

test('既存のしおりと読みかけを引き継ぎ、目次から続きへ進める', async ({page}) => {
  await seed(page, {
    [PREFIX + 'last']: thirdProgress,
    [PREFIX + 'mark:001.html#p-02']: firstMark,
  });
  await ready(page, '');
  const resume = page.locator('.reader-resume');
  await expect(resume).toBeVisible();
  await expect(resume).toContainText('第三話');
  await expect(resume.locator('.reader-primary')).toHaveAttribute('href', /003\.html\?reading=resume#p-03$/);
  await expect(resume.locator('.reader-secondary')).toHaveAttribute('href', /003\.html\?reading=start$/);
  const saved = await page.evaluate(prefix => ({
    mark: JSON.parse(localStorage.getItem(prefix + 'mark:001.html#p-02')),
    last: JSON.parse(localStorage.getItem(prefix + 'last')),
  }), PREFIX);
  expect(saved.mark).toEqual(firstMark);
  expect(saved.last).toMatchObject({page: '003.html', id: 'p-03'});
  const {dialog} = await openBookmarks(page);
  await expect(dialog.locator('.reader-mark-row')).toHaveCount(1);
  await expect(dialog).toContainText(firstMark.sample);
});

test('第三話の途中から第一話のしおりを見返し、元の段落へ戻れる', async ({page}) => {
  await page.setViewportSize({width: 402, height: 844});
  await referenceRoundTrip(page);
});

test('各話の読みかけを保持し、通常の再訪では冒頭と続きから選べる', async ({page}) => {
  const firstProgress = {...firstMark, id: 'p-03'};
  await seed(page, {[PREFIX + 'last']: firstProgress});
  await ready(page, '001.html');
  await expect(page.locator('.reader-resume')).toBeVisible();
  expect(await page.evaluate(() => scrollY)).toBeLessThan(5);
  await page.locator('.reader-resume .reader-primary').click();
  await expectPassageInView(page, 'p-03');
  await ready(page, '002.html#p-02');
  await expectPassageInView(page, 'p-02');
  await ready(page, '001.html');
  expect(await page.evaluate(() => scrollY)).toBeLessThan(5);
  await expect(page.locator('.reader-resume .reader-primary')).toHaveAttribute('href', /001\.html\?reading=resume#p-03$/);
  await page.locator('.reader-resume .reader-secondary').click();
  await expect(page).toHaveURL(/\/001\.html\?reading=start$/);
  expect(await page.evaluate(() => scrollY)).toBeLessThan(5);
});

test('段落を指定した既存URLを読みかけより優先する', async ({page}) => {
  await seed(page, {[PREFIX + 'last']: {...firstMark, id: 'p-02'}});
  await ready(page, '001.html#p-04');
  await expectPassageInView(page, 'p-04');
  await expect(page).toHaveURL(/\/001\.html#p-04$/);
});

test('折りたたまれた令旨の段落URLも、本文を開いて復帰する', async ({page}) => {
  await ready(page, '002.html#p-08');
  await expectPassageInView(page, 'p-08');
  expect(await page.locator('#p-08').evaluate(el => el.closest('details').open)).toBe(true);
  await expect(page.locator('#p-08 .words')).toContainText('清盛法師や宗盛らは');
});

test('しおりパネルを閉じると読書位置と操作フォーカスが戻る', async ({page}) => {
  await page.setViewportSize({width: 402, height: 844});
  await ready(page, '001.html#p-03');
  await expectPassageInView(page, 'p-03');
  const before = await page.evaluate(() => scrollY);
  const {dialog, trigger} = await openBookmarks(page);
  await page.keyboard.press('Tab');
  expect(await dialog.evaluate(el => el.contains(document.activeElement))).toBe(true);
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(trigger).toBeFocused();
  await expect.poll(async () => Math.abs(await page.evaluate(() => scrollY) - before)).toBeLessThan(2);
  await trigger.click();
  await dialog.getByRole('button', {name: 'しおり一覧を閉じる', exact: true}).click();
  await expect(dialog).toBeHidden();
  await expect(trigger).toBeFocused();
  await expect.poll(async () => Math.abs(await page.evaluate(() => scrollY) - before)).toBeLessThan(2);
});

test('保存が見える通知で分かり、再読み込み後も残り、一覧での解除を取り消せる', async ({page}) => {
  await ready(page, '001.html#p-03');
  const mark = page.locator('#p-03 .mark');
  await mark.click();
  await expect(mark).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.reader-toast')).toBeVisible();
  await expect(page.locator('.reader-toast')).toContainText('しおりを挟みました');
  await page.reload();
  await expect(mark).toHaveAttribute('aria-pressed', 'true');
  const {dialog} = await openBookmarks(page);
  await expect(dialog.locator('.reader-mark-row')).toHaveCount(1);
  await dialog.locator('.reader-mark-row').getByRole('button', {name: /外す/}).click();
  await expect(dialog.locator('.reader-mark-row')).toHaveCount(0);
  // Undo must remain operable inside the native modal, not in its inert backdrop.
  const undo = dialog.locator('.reader-undo');
  await expect(undo).toBeVisible();
  await undo.click();
  await expect(dialog.locator('.reader-mark-row')).toHaveCount(1);
  await dialog.getByRole('button', {name: 'しおり一覧を閉じる', exact: true}).click();
  await expect(mark).toHaveAttribute('aria-pressed', 'true');
});

test('ブラウザーの戻るでも見返す前の読書場所を取り戻せる', async ({page}) => {
  await seed(page, {
    [PREFIX + 'last']: thirdProgress,
    [PREFIX + 'mark:001.html#p-02']: firstMark,
  });
  await ready(page, '003.html?reading=resume#p-03');
  const {dialog} = await openBookmarks(page);
  await dialog.locator('.reader-mark-row a[href*="001.html"]').click();
  await expect(page).toHaveURL(/\/001\.html\?reading=bookmark#p-02$/);
  await page.goBack();
  await expect(page).toHaveURL(/\/003\.html\?reading=resume#p-03$/);
  // BFCache restores an existing page; its brief arrival highlight may have expired.
  await expectPassageInView(page, 'p-03', {highlight: false});
});

for (const initialPath of ['001.html', '001.html#p-01']) {
  test('同じ話のしおりから戻るとURLの段落より実際の読みかけを復元する ' + initialPath, async ({page}) => {
    await page.setViewportSize({width: 402, height: 844});
    await seed(page, {[PREFIX + 'mark:001.html#p-02']: firstMark});
    await ready(page, initialPath);
    await readAt(page, 'p-04');
    // Reading onward must not rewrite the original entry's URL.
    expect(new URL(page.url()).hash).toBe(initialPath.includes('#') ? '#p-01' : '');
    await expect(page.locator('.reader-return-link')).toBeHidden();
    const {dialog} = await openBookmarks(page);
    await dialog.locator('.reader-mark-row a[href*="001.html"][href$="#p-02"]').click();
    await expect(page).toHaveURL(/\/001\.html\?reading=bookmark#p-02$/);
    await expectPassageInView(page, 'p-02');
    await expect(page.locator('.reader-return-link')).toHaveAttribute('href', /001\.html\?reading=resume#p-04$/);
    await page.goBack();
    await expect(page).toHaveURL(ORIGIN + SERIES + initialPath);
    await expectPassageInView(page, 'p-04');
    await expect(page.locator('.reader-return-link')).toBeHidden();
    await expect.poll(() => page.evaluate(prefix => JSON.parse(localStorage.getItem(prefix + 'last'))?.id, PREFIX)).toBe('p-04');
  });
}

test('Ctrlクリックで開いた別タブを閉じても、元のタブの読みかけを自動保存する', async ({page}) => {
  await seed(page, {[PREFIX + 'last']: {...firstMark, id: 'p-03'}});
  await ready(page, '001.html');
  const [newTab] = await Promise.all([
    page.context().waitForEvent('page', {timeout: 10000}),
    page.locator('.reader-resume .reader-primary').click({modifiers: ['Control']}),
  ]);
  try {
    await newTab.waitForLoadState('load');
    await expect(newTab).toHaveURL(/\/001\.html\?reading=resume#p-03$/);
    await expectPassageInView(newTab, 'p-03');
  } finally {
    // The resumed tab also writes to shared localStorage during initialization.
    // Finish and close it before checking subsequent saves in the original tab.
    await newTab.close();
  }
  await page.bringToFront();
  await expect(page).toHaveURL(/\/001\.html$/);
  await readAt(page, 'p-04');
  await expect(page.locator('.reader-return-link')).toBeHidden();
  await page.goto(SERIES);
  await expect(page.locator('.reader-resume .reader-primary')).toHaveAttribute('href', /001\.html\?reading=resume#p-04$/);
});

test('保存できないブラウザーでも本文を読めて、保存不能が見える', async ({page}) => {
  await page.addInitScript(() => {
    const original = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key, value) {
      if (key.startsWith('kuranpo:azumakagami:')) throw new DOMException('Blocked', 'SecurityError');
      return original.call(this, key, value);
    };
  });
  await page.goto(SERIES + '001.html');
  await expect(page.locator('.words').first()).toContainText('平清盛');
  await expect(page.locator('.reader-toast')).toBeVisible();
  await expect(page.locator('.reader-toast')).toContainText(/保存でき/);
  await expect(page.getByRole('navigation', {name: '前後の話'}).getByRole('link', {name: /第二話/})).toBeVisible();
});

test('容量不足になった保存を成功扱いせず、しおりを増やさない', async ({page}) => {
  await ready(page, '001.html#p-03');
  await page.evaluate(() => {
    const original = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key, value) {
      if (key.startsWith('kuranpo:azumakagami:v1:mark:')) throw new DOMException('Full', 'QuotaExceededError');
      return original.call(this, key, value);
    };
  });
  await page.locator('#p-03 .mark').click();
  await expect(page.locator('.reader-toast')).toBeVisible();
  await expect(page.locator('.reader-toast')).toContainText(/保存でき/);
  await expect(page.locator('#p-03 .mark')).toHaveAttribute('aria-pressed', 'false');
  const {dialog} = await openBookmarks(page);
  await expect(dialog.locator('.reader-mark-row')).toHaveCount(0);
});

for (const width of [320, 402, 430, 1280]) {
  test('読書操作が押しやすく、本文やサイトメニューを覆わない ' + width, async ({page}) => {
    await page.setViewportSize({width, height: 844});
    await ready(page, '001.html#p-03');
    await expectPassageInView(page, 'p-03');
    const controls = page.locator('#p-03 .mark, .reader-bar-actions > a, .reader-bar-actions > button');
    for (const control of await controls.all()) {
      await expect(control).toBeVisible();
      const box = await control.boundingBox();
      expect(box.width).toBeGreaterThanOrEqual(43.5);
      expect(box.height).toBeGreaterThanOrEqual(43.5);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    const {dialog} = await openBookmarks(page);
    // Visibility precedes the end of the panel's entrance animation.
    await expect.poll(async () => {
      const panel = await dialog.boundingBox();
      return Boolean(panel && panel.x >= 0 && panel.x + panel.width <= width + 1
        && panel.y + panel.height <= 845);
    }).toBe(true);
    await page.keyboard.press('Escape');
    await page.locator('#hamburgerBtn').click();
    await expect(page.locator('#drawer')).toHaveAttribute('aria-hidden', 'false');
    const toolbar = await page.locator('.reader-bar').boundingBox();
    if (toolbar) {
      const covered = await page.evaluate(({x, y}) => !document.elementFromPoint(x, y)?.closest('.reader-bar'), {
        x: toolbar.x + toolbar.width / 2,
        y: Math.min(843, toolbar.y + toolbar.height / 2),
      });
      expect(covered).toBe(true);
    }
    await page.keyboard.press('Escape');
    await expect(page.locator('#hamburgerBtn')).toBeFocused();
  });
}

test('文字を200％にしてもしおり一覧と閉じる操作が画面内に収まる', async ({page}) => {
  await page.setViewportSize({width: 320, height: 844});
  await seed(page, {[PREFIX + 'mark:001.html#p-02']: firstMark});
  await ready(page, '001.html');
  await page.addStyleTag({content: 'html{font-size:200%!important}'});
  const {dialog} = await openBookmarks(page);
  const close = dialog.getByRole('button', {name: 'しおり一覧を閉じる', exact: true});
  await expect(close).toBeVisible();
  const box = await close.boundingBox();
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(321);
  expect(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth + 1)).toBe(true);
  await close.click();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('JavaScriptを使わなくても本文と目次・前後の話を読める', async ({browser}) => {
  const context = await browser.newContext({javaScriptEnabled: false, viewport: {width: 402, height: 844}});
  try {
    const page = await context.newPage();
    await page.goto(ORIGIN + SERIES + '001.html#p-02');
    await expect(page.locator('#p-02 .words')).toContainText('夜に入ると');
    await expect(page.locator('.series-tools').getByRole('link', {name: '吾妻鏡の目次'})).toBeVisible();
    await page.getByRole('navigation', {name: '前後の話'}).getByRole('link', {name: /第二話/}).click();
    await expect(page).toHaveURL(/\/002\.html$/);
    await expect(page.locator('article h1')).toHaveText('頼朝、男山を拝む');
  } finally {
    await context.close();
  }
});

test('WebKit 402pxで既存しおりの見返しと読書位置への復帰ができる', async () => {
  const browser = await webkit.launch();
  try {
    const context = await browser.newContext({
      baseURL: ORIGIN, viewport: {width: 402, height: 844}, hasTouch: true, isMobile: true,
    });
    await context.route('**/*', route => new URL(route.request().url()).origin === ORIGIN ? route.continue() : route.abort());
    const page = await context.newPage();
    await referenceRoundTrip(page);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  } finally {
    await browser.close();
  }
});
