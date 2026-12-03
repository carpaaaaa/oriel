#!/usr/bin/env python3
"""A click meant to switch tabs never closes one (Oriel 0.1.41, a report from
Windows: "very easy to accidentally close a tab"). Oriel parts from Search here,
on purpose (src/ui/sidebar/cross.ts):

1. On a tab you aren't on, the cross isn't there as the pointer comes: a click
   at once, where the cross would be too, picks the tab and it stays open.
2. After half a second of the pointer on it (CROSS_DWELL) the cross is there,
   and closes it.
3. On the tab you're on, with its title, the cross is there at once.
4. Closes in a row: the tab that slides under the still pointer has its cross
   at once; three go without waiting. Then, on another tab, the wait is back.
5. The cross takes 20 wide round its disc (30 before): just outside, where the
   30 reached, a click picks the tab, the cross out too.
6. Down to its mark across the top, the tab you're on shows its cross (over
   its mark) only after the wait.
In the column on the left and on the right, with Roomier tabs, in a group (a
minus that puts away), picked among others, in a split, and across the top,
wide and narrow. Middle-click still closes at once.

On Windows the pointer and the clicks are Windows' own (mouse_event, as in
test/real_switcher.py), with the window in front: CI. With SEARCH_QUIET=1 (a PC
someone is using) the window stays out of sight and the bench's pointer is used
instead, so the person's mouse is never moved."""
import ctypes
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b  # noqa: E402
import ui_kit as k  # noqa: E402

REAL = b.IS_WIN and os.environ.get("SEARCH_QUIET") != "1"
DWELL = 0.5
t = b.T()


def watchdog():
    time.sleep(600)
    print("  !! tabs_close_misclick.py ran 10 minutes: stopping", flush=True)
    os._exit(1)


threading.Thread(target=watchdog, daemon=True).start()

# Windows' own pointer (CI): the window in front, points turned to the screen's.

if REAL:
    import subprocess
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # per monitor v2: physical pixels
    except Exception:
        pass
    user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
    subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Process WWAHost, CloudExperienceHostBroker, UserOOBEBroker, wsl, wslhost -ErrorAction SilentlyContinue | Stop-Process -Force"], capture_output=True)

FRAME = {}


def screen(x, y):
    f = FRAME["f"]
    return (f["bounds"]["x"] + x) * f["scale"], (f["bounds"]["y"] + y) * f["scale"]


def os_move(x, y):
    sx, sy = screen(x, y)
    vx, vy = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
    vw, vh = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
    # Windows keeps the pointer on the screen: a point past its edge would land elsewhere.
    if not (vx <= sx < vx + vw and vy <= sy < vy + vh):
        t.ok(False, f"the point ({x:.0f}, {y:.0f}) of the window is on the screen ({sx:.0f}, {sy:.0f} of {vx}, {vy}, {vw} x {vh})")
    user32.mouse_event(0x1 | 0x8000 | 0x4000, int((sx - vx) * 65535 / max(1, vw - 1)), int((sy - vy) * 65535 / max(1, vh - 1)), 0, 0)
    user32.SetCursorPos(int(sx), int(sy))


def hover(x, y):
    """The pointer comes to (x, y) of the window, no button."""
    if REAL:
        os_move(x, y)
    else:
        b.mouse(x, y, phase="hover")
    time.sleep(0.05)


def press(x, y, button="left"):
    """A click where the pointer is, not moving it."""
    if REAL:
        down, up = {"left": (0x2, 0x4), "middle": (0x20, 0x40)}[button]
        user32.mouse_event(down, 0, 0, 0, 0)
        time.sleep(0.03)
        user32.mouse_event(up, 0, 0, 0, 0)
    else:
        b.mouse(x, y, button=button)


def held(phase, x, y):
    """The left button pressed ('down'), moved with it ('move'), let go ('up')."""
    if REAL:
        if phase == "move":
            os_move(x, y)
        else:
            user32.mouse_event(0x2 if phase == "down" else 0x4, 0, 0, 0, 0)
    else:
        b.mouse(x, y, phase=phase)
    time.sleep(0.08)


