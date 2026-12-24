// KnuckleDown: tells you about each free taster booked at book.knuckledown.app/taster.
// It emails you once, and puts the trip in your calendar. Cancel a visit in Set-up on the iPad and it leaves the calendar.
//
// To start: pick "start" beside Run, press Run, and allow what Google asks. To stop: pick "stop" and press Run.

// Set-up on the iPad fills these in. Keep the last one to yourself: it opens the list of visits.
const ADDRESS = '{{address}}';
const PUBLIC_KEY = '{{public}}';
const MY_KEY = '{{key}}';

function start() {
  stop();
  ScriptApp.newTrigger('look').timeBased().everyMinutes(15).create();
  if (look()) mail_('Free tasters: this works', 'You get an email like this one for each new free taster, within about 15 minutes of the booking. The trip goes in your calendar too.');
}

function stop() {
  ScriptApp.getProjectTriggers().forEach(trigger => ScriptApp.deleteTrigger(trigger));
}

function look() {
  if (!LockService.getScriptLock().tryLock(20000)) return false;          // the look before this one is still going
  const answer = JSON.parse(UrlFetchApp.fetch(ADDRESS + '/rest/v1/rpc/taster_feed', {
    method: 'post', contentType: 'application/json', headers: { apikey: PUBLIC_KEY }, payload: JSON.stringify({ p_key: MY_KEY }),
  }).getContentText());
  if (!answer.ok) {
    stop();
    mail_('Free tasters: this script has stopped', 'Set-up on the iPad has made a newer script, so this one can no longer see the visits. Use the newer one, and delete this one.');
    return false;
  }
  const calendar = CalendarApp.getDefaultCalendar(), notes = PropertiesService.getScriptProperties(), done = notes.getProperties();
  for (const visit of answer.visits.filter(v => done[v.id] !== v.status)) {
    visit.status === 'booked' ? booked_(visit, calendar) : trip_(visit, calendar)?.deleteEvent();
    notes.setProperty(visit.id, visit.status);
  }
  forget_(calendar);
  return true;
}

// How far a visit has got is written on its calendar event, so a look that breaks off half way, or a newer script, carries on from there.
function booked_(visit, calendar) {
  const time = (at, how) => Utilities.formatDate(new Date(at), 'Europe/London', how), place = `${visit.address}, ${visit.postcode}`;
  const trip = `Be there at ${time(visit.arrive, 'HH:mm')}. Leave the city centre by ${time(visit.leave, 'HH:mm')}, back by ${time(visit.back, 'HH:mm')}.`;
  let event = trip_(visit, calendar);
  if (!event) {
    event = calendar.createEvent(`Free taster: ${visit.company}`, new Date(visit.leave), new Date(visit.back),
      { location: place, description: [trip, '', visit.name, visit.email, visit.phone].filter(line => line != null).join('\n') });
    event.setTag('taster', visit.id);
  }
  if (event.getTag('mailed')) return;
  mail_(`Free taster: ${visit.company}, ${time(visit.arrive, "EEEE d MMMM 'at' HH:mm")}`, [
    `${visit.company} has booked a free taster on ${time(visit.arrive, 'EEEE d MMMM')}.`,
    `${trip}\n${place}`,
    'The trip is in your calendar, with the person to ask for.',
    visit.outside ? 'This office is outside the SPT area. Set the travel supplement in Set-up on the iPad, then send them the email that is ready there.'
      : 'The email to confirm it is ready to send in Set-up on the iPad.',
  ].join('\n\n'));
  event.setTag('mailed', 'yes');
}

function trip_(visit, calendar) {
  return calendar.getEventsForDay(new Date(visit.arrive)).find(event => event.getTag('taster') === visit.id);
}

// The booking page says the details go two years after the visit. The database does its part, and this does the calendar's.
function forget_(calendar) {
  const end = new Date();
  end.setFullYear(end.getFullYear() - 2);
  calendar.getEvents(new Date(0), end, { search: 'Free taster' }).filter(event => event.getTag('taster')).forEach(event => event.deleteEvent());
}

function mail_(subject, body) {
  MailApp.sendEmail(Session.getEffectiveUser().getEmail(), subject, body, { name: 'KnuckleDown tasters' });
}
