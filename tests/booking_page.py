"""Exercise the booking link: pick a venue, a time, initials, pay; the optional email offer; and the iPad list it lands on."""
import json
import re
import sys
import unittest

import idle_promo as suite
import idle_promo_states as states
import screen_motion as motion

sys.path.append(str(suite.ROOT))
import stamp

expect = suite.expect
PAGE = suite.HOST + "/kd-hud/v.html"
VENUE = {"name": "Fictional <North>", "blurb": "Sample", "where": "By the door", "price_pence": 1500, "pay_url": "https://pay.invalid/x",
         "session_min": 15, "slot_min": 20}
TODAY, LATER = [{"day": day, "start": "10:00", "end": "14:00", "taken": taken} for day, taken in (("2026-12-09", ["12:20"]), ("2027-01-07", []))]
LIST = {"found": True, "today": "2026-12-09", "now": "12:00:00", "venue": VENUE, "days": [TODAY, LATER], "upcoming": [TODAY, LATER],
        "day": {**TODAY, "waiting": 1, "chair_busy": True, "chair_free_in_sec": 300}}
# What the website and the booking page may show: names, days, and how many times are free.
VENUES = {"today": "2026-12-09", "now": "12:00:00", "venues": [
    {"slug": slug, "name": name, "where": "By the door", "price_pence": 1500, "session_min": 15,
     "days": [{"day": day, "start": "10:00", "end": "14:00", "open": 5, "busy": False}] if day else []}
    for slug, name, day in (("north", "Fictional <North>", "2026-12-09"), ("south", "Fictional South", "2027-01-07"), ("east", "Fictional East", None))]}
TIME = "#slots [data-t='13:20']"
MIDDLE = "el => { const r = el.getBoundingClientRect(); return [r.left, r.top + r.height / 2]; }"
# What looks untidy: anything that sticks out of the panel it is on, buttons whose words need a second line, and hours or dates
# that a line's end cuts in two. The row of days may run on, because it scrolls.
LOOSE = """() => { const bad = new Set(), css = e => getComputedStyle(e), n = parseFloat, say = (e, what) => bad.add(what + ': ' + e.innerText.trim().slice(0, 40));
  const painted = e => e === document.body || css(e).backgroundColor !== 'rgba(0, 0, 0, 0)' || n(css(e).borderLeftWidth) > 0;
  const under = e => painted(e) ? e : under(e.parentElement);
  const fit = (r, p, e) => { const b = p.getBoundingClientRect(), s = css(p);
    if (r.left < b.left + n(s.paddingLeft) + n(s.borderLeftWidth) - .6 || r.right > b.right - n(s.paddingRight) - n(s.borderRightWidth) + .6) say(e, 'sticks out'); };
  const lines = r => new Set([...r.getClientRects()].map(x => Math.round(x.top))).size;
  document.querySelectorAll('main *').forEach(e => { if (e.getClientRects().length && painted(e) && !e.closest('#days')) fit(e.getBoundingClientRect(), under(e.parentElement), e); });
  const words = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (words.nextNode()) { const t = words.currentNode, e = t.parentElement, r = document.createRange(); r.selectNodeContents(t);
    if (!t.data.trim() || !e.getClientRects().length) continue;
    if (!e.closest('#days')) [...r.getClientRects()].forEach(x => fit(x, under(e), e));
    if (e.closest('button, a.go') && lines(r) > 1) say(e, 'needs two lines');
    for (const m of t.data.matchAll(/\\d\\d:\\d\\d( to |\\u00a0to\\u00a0|–)\\d\\d:\\d\\d|\\d+\\s(January|December|minutes?)/g)) { r.setStart(t, m.index); r.setEnd(t, m.index + m[0].length); if (lines(r) > 1) say(e, 'cut in two, ' + m[0]); } }
  return [...bad]; }"""
WIDTHS = (320, 344, 360, 375, 390, 430, 600, 768, 1024)
# Three people already wait on the iPad, so its board is full and only the list has room for a fourth.
QUEUE = "fixture.slots = ['13:00', '13:20', '13:40'].map((t, i) => ({ id: 'q' + i, day_id: 'north-day', slot_time: t, status: 'waiting', initials: 'Q' + i }));"


