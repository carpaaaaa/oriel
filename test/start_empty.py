#!/usr/bin/env python3
"""Start with no tabs (start.empty, Oriel's own, Settings › Tabs › Windows; beside Search's Start with
a fresh window, 01 §9.13, which keeps pins, named and grouped tabs): last time's tabs are cut from the
session files before any window reads them, and nothing comes back, not even named tabs or groups;
the pins stay, as pins.json has them, at their home; last time's other windows stay shut; the window
opens on an empty tab. Off (the default) everything comes back as before. With Close tabs you leave
alone on too, the window still opens clean. Its Settings row writes the key, and Start with a fresh
window steps aside while it is on."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b  # noqa: E402
import tabs_kit as k  # noqa: E402

FIRST = "00000000-0000-0000-0000-000000000001"
PIN = "6F1C1A0E-0D4B-4F5B-9C3A-1E5B2C7D8A01"
G1 = "2B7E9F10-5C3D-4A8B-8E21-77C1D0A4B001"
t = b.T()


def last_time(world, **prefs):
    """Last time's files: a pin, a named tab, a grouped one, two loose ones, and a second window."""
    k.world(world, **prefs)
    d = b.folder()
    d.mkdir(parents=True, exist_ok=True)

    # (`page`, not `name`: a named tab passes name="Keep".)
    def entry(page, **kw):
        return {"url": k.url(page), "title": page, "muted": False, **kw}

    tabs = [entry("pinned", pin="P", pinID=PIN, home=k.url("pinhome")), entry("named", name="Keep"), entry("grouped", groupID=G1),
            entry("loose1"), entry("loose2")]
    (d / "session.json").write_text(json.dumps({"tabs": tabs, "active": 4, "splits": [],
                                                "groups": [{"id": G1, "name": "G", "collapsed": False, "colour": 1}]}))
    (d / "pins.json").write_text(json.dumps({FIRST: [{"id": PIN, "letter": "P", "home": k.url("pinhome"), "title": "Pinned"}]}))
    (d / "windows.json").write_text(json.dumps([
        {"id": "7D3C1B2A-0000-4000-8000-000000000001", "space": FIRST, "rows": {}},
        {"id": "7D3C1B2A-0000-4000-8000-000000000002", "space": FIRST, "rows": {FIRST: {"tabs": [entry("second")], "active": 0, "splits": []}}},
    ]))


# 1. A real run: tabs opened, pinned, named, grouped, a second window; Oriel quit; on again with it on.
k.world("start-empty-run")
k.launch()
p = k.page("p"); k.cmd("tab.pin", id=p)
n = k.page("n"); k.cmd("tab.rename", id=n, name="Keep")
g = k.page("g"); k.cmd("group.new", ids=[g])
k.page("x1"); k.page("x2")
b.cmd("window.new"); k.settle(1.2)
k.page("w2", i=1)
t.ok(len(k.st()["windows"]) == 2 and len(k.names()) >= 5, f"before: two windows, five tabs in the first ({k.names()})")
b.quit()
k.set_prefs(**{"start.empty": True})
k.launch()
s = k.st()
t.ok([x for x in k.names(s) if x != "<blank>"] == ["p"], f"on: only the pin comes back ({k.names(s)})")
t.ok(k.active(s)["empty"], "and the window opens on an empty tab, ready to search")
t.ok(len(s["windows"]) == 1, "last time's second window stays shut")
t.ok(not k.win(s)["groups"], "no group")
b.quit()
shape = k.read("session.json")
t.ok([e["url"] for e in shape["tabs"]] == [k.url("p")], "session.json holds the pin alone after that launch")
t.ok(len(k.read("windows.json") or []) == 1, "windows.json one window")

# 2. Off (the default): everything of last time comes back
last_time("start-empty-off")
k.launch()
s = k.st()
t.ok(all(x in k.names(s) for x in ("pinhome", "named", "grouped", "loose1", "loose2")), "off: last time's tabs are all back")
t.ok(len(s["windows"]) == 2, "and the second window")
b.quit()

# 3. Start with a fresh window: pins, named and grouped tabs stay (as it always did)
last_time("start-empty-fresh", **{"start.fresh": True})
k.launch()
s = k.st()
t.ok("named" in k.names(s) and "grouped" in k.names(s) and "loose1" not in k.names(s), "fresh: named and grouped tabs back, loose ones not")
b.quit()

# 4. Start with no tabs on hand-written files: only the pin, at its home
last_time("start-empty-on", **{"start.empty": True})
k.launch()
s = k.st()
t.ok([x for x in k.names(s) if x != "<blank>"] == ["pinhome"], f"no tabs: only the pin comes back, at its home ({k.names(s)})")
t.ok(len(s["windows"]) == 1 and k.active(s)["empty"], "one window, on an empty tab")
b.quit()
shape = k.read("session.json")
t.ok(all(e.get("pin") for e in shape["tabs"]) and not shape.get("groups"), "session.json holds the pin alone, no group")

# 5. Both on: no tabs wins; with Close tabs you leave alone too: still clean, nothing archived for it
last_time("start-empty-both", **{"start.fresh": True, "start.empty": True, "tabs.close.after": 12})
k.launch()
s = k.st()
t.ok([x for x in k.names(s) if x != "<blank>"] == ["pinhome"], f"both on, and tabs closing when left alone: clean ({k.names(s)})")
b.quit()
t.ok(not (k.read("archive.json") or []), "the tabs left behind aren't put in the archive (Start with a fresh window doesn't either)")

# 6. Its Settings row, on the Tabs page
k.world("start-empty-settings")
k.launch()


def rows(page):
    b.cmd("settings.open", page=page)
    b.wait_for(lambda: any(x.get("internal") == "settings" for x in b.window()["tabs"]), what="Settings tab")
    tab = next(x for x in b.window()["tabs"] if x.get("internal") == "settings")["id"]
    js = "location.pathname === '/%s' && [...document.querySelectorAll('.st-column .sr[data-row]')].map(e => e.dataset.row)" % page

    def got():
        try:
            return b.ev(tab, js)
        except RuntimeError:
            return None
    time.sleep(0.3)
    return tab, b.wait_for(got, what=f"rows of {page}")


tab, r = rows("tabs")
t.ok("start.empty" in r and r.index("start.empty") == r.index("tabs.mirror") + 1, "Settings › Tabs › Windows: Start with no tabs")
t.ok(b.state()["prefs"].get("start.empty") is False, "off by default")
b.ev(tab, "document.querySelector(\".sr[data-row='start.empty'] .st-sw\").click()")
b.wait_for(lambda: b.state()["prefs"].get("start.empty") is True, what="start.empty on")
_, r = rows("spaces")
t.ok("start.fresh" not in r, "Start with a fresh window steps aside while it is on")
b.cmd("settings.set", id="start.empty", value=False)
time.sleep(0.3)
_, r = rows("spaces")
t.ok("start.fresh" in r, "and comes back when it is off")
t.done()
