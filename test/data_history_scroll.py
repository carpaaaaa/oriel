#!/usr/bin/env python3
"""oriel://history with a long history scrolls to its last page (studio/05
§3.5, Recall.swift: the History plate scrolls): a mouse wheel, a touchpad's
precise deltas, the keys (End, Home, Page Down, Space) and the scrollbar at
the window's edge, with the column on the left, on the right and the strip
at the top, in a small window and a maximized one. The last page is on
screen at the end, inside the window. Before 0.1.40 nothing moved: the
interface's html, body and #root are 100% high with overflow hidden and the
page had no box of its own."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b

COUNT = 320

b.use("data-history-scroll")
b.launch()
t = b.T()

# Pages over eight days, each at a time of its own, newest first on the page:
# the oldest is the last row.
b.call({"do": "data.take", "places": [
    {"url": f"https://place{i}.example/page{i}", "title": f"Place number {i}", "daysAgo": i / 40} for i in range(COUNT)]})
LAST = f"Place number {COUNT - 1}"

b.cmd("tab.open", url="oriel://history", foreground=True)
tab = b.wait_for(lambda: (a := b.active()) and a["url"].startswith("oriel://history") and not a["loading"] and a, what="the History page")["id"]


def ev(js):
    # Oriel's pages get a view of their own once loaded: a beat with none.
    for _ in range(40):
        try:
            return b.ev(tab, js)
        except RuntimeError as e:
            if "has no page" not in str(e):
                raise
            time.sleep(0.25)
    return b.ev(tab, js)


b.wait_for(lambda: ev("document.querySelectorAll('.hp-row').length") == COUNT, within=20, what="every row drawn")
t.ok(True, f"{COUNT} pages on the page")


def frame():
    return b.call({"do": "window.frame"})["frame"]


def y():
    return ev("Math.round(document.scrollingElement.scrollTop)")


def most():
    return ev("document.scrollingElement.scrollHeight - document.scrollingElement.clientHeight")


def painted():
    b.wait_for(lambda: ev("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))") == 1, within=20, what="painted")


def top():
    ev("document.scrollingElement.scrollTop = 0; 1")
    painted()


def send(*events):
    b.call({"do": "pages.input", "id": tab, "events": list(events)})


def wheel(precise=False, delta=-120, count=3):
    w = ev("innerWidth")
    for _ in range(count):
        send({"type": "mouseMove", "x": w // 2, "y": 200},
             {"type": "mouseWheel", "x": w // 2, "y": 200, "deltaX": 0, "deltaY": delta, "wheelTicksX": 0,
              "wheelTicksY": 0 if precise else (-1 if delta < 0 else 1), "accelerationRatioX": 1, "accelerationRatioY": 1,
              "hasPreciseScrollingDeltas": precise, "canScroll": True})
        time.sleep(0.05)
    time.sleep(0.8)


def press(code, char=None):
    send({"type": "keyDown", "keyCode": code}, *([{"type": "char", "keyCode": char}] if char else []), {"type": "keyUp", "keyCode": code})
    time.sleep(0.8)


def let_go_of_search():
    """A click on the page's title: the search lets go of the keys, as a person does."""
    r = ev("(() => { const r = document.querySelector('.hp-title').getBoundingClientRect(); return [Math.round(r.left + 20), Math.round(r.top + r.height / 2)] })()")
    send({"type": "mouseMove", "x": r[0], "y": r[1]},
         {"type": "mouseDown", "x": r[0], "y": r[1], "button": "left", "clickCount": 1},
         {"type": "mouseUp", "x": r[0], "y": r[1], "button": "left", "clickCount": 1})
    time.sleep(0.3)


