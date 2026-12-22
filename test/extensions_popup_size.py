#!/usr/bin/env python3
"""The size of an extension's popup, as Chrome gives it (studio/04 §2.4).

In Chrome a popup is as big as its page from the page's first look at itself:
a script that reads the window's width when it starts reads the final one.
Proton Pass does, and keeps what it read: opened at the smallest size and
sized a moment later, its popup stayed a strip 25 wide (a user's report,
22 Dec 2026)."""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b

# Proton Pass's popup page (1.46.0) in short: the size in two variables, and a
# script that writes the window's own size into them when they differ.
VARS = "<style>:root{--w:600px;--h:430px} html,body{margin:0;width:var(--w)!important;height:var(--h)!important} main{height:430px}</style>"
LOCK = """
const seen = window.seen = []
const root = document.documentElement
const lock = () => {
  const { clientWidth: w, clientHeight: h } = root
  seen.push([w, h])
  if (Math.abs(w - parseInt(getComputedStyle(root).getPropertyValue('--w'))) > 1) {
    root.style.setProperty('--w', w + 'px')
    root.style.setProperty('--h', h + 'px')
  }
}
"""
POPUPS = {
    "locks at once": (VARS + "<main>x</main>", LOCK + "lock(); addEventListener('resize', lock)", (600, 430)),
    "locks after asking for its tab": (VARS + "<main>x</main>", LOCK + """
      chrome.tabs.getCurrent().then(() => chrome.tabs.query({ active: true, currentWindow: true })).then(() => {
        lock(); addEventListener('resize', lock)
      })""", (600, 430)),
    "fills its window": ("<style>html,body{margin:0;height:100%} main{width:300px;height:200px}</style><main>x</main>", "", (300, 200)),
    "drawn by its script": ("<style>body{margin:0}</style><main></main>",
                            "setTimeout(() => { document.querySelector('main').style.cssText = 'width:420px;height:500px' }, 300)", (420, 500)),
    "gets smaller": ("<style>body{margin:0} main{width:500px;height:400px}</style><main></main>",
                     "setTimeout(() => { document.querySelector('main').style.cssText = 'width:320px;height:180px' }, 300)", (320, 180)),
    # Empty but for its margins: never a tiny box first.
    "drawn a moment after": ("<main></main>", "document.querySelector('main').style.cssText = 'width:284px;height:184px'", (300, 200)),
    "bigger than Chrome allows": ("<style>body{margin:0} main{width:1200px;height:900px}</style><main></main>", "", (800, 600)),
}

# Each script counts the times it ran: once for each time the popup opened,
# though the page is loaded twice to be measured.
COUNT = "localStorage.runs = Number(localStorage.runs || 0) + 1; localStorage.history = history.length;"

b.use("extensions-popup-size")
b.launch()
t = b.T()
folder = Path(tempfile.mkdtemp(prefix="oriel-popups-"))
pop = lambda: b.call({"do": "extensions.popup"})
press = lambda id: b.ui(f"document.querySelector(\".ext-button[data-ext='{id}']\").click()")

for n, (name, (html, js, want)) in enumerate(POPUPS.items()):
    d = folder / f"popup-{n}"
    d.mkdir()
    (d / "manifest.json").write_text(json.dumps({"manifest_version": 3, "name": f"Popup {n}", "version": "1.0", "action": {"default_popup": "popup.html"}}))
    (d / "popup.html").write_text(f"<!doctype html><html><head><meta charset=utf-8><title>{name}</title></head><body>{html}<script src=popup.js defer></script></body></html>")
    (d / "popup.js").write_text(COUNT + js)
    (d / "page.html").write_text("<!doctype html><title>page</title><script src=popup.js></script>")
    id = b.call({"do": "extensions.loadUnpacked", "path": str(d)})["id"]
    b.cmd("ext.pin", id=id, pinned=True)
    b.wait_for(lambda: b.ui(f"!!document.querySelector(\".ext-button[data-ext='{id}']\")"), what="button")
    # The first time, and again: the second opens knowing the first one's size.
    for runs, time_ in enumerate(("first", "again", "with its script in a tab too"), 1):
        if runs == 3:
            # The same script, already read by a page of the extension that stays.
            b.cmd("tab.new", url=f"chrome-extension://{id}/page.html")
            b.wait_for(lambda: b.active()["title"] == "page", what="page")
            runs = 4
        pressed = time.time()
        press(id)
        b.wait_for(lambda: pop().get("shown"), within=8, what=f"popup ({name})")
        took = time.time() - pressed
        # Never by the 5 s it has at most: that is a page which couldn't draw.
        t.ok(took < 4, f"{name}, {time_}: it opens without waiting ({took:.1f} s)")
        time.sleep(0.9)
        p = pop()
        got = (p["bounds"]["width"], p["bounds"]["height"])
        seen = b.call({"do": "extensions.popupEval", "js": "JSON.stringify(window.seen || null)"})["value"]
        # The window of the test can be shorter than the tallest popup.
        t.ok(got == want or (got[0] == want[0] and p["size"]["height"] == want[1]), f"{name}, {time_}: {want[0]} x {want[1]} (got {got[0]} x {got[1]}, the page read {seen})")
        if want == (600, 430):
            first = json.loads(seen)[0]
            t.ok(first == list(want), f"{name}, {time_}: the page's first look finds it so ({first})")
        ran = json.loads(b.call({"do": "extensions.popupEval", "js": "JSON.stringify([Number(localStorage.runs), Number(localStorage.history)])"})["value"])
        t.ok(ran == [runs, 1], f"{name}, {time_}: its script ran once, nothing to go back to ({ran})")
        press(id)
        b.wait_for(lambda: not pop()["open"], within=5, what="closed")
        time.sleep(0.2)
    # The column's foot has room for a few buttons only.
    b.cmd("ext.pin", id=id, pinned=False)
t.done()