class Files(unittest.TestCase):
    def test_every_page_asks_for_the_files_it_was_tested_with(self):
        self.assertEqual([page.name for page in stamp.pages(suite.ROOT)], ["taster.html", "v.html"])
        self.assertEqual([page.name for page in stamp.pages(suite.ROOT) if stamp.stamped(page) != page.read_text(encoding="utf-8")], [], "run python3 stamp.py")

    def test_the_company_is_named_the_way_the_law_asks(self):
        for page in stamp.pages(suite.ROOT):
            footer = re.search(r"<footer>(.*)</footer>", page.read_text(encoding="utf-8").replace("&nbsp;", " "), re.S)[1]
            for part in ("Kenn Mann Massage and Bodywork Limited", "Registered in Scotland, number SC854327", "Registered office: 4th Floor", "G2 4HG"):
                self.assertIn(part, footer, page.name)


class Booking(motion.Moves):
    size = {"width": 390, "height": 700}

    def setUp(self):
        super().setUp()
        self.sent, self.list, self.answer, self.sign_up = [], json.loads(json.dumps(LIST)), {"ok": True}, 200
        self.venues, self.held, self.waiting = json.loads(json.dumps(VENUES)), (), []

    def serve(self, route):
        what = route.request.url.rsplit("/", 1)[-1]
        if ".supabase.co/" not in route.request.url:
            return super().serve(route)
        if what in self.held:                                  # an answer that is slow to come
            return self.waiting.append(route)
        self.reply(route, what, route.request.post_data_json)

    def reply(self, route, what, body):
        if what == "sess_venues_public":
            return route.fulfill(json=self.venues) if self.venues else route.fulfill(status=500)
        if what == "sess_public":
            name = next((v["name"] for v in (self.venues or VENUES)["venues"] if v["slug"] == body["p_slug"]), None)
            return route.fulfill(json={**self.list, "venue": {**self.list["venue"], "name": name}} if name else {"found": False})
        self.sent.append((what, body))
        if what == "sess_public_join":
            return route.fulfill(json={"day": body["p_day"], "time": body["p_time"], **self.answer})
        route.fulfill(status=self.sign_up, json={"ok": self.sign_up == 200}, headers={"access-control-allow-origin": "*"})

    def let_go(self):
        """The slow answers come at last."""
        self.page.wait_for_timeout(50)
        self.held, waiting, self.waiting = (), self.waiting, []
        for route in waiting:
            self.reply(route, route.request.url.rsplit("/", 1)[-1], route.request.post_data_json)

    def open(self, **options):
        super().open(PAGE + "?v=north", "#slots button", **options)
        self.assert_all_clear()

    def ask(self, initials="zz", email=None):
        self.page.click(TIME)
        self.page.fill("#ini", initials)
        if email is not None:
            self.page.check("#mail-on")
            self.page.fill("#mail", email)

    def assert_tidy(self, step):
        for width in WIDTHS:
            self.page.set_viewport_size({"width": width, "height": 700})
            self.assertEqual(self.page.evaluate(LOOSE), [], f"{step}, {width} points wide")

    def press_from(self, start, tap, lands):
        """Press something, and check that the time sets off from where it was."""
        here = self.page.locator(start).evaluate(MIDDLE)
        self.press(tap)
        self.page.locator(lands).wait_for(state="attached")
        expect(self.page.locator(lands)).to_have_text("13:20")
        self.freeze(0)
        for was, now in zip(here, self.page.locator(lands).evaluate(MIDDLE)):
            self.assertAlmostEqual(was, now, delta=1.5, msg=tap)

