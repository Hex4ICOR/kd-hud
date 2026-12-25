"""Exercise the free taster page: the office, a time, the details, the travel supplement; and the same visits in Set-up on the iPad."""
import json
import unittest
from urllib.parse import unquote

import booking_page as booking
import idle_promo as suite
import screen_motion as motion

expect = suite.expect
PAGE = suite.HOST + "/kd-hud/taster.html"
DAYS = [{"day": "2026-12-11", "times": ["10:45", "11:15"]}, {"day": "2026-12-14", "times": ["10:45", "11:15", "11:45"]}]
OFFICES = {"PA1 1AA": {"minutes": 40, "spt": True, "days": DAYS}, "FK8 1AA": {"minutes": 60, "spt": False, "days": DAYS}, "G2 1AL": {"minutes": 10, "spt": True, "days": []}}
DETAILS = {"company": "Fictional <b>Ltd</b>", "address": "1 Sample Street", "name": "Sam Sample", "email": "sam@example.com"}
TIME, AT = "#slots [data-t='11:15']", "[data-fly=at]"
NEWS = "News and offers will go to sam@example.com."


class Taster(booking.Booking):
    down = False

    def serve(self, route):
        route.abort() if self.down and ".supabase.co/" in route.request.url else super().serve(route)

    def reply(self, route, what, body):
        self.sent.append((what, body))
        if what == "taster_public":
            office = OFFICES.get(body["p_postcode"])
            return route.fulfill(json={"ok": True, "postcode": body["p_postcode"], "visit_min": 60, **office} if office else {"ok": False, "why": "far"})
        if what == "taster_book":
            return route.fulfill(json=self.answer)
        super().reply(route, what, body)

    def open(self, address=PAGE, ready="#pc", **options):
        motion.Moves.open(self, address, ready, **options)
        self.assert_all_clear()

    def times(self, office="pa1 1aa"):
        self.page.fill("#pc", office)
        self.page.click("#pc-go")
        self.page.locator("#slots button").first.wait_for()

    def details(self, **changed):
        for name, value in {**DETAILS, **changed}.items():
            self.page.fill(f"[name={name}]", value)

    def step(self):
        return self.page.evaluate("document.querySelector('main').dataset.step")


