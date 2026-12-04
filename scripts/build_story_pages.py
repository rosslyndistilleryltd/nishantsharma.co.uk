#!/usr/bin/env python3
"""Build /story/ and one page per story part from the chapters in index.html.

The home page stays the source of truth. Re-run this after editing any chapter:
    python3 scripts/build_story_pages.py
Requires beautifulsoup4.
"""
import copy, datetime, html, json, os, re
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://nishantsharma.co.uk"
PERSON = SITE + "/#nishant"

PARTS = [
    ("assam", "Part one",
     "Part one of Nishant Sharma’s story: a river town, a lantern and a family memory, and how a great-grandfather in Dibrugarh’s tea country first met Scotch whisky."),
    ("punjab", "Part two",
     "Part two of Nishant Sharma’s story: Jalandhar and Amritsar, 2000 to 2007. A family move, a world that collided, the quiet about money and the lamp they kept lit."),
    ("the-crossing", "Part three",
     "Part three of Nishant Sharma’s story: February 2007, one flight from Amritsar to London with five hundred pounds and no way back, then on to Glasgow."),
    ("the-work", "Part four",
     "Part four of Nishant Sharma’s story: dishwasher, waiter and front of house in Glasgow, a thousand strangers, the ledger in Edinburgh, and a call home in 2017."),
    ("the-building", "Part five",
     "Part five of Nishant Sharma’s story: a hundred teas, the Rutland Square name, a fall and a return, and what comes next with Rosslyn and SPIRITUS Capital."),
]
HUB_TITLE = "The Dibrugarh Boy: Nishant Sharma’s Story in Five Parts"
HUB_DESC = ("The story of Nishant Sharma in five parts and sixteen chapters, from the tea country of Assam "
            "through Punjab to Scotland, Rutland Square Spirits and what comes next.")

EXTRA_CSS = """
.ch2{margin:64px 0 0;padding-top:34px;border-top:1px solid rgba(74,61,99,.2)}
.upd+.ch2{margin-top:0;padding-top:0;border-top:0}
.chmeta{font-size:13px;letter-spacing:.18em;text-transform:uppercase;color:var(--rose-deep);margin:0 0 8px}
.verse{font-style:italic;margin:18px 0 22px;padding-left:18px;border-left:2px solid var(--gold)}
blockquote{margin:28px 0;padding:0 0 0 22px;border-left:2px solid var(--gold);font-style:italic;font-size:1.1em}
blockquote cite{display:block;margin-top:8px;font-style:normal;font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--rose-deep)}
figure{margin:30px 0}figure img{display:block;width:100%;height:auto;max-height:78vh;object-fit:cover}
figcaption{font-size:14px;font-style:italic;color:var(--rose-deep);margin-top:8px}figcaption b{font-style:normal;font-weight:700;margin-right:8px}
.narr{font-style:italic;text-align:center;margin:44px 0 0;color:var(--rose-deep)}
.pager{display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap;margin:64px 0 0;padding-top:24px;border-top:1px solid rgba(74,61,99,.2)}
.parts{list-style:none;padding:0}.parts li{padding:14px 0;border-bottom:1px solid rgba(74,61,99,.16);margin:0}
.parts a{font-size:1.15em}.parts span{display:block;font-size:14px;font-style:italic;color:var(--rose-deep)}
.bc{font-size:12px;letter-spacing:.16em;text-transform:uppercase;margin:0 0 18px}.bc a{text-decoration:none}
"""


def esc(s):
    return html.escape(s, quote=True)


def shell_parts():
    """Head (fonts and styles) and footer from the press pack, the site's plain reading layout."""
    s = open(os.path.join(ROOT, "press-pack", "index.html"), encoding="utf-8").read()
    style = s[s.find("<link rel=\"preload\""):s.find("</style>")]
    style = style.replace("../assets/", "/assets/")
    footer = s[s.find("<footer>"):s.find("</footer>") + len("</footer>")]
    footer = footer.replace('href="../', 'href="/').replace(" aria-current=page", "")
    footer = footer.replace('<a href="/press-pack/">Press pack</a>',
                            '<a href="/press-pack/">Press pack</a><a href="/story/">The story</a>')
    return style, footer


