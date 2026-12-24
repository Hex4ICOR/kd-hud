// Tools for the screen changes: pictures of what was on screen, and moves that tidy up after
// themselves. screens.js decides what moves. The lengths and curves live in screens.css.
window.KDStage = (() => {
  const root = document.documentElement, body = document.body;
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const token = name => getComputedStyle(root).getPropertyValue(name).trim();
  const ms = name => parseFloat(token('--kd-motion-' + name)) || 0, curve = name => token('--kd-ease-' + name) || 'ease';
  // When nothing should move: Reduce Motion, a hidden page, the off switch, or no screens.css.
  const still = () => calm.matches || document.hidden || root.dataset.motion === 'off' || !body.animate || !ms('screen');
  const beat = n => n * ms('screen') / 14;                             // 30 ms at full speed
  const px = n => n.toFixed(2) + 'px';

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
    const { color, fontSize, fontWeight, lineHeight, letterSpacing } = getComputedStyle(el);
    const it = { el, place, box, color, words: el.textContent, size: parseFloat(fontSize),
      shape: { left: px(box.left), top: px(box.top), width: px(box.width), height: px(box.height), backgroundColor, borderRadius } };
    if (!keep) return it;
    const ghost = it.ghost = el.cloneNode(true), scroll = el.scrollTop;
    ghost.querySelectorAll('iframe').forEach(f => f.remove());
    [ghost, ...ghost.querySelectorAll('[id]')].forEach(n => n.removeAttribute('id'));
    ghost.classList.add('kd-ghost'); ghost.inert = true; ghost.setAttribute('aria-hidden', 'true');
    Object.assign(ghost.style, it.shape, { color, fontSize, fontWeight, lineHeight, letterSpacing });
    it.show = (home = body) => { home.prepend(ghost); ghost.scrollTop = scroll; return ghost; };
    return it;
  }
  // The picture takes on the new shape while its words fade. The real panel shows its own words
  // on top and gets its colour back when the shape has landed.
  function reshape(area, from, to) {
    const ghost = from.show(), duration = ms('screen');
    [...ghost.children].forEach(c => go(area, c, 'none', null));
    run(area, ghost, { color: ['transparent'], offset: [1] }, { duration: ms('fast'), fill: 'both', easing: 'ease-out' });
    run(area, ghost, [from.shape, to.shape], { duration, fill: 'both' }, () => { moving.delete(to.el); ghost.remove(); });
    run(area, to.el, { backgroundColor: ['transparent', 'transparent'] }, { duration });
    moving.set(to.el, ghost);
  }

  return { still, token, ms, curve, beat, px, run, settle, later, come, go, travel, scrim, see, reshape };
})();