class TasterPage(Taster):
    def assert_flies(self, start, press, lands, says):
        here = self.page.locator(start).evaluate(booking.MIDDLE)
        self.press(press)
        self.page.locator(lands).wait_for()
        self.freeze(0)
        expect(self.page.locator(lands)).to_have_text(says)
        for was, now in zip(here, self.page.locator(lands).evaluate(booking.MIDDLE)):
            self.assertAlmostEqual(was, now, delta=1.5, msg=press)
        self.assertTrue(self.page.evaluate("[...document.querySelectorAll('.kd-ghost')].every(g => g.inert && !g.id && !g.querySelector('[id]'))"))
        self.assert_all_clear()

    def test_the_office_and_the_time_travel_through_every_step(self):
        self.open()
        self.page.fill("#pc", "pa1 1aa")
        self.page.locator("#pc").blur()
        self.assert_flies(f"#office {AT}", "#pc-go", f"#site {AT}", "PA1 1AA")
        self.assert_flies(f"#site {AT}", "#b-office", f"#office {AT}", "PA1 1AA")
        self.assert_flies(f"#office {AT}", "#pc-go", f"#site {AT}", "PA1 1AA")
        self.assert_flies(TIME + " [data-fly]", TIME, "#ask-q [data-fly]", "11:15")
        self.assert_flies("#ask-q [data-fly]", "#ask-back", TIME + " [data-fly]", "11:15")
        self.assert_flies(f"#site {AT}", TIME, f"#ask-p {AT}", "PA1 1AA")
        self.details()
        self.assert_flies("#ask-q [data-fly]", "#ask-go", "#bk-time [data-fly]", "11:15")
        expect(self.page.locator("#bk-tag")).to_have_text("Fictional <b>Ltd</b> · free taster")
        expect(self.page.locator("#bk-day")).to_have_text("Friday 11 December, 1 Sample Street, PA1 1AA")

    def test_a_booking_sends_the_visit_and_nothing_else(self):
        self.open()
        self.times("pa1-1aa ")
        self.page.click("#days button:last-child")
        self.page.click(TIME)
        expect(self.page.locator("#ask-extra")).to_be_hidden()
        self.details(phone="0141 496 0000", name="  Sam Sample ")
        expect(self.page.locator("#news-on")).not_to_be_checked()
        self.page.keyboard.press("Enter")
        expect(self.page.locator("#booked")).to_be_visible()
        self.assertEqual(self.sent, [("taster_public", {"p_postcode": "PA1 1AA"}), ("taster_book", {"p_postcode": "PA1 1AA", "p_day": "2026-12-14", "p_time": "11:15",
            "p_company": DETAILS["company"], "p_address": "1 Sample Street", "p_name": "Sam Sample", "p_email": "sam@example.com", "p_phone": "0141 496 0000"})])
        expect(self.page.locator("#bk-news")).to_be_hidden()
        self.assertNotRegex(self.page.evaluate("JSON.stringify(localStorage)"), "Sam Sample|@|0141")    # no person's name, email or number stays in the browser
        self.assertEqual(self.page.evaluate("location.hash"), "")
        self.page.reload()
        expect(self.page.locator("#bk-time")).to_have_text("11:15")
        self.page.click("#bk-more")
        expect(self.page.locator("#pc")).to_be_visible()

    def test_outside_the_spt_area_the_supplement_is_said_before_booking(self):
        self.open()
        self.times("FK8 1AA")
        expect(self.page.locator("#site")).to_have_text("FK8 1AAAbout 60 minutes from the city centre")
        expect(self.page.locator("#extra")).to_contain_text("travel supplement applies")
        self.page.click(TIME)
        expect(self.page.locator("#ask-extra")).to_contain_text("We email you the amount to agree")
        self.details()
        self.page.click("#ask-go")
        expect(self.page.locator("#bk-extra")).to_contain_text("travel supplement")

    def test_too_far_or_not_a_postcode_says_so_and_stays(self):
        self.open()
        for typed, says in (("", "Type the full postcode"), ("G2", "Type the full postcode"), ("IV1 1AA", "too far to get there and back between 10:00 and 14:00")):
            self.page.fill("#pc", typed)
            self.page.click("#pc-go")
            expect(self.page.locator("#pc-msg")).to_contain_text(says)
            self.assertEqual((self.step(), self.page.input_value("#pc")), ("office", typed))
        self.assertEqual(len(self.sent), 1)                    # only a whole postcode is asked about
        self.page.fill("#pc", "G2 1AL")
        self.page.click("#pc-go")
        expect(self.page.locator("#book-h")).to_have_text("Every Monday and Friday is taken")
        expect(self.page.locator("#days")).to_be_hidden()

    def test_every_step_is_tidy_on_every_width(self):
        self.open(reduced_motion="reduce")
        self.page.fill("#pc", "IV1 1AA")
        self.page.click("#pc-go")
        expect(self.page.locator("#pc-msg")).to_contain_text("too far")
        self.assert_tidy("an office too far away")
        self.times("FK8 1AA")
        self.assert_tidy("the times")
        self.page.click(TIME)
        self.assert_tidy("the details")
        self.details(company="Fictional Company Limited", address="Sample House, 123 Example Street")
        self.page.click("#ask-go")
        expect(self.page.locator("#booked")).to_be_visible()
        self.assert_tidy("the visit")

    def test_a_missing_detail_is_named_and_nothing_is_sent(self):
        self.open()
        self.times()
        self.page.click(TIME)
        self.details(company=" ", address="", name="", email="sam@example")
        for field, says in (("company", "company name"), ("address", "building and street"), ("name", "your name"), ("email", "Check the email")):
            self.page.click("#ask-go")
            expect(self.page.locator("#ask-msg")).to_contain_text(says)
            expect(self.page.locator(f"[name={field}]")).to_be_focused()
            self.page.fill(f"[name={field}]", DETAILS[field])
        self.assertEqual([what for what, _ in self.sent], ["taster_public"])

    def test_a_refused_booking_keeps_what_was_typed(self):
        self.open()
        self.times()
        self.page.click(TIME)
        self.details()
        for why, says in (("limit", "already has a taster booked"), ("busy", "Try again in an hour"), ("odd", "Could not save"), ("taken", "just been taken")):
            self.answer = {"ok": False, "why": why}
            self.page.click("#ask-go")
            expect(self.page.locator("#ask-msg")).to_contain_text(says)
            self.assertEqual(self.step(), "ask")
        self.page.clock.run_for(1600)
        self.assertEqual(self.step(), "pick")
        self.page.click(TIME)
        self.assertEqual(self.page.input_value("[name=company]"), DETAILS["company"])

    def test_news_by_email_is_separate_and_only_with_the_box_ticked(self):
        for self.sign_up, says in ((200, NEWS), (500, "did not save for news")):
            self.sent.clear()
            self.open(PAGE, "main")
            if self.step() == "in":
                self.page.click("#bk-more")
            self.times()
            self.page.click(TIME)
            self.details()
            self.page.check("#news-on")
            shown = " ".join(self.page.locator(".offer").text_content().split())
            self.page.click("#ask-go")
            expect(self.page.locator("#bk-news")).to_contain_text(says)
            self.assertEqual(self.sent[-1], ("snn-signup", {"email": "sam@example.com", "consent": True, "consent_text": shown, "source": "taster-page", "page_ref": "PA1 1AA"}))
            self.assertIn("KnuckleDown, a trading name of Kenn Mann Massage and Bodywork Limited", shown)
            self.assertLess(len(shown), 1000)

    def test_the_website_hands_over_the_office(self):
        self.held = ("taster_public",)
        self.page.goto(PAGE + "#PA1%201AA")
        expect(self.page.locator("#site")).to_have_text("PA1 1AAFinding your times…")
        self.let_go()
        expect(self.page.locator(TIME)).to_be_visible()
        self.assert_all_clear()
        self.page.click("#b-office")
        self.assertEqual((self.step(), self.page.evaluate("location.hash"), self.page.input_value("#pc")), ("office", "", "PA1 1AA"))
        self.page.click("#pc-go")
        expect(self.page.locator(TIME)).to_be_visible()
        self.page.evaluate("history.back()")
        expect(self.page.locator("#pc")).to_be_visible()
        for link, says in (("#IV1%201AA", "too far"), ("#%3Cimg%20src=x%3E", "")):
            self.page.goto("about:blank")
            self.page.goto(PAGE + link)
            expect(self.page.locator("#pc-msg")).to_contain_text(says)
            self.assertEqual(self.step(), "office")

    def test_no_connection_says_so_and_keeps_the_times_on_screen(self):
        self.open()
        self.down = True
        self.page.fill("#pc", "PA1 1AA")
        self.page.click("#pc-go")
        expect(self.page.locator("#pc-msg")).to_have_text("No connection. Try again in a moment.")
        self.down = False
        self.page.click("#pc-go")
        expect(self.page.locator(TIME)).to_be_visible()
        self.down = True
        self.page.clock.run_for(61_000)
        self.page.click(TIME)
        self.details()
        self.page.click("#ask-go")
        expect(self.page.locator("#ask-msg")).to_have_text("No connection. Try again in a moment.")

    def test_every_step_is_instant_with_reduce_motion_or_no_motion_files(self):
        for self.blocked in ("", "motion/", "booking.js", "stage.js", "screens.css"):
            with self.subTest(self.blocked or "Reduce Motion"):
                self.open(reduced_motion="no-preference" if self.blocked else "reduce")
                self.times()
                for tap in ("#days button:last-child", TIME, "#ask-back", "#b-office"):
                    self.assertEqual(self.page.evaluate(f"tap => {{ document.querySelector(tap).click(); return {motion.LEFT}; }}", tap), 0, tap)
                expect(self.page.locator("#pc")).to_be_visible()

    def test_the_calendar_file_holds_the_visit(self):
        self.open()
        self.times()
        self.page.click(TIME)
        self.details(address="1 Sample Street, 2nd floor; back door")
        self.page.click("#ask-go")
        with self.page.expect_download() as got:
            self.page.click("#bk-ics")
        self.assertEqual(got.value.suggested_filename, "knuckledown-20261211-1115.ics")
        with open(got.value.path(), newline="") as file:
            lines = file.read().split("\r\n")
        for line in ("DTSTART;TZID=Europe/London:20261211T111500", "DTEND;TZID=Europe/London:20261211T121500", "TRIGGER:-PT60M",
                     r"LOCATION:1 Sample Street\, 2nd floor\; back door\, PA1 1AA"):
            self.assertIn(line, lines)