class BookingPage(Booking):
    def test_the_chosen_time_travels_to_the_question_and_into_the_list(self):
        self.open()
        self.page.evaluate("scrollTo(0, 120)")
        for tap, lands in ((TIME, "#ask-q [data-fly]"), ("#ask-back", TIME + " [data-fly]"), (TIME, "#ask-q [data-fly]"), ("#ask-go", "#bk-time [data-fly]")):
            if tap == "#ask-go":
                self.page.fill("#ini", "zz")
            self.press_from("#ask-q [data-fly]" if tap.startswith("#ask") else TIME + " [data-fly]", tap, lands)
            self.assertTrue(self.page.evaluate("[...document.querySelectorAll('.kd-ghost')].every(g => g.inert && g.ariaHidden === 'true' && !g.id && !g.querySelector('[id]'))"))
            self.assert_all_clear()
            self.assertEqual(self.page.evaluate("scrollY"), 120 if tap == "#ask-back" else 0)
        expect(self.page.locator("#bk-tag")).to_have_text("ZZ · on the list")
        expect(self.page.locator("#h")).to_have_text("Chair massage at Fictional <North>")
        expect(self.page.locator("#bk-day")).to_have_text("Today at Fictional <North>")
        expect(self.page.locator("#bk-pay")).to_have_attribute("href", "https://pay.invalid/x?client_reference_id=north-20261209-1320-ZZ")
        expect(self.page.locator(TIME)).to_be_disabled()

    def test_changing_your_mind_quickly_turns_round_and_leaves_nothing_behind(self):
        self.open()
        self.press(TIME)
        self.freeze(130)
        self.page.evaluate("document.querySelectorAll('.kd-ghost').forEach(g => { g.dataset.old = 1; })")
        self.press_from("#ask-q [data-fly]", "#ask-back", TIME + " [data-fly]")
        expect(self.page.locator("[data-old]")).to_have_count(0)
        for wait in (0, 90):
            for tap in ("#days button:last-child", "#days button:first-child", TIME, "#mail-on", "#mail-on", "#ask-back", TIME, "#mail-on", "#ask-back"):
                self.press(tap)
                self.page.wait_for_timeout(wait)
        self.assert_all_clear()
        self.assertEqual(self.page.evaluate("document.querySelectorAll('main [style]').length"), 0)

    def test_every_step_is_instant_with_reduce_motion_or_no_motion_files(self):
        for self.blocked in ("", "motion/", "booking.js", "stage.js", "screens.css"):
            with self.subTest(self.blocked or "Reduce Motion"):
                self.open(reduced_motion="no-preference" if self.blocked else "reduce")
                for tap in ("#days button:last-child", TIME, "#mail-on", "#ask-back"):
                    self.assertEqual(self.page.evaluate(f"tap => {{ document.querySelector(tap).click(); return {motion.LEFT}; }}", tap), 0, tap)
                expect(self.page.locator("#slots")).to_be_visible()

    def test_a_tap_survives_the_ten_second_refresh(self):
        self.open()
        self.page.locator(TIME).hover()
        self.page.mouse.down()
        self.list["days"][0]["taken"].append("12:40")
        self.page.clock.run_for(10_500)
        expect(self.page.locator("#slots [data-t='12:40']")).to_have_text("12:40taken")
        self.page.mouse.up()
        expect(self.page.locator("#ask")).to_be_visible()

    def test_a_browser_that_stores_nothing_still_shows_the_booking(self):
        self.page.add_init_script("Object.defineProperty(window, 'localStorage', { get() { throw new Error('blocked'); } });")
        self.open()
        self.ask()
        self.page.click("#ask-go")
        expect(self.page.locator("#bk-time")).to_have_text("13:20")

    def test_the_email_offer_starts_unticked_and_a_booking_never_needs_it(self):
        self.open()
        self.ask()
        expect(self.page.locator("#mail-on")).not_to_be_checked()
        expect(self.page.locator("#mail")).to_be_hidden()
        self.page.keyboard.press("Enter")
        expect(self.page.locator("#booked")).to_be_visible()
        self.assertEqual(self.sent, [("sess_public_join", {"p_slug": "north", "p_day": "2026-12-09", "p_time": "13:20", "p_initials": "ZZ"})])
        expect(self.page.locator("#bk-news")).to_be_hidden()

    def test_a_ticked_box_sends_the_address_and_the_words_apart_from_the_booking(self):
        self.open()
        self.ask(email=" zz@example.com ")
        shown = " ".join(self.page.locator(selector).text_content() for selector in (".offer", "#mail-box"))
        self.page.click("#ask-go")
        expect(self.page.locator("#bk-news")).to_have_text("News and offers will go to zz@example.com.")
        self.assertEqual([what for what, _ in self.sent], ["sess_public_join", "snn-signup"])
        self.assertEqual(self.sent[1][1], {"email": "zz@example.com", "consent": True, "consent_text": " ".join(shown.split()),
                                           "source": "booking-page", "page_ref": "north"})
        self.assertIn("KnuckleDown, a trading name of Kenn Mann Massage and Bodywork Limited", shown)   # who is asking
        self.assertLess(len(shown), 1000)                      # the list keeps this many letters of it
        self.page.click("#slots .open")
        expect(self.page.locator("#mail-on")).not_to_be_checked()
        self.assertEqual([self.page.input_value(field) for field in ("#ini", "#mail")], ["", ""])

    def test_a_mistyped_address_is_caught_first_and_a_failed_save_keeps_the_booking(self):
        self.open()
        self.ask(email="zz@example")
        self.page.click("#ask-go")
        expect(self.page.locator("#ask-msg")).to_have_text("Check the email address, or untick the box.")
        expect(self.page.locator("#mail")).to_be_focused()
        self.assertEqual(self.sent, [])
        self.sign_up = 500
        self.page.fill("#mail", "zz@example.com")
        self.page.click("#ask-go")
        expect(self.page.locator("#bk-time")).to_have_text("13:20")
        expect(self.page.locator("#bk-news")).to_contain_text("did not save")

    def test_a_time_someone_else_just_took_goes_back_to_the_times(self):
        self.open()
        self.answer = {"ok": False, "why": "taken"}
        self.ask(email="zz@example.com")
        self.page.click("#ask-go")
        expect(self.page.locator("#ask-msg")).to_have_text("That time has just been taken. Pick another.")
        self.page.clock.run_for(1600)
        expect(self.page.locator("#slots")).to_be_visible()
        self.assertEqual([what for what, _ in self.sent], ["sess_public_join"])
        self.page.click("#slots .open")
        self.assertEqual([self.page.input_value(field) for field in ("#ini", "#mail")], ["zz", "zz@example.com"])


