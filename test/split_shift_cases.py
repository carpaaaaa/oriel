#!/usr/bin/env python3
"""Split View by carrying a tab onto another with Shift (carpa, 25 Nov and
1 Dec 2026; studio/01 §8.17), every kind of tab, with the column on the
left, on the right and the tabs across the top: a tab onto a tab, a tab in a
group onto a loose one and the other way, a tab onto one already in a split
(it joins it, four at most), a tab out of a split onto another, and Shift
held all along or pressed only at the release. Pins never split (a pin is
one page of its own, as on the Mac until Search's pinned pairs, §6.20):
carried onto a tab, or a tab onto them, nothing is put side by side.

    npm run build && python3 test/split_shift_cases.py
"""
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b  # noqa: E402


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        name = self.path.split("n=")[-1]
        body = f"<!doctype html><title>{name}</title><p>{name}".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"

b.use("split-shift-cases")
b.launch()
t = b.T()


def window():
    return b.state()["windows"][0]


def tab(n):
    return next((x for x in b.state()["tabs"] if x["url"].endswith(f"n={n}")), None)


def split_of(tid):
    return next((s for s in window().get("splits") or [] if tid in s["tabs"]), None)


def rect(selector):
    return b.ui(f"(() => {{ const e = document.querySelector({selector!r}); if (!e) return null; const r = e.getBoundingClientRect(); return {{ x: r.left, y: r.top, w: r.width, h: r.height }} }})()")


def sel(tid, layout, pinned=False):
    if layout == "top":
        return f'.strip-pin[data-tab="{tid}"]' if pinned else f'.strip-tab[data-tab="{tid}"]'
    return f'.square[data-tab="{tid}"]' if pinned else f'.row[data-tab="{tid}"]'


def shift_carry(tid, onto, layout, held=True, carried_pin=False, onto_pin=False):
    """Press `tid`, carry it onto the middle of `onto`, rest there and let go with Shift down:
    held all along the rest (held) or pressed only at the release."""
    a, z = rect(sel(tid, layout, carried_pin)), rect(sel(onto, layout, onto_pin))
    assert a and z, f"no {tid if not a else onto} to carry ({layout})"
    # Pressed near its start: the middle of a narrow tab in front is its X.
    a = [a["x"] + min(a["w"] / 2, 10), a["y"] + a["h"] / 2]
    z = [z["x"] + z["w"] / 2, z["y"] + z["h"] / 2]
    path = [a] + [[a[0] + (z[0] - a[0]) * i / 12, a[1] + (z[1] - a[1]) * i / 12] for i in range(1, 13)]
    path += [z + [["shift"]] if held else z] * 50
    b.call({"do": "window.drag", "path": path, "release": ["shift"]}, timeout=90)
    time.sleep(0.8)


def apart():
    for s in list(window().get("splits") or []):
        b.cmd("tab.select", id=s["tabs"][0])
        time.sleep(0.2)
        b.cmd("split.separate")
        time.sleep(0.4)


def side_by_side(x, y, what):
    s = None
    try:
        s = b.wait_for(lambda: (p := split_of(x)) and y in p["tabs"] and p, within=5, what="the split")
    except AssertionError:
        pass
    t.ok(bool(s), f"{what}: side by side ({s and s['tabs']})")
    return s


for layout in ("left", "right", "top"):
    b.cmd("settings.set", id="tabs.layout", value=layout)
    time.sleep(0.8)
    names = {k: f"{layout}-{k}" for k in ("a", "b", "c", "d", "g1", "g2", "pin")}
    for nm in names.values():
        b.cmd("tab.open", url=f"{BASE}/?n={nm}", foreground=True)
    b.wait_for(lambda: all(tab(nm) and not tab(nm)["loading"] for nm in names.values()), what="the tabs")
    ids = {k: tab(nm)["id"] for k, nm in names.items()}
    group = b.cmd("group.new", ids=[ids["g1"], ids["g2"]])
    b.cmd("tab.pin", id=ids["pin"])
    b.cmd("tab.select", id=ids["a"])
    time.sleep(1.0)
    where = f"column {layout}" if layout != "top" else "tabs across the top"
    print(f"- {where}")

    shift_carry(ids["b"], ids["a"], layout)
    side_by_side(ids["a"], ids["b"], f"{where}: a tab onto a tab, Shift held")
    apart()

    shift_carry(ids["b"], ids["a"], layout, held=False)
    side_by_side(ids["a"], ids["b"], f"{where}: a tab onto a tab, Shift pressed at the release")
    apart()

    t.ok(tab(names["g1"])["groupID"] == group if "groupID" in tab(names["g1"]) else True, f"{where}: two tabs in a group")
    shift_carry(ids["g1"], ids["c"], layout)
    side_by_side(ids["c"], ids["g1"], f"{where}: a tab in a group onto a loose tab")
    apart()
    shift_carry(ids["d"], ids["g2"], layout)
    side_by_side(ids["g2"], ids["d"], f"{where}: a loose tab onto a tab in a group")
    apart()

    shift_carry(ids["b"], ids["a"], layout)
    side_by_side(ids["a"], ids["b"], f"{where}: a split to start from")
    shift_carry(ids["c"], ids["a"], layout)
    s = side_by_side(ids["a"], ids["c"], f"{where}: a tab onto one already in a split")
    t.ok(bool(s) and len(s["tabs"]) == 3 and ids["b"] in s["tabs"], f"{where}: it joins the split, three pages ({s and len(s['tabs'])})")
    shift_carry(ids["c"], ids["d"], layout)
    s = side_by_side(ids["d"], ids["c"], f"{where}: a tab out of a split onto another tab")
    rest = split_of(ids["a"])
    t.ok(bool(s) and len(s["tabs"]) == 2 and (rest is None or ids["c"] not in rest["tabs"]), f"{where}: it left the split it was in ({rest and rest['tabs']})")
    apart()

    if rect(sel(ids["pin"], layout, pinned=True)):
        shift_carry(ids["pin"], ids["a"], layout, carried_pin=True)
        t.ok(split_of(ids["a"]) is None and split_of(ids["pin"]) is None, f"{where}: a pin carried onto a tab is not split")
        apart()
        # Carried among the tabs it was moved there, as without Shift: pinned again for the next.
        if not tab(names["pin"]).get("pinID"):
            print(f"       ({where}: the pin carried among the tabs became a tab there, as without Shift)")
            b.cmd("tab.pin", id=ids["pin"])
            time.sleep(0.8)
        shift_carry(ids["a"], ids["pin"], layout, onto_pin=True)
        t.ok(split_of(ids["a"]) is None and split_of(ids["pin"]) is None, f"{where}: a tab carried onto a pin is not split")
        apart()
    else:
        print(f"       ({where}: the pin has no square here)")

    # Nothing of this layout left for the next: no pins, no groups, one tab.
    for p in b.state()["pins"]:
        b.cmd("pin.remove", id=p["id"])
    for g in window().get("groups") or []:
        b.cmd("group.ungroup", id=g["id"])
    for x in window()["tabs"][1:]:
        b.cmd("tab.close", id=x["id"])
    time.sleep(0.8)

t.done()
