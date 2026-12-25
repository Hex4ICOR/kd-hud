"""Stamps the public pages, so nobody gets a new page with an old script.

A browser may keep a file from GitHub Pages for ten minutes. A page that asks for venues.js?v=1a2b3c4d, where the stamp is
made from what is in the file, always gets the one it was tested with.

After changing a script or a style, run: python3 stamp.py
"""
import hashlib
import re
from pathlib import Path

LINK = re.compile(r'((?:src|href)=")([\w./-]+\.(?:js|css))(?:\?v=\w+)?"')


def stamped(page):
    def stamp(match):
        file = page.parent / match[2]
        return f'{match[1]}{match[2]}?v={hashlib.sha256(file.read_bytes()).hexdigest()[:8]}"' if file.is_file() else match[0]
    return LINK.sub(stamp, page.read_text(encoding="utf-8"))


def pages(folder):
    """The public pages are the ones that wear look.css. The iPad app does not."""
    return [page for page in sorted(folder.glob("*.html")) if 'href="look.css' in page.read_text(encoding="utf-8")]


if __name__ == "__main__":
    for page in pages(Path(__file__).parent):
        page.write_text(stamped(page), encoding="utf-8")
        print("stamped", page.name)
