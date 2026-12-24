"""Exercise the booking link: pick a time, initials, pay; the optional email offer; and the iPad list it lands on."""
import json
import unittest

import idle_promo as suite
import idle_promo_states as states
import screen_motion as motion

expect = suite.expect
PAGE = suite.HOST + "/kd-hud/v.html"
VENUE = {"name": "Fictional <North>", "blurb": "Sample", "where": "By the door", "price_pence": 1500, "pay_url": "https://pay.invalid/x",
         "session_min": 15, "slot_min": 20}
TODAY, LATER = [{"day": day, "start": "10:00", "end": "14:00", "taken": taken} for day, taken in (("2026-12-09", ["12:20"]), ("2027-01-07", []))]
LIST = {"found": True, "today": "2026-12-09", "now": "12:00:00", "venue": VENUE, "days": [TODAY, LATER], "upcoming": [TODAY, LATER],
        "day": {**TODAY, "waiting": 1, "chair_busy": True, "chair_free_in_sec": 300}}
TIME = "#slots [data-t='13:20']"
MIDDLE = "el => { const r = el.getBoundingClientRect(); return [r.left, r.top + r.height / 2]; }"
# Three people already wait on the iPad, so its board is full and only the list has room for a fourth.
QUEUE = "fixture.slots = ['13:00', '13:20', '13:40'].map((t, i) => ({ id: 'q' + i, day_id: 'north-day', slot_time: t, status: 'waiting', initials: 'Q' + i }));"


class BookingPage(motion.Moves):
    size = {"width": 390, "height": 700}

    def setUp(self):
        super().setUp()
        self.sent, self.list, self.answer, self.sign_up = [], json.loads(json.dumps(LIST)), {"ok": True}, 200

    def serve(self, route):
        what = route.request.url.rsplit("/", 1)[-1]
        if ".supabase.co/" not in route.request.url:
            return super().serve(route)
        body = route.request.post_data_json
        if what == "sess_public":
            return route.fulfill(json=self.list)
        self.sent.append((what, body))
        if what == "sess_public_join":
            return route.fulfill(json={"day": body["p_day"], "time": body["p_time"], **self.answer})
        route.fulfill(status=self.sign_up, json={"ok": self.sign_up == 200}, headers={"access-control-allow-origin": "*"})

    def open(self, **options):
        super().open(PAGE + "?v=north", "#slots button", **options)
        self.assert_all_clear()

    def ask(self, initials="zz", email=None):
        self.page.click(TIME)
        self.page.fill("#ini", initials)
        if email is not None:
            self.page.check("#mail-on")
            self.page.fill("#mail", email)

    def press_from(self, start, tap, lands):
        """Press something, and check that the time sets off from where it was."""
        here = self.page.locator(start).evaluate(MIDDLE)
        self.press(tap)
        self.page.locator(lands).wait_for(state="attached")
        expect(self.page.locator(lands)).to_have_text("13:20")
        self.freeze(0)
        for was, now in zip(here, self.page.locator(lands).evaluate(MIDDLE)):
            self.assertAlmostEqual(was, now, delta=1.5, msg=tap)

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


if __name__ == "__main__":
    unittest.main()
