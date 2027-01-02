#!/usr/bin/env python3
"""Refreshes the Proportional House module's built-in copy in index.html.

The module reads proportionalhouse.org's live data on every visit. The built-in copy is
what shows before that, if the data can't be reached, and to anything that doesn't run
scripts. It holds election results, so before an election's results are complete the copy
already in the page is left alone.
Run from the repo's root: python3 .github/scripts/bake-ph.py [results file]
"""
import datetime
import json
import re
import sys
import urllib.request

BASE = "https://proportionalhouse.org"


def get(path):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "bake-ph"})
    return json.load(urllib.request.urlopen(req, timeout=30))


if len(sys.argv) > 1:
    d = json.load(open(sys.argv[1], encoding="utf-8"))
else:
    v1 = get("/api/v1/projection.json")
    if v1["phase"] == "projection":
        print("No election results to save; nothing changed.")
        sys.exit()
    d = get(f"/data/results_{int(v1['election']['cycle'])}.json")
m, n = d["meta"], d["national"]
pr, el = n["under_pr"], n["as_elected"]
if len(d["states"]) != 50 or m.get("rehearsal"):
    sys.exit("The results aren't in the expected shape; nothing changed.")
if not m["all_called"] or pr["pending_seats"] or el["uncalled_seats"]:
    print("Results aren't complete yet; nothing changed.")
    sys.exit()

year, seats, certified = int(m["cycle"]), n["seats"], bool(m["all_certified"])
# Once every state has certified, the page shows no date, so the check time is left out.
checked = None if certified else m["checked_at"]
fp = d["vs_final_projection"]["final_projected_pr"]
js = lambda x: json.dumps(x, ensure_ascii=False).replace("<", "\\u003c")
states = []
for s in sorted(d["states"], key=lambda s: s["code"]):
    a, p, sh = s["as_elected"], s["under_pr"], s["two_party_share"]
    states.append(js([s["code"], p["d_seats"], p["r_seats"], s["reporting_pct"], a["d_seats"], a["r_seats"],
                      a["other_seats"], a["uncalled_seats"], round(sh["d_share"], 3) if sh else None]))
done = m["status_counts"]["certified"]
snap = f"""{{
        mode: 'results',
        cycle: {year},
        asOf: {js(m["as_of"])},
        checkedAt: {js(checked)},
        certified: {js(certified)},
        allCalled: true,
        seats: {seats},
        projected: {{ D: {pr["d_seats"]}, R: {pr["r_seats"]} }},
        pending: 0,
        actual: {{ D: {el["d_seats"]}, R: {el["r_seats"]}, other: {el["other_seats"]}, uncalled: 0 }},
        finalProj: {{ D: {fp["d_seats"]}, R: {fp["r_seats"]} }},
        current: null,
        states: [
""" + ",\n".join("          " + ", ".join(states[i:i + 4]) for i in range(0, 50, 4)) + "\n        ]\n      }"

# The words and numbers in the page itself, as copyFor(), setBar() and setDiff() write them.
when = lambda t: datetime.datetime.fromisoformat(t.replace("Z", "+00:00"))


def eastern(t):
    """Eastern time, worked out here because Python on Windows has no time zone data:
    daylight time runs from the second Sunday in March to the first in November."""
    t = t.astimezone(datetime.timezone.utc)
    sunday = lambda month, first: first + (6 - datetime.date(t.year, month, first).weekday())
    utc = lambda month, day, hour: datetime.datetime(t.year, month, day, hour, tzinfo=datetime.timezone.utc)
    summer = utc(3, sunday(3, 8), 7) <= t < utc(11, sunday(11, 1), 6)
    return t - datetime.timedelta(hours=4 if summer else 5)


latest = eastern(max(when(t) for t in (m["as_of"], m["checked_at"]) if t))
day = f"{'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[latest.month - 1]} {latest.day}"
meta = f"{year} results &middot; " + ("certified" if certified else f"provisional &middot; as of {day}")
counted = "" if certified else " counted"
pct = lambda x: int(x / seats * 100 + 0.5)
signed = lambda x: ("+" if x >= 0 else "&minus;") + str(abs(x))


def val(D, R, other=0):
    extra = f' <span class="mid">&middot;</span> <span class="pct">{other} other</span>' if other else ""
    return (f'<b class="d">D {D}</b> <span class="pct">({pct(D)}%)</span> <span class="mid">&middot;</span> '
            f'<b class="r">R {R}</b> <span class="pct">({pct(R)}%)</span>{extra}')


page = open("index.html", encoding="utf-8").read()


def put(pattern, text):
    global page
    page, k = re.subn(pattern, lambda g: g[1] + text + g[2], page, flags=re.S)
    if k != 1:
        sys.exit(f"Found {k} places for {pattern!r}; nothing changed.")


put(r"(// Fallback snapshot of )[^\n]*(\n)", f"/data/results_{year}.json ({done} of 50 states certified), saved by .github/scripts/bake-ph.py.")
put(r"(var SNAP = )\{\n        mode: 'results',.*?\n      \}(;\n)", snap)
put(r"(<span data-updated>)[^<]*(</span>)", meta)
put(r'(<svg class="usmap"[^>]*aria-label=")[^"]*(")',
    f"Map of U.S. states shaded by their House delegation under proportional representation of the {year} votes"
    f"{' counted so far' if not certified else ''}, from red (more Republican) to blue (more Democratic). Gray states have no votes counted yet.")
put(r'(data-cap="proj">)[^<]*(</div>)', f"Under PR &middot; {year} votes{counted}")
put(r'(data-cap="act">)[^<]*(</div>)', f"As elected ({year})")
put(r'(data-val="proj">).*?(</div>\n)', val(pr["d_seats"], pr["r_seats"]))
put(r'(data-val="act">).*?(</div>\n)', val(el["d_seats"], el["r_seats"], el["other_seats"]))
for key, x in (("proj-d", pr["d_seats"]), ("proj-r", pr["r_seats"]), ("act-d", el["d_seats"]), ("act-r", el["r_seats"])):
    put(rf'(data-w="{key}" style="width:)[^"]*(")', f"{x / seats * 100:.2f}%")
put(r"(<div class=\"ph-diff\" data-diff>).*?(</div>\n)",
    f'Difference under PR: <b class="d">{signed(pr["d_seats"] - el["d_seats"])} D</b> / <b class="r">{signed(pr["r_seats"] - el["r_seats"])} R</b>')
open("index.html", "w", encoding="utf-8", newline="\n").write(page)
print(f"Baked {year} results, {day}: D {pr['d_seats']} / R {pr['r_seats']} under PR, D {el['d_seats']} / R {el['r_seats']} elected, {done} of 50 certified.")
