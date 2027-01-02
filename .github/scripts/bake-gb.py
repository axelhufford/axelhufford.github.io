#!/usr/bin/env python3
"""Refreshes the Good Behaviour module's built-in copy in index.html.

The module reads goodbehaviour.org's live feed on every visit. The built-in copy is what
shows before that, if the feed can't be reached, and to anything that doesn't run scripts.
Run from the repo's root: python3 .github/scripts/bake-gb.py [feed file or URL]
"""
import datetime
import json
import re
import statistics
import sys
import urllib.request

SRC = sys.argv[1] if len(sys.argv) > 1 else "https://goodbehaviour.org/api/v1/court.json"
if SRC.startswith("http"):
    req = urllib.request.Request(SRC, headers={"User-Agent": "bake-gb"})
    d = json.load(urllib.request.urlopen(req, timeout=30))
else:
    d = json.load(open(SRC, encoding="utf-8"))
ISO = re.compile(r"\d{4}-\d\d-\d\d")
if d.get("version") != 1 or not d.get("seats") or not ISO.fullmatch(d.get("asOf", "")):
    sys.exit("The feed isn't in the expected shape; nothing changed.")

page = open("index.html", encoding="utf-8").read()
start = re.search(r"var FROM = '(\d{4}-\d\d-\d\d)';", page)
if not start:
    sys.exit("The chart's first date wasn't found; nothing changed.")


def display(name):
    """ "John G. Roberts, Jr." -> "John Roberts", as displayName() in the page."""
    name = re.sub(r",?\s+(Jr|Sr|II|III|IV)\.?$", "", name)
    return " ".join(w for w in name.split() if not re.fullmatch(r"[A-Z]\.", w))


# The same rows the page's fromFeed() makes: only segments the chart draws.
js = lambda x: json.dumps(x, ensure_ascii=False).replace("<", "\\u003c")
rows, sitting = [], []
for seat in d["seats"]:
    segs, holder = [], None
    for g in seat["segments"]:
        if not ISO.fullmatch(g["start"]) or not (g["end"] is None or ISO.fullmatch(g["end"])):
            sys.exit("A date in the feed isn't in the expected shape; nothing changed.")
        if g["end"] and g["end"] < start[1]:
            continue
        if g["type"] == "vacancy":
            segs.append(["v", g["start"], g["end"]])
            continue
        segs.append(["t", g["person"], g["name"], g["surname"], g["role"], g["start"], g["end"],
                     g["party"], g["president"], g["endReason"]])
        if g["end"] is None:
            holder = g
            sitting.append(g)
    name = display(holder["name"]) if holder else "Vacant"
    rows.append(f"        {{ seat: {js(seat['n'])}, name: {js(name)}, chief: {js(bool(seat['chief']))}, segs: [\n"
                + ",\n".join("          " + js(s) for s in segs) + "\n        ]}")
if not sitting:
    sys.exit("The feed lists no sitting justices; nothing changed.")

# The summary line, on the copy's own date, as summary() in the page.
day = datetime.date.fromisoformat
on = day(d["asOf"])
R = sum(g["party"] == "republican" for g in sitting)
D = sum(g["party"] == "democratic" for g in sitting)
median = statistics.median((on - day(g["start"])).days / 365.2425 for g in sitting)
note = (f'{len(sitting)} of {len(rows)} seats filled &middot; <span class="r">{R}</span> appointed by Republican presidents, '
        f'<span class="d">{D}</span> by Democratic &middot; median service {median:.1f} years')
date = f"{'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[on.month - 1]} {on.day}, {on.year}"


def put(pattern, text):
    global page
    page, k = re.subn(pattern, lambda m: m[1] + text + m[2], page, flags=re.S)
    if k != 1:
        sys.exit(f"Found {k} places for {pattern!r}; nothing changed.")


put(r"(var ASOF = ')\d{4}-\d\d-\d\d(';)", d["asOf"])
put(r"(var COURT = \[\n).*?(\n      \];\n)", ",\n".join(rows))
put(r"(<span data-gb-asof>)[^<]*(</span>)", f"as of {date}")
put(r'(<div class="gb-note" data-gb-note>).*?(</div>\n)', note)
open("index.html", "w", encoding="utf-8", newline="\n").write(page)
print(f"Baked as of {date}: {len(sitting)} of {len(rows)} seats filled, {R} R, {D} D, median {median:.1f} years.")
