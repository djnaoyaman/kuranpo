(() => {
  'use strict';
  const cards = [...document.querySelectorAll('[data-study]')];
  if (!cards.length) return;
  const buttons = [...document.querySelectorAll('[data-filter]')];
  const input = document.querySelector('#study-search');
  const count = document.querySelector('#result-count');
  const empty = document.querySelector('#no-results');
  let category = 'すべて';
  const normalize = text => text.normalize('NFKC').toLocaleLowerCase('ja');
  function filter() {
    const query = normalize(input.value.trim());
    let shown = 0;
    cards.forEach(card => {
      const match = (category === 'すべて' || card.dataset.category === category) && normalize(card.dataset.search).includes(query);
      card.hidden = !match;
      if (match) shown++;
    });
    count.textContent = `${shown}件の考察`;
    empty.hidden = shown > 0;
  }
  buttons.forEach(button => button.addEventListener('click', () => {
    category = button.dataset.filter;
    buttons.forEach(item => item.setAttribute('aria-pressed', String(item === button)));
    filter();
  }));
  input.addEventListener('input', filter);
})();