VISIT = {"id": "visit", "day": "2026-12-14", "start_time": "11:00:00", "travel_min": 60, "company": "Fictional <b>Ltd</b>", "address": "1 Sample Street", "postcode": "FK8 1AA",
         "name": "Sam Sample", "email": "sam@example.com", "phone": "0141 496 0000", "outside": True, "supplement_pence": None, "status": "booked"}
# The iPad's database with the taster tables in it: it keeps what it is sent.
TABLES = booking.states.FIXTURE + """
(() => {
  fixture.tasters = [%s]; fixture.closed = [{ day: '2026-12-25' }]; fixture.wrote = []; fixture.script = null; fixture.busy = [];
  const make = supabase.createClient, rows = { taster_off: () => fixture.closed, taster_visits: () => fixture.tasters.filter(v => v.status === 'booked'), taster_script: () => fixture.script, taster_busy: () => fixture.busy };
  supabase.createClient = () => { const old = make(), { from } = old; old.from = table => { if (!table.startsWith('taster_') || fixture.missing) return from(table);
    let row = null; const q = { then(done) { done({ data: structuredClone(rows[table]()), error: null }); } };
    for (const step of ['select', 'gte', 'order', 'limit', 'single', 'maybeSingle', 'delete']) q[step] = () => q;
    q.update = x => { row = x; return q; }; q.eq = (column, value) => { if (row) { fixture.wrote.push([table, value, row]); Object.assign(fixture.tasters.find(v => v.id === value), row); } else if (column === 'day') fixture.closed = []; return q; };
    q.upsert = (x, how) => { fixture.wrote.push([table, how.ignoreDuplicates, x]); fixture.closed.push(x); return q; };
    return q; };
    old.rpc = async name => { fixture.wrote.push([name]); fixture.script = { made_at: new Date().toISOString(), used_at: null }; return { data: 'fresh-key', error: null }; }; return old; };
})();""" % json.dumps(VISIT)


