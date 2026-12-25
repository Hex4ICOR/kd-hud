import unittest
import idle_promo as suite

expect = suite.expect
FIXTURE = """
(() => {
  const fake = window.fixture || {
    signedIn: true,
    failBaseReads: 0,
    venues: [
      {id: 'one', name: 'Fictional North', slug: 'north', active: true, session_min: 15, slot_min: 20,
       form_url: 'https://private.invalid/kd/screen?site=never-share', pay_url: 'https://private.invalid/pay'},
      {id: 'two', name: 'Fictional South', slug: 'south', active: true, session_min: 20, slot_min: 20},
    ],
    days: [
      {id: 'north-day', venue_id: 'one', day: '2026-12-09', start_time: '13:00', end_time: '15:00'},
      {id: 'south-day', venue_id: 'two', day: '2026-12-09', start_time: '13:00', end_time: '15:00'},
    ],
    slots: [],
  };
  window.fixture = fake;
  window.supabase = {
    createClient: () => ({
      auth: {getSession: async () => ({data: {session: fake.signedIn ? {user: {email: 'private@invalid'}} : null}})},
      from(table) {
        let dayId;
        const q = {select: () => q, single: () => q, update: row => { fake.sent = row; return q; }, gte: () => q, neq: () => q, order: () => q,
          eq: (_, value) => { dayId = value; return q; },
          then(resolve) {
            const rows = table === 'sess_venues' ? fake.venues : table === 'sess_days' ? fake.days
              : fake.slots.filter(s => s.day_id === dayId);
            const fail = table === 'sess_venues' && fake.failBaseReads > 0;
            if (fail) fake.failBaseReads--;
            resolve({data: structuredClone(rows), error: fail ? new Error('Failed to fetch') : null});
          },
        };
        return q;
      },
    }),
  };
})();
"""

