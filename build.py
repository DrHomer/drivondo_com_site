#!/usr/bin/env python3
"""Builds drivondo.com: the folder public/ from the template, the texts and static/.

  templates/page.html   the page, the same for every language
  templates/404.html    "Page not found"
  templates/icons.json  the icons of the features: 24 x 24 stroke paths by name
  templates/lang.js     the script that picks the language, put into every page
  texts/<code>.json     the texts of one language; en.json is the original
  static/               the files that go to the site as they are; among them
                        screen-dark.webp and screen-light.webp, the app as it
                        looks (540 x 1200), and og.jpg, the picture of a link
                        to the site (1200 x 675)
  public/               the site: made anew at every run, never edited by hand

English is the page at the root, every other language has a folder named by
its code: public/index.html, public/ru/index.html. The build also writes
404.html, sitemap.xml and robots.txt.

A new language: texts/<code>.json with every key of en.json translated,
static/google-play-badge-<code>.png (Google's badge in that language, cut to
the badge itself) and, if the language has a video of its own,
static/video-<code>.jpg with "video_id" and "video_title" in its texts.
Without them the page shows the English video. "flag" names the picture
in static/flags/ shown beside the language in the lists; a language
without the key has no flag. A language written from right to left has
"dir": "rtl". Then run this script: it refuses a language
with a text missing or left over.

In a text, [words](name) is a link: name is one of LINKS below. The icon of
a feature is named once, in the original: "icon" is a name of icons.json.

Usage: ./build.py
"""

import html
import json
import re
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEXTS = HERE / "texts"
STATIC = HERE / "static"
TEMPLATES = HERE / "templates"
PUBLIC = HERE / "public"

SITE = "https://drivondo.com"
ORIGINAL = "en"     # the language of the root page, and of the texts to translate

EMAIL = "support@drivondo.com"

LINKS = {
    "privacy": "https://driver-app.drivondo.com/privacy",
    "delete": "https://driver-app.drivondo.com/delete-account",
    "channel": "https://www.youtube.com/@Drivondo",
}
# utm_source tells the Play Console that the visit came from the badge; the
# QR code has its own (make-qr.py).
PLAY = ("https://play.google.com/store/apps/details?id=com.drivondo.driver"
        "&referrer=utm_source%3Ddrivondo_com_badge")

BADGE_HEIGHT = 56   # px, as style.css shows it
# A link that leaves the site opens in a new tab; page.html writes the same.
NEW_TAB = ' target="_blank" rel="noopener"'
VIDEO_KEYS = {"video_id", "video_title"}    # both or neither
OPTIONAL = VIDEO_KEYS | {"flag", "dir"}


def fail(message):
    sys.exit(f"build: {message}")


def text(value):
    """A text as HTML: escaped, its [words](name) made links."""
    def link(match):
        if match.group(2) not in LINKS:
            fail(f"a text links to ({match.group(2)}), LINKS has no such name: {value!r}")
        return f'<a href="{LINKS[match.group(2)]}"{NEW_TAB}>{match.group(1)}</a>'
    return re.sub(r"\[([^\]]+)\]\((\w+)\)", link, html.escape(value, quote=True))


def link_names(value):
    return sorted(re.findall(r"\]\((\w+)\)", value))


