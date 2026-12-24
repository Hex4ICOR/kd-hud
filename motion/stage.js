// Tools for the screen changes: pictures of what was on screen, and moves that tidy up after
// themselves. screens.js (the iPad app) and booking.js (the booking page) decide what moves.
// The lengths and curves live in screens.css.
window.KDStage = (() => {
  const root = document.documentElement, body = document.body;
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const token = name => getComputedStyle(root).getPropertyValue(name).trim();
  const ms = name => parseFloat(token('--kd-motion-' + name)) || 0, curve = name => token('--kd-ease-' + name) || 'ease';
  // When nothing should move: Reduce Motion, a hidden page, the off switch, or no screens.css.
  const still = () => calm.matches || document.hidden || root.dataset.motion === 'off' || !body.animate || !ms('screen');
  const beat = n => n * ms('screen') / 14;                             // 30 ms at full speed
  const px = n => n.toFixed(2) + 'px';
  document.addEventListener('touchstart', () => {}, { passive: true }); // iPad and iPhone show :active only with this

  // ---- moves, by area: a new change in an area takes over from the last one ------------------
  const live = new Map();
  let lag = 0;
  function run(area, el, frames, timing, end) {
    const a = el.animate(frames, { fill: 'backwards', easing: curve('move'), ...timing, delay: lag + (timing.delay || 0) });
    live.set(a, { area, end });
    a.onfinish = () => { live.delete(a); end?.(a); };
  }
  const settle = area => live.forEach((x, a) => { if (!area || x.area === area) { live.delete(a); x.end?.(a); a.cancel(); } });
  const later = (beats, fn) => { lag = beat(beats); try { fn(); } finally { lag = 0; } };

  // Fades something in from a little way off. The end is always the element's own natural look.
  const come = (area, el, beats = 0, from = 'translateY(14px)') => run(area, el, { opacity: [0], transform: [from], offset: [0] },
    { duration: ms('default'), delay: beat(beats), easing: curve('enter') });
  const go = (area, el, to = 'none', end = () => el.remove()) => run(area, el, { opacity: [0], transform: [to], offset: [1] },
    { duration: ms('fast'), fill: 'both', easing: 'ease-out' }, end);
  // Carries one thing from where it was to where it is now.
  function travel(area, from, to) {
    const x = from.box.left - to.box.left, y = from.box.top + from.box.height / 2 - to.box.top - to.box.height / 2, k = from.size / to.size;
    if (Math.abs(x) + Math.abs(y) < 1 && k === 1) return;
    run(area, to.el, [{ transform: `translate(${px(x)}, ${px(y)}) scale(${k})`, transformOrigin: '0 50%', color: from.color },
      { transform: 'none', transformOrigin: '0 50%', color: to.color }], { duration: ms('screen') });
  }
  function scrim(area, zIndex, opacity, duration) {
    const s = document.createElement('div');
    s.className = 'kd-ghost kd-scrim'; s.style.zIndex = zIndex; body.append(s);
    run(area, s, { opacity }, { duration, fill: 'both' }, () => s.remove());
  }

  // ---- pictures ------------------------------------------------------------------------------
  // What something looks like now. With keep, also a ghost of it: a copy with no ids and no frame
  // that never takes a tap. A panel caught in mid-move is seen as the ghost it is moving as.
  const moving = new WeakMap();
  function see(el, keep, place) {
    const at = moving.get(el) || el, box = at.getBoundingClientRect(), { backgroundColor, borderRadius } = getComputedStyle(at);
    const { color, fontSize, fontWeight, lineHeight, letterSpacing } = getComputedStyle(el), size = parseFloat(fontSize);
    const it = { el, place, box, color, words: el.textContent, size,
      shape: { left: px(box.left), top: px(box.top), width: px(box.width), height: px(box.height), backgroundColor, borderRadius } };
    if (!keep) return it;
    const ghost = it.ghost = el.cloneNode(true), scroll = el.scrollTop;
    ghost.querySelectorAll('iframe').forEach(f => f.remove());
    [ghost, ...ghost.querySelectorAll('[id]')].forEach(n => n.removeAttribute('id'));
    ghost.classList.add('kd-ghost'); ghost.inert = true; ghost.setAttribute('aria-hidden', 'true');
    // Line height as a multiple of the size, so smaller words inside keep their own.
    Object.assign(ghost.style, it.shape, { color, fontSize, fontWeight, lineHeight: parseFloat(lineHeight) / size || 'normal', letterSpacing });
    it.show = (home = body) => { home.prepend(ghost); ghost.scrollTop = scroll; return ghost; };
    return it;
  }
  // The picture takes on the new shape while its words fade. The real panel shows its own words
  // on top and gets its colour back when the shape has landed.
  function reshape(area, from, to, out = 'none') {
    const ghost = from.show(), duration = ms('screen');
    [...ghost.children].forEach(c => go(area, c, out, null));
    run(area, ghost, { color: ['transparent'], offset: [1] }, { duration: ms('fast'), fill: 'both', easing: 'ease-out' });
    run(area, ghost, [from.shape, to.shape], { duration, fill: 'both' }, () => { moving.delete(to.el); ghost.remove(); });
    run(area, to.el, { backgroundColor: ['transparent', 'transparent'] }, { duration });
    moving.set(to.el, ghost);
  }

  // ---- a whole change ------------------------------------------------------------------------
  // Whoever is on both screens travels to their new place. Returns the ones on their way.
  function travellers(area, was, now) {
    const going = new Set();
    now.people.forEach((to, key) => { if (was.people.has(key)) { travel(area, was.people.get(key), to); going.add(to.el); } });
    // They leave the picture of the old screen as they set off.
    Object.values(was.places).forEach(p => p.ghost.querySelectorAll('[data-fly]').forEach(x => {
      if (now.people.has(x.dataset.fly)) x.style.visibility = 'hidden'; }));
    return going;
  }
  // Brings in everything in a place, one after another, except whoever is already on the way.
  // data-parts marks a place whose parts come in one by one.
  function arrive(area, el, going, beats, from) {
    if (going.has(el)) return beats;
    if (!el.matches('[data-parts]') && ![...going].some(x => el.contains(x))) { come(area, el, beats, from); return beats + .5; }
    run(area, el, { backgroundColor: ['transparent'], offset: [0] }, { duration: ms('default'), delay: beat(beats) });
    return [...el.children].reduce((n, c) => arrive(area, c, going, n, from), beats);
  }
  // Makes change(fn): runs fn at once, in one go, then plays what is different from look(true).
  // Changes inside a change count as one. If a picture or a move fails, the change has still been made.
  function watch(look, play) {
    let busy = false;
    return fn => {
      if (busy || still()) return fn();
      let was = null, result;
      try { was = look(true); } catch (e) { console.warn('motion', e); }
      busy = true;
      try { result = fn(); } finally { busy = false; }
      try { if (was) play(was); } catch (e) { console.warn('motion', e); settle(); }
      return result;
    };
  }

  return { token, ms, curve, px, run, settle, later, come, go, travel, scrim, see, reshape, travellers, arrive, watch };
})();
