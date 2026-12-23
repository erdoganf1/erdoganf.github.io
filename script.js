'use strict';
(() => {
  const menu = document.querySelector('.menu');
  const nav = document.querySelector('#navigation');
  if (menu && nav) {
    const header = document.querySelector('.site-header');
    const navLinks = Array.from(header.querySelectorAll('[data-nav-key]'));
    const isHome = location.pathname === '/' || location.pathname.endsWith('/index.html');
    const pageKey = isHome ? 'about' : location.pathname.split('/').pop().replace(/\.html$/, '');
    const primaryKeys = new Set(['about','news','projects','students','publications','insights']);
    const setOpen = open => {
      menu.setAttribute('aria-expanded', String(open));
      menu.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
      nav.classList.toggle('open', open);
    };
    menu.addEventListener('click', () => setOpen(menu.getAttribute('aria-expanded') !== 'true'));
    navLinks.forEach(link => link.addEventListener('click', () => setOpen(false)));
    document.addEventListener('click', event => {
      if (!event.target.closest('.menu-wrap')) setOpen(false);
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && nav.classList.contains('open')) {
        setOpen(false); menu.focus();
      }
    });
    const setCurrent = key => {
      navLinks.forEach(link => {
        const active = link.dataset.navKey === key;
        link.classList.toggle('nav-current', active);
        if (active) link.setAttribute('aria-current', isHome ? 'location' : 'page');
        else link.removeAttribute('aria-current');
      });
      menu.classList.toggle('menu-current', !primaryKeys.has(key));
    };
    // On the home page, reflect the current anchored section; on a separate
    // page, keep its navigation link highlighted regardless of scrolling.
    if (isHome) {
      const sections = ['about','teaching','recognition','contact'].map(id => [id,document.getElementById(id)]).filter(([,section]) => section);
      let queued = false;
      const update = () => {
        let key = 'about';
        const offset = header.getBoundingClientRect().height + 80;
        for (const [id,section] of sections) {
          if (section.getBoundingClientRect().top <= offset) key = id;
        }
        setCurrent(key);
        queued = false;
      };
      const schedule = () => { if (!queued) { queued = true; requestAnimationFrame(update); } };
      window.addEventListener('scroll', schedule, {passive:true});
      window.addEventListener('hashchange', schedule);
      window.addEventListener('resize', schedule, {passive:true});
      update();
    } else setCurrent(pageKey);
  }
  const filters = Array.from(document.querySelectorAll('.filter'));
  const publications = Array.from(document.querySelectorAll('.publication'));
  filters.forEach(button => button.addEventListener('click', () => {
    filters.forEach(filter => {
      const active = filter === button;
      filter.classList.toggle('active', active);
      filter.setAttribute('aria-pressed', String(active));
    });
    publications.forEach(publication => {
      publication.hidden = button.dataset.filter !== 'all' && publication.dataset.category !== button.dataset.filter;
    });
  }));
})();
