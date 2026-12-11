// Sessions owns eligibility. The dialog only receives a board key, the configured treatment duration
// and, when this iPad holds a welcome title for the venue, the words for three welcome screens.
/**
 * @param {{getPoster: () => {key: string, auto?: boolean, minutes?: number | null,
 *   welcome?: {title: string, venue: string, hours: string, where: string} | null} | null,
 *   requireRefresh: () => void}} options
 */
window.initIdlePromo = function ({ getPoster, requireRefresh }) {
  const panel = document.getElementById('promo');
  const show = document.getElementById('b-promo');
  const back = document.getElementById('promo-back');
  const motion = document.getElementById('promo-motion');
  const art = document.getElementById('promo-art');
  const minutes = document.getElementById('promo-minutes');
  const welcome = document.getElementById('promo-welcome');
  const screens = [...welcome.querySelectorAll('[data-screen]')];
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const IDLE_MS = 60_000;
  const SCREEN_MS = 12_000;
  let lastInput = performance.now(), available = false, openedFor = null;
  let paused = false, pageAway = false;
  // 0 is the poster. 1 to 3 are the welcome screens, shown only when the board passes a welcome.
  let screen = 0, turn = 0, welcomeWords = '';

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

  function paintScreen() {
    if (screen) panel.dataset.screen = String(screen); else delete panel.dataset.screen;
    welcome.hidden = !screen;
    for (const el of screens) el.hidden = el.dataset.screen !== String(screen);
  }

  function paintTurn() {
    clearInterval(turn);
    turn = 0;
    // With reduced motion the first welcome screen stays put: there is no button to stop a change.
    if (!panel.open || !welcomeWords || paused || reducedMotion.matches) return;
    turn = setInterval(() => { screen = (screen + 1) % (screens.length + 1); paintScreen(); }, SCREEN_MS);
  }

  function paintWelcome(view) {
    const w = view.welcome || null;
    const length = view.minutes ? `${view.minutes} ${view.minutes === 1 ? 'minute' : 'minutes'}` : '';
    const words = w ? JSON.stringify([w, length]) : '';
    if (words === welcomeWords) return;
    welcomeWords = words;
    if (w) {
      document.getElementById('promo-w-venue').textContent = w.venue;
      document.getElementById('promo-w-title').textContent = w.title;
      document.getElementById('promo-w-when').textContent = `Today, ${w.hours}${w.where ? '. ' + w.where : ''}`;
      document.getElementById('promo-w-length').textContent = length ? `${length} in the chair` : 'Time in the chair';
      document.getElementById('promo-w-sit').textContent = length ? `For your ${length} in the chair.` : 'For your time in the chair.';
    }
    screen = w ? 1 : 0;
    paintScreen();
    paintTurn();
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
    welcomeWords = '';
    screen = 0;
    paintScreen();
    paintTurn();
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
      if (panel.open) { paintWelcome(view); return; }
      openedFor = view.key;
      paintMotion();
      panel.showModal();
      paintWelcome(view);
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
  motion.addEventListener('click', () => { paused = !paused; paintMotion(); paintTurn(); });
  reducedMotion.addEventListener('change', () => {
    if (!panel.open) return;
    paintMotion();
    if (reducedMotion.matches && welcomeWords) { screen = 1; paintScreen(); }
    paintTurn();
  });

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