class PickingAVenue(Booking):
    SOUTH, NAME = "[data-v='south']", "#h [data-fly]"

    def open(self, address=PAGE, ready=".place", **options):
        motion.Moves.open(self, address, ready, **options)
        self.assert_all_clear()

    def assert_travels(self, start, press, lands):
        """Something pressed sends the venue's name off from where it was."""
        here = self.page.locator(start).evaluate(MIDDLE)
        self.page.evaluate(press)
        self.page.locator(lands).wait_for()
        self.freeze(0)
        for was, now in zip(here, self.page.locator(lands).evaluate(MIDDLE)):
            self.assertAlmostEqual(was, now, delta=1.5, msg=press)
        self.assertTrue(self.page.evaluate("[...document.querySelectorAll('.kd-ghost')].every(g => g.inert || !g.childNodes.length)"))
        self.assert_all_clear()

    def test_a_venue_opens_into_its_page_and_goes_back_into_the_list(self):
        self.open()
        expect(self.page.locator("#h")).to_have_text("Pick your venue")
        for venue, says in zip(self.page.locator(".place .when").all(), ("Here today until 14:00", "Thursday 7 January, 10:00 to 14:00", "No days open yet"), strict=True):
            expect(venue).to_have_text(says)
        card = f".place{self.SOUTH} b"
        for leave in ("document.querySelector('#b-where').click()", "history.back()"):
            self.assert_travels(card, f"document.querySelector(\"{self.SOUTH}\").click()", self.NAME)
            expect(self.page.locator("#h")).to_have_text("Chair massage at Fictional South")
            expect(self.page.locator("#slots button").first).to_be_visible()
            self.assertEqual(self.page.evaluate("location.search"), "?v=south")
            self.assert_travels(self.NAME, leave, card)
            expect(self.page.locator("#h")).to_have_text("Pick your venue")
            self.assertEqual(self.page.evaluate("[location.search, history.length]"), ["", 3])
        self.page.evaluate("history.forward()")
        expect(self.page.locator(self.NAME)).to_have_text("Fictional South")

    def test_a_link_to_one_venue_can_change_to_another(self):
        self.open(PAGE + "?v=north", "#slots button")
        self.page.click("#b-where")
        self.page.click(self.SOUTH)
        expect(self.page.locator(self.NAME)).to_have_text("Fictional South")
        self.page.click("#slots .open")
        expect(self.page.locator("#b-where")).to_be_hidden()   # one thing at a time
        self.page.fill("#ini", "zz")
        self.page.click("#ask-go")
        expect(self.page.locator("#bk-day")).to_have_text("Today at Fictional South")
        self.assertEqual(self.sent[0][1]["p_slug"], "south")

    def test_the_times_may_come_while_the_venue_is_still_opening(self):
        self.open()
        self.held = ("sess_public",)
        self.press(self.SOUTH)
        self.freeze(60)
        self.page.evaluate("document.querySelectorAll('.kd-ghost').forEach(g => { g.dataset.opening = 1; })")
        opening = self.page.locator("[data-opening]").count()
        expect(self.page.locator("#state")).to_have_text("Loading…")
        self.let_go()
        self.page.locator("#slots button").first.wait_for(state="attached")
        self.assertGreater(opening, 0)
        self.assertEqual(self.page.locator("[data-opening]").count(), opening)          # it goes on opening
        self.assert_all_clear()

    def test_a_booking_stays_with_its_venue_when_someone_moves_on(self):
        self.open(PAGE + "?v=north", "#slots button")
        self.held = ("sess_public_join",)
        self.ask(email="zz@example.com")
        self.press("#ask-go")
        self.page.evaluate("history.pushState(null, '', '?v=south'); dispatchEvent(new PopStateEvent('popstate'))")
        expect(self.page.locator(self.NAME)).to_have_text("Fictional South")
        self.let_go()
        self.page.wait_for_function("localStorage.getItem('kd-v-mine-north')")
        expect(self.page.locator("#booked")).to_be_hidden()
        self.assertEqual(self.page.evaluate("Object.keys(localStorage)"), ["kd-v-mine-north"])
        self.assertEqual([(what, body.get("p_slug") or body["page_ref"]) for what, body in self.sent], [("sess_public_join", "north"), ("snn-signup", "north")])

    def test_one_venue_goes_straight_in_and_one_with_no_days_cannot_be_opened(self):
        self.open()
        expect(self.page.locator(".place.none")).to_have_text("Fictional EastNo days open yet")
        self.page.locator(".place.none").click()
        expect(self.page.locator("#h")).to_have_text("Pick your venue")
        self.venues["venues"] = self.venues["venues"][:1]
        self.open(PAGE, "#slots button")
        expect(self.page.locator(self.NAME)).to_have_text("Fictional <North>")
        expect(self.page.locator("#b-where")).to_be_hidden()
        self.venues["venues"] = []
        self.open(PAGE, "#h")
        expect(self.page.locator("#state")).to_have_text("No venues are open for booking just now. Check back soon.")

    def test_a_list_that_does_not_load_is_asked_for_again(self):
        self.venues = None
        self.open(PAGE, "#state")
        expect(self.page.locator("#state")).to_contain_text("this page retries by itself")
        self.venues = VENUES
        self.page.clock.run_for(10_500)
        expect(self.page.locator(".place")).to_have_count(3)

    def test_the_website_hands_over_the_name_and_nobody_else_can(self):
        for sender, shown in (("https://knuckledown.app/", "Chair massage at Handed over"), ("https://elsewhere.invalid/", ""), (None, "")):
            self.held = ("sess_public", "sess_venues_public")
            self.page.goto("about:blank")
            self.page.goto(PAGE + "?v=south#Handed%20over", referer=sender)
            expect(self.page.locator("#h")).to_have_text(shown)
            self.assertEqual(self.page.evaluate("location.hash"), "")
            self.let_go()
            expect(self.page.locator("#slots button").first).to_be_visible()
            expect(self.page.locator(self.NAME)).to_have_text("Fictional South")

    def test_picking_a_venue_is_instant_with_reduce_motion_or_no_motion_files(self):
        for self.blocked in ("", "motion/", "booking.js", "stage.js", "screens.css"):
            with self.subTest(self.blocked or "Reduce Motion"):
                self.open(reduced_motion="no-preference" if self.blocked else "reduce")
                self.assertEqual(self.page.evaluate(f"s => {{ document.querySelector(s).click(); return {motion.LEFT}; }}", self.SOUTH), 0)
                expect(self.page.locator("#slots")).to_be_visible()
                self.page.click("#b-where")
                expect(self.page.locator(".place")).to_have_count(3)


    def test_every_step_is_tidy_on_every_width(self):
        for venue, name in zip(self.venues["venues"], ("Spaces, West George Street", "Fictional Training Academy", "Fictional Conference Centre")):
            venue["name"] = name
        self.list["venue"]["where"] = "Look for the KnuckleDown chair and banner."
        self.open(reduced_motion="reduce")
        self.assert_tidy("the venues")
        self.page.click("[data-v='north']")
        self.page.locator(TIME).wait_for()
        self.assert_tidy("the times, with someone in the chair")
        self.page.click(TIME)
        self.assert_tidy("the question")
        self.page.check("#mail-on")
        self.page.click("details summary")
        self.assert_tidy("the email offer")
        self.page.fill("#mail", "zz@example.com")
        self.page.fill("#ini", "wmw")
        self.page.click("#ask-go")
        expect(self.page.locator("#bk-news")).to_contain_text("News and offers will go to")
        self.assert_tidy("on the list")
        self.list["day"], self.list["days"] = LATER, [LATER]
        self.page.click("#b-where")
        self.page.click("[data-v='south']")
        self.page.locator(TIME).wait_for()
        self.assert_tidy("the times of a later day")