def load():
    """The texts of every language by its code, checked against the original."""
    texts = {}
    for path in sorted(TEXTS.glob("*.json")):
        try:
            texts[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            fail(f"{path.name}: {error}")
    if ORIGINAL not in texts:
        fail(f"texts/{ORIGINAL}.json is missing")

    original = texts[ORIGINAL]
    icons = json.loads((TEMPLATES / "icons.json").read_text(encoding="utf-8"))
    for index, feature in enumerate(original["features"], 1):
        if feature.get("icon") not in icons:
            fail(f"texts/{ORIGINAL}.json: feature {index} needs an icon of templates/icons.json")
    for code, own in texts.items():
        where = f"texts/{code}.json"
        missing = set(original) - set(own) - OPTIONAL
        extra = set(own) - set(original) - OPTIONAL
        if missing or extra:
            fail(f"{where}: missing {sorted(missing)}, left over {sorted(extra)}")
        if len(VIDEO_KEYS & set(own)) == 1:
            fail(f"{where}: video_id and video_title go together")
        if len(own["features"]) != len(original["features"]):
            fail(f"{where}: {len(own['features'])} features, the original has {len(original['features'])}")
        for key, value in own.items():
            if key == "features":
                for index, (feature, source) in enumerate(zip(value, original["features"]), 1):
                    if set(feature) - {"icon"} != {"title", "text"} or not all(feature.values()):
                        fail(f"{where}: feature {index} needs a title and a text")
                    if "icon" in feature and code != ORIGINAL:
                        fail(f"{where}: feature {index}: the icon is named in the original only")
                    if link_names(feature["text"]) != link_names(source["text"]):
                        fail(f"{where}: feature {index} has other links than the original")
            elif not isinstance(value, str) or not value.strip():
                fail(f"{where}: {key} is empty")
            elif link_names(value) != link_names(original.get(key, "")):
                fail(f"{where}: {key} has other links than the original")
        if not (STATIC / f"google-play-badge-{code}.png").is_file():
            fail(f"static/google-play-badge-{code}.png is missing")
        if "video_id" in own and not (STATIC / f"video-{code}.jpg").is_file():
            fail(f"static/video-{code}.jpg is missing")
        if own.get("dir", "ltr") not in ("ltr", "rtl"):
            fail(f"{where}: dir is \"ltr\" or \"rtl\"")
        if "flag" in own and not (STATIC / "flags" / f"{own['flag']}.svg").is_file():
            fail(f"{where}: static/flags/{own['flag']}.svg is missing")
    return texts, icons


def ordered(texts):
    """The codes as the lists show them: by name, the Latin script first."""
    return sorted(texts, key=lambda code: (not texts[code]["name"][0].isascii(),
                                           texts[code]["name"].casefold()))


def folder(code):
    return "" if code == ORIGINAL else code + "/"


def png_size(path):
    data = path.read_bytes()[:24]
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        fail(f"{path.name} is not a PNG")
    return struct.unpack(">II", data[16:24])


def flag(own, root, in_list=False):
    """The flag of a language as a picture; in a list a language without one
    keeps the place of the flag empty, so that the names stay in one column."""
    if "flag" not in own:
        return '<span class="flag none"></span>' if in_list else ""
    lazy = ' loading="lazy"' if in_list else ""
    return (f'<img class="flag" src="{root}flags/{own["flag"]}.svg" alt="" '
            f'width="21" height="14"{lazy}>')


def filled(template, values, where):
    def value(match):
        if match.group(1) not in values:
            fail(f"{where}: the template asks for {{{{{match.group(1)}}}}}, there is no such value")
        return values[match.group(1)]
    return re.sub(r"\{\{(\w+)\}\}", value, template)


def script(path):
    """A script to put into a page: its lines without the comments."""
    lines = [line for line in path.read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.lstrip().startswith("//")]
    code = "\n".join(lines) + "\n"
    if "</" in code or "<!--" in code:
        fail(f"{path.name}: a script inside a page cannot have '</' or '<!--' in it")
    return code


def structured_data(texts, codes):
    """Whose site this is, in the words of schema.org: a search engine takes
    the name of the site and its logo from here."""
    owner = f"{SITE}/#organization"
    data = {"@context": "https://schema.org", "@graph": [
        {"@type": "Organization", "@id": owner, "name": "Drivondo", "url": f"{SITE}/",
         "logo": f"{SITE}/logo-120.png", "email": EMAIL, "sameAs": [LINKS["channel"]]},
        {"@type": "WebSite", "@id": f"{SITE}/#website", "name": "Drivondo", "url": f"{SITE}/",
         "publisher": {"@id": owner},
         "inLanguage": [texts[code]["lang"] for code in codes]},
    ]}
    # "</" would end the script tag the data sits in.
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def page(code, texts, codes, icons, template, shared):
    own = texts[code]
    root = "" if code == ORIGINAL else "../"
    # A language without a video of its own shows the original's.
    video_code = code if "video_id" in own else ORIGINAL
    width, height = png_size(STATIC / f"google-play-badge-{code}.png")

    alternates = [f'<link rel="alternate" hreflang="{other}" href="{SITE}/{folder(other)}">'
                  for other in codes]
    alternates.append(f'<link rel="alternate" hreflang="x-default" href="{SITE}/">')

    language_links = []
    for other in codes:
        current = ' aria-current="page"' if other == code else ""
        language_links.append(
            f'        <li><a href="{root + folder(other) or "./"}" lang="{texts[other]["lang"]}" '
            f'hreflang="{other}" data-lang="{other}"{current}>'
            f'{flag(texts[other], root, in_list=True)}{html.escape(texts[other]["name"])}</a></li>')

    video_links = [
        f'      <a href="https://www.youtube.com/watch?v={texts[other]["video_id"]}" '
        f'lang="{texts[other]["lang"]}" hreflang="{other}"{NEW_TAB}>{html.escape(texts[other]["name"])}</a>'
        for other in codes if "video_id" in texts[other] and other != video_code]

    features = [
        f"        <li>\n"
        f'          <svg class="icon" viewBox="0 0 24 24" aria-hidden="true">'
        f'<path d="{icons[source["icon"]]}"/></svg>\n'
        f"          <h3>{text(feature['title'])}</h3>\n"
        f"          <p>{text(feature['text'])}</p>\n"
        f"        </li>"
        for feature, source in zip(own["features"], texts[ORIGINAL]["features"])]

    values = {key: text(value) for key, value in own.items() if isinstance(value, str)}
    values.update({
        "code": code,
        "dir": own.get("dir", "ltr"),
        "codes": " ".join(codes),
        "root": root,
        "flag_image": flag(own, root),
        "site": SITE,
        "email": EMAIL,
        "url": f"{SITE}/{folder(code)}",
        "play": html.escape(PLAY),
        "badge_width": str(round(BADGE_HEIGHT * width / height)),
        "alternates": "\n".join(alternates),
        "language_links": "\n".join(language_links),
        "video_code": video_code,
        "video_id": texts[video_code]["video_id"],
        "video_title": html.escape(texts[video_code]["video_title"], quote=True),
        "video_links": " ·\n".join(video_links) + ".",
        "features": "\n".join(features),
        # The policy pages are in English only.
        "policy_language": "" if code == ORIGINAL else f' hreflang="{ORIGINAL}"',
        **LINKS,
        **shared,
    })
    return filled(template, values, "templates/page.html")


def not_found(texts, codes, template):
    links = "\n".join(
        f'        <li><a href="/{folder(code)}" lang="{texts[code]["lang"]}" hreflang="{code}">'
        f'{flag(texts[code], "/")}{html.escape(texts[code]["name"])}</a></li>' for code in codes)
    return filled(template, {"home_links": links}, "templates/404.html")


def sitemap(codes):
    alternates = "".join(
        f'    <xhtml:link rel="alternate" hreflang="{code}" href="{SITE}/{folder(code)}"/>\n'
        for code in codes)
    urls = "".join(f"  <url>\n    <loc>{SITE}/{folder(code)}</loc>\n{alternates}  </url>\n"
                   for code in codes)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + urls + "</urlset>\n")


def main():
    texts, icons = load()
    codes = ordered(texts)
    template = (TEMPLATES / "page.html").read_text(encoding="utf-8")
    # The same in every page.
    shared = {"lang_script": script(TEMPLATES / "lang.js"),
              "structured_data": structured_data(texts, codes)}

    if PUBLIC.exists():
        shutil.rmtree(PUBLIC)
    shutil.copytree(STATIC, PUBLIC, ignore=shutil.ignore_patterns(".*"))
    for code in codes:
        out = PUBLIC / folder(code) / "index.html"
        out.parent.mkdir(exist_ok=True)
        out.write_text(page(code, texts, codes, icons, template, shared), encoding="utf-8")
    (PUBLIC / "404.html").write_text(
        not_found(texts, codes, (TEMPLATES / "404.html").read_text(encoding="utf-8")),
        encoding="utf-8")
    (PUBLIC / "sitemap.xml").write_text(sitemap(codes), encoding="utf-8")
    (PUBLIC / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    print(f"build: public/: {len(codes)} languages: {' '.join(codes)}")


if __name__ == "__main__":
    main()
