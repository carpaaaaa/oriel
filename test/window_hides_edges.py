#!/usr/bin/env python3
"""Hide the column until the pointer reaches the edge (sidebar.hides, studio/01 §5.29-§5.30) and a
window drawn by Oriel (§1.12): the window still moves and resizes as with the column in sight.
Reported on 1 Dec 2026 (Oriel 0.1.37, Windows 11, tabs on the left): with the setting on, the strip
with the window's buttons came down at the top but the window could neither be dragged nor resized.

- the page fills the window, but stops short of the grips just inside its edges (4), which a page
  covering them took away, while the window can be resized (free or snapped; maximized it fills it);
- the strip that comes down at the top moves the window, a double click on it maximizes, and it
  carries the top grips (it lies over them);
- the column out at the edge still comes, carries the grips of the edge it lies on, and its empty
  place moves the window.

    npm run build && python3 test/window_hides_edges.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b  # noqa: E402
import tabs_kit as k  # noqa: E402

t = b.T()
k.world("window-hides-edges", **{"sidebar.hides": True})
k.launch()


def frame():
    return b.call({"do": "window.frame"})["frame"]


def edges():
    return b.call({"do": "window.edges"})


def asked():
    return frame()["asked"]


def within(r, x, y):
    return r and r["x"] <= x < r["x"] + r["width"] and r["y"] <= y < r["y"] + r["height"]


def mouse(x, y, **kw):
    return b.call({"do": "mouse", "x": x, "y": y, **kw})


def drag(x, y):
    """A press on the overlay's view, a few moves with the button held, a release."""
    mouse(x, y, phase="down")
    for dx, dy in ((3, 1), (10, 5), (30, 15)):
        mouse(x + dx, y + dy, phase="move")
        time.sleep(0.02)
    mouse(x + 30, y + 15, phase="up")
    time.sleep(0.15)


def overlay_edge(x, y):
    return b.ui(f"(() => {{ const e = document.elementFromPoint({x}, {y}); return e?.dataset?.edge ?? (e ? 'el:' + e.className : 'none') }})()", root="overlay")


def place():
    b.call({"do": "window.place", "x": 200, "y": 150, "width": 1000, "height": 640, "visual": True})
    time.sleep(0.3)