def click(x, y, button="left"):
    """The pointer comes and clicks at once."""
    hover(x, y)
    press(x, y, button)


# The tabs, as the interface and the main process have them.

def tabs():
    return b.window()["tabs"]


def ids():
    return [x["id"] for x in tabs()]


def live():
    return b.window()["activeID"]


def tab(i):
    return next((x for x in tabs() if x["id"] == i), None)


SEL = {"col": ".sidebar .row[data-tab='{}']", "top": ".strip-tab[data-tab='{}']"}
X = {"col": ".x", "top": ".strip-x"}
# The disc's middle from the tab's end: 7 + 15 / 2 in the column, 7.5 + 15 / 2 across the top.
DISC = {"col": 14.5, "top": 15}
AWAY = {"col": ".sidebar .void", "top": ".strip-spring"}

def watch_arrivals():
    """When the pointer came onto each tab, as the page saw it."""
    k.js("if (!window.__came) { window.__came = {}; document.addEventListener('pointerover', e => { const r = e.target.closest && e.target.closest('.row, .strip-tab');"
         " if (r && !(e.relatedTarget && r.contains(e.relatedTarget))) window.__came[r.dataset.tab] = performance.now() }, true) } return 1")


def rect(kind, i):
    return k.rect(SEL[kind].format(i))


def spot(kind, i, from_end=None):
    """A point on the tab: from_end before its end, or the cross's disc."""
    r = rect(kind, i)
    return r["x"] + r["w"] - (DISC[kind] if from_end is None else from_end), r["y"] + r["h"] / 2


def middle(kind, i):
    r = rect(kind, i)
    return r["x"] + r["w"] / 2, r["y"] + r["h"] / 2


def cross(kind, i):
    """Its cross as drawn: shown or not, its reach, its disc."""
    return k.js(f"const e = document.querySelector({SEL[kind].format(i)!r}); if (!e) return null; const x = e.querySelector({X[kind]!r});"
                " const s = x && getComputedStyle(x); const shown = !!x && s.display !== 'none'; const r = shown ? x.getBoundingClientRect() : null;"
                " const d = shown ? x.querySelector('.disc').getBoundingClientRect() : null; const p = e.getBoundingClientRect();"
                " return { shown, w: r && r.width, end: r && p.right - r.right, disc: d && p.right - d.right, discW: d && d.width, hover: e.matches(':hover') }")


def under(x, y):
    """The tab under (x, y), and whether its cross is there."""
    return k.js(f"const e = document.elementFromPoint({x}, {y}); const r = e && e.closest('.row[data-tab], .strip-tab[data-tab]'); if (!r) return null;"
                " const x = r.querySelector('.x, .strip-x'); return { id: r.dataset.tab, shown: !!x && getComputedStyle(x).display !== 'none', on: !!e.closest('.x, .strip-x'),"
                " came: (window.__came || {})[r.dataset.tab] ?? null, now: performance.now() }")


def away(kind):
    """The pointer off every tab (the column's empty end, the strip after +)."""
    r = k.rect(AWAY[kind])
    if not r or r["h"] < 4 or r["w"] < 4:
        r = k.rect(".sidebar .band") if kind == "col" else k.rect(".strip-lights")
    hover(r["x"] + r["w"] / 2, r["y"] + r["h"] / 2)
    time.sleep(0.15)


def settle(pred, within=3.0):
    end = time.time() + within
    last = None
    while time.time() < end:
        try:
            last = pred()
        except Exception:
            last = None
        if last:
            return last
        time.sleep(0.03)
    return last


SERIAL = [0]


def fresh(n, names=None):
    """n new tabs with titles, the first in front; the ones before closed."""
    old = ids()
    made = []
    for i in range(n):
        SERIAL[0] += 1
        name = (names[i] if names else f"Tab number {SERIAL[0]}")
        b.cmd("tab.new", url=f"data:text/html,<title>{name}</title>{name}")
        made.append(name)
    b.wait_for(lambda: all(any(x.get("title") == m for x in tabs()) for m in made), within=15, what=f"{n} tabs")
    got = [next(x["id"] for x in tabs() if x.get("title") == m) for m in made]
    # (an empty tab is taken over by the first page rather than kept)
    old = [i for i in old if i not in got]
    # Groups go whole (a grouped tab closed is only put away).
    for g in b.window().get("groups") or []:
        b.cmd("group.close", id=g["id"])
    if old:
        b.cmd("tab.closeMany", ids=old)
        b.wait_for(lambda: not any(i in ids() for i in old), within=10, what="the old tabs gone")
    b.cmd("tab.select", id=got[0])
    b.wait_for(lambda: live() == got[0], within=5, what="the first in front")
    time.sleep(0.7)
    return got


