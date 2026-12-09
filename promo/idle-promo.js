// Sessions owns eligibility. The dialog only receives a board key and public booking data.
/**
 * @param {{getPoster: () => {key: string, booking: {url: string, name: string} | null, auto?: boolean, minutes?: number | null} | null,
 *   requireRefresh: () => void}} options
 */
window.initIdlePromo = function ({ getPoster, requireRefresh }) {
  const panel = document.getElementById('promo');
  const show = document.getElementById('b-promo');
  const back = document.getElementById('promo-back');
  const motion = document.getElementById('promo-motion');
  const climber = document.getElementById('promo-climber');
  const serviceDetails = document.getElementById('promo-details');
  const baseline = serviceDetails.textContent;
  const booking = document.getElementById('promo-booking');
  const code = document.getElementById('promo-code');
  const venue = document.getElementById('promo-venue');
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const IDLE_MS = 60_000;
  let lastInput = performance.now(), available = false, openedFor = null;
  let paused = false, pageAway = false, bookingUrl = '';

  function activity() { lastInput = performance.now(); }

  function paintMotion() {
    const still = paused || reducedMotion.matches;
    const src = still ? 'promo/climber-still.svg' : 'promo/climber-flip-wave.svg';
    if (climber.getAttribute('src') !== src) climber.src = src;
    motion.hidden = reducedMotion.matches;
    motion.textContent = still ? 'Play animation' : 'Pause animation';
  }

  function paintBooking(details) {
    const url = details?.url || '';
    if (url !== bookingUrl) {
      bookingUrl = url;
      code.replaceChildren();
      if (url) {
        const qr = qrcode(0, 'M');
        qr.addData(url);
        qr.make();
        // Keep the four module quiet zone on all sides for phone cameras.
        code.innerHTML = qr.createSvgTag({ cellSize: 1, margin: 4, scalable: true,
          title: { text: 'Public booking QR code', id: 'promo-qr-title' } });
      }
    }
    const name = details?.name || '';
    if (venue.textContent !== name) venue.textContent = name;
    booking.hidden = !url;
    panel.classList.toggle('has-booking', !!url);
  }

  function poster() {
    if (document.hidden || pageAway || !navigator.onLine
        || document.querySelector('.layer.show, dialog[open]:not(#promo)')) return null;
    return getPoster();
  }

  function close() {
    if (!panel.open) return;
    panel.close();
    paintBooking(null);
    climber.removeAttribute('src');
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
      const subline = view.minutes ? `${view.minutes} minutes. ${baseline}` : baseline;
      if (serviceDetails.textContent !== subline) serviceDetails.textContent = subline;
      paintBooking(view.booking);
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