def head(title, desc, path, image, ld):
    url = SITE + path
    return (
        '<!DOCTYPE html>\n<html lang="en-GB"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">'
        '<meta name="robots" content="index, follow, max-image-preview:large">'
        '<meta name="theme-color" content="#1A1530">\n'
        '<meta property="og:type" content="article"><meta property="og:site_name" content="Nishant Sharma">'
        f'<meta property="og:locale" content="en_GB"><meta property="og:title" content="{esc(title)}">'
        f'<meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}">'
        f'<meta property="og:image" content="{image}"><meta name="twitter:card" content="summary_large_image">'
        f'<link rel="manifest" href="/site.webmanifest"><link rel="canonical" href="{url}">'
        '<link rel="icon" href="/assets/favicon.png"><link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">\n'
        f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False, separators=(",", ":"))}</script>\n'
    )


def body_open():
    return ('</style></head>\n<body><a class="skip" href="#main">Skip to content</a>\n'
            '<header><a class="brand" href="/"><img src="/assets/crest-mark-96.webp" alt="" width="30" height="40">'
            '<i></i><span>Nishant Sharma</span></a><a class="back" href="/">Return to the website</a></header>\n'
            '<div class="tartan" aria-hidden="true"></div>\n<main id="main">')


def clean_figure(fig, first):
    fig = copy.copy(fig)
    img = fig.find("img")
    for tag in fig.find_all(True):
        for a in ("class", "style", "data-scene"):
            if tag.name != "img" or a != "style":
                tag.attrs.pop(a, None)
    src = img["src"]
    img["src"] = src if src.startswith(("/", "http")) else "/" + src
    img.attrs.pop("aria-hidden", None)
    img["loading"] = "eager" if first else "lazy"
    img["decoding"] = "async"
    plate = fig.find("div")
    if plate is not None:
        plate.unwrap()
    return str(fig), SITE + img["src"]


def chapter_html(ch, first):
    out, images = [], []
    numeral = ch.find(class_="dia").get_text(strip=True)
    title = ch.find("h3").get_text(" ", strip=True)
    meta = " · ".join(x for x in [f"Chapter {numeral}", ch.get("data-year", ""), ch.get("data-place", "")] if x)
    out.append(f'<section class="ch2" id="chapter-{numeral.lower()}" aria-labelledby="h-{numeral.lower()}">'
               f'<p class="chmeta">{esc(meta)}</p><h2 id="h-{numeral.lower()}">{esc(title)}</h2>')
    verse = ch.find(class_="verse")
    if verse:
        lines = [esc(s.get_text(" ", strip=True)) for s in verse.find_all("span")]
        out.append('<p class="verse">' + "<br>".join(lines) + "</p>")
    body = ch.find(class_="body")
    if body:
        for p in body.find_all("p"):
            p = copy.copy(p)
            p.attrs = {}
            out.append(str(p))
    for q in ch.find_all("blockquote"):
        q = copy.copy(q)
        for t in q.find_all(True):
            t.attrs = {}
        q.attrs = {}
        out.append(str(q))
    figs = [f for f in ch.find_all("figure") if f.find("img")]  # the animated SVG flight map stays on the home page
    for i, fig in enumerate(figs):
        f, img = clean_figure(fig, first and i == 0)
        out.append(f)
        images.append(img)
    out.append("</section>")
    return "\n".join(out), title, images


