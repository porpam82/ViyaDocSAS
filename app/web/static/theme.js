/* The only browser-persisted preference is this non-sensitive visual choice. */
(() => {
  document.documentElement.classList.add('js');
  let preference = 'system';
  try { const stored = localStorage.getItem('viyadocsas-theme'); if (['light', 'dark', 'system'].includes(stored)) preference = stored; } catch (_) {}
  const media = window.matchMedia('(prefers-color-scheme: dark)');
  function apply(value) {
    preference = value;
    document.documentElement.dataset.themePreference = value;
    document.documentElement.dataset.theme = value === 'system' ? (media.matches ? 'dark' : 'light') : value;
    document.querySelectorAll('[data-theme-select]').forEach(select => { select.value = value; });
  }
  apply(preference);
  media.addEventListener('change', () => { if (preference === 'system') apply(preference); });
  document.addEventListener('change', event => {
    if (!event.target.matches('[data-theme-select]')) return;
    apply(event.target.value);
    try { localStorage.setItem('viyadocsas-theme', preference); } catch (_) {}
  });
  document.addEventListener('DOMContentLoaded', () => apply(preference));
})();
