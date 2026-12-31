#!/usr/bin/env python3
"""Refreshes the Movi module: the top-5 films and shows, and their posters, saved into the site.

Visitors' browsers load nothing from Firestore or TMDB: this script reads Axel's public Movi
profile, saves each poster to posters/, and rewrites the module's built-in list in index.html.
Run from the repo's root: python3 .github/scripts/bake-movi.py
"""
import html
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

PROFILE = ("https://firestore.googleapis.com/v1/projects/movi-3c57a/databases/(default)"
           "/documents/profiles/lF7taXh4NETa3h2UPZI6SGnWWcj2?mask.fieldPaths=movies&mask.fieldPaths=tvShows")
TMDB = "https://image.tmdb.org/t/p/w342"
DIR = pathlib.Path("posters")
POSTER = re.compile(r"^/[A-Za-z0-9]+\.(jpg|png)$")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "bake-movi"})
    return urllib.request.urlopen(req, timeout=30).read()


def parse(field):
    vals = (field or {}).get("arrayValue", {}).get("values")
    if not isinstance(vals, list) or not vals:
        sys.exit("The profile isn't in the expected shape; nothing changed.")
    out = []
    for v in vals:
        f = v.get("mapValue", {}).get("fields", {})
        out.append({k: f.get(k, {}).get("stringValue") or "" for k in ("title", "year", "poster")})
    return out


fields = json.loads(get(PROFILE)).get("fields") or {}
films, shows = parse(fields.get("movies")), parse(fields.get("tvShows"))
totals = {"films": len(films), "shows": len(shows)}
films, shows = films[:5], shows[:5]
if not all(x["title"] for x in films + shows):
    sys.exit("A top-5 entry has no title; nothing changed.")

DIR.mkdir(exist_ok=True)
keep = set()
for item in films + shows:
    p = item["poster"]
    if not POSTER.match(p):
        item["poster"] = ""  # the card shows the title instead
        continue
    name = p[1:]
    keep.add(name)
    if not (DIR / name).exists():
        data = get(TMDB + p)
        if not data.startswith((b"\xff\xd8", b"\x89PNG")):
            sys.exit(f"{p} isn't an image; nothing changed.")
        (DIR / name).write_bytes(data)
    item["poster"] = "/posters/" + name
page = pathlib.Path("index.html")
t = page.read_text(encoding="utf-8")

# Wikipedia links, worked out as the module's own wikiUrl() does.
wiki = dict(re.findall(r"^\s*'([^']+)': '(https://en\.wikipedia\.org/wiki/[^']+)',?$", t, re.M))


def wiki_url(title, kind):
    key = title.strip().lower()
    if key in wiki:
        return wiki[key]
    q = title + (" (TV series)" if kind == "tv" else " (film)")
    return "https://en.wikipedia.org/wiki/Special:Search?search=" + urllib.parse.quote(q) + "&go=Go"


def card(item, rank, kind):
    e = lambda s: html.escape(s, quote=True)
    media = (f'<img src="{e(item["poster"])}" alt="{e(item["title"])}" loading="lazy">' if item["poster"]
             else f'<span class="movi-fallback">{e(item["title"])}</span>')
    year = f'<div class="movi-year">{e(item["year"])}</div>' if item["year"] else ""
    return (f'            <div class="movi-card"><a class="movi-poster" href="{e(wiki_url(item["title"], kind))}" '
            f'target="_blank" rel="noopener noreferrer"><span class="movi-rank" aria-hidden="true">{rank}</span>'
            f'{media}</a><div class="movi-title">{e(item["title"])}</div>{year}</div>\n')


def js(items):
    return ",\n".join("          { title: %s, year: %s, poster: %s }" % tuple(json.dumps(x[k]) for k in ("title", "year", "poster"))
                      for x in items)


snap = ("      var SNAP = {\n"
        f"        totals: {{ films: {totals['films']}, shows: {totals['shows']} }},\n"
        f"        films: [\n{js(films)}\n        ],\n"
        f"        shows: [\n{js(shows)}\n        ]\n"
        "      };\n")
subs = [
    (r"      var SNAP = \{\n        totals:.*?\n      \};\n", snap),
    (r'(<div class="movi-grid" data-movi-films>\n).*?(          </div>)',
     lambda m: m.group(1) + "".join(card(x, i + 1, "film") for i, x in enumerate(films)) + m.group(2)),
    (r'(<div class="movi-grid" data-movi-shows>\n).*?(          </div>)',
     lambda m: m.group(1) + "".join(card(x, i + 1, "tv") for i, x in enumerate(shows)) + m.group(2)),
    (r"(data-movi-films-meta>)top 5 of \d+", lambda m: f"{m.group(1)}top 5 of {totals['films']}"),
    (r"(data-movi-shows-meta>)top 5 of \d+", lambda m: f"{m.group(1)}top 5 of {totals['shows']}"),
]
for pat, rep in subs:
    t, n = re.subn(pat, rep, t, count=1, flags=re.S)
    if n != 1:
        sys.exit(f"Couldn't find {pat[:40]!r} in index.html; nothing changed.")
page.write_text(t, encoding="utf-8", newline="\n")
for f in DIR.iterdir():  # posters no longer in the top 5
    if f.name not in keep:
        f.unlink()
print(f"Top 5 of {totals['films']} films and {totals['shows']} shows; {len(keep)} posters in posters/.")
