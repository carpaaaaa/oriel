#!/usr/bin/env python3
"""Maximized with a taskbar that hides itself (studio/01 §1.12), in a hidden world.

Reported on 4 Dec 2026 (Oriel 0.1.41, Windows 11, 2560 x 1440 at 100%, taskbar at the bottom,
Automatically hide the taskbar on): maximized, a line of a pixel or two under the window showed
what was behind it. Chromium keeps a really maximized frameless window's client area 2 px short of
a hidden taskbar's edge, and puts back any other size; a window drawn transparent left that line
empty. On that screen the window is now maximized by its bounds and covers it; restored, it comes
back to its own size, and maximizing again does the same. With the taskbar shown, as before.

The test hides the taskbar for its run and puts it back as it was.

    npm run build && python3 test/window_max_autohide.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b  # noqa: E402

t = b.T()

if not b.IS_WIN:
    print("skip: Windows only (a taskbar that hides itself)")
    t.done()
    sys.exit(0)

import ctypes  # noqa: E402
from ctypes import wintypes  # noqa: E402


class APPBARDATA(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uCallbackMessage", wintypes.UINT),
                ("uEdge", wintypes.UINT), ("rc", wintypes.RECT), ("lParam", ctypes.c_ssize_t)]


shell32 = ctypes.windll.shell32
shell32.SHAppBarMessage.restype = ctypes.c_size_t
shell32.SHAppBarMessage.argtypes = [wintypes.DWORD, ctypes.POINTER(APPBARDATA)]
ABM_GETSTATE, ABM_SETSTATE, ABS_AUTOHIDE = 4, 10, 1


def bar_state():
    d = APPBARDATA(cbSize=ctypes.sizeof(APPBARDATA))
    return int(shell32.SHAppBarMessage(ABM_GETSTATE, ctypes.byref(d)))


def set_bar(state):
    d = APPBARDATA(cbSize=ctypes.sizeof(APPBARDATA))
    d.hWnd = ctypes.windll.user32.FindWindowW("Shell_TrayWnd", None)
    d.lParam = state
    shell32.SHAppBarMessage(ABM_SETSTATE, ctypes.byref(d))


def busy():
    """The shell's notification state (SHQueryUserNotificationState): 2 = a full-screen app."""
    q = ctypes.c_int(0)
    ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(q))
    return q.value


def frame():
    return b.call({"do": "window.frame"})["frame"]


def settle(pred, what, within=6):
    try:
        return b.wait_for(pred, within=within, what=what)
    except AssertionError:
        return None


def reaches(f):
    c, m = f.get("client"), f.get("monitor")
    return f["state"] == "maximized" and c and m and abs(c["bottom"] - m["monitor"]["bottom"]) <= 0 and f


was = bar_state()
try:
    set_bar(was | ABS_AUTOHIDE)
    time.sleep(1.5)
    t.ok(bar_state() & ABS_AUTOHIDE, f"the taskbar hides itself for the test (state {bar_state()})")
    b.use("window-max-autohide")
    b.launch()
    b.call({"do": "window.place", "x": 60, "y": 60, "width": 800, "height": 520, "visual": True})
    time.sleep(0.6)
    f = frame()
    tb = f.get("taskbar") or {}
    print(f"  taskbar {tb}, monitor {f.get('monitor')}")
    t.ok(tb.get("autoHide") and tb.get("edge") == "bottom", f"Oriel sees the hidden taskbar at the bottom ({tb})")
    free = f["bounds"]

    for round_ in (1, 2):
        b.cmd("window.maximize")
        m = settle(lambda: reaches(frame()), f"maximized, down to the screen's bottom ({round_})")
        f = frame()
        c, mon = f.get("client"), f.get("monitor")
        t.ok(bool(m), f"maximized ({round_}): the window reaches the screen's bottom, no line under it (client {c}, monitor {mon and mon['monitor']}, fixes {f.get('fixes')})")
        t.ok(c and abs(c["left"] - mon["monitor"]["left"]) <= 0 and abs(c["right"] - mon["monitor"]["right"]) <= 0 and abs(c["top"] - mon["monitor"]["top"]) <= 0,
             f"maximized ({round_}): and covers the rest of it exactly ({c})")
        t.ok(f["state"] == "maximized", f"maximized ({round_}): Oriel takes it for maximized, buttons and all ({f['state']})")
        print(f"  shell notification state while maximized: {busy()}")
        time.sleep(0.6)
        t.ok(frame()["state"] == "maximized" and reaches(frame()), f"maximized ({round_}): it stays so ({frame().get('client')}, fixes {frame().get('fixes')})")
        b.cmd("window.maximize")
        r = settle(lambda: (x := frame())["state"] == "free" and x, f"restored ({round_})")
        t.ok(bool(r) and abs(r["bounds"]["width"] - free["width"]) <= 2 and abs(r["bounds"]["height"] - free["height"]) <= 2,
             f"Restore Down ({round_}): back to its own size ({r and r['bounds']}, was {free})")

    # The taskbar shown again: maximized, the work area as before (nothing stretched).
    set_bar(was & ~ABS_AUTOHIDE)
    time.sleep(1.5)
    b.cmd("window.maximize")
    m = settle(lambda: (x := frame())["state"] == "maximized" and x, "maximized, taskbar shown")
    f = frame()
    c, mon = f.get("client"), f.get("monitor")
    t.ok(c and mon and c["bottom"] <= mon["work"]["bottom"] + 1, f"taskbar always shown: the window stops at the work area ({c}, work {mon and mon['work']})")
    errors = b.state().get("errors") or []
    t.ok(not errors, f"no errors in the main process ({errors[:2]})")
except Exception as error:
    import traceback
    traceback.print_exc()
    t.ok(False, f"ran to the end ({error})")
finally:
    set_bar(was)
    try:
        b.quit()
    except Exception:
        pass
t.done()
