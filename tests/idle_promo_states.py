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
        const q = {select: () => q, gte: () => q, neq: () => q, order: () => q,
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

    def test_early_booking_then_remote_updates(self):
        self.open_board()
        self.show.click()
        expect(self.poster.get_by_text("Fictional North")).to_be_visible()
        expect(self.poster.locator("#promo-details")).to_have_text("15 minutes. Fully clothed. No oils.")
        self.assertNotIn("private", self.poster.inner_html())
        canonical = self.page.evaluate("""url => {
            const qr = qrcode(0, 'M'); qr.addData(url); qr.make();
            const svg = qr.createSvgTag({cellSize: 1, margin: 4, scalable: true});
            return new DOMParser().parseFromString(svg, 'image/svg+xml').querySelector('path').getAttribute('d');
        }""", suite.HOST + "/kd-hud/v.html?v=north")
        expect(self.poster.locator("#promo-code path")).to_have_attribute("d", canonical)
        self.page.evaluate("fixture.days[0].open = false")
        self.page.clock.run_for(6_000)
        expect(self.poster).to_be_visible()
        expect(self.poster.locator("#promo-booking")).not_to_be_visible()
        self.page.evaluate("fixture.days.shift()")
        self.page.clock.run_for(6_000)
        expect(self.poster).not_to_be_visible()
        self.show.click()
        expect(self.poster.get_by_text("Fictional South")).to_be_visible()
        expect(self.poster.locator("#promo-details")).to_have_text("20 minutes. Fully clothed. No oils.")
        self.page.evaluate("""fixture.slots.push({ id: 'synthetic', day_id: 'south-day', slot_time: '13:00',
            status: 'now', initials: 'ZZ', started_at: '2026-12-09T11:00:00Z' })""")
        self.page.clock.run_for(6_000)
        expect(self.poster).not_to_be_visible()
        expect(self.page.locator("#session .over")).to_be_visible()
        expect(self.show).not_to_be_visible()

    def test_no_day_generic_and_editing_protected(self):
        self.open_board("fixture.days = [];")
        expect(self.page.locator("#noday")).to_be_visible()
        self.page.clock.run_for(61_000)
        expect(self.poster).to_be_visible()
        expect(self.poster.locator("#promo-booking")).not_to_be_visible()
        expect(self.poster.locator("#promo-details")).to_have_text("Fully clothed. No oils.")
        self.page.keyboard.press("Escape")
        requested_start = self.page.locator("#nd-start")
        requested_start.fill("13:35")
        self.page.clock.run_for(61_000)
        expect(self.poster).not_to_be_visible()
        self.show.click()
        expect(self.poster).to_be_visible()
        expect(self.poster.locator("#promo-booking")).not_to_be_visible()
        self.poster.get_by_role("button", name="Back to board").click()
        expect(requested_start).to_have_value("13:35")

    def test_fully_booked_and_ended_days_keep_the_generic_poster(self):
        self.open_board()
        self.show.click()
        code = self.poster.locator("#promo-booking")
        expect(code).to_be_visible()
        self.page.evaluate("""fixture.slots = ['13:00', '13:20', '13:40', '14:00', '14:20', '14:40']
            .map((time, i) => ({id: String(i), day_id: 'north-day', slot_time: time, status: 'waiting'}))""")
        self.page.clock.run_for(6_000)
        expect(code).not_to_be_visible()
        self.page.evaluate("fixture.slots = []")
        self.page.clock.run_for(6_000)
        expect(code).to_be_visible()
        self.page.evaluate("Object.assign(fixture.days[0], {start_time: '11:46', end_time: '12:01'})")
        self.page.clock.run_for(60_000)
        expect(self.poster).to_be_visible()
        expect(code).not_to_be_visible()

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
