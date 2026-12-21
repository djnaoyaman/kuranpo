(() => {
  // Display policy for this series only; source dates and the production ledger stay intact.
  if (document.body?.dataset.page !== 'azumakagami') return;
  const isLabel = (node, labels) => labels.includes(node?.textContent.trim());
  const timeLabels = ['翻訳日：', '翻訳日:', '配信予定日時（日本時間）：', '公開日：'];
  for (const label of document.querySelectorAll('section.note[aria-label="訳者と次回予告"] > .note-body > p > strong')) {
    if (!isLabel(label, timeLabels)) continue;
    let before = label.previousSibling;
    while (before?.nodeType === Node.TEXT_NODE && !before.textContent.trim()) {
      const prev = before.previousSibling;
      before.remove();
      before = prev;
    }
    if (before?.nodeName === 'BR') before.remove();
    for (let node = label.nextSibling; node; ) {
      if (node.nodeType === Node.ELEMENT_NODE && node.matches('br, strong')) break;
      const next = node.nextSibling;
      node.remove();
      node = next;
    }
    label.remove();
  }
  for (const paragraph of document.querySelectorAll('.edition-info > .note-body > p')) {
    if (/^(初公開|公開日|翻訳日)[：:\s]/.test(paragraph.textContent.trim()) && paragraph.querySelector('time')) {
      paragraph.remove();
    }
  }
  for (const stamp of document.querySelectorAll('nav.series-hierarchy > time[data-serial-date], .toc time.serial-date')) stamp.remove();
  for (const row of document.querySelectorAll('footer.colophon .co-dl > div')) {
    if (isLabel(row.querySelector('dt'), ['最終更新', '公開日', '翻訳日'])) row.remove();
  }
  for (const mark of document.querySelectorAll('.editor-mark-section > .editor-mark-sub')) {
    if (/^(最終更新|公開日|翻訳日)[：:]/.test(mark.textContent.trim())) mark.remove();
  }
})();
(() => {
  const menu = document.getElementById('drawer');
  const trigger = document.getElementById('hamburgerBtn');
  const close = document.getElementById('drawerClose');
  const overlay = document.getElementById('drawerOverlay');
  let previousOverflow = '';
  menu.inert = true;
  function setOpen(open) {
    if (open === (trigger.getAttribute('aria-expanded') === 'true')) return;
    if (open) previousOverflow = document.body.style.overflow;
    menu.inert = !open;
    menu.classList.toggle('open', open);
    overlay.classList.toggle('open', open);
    trigger.setAttribute('aria-expanded', String(open));
    if (open) {
      menu.setAttribute('aria-hidden', 'false');
      close.focus({preventScroll:true});
    } else {
      trigger.focus({preventScroll:true});
      menu.setAttribute('aria-hidden', 'true');
    }
    document.body.style.overflow = open ? 'hidden' : previousOverflow;
  }
  trigger.addEventListener('click', () => setOpen(menu.inert));
  close.addEventListener('click', () => setOpen(false));
  overlay.addEventListener('click', () => setOpen(false));
  menu.addEventListener('click', e => { if (e.target.closest('a')) setOpen(false); });
  document.addEventListener('keydown', e => {
    if (menu.inert) return;
    if (e.key === 'Escape') setOpen(false);
    if (e.key !== 'Tab') return;
    const last = menu.querySelector('a:last-child');
    if (e.shiftKey && document.activeElement === close) { e.preventDefault(); last.focus(); }
    if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); close.focus(); }
  });
  window.addEventListener('pageshow', () => setOpen(false));
})();