class OnTheWebsite(motion.Moves):
    def test_a_venue_is_on_the_website_only_while_its_box_is_ticked(self):
        self.open(suite.BOARD + "?demo=1", "#session")
        self.press("#b-setup")
        self.assert_all_clear()
        self.page.locator("#setup-body summary").click()
        for name, listed in (("Demo venue", True), ("Demo venue", False)):
            box = self.page.get_by_label("Show on the website")
            expect(box).to_be_checked(checked=listed)
            expect(self.page.locator("#setup-body summary")).to_contain_text("on the website" if listed else name)
            self.assertGreaterEqual(self.page.locator(".listed").bounding_box()["height"], 44)
            box.set_checked(not listed)
            self.page.get_by_role("button", name="Save " + name).click()
            expect(self.page.get_by_text("Saved.", exact=True)).to_be_visible()
        expect(self.page.get_by_label("Show on the website")).to_be_checked()
        self.page.locator("#venue-form [name=name]").fill("Fictional West")
        self.page.locator("#venue-form [name=mac_form]").fill("https://mac.invalid.ts.net/kd/screen")
        self.page.get_by_role("button", name="Add venue").click()
        box = self.page.locator("details[open]").get_by_label("Show on the website")
        expect(box).not_to_be_checked()                        # a new one starts off it
        self.page.evaluate("""() => addEventListener('click', e => {
            if (e.target.closest('.venue-connect')) { window.held = e.defaultPrevented; e.preventDefault(); } })""")
        for ticked in (True, False):                           # only an unsaved change holds its form back
            box.set_checked(ticked)
            self.page.click("details[open] a.venue-connect")
            self.assertEqual(self.page.evaluate("held"), ticked)


