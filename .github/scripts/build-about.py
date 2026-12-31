"""Writes the About page's intro, timeline, and closing section into about/index.html.

Everything readers see in those three places comes from about/timeline.json. Edit that
file, then run this from the root of the repo:

    python3 .github/scripts/build-about.py

The words are written into the page itself, so it reads the same without JavaScript.
"""
import html, json, os, pathlib, re, sys

PAGE = pathlib.Path("about/index.html")
DATA = json.loads(pathlib.Path("about/timeline.json").read_text(encoding="utf-8"))
LOGOS = pathlib.Path("logos/about")

esc = lambda s: html.escape(s, quote=True)


def need(path):
    if not path.exists():
        sys.exit(f"{path} is missing; nothing changed.")
    return "/" + os.path.normpath(path).replace(os.sep, "/")


def link(url):
    """Links off the site open in a new tab, as on the homepage."""
    blank = "" if url.startswith(("mailto:", "/", "#")) else ' target="_blank" rel="noopener noreferrer"'
    return f'href="{esc(url)}"{blank}'


def plate(key):
    logo = DATA["logos"][key]
    if "text" in logo:  # A typographic mark. The organization's name is right beside it.
        return f'<span class="tl-plate tl-plate-text" aria-hidden="true">{esc(logo["text"])}</span>'
    solid = f' tl-plate-solid" style="--plate: {logo["plate"]}' if "plate" in logo else ""
    return (f'<span class="tl-plate{solid}"><img src="{need(LOGOS / logo["file"])}" '
            f'alt="{esc(logo["alt"])}" style="width: {logo["width"]}px" loading="lazy" decoding="async" /></span>')


def stop(s, level):
    anchor = f' id="{esc(s["id"])}"' if s.get("id") else ""
    out = [f'<li{anchor} class="tl-stop tl-{s["size"]}" data-year="{esc(s["year"])}">',
           '<div class="tl-row">', plate(s["logo"]), '<div class="tl-text">',
           f'<p class="tl-dates">{esc(s["dates"])}</p>',
           f'<h{level} class="tl-org">{esc(s["org"])}</h{level}>',
           f'<p class="tl-role">{esc(s["role"])}</p>']
    if s.get("line"):
        out.append(f'<p class="tl-line">{esc(s["line"])}</p>')
    if s.get("link"):
        out.append(f'<a class="tl-link" {link(s["link"]["url"])}>{esc(s["link"]["label"])} '
                   '<span class="arrow" aria-hidden="true">&rarr;</span></a>')
    out += ['</div>', '</div>']
    if s.get("inside"):
        out.append('<ol class="tl-inside">')
        out += [inside(x, level + 1) for x in s["inside"]]
        out.append('</ol>')
    return "\n".join(out + ['</li>'])


def piece(p, level):
    icon = f'<img class="tl-icon" src="{need(LOGOS / p["icon"])}" alt="" width="34" height="34" loading="lazy" />' if p.get("icon") else ""
    note = f'<span class="tl-piece-note">{esc(p["note"])}</span>' if p.get("note") else ""
    kind = " tl-piece-icon" if icon else ""
    title = f'<em>{esc(p["title"])}</em>' if p.get("italic") else esc(p["title"])
    return (f'<li><a class="tl-piece{kind}" {link(p["url"])}>{icon}<span class="tl-piece-main">'
            f'<span class="tl-piece-title">{title}</span>{note}'
            f'<span class="tl-piece-meta">{esc(p["meta"])} <span class="arrow" aria-hidden="true">&rarr;</span></span>'
            f'</span></a></li>')


def tucked(s, level):
    """An entry folded into a bare dot on the line. Clicking the dot opens it."""
    return "\n".join([
        f'<li class="tl-stop tl-minor tl-tucked" data-year="{esc(s["year"])}" data-nosnippet>',
        f'<details><summary aria-label="{esc(s["dates"])}"></summary>',
        '<div class="tl-row">', plate(s["logo"]), '<div class="tl-text">',
        f'<p class="tl-dates">{esc(s["dates"])}</p>',
        f'<h{level} class="tl-org">{esc(s["org"])}</h{level}>',
        f'<p class="tl-role">{esc(s["role"])}</p>',
        '</div>', '</div>', '</details>', '</li>'])


def inside(x, level):
    kind = branch if "branch" in x else tucked if x.get("tucked") else stop
    return kind(x, level)


def branch(b, level):
    dates = f' <span class="tl-branch-dates">{esc(b["dates"])}</span>' if b.get("dates") else ""
    out = [f'<li class="tl-stop tl-branch" data-year="{esc(b["year"])}">',
           f'<h{level} class="tl-branch-name">{esc(b["branch"])}{dates}</h{level}>']
    if b.get("line"):
        out.append(f'<p class="tl-line">{esc(b["line"])}</p>')
    out += ['<ul class="tl-pieces">'] + [piece(p, level) for p in b["items"]] + ['</ul>']
    if b.get("more"):
        out += [f'<details class="tl-more"><summary>{esc(b["more_label"])}</summary>', '<ul class="tl-pieces">']
        out += [piece(p, level) for p in b["more"]] + ['</ul>', '</details>']
    return "\n".join(out + ['</li>'])


contact = DATA["contact"]
parts = {
    "intro": f'<p class="masthead-bio">{esc(DATA["intro"])}</p>',
    "timeline": '<ol class="tl-list">\n' + "\n".join(stop(s, 3) for s in DATA["timeline"]) + "\n</ol>",
    "contact": f'<h2 class="tl-branch-name" id="contact">{esc(contact["label"])}</h2>\n<div class="masthead-links">\n'
           + "\n".join(f'<a {link(l["url"])}>{esc(l["label"])}</a>' for l in contact["links"]) + "\n</div>",
}

page = PAGE.read_text(encoding="utf-8")
for name, text in parts.items():
    page, n = re.subn(rf"(<!-- {name}:start -->).*?(<!-- {name}:end -->)",
                      lambda m: f"{m[1]}\n{text}\n{m[2]}", page, flags=re.S)
    if n != 1:
        sys.exit(f"Couldn't find the {name} markers in {PAGE}; nothing changed.")
PAGE.write_text(page, encoding="utf-8", newline="\n")
print(f"Wrote {PAGE}")
