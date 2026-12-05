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
