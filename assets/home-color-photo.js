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
    const progress = Math.max(-1, Math.min(1, 1.65 * (viewport - 2 * top - height) / (viewport + height)));
    const handheld = window.innerWidth <= 600;
    const range = Math.min(handheld ? 42 : 98, height * (handheld ? .17 : .155));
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
  const move = () => {
    const hero = document.documentElement.dataset.theme === 'monochrome'
      ? document.querySelector('.b-scene .type-hero')
      : null;
    const anchor = hero || origin;
    if (anchor.nextSibling !== photo) anchor.after(photo);
    update();
  };
  const observer = new MutationObserver(move);
  observer.observe(document.documentElement, {attributes:true,attributeFilter:['data-theme']});
  observer.observe(document.body, {childList:true});
  move();
})();
