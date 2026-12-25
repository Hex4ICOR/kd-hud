// What the pages other people see have in common: the website (knuckledown.app), the booking page (v.html) and the
// free taster page (taster.html). First of all, the venues people can book at. They come from the KnuckleDown database:
// the ones Kenn has ticked "Show on the website" in Set-up, with their next four weeks of days and how many times are
// free. Never initials, and never who booked.
window.KDVenues = (() => {
  async function rpc(fn, args = {}) {
    const r = await fetch(`${KD.url}/rest/v1/rpc/${fn}`, { method: 'POST', cache: 'no-store',
      headers: { apikey: KD.key, Authorization: 'Bearer ' + KD.key, 'Content-Type': 'application/json' }, body: JSON.stringify(args) });
    if (!r.ok) throw new Error('HTTP ' + r.status); return r.json();
  }
  // The list for news by email. It gets the address, the words the box was ticked under, and which page it was.
  async function signUp(email, consent_text, source, page_ref) {
    if (new URLSearchParams(location.search).get('demo') === '1') return;
    const r = await fetch(KD.url + '/functions/v1/snn-signup', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, consent: true, consent_text, source, page_ref }) });
    if (!r.ok) throw new Error('HTTP ' + r.status);
  }
  const pad = n => String(n).padStart(2, '0');
  const toMin = t => +t.slice(0, 2) * 60 + +t.slice(3, 5);
  const hm = m => pad(Math.floor(m / 60) % 24) + ':' + pad(m % 60);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  // "7 January" and "10:00 to 14:00" stay on one line, so they have spaces that do not break.
  const niceDay = d => new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' }).replace(/ (?=\D+$)/, '\u00a0');
  const hours = d => `${d.start} to ${d.end}`.replace(/ /g, '\u00a0');
  // The date and time in Glasgow, whatever the visitor's own clock says.
  const lon = () => { const p = {}; new Intl.DateTimeFormat('en-GB', { timeZone: KD.tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
    .formatToParts(new Date()).forEach(x => p[x.type] = x.value); return { today: `${p.year}-${p.month}-${p.day}`, now: `${p.hour}:${p.minute}:00` }; };
  // A full postcode, tidied up, or '' for anything else.
  const postcode = text => { const m = /^([A-Z]{1,2}\d[\dA-Z]?)(\d[A-Z]{2})$/.exec(text.toUpperCase().replace(/[^A-Z0-9]/g, '')); return m ? m[1] + ' ' + m[2] : ''; };
  const pounds = pence => pence > 0 ? '£' + (pence / 100).toFixed(pence % 100 ? 2 : 0) : '';
  // Hands over a small file, such as a contact card, or a calendar entry with a reminder so many minutes ahead.
  function save(name, type, text) {
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; document.body.append(a); a.click(); a.remove();
  }
  function calendar({ id, day, time, minutes, title, where, note, ahead }) {
    const d = day.replace(/-/g, ''), at = m => hm(m).replace(':', '') + '00', st = at(toMin(time)), plain = s => s.replace(/[\\,;]/g, '\\$&');
    const ics = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//KnuckleDown//Sessions//EN', 'BEGIN:VEVENT',
      'UID:' + d + st + '-' + id + '@knuckledown.app', 'DTSTAMP:' + new Date().toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z',
      'DTSTART;TZID=Europe/London:' + d + 'T' + st, 'DTEND;TZID=Europe/London:' + d + 'T' + at(toMin(time) + minutes),
      'SUMMARY:' + plain(title), 'LOCATION:' + plain(where), 'DESCRIPTION:' + plain(note),
      'BEGIN:VALARM', 'TRIGGER:-PT' + ahead + 'M', 'ACTION:DISPLAY', 'DESCRIPTION:' + plain(title), 'END:VALARM', 'END:VEVENT', 'END:VCALENDAR'].join('\r\n');
    save('knuckledown-' + d + '-' + st.slice(0, 4) + '.ics', 'text/calendar', ics);
  }
  // Every time in a day, taken or not. One stays until its session would be over.
  const times = (day, v, today, now) => {
    const all = [];
    for (let m = toMin(day.start); m + v.session_min <= toMin(day.end); m += v.slot_min) if (day.day !== today || m + v.session_min >= toMin(now)) all.push(hm(m));
    return all;
  };

  // Where the pages read from, and book through.
  //   list:  { today, now, venues: [{ slug, name, where, price_pence, session_min, days: [{ day, start, end, open, busy }] }] }, soonest first
  //   venue: one venue with every bookable day and the times taken on it
  const live = { list: () => rpc('sess_venues_public'), venue: slug => rpc('sess_public', { p_slug: slug }),
    join: (slug, day, time, ini) => rpc('sess_public_join', { p_slug: slug, p_day: day, p_time: time, p_initials: ini }) };

  // The same three with made-up venues, for ?demo=1: one with a session on now, one next week, one with no days yet.
  function sample() {
    const { today, now } = lon(), start = Math.max(0, Math.floor((toMin(now) - 40) / 20) * 20);
    const on = (n, taken, from = '10:00', to = '14:00') => { const x = new Date(today + 'T12:00:00Z'); x.setUTCDate(x.getUTCDate() + n); return { day: x.toISOString().slice(0, 10), start: from, end: to, taken }; };
    const base = { blurb: 'A 15-minute seated acupressure massage for shoulders, arms and hands. Fully clothed, no oils, no changing.',
      where: 'Look for the KnuckleDown chair by reception.', price_pence: 1500, pay_url: 'https://example.com/pay', session_min: 15, slot_min: 20 };
    const all = [{ slug: 'demo', name: 'Demo venue', days: [on(0, [0, 20, 40, 80].map(m => hm(start + m)), hm(start), hm(Math.min(start + 240, 1439))), on(7, ['10:20']), on(14, [])] },
      { slug: 'demo-2', name: 'Second demo venue', days: [on(8, ['10:00', '10:20', '11:00']), on(15, [])] }, { slug: 'demo-3', name: 'Third demo venue', days: [] }];
    const copy = d => ({ ...d, taken: d.taken.slice() }), find = slug => all.find(v => v.slug === slug);
    return {
      list: async () => ({ today, now, venues: all.map(v => ({ ...base, ...v, days: v.days.map(d => ({ ...d, busy: d.day === today, open: times(d, base, today, now).filter(t => !d.taken.includes(t)).length })) })) }),
      venue: async slug => { const v = find(slug), d = v?.days[0], on = d?.day === today; return !v ? { found: false } : { found: true, today, now, venue: { ...base, name: v.name },
        day: d ? { ...copy(d), waiting: on ? 2 : 0, chair_busy: on, chair_free_in_sec: on ? 420 : 0 } : null, days: v.days.map(copy), upcoming: v.days.map(copy) }; },
      join: async (slug, day, time) => { const { taken } = find(slug).days.find(d => d.day === day); return taken.includes(time) ? { ok: false, why: 'taken' } : (taken.push(time), { ok: true, day, time }); }
    };
  }

  // One venue as a panel. The name carries data-fly, so it can travel to the heading of the page it opens.
  function card(v, list, href) {
    const d = v.days[0], here = d && d.day === list.today && toMin(list.now) >= toMin(d.start), price = pounds(v.price_pence);
    const when = !d ? 'No days open yet' : here ? `Here today until ${d.end}` : `${d.day === list.today ? 'Today' : niceDay(d.day)}, ${hours(d)}`;
    const full = d && !d.open, next = full && v.days.find(x => x.open);
    const more = !d ? '' : [here && !d.busy && d.open ? 'The chair is free right now' : '', next ? `Full that day. Next free time: ${niceDay(next.day)}` : full ? 'Every time is taken' : `${d.open} time${d.open === 1 ? '' : 's'} open`, price].filter(Boolean).join(' · ');
    const inside = `<b data-fly="v ${esc(v.slug)}">${esc(v.name)}</b><span class="when">${here ? '<i class="dot"></i>' : ''}<span>${esc(when)}</span></span>${more ? `<span class="more">${esc(more)}</span>` : ''}`;
    return d ? `<a class="place${here ? ' here' : ''}" data-v="${esc(v.slug)}" href="${esc(href)}">${inside}</a>` : `<div class="place none">${inside}</div>`;
  }
  return { rpc, signUp, save, calendar, live, sample, card, times, toMin, hm, esc, niceDay, hours, lon, postcode, pounds };
})();