def last_on_screen(where):
    """The oldest row is in the page's view, and the view is inside the window."""
    row = ev(f"(() => {{ const rows = [...document.querySelectorAll('.hp-row')]; const r = rows[rows.length - 1]; const b = r.getBoundingClientRect();"
             f" return {{ text: r.innerText, top: b.top, bottom: b.bottom, inner: innerHeight }} }})()")
    f = frame()
    page = next((p["rect"] for p in f["pages"] if p["id"] == tab), None)
    content = b.window()["bounds"]
    inside = page is not None and page["y"] + page["height"] <= content["height"] + 1 and page["x"] + page["width"] <= content["width"] + 1
    name = next((line for line in row["text"].splitlines() if line.startswith("Place")), row["text"][:40])
    t.ok(name == LAST and row["top"] >= 0 and row["bottom"] <= row["inner"] + 0.5 and inside,
         f"{where}: the last page is on screen ({name!r}, {row['top']:.0f}-{row['bottom']:.0f} of {row['inner']}, view {page})")


def sizes():
    yield "small", lambda: b.call({"do": "window.place", "x": 80, "y": 80, "width": 640, "height": 440})
    yield "maximized", lambda: b.cmd("window.maximize")


for layout in ("left", "right", "top"):
    b.cmd("settings.set", id="tabs.layout", value=layout)
    time.sleep(0.5)
    for size, put in sizes():
        put()
        time.sleep(1.0)
        painted()
        where = f"column {layout}, {size}"
        if layout == "left" and size == "small":
            t.ok(most() > 1000, f"{where}: the page is taller than the window and scrolls (room {most()})")

        top()
        wheel()
        t.ok(y() > 0, f"{where}: three notches of a mouse wheel move it ({y()})")

        top()
        wheel(precise=True, delta=-40, count=6)
        t.ok(y() > 0, f"{where}: a touchpad moves it ({y()})")

        top()
        let_go_of_search()
        press("End")
        t.ok(abs(y() - most()) <= 1, f"{where}: End goes to the bottom ({y()} of {most()})")
        last_on_screen(where)
        press("Home")
        t.ok(y() == 0, f"{where}: Home back to the top ({y()})")
        press("PageDown")
        down = y()
        t.ok(down > 0, f"{where}: Page Down moves it ({down})")
        press("Space", " ")
        t.ok(y() > down, f"{where}: Space moves it on ({y()})")

        # The scrollbar at the window's edge: its thumb pulled to the bottom.
        top()
        bar = ev("innerWidth - document.documentElement.clientWidth")
        if bar > 0:
            w, h = ev("[innerWidth, innerHeight]")
            x = w - max(1, bar // 2)
            send({"type": "mouseMove", "x": x, "y": 30}, {"type": "mouseDown", "x": x, "y": 30, "button": "left", "clickCount": 1})
            for step in range(1, 11):
                send({"type": "mouseMove", "x": x, "y": 30 + (h - 30) * step // 10, "modifiers": ["leftbuttondown"]})
                time.sleep(0.05)
            # Held a beat past the end, as a hand does, then let go.
            for _ in range(3):
                send({"type": "mouseMove", "x": x, "y": h + 40, "modifiers": ["leftbuttondown"]})
                time.sleep(0.15)
            send({"type": "mouseUp", "x": x, "y": h + 40, "button": "left", "clickCount": 1})
            time.sleep(0.6)
            t.ok(abs(y() - most()) <= 2, f"{where}: the scrollbar's thumb pulled down reaches the bottom ({y()} of {most()})")
            last_on_screen(where + ", by the scrollbar")
        else:
            print(f"       ({where}: scrollbars over the page here, none to pull)")
        if size == "maximized":
            b.cmd("window.maximize")
            time.sleep(0.8)

# The search still filters, and a short list still sits at the top.
ev("(() => { const i = document.querySelector('.hp-hunt'); i.value = 'number 319'; i.dispatchEvent(new Event('input', { bubbles: true })); return 1 })()")
b.wait_for(lambda: ev("document.querySelectorAll('.hp-row').length") == 1, what="one match")
t.ok(y() == 0 and most() <= 0, f"a short list does not scroll ({y()}, room {most()})")
t.done()