class OntoTheIPad(motion.Moves):
    def serve(self, route):
        if route.request.url.endswith("/vendor/supabase.js"):
            return route.fulfill(body=states.FIXTURE + QUEUE, content_type="application/javascript")
        super().serve(route)

    def test_a_booking_from_the_link_comes_into_the_open_list(self):
        self.open(suite.BOARD, "#c-now")
        self.page.click("#b-list")
        expect(self.page.locator("#list-rows .free")).to_have_count(3)
        self.page.clock.run_for(2000)
        self.assert_all_clear()
        self.page.evaluate("""fixture.slots.push({ id: 'new', day_id: 'north-day', slot_time: '14:20', status: 'waiting', initials: 'ZZ' })""")
        self.page.clock.run_for(5100)
        row = self.page.locator("#list-rows [data-id='new']")
        expect(row).to_contain_text("ZZ")
        self.assertEqual(self.page.evaluate(f"{motion.MOVES}.filter(a => a.effect.target.dataset.id === 'new').length"), 2)
        self.assert_all_clear()

    def test_set_up_tells_the_database_which_venues_are_on_the_website(self):
        self.open(suite.BOARD, "#c-now")
        self.page.evaluate("fixture.venues[1].listed = false")
        self.page.clock.run_for(5100)
        self.press("#b-setup")
        self.assert_all_clear()
        for name, sent in (("Fictional North", None), ("Fictional South", True)):      # North's row has no such box
            self.page.locator("#setup-body summary", has_text=name).click()
            box = self.page.locator("details[open]", has_text=name).get_by_label("Show on the website")
            expect(box).to_have_count(0 if sent is None else 1)
            if sent:
                box.check()
            self.page.get_by_role("button", name="Save " + name).click()
            expect(self.page.get_by_text("Saved.", exact=True)).to_be_visible()
            self.assertEqual(self.page.evaluate("[fixture.sent.name, fixture.sent.listed ?? null]"), [name, sent])


if __name__ == "__main__":
    unittest.main()
