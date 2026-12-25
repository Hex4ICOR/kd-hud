"""Run taster-mail.gs, the small script in Kenn's own Google account, against stand-ins for Google's services."""
import re
import unittest

import idle_promo as suite

SCRIPT = (suite.ROOT / "taster-mail.gs").read_text(encoding="utf-8").replace("{{address}}", "https://db.invalid").replace("{{public}}", "public").replace("{{key}}", "secret")
VISIT = {"id": "near", "status": "booked", "outside": False, "leave": "2027-01-08T10:10:00+00:00", "arrive": "2027-01-08T10:45:00+00:00", "back": "2027-01-08T12:20:00+00:00",
         "company": "Fictional Ltd", "address": "1 Sample Street", "postcode": "G41 1AA", "name": "Sam Sample", "email": "sam@example.com", "phone": "0141 496 0000"}
SUMMER = {**VISIT, "id": "summer", "outside": True, "leave": "2027-07-05T09:00:00+00:00", "arrive": "2027-07-05T10:00:00+00:00", "back": "2027-07-05T12:00:00+00:00", "company": "Made Up & Sons", "phone": None}
GOOGLE = r"""
window.world = { visits: [], look: [], busy: null, others: {}, key: 'secret', sent: [], events: [], notes: {}, triggers: ['old'], asked: [], broken: '' };
const works = what => { if (world.broken === what) throw new Error(what + ' is down'); };
class CalendarEvent {
  constructor(title, start, end, more) { Object.assign(this, { title, start, end, tags: {} }, more); }
  getTag(name) { return this.tags[name] ?? null; }
  setTag(name, value) { works('tag ' + name); this.tags[name] = value; }
  getStartTime() { return this.start; }
  getEndTime() { return this.end; }
  getTransparency() { return { toString: () => this.shows || 'OPAQUE' }; }          // Google's word for Busy
  getMyStatus() { return { toString: () => this.answer || 'OWNER' }; }
  deleteEvent() { if (!world.events.includes(this)) throw new Error('already deleted'); world.events = world.events.filter(event => event !== this); }
}
const day = date => date.toISOString().slice(0, 10);
const calendar = {
  getId: () => 'main', getName: () => 'kenn@example.com',
  createEvent(title, start, end, more) { works('calendar'); world.events.push(new CalendarEvent(title, start, end, more)); return world.events.at(-1); },
  getEventsForDay: date => world.events.filter(event => day(event.start) === day(date)),
  getEvents(from, to, { search = '' } = {}) { if (from >= to) throw new Error('bad range'); return world.events.filter(event => event.start < to && event.end > from && event.title.includes(search)); },
};
const other = ([name, entries]) => ({ getId: () => name, getName: () => name, getEvents: (from, to) => entries.map(([start, end]) => new CalendarEvent('Private: elsewhere', new Date(start), new Date(end))).filter(event => event.start < to && event.end > from) });
const CalendarApp = { getDefaultCalendar: () => calendar, getAllCalendars: () => [calendar, ...Object.entries(world.others).map(other)] };
const MailApp = { sendEmail(to, subject, body, more) { works('mail'); world.sent.push({ to, subject, body, ...more }); } };
const Session = { getEffectiveUser: () => ({ getEmail: () => 'kenn@example.com' }) };
const LockService = { getScriptLock: () => ({ tryLock: () => true }) };
const PropertiesService = { getScriptProperties: () => ({ getProperties: () => ({ ...world.notes }), setProperty(name, value) { world.notes[name] = value; } }) };
const UrlFetchApp = { fetch(url, how) { const { p_key, p_busy, ...more } = JSON.parse(how.payload), about = url.split('/').pop() + (p_busy ? ' told' : '');
  works('internet'); works(about); world.asked.push([url, how.method, how.headers.apikey, Object.keys(more)]);
  const answer = p_key !== world.key ? { ok: false } : { ok: true, ...(p_busy ? {} : about === 'taster_feed' ? { visits: world.visits } : { look: world.look }) };
  if (answer.ok && p_busy) world.busy = p_busy;
  return { getContentText: () => JSON.stringify(answer) }; } };
const ScriptApp = { getProjectTriggers: () => [...world.triggers], deleteTrigger(gone) { world.triggers = world.triggers.filter(t => t !== gone); },
  newTrigger: name => ({ timeBased: () => ({ everyMinutes: n => ({ create() { world.triggers.push(`${name} every ${n}`); } }) }) }) };
const Utilities = { formatDate(date, timeZone, how) {
  const part = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone, weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(date).map(p => [p.type, p.value]));
  return how.replace(/'([^']*)'|EEEE|MMMM|HH|mm|d/g, (word, text) => text ?? { EEEE: part.weekday, MMMM: part.month, HH: part.hour, mm: part.minute, d: part.day }[word]); } };
"""