def wait_tab_gone(i, what):
    return settle(lambda: tab(i) is None, within=4)


def picks_at_once(kind, where, i):
    """1: a click at once where the cross would be, on a tab you aren't on."""
    away(kind)
    x, y = spot(kind, i)
    click(x, y)
    got = settle(lambda: live() == i, within=3)
    t.ok(got and tab(i) is not None, f"{where}: a click at once where the cross would be, on a tab you aren't on, picks it and it stays open ({'open' if tab(i) else 'closed'}, in front {live() == i})")
    return x, y


def waits_then_closes(kind, where, i, close=True):
    """2: the pointer stays half a second: the cross, 20 wide round its disc; it closes."""
    away(kind)
    x, y = spot(kind, i)
    hover(x, y)
    t0 = time.time()
    early = cross(kind, i)
    if time.time() - t0 < DWELL * 0.6:
        t.ok(early and not early["shown"], f"{where}: as the pointer comes onto a tab you aren't on, no cross ({early})")
    time.sleep(DWELL + 0.25)
    c = cross(kind, i)
    t.ok(c and c["shown"], f"{where}: after half a second on it, the cross ({c})")
    t.ok(c and c["shown"] and k.near(c["w"], 20) and k.near(c["discW"], 15, 0.6) and k.near(c["disc"], 7 if kind == "col" else 7.5, 0.6),
         f"{where}: its reach 20 wide, the disc of 15 where it was ({c})")
    if close:
        press(x, y)
        t.ok(wait_tab_gone(i, "closed"), f"{where}: …and it closes")
    return x, y


def live_at_once(kind, where):
    """3: the tab you're on, with its title: the cross at once."""
    i = live()
    away(kind)
    x, y = spot(kind, i)
    hover(x, y)
    c = cross(kind, i)
    t.ok(c and c["shown"], f"{where}: on the tab you're on the cross is there at once ({c})")
    press(x, y)
    t.ok(wait_tab_gone(i, "closed"), f"{where}: …and closes it")


def in_a_row(kind, where, first):
    """4: three closes in a row, the pointer still; then another tab waits again."""
    watch_arrivals()
    away(kind)
    x, y = spot(kind, first)
    hover(x, y)
    time.sleep(DWELL + 0.25)
    closed = []
    for n in range(3):
        # A tab still open and not closed already (one on its way out may still be drawn),
        # come to rest with its cross under the pointer (slow machines slide slowly).
        u = settle(lambda: (lambda g: g if g and g["shown"] and g["on"] and g["id"] not in closed and tab(g["id"]) else None)(under(x, y)), within=4)
        if not u:
            t.ok(False, f"{where}: close {n + 1} in a row: a cross under the still pointer ({under(x, y)})")
            return
        if n:
            # Seen coming (or, with no enter at all, shown only by the run).
            quick = u["came"] is not None and u["now"] - u["came"] < DWELL * 1000 * 0.9
            t.ok(quick or u["came"] is None, f"{where}: the tab that slid under the pointer has its cross without the wait ({round(u['now'] - u['came']) if u['came'] else 'no enter'} ms after it came)")
        k.js("window.__came = {}; return 1")
        press(x, y)
        if wait_tab_gone(u["id"], "closed"):
            closed.append(u["id"])
    t.ok(len(closed) == 3, f"{where}: three tabs closed one after another without moving the pointer ({len(closed)})")
    # Off the tabs and back to the very same point: the wait is back.
    away(kind)
    u = under(x, y)
    t.ok(u and u["id"] != live(), f"{where}: a tab you aren't on at that point ({u})")
    if u and u["id"] != live():
        hover(x, y)
        c = cross(kind, u["id"])
        press(x, y)
        got = settle(lambda: live() == u["id"], within=3)
        t.ok(c and not c["shown"] and got and tab(u["id"]) is not None,
             f"{where}: off the tabs and back to the same point, no cross at once: the click picks the tab there ({c})")
    # Another tab: the wait is back.
    others = [i for i in ids() if i != live() and not tab(i).get("pinID")]
    if others:
        o = others[-1]
        ox, oy = spot(kind, o)
        click(ox, oy)
        got = settle(lambda: live() == o, within=3)
        t.ok(got and tab(o) is not None, f"{where}: then on another tab, a click at once picks it, closes nothing")


