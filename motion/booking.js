// Screen changes for the booking page (v.html), so the link a venue forwards moves like the iPad app:
// the venue you pick opens into its own page, and the time you pick travels from the list of times,
// into the question, and into "You're in".
// v.html changes its state first, in one go. This file compares before and after and plays the move,
// so a booking never waits for one, and the page works the same if these files are missing.
if (window.KDStage) window.KDMotion = (() => {
  const { ms, px, settle, later, go, travel, see, reshape, travellers, arrive, watch } = window.KDStage;
  const main = document.querySelector('main'), page = 'page', order = ['office', 'book', 'ask', 'booked'];   // the panels, in the order you meet them
  let opened = -1e9;                                                               // when a venue last started to open

  // Every block on the page with the parts inside it, and every time that could travel.
  const parts = (el, keep) => [...el.children].filter(c => c.getClientRects().length)
    .map(c => Object.assign(see(c, keep), { day: c.dataset.day }));
  function look(keep) {
    const s = { step: main.dataset.step, day: main.dataset.day, places: parts(main, keep), people: new Map() };
    s.places.forEach(p => {
      p.parts = parts(p.el, keep);
      p.el.querySelectorAll('[data-fly]').forEach(x => { if (x.dataset.fly) s.people.set(x.dataset.fly, see(x, keep, p)); });
    });
    return s;
  }

  // Blocks on both sides move to their new place. One with new words is swapped, sliding by x;
  // one with parts stretches, and its parts are shifted the same way.
  function shift(was, now, x, beats) {
    now.forEach((to, i) => {
      const from = was.find(b => b.el === to.el);
      if (!from) return arrive(page, to.el, new Set(), beats + i / 2);
      if (from.words === to.words && from.day === to.day && Math.abs(from.box.height - to.box.height) < 1) return travel(page, from, to);
      if (to.parts?.length) {
        shift(from.parts, to.parts, x, 3);
        from.ghost.replaceChildren();                                                // the empty panel, underneath its parts
        return reshape(page, from, to);
      }
      go(page, from.show(), `translateX(${-x}px)`);
      arrive(page, to.el, new Set(), 2, `translateX(${x}px)`);
    });
    was.forEach(b => { if (!now.some(a => a.el === b.el)) go(page, b.show(), 'translateY(-14px)'); });
  }
  // Between the list of venues and one of them. The panel opens into the page, its name becomes the heading,
  // and "Change venue" puts it back.
  function moveVenue(was, now) {
    const [list, venue] = was.step === 'where' ? [was, now] : [now, was], opens = venue === now;
    const key = [...list.people.keys()].find(k => venue.people.has(k)), going = travellers(page, was, now);
    const panel = key && list.people.get(key).place.parts.find(p => p.el.contains(list.people.get(key).el)), top = p => p.el.matches('.top');
    const whole = { el: main, shape: { left: '0px', top: '0px', width: px(innerWidth), height: px(innerHeight), backgroundColor: getComputedStyle(document.body).backgroundColor, borderRadius: '0px' },
      show: () => { const g = document.createElement('div'); g.className = 'kd-ghost'; Object.assign(g.style, whole.shape); document.body.prepend(g); return g; } };
    if (panel) reshape(page, opens ? panel : whole, opens ? whole : panel);
    if (opens) opened = performance.now(), panel?.ghost.querySelectorAll('[data-fly]').forEach(x => x.style.visibility = 'hidden');
    was.places.forEach(p => { if (!top(p)) (p.parts.includes(panel) ? p.parts.filter(x => x !== panel) : [p]).forEach(x => go(page, x.show(), `translateY(${opens ? -14 : 14}px)`)); });
    now.places.reduce((beats, p) => top(p) ? beats : arrive(page, p.el, going, beats), panel ? 4 : 1);
  }
  function play(was) {
    const venues = was.step === 'where' || main.dataset.step === 'where' && was.people.size;
    // The list has loaded: each new block in turn. A venue still opening goes on opening, ahead of them.
    if (was.step === 'wait' && !venues) return later(Math.max(0, 8 - (performance.now() - opened) * 14 / ms('screen')), () =>
      look().places.filter(p => was.places.find(w => w.el === p.el)?.words !== p.words).reduce((beats, p) => arrive(page, p.el, new Set(), beats) + .5, 0));
    settle();
    const now = look();
    if (venues) return moveVenue(was, now);
    const going = travellers(page, was, now);
    // The panel that held the chosen time turns into the panel it lands in.
    const key = [...now.people.keys()].find(k => was.people.has(k) && was.people.get(k).place.el !== now.people.get(k).place.el);
    const from = was.people.get(key)?.place, to = now.people.get(key)?.place;
    const step = p => order.indexOf(p.el.id), x = (to ? step(to) < step(from) : now.day < was.day) ? -48 : 48;   // back comes in from the left
    if (to) {
      reshape(page, from, to, `translateX(${-x}px)`);
      to.parts.reduce((beats, p) => arrive(page, p.el, going, beats, `translateX(${x}px)`), 3);
    }
    shift(was.places.filter(p => p !== from), now.places.filter(p => p !== to), x, to ? 6 : 2);
  }
  return { change: watch(look, play) };
})();
