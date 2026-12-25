"""Run against the sibling kmmb-records checkout. All pages, identities and forms are synthetic."""
import json
import mimetypes
import os
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlsplit
import unittest
import uuid

BOARD = Path(__file__).resolve().parents[1]
RECORDS = Path(os.environ.get("KD_RECORDS_SOURCE", BOARD.parent / "kmmb-records"))
sys.path.insert(0, str(RECORDS))
from tests.support import valid_payload
from tests.ui_support import UICase

BOARD_ORIGIN = "https://hex4icor.github.io"
MAC = "https://synthetic-forms.ts.net"


class VenueFlow(UICase):
    viewport = {"width": 390, "height": 844}

    def setUp(self):
        super().setUp()

        def board(route):
            name = urlsplit(route.request.url).path.removeprefix("/kd-hud/")
            if name in ("app.html", "sessions-config.js", "vendor/qrcode.js", "vendor/supabase.js",
                        "promo/traverse-poster.css", "promo/traverse-poster.js", "promo/kd-lockup.svg",
                        "promo/climber-traverse.svg", "promo/climber-traverse-still.svg",
                        *(f"promo/climb-{logo}-{part}.svg" for logo in ("spaces", "jim") for part in (1, 2, 3, 4, "still")), "motion/screens.css", "motion/stage.js", "motion/screens.js",
                        *(f"promo/Montserrat-{w}.woff2" for w in (400, 500, 600, 800))):
                typ = mimetypes.guess_type(name)[0]
                return route.fulfill(body=(BOARD / name).read_bytes(), content_type=typ)
            route.abort()

        def mac(route):
            parts = urlsplit(route.request.url)
            headers = {**route.request.headers, **self.app.auth_headers()}
            headers.pop("host", None)
            path = parts.path + ("?" + parts.query if parts.query else "")
            response = route.fetch(url=self.app.url + path, headers=headers)
            route.fulfill(response=response)

        self.context.route(BOARD_ORIGIN + "/**", board)
        self.context.route(MAC + "/**", mac)
        self.page.clock.set_fixed_time("2026-12-05T12:00:00Z")
        self.page.goto(BOARD_ORIGIN + "/kd-hud/app.html?demo=1")
        self.page.locator("#b-setup").click()

    def test_create_submit_rename_submit(self):
        board = self.page
        add = board.locator("#venue-form")
        add.locator("[name=name]").fill("SYNTHETIC Glasgow")
        add.locator("[name=mac_form]").fill(MAC + "/kd/screen")
        add.get_by_role("button", name="Add venue").click()
        edit = board.locator("form[data-venue]").filter(has=board.locator('input[value="SYNTHETIC Glasgow"]'))
        feedback = edit.get_by_role("status")
        self.assertIn("Venue added.", feedback.inner_text())
        connect = edit.get_by_role("link", name="Connect this venue on the Mac")
        bounds = connect.bounding_box()
        self.assertGreaterEqual(bounds["height"], 44)
        self.assertGreaterEqual(bounds["y"], 0)
        self.assertLessEqual(bounds["y"] + bounds["height"], board.viewport_size["height"])
        address = edit.locator("[name=form_url]").input_value()
        site = parse_qs(urlsplit(address).query)["site"][0]
        self.assertEqual(site, "v-" + edit.get_attribute("data-venue"))
        self.assertEqual(self.app.request("GET", "/kd/screen?site=" + site)[0], 404)
        link = connect.get_attribute("href")
        self.page = self.context.new_page()
        self.page.goto(link)
        self.page.get_by_role("button", name="Connect this venue").click()
        self.page.get_by_role("link", name="Open wellbeing form").click()
        self.assertFalse((self.tv.path / site).exists())
        self.fill_all(name="SYNTHETIC One")
        self.submit()
        self.page.locator("#saved-panel:not([hidden])").wait_for()
        first = self.page.locator("#receipt").inner_text()
        edit.locator("[name=name]").fill("SYNTHETIC Renamed")
        edit.locator("[name=price]").fill("10")
        edit.locator("[name=pay_url]").fill("https://example.invalid/test-payment")
        edit.get_by_role("button", name="Save SYNTHETIC Glasgow").click()
        board.get_by_text("Saved.", exact=True).wait_for()
        renamed = board.locator(f'form[data-venue="{site[2:]}"]')
        self.assertTrue(renamed.get_by_role("link", name="Connect this venue on the Mac").is_visible())
        self.assertEqual(renamed.locator("[name=form_url]").input_value(), address)
        self.page.goto(renamed.get_by_role("link", name="Connect this venue on the Mac").get_attribute("href"))
        self.page.get_by_role("button", name="Update venue name on the Mac").click()
        self.page.get_by_text("Connected. Open the form here or return to Sessions.").wait_for()
        day = board.locator("#day-form")
        day.locator("[name=venue]").select_option(site[2:])
        day.get_by_role("button", name="Add this day").click()
        board.locator(".line").filter(has_text="SYNTHETIC Renamed").get_by_role("button", name="Use now").click()
        board.locator("#setup-close").click()
        board.locator("#c-next").click()
        board.locator("#k-mid [data-t]").first.click()
        board.locator("#k-ini").fill("ST")
        board.locator("#k-go").click()
        frame = board.frame_locator("#form-slot iframe")
        frame.locator("#name").fill("SYNTHETIC Two")
        for choice in frame.locator('input[type="radio"][value="no"]').all():
            choice.check(force=True)
        frame.locator("#health-consent").check(force=True)
        canvas = frame.locator("#sig-canvas")
        canvas.scroll_into_view_if_needed()
        box = canvas.bounding_box()
        x, y = box["x"] + 20, box["y"] + 20
        board.mouse.move(x, y)
        board.mouse.down()
        board.mouse.move(x + 100, y + 24, steps=10)
        board.mouse.up()
        frame.locator("#submit").click()
        frame.locator("#saved-panel:not([hidden])").wait_for()
        second = frame.locator("#receipt").inner_text()
        board.get_by_text("Wellbeing form saved.", exact=True).wait_for()
        board.get_by_role("button", name="Back to Sessions board").click()
        self.assertEqual(board.locator("#form-slot iframe").count(), 0)
        self.assertFalse(board.locator("#kiosk").is_visible())
        board.get_by_role("button", name="List", exact=True).click()
        waiting = board.locator("#list-rows .row").filter(has_text="ST")
        self.assertIn("screened", waiting.inner_text())
        self.assertIn("waiting", waiting.inner_text())
        self.assertIn("not paid", waiting.inner_text())
        self.assertNotEqual(first, second)
        records = self.tv.records()
        self.assertEqual(len(records), 2)
        self.assertEqual({p.parent for p in records}, {self.tv.path / site})
        self.assertEqual({json.loads(p.read_text())["receipt"] for p in records}, {first, second})
        self.assertEqual((self.tv.path / site).stat().st_mode & 0o777, 0o700)
        self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in records + self.tv.snapshots()))

    def test_phone_keeps_venue_fields_and_shows_the_next_step(self):
        board = self.page
        board.set_viewport_size({"width": 390, "height": 500})
        add = board.locator("#venue-form")
        name = add.get_by_role("textbox", name="Name", exact=True)
        mac = add.locator("[name=mac_form]")
        name.fill("The Mended Drum")
        mac.fill("https://example.invalid/kd/screen")
        add.get_by_role("button", name="Add venue").click()
        self.assertIn("private Mac form address", add.get_by_role("alert").inner_text())
        self.assertEqual(name.input_value(), "The Mended Drum")
        self.assertEqual(mac.input_value(), "https://example.invalid/kd/screen")

        mac.fill("")
        add.get_by_role("button", name="Add venue").click()
        edit = board.locator("details[open] form")
        self.assertIn("Set its private Mac form address", edit.get_by_role("status").inner_text())
        self.assertEqual(edit.get_by_role("link", name="Connect this venue on the Mac").count(), 0)
        edit.locator("[name=form_url]").fill(MAC + "/kd/screen")
        edit.locator("[name=slot_min]").fill("5")
        edit.get_by_role("button", name="Save The Mended Drum").click()
        self.assertIn("slot must be at least", edit.get_by_role("alert").inner_text())
        self.assertEqual(edit.get_by_role("status").inner_text(), "")
        self.assertEqual(edit.locator("[name=form_url]").input_value(), MAC + "/kd/screen")
        edit.locator("[name=slot_min]").fill("20")
        edit.get_by_role("button", name="Save The Mended Drum").click()
        self.assertEqual(edit.get_by_role("status").inner_text(), "Saved.")
        link = edit.get_by_role("link", name="Connect this venue on the Mac")
        box = link.bounding_box()
        self.assertGreaterEqual(box["y"], 0)
        self.assertLessEqual(box["y"] + box["height"], 500)
        self.assertGreaterEqual(box["height"], 44)
        edit.locator("[name=name]").fill("Pending name")
        link.click()
        self.assertIn("Save your venue changes", edit.get_by_role("alert").inner_text())
        self.assertEqual(edit.locator("[name=name]").input_value(), "Pending name")

    def test_standalone_save_returns_to_the_same_sessions_board(self):
        page = self.page
        page.locator("#setup-close").click()
        page.locator("#s-next").click()
        page.locator("#dlg .sw").filter(has_text="Paid").click()
        page.get_by_role("button", name="Start 15 min").click()
        self.assertEqual(page.locator("#s-who").inner_text(), "EF")
        page.get_by_role("button", name="Set-up").click()
        add = page.locator("#venue-form")
        add.locator("[name=name]").fill("SYNTHETIC Return")
        add.locator("[name=mac_form]").fill(MAC + "/kd/screen")
        add.get_by_role("button", name="Add venue").click()
        page.get_by_role("link", name="Connect this venue on the Mac").click()
        page.get_by_role("button", name="Connect this venue").click()
        page.get_by_role("link", name="Open wellbeing form").click()
        self.fill_all()
        self.submit()
        page.get_by_role("button", name="Back to Sessions board").click()
        page.wait_for_url(BOARD_ORIGIN + "/kd-hud/app.html?demo=1")
        self.assertFalse(page.locator("#setup").is_visible())
        self.assertTrue(page.get_by_role("button", name="Set-up").is_visible())
        self.assertEqual(page.locator("#s-who").inner_text(), "EF")
        self.assertIn("GH", page.locator("#s-next").inner_text())
        page.get_by_role("button", name="List", exact=True).click()
        self.assertIn("✓ paid", page.locator("#list-rows .row").filter(has_text="EF").inner_text())
        self.assertEqual(len(self.context.pages), 1)
        self.assertEqual(len(self.tv.records()), 1)

    def test_private_rehearsal_venue_link_recovers_the_original_id_after_a_new_tab(self):
        page = self.page
        seed = MAC + "/kd/screen?site=synthetic-site"
        html = (BOARD / "app.html").read_text().replace("form_url: null, session_min: 15",
                "form_url: " + json.dumps(seed) + ", session_min: 15", 1)
        board_url = BOARD_ORIGIN + "/kd-hud/app.html?demo=1"
        self.context.route(board_url, lambda route: route.fulfill(body=html, content_type="text/html"))
        page.goto(board_url)
        key = str(uuid.uuid4())
        address = MAC + "/kd/screen?site=v-" + key
        previous = {"venues": [{"id": "v1", "form_url": seed}, {"id": key, "name": "Rehearsal Hall",
                    "form_url": address, "session_min": 15, "slot_min": 20, "price_pence": 0, "slug": "hall"}]}
        page.evaluate("(cache) => localStorage.setItem('kd-sess-cache', JSON.stringify(cache))", previous)
        reopened = self.context.new_page()
        reopened.goto(board_url + "#venue=" + key)
        edit = reopened.locator("details[open] form")
        self.assertEqual(edit.locator("[name=name]").input_value(), "Rehearsal Hall")
        self.assertEqual(edit.locator("[name=form_url]").input_value(), address)
        edit.locator("[name=name]").fill("Renamed Hall")
        edit.get_by_role("button", name="Save Rehearsal Hall").click()
        edit.get_by_text("Saved.", exact=True).wait_for()
        reopened.reload()
        self.assertEqual(edit.locator("[name=name]").input_value(), "Renamed Hall")
        self.assertEqual(edit.get_attribute("data-venue"), key)

        # The original tab can add another venue without overwriting the rename in the second tab.
        page.get_by_role("button", name="Set-up").click()
        add = page.locator("#venue-form")
        add.locator("[name=name]").fill("Second practice venue")
        add.get_by_role("button", name="Add venue").click()
        second_key = page.locator("details[open] form").get_attribute("data-venue")
        self.assertNotEqual(uuid.UUID(key), uuid.UUID(second_key))
        reopened.reload()
        self.assertEqual(edit.locator("[name=name]").input_value(), "Renamed Hall")
        self.assertEqual(reopened.locator('form[data-venue="' + second_key + '"]').count(), 1)

    def test_bookmarked_form_opens_the_board_without_sending_form_details(self):
        page = self.page
        board_url = BOARD_ORIGIN + "/kd-hud/app.html?demo=1"
        for fragment, label in [("", "Back to Sessions board"), ("#venue-window", "Open Sessions board here")]:
            with self.subTest(fragment=fragment):
                old_count = len(self.tv.records())
                page.goto(MAC + "/kd/screen?site=synthetic-site" + fragment)
                self.fill_all()
                self.submit()
                with page.expect_request(lambda request: request.url == board_url) as navigation:
                    page.get_by_role("button", name=label).click()
                page.wait_for_url(board_url)
                self.assertIsNone(navigation.value.header_value("referer"))
                self.assertEqual(len(self.context.pages), 1)
                self.assertEqual(len(self.tv.records()), old_count + 1)

    def test_registration_is_private_idempotent_and_does_not_create_record_folders(self):
        site = "v-" + str(uuid.uuid4())
        url = "/api/kd/venues"
        body = {"site": site, "label": "SYNTHETIC\u00a0Cafe\u0301\u200b"}
        self.assertEqual(self.app.request("POST", url, body=body, auth=False)[0], 403)
        self.assertEqual(self.app.request("POST", url, body=body, headers={"Origin": BOARD_ORIGIN})[0], 403)
        self.assertEqual(self.app.request("POST", url, body={**body, "site": "unknown"})[0], 422)
        self.assertEqual(self.app.post_json(valid_payload(site=site))[0], 422)
        for _ in range(2):
            self.assertEqual(self.app.request("POST", url, body=body)[0], 200)
        self.assertIn("SYNTHETIC Café", self.app.request("GET", "/")[2].decode())
        self.assertFalse((self.tv.path / site).exists())
        self.assertEqual(self.app.request("GET", "/kd/screen?site=synthetic-site")[0], 200)
        self.assertEqual(self.app.request("GET", "/kd/screen?site=" + site)[0], 200)
        payload = valid_payload(site=site)
        first = self.app.post_json(payload)
        self.assertEqual(first[0], 200)
        from tests.support import RunningApp
        with RunningApp(self.app.config) as again:
            status, duplicate = again.post_json(payload)
        self.assertEqual(status, 200)
        self.assertEqual(duplicate["receipt"], first[1]["receipt"])
        self.assertTrue(duplicate["duplicate"])
        self.assertEqual(len(self.tv.records()), 1)
        (self.tv.path / ".venues" / ("v-" + str(uuid.uuid4()))).write_bytes(b"\xff")
        self.assertEqual(self.app.request("GET", "/")[0], 200)
        self.tv.lock()
        self.assertEqual(self.app.request("POST", url, body=body)[0], 503)
        self.assertEqual(self.app.post_json(payload)[0], 503)
        self.assertEqual(self.app.request("GET", "/kd/screen?site=" + site)[0], 503)
        self.assertFalse(self.tv.path.exists())


if __name__ == "__main__":
    unittest.main()