try:
    place()
    b.cmd("tab.new", url=k.url("page"))
    b.wait_for(lambda: frame()["pages"] and b.window()["sidebar"]["folded"], what="a page, the column folded")
    time.sleep(0.7)
    f = frame()
    B, V = f["bounds"], f["visual"]
    vx, vy = V["x"] - B["x"], V["y"] - B["y"]
    t.ok(f["state"] == "free", "a free window")

    # 1. Every edge keeps the grip just inside it.
    at = {"top": (vx + 400, vy + 2), "left": (vx + 2, vy + 300), "right": (vx + V["width"] - 3, vy + 300),
          "bottom": (vx + 400, vy + V["height"] - 3), "top-left": (vx + 2, vy + 2), "bottom-right": (vx + V["width"] - 3, vy + V["height"] - 3)}
    for edge, (x, y) in at.items():
        covered = any(within(p["rect"], x, y) for p in f["pages"])
        there = b.ui(f"document.elementFromPoint({x}, {y})?.dataset?.edge ?? null")
        t.ok(not covered and there == edge, f"folded: the {edge} grip just inside the edge is in reach (page over it: {covered}, there: {there})")

    # 2. The strip that comes down at the top. (Windows' move loop starts from the real pointer,
    # which is elsewhere in a test: the window is put back after each drag.)
    def strip():
        b.call({"do": "window.pointer", "x": V["x"] + 400, "y": V["y"] + 1})
        return b.wait_for(lambda: (e := edges())["reveal"] and e["region"]["height"] and e, what="the strip down")

    strip()
    n = len(asked())
    drag(vx + 300, vy + 22)
    t.ok("move" in asked()[n:], f"dragging the strip that came down moves the window ({asked()[n:]})")
    place()
    e = strip()
    t.ok(overlay_edge(400, 1) == "top", "the strip carries the top grip along its top")
    t.ok(overlay_edge(1, 1) == "top-left" and overlay_edge(1, 30) == "left", "and the corner, and the side under it")
    n = len(asked())
    mouse(e["region"]["x"] + 400, e["region"]["y"] + 1, phase="down")
    mouse(e["region"]["x"] + 400, e["region"]["y"] + 1, phase="up")
    time.sleep(0.15)
    t.ok("resize top" in asked()[n:], f"a press on it resizes the window from the top ({asked()[n:]})")

    # 3. A double click on the strip maximizes; maximized, the page fills the window and the strip still moves it.
    mouse(vx + 300, vy + 22, clicks=1)
    mouse(vx + 300, vy + 22, clicks=2)
    m = None
    try:
        m = b.wait_for(lambda: (x := frame())["state"] == "maximized" and x, within=4, what="maximized")
    except AssertionError:
        pass
    t.ok(bool(m), "a double click on the strip maximizes the window")
    if m:
        def to_edges():
            x = frame()
            return all(p["rect"]["width"] >= x["visual"]["width"] - 1 for p in x["pages"])

        full = None
        try:
            full = b.wait_for(to_edges, within=3, what="the page to the edges")
        except AssertionError:
            pass
        t.ok(bool(full), f"maximized, the page fills the window to its edges ({frame()['pages']})")
        mx, my = m["visual"]["x"] - m["bounds"]["x"], m["visual"]["y"] - m["bounds"]["y"]
        b.call({"do": "window.pointer", "x": m["visual"]["x"] + 400, "y": m["visual"]["y"] + 300})
        time.sleep(0.5)
        b.call({"do": "window.pointer", "x": m["visual"]["x"] + 400, "y": m["visual"]["y"] + 1})
        b.wait_for(lambda: edges()["reveal"], what="the strip down, maximized")
        n = len(asked())
        drag(mx + 300, my + 22)
        t.ok("move" in asked()[n:], "dragging the strip of a maximized window moves it (back to its size under the pointer)")
        b.call({"do": "window.pointer"})
        if frame()["state"] == "maximized":
            b.cmd("window.maximize")
    place()

    # 3b. Reported on 4 Dec 2026 (Oriel 0.1.41): restored from maximized with the strip down, the strip
    # stuck out of the window on both sides, as wide as the window with its clear margin round it.
    # The strip (and the column out) follow the window as people see it, never its margin.
    before = frame()["visual"]
    b.cmd("window.maximize")
    m = b.wait_for(lambda: (x := frame())["state"] == "maximized" and x, within=4, what="maximized again")
    b.call({"do": "window.pointer", "x": m["visual"]["x"] + 400, "y": m["visual"]["y"] + 1})
    b.wait_for(lambda: edges()["reveal"], what="the strip down, maximized")
    # Restore Down from the strip: the pointer stays just over where the window comes back, so the strip stays down.
    b.call({"do": "window.pointer", "x": before["x"] + 400, "y": before["y"] - 20})
    b.cmd("window.maximize")
    f = b.wait_for(lambda: (x := frame())["state"] == "free" and x, within=4, what="restored")
    time.sleep(0.4)
    B, V = f["bounds"], f["visual"]
    want_x, want_w = V["x"] - B["x"], V["width"]

    def strip_fits():
        e = edges()
        r = e["region"]
        return e["reveal"] and abs(r["x"] - want_x) <= 1 and abs(r["width"] - want_w) <= 1 and r

    fits = None
    try:
        fits = b.wait_for(strip_fits, within=2, what="the strip as wide as the window")
    except AssertionError:
        pass
    t.ok(bool(fits), f"restored with the strip down: the strip as wide as the window, not its margin ({edges()['region']}, window at {want_x} wide {want_w})")
    b.call({"do": "window.pointer"})
    time.sleep(0.3)

    # The column out over the page, maximized, then restored: it keeps to the window's height.
    b.cmd("window.maximize")
    m = b.wait_for(lambda: (x := frame())["state"] == "maximized" and x, within=4, what="maximized for the column")
    b.call({"do": "window.pointer", "x": m["visual"]["x"] + 1, "y": m["visual"]["y"] + 300})
    b.wait_for(lambda: (e := edges())["peek"] and e["region"]["width"] and e, what="the column out, maximized")
    b.call({"do": "window.pointer", "x": before["x"] + 20, "y": before["y"] + 300})
    b.cmd("window.maximize")
    f = b.wait_for(lambda: (x := frame())["state"] == "free" and x, within=4, what="restored, column out")
    time.sleep(0.4)
    B, V = f["bounds"], f["visual"]
    r = edges()["region"]
    t.ok(edges()["peek"], "restored with the pointer over it, the column stays out")
    if edges()["peek"]:
        t.ok(abs(r["y"] - (V["y"] - B["y"])) <= 1 and r["height"] <= V["height"] + 1 and r["x"] >= V["x"] - B["x"] - 1,
             f"restored with the column out: the column inside the window ({r}, window {V}, bounds {B})")
    b.call({"do": "window.pointer"})
    time.sleep(0.4)
    place()

    # 4. The column out at the edge.
    f = frame()
    b.call({"do": "window.pointer", "x": f["visual"]["x"] + 1, "y": f["visual"]["y"] + 300})
    p = b.wait_for(lambda: (e := edges())["peek"] and e["region"]["width"] and e, what="the column out")
    t.ok(bool(p), "the pointer at the edge still brings the column out")
    t.ok(overlay_edge(1, 300) == "left", "the column out carries the grip of the edge it lies on")
    n = len(asked())
    drag(p["region"]["x"] + 120, p["region"]["y"] + round(p["region"]["height"] * 0.6))
    t.ok("move" in asked()[n:], "dragging the column's empty place moves the window")
    b.call({"do": "window.pointer", "x": f["visual"]["x"] + 600, "y": f["visual"]["y"] + 300})
    time.sleep(0.6)
    b.call({"do": "window.pointer"})

    # 5. The column out for good (Ctrl+S): as always.
    b.cmd("sidebar.toggle")
    b.wait_for(lambda: not b.window()["sidebar"]["folded"], what="unfolded")
    time.sleep(0.6)
    f = frame()
    for edge in ("top", "left"):
        x, y = at[edge]
        there = b.ui(f"document.elementFromPoint({x}, {y})?.dataset?.edge ?? null")
        t.ok(there == edge and not any(within(q["rect"], x, y) for q in f["pages"]), f"column in sight: the {edge} grip as always ({there})")
    errors = b.state().get("errors") or []
    t.ok(not errors, f"no errors in the main process ({errors[:2]})")

    # 6. Windows' own frame (window.nativeFrame): Windows resizes it; the strip that comes down is a
    # title bar Windows moves (its hit test says caption there, as on the band with the column in sight).
    if b.IS_WIN:
        import ctypes
        b.quit()
        k.world("window-hides-native", **{"sidebar.hides": True})
        b.launch(env={"SEARCH_FRAME": "native"})
        time.sleep(0.6)
        b.call({"do": "window.place", "x": 200, "y": 150, "width": 900, "height": 560})
        b.cmd("tab.new", url=k.url("page"))
        b.wait_for(lambda: frame()["pages"], what="a page")
        time.sleep(0.8)
        f = frame()
        s, v = f["scale"], f["visual"]
        send = ctypes.windll.user32.SendMessageW
        send.restype = ctypes.c_ssize_t
        send.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]

        def hit(x, y):
            px, py = round((v["x"] + x) * s), round((v["y"] + y) * s)
            return send(f["handle"], 0x84, 0, ((py & 0xFFFF) << 16) | (px & 0xFFFF))

        t.ok(hit(300, 20) == 1, f"native frame, folded: the page under the top, as before ({hit(300, 20)})")
        b.call({"do": "window.pointer", "x": v["x"] + 400, "y": v["y"] + 1})
        b.wait_for(lambda: edges()["reveal"], what="the strip down")
        time.sleep(0.4)
        t.ok(hit(300, 20) == 2, f"the strip that comes down moves the window: Windows calls it a caption ({hit(300, 20)})")
        t.ok(hit(300, 3) == 12 and hit(-4, 300) == 10, f"and Windows resizes it from its edges ({hit(300, 3)}, {hit(-4, 300)})")
        b.call({"do": "window.pointer"})
except Exception as error:
    import traceback
    traceback.print_exc()
    t.ok(False, f"ran to the end ({error})")
t.done()