def run_ends(where, first):
    """4b: after a close, a few pixels on into the next tab, or out onto the
    page and back (Windows' pointer only): that tab waits again."""
    away("col")
    r = rect("col", first)
    # Near the tab's bottom edge, so a short move crosses into the next one.
    x, y = r["x"] + r["w"] - DISC["col"], r["y"] + r["h"] - 1
    hover(x, y)
    time.sleep(DWELL + 0.25)
    press(x, y)
    if not wait_tab_gone(first, "closed"):
        t.ok(False, f"{where}: the first close, near the edge")
        return
    u = settle(lambda: (lambda g: g if g and g["shown"] and tab(g["id"]) else None)(under(x, y)), within=3)
    if u:
        settle(lambda: abs(rect("col", u["id"])["y"] - r["y"]) < 0.5, within=3)
    hover(x, y + 4)
    v = under(x, y + 4)
    t.ok(u and v and v["id"] != u["id"] and not v["shown"],
         f"{where}: after a close, 4 on into the next tab: its cross waits ({u and u['id'][:8]} then {v})")
    if REAL:
        p = k.rect(".window")
        hover(p["x"] + p["w"] * 0.7, p["y"] + p["h"] * 0.6)
        time.sleep(0.2)
        ids_now = [i for i in ids() if i != live()]
        target = v["id"] if v and v["id"] in ids_now else (ids_now[-1] if ids_now else None)
        if target:
            mx, my = middle("col", target)
            hover(mx, my)
            c = cross("col", target)
            t.ok(c and not c["shown"], f"{where}: after a close, out onto the page and back onto a tab: its cross waits ({c})")


def carry_hides(where):
    """A tab carried along the column: no cross under it (the carry's rule wins)."""
    i = live()
    away("col")
    x, y = middle("col", i)
    hover(x, y)
    held("down", x, y)
    for dy in (6, 12, 18):
        held("move", x, y + dy)
    time.sleep(0.2)
    seen = k.js("return { carrying: document.documentElement.classList.contains('carrying'),"
                " crosses: [...document.querySelectorAll('.sidebar .row .x')].filter(e => getComputedStyle(e).display !== 'none').length }")
    held("move", x, y)
    held("up", x, y)
    time.sleep(0.4)
    b.key("Escape")
    time.sleep(0.3)
    t.ok(seen and seen["carrying"] and seen["crosses"] == 0, f"{where}: carrying the tab you're on, no cross drawn ({seen})")


def just_outside(kind, where, i, from_end):
    """5: the cross out, a click just outside its 20 (inside the old 30) picks the tab."""
    away(kind)
    x, y = spot(kind, i)
    hover(x, y)
    time.sleep(DWELL + 0.25)
    c = cross(kind, i)
    ox, oy = spot(kind, i, from_end)
    hover(ox, oy)
    c2 = cross(kind, i)
    press(ox, oy)
    got = settle(lambda: live() == i, within=3)
    t.ok(c and c["shown"] and c2 and c2["shown"] and got and tab(i) is not None,
         f"{where}: {from_end} from the end, where the old 30 reached, the cross out: the click picks the tab ({c2}, open {tab(i) is not None})")


def middle_closes(kind, where, i):
    away(kind)
    x, y = middle(kind, i)
    click(x, y, button="middle")
    t.ok(wait_tab_gone(i, "middle"), f"{where}: middle-click closes a tab at once, as before")