class TasterMail(suite.PromoBrowser):
    def setUp(self):
        super().setUp()
        self.page.goto(suite.HOST + "/kd-hud/sessions-config.js")
        self.page.evaluate(GOOGLE.replace("window.world", "globalThis.world") + SCRIPT + "\nglobalThis.google = { start, stop, look, calendar };")

    def run_it(self, name="look", **world):
        """Runs one function of the script after changing the world round it, and says what the world looks like then."""
        return self.page.evaluate("""([name, change]) => { Object.assign(world, change); let error = ''; try { google[name](); } catch (e) { error = e.message; }
            return { ...world, error, events: world.events.map(e => ({ ...e, start: e.start.toISOString(), end: e.end.toISOString() })) }; }""", [name, world])

    def test_start_looks_at_once_and_then_every_quarter_of_an_hour(self):
        world = self.run_it("start", visits=[VISIT])
        self.assertEqual(world["triggers"], ["look every 15"])
        self.assertEqual(world["asked"], [[f"https://db.invalid/rest/v1/rpc/{name}", "post", "public", []] for name in ("taster_feed", "taster_busy_times", "taster_busy_times")])
        self.assertEqual([m["subject"] for m in world["sent"]], ["Free taster: Fictional Ltd, Friday 8 January at 10:45", "Free tasters: this works"])
        self.assertEqual({m["to"] for m in world["sent"]}, {"kenn@example.com"})
        self.assertIn("leaves out the times marked Busy in: kenn@example.com. An all-day entry", world["sent"][1]["body"])
        self.assertEqual(self.run_it("stop")["triggers"], [])

    def test_one_email_and_one_calendar_event_for_each_visit(self):
        self.run_it(visits=[VISIT])
        world = self.run_it(visits=[VISIT, SUMMER])
        self.assertEqual(len(self.run_it()["sent"]), 2)
        near, summer = world["sent"]
        self.assertEqual(near["body"].split("\n\n"), [
            "Fictional Ltd has booked a free taster on Friday 8 January.",
            "Be there at 10:45. Leave the city centre by 10:10, back by 12:20.\n1 Sample Street, G41 1AA",
            "The trip is in your calendar, with the person to ask for.",
            "The email to confirm it is ready to send in Set-up on the iPad."])
        self.assertIn("Monday 5 July at 11:00", summer["subject"])
        self.assertIn("Leave the city centre by 10:00, back by 13:00.", summer["body"])
        self.assertIn("Set the travel supplement", summer["body"])
        for private in ("Sam Sample", "sam@", "0141"):          # who to ask for stays in the calendar, where it can be deleted after two years
            self.assertNotIn(private, near["body"] + near["subject"] + summer["body"])
        trip = world["events"][0]
        self.assertEqual((trip["title"], trip["start"], trip["end"], trip["location"]), ("Free taster: Fictional Ltd", "2027-01-08T10:10:00.000Z", "2027-01-08T12:20:00.000Z", "1 Sample Street, G41 1AA"))
        self.assertEqual(trip["description"].split("\n"), ["Be there at 10:45. Leave the city centre by 10:10, back by 12:20.", "", "Sam Sample", "sam@example.com", "0141 496 0000"])
        self.assertEqual(world["events"][1]["description"].split("\n")[-1], "sam@example.com")

    def test_the_page_hears_when_kenn_is_busy_and_never_with_what(self):
        monday, summer = ["2027-01-04T10:00:00+00:00", "2027-01-04T14:00:00+00:00"], ["2027-07-05T09:00:00+00:00", "2027-07-05T13:00:00+00:00"]
        self.page.evaluate('''entries => entries.forEach(([start, end, more]) => google.calendar.createEvent('Private: Pat Private', new Date(start), new Date(end), { location: 'A private place', ...more }))''', [
            ["2027-01-04T09:00:00Z", "2027-01-04T10:30:00Z", {}],                             # runs into the hours, so its start stays here
            ["2027-01-04T11:00:00Z", "2027-01-04T12:00:00Z", {"answer": "MAYBE"}],
            ["2027-01-04T12:00:00Z", "2027-01-04T13:00:00Z", {"shows": "TRANSPARENT"}],       # Free
            ["2027-01-04T12:30:00Z", "2027-01-04T13:30:00Z", {"answer": "NO"}],               # an invitation Kenn declined
            ["2027-01-04T18:00:00Z", "2027-01-04T19:00:00Z", {}],
            ["2027-01-05T10:00:00Z", "2027-01-05T14:00:00Z", {}],
            ["2027-07-04T23:00:00Z", "2027-07-07T23:00:00Z", {}]])                            # days off
        world = self.run_it(look=[monday, summer])
        self.assertEqual(world["busy"], [["2027-01-04T10:00:00.000Z", "2027-01-04T10:30:00.000Z"], ["2027-01-04T11:00:00.000Z", "2027-01-04T12:00:00.000Z"], ["2027-07-05T09:00:00.000Z", "2027-07-05T13:00:00.000Z"]])
        self.assertEqual((world["sent"], len(world["events"])), ([], 7))
        self.assertEqual(self.run_it(events=[])["busy"], [])

    def test_a_second_calendar_counts_when_its_name_says_so(self):
        hours = ["2027-01-04T10:00:00+00:00", "2027-01-04T14:00:00+00:00"]
        others = {"Work conflicts": [["2027-01-04T10:00:00Z", "2027-01-04T11:00:00Z"]], "Bills": [["2027-01-04T12:00:00Z", "2027-01-04T13:00:00Z"]]}
        world = self.run_it("start", look=[hours], others=others)
        self.assertEqual(world["busy"], [["2027-01-04T10:00:00.000Z", "2027-01-04T11:00:00.000Z"]])
        self.assertIn("marked Busy in: kenn@example.com, Work conflicts. An", world["sent"][0]["body"])

    def test_a_trip_keeps_its_time_clear_wherever_kenn_moves_it_until_it_is_cancelled(self):
        friday = ["2027-01-08T10:00:00+00:00", "2027-01-08T14:00:00+00:00"]
        self.assertEqual(self.run_it(visits=[VISIT], look=[friday])["busy"], [["2027-01-08T10:10:00.000Z", "2027-01-08T12:20:00.000Z"]])
        self.page.evaluate("Object.assign(world.events[0], { start: new Date('2027-01-08T11:30Z'), end: new Date('2027-01-08T13:40Z') })")
        self.assertEqual(self.run_it()["busy"], [["2027-01-08T11:30:00.000Z", "2027-01-08T13:40:00.000Z"]])
        self.assertEqual(self.run_it(visits=[{**VISIT, "status": "cancelled"}])["busy"], [])          # in the same look

    def test_a_page_that_cannot_be_told_does_not_hold_up_the_emails(self):
        for broken in ("taster_busy_times", "taster_busy_times told"):
            world = self.run_it(visits=[VISIT], broken=broken)
            self.assertEqual((world["error"], world["busy"], len(world["sent"]), world["notes"]), (f"{broken} is down", None, 1, {"near": "booked"}))
        self.assertEqual((self.run_it(broken="")["busy"], len(self.run_it()["sent"])), ([], 1))

    def test_a_cancelled_visit_leaves_the_calendar_without_an_email(self):
        self.run_it(visits=[VISIT, SUMMER])
        world = self.run_it(visits=[{**VISIT, "status": "cancelled"}, SUMMER])
        self.assertEqual([e["title"] for e in world["events"]], ["Free taster: Made Up & Sons"])
        self.assertEqual(len(world["sent"]), 2)
        world = self.run_it(events=[], visits=[{**VISIT, "status": "cancelled"}, {**SUMMER, "status": "cancelled"}])          # Kenn had taken it out by hand
        self.assertEqual((world["error"], world["events"], world["notes"]), ("", [], {"near": "cancelled", "summer": "cancelled"}))

    def test_a_look_that_breaks_off_is_finished_by_the_next_one(self):
        for broken, events in (("internet", 0), ("calendar", 0), ("mail", 1)):
            world = self.run_it(visits=[VISIT], broken=broken)
            self.assertEqual((world["error"], len(world["events"]), world["sent"], world["notes"]), (f"{broken} is down", events, [], {}))
        world = self.run_it(broken="")
        self.assertEqual((len(world["events"]), len(world["sent"]), world["notes"]), (1, 1, {"near": "booked"}))

    def test_a_newer_script_carries_on_and_the_older_one_stops(self):
        self.run_it("start", visits=[VISIT])
        world = self.run_it(notes={})          # the newer one starts without the older one's notes, on the same calendar
        self.assertEqual((len(world["events"]), len(world["sent"])), (1, 2))
        world = self.run_it(key="newer")
        self.assertEqual((world["triggers"], world["sent"][-1]["subject"], len(world["events"])), ([], "Free tasters: this script has stopped", 1))

    def test_the_calendar_forgets_a_visit_after_two_years_and_nothing_else(self):
        self.run_it(visits=[VISIT])
        self.page.evaluate("google.calendar.createEvent('Free taster: typed in by Kenn', new Date('2027-01-08T10:00Z'), new Date('2027-01-08T12:00Z'), {})")
        self.page.clock.set_system_time("2029-01-07T12:00:00Z")
        self.assertEqual(len(self.run_it(visits=[])["events"]), 2)
        self.page.clock.set_system_time("2029-01-09T12:00:00Z")
        self.assertEqual([e["title"] for e in self.run_it()["events"]], ["Free taster: typed in by Kenn"])

    def test_the_run_menu_offers_start_first_and_nothing_that_needs_a_visit(self):
        names = re.findall(r"^function (\w+)\(", SCRIPT, re.M)
        self.assertEqual([name for name in names if not name.endswith("_")], ["start", "stop", "look"])          # Google hides names that end in _
        self.assertNotIn("{{", SCRIPT)


if __name__ == "__main__":
    unittest.main()
