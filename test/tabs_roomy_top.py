#!/usr/bin/env python3
"""Roomier tabs across the top (sidebar.roomy, Settings › Appearance › Roomier tabs).

Asked by a user on 3 Dec 2026 (tabs across the top, "an option to make tabs bigger"); carpa, 8 Dec:
Roomier tabs makes the tabs across the top bigger too, where Search has it only in the column.
Off: the strip of 52, tabs of 28, titles of 12.5, as before. On: the strip of 60, tabs of 36 in a
band of 38, titles of 14, a little wider; with Shorter tab bar, 44. The page starts under the strip
either way, and the setting is offered with the tabs across the top.

    npm run build && python3 test/tabs_roomy_top.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b  # noqa: E402
import tabs_kit as k  # noqa: E402

t = b.T()
k.world("tabs-roomy-top")
k.launch()

LOOK = """(() => {
  const bar = document.querySelector('.tabbar'), tab = document.querySelector('.strip-tab.titled') ?? document.querySelector('.strip-tab')
  if (!bar || !tab) return null
  const title = tab.querySelector('.strip-title .title'), x = tab.querySelector('.strip-x'), band = bar.querySelector('.strip-band')
  return { strip: bar.getBoundingClientRect().height, tab: tab.getBoundingClientRect().height, width: tab.getBoundingClientRect().width,
    band: band.getBoundingClientRect().height, bandTop: band.getBoundingClientRect().top - bar.getBoundingClientRect().top,
    title: title ? parseFloat(getComputedStyle(title).fontSize) : null, x: x ? parseFloat(getComputedStyle(x).height) : null,
    top: getComputedStyle(document.querySelector('.window')).getPropertyValue('--top').trim(),
    doors: (() => { const d = document.querySelector('.caption-buttons.inline button'); if (!d) return null; const r = d.getBoundingClientRect(), s = bar.getBoundingClientRect(); return Math.round(r.top + r.height / 2 - s.top) })(),
    middle: Math.round(band.getBoundingClientRect().top + band.getBoundingClientRect().height / 2 - bar.getBoundingClientRect().top) }
})()"""


def look():
    return b.ui(LOOK)


def page_top():
    f = b.call({"do": "window.frame"})["frame"]
    v, B = f["visual"], f["bounds"]
    pages = f["pages"]
    return pages[0]["rect"]["y"] - (v["y"] - B["y"]) if pages else None


def settle(pred, what):
    try:
        return b.wait_for(pred, within=4, what=what)
    except AssertionError:
        return None


try:
    b.call({"do": "window.place", "x": 60, "y": 60, "width": 1100, "height": 640, "visual": True})
    b.cmd("settings.set", id="tabs.layout", value="top")
    for i in range(3):
        b.cmd("tab.new", url=k.url(f"page{i}"))
    time.sleep(0.8)

    off = settle(lambda: (x := look()) and x["strip"] == 52 and x, "the strip across the top")
    t.ok(bool(off) and off["tab"] == 28 and off["title"] == 12.5 and off["band"] == 30,
         f"off: the strip of 52, tabs of 28 in a band of 30, titles of 12.5, as before ({off})")
    top_off = page_top()
    t.ok(top_off is not None and top_off >= 52, f"off: the page under the strip ({top_off})")

    b.cmd("settings.set", id="sidebar.roomy", value=True)
    on = settle(lambda: (x := look()) and x["strip"] == 60 and x, "the roomier strip")
    t.ok(bool(on) and on["tab"] == 36 and on["band"] == 38 and on["bandTop"] == 11, f"on: the strip of 60, tabs of 36 in a band of 38, 11 above ({on})")
    t.ok(bool(on) and (on["doors"] is None or abs(on["doors"] - on["middle"]) <= 1), f"on: the window's buttons on the tabs' middle ({on and on['doors']}, tabs {on and on['middle']})")
    t.ok(bool(on) and on["title"] == 14, f"on: titles of 14, the column's roomier size ({on and on['title']})")
    t.ok(bool(on) and on["x"] == 36, f"on: the close button's reach as tall as the tab ({on and on['x']})")
    t.ok(bool(on) and off and on["width"] >= off["width"], f"on: tabs as wide or wider ({off and off['width']} -> {on and on['width']})")
    top_on = settle(lambda: (y := page_top()) is not None and y >= 60 and y, "the page under the roomier strip")
    t.ok(bool(top_on), f"on: the page starts under the strip of 60 ({page_top()})")

    b.cmd("settings.set", id="tabs.compact", value=True)
    short = settle(lambda: (x := look()) and x["strip"] == 44 and x, "the roomier short strip")
    t.ok(bool(short) and (short["doors"] is None or abs(short["doors"] - short["middle"]) <= 1), f"on with Shorter tab bar: the buttons on the tabs' middle ({short and short['doors']}, {short and short['middle']})")
    t.ok(bool(short) and short["tab"] == 36 and short["bandTop"] == 3, f"on with Shorter tab bar: the strip of 44, the band 3 from the top ({short})")
    b.cmd("settings.set", id="tabs.compact", value=False)

    # Off again: back to how it was.
    b.cmd("settings.set", id="sidebar.roomy", value=False)
    back = settle(lambda: (x := look()) and x["strip"] == 52 and x, "the strip back")
    t.ok(bool(back) and back["tab"] == 28 and back["title"] == 12.5, f"off again: as before ({back})")

    # The column keeps its own roomier rows (36) as before.
    b.cmd("settings.set", id="tabs.layout", value="left")
    b.cmd("settings.set", id="sidebar.roomy", value=True)
    row = settle(lambda: (h := b.ui("document.querySelector('.row')?.getBoundingClientRect().height ?? null")) == 36 and h, "a roomier row in the column")
    t.ok(row == 36, f"in the column: rows of 36 as before ({row})")
    errors = b.state().get("errors") or []
    t.ok(not errors, f"no errors in the main process ({errors[:2]})")
except Exception as error:
    import traceback
    traceback.print_exc()
    t.ok(False, f"ran to the end ({error})")
t.done()