def column(where, layout, roomy=False):
    print(f"- {where}")
    b.cmd("settings.set", id="tabs.layout", value=layout)
    b.cmd("settings.set", id="sidebar.roomy", value=roomy)
    time.sleep(0.8)
    got = fresh(8)
    picks_at_once("col", where, got[2])
    # the tab picked is in front now: the next one still waits
    waits_then_closes("col", where, got[3])
    live_at_once("col", where)
    got = fresh(8)
    in_a_row("col", where, got[2])
    got = fresh(6)
    run_ends(where, got[2])
    carry_hides(where)
    got = fresh(5)
    just_outside("col", where, got[2], 27)
    # (3: the column's edge, its grip, takes the last 2 of a row on the left)
    just_outside("col", where, got[3], 3)
    middle_closes("col", where, got[4])


def group_and_picks():
    where = "column, a group"
    print(f"- {where}")
    got = fresh(5)
    b.cmd("group.new", ids=got[1:3])
    b.wait_for(lambda: all(tab(i).get("groupID") for i in got[1:3]), within=5, what="grouped")
    time.sleep(0.8)
    away("col")
    x, y = spot("col", got[2])
    click(x, y)
    ok = settle(lambda: live() == got[2], within=3)
    t.ok(ok and tab(got[2]) and not tab(got[2]).get("asleep"), f"{where}: a click at once where the minus would be picks the tab, nothing put away ({tab(got[2])})")
    b.cmd("tab.select", id=got[0])
    time.sleep(0.4)
    c = None
    away("col")
    hover(*spot("col", got[1]))
    time.sleep(DWELL + 0.25)
    c = cross("col", got[1])
    t.ok(c and c["shown"], f"{where}: after the wait the minus is there ({c})")
    press(*spot("col", got[1]))
    t.ok(settle(lambda: tab(got[1]) is None or tab(got[1]).get("asleep"), within=3), f"{where}: …and puts it away")

    where = "column, picked among others"
    print(f"- {where}")
    got = fresh(5)
    b.cmd("tab.pick", id=got[2], mode="toggle")
    b.wait_for(lambda: b.ui("document.querySelectorAll('.row.picked').length") >= 2, within=5, what="drawn picked")
    away("col")
    x, y = spot("col", got[2])
    click(x, y)
    time.sleep(0.6)
    t.ok(all(tab(i) for i in got[:3]), f"{where}: a click at once where the cross would be closes none of them ({[bool(tab(i)) for i in got[:3]]})")
    b.cmd("tab.select", id=got[0])
    time.sleep(0.3)
    b.cmd("tab.pick", id=got[2], mode="toggle")
    b.wait_for(lambda: b.ui("document.querySelectorAll('.row.picked').length") >= 2, within=5, what="drawn picked again")
    away("col")
    hover(x, y)
    time.sleep(DWELL + 0.25)
    press(x, y)
    t.ok(settle(lambda: tab(got[0]) is None and tab(got[2]) is None, within=4), f"{where}: after the wait its cross closes all of them, as before")


def split(kind, where):
    print(f"- {where}")
    got = fresh(5)
    b.cmd("tab.select", id=got[1])
    time.sleep(0.3)
    b.cmd("split.pair", id=got[2], side="right", target=got[1])
    b.wait_for(lambda: b.ui(f"document.querySelectorAll('{'.row' if kind == 'col' else '.strip-tab'}.in-pair').length") >= 2, within=8, what="the pair drawn")
    b.cmd("tab.select", id=got[0])
    time.sleep(0.8)
    away(kind)
    x, y = spot(kind, got[2])
    click(x, y)
    ok = settle(lambda: live() == got[2], within=3)
    t.ok(ok and tab(got[2]) and tab(got[1]), f"{where}: a click at once where the cross would be, on a page of the split, picks it, both stay (in front {live() == got[2]}, open {bool(tab(got[2]))} {bool(tab(got[1]))}, under {under(x, y)}, ids {got[:3]}, live {live()})")
    other = got[1] if live() != got[1] else got[3]
    away(kind)
    hover(*spot(kind, other))
    time.sleep(DWELL + 0.25)
    c = cross(kind, other)
    t.ok(c and c["shown"], f"{where}: after the wait its cross is there ({c})")


