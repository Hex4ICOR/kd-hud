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
  // Eight 80-second clips, one file each: four climbs on the Spaces logo and four workouts on the JIM logo.
  // Every opening starts with the next one, and they follow on from there. Each file ends on the pose it starts with.
  const CLIMBS = [1, 2, 3, 4].flatMap(route => [
    ['spaces', 'Spaces logo turning, with a climber on it', route], ['jim', 'Stick figure working out on the JIM logo', route]]);
  const CLIMB_S = 80, TURN_KEY = 'kd-promo-climb';
  let climb = 0;
  // The logo in the picture is the venue's, so KnuckleDown signs the poster itself.
  const mark = Object.assign(new Image(), { id: 'promo-mark', src: 'promo/kd-lockup.svg', alt: 'KnuckleDown' });
  document.getElementById('promo-footer').prepend(mark);
  try { climb = (Number.parseInt(localStorage.getItem(TURN_KEY), 10) || 0) % CLIMBS.length; } catch (_) {}
  let lastInput = performance.now(), available = false, openedFor = null;
  let paused = false, pageAway = false;

  function activity() { lastInput = performance.now(); }

  const after = (index, by = 1) => (index + by) % CLIMBS.length;
  const clock = clip => { const svg = clip?.contentDocument?.documentElement; return svg?.localName === 'svg' ? svg : null; };
  const showing = () => art.querySelector('#promo-climber');
  const waiting = () => art.querySelector('.promo-next');

  function announce(index) {
    climb = index;
    art.setAttribute('aria-label', CLIMBS[index][1]);
    try { localStorage.setItem(TURN_KEY, after(index)); } catch (_) {}
  }

  // The next climb loads out of sight, stopped at its first pose. One that fails is passed over.
  function load(index, tries = 1) {
    const [slug, , route] = CLIMBS[index], clip = document.createElement('object');
    clip.type = 'image/svg+xml';
    clip.data = `promo/climb-${slug}-${route}.svg`;
    clip.tabIndex = -1;
    clip.dataset.climb = index;
    clip.setAttribute('aria-hidden', 'true');
    clip.addEventListener('load', () => { if (clip.isConnected) clip === showing() ? syncClock() : clock(clip)?.pauseAnimations(); });
    clip.addEventListener('error', () => {
      if (!clip.isConnected) return;
      const current = clip === showing();
      if (tries >= CLIMBS.length) return;
      const next = load(after(index), tries + 1);
      if (current) { next.id = 'promo-climber'; announce(after(index)); } else next.className = 'promo-next';
      clip.replaceWith(next);
    });
    return clip;
  }

  // An SVG document exposes its SMIL clock. Pause and Play keep the exact pose.
  function syncClock() {
    const svg = clock(showing());
    if (!svg) return;
    paused ? svg.pauseAnimations() : svg.unpauseAnimations();
    if (!waiting()) {
      const next = load(after(climb));
      next.className = 'promo-next';
      art.append(next);
    }
  }

  // At the end of a climb the next one takes over. If it has not loaded yet, this one goes round again.
  function followOn() {
    const old = showing(), next = waiting(), svg = clock(next);
    if (paused || !svg || !(clock(old)?.getCurrentTime() >= CLIMB_S)) return;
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
      still.src = `promo/climb-${CLIMBS[climb][0]}-still.svg`;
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

  function poster() {
    if (document.hidden || pageAway || !navigator.onLine
        || document.querySelector('.layer.show, dialog[open]:not(#promo)')) return null;
    return getPoster();
  }

  function close() {
    if (!panel.open) return;
    panel.close();
    art.replaceChildren();
    climb = after(climb);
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
