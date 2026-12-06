#!/usr/bin/env python3
"""Build the section library: one page showing every section the site can use.

It uses the same functions and stylesheet as the real site, so what you see in
the library is exactly what goes on the page. It is written to
design/section-library/ and is never published with the site.

Usage:
    python3 tools/build_library.py
"""
from __future__ import annotations

import datetime as dt
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402

OUT = build.ROOT / "design" / "section-library"
PREVIEW = build.ROOT / "design" / "site-preview"   # the real home page, for the Design check in CI

# name, what it is for, when to use it
SECTIONS = [
    ("Hero", "The opening screen. The hall photo fills a rounded frame under a side shade, with the headline, "
     "the Sunday time and two gold buttons low on the left, and the next service card on the right.",
     "Once, at the top of the home page. The next service date moves on by itself each night."),
    ("Fact strip", "A slow moving line of short facts already on the page. It stops on hover and on keyboard focus, "
     "has a pause button, and stands still for anyone who asks for less motion.",
     "Straight under the hero, once."),
    ("Card panel", "Tall white cards, one per choice; the whole card is a link.",
     "When a visitor has to pick where to go next. On the live site it only appears once a pathway is published."),
    ("Join us cards", "Four cards in two rows: In person (wide, with the stage photo) and Online (the livestream "
     "picture behind it), then Children and the verse of the day (wide, with the Bible picture). Every action is a gold button.",
     "For the ways to join on Sunday. The verse card shows the verse when there is one, otherwise a Bible App button."),
    ("Children and young people", "Three tinted cards: preteen classes, the teenage class and KICC Royals.",
     "Where the Children card's What to expect button points."),
    ("Theme panel", "The month's graphic, shown whole, on a dark stage beside the title and passage.",
     "For this month's theme, or any one big thing you want people to notice."),
    ("Visit and questions", "The visit facts on a white card, beside questions guests often ask that open when tapped.",
     "For details people act on: times, address, travel, parking."),
    ("Pastor's word", "The pastor's photo in a circle beside a short message in his own words. It ends with a thank you, "
     "his name, then a line on who leads the church.",
     "For the pastor's word corner. The sample text is a stand in."),
    ("Tell us you visited and footer", "A deep navy stage with a soft glow and the gold welcome form button, then the footer "
     "with contact details, Instagram, Facebook and the copyright line.",
     "At the end of every page, always together."),
]


def label(n: int, name: str, what: str, when: str) -> str:
    return f"""
<div class="lib-label" id="section-{n}">
  <div class="wrap">
    <p class="lib-name"><span class="lib-num">{n}</span> {build.e(name)}</p>
    <p class="lib-what">{build.e(what)}</p>
    <p class="lib-when"><strong>Use it:</strong> {build.e(when)}</p>
  </div>
</div>"""


def main() -> int:
    content = build.CONTENT
    today = dt.datetime.now(build.LONDON).date()
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "images").mkdir(parents=True)
    # The site editor's files are left out: these copies are only for looking at.
    shutil.copytree(build.ASSETS, OUT / "assets", ignore=shutil.ignore_patterns("admin"))

    photos = {}
    for name, width, aspect in build.PHOTO_SLOTS:
        src = build.find_image(content / "photos", name)
        photos[name] = build.process_image(src, OUT / "images", name, width, aspect) if src else None

    theme = build.pick_theme(build.load_themes(content / "themes"), today)
    theme_pic = build.process_image(theme.image, OUT / "images", f"theme-{theme.month}", 1920) \
        if theme and theme.image else None

    # Draft pathways are shown so the card panel can be seen with real titles.
    pathways = build.load_pathways(content / "pathways", include_drafts=True)
    for p in pathways:
        p.fields.setdefault("line", "")
        if not p.fields["line"]:
            p.fields["line"] = "One short line from this pathway's text file goes here."

    settings = build.parse_fields(build.read_text(content / "settings.txt"), build.SETTINGS_KEYS)
    build.set_site(settings, content, OUT)
    headline = settings.get("headline") or build.DEFAULTS["headline"]
    lead = settings.get("lead") or build.DEFAULTS["lead"]
    youtube = build.safe_url(settings.get("youtube link"), build.YOUTUBE_HOSTS)
    form_url = build.safe_url(settings.get("form link"), build.FORM_HOSTS)

    # Sample states so every section can be seen filled in. Library only.
    sample_verse = None
    if theme and theme.fields.get("passage"):
        sample_verse = {"reference": theme.fields.get("reference", ""), "text": theme.fields["passage"],
                        "version": theme.fields.get("translation", ""), "from_theme": True,
                        "copyright": ""}
    pastor_word = build.load_pastor_word(content)
    message = (theme.fields.get("word from the pastor") if theme else "") or pastor_word.get("message") \
        or "The pastor's own message appears here, in his words. Three or four sentences reads best."
    parts = [
        build.section_hero(headline, lead, photos.get("church"), today=today),
        build.section_fact_strip(),
        build.section_card_panel(pathways),
        build.section_three_columns(youtube, photos.get("visit"), photos.get("online"), sample_verse, today,
                                    theme, photos.get("verse")),
        build.section_children(),
        build.section_feature(theme, theme_pic),
        build.section_info_panel(photos.get("visit"), youtube=youtube),
        build.section_pastor_word(photos.get("pastor"), pastor_word, message),
        build.connect_card(form_url),
    ]

    page = build.head("Section library | KICC Romford", "Every section the welcome site can use.", "")
    page = page.replace('<link rel="stylesheet" href="assets/css/site.css">',
                        '<link rel="stylesheet" href="assets/css/site.css">\n'
                        '<link rel="stylesheet" href="assets/css/library.css">')
    toc = "\n".join(f'<li><a href="#section-{i}">{i}. {build.e(n)}</a></li>'
                    for i, (n, _, _) in enumerate(SECTIONS, 1))
    out = [page, '<main id="main">', f"""
<div class="lib-intro">
  <div class="wrap">
    <h1>Section library</h1>
    <p>Every section the welcome site can use, built from the same code and styles as the real site. To plan a page, list the sections by name in the order you want, for example "Hero, Three columns, Info panel, Connect card".</p>
    <p>They all share one system: 24px corners, the same edges, the same gap between sections and the same text sizes. That is what makes them look like one site.</p>
    <ul class="lib-toc" role="list">{toc}</ul>
  </div>
</div>"""]
    for i, ((name, what, when), html_part) in enumerate(zip(SECTIONS, parts), 1):
        out.append(label(i, name, what, when))
        out.append(html_part)
    out.append("</main>")
    out.append(build.footer())
    (OUT / "index.html").write_text("\n".join(out), encoding="utf-8")
    print(f"section library written to {OUT.relative_to(build.ROOT)}/index.html")

    # A built copy of the real site for the Design check (secure-build/config.toml
    # [design] site). Built without the verse key, and without the site editor.
    if PREVIEW.exists():
        shutil.rmtree(PREVIEW)
    build.main(["--out", str(PREVIEW)])
    for extra in (PREVIEW / "admin", PREVIEW / "assets" / "admin", PREVIEW / build.SHORT_LINK):
        if extra.exists():
            shutil.rmtree(extra)
    print(f"site preview written to {PREVIEW.relative_to(build.ROOT)}/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
