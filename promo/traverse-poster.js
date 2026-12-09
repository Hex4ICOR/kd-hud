// Sessions owns eligibility. The dialog only receives a board key and the configured treatment duration.
/**
 * @param {{getPoster: () => {key: string, auto?: boolean, minutes?: number | null} | null,
 *   requireRefresh: () => void}} options
 */
window.initIdlePromo = function ({ getPoster, requireRefresh }) {
  const panel = document.getElementById('promo');
  const show = document.getElementById('b-promo');
  const back = document.getElementById('promo-back');
  const motion = document.getElementById('promo-motion');
  const art = document.getElementById('promo-art');
  const minutes = document.getElementById('promo-minutes');
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const IDLE_MS = 60_000;
  let lastInput = performance.now(), available = false, openedFor = null;
  let paused = false, pageAway = false;

  function activity() { lastInput = performance.now(); }

  function paintMotion() {
    motion.hidden = reducedMotion.matches;
    if (reducedMotion.matches) {
      if (art.firstElementChild?.id === 'promo-still') return;
      const still = new Image();
      still.id = 'promo-still';
      still.src = 'promo/climber-traverse-still.svg';
      still.alt = '';
      art.replaceChildren(still);
      return;
    }
    // An SVG document exposes its SMIL clock. Pause and Play keep the exact pose.
    let clip = art.querySelector('object');
    function syncClock() {
      const svg = clip.contentDocument?.documentElement;
      if (svg?.localName === 'svg') paused ? svg.pauseAnimations() : svg.unpauseAnimations();
    }
    if (!clip) {
      clip = document.createElement('object');
      clip.id = 'promo-climber';
      clip.type = 'image/svg+xml';
      clip.data = 'promo/climber-traverse.svg';
      clip.tabIndex = -1;
      clip.setAttribute('aria-hidden', 'true');
      clip.addEventListener('load', syncClock);
      art.replaceChildren(clip);
    }
    syncClock();
    motion.textContent = paused ? 'Play animation' : 'Pause animation';
  }

  function poster() {
    if (document.hidden || pageAway || !navigator.onLine
        || document.querySelector('.layer.show, dialog[open]:not(#promo)')) return null;
    return getPoster();
  }

  function close() {
    if (!panel.open) return;
    panel.close();
    art.replaceChildren();
    activity();
    if (!show.hidden) show.focus({ preventScroll: true });
  }

  function update({ force = false } = {}) {
    const view = poster();
    if (!!view !== available) activity();
    available = !!view;
    show.hidden = !available;
    if (panel.open && view?.key !== openedFor) {
      close();
      return;
    }
    if (!view) return;
    if (panel.open || force || (view.auto !== false && performance.now() - lastInput >= IDLE_MS)) {
      const duration = view.minutes ? `${view.minutes} ${view.minutes === 1 ? 'minute' : 'minutes'}` : '';
      if (minutes.textContent !== duration) minutes.textContent = duration;
      minutes.hidden = !duration;
      if (panel.open) return;
      openedFor = view.key;
      paintMotion();
      panel.showModal();
    }
  }

  show.addEventListener('click', () => update({ force: true }));
  back.addEventListener('click', close);
  panel.addEventListener('cancel', event => { event.preventDefault(); close(); });
  panel.addEventListener('keydown', event => {
    if (event.key === 'Tab' && !event.altKey && !event.ctrlKey && !event.metaKey) {
      // Safari may otherwise skip buttons when Full Keyboard Access is off.
      event.preventDefault();
      (document.activeElement === back && !motion.hidden ? motion : back).focus();
      return;
    }
    if (event.key.length !== 1 || event.key === ' ' || event.altKey
        || event.ctrlKey || event.metaKey || event.isComposing) return;
    event.preventDefault();
    event.stopPropagation();
    close();
  });
  panel.addEventListener('click', event => {
    if (!event.target.closest('button')) close();
  });
  motion.addEventListener('click', () => { paused = !paused; paintMotion(); });
  reducedMotion.addEventListener('change', () => { if (panel.open) paintMotion(); });

  for (const type of ['pointerdown', 'pointermove', 'keydown', 'wheel', 'click']) {
    document.addEventListener(type, event => { if (event.isTrusted) activity(); }, { capture: true, passive: true });
  }
  const overlays = new MutationObserver(() => update());
  document.querySelectorAll('.layer, dialog:not(#promo)').forEach(el => {
    overlays.observe(el, { attributes: true, attributeFilter: ['class', 'open'] });
  });
  function foreground() {
    activity();
    requireRefresh();
    update();
  }
  document.addEventListener('visibilitychange', foreground);
  for (const type of ['focus', 'offline', 'online']) {
    window.addEventListener(type, foreground);
  }
  window.addEventListener('pagehide', () => { pageAway = true; update(); });
  window.addEventListener('pageshow', event => {
    pageAway = false;
    if (event.persisted) foreground();
  });

  return { update, get open() { return panel.open; } };
};