class TastersInSetUp(motion.Moves):
    missing = False
    script = None

    def serve(self, route):
        if route.request.url.endswith("/vendor/supabase.js"):
            return route.fulfill(body=TABLES + f"fixture.missing = {json.dumps(self.missing)}; fixture.script = {json.dumps(self.script)};", content_type="application/javascript")
        super().serve(route)

    def set_up(self):
        self.open(suite.BOARD, "#c-now")
        self.press("#b-setup")
        self.assert_all_clear()
        return self.page.locator("#setup-body .box", has=self.page.get_by_role("heading", name="Free tasters"))

    def test_a_visit_shows_what_kenn_needs_and_the_supplement_goes_in_the_email(self):
        box = self.set_up()
        for says in ("Mon 14 Dec · 11:00 · Fictional <b>Ltd</b> leave the city centre by 10:00", "1 Sample Street, FK8 1AA", "Sam Sample · sam@example.com · 0141 496 0000", "Fri 25 Dec closed"):
            expect(box).to_contain_text(says)
        email = box.get_by_role("link", name="Email them to confirm")
        expect(email).to_have_count(0)                         # not before there is an amount to agree
        box.locator("[name=pounds]").fill("17.5")
        box.get_by_role("button", name="Save").click()
        expect(email).to_be_visible()
        self.assertEqual(self.page.evaluate("fixture.wrote"), [["taster_visits", "visit", {"supplement_pence": 1750}]])
        letter = unquote(email.get_attribute("href"))
        for says in ("mailto:sam@example.com?subject=Your free KnuckleDown taster, Monday 14 December at 11:00&body=Hello Sam Sample,", "travel supplement of £17.50"):
            self.assertIn(says, letter)
        self.page.evaluate("addEventListener('click', click => click.preventDefault())")          # the mail app stays shut here
        email.click()
        self.page.wait_for_timeout(100)          # long enough for a fault in the page to be heard
        expect(box).to_be_visible()

    def test_the_email_script_comes_with_a_fresh_key(self):
        box = self.set_up().locator("#script")
        expect(box).to_contain_text("Email me each booking not set up yet")
        box.get_by_role("button", name="Make my script").click()
        expect(box).to_contain_text("made, not started yet")
        expect(box.get_by_role("link", name="script.new")).to_have_attribute("href", "https://script.new")
        script = box.get_by_role("textbox", name="The script").input_value()
        for says in ("const ADDRESS = 'https://wntqcuyylhoccgycakqi.supabase.co';", "const PUBLIC_KEY = 'sb_publishable_", "const MY_KEY = 'fresh-key';", "function start() {"):
            self.assertIn(says, script)
        self.assertNotIn("{{", script)
        self.page.evaluate("navigator.clipboard.writeText = async text => { fixture.copied = text; }")
        box.get_by_role("button", name="Copy the script").click()
        expect(box.get_by_role("button", name="Copied")).to_be_visible()
        self.assertEqual(self.page.evaluate("fixture.copied"), script)
        self.press("#setup-close")
        self.press("#b-setup")
        expect(box.get_by_role("textbox", name="The script")).to_have_count(0)          # the key is not kept on the page

    def test_set_up_says_when_the_script_last_looked_and_a_new_one_takes_two_presses(self):
        self.script = {"made_at": "2026-12-07T09:00:00Z", "used_at": "2026-12-09T11:50:00Z"}
        box = self.set_up().locator("#script")
        expect(box).to_contain_text("working, last looked Wed 9 Dec, 11:50")
        self.page.evaluate("fixture.script.used_at = '2026-12-09T10:50:00Z'")
        self.press("#setup-close")
        self.press("#b-setup")
        expect(box).to_contain_text("not working since Wed 9 Dec, 10:50")
        again = box.locator("[data-script]")
        again.click()
        expect(again).to_have_text("Make one? The old one stops.")
        self.assertEqual(self.page.evaluate("fixture.wrote"), [])
        again.click()
        expect(box).to_contain_text("made, not started yet")
        self.assertEqual(self.page.evaluate("fixture.wrote"), [["taster_script_key"]])

    def test_set_up_shows_what_the_calendar_keeps_clear(self):
        box = self.set_up().locator("#script")
        expect(box).to_contain_text("leaves out the times your calendar shows as Busy")
        expect(box).not_to_contain_text("so not offered")
        self.page.evaluate('''() => { fixture.busy = ['2026-12-07 10:00:00/2026-12-07 14:00:00', '2026-12-11 10:00:00/2026-12-11 11:05:00', '2026-12-11 13:00:00/2026-12-11 14:00:00', '2026-12-14 10:00:00/2026-12-14 14:00:00']
          .map(span => ({ away: '["' + span.replace('/', '","') + '")' })); }''')
        self.press("#setup-close")
        self.press("#b-setup")          # what is past stays away, as after a script that has stopped
        expect(box).to_contain_text("Busy in your calendar, so not offered: Fri 11 Dec · 10:00–11:05 and 13:00–14:00 Mon 14 Dec · 10:00–14:00", use_inner_text=True)

    def test_a_visit_is_cancelled_only_on_the_second_press(self):
        box = self.set_up()
        cancel = box.locator("[data-cancel]")
        cancel.click()
        expect(cancel).to_have_text("Cancel this visit?")
        self.assertEqual(self.page.evaluate("fixture.wrote"), [])
        cancel.click()
        expect(box).to_contain_text("None booked yet.")
        expect(self.page.locator("#setup-body .msg").first).to_have_text("Taster cancelled. Sam Sample is not told until you write to sam@example.com.")
        self.assertEqual(self.page.evaluate("fixture.wrote"), [["taster_visits", "visit", {"status": "cancelled"}]])

    def test_kenn_closes_a_day_and_opens_it_again(self):
        box = self.set_up()
        box.get_by_role("button", name="Open again").click()
        expect(box.get_by_role("button", name="Open again")).to_have_count(0)
        box.locator("#off-form [name=day]").fill("2027-01-15")
        box.get_by_role("button", name="Close it").click()
        expect(box).to_contain_text("Fri 15 Jan closed")
        self.assertEqual(self.page.evaluate("fixture.wrote"), [["taster_off", True, {"day": "2027-01-15"}]])

    def test_without_the_tables_the_box_stays_away(self):
        self.missing = True
        expect(self.set_up()).to_have_count(0)
        expect(self.page.get_by_role("heading", name="Weekly days")).to_be_visible()


if __name__ == "__main__":
    unittest.main()