class ConfirmedBoard(suite.PromoBrowser):
    origin = "https://operator.invalid"

    def serve(self, route):
        if route.request.url == self.origin + "/kd-hud/vendor/supabase.js":
            return route.fulfill(body=FIXTURE, content_type="application/javascript")
        return super().serve(route)

    def open_board(self, setup=""):
        if setup:
            self.page.add_init_script(FIXTURE + setup)
        self.page.goto(self.origin + "/kd-hud/app.html")
        self.show = self.page.get_by_role("button", name="Show promo")
        self.poster = self.page.get_by_role("dialog", name="Seated acupressure")

    def assert_generic_offer(self):
        expect(self.poster).to_be_visible()
        expect(self.poster.locator("a, canvas, #promo-booking, #promo-code")).to_have_count(0)
        self.assertNotRegex(self.poster.inner_text().lower(), r"book|available|scan")
        expect(self.poster.locator("#promo-details")).to_have_text("Fully clothed. No oils.")

    def test_venue_minutes_and_remote_updates(self):
        self.open_board()
        self.show.click()
        self.assert_generic_offer()
        expect(self.poster.locator("#promo-minutes")).to_have_text("15 minutes")
        self.assertNotIn("private", self.poster.inner_html())
        self.page.evaluate("fixture.days[0].open = false")
        self.page.clock.run_for(6_000)
        expect(self.poster).to_be_visible()
        self.assert_generic_offer()
        self.page.evaluate("fixture.days.shift()")
        self.page.clock.run_for(6_000)
        expect(self.poster).not_to_be_visible()
        self.show.click()
        self.assert_generic_offer()
        expect(self.poster.locator("#promo-minutes")).to_have_text("20 minutes")
        self.page.evaluate("""fixture.slots.push({ id: 'synthetic', day_id: 'south-day', slot_time: '13:00',
            status: 'now', initials: 'ZZ', started_at: '2026-12-09T11:00:00Z' })""")
        self.page.clock.run_for(6_000)
        expect(self.poster).not_to_be_visible()
        expect(self.page.locator("#session .over")).to_be_visible()
        expect(self.show).not_to_be_visible()

    def test_welcome_shows_only_for_the_venue_this_ipad_has_a_title_for(self):
        self.open_board("localStorage.setItem('kd-sess-welcome:one', JSON.stringify('Wellness day reset'));"
                        "fixture.venues[0].where_text = 'Break room';")
        self.show.click()
        expect(self.poster).to_be_visible()
        expect(self.poster).to_have_attribute("data-screen", "1")
        expect(self.poster.get_by_text("Welcome, Fictional North")).to_be_visible()
        expect(self.poster.get_by_text("Today, 13:00 to 15:00. Break room", exact=True)).to_be_visible()
        self.assertNotIn("private", self.poster.inner_html())
        self.page.evaluate("fixture.venues[0].name = 'Fictional North East'")
        self.page.clock.run_for(6_000)
        expect(self.poster.get_by_text("Welcome, Fictional North East")).to_be_visible()
        expect(self.poster).to_have_attribute("data-screen", "1")
        self.page.evaluate("fixture.days.shift()")
        self.page.clock.run_for(6_000)
        expect(self.poster).not_to_be_visible()
        self.show.click()
        self.assert_generic_offer()
        self.assertIsNone(self.poster.get_attribute("data-screen"))
        expect(self.poster.locator("#promo-welcome")).not_to_be_visible()

    def test_no_day_generic_and_editing_protected(self):
        self.open_board("fixture.days = [];")
        expect(self.page.locator("#noday")).to_be_visible()
        self.page.clock.run_for(61_000)
        expect(self.poster).to_be_visible()
        self.assert_generic_offer()
        expect(self.poster.locator("#promo-minutes")).not_to_be_visible()
        self.page.keyboard.press("Escape")
        requested_start = self.page.locator("#nd-start")
        requested_start.fill("13:35")
        self.page.clock.run_for(61_000)
        expect(self.poster).not_to_be_visible()
        self.show.click()
        expect(self.poster).to_be_visible()
        self.assert_generic_offer()
        self.poster.get_by_role("button", name="Back to board").click()
        expect(requested_start).to_have_value("13:35")

    def test_each_venue_sees_only_its_own_logo(self):
        art, seen = self.page.locator("#promo-climber"), []
        self.page.on("request", lambda req: seen.append(req.url.rsplit("/", 1)[1]))
        own = {"Spaces, West George Street": "climb-spaces-", "The Social Hub Glasgow": "climb-jim-",
               "Clockwise Glasgow": "climber-traverse", "Shared workspaces": "climber-traverse"}
        for name, start in own.items():
            for day in ("2026-12-09", "2026-12-11"):  # today, then only the next session
                with self.subTest(name=name, day=day):
                    seen.clear()
                    self.open_board(f"""fixture.venues[0].name = {name!r}; fixture.venues[1].name = 'TCA';
                        fixture.days = [['one', '{day}'], ['two', '2026-12-15']].map(([venue_id, day]) =>
                            ({{id: day, venue_id, day, start_time: '13:00', end_time: '15:00'}}));""")
                    self.show.click()
                    self.page.wait_for_function("document.querySelector('#promo-climber')?.contentDocument?.documentElement?.localName === 'svg'", polling=50)
                    for _ in range(5):
                        self.assertTrue(art.get_attribute("data").startswith("promo/" + start))
                        if start != "climber-traverse":
                            self.page.wait_for_function("document.querySelector('.promo-next')?.contentDocument?.documentElement?.localName === 'svg'", polling=50)
                            art.evaluate("o => o.contentDocument.documentElement.setCurrentTime(80)")
                            self.page.clock.run_for(200)
                    self.assertTrue(all(f.startswith(start) for f in seen if f.startswith("climb")), seen)
                    expect(self.page.locator("#promo-mark")).to_be_visible(visible=start != "climber-traverse")

    def test_fully_booked_and_ended_days_keep_the_generic_poster(self):
        self.open_board()
        self.show.click()
        self.assert_generic_offer()
        self.page.evaluate("""fixture.slots = ['13:00', '13:20', '13:40', '14:00', '14:20', '14:40']
            .map((time, i) => ({id: String(i), day_id: 'north-day', slot_time: time, status: 'waiting'}))""")
        self.page.clock.run_for(6_000)
        self.assert_generic_offer()
        self.page.evaluate("fixture.slots = []")
        self.page.clock.run_for(6_000)
        self.assert_generic_offer()
        self.page.evaluate("Object.assign(fixture.days[0], {start_time: '11:46', end_time: '12:01'})")
        self.page.clock.run_for(60_000)
        expect(self.poster).to_be_visible()
        self.assert_generic_offer()

    def test_offline_closes_and_reconnect_restarts_idle_timer(self):
        self.open_board()
        self.show.click()
        expect(self.poster).to_be_visible()
        self.context.set_offline(True)
        expect(self.poster).not_to_be_visible()
        self.page.clock.run_for(65_000)
        expect(self.show).not_to_be_visible()
        self.context.set_offline(False)
        expect(self.show).to_be_visible()
        expect(self.poster).not_to_be_visible()

    def test_signed_out_board_cannot_open_promo(self):
        self.open_board("fixture.signedIn = false;")
        expect(self.page.locator("#login")).to_be_visible()
        self.page.clock.run_for(65_000)
        expect(self.show).not_to_be_visible()
        expect(self.poster).not_to_be_visible()

    def test_refresh_recovers_from_transient_failure(self):
        self.open_board("fixture.failBaseReads = 1;")
        expect(self.show).not_to_be_visible()
        self.page.clock.run_for(6_000)
        self.show.click()
        expect(self.poster).to_be_visible()

if __name__ == "__main__":
    unittest.main()
