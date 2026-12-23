'use strict';
(() => {
  const cards = Array.from(document.querySelectorAll('#publication-list .publication'));
  const search = document.getElementById('publication-search');
  const year = document.getElementById('publication-year');
  const count = document.getElementById('publication-count');
  const empty = document.getElementById('publication-empty');
  const buttons = Array.from(document.querySelectorAll('.filter'));
  const years = [...new Set(cards.map(card => card.querySelector('.pub-year').textContent.trim()))].sort((a,b) => Number(b)-Number(a));
  years.forEach(value => { const option = document.createElement('option'); option.value = value; option.textContent = value; year.append(option); });
  const normalize = text => text.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const refresh = () => {
    const category = buttons.find(button => button.getAttribute('aria-pressed') === 'true')?.dataset.filter || 'all';
    const terms = normalize(search.value).trim().split(/\s+/).filter(Boolean);
    let visible = 0;
    cards.forEach(card => {
      const text = normalize(card.textContent);
      const match = (category === 'all' || card.dataset.category === category)
        && (year.value === 'all' || card.querySelector('.pub-year').textContent.trim() === year.value)
        && terms.every(term => text.includes(term));
      card.hidden = !match;
      if (match) visible++;
    });
    count.textContent = visible + ' of ' + cards.length + ' publications';
    empty.hidden = visible > 0;
  };
  buttons.forEach(button => button.addEventListener('click', refresh));
  search.addEventListener('input', refresh);
  year.addEventListener('change', refresh);
  refresh();
})();
