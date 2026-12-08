#!/usr/bin/env python3
"""WebUSB (reported 7 Dec 2026: the NumWorks Workshop and Arduino tools
loaded in Oriel, but no chooser came up and the connection failed, where
Chrome, Edge and Brave connect). Search on the Mac has no WebUSB (WebKit);
Oriel adds it as Chrome has it (settings/usb.ts).

Test machines have no USB device, so: navigator.usb is there on a secure
page; requestDevice() raises Oriel's chooser over the page, which says no
devices; Cancel rejects with NotFoundError, as Chrome; the chooser goes
when the tab is left, closed or goes elsewhere. Made-up devices plugged in
and out of a waiting chooser (bench usb.fake) show the list update and the
Connect path: the device is kept for the site, the device permission
handler allows it (and nothing else), after a restart too, and Settings ›
Privacy lists it with Remove; a private tab keeps nothing. Chromium itself
doesn't know a made-up device, so the page still hears NotFoundError after
Connect: that a real device opens is shown only with one."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b
import settings_web as web

server, origin = web.start()
web.PAGES["/usb"] = """<title>usb</title><body>usb<script>
window.ask = () => {
  window.said = null
  // A vendor no one makes: no real device matches, on any machine.
  navigator.usb.requestDevice({ filters: [{ vendorId: 0xfff1 }] })
    .then(d => window.said = 'device ' + d.productName, e => window.said = e.name)
}
</script></body>"""
web.PAGES["/other"] = "<title>other</title><body>other</body>"

WORLD = "settings-usb"
b.use(WORLD)
b.launch()
t = b.T()


def ev(tab, js):
    for _ in range(20):
        try:
            return b.ev(tab, js)
        except RuntimeError as e:
            if "has no page" not in str(e):
                raise
            time.sleep(0.25)
    return b.ev(tab, js)


def chooser(win=None):
    w = b.window() if win is None else next(x for x in b.state()["windows"] if x["windowID"] == win)
    return (w.get("settings") or {}).get("usb")


def overlay(js):
    return b.ui(js, root="overlay")


def last_answer():
    return (b.call({"do": "usb.state"})["chosen"] or [{}])[-1].get("answer")


def open_page(url=None):
    b.cmd("tab.new", url=url or origin + "/usb")
    b.wait_for(lambda: b.active()["title"] == "usb", what="the usb page")
    time.sleep(0.4)
    return b.active()["id"]


def asks(tab):
    ev(tab, "ask(); 1")
    b.wait_for(chooser, what="the chooser")
    b.wait_for(lambda: overlay("document.querySelector('.uc-text')?.textContent"), what="the chooser drawn")


NUMWORKS = {"deviceId": "fake-numworks", "vendorId": 0x0483, "productId": 0xA291, "serialNumber": "SN-1", "productName": "NumWorks Calculator"}
NAMELESS = {"deviceId": "fake-nameless", "vendorId": 0x1234, "productId": 0x5678}

page = open_page()

# 1. navigator.usb on a secure page.
t.ok(ev(page, "isSecureContext && typeof navigator.usb?.requestDevice === 'function'"), "navigator.usb is there on a secure page")
t.ok(ev(page, "navigator.usb.getDevices().then(d => d.length)") == 0, "getDevices: nothing allowed yet")

# 2. requestDevice raises the chooser, which says there are none.
asks(page)
w = b.window()
t.ok(w["overlay"]["kind"] == "panel" and w["overlay"]["name"] == "settings.usb", "the chooser floats over the page")
t.ok(chooser()["host"] == "127.0.0.1" and chooser()["devices"] == [], f"the site, no devices ({chooser()})")
t.ok(overlay("document.querySelector('.uc-text').textContent") == "127.0.0.1 wants to connect", "127.0.0.1 wants to connect")
t.ok(overlay("document.querySelector('.uc-none')?.textContent") == "No compatible devices found", "it says no devices were found")
t.ok(overlay("[...document.querySelectorAll('.uc-actions button')].map(b => b.textContent)") == ["Cancel", "Connect"], "Cancel and Connect")
t.ok(overlay("document.querySelector('.uc-connect').disabled") is True, "Connect waits for a device")
t.ok(ev(page, "window.said") is None, "the page waits for an answer")

# 3. Cancel: NotFoundError, as Chrome.
overlay("document.querySelector('.uc-cancel').click()")
b.wait_for(lambda: ev(page, "window.said"), what="the page's answer")
t.ok(ev(page, "window.said") == "NotFoundError", f"Cancel: NotFoundError ({ev(page, 'window.said')})")
b.wait_for(lambda: not chooser() and b.window()["overlay"]["kind"] == "none", what="the chooser gone")
t.ok(last_answer() == "cancel", "the chooser goes")

# 4. Going elsewhere, leaving the tab, closing it: the chooser goes.
asks(page)
b.cmd("tab.go", id=page, input=origin + "/other")
b.wait_for(lambda: not chooser(), what="gone on navigation")
t.ok(last_answer() == "navigated" and b.window()["overlay"]["kind"] == "none", "the page going elsewhere takes the chooser away")
b.cmd("tab.go", id=page, input=origin + "/usb")
b.wait_for(lambda: b.active()["title"] == "usb", what="back on the usb page")
time.sleep(0.4)
asks(page)
b.cmd("tab.new", url=origin + "/other")
b.wait_for(lambda: not chooser(), what="gone on leaving")
t.ok(last_answer() == "left", "leaving the tab takes the chooser away")
b.wait_for(lambda: ev(page, "window.said"), what="the page's answer")
t.ok(ev(page, "window.said") == "NotFoundError", "and the page hears NotFoundError")
b.cmd("tab.select", id=page)
time.sleep(0.6)
t.ok(not chooser(), "back on the page, no chooser")
closing = open_page()
asks(closing)
b.cmd("tab.close", id=closing)
b.wait_for(lambda: not chooser(), what="gone on closing")
t.ok(last_answer() == "closed" and b.window()["overlay"]["kind"] == "none", "closing the tab takes the chooser away")

# 5. Devices plugged in and out while it waits; Connect keeps the device for the site.
b.cmd("tab.select", id=page)
time.sleep(0.4)
asks(page)
b.call({"do": "usb.fake", "id": page, "op": "add", "device": NUMWORKS})
b.call({"do": "usb.fake", "id": page, "op": "add", "device": NAMELESS})
b.wait_for(lambda: len(chooser()["devices"]) == 2, what="two devices")
b.wait_for(lambda: overlay("document.querySelectorAll('.uc-device').length") == 2, what="two rows")
names = overlay("[...document.querySelectorAll('.uc-name')].map(n => n.textContent)")
t.ok(names == ["NumWorks Calculator", "Unknown device (1234:5678)"], f"plugged in: listed by name, or vendor and product ids ({names})")
t.ok(overlay("document.querySelector('.uc-none')") is None, "no 'none' line")
b.call({"do": "usb.fake", "id": page, "op": "remove", "device": NAMELESS})
b.wait_for(lambda: len(chooser()["devices"]) == 1, what="one device")
b.wait_for(lambda: overlay("document.querySelectorAll('.uc-device').length") == 1, what="one row")
t.ok(True, "unplugged: it leaves the list")
time.sleep(0.6)
overlay("document.querySelector('.uc-device').click()")
b.wait_for(lambda: overlay("document.querySelector('.uc-connect').disabled") is False, what="Connect enabled")
t.ok(overlay("document.querySelector('.uc-device').getAttribute('aria-selected')") == "true", "a click picks the device")
overlay("document.querySelector('.uc-connect').click()")
b.wait_for(lambda: not chooser(), what="the chooser gone")
t.ok(last_answer() == "connect", "Connect answers with the device")
# Chromium never listed the made-up device: it refuses it (a real one opens).
b.wait_for(lambda: ev(page, "window.said"), what="the page's answer")
kept = b.state()["prefs"].get(f"usb.{origin}")
t.ok(isinstance(kept, list) and len(kept) == 1 and kept[0]["serialNumber"] == "SN-1" and kept[0]["vendorId"] == 0x0483, f"kept for the site as usb.<origin> ({kept})")


def allowed(tab, device, where=origin, kind="usb"):
    return b.call({"do": "usb.allowed", "id": tab, "origin": where, "device": device, "deviceType": kind})["allowed"]


t.ok(allowed(page, NUMWORKS) is True, "the device permission handler allows it for the site")
t.ok(allowed(page, NUMWORKS, where=origin + "/") is True, "with the origin spelled with a slash too")
t.ok(allowed(page, NUMWORKS, where="https://example.com") is False, "not for another site")
t.ok(allowed(page, dict(NUMWORKS, serialNumber="SN-2")) is False, "not another device of the same kind")
t.ok(allowed(page, NAMELESS) is False, "not a device never chosen")
t.ok(allowed(page, NUMWORKS, kind="hid") is False and allowed(page, NUMWORKS, kind="serial") is False, "HID and serial ports: never")
listed = b.cmd("permission.usbList")["devices"]
t.ok(listed == [{"origin": origin, "name": "NumWorks Calculator", "key": "0483:a291:SN-1"}], f"Settings › Privacy lists it ({listed})")

# 6. After a restart it is still allowed.
b.quit()
b.use(WORLD, wipe=False)
b.launch()
page = open_page()
t.ok(allowed(page, NUMWORKS) is True, "after a restart: still allowed")
# Drawn in Settings › Privacy, under the site, with Remove.
b.cmd("app.settings")
b.cmd("settings.open", page="privacy")
settings = next(x for x in b.window()["tabs"] if x.get("internal") == "settings")["id"]
b.wait_for(lambda: ev(settings, "document.querySelector('.perm-site')?.innerText"), what="the site in Settings")
row = ev(settings, "document.querySelector('.perm-site').innerText")
t.ok(origin in row and "1 permission" in row, f"the site's row ({row!r})")
ev(settings, "document.querySelector('.perm-site').click()")
time.sleep(0.3)
lines = ev(settings, "[...document.querySelectorAll('.st-under .st-line')].map(l => l.innerText.replace(/\\n/g, ' | '))")
t.ok(any(l.startswith("USB device: NumWorks Calculator | Allow") for l in lines), f"the device under it ({lines})")
ev(settings, "[...document.querySelectorAll('.st-under .st-line')].find(l => l.innerText.startsWith('USB device')).querySelector('button').click()")
b.wait_for(lambda: not allowed(page, NUMWORKS), what="removed")
t.ok(b.cmd("permission.usbList")["devices"] == [], "Remove: no longer allowed, no longer listed")
t.ok(not b.state()["prefs"].get(f"usb.{origin}"), "and nothing kept")
b.cmd("tab.select", id=page)
time.sleep(0.4)

# 7. A private tab keeps nothing: allowed while it is open, gone with it.
b.cmd("window.new", shy=True)
time.sleep(1.5)
shy_win = b.state()["windows"][-1]["windowID"]
b.cmd("tab.open", window=shy_win, url=origin + "/usb", foreground=True)
shy = b.wait_for(lambda: next((x for x in b.state()["tabs"] if x.get("shy") and x["url"].endswith("/usb") and not x["loading"]), None), what="the private tab")["id"]
time.sleep(0.5)
ev(shy, "ask(); 1")
b.wait_for(lambda: chooser(shy_win), what="the private chooser")
b.call({"do": "usb.fake", "id": shy, "op": "add", "device": NUMWORKS})
b.wait_for(lambda: len(chooser(shy_win)["devices"]) == 1, what="the device listed")
time.sleep(0.6)
r = b.cmd("usb.answer", window=shy_win, device="fake-numworks")
t.ok(r.get("taken") is True, "Connect in a private window")
t.ok(allowed(shy, NUMWORKS) is True, "allowed while the private tab is open")
t.ok(allowed(page, NUMWORKS) is False, "but not in a normal tab")
t.ok(b.cmd("permission.usbList")["devices"] == [] and not any(k.startswith("usb.") and v for k, v in b.state()["prefs"].items()), "nothing kept, nothing listed")
b.cmd("tab.close", id=shy)
time.sleep(0.8)
t.ok(allowed(page, NUMWORKS) is False, "the private tab closed: gone")

# 8. Forget choices takes devices too. (The private window may be in front:
# the chooser is read from the state, not from the front window's overlay.)
ev(page, "ask(); 1")
b.wait_for(chooser, what="the chooser")
b.call({"do": "usb.fake", "id": page, "op": "add", "device": NUMWORKS})
b.wait_for(lambda: len(chooser()["devices"]) == 1, what="the device listed")
time.sleep(0.6)
b.cmd("usb.answer", window=b.window()["windowID"], device="fake-numworks")
b.wait_for(lambda: allowed(page, NUMWORKS), what="allowed again")
b.cmd("permission.forget")
time.sleep(0.3)
t.ok(allowed(page, NUMWORKS) is False and b.cmd("permission.usbList")["devices"] == [], "Forget choices: the device forgotten")
t.done()
