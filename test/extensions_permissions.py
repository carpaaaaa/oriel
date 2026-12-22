#!/usr/bin/env python3
"""chrome.permissions.contains, as Chrome answers it: a site is held when a
pattern the extension was given reaches it, not only when the two are the same
words. Proton Pass, given every site, asked for its own at each sign in."""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b

b.use("extensions-permissions")
b.launch()
t = b.T()
folder = Path(tempfile.mkdtemp(prefix="oriel-permissions-"))


def extension(name, **manifest):
    d = folder / name
    d.mkdir()
    (d / "manifest.json").write_text(json.dumps({"manifest_version": 3, "name": name, "version": "1.0", **manifest}))
    (d / "page.html").write_text(f"<!doctype html><title>{name}</title>")
    id = b.call({"do": "extensions.loadUnpacked", "path": str(d)})["id"]
    b.cmd("tab.new", url=f"chrome-extension://{id}/page.html")
    b.wait_for(lambda: b.active()["title"] == name, what=name)
    tab = b.active()["id"]
    return lambda **asked: b.ev(tab, f"chrome.permissions.contains({json.dumps(asked)})")


# As Proton Pass's manifest: every site, written as two patterns.
every = extension("every site", permissions=["storage"], optional_permissions=["nativeMessaging"], host_permissions=["https://*/*", "http://*/*"])
t.ok(every(origins=["https://account.proton.me/*", "https://pass.proton.me/*"]) is True, "two sites under https://*/* are held")
t.ok(every(origins=["*://example.com/*"]) is True, "http and https together, from the two patterns")
t.ok(every(origins=["https://*/*"]) is True, "the very pattern it was given")
t.ok(every(origins=["file:///*"]) is False, "files are not")
t.ok(every(permissions=["storage"], origins=["https://example.com/*"]) is True, "with a permission it has")
t.ok(every(permissions=["nativeMessaging"]) is False, "an optional permission not given yet is not held")
t.ok(every(permissions=["nativeMessaging"], origins=["https://example.com/*"]) is False, "nor with a site it has")

some = extension("some sites", host_permissions=["https://*.example.com/*", "https://one.org/*"])
t.ok(some(origins=["https://example.com/*", "https://a.b.example.com/x"]) is True, "a site and what is under it")
t.ok(some(origins=["https://notexample.com/*"]) is False, "not one that only ends the same")
t.ok(some(origins=["http://example.com/*"]) is False, "not the same site over http")
t.ok(some(origins=["https://sub.one.org/*"]) is False, "not what is under a site given alone")
t.ok(some(origins=["https://*.one.org/*"]) is False, "nor all of it")
t.ok(some(origins=["https://one.org/*", "https://two.org/*"]) is False, "every site asked has to be held")
t.ok(some(origins=["https://*/*"]) is False, "and not every site")

none = extension("no sites", permissions=["storage"])
t.ok(none(origins=["https://example.com/*"]) is False, "an extension with no sites holds none")
t.ok(none() is True, "nothing asked is held")
t.done()