def main():
    soup = BeautifulSoup(open(os.path.join(ROOT, "index.html"), encoding="utf-8").read(), "html.parser")
    style, footer = shell_parts()
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()
    hub_items = []
    built = []
    for n, (slug, label, desc) in enumerate(PARTS, start=1):
        part = soup.find(id=f"part{n}")
        name = part.find("header").find("h2").get_text(" ", strip=True)
        tagline = part.find("header").find_all("p")[1].get_text(" ", strip=True)
        blocks, titles, images = [], [], []
        narrs = part.find_all("p", class_="narr")
        for i, ch in enumerate(part.find_all("article", class_="ch")):
            h, t, imgs = chapter_html(ch, i == 0)
            blocks.append(h)
            titles.append(t)
            images += imgs
            nxt = ch.find_next_sibling()
            if nxt is not None and nxt.name == "p" and "narr" in (nxt.get("class") or []):
                blocks.append(f'<p class="narr">{esc(nxt.get_text(" ", strip=True))}</p>')
        built.append((slug, label, name, tagline, desc, blocks, titles, images))
        hub_items.append((slug, label, name, tagline, titles))

    for idx, (slug, label, name, tagline, desc, blocks, titles, images) in enumerate(built):
        path = f"/story/{slug}/"
        title = f"{name} ({label}) | The Dibrugarh Boy | Nishant Sharma"
        image = images[0] if images else SITE + "/og-image.jpg"
        ld = [
            {"@context": "https://schema.org", "@type": "Article", "@id": SITE + path + "#article",
             "headline": f"{name}: {tagline}", "description": desc, "inLanguage": "en-GB",
             "url": SITE + path, "mainEntityOfPage": SITE + path, "image": images[:3] or [image],
             "author": {"@id": PERSON}, "publisher": {"@id": PERSON}, "about": {"@id": PERSON},
             "dateModified": now,
             "isPartOf": {"@type": "CreativeWorkSeries", "@id": SITE + "/story/#series", "name": "The Dibrugarh Boy",
                          "url": SITE + "/story/"},
             "position": idx + 1},
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": "The story", "item": SITE + "/story/"},
                {"@type": "ListItem", "position": 3, "name": name, "item": SITE + path}]},
        ]
        prev_ = built[idx - 1] if idx > 0 else None
        next_ = built[idx + 1] if idx + 1 < len(built) else None
        pager = '<nav class="pager" aria-label="Story parts">'
        pager += (f'<a href="/story/{prev_[0]}/" rel="prev">← {esc(prev_[1])}: {esc(prev_[2])}</a>'
                  if prev_ else '<a href="/story/">← All five parts</a>')
        pager += (f'<a href="/story/{next_[0]}/" rel="next">{esc(next_[1])}: {esc(next_[2])} →</a>'
                  if next_ else '<a href="/#s-work">The work today →</a>')
        pager += "</nav>"
        doc = (head(title, desc, path, image, ld) + style + EXTRA_CSS + body_open() +
               '<p class="bc"><a href="/">Home</a> · <a href="/story/">The story</a></p>'
               f'<p class="ey">The Dibrugarh Boy · {esc(label)}</p><h1>{esc(name)}</h1>'
               f'<p class="upd">{esc(tagline)}</p>\n' + "\n".join(blocks) + pager + "</main>\n" + footer +
               "\n</body></html>\n")
        os.makedirs(os.path.join(ROOT, "story", slug), exist_ok=True)
        open(os.path.join(ROOT, "story", slug, "index.html"), "w", encoding="utf-8").write(doc)

    items = "".join(
        f'<li><a href="/story/{s}/">{esc(l)}: {esc(n)}</a><span>{esc(t)} Chapters: {esc(", ".join(ts))}.</span></li>'
        for s, l, n, t, ts in hub_items)
    ld = [
        {"@context": "https://schema.org", "@type": "CreativeWorkSeries", "@id": SITE + "/story/#series",
         "name": "The Dibrugarh Boy", "description": HUB_DESC, "url": SITE + "/story/", "inLanguage": "en-GB",
         "author": {"@id": PERSON}, "about": {"@id": PERSON},
         "hasPart": [{"@id": f"{SITE}/story/{s}/#article"} for s, *_ in hub_items]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "The story", "item": SITE + "/story/"}]},
    ]
    doc = (head(HUB_TITLE + " | Nishant Sharma" if len(HUB_TITLE) < 50 else HUB_TITLE, HUB_DESC, "/story/",
                SITE + "/og-image.jpg", ld) + style + EXTRA_CSS + body_open() +
           '<p class="bc"><a href="/">Home</a></p><p class="ey">Nishant Sharma</p><h1>The Dibrugarh Boy</h1>'
           '<p class="upd">Five parts, sixteen chapters.</p>'
           "<p>I didn’t inherit a distillery. I inherited a story. Read it part by part below, "
           'or <a href="/#s-story">as one journey on the home page</a>.</p>'
           f'<ol class="parts">{items}</ol></main>\n' + footer + "\n</body></html>\n")
    open(os.path.join(ROOT, "story", "index.html"), "w", encoding="utf-8").write(doc)
    print("built", len(built), "parts + hub")


if __name__ == "__main__":
    main()
