#!/usr/bin/env python3
"""A call site that looks before it asks gets the question (studio/06 §2.6;
carpa, 2 Dec 2026: on Discord, Zoom and the like the microphone and camera
couldn't be turned on, no question came). Electron reads every permission
its check handler doesn't grant as "denied", so navigator.permissions.query
said "denied" for a camera or a microphone never asked for, and sites that
read it first said blocked and never called getUserMedia. Now, as in
Chrome: "prompt" until Oriel has an answer for the site, then "granted" or
"denied"; a private tab always "prompt"; a frame "prompt" for the
microphone, never for the location (only the page's own origin is asked);
Notification.permission "default" while sites may ask, "denied" with Let
sites ask off. The hooks read as the originals do. No real device is opened
(fake devices)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b
import settings_web as web

server, origin = web.start()
# As Discord and Zoom do: read the permission first, ask only when it isn't blocked.
web.PAGES["/call"] = """<title>call</title><body>call<script>
window.join = async kind => {
  window.said = null
  const state = (await navigator.permissions.query({ name: kind === 'audio' ? 'microphone' : 'camera' })).state
  if (state === 'denied') { window.said = 'blocked'; return }
  try { await navigator.mediaDevices.getUserMedia({ [kind]: true }); window.said = 'on' } catch (e) { window.said = e.name }
}
</script></body>"""
web.PAGES["/framed"] = "<title>framed</title><body><iframe id=f src='/inner' allow='microphone; camera; geolocation'></iframe></body>"
web.PAGES["/inner"] = "<title>inner</title><body>inner</body>"

b.use("settings-permission-prompt")
b.launch("--use-fake-device-for-media-stream")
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


def state(tab, name):
    return ev(tab, f"navigator.permissions.query({{name: '{name}'}}).then(s => s.state)")


def asking():
    return (b.window().get("settings") or {}).get("asking")


def answer(which):
    b.wait_for(asking, what="the question")
    time.sleep(0.6)
    b.ui(f"document.querySelector('.pq-{which}').click()", root="overlay")
    b.wait_for(lambda: not asking(), what="the question gone")


b.cmd("tab.new", url=origin + "/call")
b.wait_for(lambda: b.active()["title"] == "call", what="the call page")
page = b.active()["id"]
time.sleep(0.4)

# 1. Never asked: "prompt", as Chrome says it, for each thing Oriel asks for.
for name in ("microphone", "camera", "geolocation", "notifications"):
    t.ok(state(page, name) == "prompt", f"never asked: {name} reads prompt ({state(page, name)})")
t.ok(ev(page, "Notification.permission") == "default", f"Notification.permission default ({ev(page, 'Notification.permission')})")
t.ok(state(page, "midi") == "denied", f"what Oriel never offers stays denied (midi: {state(page, 'midi')})")

# 2. The site that looks first asks, and Allow turns the microphone on.
ev(page, "join('audio'); 1")
b.wait_for(asking, what="the microphone question")
t.ok(asking()["wants"] == "microphone", f"looked first, then asked: the microphone question ({asking()['wants']})")
answer("allow")
b.wait_for(lambda: ev(page, "window.said"), what="the answer")
t.ok(ev(page, "window.said") == "on", f"Allow: the microphone is on ({ev(page, 'window.said')})")
t.ok(state(page, "microphone") == "granted", "then it reads granted")

# 3. Don't allow, kept: denied from then on, and the site says blocked without asking.
ev(page, "join('video'); 1")
answer("deny")
b.wait_for(lambda: ev(page, "window.said"), what="the answer")
t.ok(ev(page, "window.said") == "NotAllowedError", f"Don't allow: the camera refused ({ev(page, 'window.said')})")
t.ok(state(page, "camera") == "denied", f"then it reads denied ({state(page, 'camera')})")
ev(page, "join('video'); 1")
b.wait_for(lambda: ev(page, "window.said"), what="the answer")
t.ok(ev(page, "window.said") == "blocked" and not asking(), "a refusal kept: no question, the site sees it blocked")

# 4. Let sites ask off: notifications denied, as Oriel will refuse them.
b.cmd("prefs.set", key="notifications.ask", value=False)
time.sleep(0.3)
t.ok(state(page, "notifications") == "denied" and ev(page, "Notification.permission") == "denied", "Let sites ask off: notifications denied")
b.cmd("prefs.set", key="notifications.ask", value=True)

# 5. In a frame: the microphone can be asked, the location never.
b.cmd("tab.new", url=origin + "/framed")
b.wait_for(lambda: b.active()["title"] == "framed", what="the framed page")
framed = b.active()["id"]
time.sleep(0.6)
inner = lambda js: b.call({"do": "eval", "id": framed, "js": js, "frame": "/inner"}).get("value")
t.ok(inner("navigator.permissions.query({name: 'camera'}).then(s => s.state)") == "denied", "a frame of a site that refused the camera: denied")
t.ok(inner("navigator.permissions.query({name: 'microphone'}).then(s => s.state)") == "granted", "a frame of a site that allowed the microphone: granted")
b.cmd("permission.forget")
time.sleep(0.3)
t.ok(inner("navigator.permissions.query({name: 'microphone'}).then(s => s.state)") == "prompt", "choices forgotten: the frame's microphone reads prompt")
t.ok(inner("navigator.permissions.query({name: 'geolocation'}).then(s => s.state)") == "denied", "the location is never asked of a frame: denied")
t.ok(state(page, "camera") == "prompt", "and the page's camera reads prompt again")

# 6. A private tab keeps nothing: always prompt.
b.cmd("window.new", shy=True)
time.sleep(1.5)
shy_win = b.state()["windows"][-1]["windowID"]
b.cmd("tab.open", window=shy_win, url=origin + "/call", foreground=True)
shy = b.wait_for(lambda: next((x for x in b.state()["tabs"] if x.get("shy") and x["url"].endswith("/call") and not x["loading"]), None), what="the private tab")["id"]
time.sleep(0.4)
t.ok(state(shy, "microphone") == "prompt", f"a private tab: prompt ({state(shy, 'microphone')})")

# 7. The hooks read as the originals.
t.ok(ev(page, "Permissions.prototype.query.toString()") == "function query() { [native code] }", "query reads as native code")
t.ok(ev(page, "Object.getOwnPropertyDescriptor(PermissionStatus.prototype, 'state').get.toString()") == "function get state() { [native code] }", "the state getter reads as native code")
t.ok(ev(page, "Function.prototype.toString.call(Object.getOwnPropertyDescriptor(Notification, 'permission').get)") == "function get permission() { [native code] }", "Notification.permission reads as native code")
t.ok(ev(page, "Object.getOwnPropertyNames(window).filter(k => /oriel|permit/i.test(k)).length") == 0, "nothing new on window")
t.done()
