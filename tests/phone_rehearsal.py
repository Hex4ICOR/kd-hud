"""Start a time-limited Sessions demo and private forms server for a real phone rehearsal."""
import argparse
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit

BOARD = Path(__file__).resolve().parents[1]
RECORDS = BOARD.parent / "kmmb-records"
sys.path.insert(0, str(RECORDS))
from kmmb_records import access, config, server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board-port", type=int, required=True)
    parser.add_argument("--form-port", type=int, required=True)
    parser.add_argument("--minutes", type=int, default=90)
    args = parser.parse_args()
    ports = (args.board_port, args.form_port)
    if len(set(ports)) != 2 or not all(1024 <= p <= 65535 for p in ports) or not 1 <= args.minutes <= 120:
        parser.error("Use two different unprivileged ports and a duration of 1 to 120 minutes.")
    def serving_port(port):
        settings = json.loads(subprocess.check_output(["tailscale", "serve", "status", "--json"]))
        sets = [settings, *(settings.get("Foreground") or {}).values()]
        return any(str(port) in s.get("TCP", {}) for s in sets)

    if any(serving_port(p) for p in ports):
        parser.error("A requested port already has a Tailscale service.")
    raw = json.loads((RECORDS / "config.synthetic.json").read_text())
    if raw.get("synthetic") is not True:
        raise ValueError("The rehearsal requires the synthetic configuration.")
    host = urlsplit("https://" + raw["allowed_hosts"][0]).hostname
    board_host, form_host = [f"{host}:{p}" for p in ports]
    base = Path(tempfile.mkdtemp(prefix="kd-phone-synthetic-"))
    vault = base / "vault"
    vault.mkdir(mode=0o700)
    raw.update(vault_path=str(vault), port=0, log_path=None, allowed_hosts=[form_host])
    cfg = config.from_dict(raw, RECORDS)
    board_cfg = replace(cfg, allowed_hosts=frozenset([board_host]))
    forms = server.make_server(cfg, rehearsal_board_url="https://" + board_host + "/app.html?demo=1")
    form_origin = "https://" + form_host

    class Board(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            req = urlsplit(self.path)
            if not access.check_request("GET", self.headers, board_cfg).allowed:
                return self.send_error(403)
            if req.path == "/":
                self.send_response(302)
                self.send_header("Location", "/app.html?demo=1")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            if req.path == "/app.html" and req.query == "demo=1":
                page = (BOARD / "app.html").read_text()
                # A made-up existing venue supplies the Mac address just as an existing venue does at work.
                page = page.replace("form_url: null, session_min: 15", "form_url: " + json.dumps(form_origin + "/kd/screen?site=synthetic-site") + ", session_min: 15", 1)
                data = page.replace("<body>", '<body><p style="text-align:center">SYNTHETIC rehearsal · use made-up details</p>').encode()
            elif req.path == "/sessions-config.js":
                data = b"window.KD = {tz:'Europe/London'};"
            elif req.path in ("/vendor/qrcode.js", "/vendor/supabase.js", "/promo/traverse-poster.css",
                              "/promo/traverse-poster.js", "/promo/kd-lockup.svg",
                              "/promo/climber-traverse.svg", "/promo/climber-traverse-still.svg",
                              *(f"/promo/climb-{logo}-{part}.svg" for logo in ("spaces", "jim") for part in (1, 2, 3, 4, "still")),
                              "/motion/screens.css", "/motion/stage.js", "/motion/screens.js",
                              *(f"/promo/Montserrat-{w}.woff2" for w in (400, 500, 600, 800))):
                data = (BOARD / req.path.lstrip("/")).read_bytes()
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(req.path)[0] or "application/octet-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            # The poster embeds the climbs as same-origin SVGs so their animation clocks can pause.
            if req.path.startswith("/promo/climb"):
                self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'self'")
            else:
                self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'none'; form-action 'none'; frame-ancestors 'none'; frame-src " + form_origin)
            self.end_headers()
            self.wfile.write(data)

    board = ThreadingHTTPServer(("127.0.0.1", 0), Board)
    proxies = []
    try:
        for svc, port in ((board, args.board_port), (forms, args.form_port)):
            threading.Thread(target=svc.serve_forever, daemon=True).start()
            p = subprocess.Popen(["tailscale", "serve", "--https=" + str(port), "http://127.0.0.1:" + str(svc.server_address[1])])
            proxies.append(p)
            for _ in range(25):
                if p.poll() is not None:
                    raise RuntimeError("The private rehearsal address could not start.")
                if serving_port(port):
                    break
                time.sleep(0.2)
            else:
                raise RuntimeError("The private rehearsal address was not registered.")
        print(f"Rehearsal https://{board_host}/ · synthetic vault {vault}", flush=True)
        until = time.monotonic() + args.minutes * 60
        while time.monotonic() < until:
            if any(p.poll() is not None for p in proxies):
                raise RuntimeError("The private rehearsal address is unavailable.")
            time.sleep(1)
    finally:
        for p in proxies:
            if p.poll() is None:
                p.terminate()
            p.wait(timeout=10)
        forms.server_close()
        board.server_close()


if __name__ == "__main__":
    main()
