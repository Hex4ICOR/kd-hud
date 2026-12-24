"""Exercise the Sessions screen changes: the change is real first, the move comes after, nothing is left behind."""
import re
import unittest

import idle_promo as suite

expect = suite.expect
BOARD = suite.BOARD + "?demo=1"
FORM = "https://forms.invalid/kd/screen"
MOVES = "document.getAnimations({subtree: true}).filter(a => a.effect.getComputedTiming().iterations < Infinity)"
LEFT = "document.querySelectorAll('.kd-ghost, .leaving, .moving, [inert]').length"
FREE = "#list-rows .row.free:not(.past)"
TOUR = ("#b-finish", "#c-next", "#dlg-actions .b-primary", "#b-undo", "#b-list", FREE, "#add-no", "#list-close", "#b-setup",
        "#setup-close", "#b-signin", "#k-mid [data-t]", "#k-back")


class Moves(suite.PromoBrowser):
    """Opens a page, plays its moves to a chosen moment, and checks that nothing is left behind."""
    blocked = ""
    size = {"width": 1024, "height": 768}

    def serve(self, route):
        route.abort() if self.blocked and self.blocked in route.request.url else super().serve(route)

    def open(self, address, ready, **options):
        if options:
            self.context.close()
            self.context = self.browser.new_context(**options)
            self.addCleanup(self.context.close)
            self.context.route("**/*", self.serve)
            self.page = self.context.new_page()
            self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        self.page.set_viewport_size(self.size)
        self.page.goto(address)
        expect(self.page.locator(ready).first).to_be_visible()

    def press(self, selector):
        self.page.evaluate("s => document.querySelector(s).click()", selector)

    def freeze(self, at):
        """Stop every move at the same moment, so a check does not race it."""
        return self.page.evaluate(f"at => {MOVES}.map(a => {{ a.pause(); a.currentTime = at; }}).length", at)

    def assert_all_clear(self):
        self.page.evaluate(f"() => {MOVES}.forEach(a => a.play())")
        self.page.wait_for_function(f"() => !{MOVES}.some(a => a.playState === 'running')")
        self.assertEqual(self.page.evaluate(LEFT), 0)


class ScreenMotion(Moves):
    def serve(self, route):
        url = route.request.url
        if url.startswith(FORM):
            self.forms.append(url)
            return route.fulfill(body="<h1>Practice form</h1>", content_type="text/html")
        if url == BOARD:
            page = (suite.ROOT / "app.html").read_text()
            self.assertEqual(page.count("form_url: null, session_min: 15"), 1)
            return route.fulfill(body=page.replace("form_url: null", f"form_url: '{FORM}'", 1), content_type="text/html")
        return super().serve(route)

    def open(self, **options):
        self.forms = []
        super().open(BOARD, "#session", **options)

    def test_the_change_is_real_before_anything_moves(self):
        self.open()
        seen = self.page.evaluate("""() => {
          const at = el => { const r = el.getBoundingClientRect(); return [r.left, r.top + r.height / 2]; };
          const from = at(document.querySelector('#s-next b')), who = document.querySelector('#s-next b').textContent;
          document.getElementById('b-finish').click();
          const ghosts = [...document.querySelectorAll('.kd-ghost')], next = document.getElementById('w-next');
          document.getAnimations().forEach(a => { a.pause(); a.currentTime = 0; });
          return {board: !document.body.classList.contains('in-session'), same: next.textContent === who, from, to: at(next),
            ghosts: ghosts.length, safe: ghosts.every(g => g.inert && g.getAttribute('aria-hidden') === 'true' && !g.id && !g.querySelector('[id]'))};
        }""")
        self.assertTrue(seen["board"] and seen["same"] and seen["safe"], seen)
        self.assertGreater(seen["ghosts"], 0)
        for was, now in zip(seen["from"], seen["to"]):
            self.assertAlmostEqual(was, now, delta=1.5)      # the initials set off from where they were
        self.freeze(120)
        self.page.locator("#c-next").click()                   # a real tap in mid-move lands on the real card
        expect(self.page.locator("#dlg")).to_be_visible()
        self.assert_all_clear()

    def test_quick_taps_leave_nothing_behind(self):
        self.open()
        for wait in (0, 90):
            for selector in TOUR:
                self.press(selector)
                self.page.wait_for_timeout(wait)
            self.page.evaluate("document.getElementById('k-hold').dispatchEvent(new PointerEvent('pointerdown', {bubbles: true}))")
            self.page.clock.run_for(1300)
            self.press("#c-next")
            self.press("#dlg-actions .b-primary")
        self.assert_all_clear()
        self.assertEqual(self.page.evaluate("document.querySelectorAll('.card[style], .layer[style], main[style]').length"), 0)

    def test_reduce_motion_changes_screens_at_once(self):
        self.open(reduced_motion="reduce")
        for selector in TOUR:
            self.press(selector)
            self.assertEqual(self.page.evaluate("[document.getAnimations({subtree: true}).length, " + LEFT + "]"), [0, 0], selector)

    def test_the_app_works_without_the_motion_files(self):
        for self.blocked in ("motion/", "screens.css", "stage.js", "screens.js"):
            with self.subTest(self.blocked):
                self.open()
                for selector in TOUR:
                    self.press(selector)
                    self.assertEqual(self.page.evaluate("document.querySelectorAll('.kd-ghost, .leaving').length"), 0, selector)
                expect(self.page.locator("#k-mid .k-slots")).to_be_visible()

    def test_a_list_tap_survives_the_one_second_refresh(self):
        self.open()
        self.press("#b-list")
        self.assert_all_clear()
        box = self.page.locator(FREE).first.bounding_box()
        self.page.mouse.move(box["x"] + 80, box["y"] + 10)
        self.page.mouse.down()
        self.page.clock.run_for(2100)
        self.page.mouse.up()
        expect(self.page.locator("#add")).to_be_visible()

    def test_the_form_loads_once_and_goes_at_once(self):
        self.open()
        self.press("#b-signin")
        self.press("#k-mid [data-t]")
        self.page.locator("#k-ini").fill("ZZ")
        self.press("#k-go")
        expect(self.page.frame_locator("#form-slot iframe").locator("h1")).to_have_text("Practice form")
        expect(self.page.locator("#form-slot")).not_to_have_class(re.compile("waiting"))
        gone = self.page.evaluate("""() => { document.getElementById('fail-back').click();
          return [document.querySelectorAll('iframe').length, document.getElementById('form-view').classList.contains('show')]; }""")
        self.assertEqual(gone, [0, False])
        self.assert_all_clear()
        self.assertEqual(len(self.forms), 1)

    def test_the_hold_bar_is_as_long_as_the_hold(self):
        self.open()
        self.press("#b-cover")
        cover = self.page.locator("#cover")
        self.page.mouse.move(300, 300)
        self.page.mouse.down()
        self.assertEqual(cover.evaluate("c => getComputedStyle(c.lastElementChild, '::after').transitionDuration"), "1.2s")
        self.page.clock.run_for(1050)
        expect(cover).to_have_class(re.compile(r"\bshow\b"))
        self.page.clock.run_for(200)
        expect(cover).not_to_have_class(re.compile(r"\bshow\b"))
        self.assert_all_clear()


if __name__ == "__main__":
    unittest.main()
