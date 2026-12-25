"""Exercise what an old saved icon opens: date and time fields that fit, the version, and a newer one that loads itself."""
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


class FirstScreen(suite.PromoBrowser):
    online = FIRST

    @classmethod
    def setUpClass(cls):
        os.environ["TZ"] = "America/New_York"                    # the app speaks Glasgow time, whatever the device thinks
        super().setUpClass()

    def serve(self, route):
        if route.request.url.split("?")[0] != suite.BOARD:
            return super().serve(route)
        dated = {"last-modified": self.online} if self.online else {}
        route.fulfill(body=(suite.ROOT / "app.html").read_bytes(), content_type="text/html", headers=dated)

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