def strip_wide():
    where = "across the top"
    print(f"- {where}")
    b.cmd("settings.set", id="tabs.layout", value="top")
    b.wait_for(lambda: b.ui("!!document.querySelector('.tabbar')"), within=5, what="the strip")
    time.sleep(0.8)
    got = fresh(4)
    picks_at_once("top", where, got[2])
    waits_then_closes("top", where, got[3])
    live_at_once("top", where)
    got = fresh(6)
    in_a_row("top", where, got[1])
    got = fresh(4)
    just_outside("top", where, got[2], 27.5)
    just_outside("top", where, got[3], 2.5)
    middle_closes("top", where, got[1])


def strip_narrow():
    where = "across the top, narrow tabs with no title"
    print(f"- {where}")
    got = fresh(16, names=[f"N{i}" for i in range(16)])
    narrow = b.ui(f"document.querySelector(\"{SEL['top'].format(got[0])}\").classList.contains('titled')")
    t.ok(narrow is False, f"{where}: tabs down to their mark ({narrow})")
    # The tab you're on: its cross, over its mark, only after the wait.
    away("top")
    x, y = middle("top", got[0])
    hover(x, y)
    t0 = time.time()
    early = cross("top", got[0])
    if time.time() - t0 < DWELL * 0.6:
        t.ok(early and not early["shown"], f"{where}: on the tab you're on, no cross over its mark as the pointer comes ({early})")
    press(x, y)
    time.sleep(0.5)
    t.ok(tab(got[0]) is not None, f"{where}: a click at once in the middle of the tab you're on doesn't close it")
    b.key("Escape")
    time.sleep(0.5)
    away("top")
    x, y = middle("top", got[0])
    hover(x, y)
    time.sleep(DWELL + 0.25)
    c = cross("top", got[0])
    t.ok(c and c["shown"] and k.near(c["w"], 20), f"{where}: after the wait, the cross over its mark, 20 wide ({c})")
    press(x, y)
    t.ok(wait_tab_gone(got[0], "closed"), f"{where}: …and it closes")
    # A tab you aren't on: no cross ever, a click picks it.
    o = got[5]
    away("top")
    x, y = middle("top", o)
    click(x, y)
    ok = settle(lambda: live() == o, within=3)
    t.ok(ok and tab(o) is not None, f"{where}: a click on a tab you aren't on picks it")


b.use("tabs-close-misclick")
b.launch(*k.FRAMES, env={"SEARCH_LOOK": "light"})
time.sleep(0.8)
WID = b.call({"do": "tabs.state"})["windows"][0]["id"]
work = b.call({"do": "window.frame", "window": WID})["frame"]["workArea"]
b.call({"do": "window.place", "visual": True, "x": work["x"] + 30, "y": work["y"] + 20,
        "width": min(1100, work["width"] - 60), "height": min(760, work["height"] - 40)})
time.sleep(0.6)
if REAL:
    b.call({"do": "window.top", "on": True})
    b.call({"do": "window.focus", "window": WID})
    FRAME["f"] = b.call({"do": "window.frame", "window": WID})["frame"]
    user32.SetForegroundWindow(ctypes.c_void_p(FRAME["f"]["hwnd"]))
    time.sleep(0.4)
print(f"  ({'Windows pointer' if REAL else 'bench pointer, window out of sight'})")

try:
    column("column on the left", "left")
    group_and_picks()
    split("col", "column, a split")
    column("column on the right", "right")
    column("column on the left, Roomier tabs", "left", roomy=True)
    b.cmd("settings.set", id="sidebar.roomy", value=False)
    strip_wide()
    split("top", "across the top, a split")
    strip_narrow()
except Exception as error:
    import traceback
    traceback.print_exc()
    t.ok(False, f"stopped: {error}")

errors = b.state().get("errors") or []
t.ok(not errors, f"no errors in the main process ({errors[:3]})")
if REAL:
    try:
        b.call({"do": "window.top", "on": False})
    except Exception:
        pass
b.quit()
t.done()
