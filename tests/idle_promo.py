"""Exercise the Sessions promo against local fixtures using Python Playwright."""
import mimetypes
import os
from pathlib import Path
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://hex4icor.github.io"
BOARD = HOST + "/kd-hud/app.html"
NOON = "2026-12-09T12:00:00Z"


class PromoBrowser(unittest.TestCase):
    origin = HOST

    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        engine = getattr(cls.playwright, os.getenv("PROMO_BROWSER", "chromium"))
        executable = os.getenv("PROMO_BROWSER_EXECUTABLE")
        cls.browser = engine.launch(**({"executable_path": executable} if executable else {}))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.context = self.browser.new_context(viewport={"width": 1024, "height": 768})
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.page.clock.install(time=NOON)
        self.page_errors = []
        self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(self.page_errors, []))
        self.context.route("**/*", self.serve)

    def serve(self, route):
        url = urlsplit(route.request.url)
        path = ROOT / url.path.removeprefix("/kd-hud/")
        if url.netloc != urlsplit(self.origin).netloc or not path.is_relative_to(ROOT) or not path.is_file():
            return route.abort()
        route.fulfill(body=path.read_bytes(), content_type=mimetypes.guess_type(path)[0])


class IdlePromo(PromoBrowser):
    def test_immediate_ad_pause_and_keyboard_return(self):
        requests = []
        self.page.on("request", lambda request: requests.append(urlsplit(request.url)))
        self.page.goto(BOARD + "?demo=1&promo=1")
        panel = self.page.get_by_role("dialog", name="Seated acupressure")
        expect(panel).to_be_visible()
        expect(panel.locator("a, canvas, #promo-booking, #promo-code")).to_have_count(0)
        expect(panel.get_by_text("Scan to book")).to_have_count(0)
        expect(panel.get_by_role("button", name="Back to board")).to_be_focused()
        art = panel.locator("#promo-climber")
        expect(art).to_have_attribute("data", "promo/climb-spaces-1.svg")
        expect(panel.get_by_role("img", name="KnuckleDown", exact=True)).to_be_visible()
        self.page.wait_for_function("document.querySelector('#promo-climber').contentDocument?.documentElement.localName === 'svg'")
        self.page.keyboard.press("Tab")
        expect(panel.get_by_role("button", name="Pause animation")).to_be_focused()
        self.page.keyboard.press("Space")
        self.assertTrue(art.evaluate("o => o.contentDocument.documentElement.animationsPaused()"))
        panel.get_by_role("button", name="Play animation").click()
        self.assertFalse(art.evaluate("o => o.contentDocument.documentElement.animationsPaused()"))
        self.page.keyboard.press("Escape")
        expect(panel).not_to_be_visible()
        show = self.page.get_by_role("button", name="Show promo")
        expect(show).to_be_focused()
        self.page.keyboard.press("Enter")
        expect(panel).to_be_visible()
        self.page.keyboard.press("KeyA")
        expect(panel).not_to_be_visible()
        expect(show).to_be_focused()
        expect(self.page.locator("dialog#dlg")).not_to_be_visible()
        self.assertTrue(all(req.netloc == urlsplit(HOST).netloc for req in requests))
        self.assertFalse(any(req.path.endswith("/v.html") or "/rpc/" in req.path for req in requests))

    CLOCK = "document.querySelector('%s')?.contentDocument?.documentElement"
    ORDER = [f"promo/climb-{logo}-{route}.svg" for route in (1, 2, 3, 4) for logo in ("spaces", "jim")]

    def ready(self, selector):
        self.page.wait_for_function(self.CLOCK % selector + "?.localName === 'svg'", polling=50)

    def test_all_eight_climbs_load_and_follow_on(self):
        self.page.goto(BOARD + "?demo=1&promo=1")
        art = self.page.locator("#promo-climber")
        for name in self.ORDER + self.ORDER[:1]:
            expect(art).to_have_attribute("data", name)
            self.ready("#promo-climber")
            self.assertGreater(art.evaluate("o => o.contentDocument.querySelectorAll('path').length"), 5)
            self.assertFalse(art.evaluate("o => o.contentDocument.documentElement.animationsPaused()"))
            self.ready(".promo-next")
            self.assertTrue(self.page.evaluate(self.CLOCK % ".promo-next" + ".animationsPaused()"))
            art.evaluate("o => o.contentDocument.documentElement.setCurrentTime(80)")
            self.page.clock.run_for(200)
        expect(self.page.locator("#promo-art object")).to_have_count(2)

    def test_each_opening_starts_with_the_next_climb(self):
        self.page.goto(BOARD + "?demo=1&promo=1")
        art = self.page.locator("#promo-climber")
        expect(art).to_have_attribute("data", self.ORDER[0])
        self.page.keyboard.press("Escape")
        self.page.get_by_role("button", name="Show promo").click()
        expect(art).to_have_attribute("data", self.ORDER[1])
        self.page.reload()
        expect(art).to_have_attribute("data", self.ORDER[2])

    def test_paused_climb_stays_and_a_missing_one_is_passed_over(self):
        self.context.route("**/climb-jim-1.svg", lambda route: route.fulfill(status=404, body=""))
        self.page.goto(BOARD + "?demo=1&promo=1")
        art = self.page.locator("#promo-climber")
        self.ready("#promo-climber")
        self.ready(".promo-next")
        expect(self.page.locator(".promo-next")).to_have_attribute("data", self.ORDER[2])
        self.page.get_by_role("button", name="Pause animation").click()
        art.evaluate("o => o.contentDocument.documentElement.setCurrentTime(80)")
        self.page.clock.run_for(500)
        expect(art).to_have_attribute("data", self.ORDER[0])
        self.page.get_by_role("button", name="Play animation").click()
        self.page.clock.run_for(200)
        expect(art).to_have_attribute("data", self.ORDER[2])

    def test_full_idle_interval_and_no_click_through(self):
        self.page.goto(BOARD + "?demo=1&promo=1")
        self.page.keyboard.press("Escape")
        self.page.clock.run_for(40_000)
        self.page.mouse.move(333, 200)
        self.page.clock.run_for(58_000)
        expect(self.page.locator("#promo")).not_to_be_visible()
        self.page.clock.run_for(3_000)
        expect(self.page.locator("#promo")).to_be_visible()
        self.page.mouse.click(30, 200)
        expect(self.page.locator("#promo")).not_to_be_visible()
        expect(self.page.locator("#kiosk")).not_to_be_visible()
        expect(self.page.locator("dialog#dlg")).not_to_be_visible()

    def test_reduced_motion_and_touch_never_activate_the_board(self):
        self.context.close()
        self.context = self.browser.new_context(
            viewport={"width": 768, "height": 1024}, has_touch=True, reduced_motion="reduce"
        )
        self.addCleanup(self.context.close)
        self.context.route("**/*", self.serve)
        page = self.context.new_page()
        artwork_requests = []
        page.on("request", lambda req: artwork_requests.append(req.url) if "/promo/climb-" in req.url else None)
        page.goto(BOARD + "?demo=1&promo=1")
        poster = page.locator("#promo")
        expect(poster).to_be_visible()
        expect(poster.locator("#promo-still")).to_have_attribute("src", "promo/climb-spaces-still.svg")
        expect(poster.locator("#promo-climber")).to_have_count(0)
        self.assertEqual(artwork_requests, [HOST + "/kd-hud/promo/climb-spaces-still.svg"])
        expect(poster.get_by_role("button", name="Pause animation")).not_to_be_visible()
        page.touchscreen.tap(100, 210)
        expect(poster).not_to_be_visible()
        expect(page.locator("#kiosk")).not_to_be_visible()
        expect(page.locator("dialog#dlg")).not_to_be_visible()

    def test_welcome_screens_turn_pause_and_return(self):
        requests = []
        self.page.on("request", lambda request: requests.append(urlsplit(request.url)))
        self.page.goto(BOARD + "?demo=1&promo=1&welcome=Wellness%20day%20reset")
        panel = self.page.get_by_role("dialog", name="Seated acupressure")
        expect(panel).to_be_visible()
        expect(panel).to_have_attribute("data-screen", "1")
        expect(panel.locator("#promo-welcome section:not([hidden])")).to_have_count(1)
        expect(panel.get_by_text("Welcome, Demo venue")).to_be_visible()
        expect(panel.get_by_text("Wellness day reset", exact=True)).to_be_visible()
        expect(panel.get_by_text("Today, 11:20 to 15:20", exact=True)).to_be_visible()
        expect(panel.get_by_role("heading", name="Seated acupressure")).not_to_be_visible()
        expect(panel.get_by_role("button", name="Back to board")).to_be_focused()
        seen = [panel.inner_text()]
        self.page.clock.run_for(12_000)
        expect(panel).to_have_attribute("data-screen", "2")
        expect(panel.get_by_text("15 minutes in the chair", exact=True)).to_be_visible()
        expect(panel.get_by_text("Wellness day reset", exact=True)).not_to_be_visible()
        # The KnuckleDown mark is drawn dark, so the dark screen turns it light to keep it readable.
        self.assertEqual(panel.locator("#promo-mark").evaluate("el => getComputedStyle(el).filter"), "invert(1)")
        seen.append(panel.inner_text())
        self.page.clock.run_for(12_000)
        expect(panel).to_have_attribute("data-screen", "3")
        expect(panel.get_by_role("listitem")).to_have_count(3)
        expect(panel.get_by_text("Come 5 minutes early")).to_be_visible()
        seen.append(panel.inner_text())
        self.page.clock.run_for(12_000)
        expect(panel).not_to_have_attribute("data-screen", "3")
        self.assertIsNone(panel.get_attribute("data-screen"))
        expect(panel.get_by_role("heading", name="Seated acupressure")).to_be_visible()
        expect(panel.locator("#promo-welcome")).not_to_be_visible()
        self.page.clock.run_for(12_000)
        expect(panel).to_have_attribute("data-screen", "1")
        panel.get_by_role("button", name="Pause animation").click()
        self.page.clock.run_for(40_000)
        expect(panel).to_have_attribute("data-screen", "1")
        panel.get_by_role("button", name="Play animation").click()
        self.page.clock.run_for(12_000)
        expect(panel).to_have_attribute("data-screen", "2")
        # The welcome is words only: no code, no link, and no claim about open times or initials.
        expect(panel.locator("a, canvas, svg, #promo-booking, #promo-code")).to_have_count(0)
        for text in seen:
            self.assertNotRegex(text.lower(), r"book|available|scan")
        self.page.keyboard.press("Escape")
        expect(panel).not_to_be_visible()
        self.page.get_by_role("button", name="Show promo").click()
        expect(panel).to_have_attribute("data-screen", "1")
        self.page.mouse.click(30, 200)
        expect(panel).not_to_be_visible()
        expect(self.page.locator("#kiosk")).not_to_be_visible()
        self.assertTrue(all(req.netloc == urlsplit(HOST).netloc for req in requests))
        self.assertFalse(any("Wellness" in req.query or "/rpc/" in req.path
                             for req in requests if not req.path.endswith("/app.html")))

    def test_climb_waits_behind_a_welcome_screen_and_carries_on(self):
        self.page.goto(BOARD + "?demo=1&promo=1&welcome=Wellness%20day%20reset")
        panel = self.page.get_by_role("dialog", name="Seated acupressure")
        art = self.page.locator("#promo-climber")
        waits = "o => o.contentDocument.documentElement.animationsPaused()"
        expect(panel).to_have_attribute("data-screen", "1")
        self.ready("#promo-climber")
        self.ready(".promo-next")
        self.assertTrue(art.evaluate(waits))
        # A climb that reaches its end behind a welcome screen does not change over unseen.
        art.evaluate("o => o.contentDocument.documentElement.setCurrentTime(80)")
        self.page.clock.run_for(500)
        expect(art).to_have_attribute("data", self.ORDER[0])
        art.evaluate("o => o.contentDocument.documentElement.setCurrentTime(30)")
        self.page.clock.run_for(35_500)
        self.assertIsNone(panel.get_attribute("data-screen"))
        self.assertFalse(art.evaluate(waits))
        # Pause on the poster holds the climb, and Play lets it go again.
        self.page.get_by_role("button", name="Pause animation").click()
        self.assertTrue(art.evaluate(waits))
        self.page.get_by_role("button", name="Play animation").click()
        self.assertFalse(art.evaluate(waits))
        self.page.clock.run_for(12_000)
        expect(panel).to_have_attribute("data-screen", "1")
        self.assertTrue(art.evaluate(waits))
        self.assertGreaterEqual(art.evaluate("o => o.contentDocument.documentElement.getCurrentTime()"), 30)
        expect(art).to_have_attribute("data", self.ORDER[0])

    def test_welcome_stays_on_its_first_screen_with_reduced_motion(self):
        self.context.close()
        self.context = self.browser.new_context(viewport={"width": 1024, "height": 768}, reduced_motion="reduce")
        self.addCleanup(self.context.close)
        self.context.route("**/*", self.serve)
        page = self.context.new_page()
        page.clock.install(time=NOON)
        page.goto(BOARD + "?demo=1&promo=1&welcome=Wellness%20day%20reset")
        poster = page.locator("#promo")
        expect(poster).to_have_attribute("data-screen", "1")
        expect(poster.get_by_role("button", name="Pause animation")).not_to_be_visible()
        page.clock.run_for(40_000)
        expect(poster).to_have_attribute("data-screen", "1")
        expect(poster.get_by_text("Wellness day reset", exact=True)).to_be_visible()

    def test_welcome_title_is_set_in_setup_and_kept_on_this_ipad(self):
        self.page.goto(BOARD + "?demo=1")
        self.page.locator("#b-finish").click()
        self.page.locator("#b-setup").click()
        self.page.get_by_text("Demo venue £15.00").click()
        title = self.page.get_by_label("Welcome title for the idle screens")
        expect(title).to_have_value("")
        title.fill("  Wellness day reset  ")
        self.page.get_by_role("button", name="Save Demo venue").click()
        expect(self.page.get_by_text("Saved.")).to_be_visible()
        self.assertEqual(self.page.evaluate("localStorage.getItem('kd-sess-welcome:v1')"), '"Wellness day reset"')
        self.page.locator("#setup-close").click()
        self.page.get_by_role("button", name="Show promo").click()
        panel = self.page.locator("#promo")
        expect(panel).to_have_attribute("data-screen", "1")
        expect(panel.get_by_text("Wellness day reset", exact=True)).to_be_visible()
        self.page.keyboard.press("Escape")
        self.page.locator("#b-setup").click()
        self.page.get_by_text("Demo venue £15.00").click()
        self.page.get_by_label("Welcome title for the idle screens").fill("")
        self.page.get_by_role("button", name="Save Demo venue").click()
        expect(self.page.get_by_text("Saved.")).to_be_visible()
        self.page.locator("#setup-close").click()
        self.page.get_by_role("button", name="Show promo").click()
        expect(panel).to_be_visible()
        self.assertIsNone(panel.get_attribute("data-screen"))
        expect(panel.locator("#promo-welcome")).not_to_be_visible()

    def test_standard_demo_timer_and_setup_preclude_promo(self):
        self.page.goto(BOARD + "?demo=1")
        expect(self.page.locator("#session")).to_be_visible()
        self.page.clock.run_for(61_000)
        expect(self.page.locator("#promo")).not_to_be_visible()
        expect(self.page.get_by_role("button", name="Show promo")).not_to_be_visible()
        self.page.locator("#b-finish").click()
        expect(self.page.get_by_role("button", name="Show promo")).to_be_visible()
        self.page.locator("#b-setup").click()
        self.page.clock.run_for(61_000)
        expect(self.page.locator("#promo")).not_to_be_visible()


if __name__ == "__main__":
    unittest.main()
