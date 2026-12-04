/* Keep one photo in the appropriate masthead when the visitor switches themes. */
(() => {
  const photo = document.querySelector('.home-color-photo');
  if (!photo || document.body.dataset.page !== 'index') return;
  const image = photo.querySelector('img');
  if (!image) return;
  const frame = document.createElement('div');
  frame.className = 'home-photo-window';
  image.before(frame);
  frame.append(image);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let raf = 0;
  function paint() {
    raf = 0;
    if (reduced.matches || !frame.isConnected) return;
    const {top, height} = frame.getBoundingClientRect();
    const viewport = window.innerHeight;
    if (!height || top > viewport || top + height < 0) return;
    const start = Math.max(1, Math.min(viewport, top + window.scrollY));
    const span = start + height * .45;
    const progress = Math.max(-1, Math.min(1, 2 * (start - top) / span - 1));
    const handheld = window.innerWidth <= 720;
    const range = Math.min(handheld ? 68 : 136, height * (handheld ? .245 : .225));
    const offset = (progress * range).toFixed(2) + 'px';
    if (frame.style.getPropertyValue('--home-photo-shift') !== offset) {
      frame.style.setProperty('--home-photo-shift', offset);
    }
  }
  function update() {
    if (reduced.matches) {
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
      frame.style.removeProperty('--home-photo-shift');
      return;
    }
    if (!raf) raf = requestAnimationFrame(paint);
  }
  addEventListener('scroll', update, {passive:true});
  addEventListener('resize', update, {passive:true});
  addEventListener('pageshow', update);
  reduced.addEventListener?.('change', update);
  const origin = document.createComment('home-color-photo');
  photo.before(origin);
  const cover = origin.parentElement;
  const move = () => {
    const hero = document.documentElement.dataset.theme === 'monochrome'
      ? document.querySelector('.b-scene .type-hero')
      : null;
    if (hero) {
      if (photo.parentElement !== hero) hero.append(photo);
    } else if (origin.nextSibling !== photo) origin.after(photo);
    update();
  };
  const observer = new MutationObserver(move);
  observer.observe(document.documentElement, {attributes:true,attributeFilter:['data-theme']});
  observer.observe(cover, {childList:true});
  move();
})();
