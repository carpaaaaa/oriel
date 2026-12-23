#!/usr/bin/env python3
"""WhatsApp started over each time you came back to it (23 December 2026):
its tab slept like any other, after 30 minutes or 2 with Windows short of
memory. It stays awake by itself now (src/shared/awake.ts), for sleep and for
Close tabs you leave alone, until Keep This Site Awake is turned off in its
tab's menu; any other site sleeps as before. web.whatsapp.com is a page on
this computer here."""
import json
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b
import settings_c_web as web
import ui_kit as k

server, P = web.start()
CHAT, OTHER = "web.whatsapp.com", "chat.example"
web.PAGES["/"] = lambda h: f"<title>{h.headers.get('Host').split(':')[0]}</title><body>chats"

b.use("tabs-sleep-whatsapp")
b.launch(web.rules(CHAT, OTHER), "--ignore-certificate-errors", env={"ORIEL_MEMORY_TIGHT": "1"})
t = b.T()


def tab(id):
    return next((x for x in b.window()["tabs"] if x["id"] == id), None)


def page(host):
    b.cmd("tab.new", url=f"https://{host}:{P}/")
    id = b.active()["id"]
    b.wait_for(lambda: tab(id)["title"] == host and not tab(id)["loading"], what=host)
    b.ev(id, "window.mark = 1")
    return id


def marked(id):
    b.cmd("tab.select", id=id)
    b.wait_for(lambda: not tab(id).get("asleep") and not tab(id)["loading"] and b.ev(id, "document.readyState") == "complete", what="the page back")
    return b.ev(id, "window.mark === 1")


def tidy():
    """Everything left for longer than the wait, short of memory (2 minutes)."""
    for x in (chat, other):
        b.call({"do": "tabs.age", "id": x, "seconds": 3600})
    return b.call({"do": "tabs.tidy"})["slept"]


def awake_item():
    """Keep This Site Awake in WhatsApp's menu: ticked or not; a click on it."""
    sel = f'.row[data-tab="{chat}"]'
    find = "const e = [...document.querySelectorAll('.menu-item')].find(x => x.dataset.label === 'Keep This Site Awake');"

    def opened():
        """In a window on screen, a page just chosen takes the keys, and a menu
        that loses them closes: asked for again until it is there."""
        if k.js(find + " return !!e", root="overlay"):
            return True
        r = k.rect(sel)
        k.js(f"document.querySelector({json.dumps(sel)}).dispatchEvent(new MouseEvent('contextmenu', {{ bubbles: true, cancelable: true, clientX: {r['x'] + 30}, clientY: {r['y'] + 12} }})); return 1")
        time.sleep(0.5)
        return k.js(find + " return !!e", root="overlay")

    b.wait_for(opened, every=0.5, what="the tab's menu")
    # Read and clicked in one go, so nothing closes it in between.
    ticked = k.js(find + " const on = !!e.querySelector('.menu-check'); e.dispatchEvent(new PointerEvent('pointerenter', { bubbles: true }));"
                  " e.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, button: 0 })); return on", root="overlay")
    time.sleep(0.5)
    return ticked


chat, other = page(CHAT), page(OTHER)
b.cmd("tab.new", url="data:text/html,<title>front</title>front")
time.sleep(0.5)

slept = tidy()
t.ok(other in slept and chat not in slept, "left behind for an hour, short of memory: another site sleeps, WhatsApp doesn't")
reason = b.call({"do": "tabs.awake", "id": chat})["reason"]
t.ok(reason == "kept awake for this site", f"it is kept awake ({reason})")
reason = b.call({"do": "settingsb.stays", "id": chat})["reason"]
t.ok(reason == "kept awake for this site", f"and never closed for being left alone ({reason})")
t.ok(marked(chat), "back on it: the same page, not started over")
t.ok(not marked(other), "the other site came back from sleep, loaded again")

b.cmd("tab.select", id=next(x["id"] for x in b.window()["tabs"] if x["title"] == "front"))
t.ok(awake_item(), "its menu has Keep This Site Awake ticked; a click turns it off")
t.ok(chat in tidy(), "turned off: WhatsApp sleeps like the rest")
time.sleep(1)
t.ok(json.loads((b.folder() / "prefs.json").read_text(encoding="utf-8")).get("tabs.restSites") == [CHAT], "and the choice is kept in the settings")
t.ok(not awake_item(), "the menu has it unticked; a click turns it on again")
t.ok(marked(chat) is False, "it had slept, so it loaded again")
b.ev(chat, "window.mark = 1")
b.cmd("tab.select", id=next(x["id"] for x in b.window()["tabs"] if x["title"] == "front"))
t.ok(chat not in tidy() and marked(chat), "on again: it stays awake")
time.sleep(1)
prefs = json.loads((b.folder() / "prefs.json").read_text(encoding="utf-8"))
t.ok(prefs and not prefs.get("tabs.restSites") and not prefs.get("tabs.awakeSites"), "nothing left in the settings once it is as it came")
t.done()
