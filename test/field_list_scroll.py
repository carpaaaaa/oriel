#!/usr/bin/env python3
"""The places under the field fit a small window and scroll (studio/03 §1.3,
§1.6, §1.8; Omnibox.swift): with the history's rows, the search and six
words of the engine, ten rows of 34 in a window 420 high. On the empty tab,
over a page (Ctrl+L) and under the address line the list stops short of the
bottom of what holds it, a mouse wheel and a touchpad scroll it to its last
row, and walking down with the arrows keeps the row walked to in sight.
Before 0.1.40 the list ran past the window's bottom, its last rows out of
reach."""
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b


class Engine(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query).get("q", [""])[0]
        body = json.dumps([q, [q] + [f"{q} {n}" for n in ("one", "two", "three", "four", "five", "six", "seven")]]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


server = HTTPServer(("127.0.0.1", 0), Engine)
threading.Thread(target=server.serve_forever, daemon=True).start()

b.use("field-list-scroll")
b.launch()
t = b.T()
b.call({"do": "field.fake", "places": [{"kind": "history", "title": f"Cats {i}", "url": f"https://cats{i}.example/"} for i in range(6)]})
b.cmd("prefs.set", key="suggest.testURL", value=f"http://127.0.0.1:{server.server_address[1]}/complete?q=%s")
b.cmd("prefs.set", key="search.suggest", value=True)
b.call({"do": "window.place", "x": 60, "y": 60, "width": 640, "height": 420})
time.sleep(1.0)

MEASURE = """(() => {
  const l = document.querySelector('.field-list'); if (!l) return null
  const r = l.getBoundingClientRect(), rows = [...l.querySelectorAll('.field-row')]
  const hold = l.closest('.empty-page, .field-veil, .field-taboffers-room')
  const floor = Math.min(innerHeight, hold ? hold.getBoundingClientRect().bottom : innerHeight)
  const last = rows[rows.length - 1].getBoundingClientRect()
  const picked = l.querySelector('.field-row.picked')?.getBoundingClientRect()
  return { rows: rows.length, x: r.left + r.width / 2, top: r.top, bottom: r.bottom, floor, scroll: l.scrollTop, room: l.scrollHeight - l.clientHeight,
           lastIn: last.top >= r.top - 0.5 && last.bottom <= r.bottom + 0.5,
           pickedIn: picked ? picked.top >= r.top - 0.5 && picked.bottom <= r.bottom + 0.5 : null }
})()"""


def measure(root):
    return b.ui(MEASURE, root=root)


def view(root):
    v = b.call({"do": "field.views"})
    return v["overlay"] if root == "overlay" else v["ui"]


def typed(text="cats"):
    b.cmd("field.type", text=text)
    b.wait_for(lambda: sum(s.get("how") == "suggested" for s in b.window()["field"]["suggestions"]) == 6, what="the engine's six words")
    time.sleep(0.6)


def check(where, root):
    m = measure(root)
    t.ok(m and m["rows"] >= 10, f"{where}: {m and m['rows']} rows")
    t.ok(m["bottom"] <= m["floor"] + 0.5, f"{where}: the list stops at the bottom of what holds it ({m['bottom']:.0f} of {m['floor']:.0f})")
    t.ok(m["room"] > 0 and not m["lastIn"], f"{where}: rows left below, to scroll to (room {m['room']})")
    # A mouse wheel over the list, in the window's own points.
    at = view(root)
    x, y = round(at["x"] + m["x"]), round(at["y"] + m["top"] + 30)
    for _ in range(6):
        b.call({"do": "mouse", "x": x, "y": y, "phase": "wheel", "deltaY": -120})
        time.sleep(0.08)
    time.sleep(0.8)
    m2 = measure(root)
    t.ok(m2["scroll"] > 0 and m2["lastIn"], f"{where}: a mouse wheel scrolls to the last row ({m2['scroll']} of {m2['room']})")
    t.ok(m2["top"] == m["top"], f"{where}: the list itself stays put ({m2['top']:.0f})")
    for _ in range(12):
        b.call({"do": "mouse", "x": x, "y": y, "phase": "wheel", "deltaY": 60, "precise": True})
        time.sleep(0.03)
    time.sleep(0.8)
    t.ok(measure(root)["scroll"] == 0, f"{where}: a touchpad scrolls it back to the top")
    # Down to the last row with the arrows: the row walked to stays in sight.
    for _ in range(m["rows"]):
        b.cmd("field.move", by=1) if root == "chrome" else b.key("Down")
        time.sleep(0.05)
    time.sleep(0.5)
    m3 = measure(root)
    sel = b.window()["field"]["selected"]
    t.ok(sel == m["rows"] - 1 and m3["pickedIn"] and m3["scroll"] > 0, f"{where}: walking down to the last row keeps it in sight (row {sel}, scroll {m3['scroll']})")


# The empty tab's field, in the interface.
typed()
check("the empty tab", "chrome")
b.key("Escape")
time.sleep(0.4)

# Over a page: Ctrl+L's field on its veil, in the overlay.
b.cmd("tab.new", url="data:text/html,<title>Under</title><p>a page")
b.wait_for(lambda: (b.active() or {}).get("title") == "Under", what="a page")
time.sleep(0.5)
b.cmd("field.open", target="here")
b.wait_for(lambda: b.window()["overlay"]["kind"] == "field", what="the field over the page")
time.sleep(0.4)
typed()
check("over a page", "overlay")
b.key("Escape")
b.key("Escape")
b.wait_for(lambda: b.window()["overlay"]["kind"] == "none", what="field away")

# Under the address line: the list in a panel of its own, cut at the window's bottom.
b.cmd("prefs.set", key="address.shown", value=True)
time.sleep(0.6)
b.cmd("field.line")
time.sleep(0.6)
typed()
b.wait_for(lambda: b.window()["overlay"]["kind"] == "lineOffers", what="the line's places")
time.sleep(0.4)
check("under the address line", "overlay")

# A big window: every row in sight, nothing to scroll.
b.key("Escape")
time.sleep(0.4)
b.call({"do": "window.place", "x": 60, "y": 60, "width": 1100, "height": 900})
time.sleep(1.0)
b.cmd("field.line")
time.sleep(0.6)
typed("cat")
time.sleep(0.4)
m = measure("overlay")
t.ok(m["room"] <= 0 and m["lastIn"], f"a tall window: every row in sight, nothing to scroll (room {m['room']})")
t.done()
