(() => {
  'use strict';
  const dialog = document.getElementById('figure-dialog');
  const image = document.getElementById('figure-enlarged');
  const title = document.getElementById('figure-dialog-title');
  const original = document.getElementById('figure-original');
  document.querySelectorAll('[data-figure]').forEach(link => {
    link.addEventListener('click', event => {
      if (!dialog.showModal || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      title.textContent = link.dataset.caption;
      image.alt = link.dataset.caption;
      image.src = link.href;
      original.href = link.href;
      dialog.showModal();
    });
  });
  document.getElementById('figure-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const r = dialog.getBoundingClientRect();
    if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialog.close();
  });
  const tabs = [...document.querySelectorAll('[role="tab"]')];
  function selectTab(tab) {
    for (const item of tabs) {
      const selected = item === tab;
      item.setAttribute('aria-selected', String(selected));
      item.tabIndex = selected ? 0 : -1;
      document.getElementById(item.getAttribute('aria-controls')).hidden = !selected;
    }
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => selectTab(tab));
    tab.addEventListener('keydown', event => {
      let target;
      if (event.key === 'ArrowRight') target = tabs[(index + 1) % tabs.length];
      if (event.key === 'ArrowLeft') target = tabs[(index + tabs.length - 1) % tabs.length];
      if (event.key === 'Home') target = tabs[0];
      if (event.key === 'End') target = tabs.at(-1);
      if (target) { event.preventDefault(); selectTab(target); target.focus(); }
    });
  });
  const links = [...document.querySelectorAll('.section-nav a')];
  const groups = links.map(link => ({link, section:document.querySelector(link.hash)}));
  let scheduled = false;
  function updateNav() {
    scheduled = false;
    let current = groups[0];
    for (const group of groups) if (group.section.getBoundingClientRect().top < 160) current = group;
    for (const group of groups) {
      if (group === current) group.link.setAttribute('aria-current', 'location');
      else group.link.removeAttribute('aria-current');
    }
  }
  window.addEventListener('scroll', () => {
    if (!scheduled) { scheduled = true; requestAnimationFrame(updateNav); }
  }, {passive:true});
  updateNav();
})();
