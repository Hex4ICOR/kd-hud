// Screen changes for KnuckleDown Sessions.
// app.html changes its state first, in one go, exactly as it always did. This file compares the
// screen before and after, then moves pictures of the old one over the new one. So nothing here
// can hold back a tap, a save or the timer, and the app works the same if these files are missing.
if (window.KDStage) window.KDMotion = (() => {
  const { token, ms, curve, px, run, settle, later, come, go, travel, scrim, see, reshape, travellers, arrive, watch } = window.KDStage;
  const LAYERS = ['login', 'cover', 'form-view', 'kiosk', 'setup', 'list'];   // front to back
  const STEPS = ['pick', 'ini', 'pay', 'done'];
  // The same place on each screen. A place on both screens changes shape, the others come and go.
  const PLACES = {
    board: { then: '#c-then', next: '#c-next', now: '#c-now' },
    session: { who: '#session .s-who', act: '#session .actions', next: '#s-next', now: '#timer' },
    kiosk: { mid: '#k-mid' },
  };
  const $ = id => document.getElementById(id), main = document.querySelector('main'), seen = el => el.getClientRects().length > 0;

  let tap = null;                                                      // the last thing tapped, and where
  addEventListener('click', e => {
    const el = e.target.closest?.('button, .card, .row, .s-next') || document.body, box = el.getBoundingClientRect();
    tap = { el, box, x: e.clientX || box.left + box.width / 2, y: e.clientY || box.top + box.height / 2 };
  }, true);

  // The front layer, the places on it, and who is in them. data-fly names each person and time.
  // cast is who is where, in words: the board moves only when that is different.
  function look(keep) {
    const top = LAYERS.find(id => $(id).classList.contains('show')) || '', dlg = [$('dlg'), $('add')].find(d => d.open), day = document.body.classList;
    const view = top || (day.contains('no-day') ? 'no-day' : day.contains('in-session') ? 'session' : 'board');
    const s = { top, step: top === 'kiosk' && $('k-mid').dataset.step, dlg: dlg && see(dlg, keep), view, places: {}, people: new Map() };
    for (const [name, at] of Object.entries(PLACES[view] || {})) {
      const el = document.querySelector(at); if (!seen(el)) continue;
      s.places[name] = see(el, keep, name);
      el.querySelectorAll('[data-fly]').forEach(x => { if (x.dataset.fly) s.people.set(x.dataset.fly, see(x, keep, name)); });
    }
    s.cast = [view, ...Object.keys(s.places), ...[...s.people].flatMap(([key, it]) => [key, it.place])].join();
    if (view === 'list') s.rows = new Map([...$('list-rows').children].map(r => [r.dataset.id || r.dataset.free, see(r, keep)]));
    return s;
  }

  // ---- the board, the timer and the sign-in steps ----------------------------------------------
  function moveBoard(was) {
    settle('board');
    const now = look();                                                // measured with the last move out of the way
    if (now.view === 'no-day') return come('board', $('noday'));
    const going = travellers('board', was, now), steady = new Set();
    if (now.view === 'board') { main.classList.add('moving'); run('board', main, {}, { duration: ms('screen') }, () => main.classList.remove('moving')); }
    for (const name of new Set([...Object.keys(now.places), ...Object.keys(was.places)])) {
      const from = was.places[name], to = now.places[name];
      const same = (...sides) => from && to && sides.every(k => Math.abs(from.box[k] - to.box[k]) < 1);
      if (same('width', 'height') && (same('left', 'top') || from.words === to.words)) { travel('board', from, to); steady.add(name); }
      else if (!to) go('board', from.show(), `translateY(${name === 'who' ? -14 : 14}px)`);
      else if (!from) arrive('board', to.el, going, was.view === 'no-day' ? 0 : 6);
      else {
        reshape('board', from, to);
        if (to.el.children.length) [...to.el.children].reduce((n, c) => arrive('board', c, going, n), 6);
        else come('board', to.el, 4, 'scale(.92)');                    // the timer's digits
      }
    }
    now.people.forEach((it, key) => { if (steady.has(it.place) && !was.people.has(key)) come('board', it.el, 3); });
    was.people.forEach((it, key) => { if (steady.has(it.place) && !now.people.has(key)) go('board', it.show(), 'translateY(-14px)'); });
  }
  function moveStep(was, now) {
    settle('step');
    const old = was.places.mid, x = STEPS.indexOf(now.step) < STEPS.indexOf(was.step) ? -48 : 48, going = travellers('step', was, now);
    if (old) go('step', old.show($('kiosk')), `translateX(${-x}px)`);
    arrive('step', $('k-mid'), going, old ? 3 : 1, old ? `translateX(${x}px)` : 'translateY(18px)');
  }
  // The list is open and someone books through the venue's link: they come in from the side, lit up.
  function moveRows(was, now) {
    settle('rows');
    was.forEach((from, key) => { if (!now.has(key)) go('rows', from.show($('list')), from.el.dataset.id ? 'translateX(48px)' : 'none'); });
    now.forEach(({ el }, key) => {
      if (was.has(key)) return;
      come('rows', el, 3, el.dataset.id ? 'translateX(48px)' : 'none');
      if (el.dataset.id) run('rows', el, { backgroundColor: [token('--now')], offset: [0] }, { duration: 4 * ms('screen'), easing: 'ease-in' });
    });
  }

  // ---- layers and dialogs ------------------------------------------------------------------------
  // A layer grows out of whatever was tapped, carrying its contents, and goes back into it.
  const openers = new WeakMap(), FULL = { transform: 'none', clipPath: 'inset(0px 0px 0px 0px round 18px)' };
  const card = b => ({ transform: `translate(${px(b.left)}, ${px(b.top)})`,
    clipPath: `inset(0px ${px(innerWidth - b.width)} ${px(innerHeight - b.height)} 0px round 14px)` });
  function openLayer(el, over) {
    if (el.id === 'cover') return [...el.children].forEach((c, i) => come('layer', c, i, 'scale(.94)'));   // hides the board at once
    if (el.id === 'login' || over === 'kiosk' || !tap) return come('layer', el, 0, over === 'kiosk' ? 'translateX(48px)' : 'none');
    openers.set(el, tap.el);
    scrim('layer', 9, [0, .5], ms('screen'));
    run('layer', el, [{ ...card(tap.box), backgroundColor: token('--next') }, FULL], { duration: ms('screen'), easing: curve('enter') });
    [...el.children].forEach(c => come('layer', c, 0, 'none'));
  }
  function closeLayer(el, under) {
    const from = openers.get(el), box = from && seen(from) && from.getBoundingClientRect(), lift = el.id === 'cover';
    const out = frames => {
      run('layer', el, frames, { duration: ms(lift ? 'screen' : 'default'), fill: 'both' }, a => { el.classList.remove('leaving'); el.inert = false; a.cancel(); });
      el.classList.add('leaving'); el.inert = true;                      // last, so a failed move leaves nothing covering the board
    };
    if (lift) return out({ transform: ['none', 'translateY(-100%)'] });
    if (!box || under === 'kiosk') return out({ opacity: [1, 0], transform: ['none', under === 'kiosk' ? 'translateX(-48px)' : 'none'] });
    scrim('layer', 9, [.5, 0], ms('default'));
    out([{ ...FULL, opacity: 1 }, { opacity: 1, offset: .6 }, { ...card(box), opacity: 0 }]);
  }
  function moveDialog(was, now) {
    settle('dialog');
    if (was) { go('dialog', was.show(), 'scale(.96)'); scrim('dialog', 45, [.6, 0], ms('fast')); }
    const from = now && tap ? `${px(tap.x - now.box.left)} ${px(tap.y - now.box.top)}` : '50% 50%';
    if (now) run('dialog', now.el, { opacity: [0], transform: ['scale(.9)'], transformOrigin: [from], offset: [0] },
      { duration: ms('default'), easing: curve('enter') });
  }

  // ---- compare and play ----------------------------------------------------------------------------
  function play(was) {
    const now = look();
    if (was.dlg?.el !== now.dlg?.el) moveDialog(was.dlg, now.dlg);
    if (was.top !== now.top) {
      settle('layer');
      const closed = was.top && !$(was.top).classList.contains('show') && (!now.top || LAYERS.indexOf(was.top) < LAYERS.indexOf(now.top));
      closed ? closeLayer($(was.top), now.top) : openLayer($(now.top), was.top);
    }
    if (now.top === 'kiosk' && was.step !== now.step) moveStep(was, now);
    if (was.rows && now.rows) moveRows(was.rows, now.rows);
    if (!was.top && !now.top && was.cast !== now.cast) later(was.dlg && !now.dlg ? 3 : 0, () => moveBoard(was));   // a dialog clears first
  }
  return { change: watch(look, play) };
})();
