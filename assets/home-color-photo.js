/* Keep one photo in the appropriate masthead when the visitor switches themes. */
(() => {
  const photo = document.querySelector('.home-color-photo');
  if (!photo || document.body.dataset.page !== 'index') return;
  const origin = document.createComment('home-color-photo');
  photo.before(origin);
  const move = () => {
    const hero = document.documentElement.dataset.theme === 'monochrome'
      ? document.querySelector('.b-scene .type-hero')
      : null;
    const anchor = hero || origin;
    if (anchor.nextSibling !== photo) anchor.after(photo);
  };
  const observer = new MutationObserver(move);
  observer.observe(document.documentElement, {attributes:true,attributeFilter:['data-theme']});
  observer.observe(document.body, {childList:true});
  move();
})();
