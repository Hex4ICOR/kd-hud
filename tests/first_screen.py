"""Exercise what an old saved icon opens: date and time fields that fit, screens that fit a phone, the version, and a newer one that loads itself."""
import os
import re
import unittest

import idle_promo as suite

expect = suite.expect
FIRST, NEWER = "Thu, 24 Dec 2026 23:15:38 GMT", "Fri, 25 Dec 2026 09:05:00 GMT"
# What an iPad or iPhone does to a date or time field that keeps its own look: the edges come on top of the full width.
AS_AN_IPAD = """() => document.querySelectorAll('input[type=date], input[type=time]').forEach(field => {
  if (getComputedStyle(field).appearance !== 'none') Object.assign(field.style, {boxSizing: 'content-box', minWidth: '110px'}); })"""
OUTSIDE = """() => [...document.querySelectorAll('label > input, label > select')].filter(field => field.offsetWidth).filter(field => {
  const own = field.getBoundingClientRect(), box = field.parentElement.getBoundingClientRect();
  return own.left < box.left - .5 || own.right > box.right + .5; }).map(field => field.id || field.name)"""

# What looks loose on the screen you see: past the edge of the phone, more than its bubble holds, words that run into each other, or a button on two lines.
# Only the button that names a venue may need a second line.
LOOSE = """() => { const seen = [...document.querySelectorAll('dialog[open], .layer.show')].pop() || document.body, bad = [];
  const words = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
  for (const e of seen.querySelectorAll('*')) { const r = e.getBoundingClientRect(), say = what => bad.push(what + ': ' + (e.id || e.innerText.trim().slice(0, 30)));
    if (!r.width || !e.checkVisibility()) continue;
    if (r.left < -.5 || r.right > innerWidth + .5) say('off the screen');
    if (e.matches('.card, .timer, .s-next, .s-who, .row, .line, footer, button') && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)) say('runs over');
    if (e.matches('.card > *, .row > *, .s-who > *, .s-next > *, .line > *')) { const own = words(e);
      if ([...e.parentElement.children].some(x => { const w = words(x); return x !== e && w.left >= own.left && w.left < own.right - .5 && w.top < own.bottom - 6 && w.bottom > own.top + 6; })) say('runs into the next'); }
    if (e.matches('button') && !e.querySelector('small') && !/^Save Spaces/.test(e.innerText) && words(e).height > 1.9 * parseFloat(getComputedStyle(e).fontSize)) say('needs two lines'); }
  return bad; }"""
LINES = "([s, side]) => new Set([...document.querySelectorAll(s)].filter(e => e.offsetWidth).map(e => Math.round(e.getBoundingClientRect()[side]))).size"


