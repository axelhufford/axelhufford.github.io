#!/usr/bin/env python3
"""Refreshes the Times, Places and Manner module's built-in copy in index.html.

The module reads timesplacesandmanner.org's live feed on every visit. The built-in copy is
what shows before that, if the feed can't be reached, and to anything that doesn't run
scripts. Run from the repo's root: python3 .github/scripts/bake-tpm.py [feed file or URL]
"""
import html
import json
import re
import sys
import urllib.request

SRC = sys.argv[1] if len(sys.argv) > 1 else "https://timesplacesandmanner.org/api/v1/options.json"
if SRC.startswith("http"):
    req = urllib.request.Request(SRC, headers={"User-Agent": "bake-tpm"})
    d = json.load(urllib.request.urlopen(req, timeout=30))
else:
    d = json.load(open(SRC, encoding="utf-8"))
if d.get("version") != 1 or len(d["states"]) != 51 or not all(k in d for k in ("options", "groups", "tiles", "scale", "court", "elections", "names")):
    sys.exit("The feed isn't in the expected shape; nothing changed.")

snap = {
    "as_of": d["as_of"],
    "start": d["start"],
    "options": [[o["label"], o["group"]] for o in d["options"]],
    "elections": [e["date"] for e in d["elections"]],
    "names": d["names"],
    "groups": [[g["key"], g["label"]] for g in d["groups"]],
    "tiles": d["tiles"],
    "scale": [[c["fill"], c["text"]] for c in d["scale"]],
    "court": d["court"],
    "states": d["states"],
}

# The same figures the module computes, on the copy's own date.
on, n = d["as_of"], len(d["options"])
def at(rows):
    return [r for r in rows if r[0] <= on][-1]
per, dist, hatched, court = [0] * n, [0] * (n + 1), 0, 0
for code, rows in d["states"].items():
    r = at(rows)
    past = [c for c in d["court"].get(code, []) if c[0] <= on]
    c = past[-1][1] if past else 0
    for i in range(n):
        per[i] += r[1] >> i & 1
    if not (len(r) > 3 and r[3]):
        dist[bin(r[1]).count("1")] += 1
    hatched += bool(r[2] & ~c)
    court += bool(c)
total, seen, median = sum(dist), 0, n
for k, x in enumerate(dist):
    seen += x
    if seen * 2 >= total:
        median = k
        break
months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
date = f"{months[int(on[5:7]) - 1]} {int(on[8:])}, {on[:4]}"
offers = lambda x: "offers" if x == 1 else "offer"
say = lambda k: f"all {n}" if k == n else "none" if k == 0 else f"just {k}"
ks = [k for k, x in enumerate(dist) if x]
top, bottom = ks[-1], ks[0]
allof = f"all {n}" if top == n else str(top)
line = f"All {total} {offers(total)} {allof}" if top == bottom else f"{dist[top]} {'jurisdiction' if dist[top] == 1 else 'jurisdictions'} {offers(dist[top])} {allof} &middot; {dist[bottom]} {offers(dist[bottom])} {say(bottom)}"
foot = line
if hatched:
    foot += '<span class="tpm-key"><i class="hs"></i>hatched: a temporary rule</span>'
if court:
    foot += '<span class="tpm-key"><i class="ds"></i>dashed: a court ruling, in force while the case continues</span>'
groups = ""
for key, label in snap["groups"]:
    idx = [i for i, o in enumerate(snap["options"]) if o[1] == key]
    if not idx:
        continue
    items = "".join(
        f'<li class="tpm-opt"><span class="mk" aria-hidden="true"></span><span class="lb">{html.escape(snap["options"][i][0], quote=False)}</span>'
        f'<span class="tr"><i style="width:{per[i] / total * 100:.1f}%"></i></span><span class="ct">{per[i]}</span></li>'
        for i in idx
    )
    groups += f'<div class="tpm-grp" id="tpm-grp-{key}">{html.escape(label, quote=False)}</div><ul aria-labelledby="tpm-grp-{key}">{items}</ul>'

page = before = open("index.html", encoding="utf-8").read()
def put(pattern, text):
    global page
    page, k = re.subn(pattern, lambda m: m[1] + text + m[2], page, flags=re.S)
    if k != 1:
        sys.exit(f"Found {k} places for {pattern!r}; nothing changed.")
put(r'(Baked from timesplacesandmanner\.org/api.*?var SNAP = )\{.*?\}(;\n)', json.dumps(snap, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c"))
put(r"(<span data-tpm-asof>)[^<]*(</span>)", f"as of {date}")
put(r"(<span data-tpm-date>)[^<]*(</span>)", date)
put(r'(<svg class="tpmmap"[^>]*aria-label=")[^"]*(")', f"Map of the 50 states and D.C., each shaded by how many of {n} voting options it offered on {date}, lighter for more.")
put(r"(<div class=\"tpm-head\" data-tpm-head>).*?(</div>)", f"The typical state offers <b>{median} of {n}</b> options")
put(r'(<div class="tpm-opts" data-tpm-opts>).*?(</div>\n\s*<div class="tpm-foot")', groups)
put(r'(<div class="tpm-foot" data-tpm-foot>).*?(</div>\n)', foot)

# A copy that differs only in its date is left alone, so there's a commit only when something changed.
old_on = re.search(r'var SNAP = \{"as_of":"(\d{4}-\d\d-\d\d)"', before)
if old_on:
    o = old_on[1]
    old_date = f"{months[int(o[5:7]) - 1]} {int(o[8:])}, {o[:4]}"
    tpm = lambda t: t[t.index('class="tpm-live') : t.index("</section>", t.index('class="tpm-live'))] + re.search(r"Baked from timesplacesandmanner.*?\};\n", t, re.S)[0]
    if tpm(page).replace(on, o).replace(date, old_date) == tpm(before):
        print(f"No change since {o}.")
        sys.exit()
open("index.html", "w", encoding="utf-8", newline="\n").write(page)
print(f"Baked as of {on}: {html.unescape(line)}; {hatched} hatched, {court} dashed.")
