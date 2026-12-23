#!/usr/bin/env python3
"""A site opened without its stylesheets (my.francestudent.org, 22 December
2026): a day's lists made the blocker refuse every https address with "de" in
it. Two faults met. A filter whose last option is a regex ending in $
(ipaddress=/^1$/) was read whole as one pattern, options and all, so
to=com|de|in became "or anything with de in it". And that filter sits in
an !#if for another browser: the engine remembers which filters are off (by an
!#if, or a $badfilter), but fused the ones that look alike into one, and that
one was on. Here, with lists of this test's own: the two faults together,
each alone, both orders, !#else, an !#if in another and $badfilter; then the
real lists that came with the build, on ordinary addresses. Every name
reaches a server on this computer."""
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as b
import settings_c_web as web

server, P = web.start()
# "student" has the "de" the filter took for a match, as francestudent.org does.
SITE = "my.student.example"

# As the lists have them (uBlock filters, uAssets issue 34670).
LIVE = r'/^https:\/\/[a-z]{3,4}\.[a-z]{8,16}\.com\/loader\.min\.js$/$script,3p,match-case,header=etag:/^W\/"[0-9a-f]{32}-\d{13}"$/'
OTHERS = (r'/^https:\/\/[0-9a-z]{6,12}\.(?:com|de|in)(?:\/[a-z]{2,10}){1,3}(?:\?id=\d+)?$/$script,xhr,3p,match-case,'
          r'from=~edu|~gov,to=com|de|in,ipaddress=/^64\.120\.116\.15[34]$/')
# Filters the engine fuses: the same options, and (with [.] for the dot) no
# word it could file each one under but "https".
AD = lambda name: rf'/^https:\/\/[a-z.]+(?::\d+)?\/{name}[.]js$/$script'

FILES = ("live", "firefox", "chromium", "otherwise", "nested", "plain")
for name in FILES:
    web.PAGES[f"/{name}.js"] = (f"window.{name} = 1", "text/javascript")
web.PAGES["/theme.css"] = ("body { color: rgb(1, 2, 3) }", "text/css")
web.PAGES["/index.css"] = ("body { background-color: rgb(4, 5, 6) }", "text/css")
web.PAGES["/header.svg"] = ("<svg xmlns='http://www.w3.org/2000/svg' width='7' height='7'/>", "image/svg+xml")
web.PAGES["/page"] = lambda h: (
    f"<title>{h.path.split('?')[1]}</title>"
    "<link rel='stylesheet' href='/theme.css'><link rel='stylesheet' href='/index.css'>"
    + "".join(f"<script src='/{name}.js'></script>" for name in FILES)
    + "<body><img id='i' src='/header.svg'></body>")

b.use("blocker-conditions")
b.launch(web.rules(SITE), "--ignore-certificate-errors")
t = b.T()
b.cmd("settings.set", id="privacy.httpsFirst", value=False)
b.cmd("tab.new", url="about:blank")
tab = b.active()["id"]
turn = 0


def load(filters):
    """The page with this list alone (None: the real ones); what it got."""
    global turn
    turn += 1
    b.call({"do": "pages.blockerTest", "filters": filters})
    b.cmd("tab.go", id=tab, input=f"https://{SITE}:{P}/page?turn{turn}")
    b.wait_for(lambda: b.active()["title"] == f"turn{turn}", within=20, what=f"page {turn}")
    b.wait_for(lambda: b.ev(tab, "document.readyState") == "complete", what="the page's loads")
    time.sleep(0.2)
    return b.ev(tab, "({ color: getComputedStyle(document.body).color, ground: getComputedStyle(document.body).backgroundColor,"
                     " image: document.getElementById('i').naturalWidth,"
                     f" ran: {list(FILES)}.filter(n => window[n] === 1) }})")


def whole(got):
    return got["color"] == "rgb(1, 2, 3)" and got["ground"] == "rgb(4, 5, 6)" and got["image"] == 7 and got["ran"] == list(FILES)


got = load("||nothing.example^")
t.ok(whole(got), f"with nothing listed, the page has all it asks for ({got})")

# 1. The two together, as on 22 December.
got = load(f"{LIVE}\n!#if cap_ipaddress\n{OTHERS}\n!#endif")
t.ok(whole(got), f"the lists of 22 December: the page keeps its stylesheets, scripts and picture ({got})")

# 2. The filter misread, with no !#if around it.
got = load(OTHERS)
t.ok(whole(got), f"an option that ends in $/ is not taken for a part of the pattern ({got})")

# 3. A regex ending in $ with no options, or with ones the engine reads, still blocks.
got = load(r"/^https:\/\/[a-z.]+(?::\d+)?\/live\.js$/")
t.ok("live" not in got["ran"] and "plain" in got["ran"], f"a pattern that ends in $ still blocks, without options ({got['ran']})")
got = load(r"/^https:\/\/[a-z.]+(?::\d+)?\/live\.js$/$script,1p")
t.ok("live" not in got["ran"] and got["color"] == "rgb(1, 2, 3)", f"and with them ({got['ran']})")

# 4. The !#if alone: off stays off, on stays on, whichever comes first.
OFF = f"!#if env_firefox\n{AD('firefox')}\n!#endif"
for order, filters in (("after", [AD("live"), OFF]), ("before", [OFF, AD("live")])):
    got = load("\n".join(filters))
    t.ok("firefox" in got["ran"], f"another browser's filter, {order} a live one, blocks nothing ({got['ran']})")
    t.ok("live" not in got["ran"], f"and the live one still blocks ({got['ran']})")

# 5. !#else, and an !#if inside another.
got = load("\n".join(["!#if env_chromium", AD("chromium"), "!#else", AD("otherwise"), "!#endif",
                      "!#if env_firefox", "!#if env_chromium", AD("nested"), "!#else", AD("nested"), "!#endif", "!#endif",
                      "!#if !env_mobile && (ext_ublock || adguard)", AD("live"), "!#endif", AD("plain")]))
t.ok(got["ran"] == ["firefox", "otherwise", "nested"],
     f"!#if, !#else, one in another, and a condition with !, && and () each answer for themselves ({got['ran']})")

# 6. $badfilter: a filter a later list takes back.
got = load("\n".join([AD("live"), AD("plain"), AD("plain") + ",badfilter"]))
t.ok("plain" in got["ran"] and "live" not in got["ran"], f"a filter taken back ($badfilter) blocks nothing, the one like it still does ({got['ran']})")

# 7. The lists that came with this build.
got = load(None)
source = b.call({"do": "pages.blocker"})["source"]
t.ok(source in ("bundled", "downloaded") and whole(got), f"the real lists ({source}) leave ordinary addresses alone ({got})")

t.done()
