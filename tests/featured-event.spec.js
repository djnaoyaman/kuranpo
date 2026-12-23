const {test, expect}=require('@playwright/test');

const home='/kuranpo/';
const visibleFrom=Date.parse('2026-09-19T00:00:00+09:00');
const expires=Date.parse('2026-11-29T00:00:00+09:00');

test.use({timezoneId:'America/Los_Angeles'});
for (const width of [320,1024]) {
  test(`featured event fits the ${width}px viewport and opens the archived note`, async ({page})=>{
    await page.setViewportSize({width,height:820});
    await page.clock.setFixedTime(new Date('2026-11-24T12:00:00+09:00'));
    await page.goto(home);
    const section=page.getByRole('region',{name:'鎌倉の催し'});
    await expect(section).toBeVisible();
    await expect(section.getByText('2026年11月28日（土）まで')).toBeVisible();
    await expect(section.getByRole('link',{name:'展示案内'})).toHaveAttribute('href','https://www.shonan-sh.jp/events/amadera/');
    expect(await section.evaluate(el=>{
      const card=el.querySelector('.local-event').getBoundingClientRect();
      return el.parentElement.querySelector('header.hero').nextElementSibling===el
        && card.left>=0 && card.right<=document.documentElement.clientWidth && card.width>0;
    })).toBe(true);
    await section.getByRole('link',{name:'「尼寺と女性たちの鎌倉」を読む'}).click();
    await expect(page).toHaveURL(/knowledge\/g10\.html#amadera-exhibition-2026$/);
    await expect(page.locator('#amadera-exhibition-2026')).toContainText('離縁状');
  });
}
test('promotion hides at the midnight after the last day in Japan, even while open', async ({page})=>{
  await page.clock.install({time:new Date(expires-60000)});
  await page.clock.pauseAt(new Date(expires-1000));
  await page.goto(home);
  const section=page.locator('#local-events');
  const amadera=section.locator('#event-amadera');
  await expect(amadera).toBeVisible();
  await page.clock.runFor(1000);
  await expect(amadera).toBeHidden();
  await expect(section.locator('#event-hasedera')).toBeVisible();
  await page.reload();
  await expect(amadera).toBeHidden();
  await page.goto('/kuranpo/knowledge/g10.html#amadera-exhibition-2026');
  await expect(page.locator('#amadera-exhibition-2026')).toBeVisible();
});
test('promotion does not show before the opening day in Japan', async ({page})=>{
  await page.clock.setFixedTime(new Date(visibleFrom-1));
  await page.goto(home);
  await expect(page.locator('#local-events')).toBeHidden();
});

test('home advertises active and upcoming visits separately while remaining compact', async ({page})=>{
  await page.setViewportSize({width:320,height:820});
  await page.clock.setFixedTime(new Date('2026-11-24T12:00:00+09:00'));
  await page.goto(home);
  const section=page.locator('#local-events');
  await expect(section.locator('article:visible')).toHaveCount(7);
  expect((await section.locator('article:visible').evaluateAll(els=>els.map(e=>e.id))).sort()).toEqual(['amadera','chojuji-autumn','hasedera','hasedera-kaicho','hokokuji','kakuonji','kenchoji'].map(id=>'event-'+id).sort());
  for(const id of ['hasedera','hasedera-kaicho','kenchoji','chojuji-autumn']) await expect(section.locator('#event-'+id+' [data-event-status]')).toHaveText('会期中');
  for(const id of ['kakuonji','hokokuji']) await expect(section.locator('#event-'+id+' [data-event-status]')).toHaveText('開催予定');
  const layout=await section.evaluate(el=>({
    width:document.documentElement.clientWidth,
    height:el.getBoundingClientRect().height,
    boxes:[...el.querySelectorAll('.local-event')].map(a=>a.getBoundingClientRect().toJSON()),
    minLinkHeight:Math.min(...[...el.querySelectorAll('.event-links a,.local-event--brief h3 a')].filter(a=>a.getClientRects().length>0).map(a=>a.getBoundingClientRect().height))
  }));
  expect(layout.boxes.every(b=>b.left>=0&&b.right<=layout.width),JSON.stringify(layout)).toBe(true);
  expect(layout.height,JSON.stringify(layout)).toBeLessThan(720);
  expect(layout.minLinkHeight).toBeGreaterThanOrEqual(44);
  await section.locator('#event-hasedera').getByRole('link',{name:'コースを見る'}).click();
  await expect(page).toHaveURL(/knowledge\/g11\.html#event-at-hasedera$/);
  await expect(page.locator('#event-at-hasedera')).toBeVisible();
  await expect(page.locator('#event-at-hasedera').locator('xpath=..')).toContainText('長谷寺');
});

test('JST independently switches temple notices and expiries on home and direct routes', async ({page})=>{
  const freeze=date=>page.clock.setFixedTime(new Date(date+'+09:00'));
  await freeze('2026-11-25T00:00:00');
  await page.goto('/kuranpo/knowledge/ti9.html');
  await expect(page.locator('#event-at-kakuonji [data-event-status]')).toHaveText('会期中');
  await expect(page.locator('#event-at-hokokuji [data-event-status]')).toHaveText('開催予定');
  await freeze('2026-12-06T23:59:59');
  await page.goto(home);
  for(const id of ['hasedera','kenchoji','kakuonji']) await expect(page.locator('#event-'+id)).toBeVisible();
  await freeze('2026-12-07T00:00:00');
  await page.reload();
  for(const id of ['hasedera','kenchoji']) await expect(page.locator('#event-'+id)).toBeHidden();
  await expect(page.locator('#event-kakuonji')).toBeVisible();
  await page.goto('/kuranpo/knowledge/re2.html');
  await expect(page.locator('#event-at-kenchoji')).toBeHidden();
  await expect(page.locator('.spot-list')).toContainText('建長寺');
  await freeze('2026-12-10T23:59:59');
  await page.goto('/kuranpo/knowledge/ti9.html');
  await expect(page.locator('#event-at-kakuonji')).toBeVisible();
  await freeze('2026-12-11T00:00:00');
  await page.reload();
  await expect(page.locator('#event-at-kakuonji')).toBeHidden();
  await expect(page.locator('#event-at-hokokuji [data-event-status]')).toHaveText('本日開催');
  await freeze('2026-12-12T00:00:00');
  await page.reload();
  const hokokuji=page.locator('#event-at-hokokuji');
  await expect(hokokuji.locator('[data-event-day="2026-12-11"]')).toBeHidden();
  await expect(hokokuji.locator('[data-event-day="2026-12-19"]')).toBeVisible();
  await expect(hokokuji.locator('[data-event-status]')).toHaveText('開催予定');
  await freeze('2026-12-19T23:59:59');
  await page.goto(home);
  await expect(page.locator('#event-hokokuji [data-event-status]')).toHaveText('本日開催');
  await freeze('2026-12-20T00:00:00');
  await page.reload();
  await expect(page.locator('#event-hokokuji')).toBeHidden();
  await expect(page.locator('#local-events article:visible h3')).toHaveText(['生誕800年 無住がみた鎌倉','鎌倉国宝館 臨時休館りんじきゅうかん','報国寺 夜間特別拝観','旧和辻邸を訪ねる展示解説ツアー','建長寺 龍王殿 寺田しのぶ仏画展','ガイドと歩く明月院・建長寺','覚園寺 通常拝観の休止','鶴岡八幡宮の古神宝展','七福神めぐり謎解きウォーク']);
});

test('Hasedera full viewing is distinct and stays visible through its own JST last day', async ({page})=>{
  const freeze=date=>page.clock.setFixedTime(new Date(date+'+09:00'));
  await page.setViewportSize({width:320,height:820});
  const card=page.locator('#event-hasedera-kaicho');
  const notice=page.locator('#event-at-hasedera-kaicho');
  await freeze('2026-11-17T23:59:59');
  await page.goto(home);
  await expect(card).toBeHidden();
  await freeze('2026-11-18T00:00:00');
  await page.reload();
  await expect(card).toBeVisible();
  await expect(card.locator('[data-event-status]')).toHaveText('会期中');
  await expect(card).toContainText('12月18日まで');
  await freeze('2026-12-07T00:00:00');
  await page.reload();
  await expect(page.locator('#event-hasedera')).toBeHidden();
  await expect(card).toBeVisible();
  await card.getByRole('link',{name:'長谷寺 十一面観音の全身総開帳'}).click();
  await expect(page).toHaveURL(/knowledge\/g11\.html#event-at-hasedera-kaicho$/);
  await expect(notice).toBeVisible();
  await expect(notice.locator('xpath=..')).toContainText('長谷寺');
  await expect(notice).toContainText('別の行事');
  await expect(notice.getByRole('link',{name:'総開帳の公式案内'})).toHaveAttribute('href','https://www.hasedera.jp/2026/10/20867/');
  await expect(notice).toContainText('駐車場は終日利用できません');
  await expect(notice.getByRole('link',{name:'最終日の公式案内'})).toHaveAttribute('href','https://www.hasedera.jp/2026/11/14826/');
  for(const path of [home,'/kuranpo/knowledge/g11.html','/kuranpo/knowledge/re10.html']){
    const visible=path===home ? card : notice;
    await freeze('2026-12-18T23:59:59');
    await page.goto(path);
    await expect(visible).toBeVisible();
    await freeze('2026-12-19T00:00:00');
    await page.reload();
    await expect(visible).toBeHidden();
    if(path===home) await expect(page.locator('#event-hokokuji [data-event-status]')).toHaveText('本日開催');
  }
});


test('Sugimoto-dera shows only the four official dates, in the four stopping routes and compact home', async ({page})=>{
  const freeze=date=>page.clock.setFixedTime(new Date(date+'+09:00'));
  const card=page.locator('#event-sugimotodera-kaicho');
  const note=page.locator('#event-at-sugimotodera-kaicho');
  await page.setViewportSize({width:320,height:820});
  await freeze('2026-11-24T23:59:59');
  await page.goto(home);
  await expect(card).toBeHidden();
  await freeze('2026-11-25T00:00:00');
  await page.reload();
  await expect(card.locator('[data-event-day]:visible')).toHaveCount(4);
  await expect(card.locator('[data-event-status]')).toHaveText('開催予定');
  expect(await card.evaluate(el=>{const r=el.getBoundingClientRect();return r.left>=0&&r.right<=document.documentElement.clientWidth;})).toBe(true);
  expect((await card.getByRole('link').boundingBox()).height).toBeGreaterThanOrEqual(44);
  await page.setViewportSize({width:768,height:820});
  await page.evaluate(()=>document.documentElement.style.zoom='2');
  const zoom=await page.evaluate(()=>({viewport:innerWidth,page:document.documentElement.scrollWidth,offenders:[...document.querySelectorAll('.local-events *')].filter(e=>e.getClientRects().length&&e.getBoundingClientRect().right>innerWidth+1).slice(0,12).map(e=>[e.className,e.textContent.trim().slice(0,35)])}));
  expect(zoom.page,JSON.stringify(zoom)).toBeLessThanOrEqual(zoom.viewport+1);
  await page.evaluate(()=>{document.documentElement.style.zoom='';});
  await card.getByRole('link').click();
  await expect(page).toHaveURL(/knowledge\/g1\.html#event-at-sugimotodera-kaicho$/);
  for(const route of ['g1','re10','pe1','ti1']){
    await page.goto('/kuranpo/knowledge/'+route+'.html');
    await expect(note).toBeVisible();
    await expect(note.locator('xpath=..').locator('.sname')).toHaveText('杉本寺');
    await expect(note.getByRole('link',{name:'杉本寺の公式案内'})).toHaveAttribute('href',/^https:\/\/sugimotodera\.com\//);
  }
  for(const day of ['05','06','12','13']){
    await freeze('2026-12-'+day+'T12:00:00');
    await page.goto(home);
    await expect(card.locator('[data-event-status]')).toHaveText('本日開催');
  }
  await freeze('2026-12-07T12:00:00');
  await page.reload();
  await expect(card.locator('[data-event-status]')).toHaveText('開催予定');
  await expect(card.locator('[data-event-day]:visible')).toHaveCount(2);
  await freeze('2026-12-14T00:00:00');
  await page.reload();
  await expect(card).toBeHidden();
  await page.goto('/kuranpo/knowledge/g1.html');
  await expect(note).toBeHidden();
});


test('C2: Chōjuji dates, walking loop time and temple history agree across the public paths', async ({page})=>{
  const freeze=d=>page.clock.setFixedTime(new Date(d+'+09:00'));
  await page.setViewportSize({width:320,height:820});
  await freeze('2026-12-07T12:00:00');
  await page.goto(home);
  const card=page.locator('#event-chojuji-autumn');
  await expect(card).toBeVisible();
  await expect(card).toContainText('12月7日まで');
  await card.getByRole('link').click();
  await expect(page).toHaveURL(/knowledge\/c2\.html#event-at-chojuji-autumn$/);
  const stop=page.locator('#event-at-chojuji-autumn');
  await expect(stop).toContainText(/10:00〜15:00.*雨天中止/);
  await expect(page.locator('.leg').last()).toContainText('徒歩約900m・約15分');
  await expect(page.locator('article .dist')).toContainText('約2.8km');
  await expect(page.locator('#c2 .story')).toContainText('古先印元');
  await expect(page.locator('#c2 .story')).not.toContainText('蘭渓道隆');
  await freeze('2026-12-08T00:00:00');
  await page.reload();
  await expect(stop).toBeHidden();
  await page.goto(home);
  await expect(card).toBeHidden();
  await expect(page.locator('li.route a[href="knowledge/c2.html"]')).toContainText('徒歩約2.8km');
  await page.goto('/kuranpo/history.html');
  await expect(page.locator('a.card-link[href="knowledge/c2.html"]')).toContainText('徒歩約2.8km');
  await page.goto('/kuranpo/knowledge/c1.html');
  await expect(page.locator('a.pg-next[href="c2.html"]')).toContainText('徒歩約2.8km');
});

test('瑞泉寺七百年 links the exhibit venue to both walks through the last JST day', async ({page})=>{
  const freeze=stamp=>page.clock.setFixedTime(new Date(stamp+'+09:00'));
  const card=page.locator('#event-zuisenji700');
  await page.setViewportSize({width:320,height:820});
  await freeze('2026-11-24T23:59:59');
  await page.goto(home);
  await expect(card).toBeHidden();
  await freeze('2026-11-25T00:00:00');
  await page.reload();
  await expect(card).toBeVisible();
  await expect(card).toContainText('鎌倉国宝館');
  expect(await card.getByRole('link').evaluate(el=>{
    const r=el.getBoundingClientRect();
    return r.left>=0&&r.right<=document.documentElement.clientWidth&&r.height>=44;
  })).toBe(true);
  await card.getByRole('link').click();
  await expect(page).toHaveURL(/knowledge\/g2\.html#event-at-zuisenji700$/);
  const notice=page.locator('#event-at-zuisenji700');
  await expect(notice).toBeVisible();
  await expect(notice.locator('xpath=..').locator('.sname')).toHaveText('鶴岡八幡宮');
  await expect(notice).toContainText('11月30日（月）休館');
  await expect(notice).toContainText('11月28日（土）10:30');
  await expect(notice.getByRole('link',{name:'展覧会の公式案内'})).toHaveAttribute('href','https://www.city.kamakura.kanagawa.jp/kokuhoukan/2026-zuisenji.html');
  await notice.getByRole('link',{name:'夢窓疎石の庭を歩く'}).click();
  const other=page.locator('#zuisenji700-separate-visit');
  await expect(other).toBeVisible();
  await expect(other).toContainText('会場は瑞泉寺ではありません');
  for(const [path,node] of [[home,card],['/kuranpo/knowledge/g2.html',notice],['/kuranpo/knowledge/pe11.html',other]]){
    await freeze('2026-12-06T23:59:59');
    await page.goto(path);
    await expect(node).toBeVisible();
    await freeze('2026-12-07T00:00:00');
    await page.reload();
    await expect(node).toBeHidden();
  }
});


test('Hasedera museum exhibition is a separate daytime visit and expires after December 6 JST', async ({page})=>{
  const freeze=stamp=>page.clock.setFixedTime(new Date(stamp+'+09:00'));
  const card=page.locator('#event-hasedera-kannon-pilgrimage');
  const notice=page.locator('#event-at-hasedera-kannon-pilgrimage');
  await page.setViewportSize({width:320,height:820});
  await freeze('2026-11-24T23:59:59');
  await page.goto(home);
  await expect(card).toBeHidden();
  await freeze('2026-11-25T00:00:00');
  await page.reload();
  await expect(card).toBeVisible();
  await expect(card.locator('[data-event-status]')).toHaveText('会期中');
  await expect(card).toContainText('12月6日まで');
  expect(await card.getByRole('link').evaluate(el=>{
    const {left,right,height}=el.getBoundingClientRect();
    return left>=0&&right<=document.documentElement.clientWidth&&height>=44;
  })).toBe(true);
  await card.getByRole('link').click();
  await expect(page).toHaveURL(/knowledge\/g11\.html#event-at-hasedera-kannon-pilgrimage$/);
  await expect(notice).toBeVisible();
  await expect(notice.locator('xpath=..').locator('.sname')).toHaveText('長谷寺');
  await expect(notice).toContainText('最終入館16:00');
  await expect(notice).toContainText('拝観料（大人400円・小学生200円）は別途');
  await expect(notice).toContainText('御朱印');
  await expect(notice.getByRole('link',{name:'展覧会の公式案内'})).toHaveAttribute('href','https://www.kannon-museum.jp/2026/07/2453/');
  for(const path of ['/kuranpo/knowledge/g11.html','/kuranpo/knowledge/re10.html',home]){
    const target=path===home?card:notice;
    await freeze('2026-12-06T23:59:59');
    await page.goto(path);
    await expect(target).toBeVisible();
    await freeze('2026-12-07T00:00:00');
    await page.reload();
    await expect(target).toBeHidden();
    await expect(page.locator(path===home?'#event-hasedera-kaicho':'#event-at-hasedera-kaicho')).toBeVisible();
  }
});

test('Tsurugaoka sacred treasures listing links to G2, shows closures and lasts through Jan 24 JST', async ({page})=>{
  const freeze=date=>page.clock.setFixedTime(new Date(date+'+09:00'));
  await page.setViewportSize({width:320,height:820});
  await freeze('2026-11-24T23:59:59');
  await page.goto(home);
  const card=page.locator('#event-koshinpo');
  await expect(card).toBeHidden();
  await freeze('2026-11-26T10:00:00');
  await page.reload();
  const link=card.getByRole('link',{name:'鶴岡八幡宮の古神宝展'});
  await expect(link).toBeVisible();
  const box=await link.boundingBox();
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x+box.width).toBeLessThanOrEqual(320);
  expect(box.height).toBeGreaterThanOrEqual(44);
  await link.click();
  await expect(page).toHaveURL(/knowledge\/g2\.html#event-at-koshinpo$/);
  const note=page.locator('#event-at-koshinpo');
  await expect(note).toContainText('11月26日（木）は展示替えのため休館');
  await expect(note).toContainText('12月28日（月）〜2027年1月5日（火）も休館');
  await expect(note).toContainText('鎌倉国宝館とは別の会場');
  await expect(note.getByRole('link',{name:'展覧会の公式案内'})).toHaveAttribute('href','https://tsurugaokamuseum.jp/tanoshimu/index.html');
  await freeze('2027-01-24T23:59:59');
  await page.reload();
  await expect(note).toBeVisible();
  await page.goto(home);
  await expect(card).toBeVisible();
  await freeze('2027-01-25T00:00:00');
  await page.reload();
  const section=page.locator('#local-events');
  await expect(card).toBeHidden();
  await expect(section.locator('article:visible h3')).toHaveText(['生誕800年 無住がみた鎌倉','鎌倉国宝館 臨時休館りんじきゅうかん']);
  await page.goto('/kuranpo/knowledge/g2.html#event-at-koshinpo');
  await expect(note).toBeHidden();
});

test('Muju notice follows Amadera and expires after its own JST last day', async ({page})=>{
  const freeze=date=>page.clock.setFixedTime(new Date(date+'+09:00'));
  await page.setViewportSize({width:320,height:820});
  const muju=page.locator('#event-muju');
  const amadera=page.locator('#event-amadera');
  await freeze('2026-11-28T23:59:59');
  await page.goto(home);
  await expect(amadera).toBeVisible();
  await expect(muju).toBeHidden();
  await freeze('2026-11-29T00:00:00');
  await page.reload();
  await expect(amadera).toBeHidden();
  await expect(muju.locator('[data-event-status]')).toHaveText('開催予定');
  const link=muju.getByRole('link',{name:'生誕800年 無住がみた鎌倉'});
  const box=await link.boundingBox();
  expect(box.height).toBeGreaterThanOrEqual(44);
  expect(box.x+box.width).toBeLessThanOrEqual(320);
  await link.click();
  await expect(page).toHaveURL(/knowledge\/ti2\.html#event-muju-kamakura$/);
  const note=page.locator('#event-muju-kamakura');
  await expect(note).toContainText('12月29日〜1月3日は休館');
  await expect(note).toContainText('会場は散策コースとは別');
  await freeze('2026-12-12T00:00:00');
  await page.goto(home);
  await expect(muju.locator('[data-event-status]')).toHaveText('会期中');
  await freeze('2027-02-27T23:59:59');
  await page.reload();
  await expect(muju).toBeVisible();
  await freeze('2027-02-28T00:00:00');
  await page.reload();
  await expect(muju).toBeHidden();
  await expect(page.locator('#local-events article:visible')).toHaveCount(1);
  await expect(page.locator('#event-kokuhoukan-closure-2026')).toBeVisible();
});

test('Reigenkaku is a dated Hase detour, not a course stop, and expires in JST', async ({page})=>{
  const freeze=date=>page.clock.setFixedTime(new Date(date+'+09:00'));
  await page.setViewportSize({width:320,height:820});
  const card=page.locator('#event-reigenkaku');
  const note=page.locator('#event-near-reigenkaku');
  await freeze('2026-11-27T23:59:59');
  await page.goto(home);
  await expect(card).toBeHidden();
  await freeze('2026-11-28T00:00:00');
  await page.reload();
  await expect(page.locator('#event-amadera')).toBeVisible();
  const link=card.getByRole('link',{name:/霊源閣 特別公開/});
  await expect(link).toBeVisible();
  const box=await link.boundingBox();
  expect(box.x+box.width).toBeLessThanOrEqual(320);
  expect(box.height).toBeGreaterThanOrEqual(44);
  await link.click();
  await expect(page).toHaveURL(/knowledge\/g11\.html#event-near-reigenkaku$/);
  await expect(note).toBeVisible();
  await expect(note).toContainText('最終入館15:00');
  await expect(note.getByRole('link',{name:'主催者ガイド（PDF）'})).toHaveAttribute('href',/^https:/);
  await expect(page.locator('.spot-list')).not.toContainText('霊源閣');
  await freeze('2026-11-29T23:59:59');
  await page.reload();
  await expect(note).toBeVisible();
  await page.goto(home);
  await expect(card).toBeVisible();
  await expect(page.locator('#event-muju')).toBeVisible();
  await freeze('2026-11-30T00:00:00');
  await page.reload();
  await expect(card).toBeHidden();
  await page.goto('/kuranpo/knowledge/g11.html#event-near-reigenkaku');
  await expect(note).toBeHidden();
  await expect(page.locator('#event-at-hasedera')).toBeVisible();
});

test('Engakuji beginner zazen follows Japan dates and the existing route link',async({page})=>{
 const freeze=t=>page.clock.setFixedTime(new Date(t+'+09:00'));
 await page.setViewportSize({width:320,height:820});
 const card=page.locator('#event-engakuji-zazen');
 await freeze('2026-11-29T23:59:59'); await page.goto(home); await expect(card).toBeHidden();
 await freeze('2026-11-30T00:00:00'); await page.reload();
 await expect(card).toBeVisible(); await expect(card.locator('[data-event-status]')).toHaveText('開催予定');
 expect(await card.evaluate(x=>{const r=x.getBoundingClientRect();return r.width>0&&r.left>=0&&r.right<=document.documentElement.clientWidth;})).toBe(true);
 await card.getByRole('link').click();
 await expect(page).toHaveURL(/knowledge\/re1\.html#event-at-engakuji-zazen$/);
 const note=page.locator('#event-at-engakuji-zazen');
 await expect(note).toBeVisible(); await expect(note).toContainText('椅子での参加');
 await expect(note.getByRole('link')).toHaveAttribute('href','https://www.engakuji.or.jp/news/38648/');
 await freeze('2026-12-09T23:59:59'); await page.goto(home);
 await expect(card.locator('[data-event-status]')).toHaveText('本日開催');
 await freeze('2026-12-10T00:00:00'); await page.reload(); await expect(card).toBeHidden();
 await page.goto('/kuranpo/knowledge/re1.html'); await expect(note).toBeHidden();
 await expect(page.locator('.spot-list')).toContainText('円覚寺');
});

test('December Kakuonji guide dates and temple admission stay separate in Japan time', async ({page})=>{
  const go=async(date)=>{await page.clock.setFixedTime(new Date(date+'+09:00'));await page.goto(home);};
  const card=page.locator('#event-izakama-kakuonji');
  const note=page.locator('#event-at-izakama-kakuonji');
  const days=card.locator('[data-event-day]:visible');
  await page.setViewportSize({width:320,height:820});
  await go('2026-11-28T23:59:59');
  await expect(card).toBeHidden();
  await go('2026-11-29T00:00:00');
  await expect(card.locator('[data-event-status]')).toHaveText('開催予定');
  await expect(days).toHaveCount(2);
  expect(await card.evaluate(e=>e.getBoundingClientRect().right<=document.documentElement.clientWidth)).toBe(true);
  await card.getByRole('link').click();
  await expect(page).toHaveURL(/knowledge\/g8\.html#event-at-izakama-kakuonji$/);
  await expect(note.getByRole('link')).toHaveAttribute('href','https://kamakura-guide.org/izakama');
  await expect(note).toContainText('当日10:00から先着受付');
  await expect(page.locator('#event-at-kakuonji')).toBeVisible();
  await go('2026-12-06T12:00:00');
  await expect(card.locator('[data-event-status]')).toHaveText('本日開催');
  await go('2026-12-07T12:00:00');
  await expect(card.locator('[data-event-status]')).toHaveText('開催予定');
  await expect(days).toHaveText('13');
  await go('2026-12-13T23:59:59');
  await expect(card.locator('[data-event-status]')).toHaveText('本日開催');
  await card.getByRole('link').click();
  await expect(note).toBeVisible();
  await expect(page.locator('#event-at-kakuonji')).toBeHidden();
  await go('2026-12-14T00:00:00');
  await expect(card).toBeHidden();
  await page.goto('/kuranpo/knowledge/g8.html#event-at-izakama-kakuonji');
  await expect(note).toBeHidden();
});

test('Kita-Kamakura guide matches two courses without replacing their walk, expires in JST', async ({page})=>{
  const clock=async(date)=>page.clock.setFixedTime(new Date(date+'+09:00'));
  const card=page.locator('#event-izakama-kita');
  const note=page.locator('#event-at-izakama-kita');
  await page.setViewportSize({width:320,height:820});
  await clock('2026-11-29T00:00:00');
  await page.goto('/kuranpo/knowledge/re2.html#event-at-izakama-kita');
  await expect(note).toBeVisible();
  await expect(note).toContainText('1,960円');
  await expect(page.locator('.spot-list')).toContainText('円応寺');
  await clock('2026-12-13T23:59:59');
  await page.goto(home);
  await expect(card).toBeHidden();
  await expect(page.locator('#event-izakama-kakuonji')).toBeVisible();
  await clock('2026-12-14T00:00:00');
  await page.reload();
  await expect(card.locator('[data-event-status]')).toHaveText('開催予定');
  expect(await card.evaluate(el=>el.getBoundingClientRect().right<=document.documentElement.clientWidth)).toBe(true);
  await card.getByRole('link').click();
  await expect(page).toHaveURL(/knowledge\/g4\.html#event-at-izakama-kita$/);
  await expect(note).toContainText('10:00から受付。10:30に出発');
  await expect(note.getByRole('link')).toHaveAttribute('href','https://kamakura-guide.org/izakama');
  await expect(page.locator('.spot-list')).toContainText('円応寺');
  await clock('2026-12-20T23:59:59');
  await page.goto(home);
  await expect(card.locator('[data-event-status]')).toHaveText('本日開催');
  await clock('2026-12-21T00:00:00');
  await page.reload();
  await expect(card).toBeHidden();
  for (const route of ['g4','re2']) {
    await page.goto('/kuranpo/knowledge/'+route+'.html#event-at-izakama-kita');
    await expect(note).toBeHidden();
  }
});

test('Archived Gochinza shrine notice retains its official dates and link after the home card is retired',async({page})=>{
  const freeze=t=>page.clock.setFixedTime(new Date(t+'+09:00'));
  const note=page.locator('#event-at-gochinza');
  await page.setViewportSize({width:320,height:820});
  await freeze('2026-11-28T23:59:59'); await page.goto('/kuranpo/knowledge/g2.html#event-at-gochinza');
  await expect(note).toBeHidden();
  await freeze('2026-11-29T00:00:00'); await page.reload();
  await expect(note).toBeVisible();
  await expect(note).toContainText('17時頃から（神奈川県民俗芸能保存協会の案内）');
  await expect(note.getByRole('link',{name:'鶴岡八幡宮の祭典案内'})).toHaveAttribute('href','https://www.hachimangu.or.jp/matsuri/');
  await expect(page.locator('#event-at-koshinpo')).toBeVisible();
  await freeze('2026-12-16T23:59:59'); await page.reload();
  await expect(note).toBeVisible();
  await freeze('2026-12-17T00:00:00'); await page.reload();
  await expect(note).toBeHidden();
  await expect(page.locator('#event-at-koshinpo')).toBeVisible();
  await page.goto(home);
  await expect(page.locator('#event-gochinza')).toBeHidden();
});

test('Watsuji House tour replaces the expired home card, links to G2, and follows the three official JST dates',async({page})=>{
  const freeze=t=>page.clock.setFixedTime(new Date(t+'+09:00'));
  const card=page.locator('#event-watsuji-tour-2026-2027');
  const note=page.locator('#event-at-watsuji-tour-2026-2027');
  await page.setViewportSize({width:320,height:820});
  await freeze('2026-12-16T23:59:59'); await page.goto(home);
  await expect(card).toBeHidden();
  await freeze('2026-12-17T00:00:00'); await page.reload();
  await expect(card).toBeVisible();
  await expect(card.locator('[data-event-status]')).toHaveText('開催予定');
  await expect(card.locator('[data-event-day]:visible')).toHaveCount(3);
  await expect(card).toContainText('各日13:30、鏑木清方記念美術館集合');
  expect(await card.evaluate(el=>{const r=el.getBoundingClientRect();return r.width>0&&r.left>=0&&r.right<=document.documentElement.clientWidth;})).toBe(true);
  const link=card.getByRole('link',{name:'旧和辻邸を訪ねる展示解説ツアー'});
  expect((await link.boundingBox()).height).toBeGreaterThanOrEqual(44);
  await link.click();
  await expect(page).toHaveURL(/knowledge\/g2\.html#event-at-watsuji-tour-2026-2027$/);
  await expect(note).toBeVisible();
  await expect(note).toContainText('ふだんは非公開');
  await expect(note).toContainText('事前申込不要、参加無料（両館の観覧料別）');
  await expect(note.getByRole('link',{name:'川喜多映画記念館の案内'})).toHaveAttribute('href','https://kamakura-kawakita.org/kevents/20261224_kktour/');
  await expect(note.getByRole('link',{name:'鏑木清方記念美術館の案内'})).toHaveAttribute('href','https://www.kamakura-arts.or.jp/kaburaki/news/yukutoshikurutoshi2026.html');
  await expect(page.locator('#event-at-koshinpo')).toBeVisible();
  for(const [date,status,count] of [
    ['2026-12-24','本日開催',3],['2026-12-25','開催予定',2],
    ['2027-01-07','本日開催',2],['2027-01-08','開催予定',1],
    ['2027-01-11','本日開催',1]
  ]){
    await freeze(date+'T12:00:00'); await page.goto(home);
    await expect(card.locator('[data-event-status]')).toHaveText(status);
    await expect(card.locator('[data-event-day]:visible')).toHaveCount(count);
    await expect(card).toBeVisible();
  }
  await freeze('2027-01-11T23:59:59'); await page.goto(home);
  await expect(card).toBeVisible();
  await freeze('2027-01-12T00:00:00'); await page.reload();
  await expect(card).toBeHidden();
  await page.goto('/kuranpo/knowledge/g2.html#event-at-watsuji-tour-2026-2027');
  await expect(note).toBeHidden();
  await expect(page.locator('#event-at-koshinpo')).toBeVisible();
});

test('覚園寺の通常拝観休止は最終日までとし、初詣の範囲を区別する', async ({page})=>{
  for(const [when,visible] of [['2026-12-16T23:59:59+09:00',false],['2026-12-17T00:00:00+09:00',true],['2027-01-07T23:59:59+09:00',true],['2027-01-08T00:00:00+09:00',false]]) {
    await page.clock.setFixedTime(new Date(when));
    await page.goto('/kuranpo/');
    const card=page.locator('#event-kakuonji-winter');
    if(visible) {
      await expect(card).toBeVisible();
      await expect(card).toContainText('元日から薬師堂まで参拝可');
    } else await expect(card).toBeHidden();
  }
  await page.goto('/kuranpo/knowledge/g8.html#kakuonji-winter-hours');
  await expect(page.locator('#kakuonji-winter-hours')).toContainText('通常拝観は1月8日から');
});

test('建長寺の仏画展は本番の6日前から最終日まで、建長寺の立ち寄り先へつなぐ', async ({page})=>{
  for(const [when,visible] of [['2026-12-09T23:59:59+09:00',false],['2026-12-10T00:00:00+09:00',true],['2026-12-20T23:59:59+09:00',true],['2026-12-21T00:00:00+09:00',false]]) {
    await page.clock.setFixedTime(new Date(when));
    await page.goto('/kuranpo/');
    const card=page.locator('#event-kenchoji-butsuga');
    const note=page.locator('#event-at-kenchoji-butsuga');
    if(visible) {
      await expect(card).toBeVisible();
      await card.getByRole('link').click();
      await expect(page).toHaveURL(/knowledge\/g4\.html#event-at-kenchoji-butsuga$/);
      await expect(note).toBeVisible();
      await expect(note).toContainText('初日は11:00から、最終日は15:00まで');
      await expect(note).toContainText('拝観料別途');
      await expect(note.getByRole('link',{name:'鎌倉芸術祭の公式案内'})).toHaveAttribute('href','https://kamakura-geijutsusai.com/2026/27.html');
    } else {
      await expect(card).toBeHidden();
      await page.goto('/kuranpo/knowledge/g4.html');
      await expect(note).toBeHidden();
    }
  }
});

test('Hokokuji January sessions replace December, stay visible through the last day, then expire', async ({page})=>{
  const top='#event-hokokuji-january', stop='#event-at-hokokuji-january';
  for(const [date,label] of [['2026-12-19',''],['2026-12-20','開催予定'],['2027-01-08','本日開催'],['2027-01-09','開催予定'],['2027-01-16','本日開催'],['2027-01-17','']]){
    await page.clock.setFixedTime(new Date(date+'T12:00:00+09:00'));
    for(const path of [home,...['g9','pe13','re3','ti9'].map(key=>'/kuranpo/knowledge/'+key+'.html')]){
      await page.goto(path);
      const n=page.locator(path===home?top:stop);
      if(!label) {await expect(n).toBeHidden();continue;}
      await expect(n).toBeVisible();
      await expect(n.locator('[data-event-status]')).toHaveText(label);
      if(date>='2027-01-09') await expect(n.locator('[data-event-day="2027-01-08"]')).toBeHidden();
      await expect(n.getByRole('link',{name:'公式案内'})).toHaveAttribute('href','https://www.trip-kamakura.com/subsite/topics.php?id=122');
    }
  }
});

test('Hasedera overnight viewing has separate JST dates and does not promise bell tickets', async ({page})=>{
  await page.setViewportSize({width:320,height:840});
  for(const [date,visible] of [['2026-12-23',false],['2026-12-24',true],['2026-12-31',true],['2027-01-01',true],['2027-01-02',false]]){
    await page.clock.setFixedTime(new Date(date+'T12:00:00+09:00'));
    for(const path of [home,'/kuranpo/knowledge/g11.html','/kuranpo/knowledge/re10.html']){
      await page.goto(path);
      const n=page.locator(path===home?'#event-hasedera-new-year':'#event-at-hasedera-new-year');
      if(!visible){await expect(n).toBeHidden();continue;}
      await expect(n).toBeVisible();
      await expect(n).toContainText('23:00再開門');
      await expect(n).toContainText('8:00まで無料拝観');
      if(path!==home) await expect(n).toContainText('当日券はありません');
    }
  }
});

test('Engakuji: the regular zazen break is distinct from the December 9 evening session', async ({page})=>{
  await page.setViewportSize({width:320,height:840});
  const url='/kuranpo/knowledge/re1.html';
  for(const [time, visible, night] of [
    ['2026-12-09T19:00:00',false,true],
    ['2026-12-22T23:59:59',false,false],
    ['2026-12-23T00:00:00',true,false],
    ['2026-12-26T00:00:00',true,false],
    ['2027-01-03T23:59:59',true,false],
    ['2027-01-04T00:00:00',false,false],
  ]){
    await page.clock.setFixedTime(new Date(time+'+09:00'));
    for(const path of [home,url]){
      await page.goto(path);
      const card=page.locator(path===home?'#event-engakuji-zazen-pause':'#event-at-engakuji-zazen-pause');
      const evening=page.locator(path===home?'#event-engakuji-zazen':'#event-at-engakuji-zazen');
      if(night) await expect(evening).toBeVisible(); else await expect(evening).toBeHidden();
      if(!visible){await expect(card).toBeHidden();continue;}
      await expect(card).toBeVisible();
      await expect(card).toContainText('休会');
      await expect(card.locator('time')).toHaveCount(2);
      await expect(card.locator('a[href="https://www.engakuji.or.jp/news/39301/"]')).toBeVisible();
      if(path===home) await expect(card.locator('h3 a')).toHaveAttribute('href','knowledge/re1.html#event-at-engakuji-zazen-pause');
    }
  }
});

test('Kotoku-in opening exception shows at the exact stops and expires in Japan', async ({page})=>{
  await page.setViewportSize({width:320,height:840});
  for(const [date,visible] of [['2026-12-02T23:59:59+09:00',false],['2026-12-03T00:00:00+09:00',true],['2026-12-12T12:00:00+09:00',true],['2026-12-13T23:59:59+09:00',true],['2026-12-14T00:00:00+09:00',false]]){
    await page.clock.setFixedTime(new Date(date));
    for(const path of [home,...['g11','re10','pe6','ti6'].map(c=>'/kuranpo/knowledge/'+c+'.html')]){
      await page.goto(path);
      const card=page.locator(path===home?'#event-kotokuin-december-hours':'#event-at-kotokuin-december-hours');
      if(!visible){await expect(card).toBeHidden();continue;}
      await expect(card).toBeVisible();
      await expect(card).toContainText('11:00開門');
      await expect(card).toContainText('16:15終了');
      if(path!==home) await expect(card).toContainText('両日とも閉門時間に変更はありません');
      const box=await card.boundingBox();
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x+box.width).toBeLessThanOrEqual(321);
      if(path===home) await expect(card.locator('h3 a')).toHaveAttribute('href','knowledge/g11.html#event-at-kotokuin-december-hours');
    }
  }
});

test('Seven Gods walk links to Jochiji, distinguishes the event from the ordinary route and expires at JST midnight', async ({page})=>{
  await page.setViewportSize({width:320,height:840});
  const venue='/kuranpo/knowledge/re1.html';
  const intro='#event-seven-gods-walk-2027';
  const detail='#event-at-seven-gods-walk-2027';
  for(const [time,status] of [['2026-12-02T23:59:59',''],['2026-12-03T00:00:00','開催予定'],['2027-01-15T23:59:59','開催予定'],['2027-01-23T23:59:59','本日開催'],['2027-01-24T00:00:00','']]){
    await page.clock.setFixedTime(new Date(time+'+09:00'));
    await page.goto(home);
    const card=page.locator(intro);
    if(status){
      await expect(card).toBeVisible();
      await expect(card.locator('[data-event-status]')).toHaveText(status);
      const box=await card.boundingBox();
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x+box.width).toBeLessThanOrEqual(321);
      await card.locator('h3 a').click();
      await expect(page).toHaveURL(/re1\.html#event-at-seven-gods-walk-2027$/);
      const note=page.locator(detail);
      await expect(note).toBeVisible();
      await expect(note).toContainText('通常コースとは異なります');
      await expect(note.locator('time[datetime="2027-01-15"]')).toBeVisible();
      await expect(note.locator('a')).toHaveCount(2);
    }else{
      await expect(card).toBeHidden();
      await page.goto(venue);
      await expect(page.locator(detail)).toBeHidden();
    }
  }
});


test('Kokuhoukan closure notice is separate from the exhibit and expires in JST', async ({page})=>{
  const freeze=t=>page.clock.setFixedTime(new Date(t+'+09:00'));
  const card=page.locator('#event-kokuhoukan-closure-2026');
  await freeze('2026-12-03T23:59:59');
  await page.goto(home);
  await expect(card).toBeHidden();
  await freeze('2026-12-04T00:00:00');
  await page.reload();
  await expect(card).toBeVisible();
  await expect(page.locator('#event-zuisenji700')).toBeVisible();
  await card.getByRole('link').click();
  await expect(page).toHaveURL(/knowledge\/g2\.html#notice-kokuhoukan-closure-2026$/);
  await expect(page.locator('#notice-kokuhoukan-closure-2026 a')).toHaveAttribute('href', /r8_schedule\.pdf$/);
  await freeze('2027-03-31T23:59:59');
  await page.goto(home);
  await expect(card).toBeVisible();
  await freeze('2027-04-01T00:00:00');
  await page.reload();
  await expect(card).toBeHidden();
  await expect(page.locator('#local-events')).toBeHidden();
});
