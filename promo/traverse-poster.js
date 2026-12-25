// Sessions owns eligibility. The dialog only receives a board key, the configured treatment duration
// and, when this iPad holds a welcome title for the venue, the words for three welcome screens.
/**
 * @param {{getPoster: () => {key: string, auto?: boolean, logo?: string, minutes?: number | null,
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
  // 80-second clips, one file each. A venue shows only its own logo, and anywhere else shows KnuckleDown's.
  // Every opening starts with the next clip, and they follow on from there. Each file ends on the pose it starts with.
  const routes = (slug, label) => [1, 2, 3, 4].map(n => ({ file: `climb-${slug}-${n}.svg`, still: `climb-${slug}-still.svg`, label }));
  const spaces = routes('spaces', 'Spaces logo turning, with a climber on it');
  const jim = routes('jim', 'Stick figure working out on the JIM logo');
  const SETS = {
    spaces, jim, all: spaces.flatMap((clip, i) => [clip, jim[i]]),
    knuckledown: [{ file: 'climber-traverse.svg', still: 'climber-traverse-still.svg',
      label: 'KnuckleDown logo with a climber traversing its underside' }],
  };
  const CLIMB_S = 80, TURN_KEY = 'kd-promo-climb';
  let clips = SETS.knuckledown, turn = 0, climb = 0;
  // When the logo in the picture is the venue's, KnuckleDown signs the poster itself.
  const mark = Object.assign(new Image(), { id: 'promo-mark', src: 'promo/kd-lockup.svg', alt: 'KnuckleDown' });
  document.getElementById('promo-footer').prepend(mark);
  try { turn = Math.max(0, Number.parseInt(localStorage.getItem(TURN_KEY), 10) || 0); } catch (_) {}
  let lastInput = performance.now(), available = false, openedFor = null;
  let paused = false, pageAway = false;
  // 0 is the poster. 1 to 3 are the welcome screens, shown only when the board passes a welcome.
  let screen = 0, turning = 0, welcomeWords = '';

  function activity() { lastInput = performance.now(); }

  const after = (index, by = 1) => (index + by) % clips.length;
  const clock = clip => { const svg = clip?.contentDocument?.documentElement; return svg?.localName === 'svg' ? svg : null; };
  const showing = () => art.querySelector('#promo-climber');
  const waiting = () => art.querySelector('.promo-next');

  function announce(index) {
    climb = index;
    art.setAttribute('aria-label', clips[index].label);
    if (clips.length === 1) return;
    turn = after(index);
    try { localStorage.setItem(TURN_KEY, turn); } catch (_) {}
  }

  // The next climb loads out of sight, stopped at its first pose. One that fails is passed over.
  function load(index, tries = 1) {
    const clip = document.createElement('object');
    clip.type = 'image/svg+xml';
    clip.data = `promo/${clips[index].file}`;
    clip.tabIndex = -1;
    clip.dataset.climb = index;
    clip.setAttribute('aria-hidden', 'true');
    clip.addEventListener('load', () => { if (clip.isConnected) clip === showing() ? syncClock() : clock(clip)?.pauseAnimations(); });
    clip.addEventListener('error', () => {
      if (!clip.isConnected) return;
      const current = clip === showing();
      if (tries >= clips.length) return;
      const next = load(after(index), tries + 1);
      if (current) { next.id = 'promo-climber'; announce(after(index)); } else next.className = 'promo-next';
      clip.replaceWith(next);
    });
    return clip;
  }

  // An SVG document exposes its SMIL clock. Pause and Play keep the exact pose.
  // The climb also waits while a welcome screen covers it, and carries on when the poster is back.
  function syncClock() {
    const svg = clock(showing());
    if (!svg) return;
    paused || screen ? svg.pauseAnimations() : svg.unpauseAnimations();
    if (!waiting() && clips.length > 1) {
      const next = load(after(climb));
      next.className = 'promo-next';
      art.append(next);
    }
  }

  // At the end of a climb the next one takes over. If it has not loaded yet, this one goes round again.
  function followOn() {
    const old = showing(), next = waiting(), svg = clock(next);
    if (paused || screen || !svg || !(clock(old)?.getCurrentTime() >= CLIMB_S)) return;
    svg.setCurrentTime(0);
    old.remove();
    next.id = 'promo-climber';
    next.className = '';
    announce(+next.dataset.climb);
    syncClock();
  }
  setInterval(() => { if (panel.open && !reducedMotion.matches) followOn(); }, 100);

  function paintMotion() {
    motion.hidden = reducedMotion.matches;
    if (reducedMotion.matches) {
      if (art.firstElementChild?.id === 'promo-still') return;
      const still = new Image();
      still.id = 'promo-still';
      still.src = `promo/${clips[climb].still}`;
      still.alt = '';
      art.replaceChildren(still);
      announce(climb);
      return;
    }
    if (!showing()) {
      const clip = load(climb);
      clip.id = 'promo-climber';
      art.replaceChildren(clip);
      announce(climb);
    }
    syncClock();
    motion.textContent = paused ? 'Play animation' : 'Pause animation';
  }

  function paintScreen() {
    if (screen) panel.dataset.screen = String(screen); else delete panel.dataset.screen;
    welcome.hidden = !screen;
    for (const el of screens) el.hidden = el.dataset.screen !== String(screen);
    syncClock();
  }

  function paintTurn() {
    clearInterval(turning);
    turning = 0;
    // With reduced motion the first welcome screen stays put: there is no button to stop a change.
    if (!panel.open || !welcomeWords || paused || reducedMotion.matches) return;
    turning = setInterval(() => { screen = (screen + 1) % (screens.length + 1); paintScreen(); }, SCREEN_MS);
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
      clips = SETS[view.logo] || SETS.knuckledown;
      climb = turn % clips.length;
      mark.hidden = clips === SETS.knuckledown;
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
