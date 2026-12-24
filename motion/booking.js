// Screen changes for the booking page (v.html), so the link a venue forwards moves like the iPad app:
// the time you pick travels from the list of times, into the question, and into "You're in".
// v.html changes its state first, in one go. This file compares before and after and plays the move,
// so a booking never waits for one, and the page works the same if these files are missing.
if (window.KDStage) window.KDMotion = (() => {
  const { settle, come, go, travel, see, reshape, travellers, arrive, watch } = window.KDStage;
  const main = document.querySelector('main'), page = 'page';

  // Every block on the page with the parts inside it, and every time that could travel.
  const parts = (el, keep) => [...el.children].filter(c => c.getClientRects().length)
    .map(c => Object.assign(see(c, keep), { day: c.dataset.day }));
  function look(keep) {
    const s = { day: main.dataset.day, places: parts(main, keep), people: new Map() };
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
  function play(was) {
    settle();
    const now = look();
    if (!was.day) return now.places.slice(1).forEach((p, i) => come(page, p.el, i));  // the first list: each block in turn
    const going = travellers(page, was, now);
    // The panel that held the chosen time turns into the panel it lands in.
    const key = [...now.people.keys()].find(k => was.people.has(k) && was.people.get(k).place.el !== now.people.get(k).place.el);
    const from = was.people.get(key)?.place, to = now.people.get(key)?.place;
    const x = (to ? to.el.id === 'book' : now.day < was.day) ? -48 : 48;            // back comes in from the left
    if (to) {
      reshape(page, from, to, `translateX(${-x}px)`);
      to.parts.reduce((beats, p) => arrive(page, p.el, going, beats, `translateX(${x}px)`), 3);
    }
    shift(was.places.filter(p => p !== from), now.places.filter(p => p !== to), x, to ? 6 : 2);
  }
  return { change: watch(look, play) };
})();