class FirstScreen(suite.PromoBrowser):
    online, wide = FIRST, {}

    @classmethod
    def setUpClass(cls):
        os.environ["TZ"] = "America/New_York"                    # the app speaks Glasgow time, whatever the device thinks
        super().setUpClass()

    def serve(self, route):
        if route.request.url.split("?")[0] != suite.BOARD:
            return super().serve(route)
        dated, page = {"last-modified": self.online} if self.online else {}, (suite.ROOT / "app.html").read_text()
        for short, wide in self.wide.items():
            self.assertIn(short, page)
            page = page.replace(short, wide)
        route.fulfill(body=page, content_type="text/html; charset=utf-8", headers=dated)

    def press(self, selector):
        self.page.evaluate("s => document.querySelector(s).click()", selector)

    def open(self):
        """The sample board without its day: what the app opens on when no session is set for today."""
        self.page.goto(suite.BOARD + "?demo=1")
        expect(self.page.locator("#session")).to_be_visible()
        self.press("#b-setup")
        self.press("[data-del]")
        self.press("[data-del]")
        expect(self.page.locator("[data-del]")).to_have_count(0)
        self.press("#setup-close")
        self.page.clock.run_for(1_100)
        expect(self.page.locator("#nd-start")).to_have_value("12:00")

    def come_back(self):
        """The app returns from the background. Says whether it loaded itself again."""
        self.page.evaluate("window.sameAsBefore = true")
        with self.page.expect_response(lambda answer: answer.request.method == "HEAD"):
            self.page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        self.page.wait_for_timeout(300)
        self.page.wait_for_load_state()
        return not self.page.evaluate("window.sameAsBefore")

    def test_date_and_time_fields_stay_in_their_box(self):
        self.open()
        for width in (320, 390, 768, 1024, 1366):
            self.page.set_viewport_size({"width": width, "height": 844})
            for screen in ("#noday", "#setup"):
                with self.subTest(screen, width=width):
                    if screen == "#setup":
                        self.press("#b-setup")
                        expect(self.page.locator("#off-form")).to_be_attached()
                    self.page.evaluate(AS_AN_IPAD)
                    self.assertEqual(self.page.evaluate(OUTSIDE), [])
                    if screen == "#setup":
                        self.press("#setup-close")

    def test_every_screen_is_tidy_on_a_phone(self):
        self.wide = {"name: 'Demo venue'": "name: 'Spaces, West George Street'", "'CD'": "'MWM'", "'EF'": "'WMW'", "'GH'": "'MMW'"}
        self.page.emulate_media(reduced_motion="reduce")
        self.page.goto(suite.BOARD + "?demo=1")
        expect(self.page.locator("#session")).to_be_visible()

        def look(screen, *steps):
            for step in steps:
                self.press(step)
            for size in ((320, 553), (320, 693), (375, 667), (430, 932), (599, 800)):
                self.page.set_viewport_size(dict(zip(("width", "height"), size)))
                with self.subTest(screen=screen, size=size):
                    self.assertEqual(self.page.evaluate(LOOSE), [])
                    self.assertEqual(self.page.evaluate(LINES, [".foot-left button", "left"]), 2)
                    if screen == "in the chair":
                        self.assertEqual(self.page.evaluate(LINES, ["#session button", "top"]), 1)
                    if screen == "board":
                        self.assertEqual(self.page.evaluate(LINES, ["#w-next, #w-then", "left"]), 1)
                    if screen in ("pay", "pick a time"):                    # a step too tall for the phone still starts with its first line
                        first, area = self.page.evaluate("['#k-mid > *', '#k-mid'].map(s => document.querySelector(s).getBoundingClientRect().top)")
                        self.assertGreaterEqual(first, area - 1)

        def hold(button):
            self.page.evaluate("s => document.querySelector(s).dispatchEvent(new PointerEvent('pointerdown', {bubbles: true}))", button)
            self.page.clock.run_for(1_300)

        look("in the chair")
        look("list during a session", "#b-list")
        self.press("#list-close")
        look("board", "#b-finish")
        look("person", "#c-then")
        self.page.locator("#dlg-actions button", has_text="Show pay code").click()
        look("pay")
        hold("#k-later")
        hold("#k-hold")
        look("list", "#b-list")
        look("add", "#list-rows .row.free:not(.past)")
        look("pick a time", "#add-no", "#list-close", "#b-signin")
        look("initials", "#k-mid [data-t]")
        hold("#k-hold")
        self.press("#b-setup")
        self.page.locator("#setup details").evaluate_all("all => all.forEach(venue => { venue.open = true; })")
        look("set-up")
        look("no session today", "[data-del]", "[data-del]", "#setup-close")

    def test_the_version_is_the_date_of_the_release(self):
        self.open()
        for place in ("#nd-version", "#setup-body .version"):
            expect(self.page.locator(place)).to_have_text(re.compile("^Version of 24 December( at|,) 23:15$"))

    def test_a_newer_version_loads_itself_when_the_app_comes_back(self):
        self.open()
        self.assertFalse(self.come_back())                       # nothing new
        self.online = NEWER
        self.assertTrue(self.come_back())
        expect(self.page.locator("#nd-version")).to_contain_text("25 December")
        self.press("#b-finish")
        for self.online in (NEWER, FIRST, None):                 # the same one, an older copy, and no date at all
            self.assertFalse(self.come_back(), self.online)

    def test_nothing_under_way_is_ever_cut_off(self):
        self.page.goto(suite.BOARD + "?demo=1")
        expect(self.page.locator("#session")).to_be_visible()
        self.online = NEWER
        self.assertFalse(self.come_back(), "someone is in the chair")
        self.press("#b-finish")
        for name, start, stop in (("set-up", "#b-setup", "#setup-close"), ("client sign-in", "#b-signin", None)):
            self.press(start)
            self.assertFalse(self.come_back(), name)
            if stop:
                self.press(stop)
        self.online = FIRST
        self.open()
        self.page.locator("#nd-end").fill("17:00")
        self.online = NEWER
        self.assertFalse(self.come_back(), "times typed on the first screen")
        expect(self.page.locator("#nd-end")).to_have_value("17:00")


if __name__ == "__main__":
    unittest.main()
