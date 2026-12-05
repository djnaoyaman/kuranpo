// Regenerate the reader's traditional site furniture from the homepage styles.
// Run after changing the design of the site's navigation or colophon.
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium } = require('@playwright/test');
const root = path.resolve(__dirname, '..');

(async () => {
  const html = await fs.readFile(path.join(root, 'index.html'), 'utf8');
  const style = html.match(/<style>([\s\S]*?)<\/style>/)[1];
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? {executablePath:process.env.CHROMIUM_PATH} : {});
  try {
    const page = await browser.newPage();
    await page.setContent('<style>' + style + '</style>');
    const css = await page.evaluate(() => {
      const frame = /\.(?:topbar|hamburger|drawer|dl-set|sw|colophon|co-|footnotes|fn-|editor-mark|em-name|em-label|mincho)(?:[\w-]*)\b/;
      function collect(rules) {
        const lines = [];
        for (const rule of rules) {
          if (rule instanceof CSSMediaRule || rule instanceof CSSSupportsRule) {
            const inner = collect(rule.cssRules);
            if (inner) lines.push(rule.cssText.split('{')[0] + '{\n' + inner + '\n}');
          } else if (rule instanceof CSSStyleRule) {
            const keep = rule.selectorText.split(/,(?![^()]*\))/).map(s => s.trim())
              .filter(s => frame.test(s) || ['*', 'html', 'body', ':root', 'a'].includes(s));
            if (keep.length) lines.push(keep.join(', ') + ' { ' + rule.style.cssText + ' }');
          }
        }
        return lines.join('\n');
      }
      return collect(document.styleSheets[0].cssRules);
    });
    await fs.writeFile(path.join(root,'azumakagami','frame.css'),'/* Generated from index.html by scripts/azuma_frame_css.cjs. */\n'+css+'\n');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode=1; });
