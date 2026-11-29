const {test, expect}=require('@playwright/test');
const {chromium, webkit}=require('playwright');

for (const [name, engine] of Object.entries({chromium, webkit})) {
  test(`Japanese event titles and venues do not collapse on mobile (${name})`, async ()=>{
    const browser=await engine.launch();
    try {
      const c=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,timezoneId:'Asia/Singapore'});
      await c.route('**/*',r=>new URL(r.request().url()).origin==='http://127.0.0.1:4173'?r.continue():r.abort());
      const p=await c.newPage();
      await p.clock.setFixedTime(new Date('2026-11-29T12:25:00+09:00'));
      await p.goto('http://127.0.0.1:4173/kuranpo/');
      for(const theme of ['monochrome','traditional']){
        await p.evaluate(theme=>{document.documentElement.dataset.theme=theme;},theme);
        for(const width of [320,390,430,680]){
          await p.setViewportSize({width,height:844});
          for(const id of ['reigenkaku','muju','zuisenji700','izakama-kakuonji']){
            const card=p.locator('#event-'+id);
            await expect(card).toBeVisible();
            const m=await card.evaluate(e=>{
              const rect=s=>e.querySelector(s)?.getBoundingClientRect().toJSON();
              const a=e.querySelector('h3 a'),t=a.firstChild;
              const range=document.createRange();
              range.selectNodeContents(t);
              return {card:e.getBoundingClientRect().toJSON(),head:rect('h3'),link:rect('h3 a'),
                period:rect('.event-period'),venue:rect('.event-venue'),lines:range.getClientRects().length,
                scroll:e.scrollWidth,client:e.clientWidth};
            });
            const hint=JSON.stringify({theme,width,id,m});
            expect(m.head.width,hint).toBeGreaterThan(m.card.width*.85);
            expect(m.lines,hint).toBeLessThanOrEqual(2);
            expect(m.link.height,hint).toBeGreaterThanOrEqual(44);
            expect(m.period.top+1,hint).toBeGreaterThanOrEqual(m.head.bottom);
            expect(m.scroll,hint).toBeLessThanOrEqual(m.client+1);
            if(id==='muju'){
              expect(m.venue.width,hint).toBeGreaterThan(m.card.width*.85);
              expect(m.venue.height,hint).toBeGreaterThan(0);
              expect(m.venue.top+1,hint).toBeGreaterThanOrEqual(m.period.bottom);
            }
          }
        }
      }
      await p.setViewportSize({width:390,height:844});
      await p.evaluate(()=>{document.documentElement.dataset.theme='monochrome';});
      await p.locator('#event-muju').screenshot({path:`test-results/event-reflow-${name}.png`});
      await p.locator('#event-muju h3 a').click();
      await expect(p).toHaveURL(/knowledge\/ti2\.html#event-muju-kamakura$/);
    } finally { await browser.close(); }
  });
}
