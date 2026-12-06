#!/usr/bin/env python3
"""Build the KICC Romford welcome site into dist/.

Reads plain text content from content/, processes photos, fetches the verse of
the day (only when the YOUVERSION_APP_KEY environment variable is set) and
writes a static site with no JavaScript.

Usage:
    python3 tools/build.py            # build into dist/
    python3 tools/build.py --today 2027-01-15   # build as if it were that date

Security notes
- Every piece of content is HTML escaped before it is written (AC05).
- Links from content files must be https and, where it matters, on an allowed host.
- Photos are decoded and re-encoded, which drops all hidden data such as GPS.
- The YouVersion key is read from the environment only and never printed (AC08).
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import shutil
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
ASSETS = ROOT / "assets"
DIST = ROOT / "dist"
LONDON = ZoneInfo("Europe/London")

# Decoding very large images can exhaust memory; refuse anything bigger.
Image.MAX_IMAGE_PIXELS = 50_000_000
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
IMAGE_TYPES = (".jpg", ".jpeg", ".png", ".webp")

# Fixed facts, in the church's own words (see DESIGN.md, Voice).
CHURCH = {
    "name": "KICC Romford",
    "time": "Every Sunday, 11am to 1.30pm",
    "address": "1A Carlisle Road, off Victoria Road, Romford RM1 2QP",
    "email": "kicc_romford@kicc.org.uk",
    "maps": "https://www.google.com/maps/search/?api=1&query=1A+Carlisle+Road+Romford+RM1+2QP",
    "privacy": "https://www.kicc.org.uk/privacy-policy/",
    "kicc": "https://www.kicc.org.uk/",
    "bible_app": "https://www.bible.com/verse-of-the-day",
}

DEFAULTS = {
    "headline": "Welcome to church.",
    "lead": "See what a Sunday looks like, where we meet and how to get there. "
            "Then let us know you came, so we can say hello.",
    "bible version": "113",
}

SETTINGS_KEYS = ["headline", "lead", "form link", "youtube link", "instagram link", "facebook link",
                 "bible version", "github repository", "editor sign in helper"]
THEME_KEYS = ["published", "title", "passage", "reference", "translation",
              "encouragement", "image description", "daily verses",
              "word from the pastor", "pastor approved"]
PASTOR_KEYS = ["title", "message", "signed"]
PATHWAY_KEYS = ["published", "order", "icon", "title", "line", "intro", "body",
                "next step", "button label", "button link", "image description"]

FORM_HOSTS = {"forms.office.com", "forms.cloud.microsoft"}
YOUTUBE_HOSTS = {"www.youtube.com", "youtube.com", "youtu.be", "m.youtube.com"}
INSTAGRAM_HOSTS = {"www.instagram.com", "instagram.com"}
FACEBOOK_HOSTS = {"www.facebook.com", "facebook.com", "m.facebook.com"}
REPO_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}$")
SUNDAY_WORD_LIMIT = 420

# Site wide parts used by the header and footer on every page. Filled in by main().
SITE: dict = {"logo": None, "instagram": None, "facebook": None}
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
PASSAGE_RE = re.compile(r"^[1-4A-Z]{3}\.\d{1,3}(?:\.\d{1,3}(?:-\d{1,3})?)?$")


# ---------------------------------------------------------------- content files

def parse_fields(text: str, keys: list[str]) -> dict[str, str]:
    """Parse "Key: value" lines. A line that does not start with a known key
    continues the previous value, so passages can run over several lines."""
    known = {k.lower() for k in keys}
    out: dict[str, str] = {}
    current = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.lstrip().startswith("#"):
            continue
        m = re.match(r"^\s*([A-Za-z][A-Za-z ]*?)\s*:\s?(.*)$", line)
        if m and m.group(1).strip().lower() in known:
            current = m.group(1).strip().lower()
            out[current] = m.group(2).strip()
        elif current is not None:
            if line.strip() == "" and out[current] == "":
                continue
            out[current] = out[current] + "\n" + line.strip()
    return {k: v.strip() for k, v in out.items()}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def is_yes(value: str | None) -> bool:
    return (value or "").strip().lower() in {"yes", "y", "true"}


def safe_url(value: str | None, hosts: set[str] | None = None) -> str | None:
    """Return the link only if it is https (and on an allowed host when given)."""
    if not value:
        return None
    value = value.strip()
    try:
        parts = urllib.parse.urlsplit(value)
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.netloc or parts.username or parts.password:
        return None
    host = (parts.hostname or "").lower()
    if hosts is not None and host not in hosts:
        return None
    return value


def e(text: str | None) -> str:
    """Escape text for HTML element content and attribute values."""
    return html.escape(text or "", quote=True)


def paragraphs(text: str | None) -> str:
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text or "") if b.strip()]
    return "\n".join(f"<p>{e(' '.join(b.splitlines()))}</p>" for b in blocks)


def lines_br(text: str | None) -> str:
    return "<br>".join(e(l.strip()) for l in (text or "").splitlines() if l.strip())


# ---------------------------------------------------------------- images

@dataclass
class Picture:
    large: str
    small: str
    width: int
    height: int


def find_image(folder: Path, stem: str) -> Path | None:
    for ext in IMAGE_TYPES:
        for cand in (folder / f"{stem}{ext}", folder / f"{stem}{ext.upper()}"):
            if cand.is_file():
                return cand
    return None


def crop_to(img: Image.Image, aspect: float) -> Image.Image:
    w, h = img.size
    if w / h > aspect:
        nw = int(h * aspect)
        left = (w - nw) // 2
        return img.crop((left, 0, left + nw, h))
    nh = int(w / aspect)
    top = (h - nh) // 2
    return img.crop((0, top, w, top + nh))


def process_image(src: Path, out_dir: Path, name: str, large_w: int,
                  aspect: float | None = None) -> Picture | None:
    """Re-encode an uploaded image as two clean JPEGs. Returns None if unusable."""
    try:
        if src.stat().st_size > MAX_UPLOAD_BYTES:
            print(f"warning: {src.name} is larger than 15 MB, skipped", file=sys.stderr)
            return None
        with Image.open(src) as opened:
            img = ImageOps.exif_transpose(opened).convert("RGB")
    except Exception:  # unreadable or not an image
        print(f"warning: {src.name} could not be read as an image, skipped", file=sys.stderr)
        return None
    if aspect:
        img = crop_to(img, aspect)
    out_dir.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for label, width in (("large", large_w), ("small", large_w // 2)):
        width = min(width, img.width)
        height = round(img.height * width / img.width)
        resized = img.resize((width, height), Image.LANCZOS)
        clean = Image.new("RGB", resized.size)  # fresh image: no EXIF, GPS or ICC carried over
        clean.paste(resized)
        fname = f"{name}-{width}.jpg"
        clean.save(out_dir / fname, "JPEG", quality=80, optimize=True, progressive=True)
        sizes[label] = (fname, width, height)
    return Picture(sizes["large"][0], sizes["small"][0], sizes["large"][1], sizes["large"][2])


def img_tag(pic: Picture, prefix: str, alt: str, sizes: str, cls: str = "",
            lazy: bool = True) -> str:
    small_w = int(re.search(r"-(\d+)\.jpg$", pic.small).group(1))
    lazy_attr = ' loading="lazy"' if lazy else ""
    return (f'<img class="{cls}" src="{prefix}{pic.large}" '
            f'srcset="{prefix}{pic.small} {small_w}w, {prefix}{pic.large} {pic.width}w" '
            f'sizes="{sizes}" width="{pic.width}" height="{pic.height}" '
            f'alt="{e(alt)}"{lazy_attr}>')


# ---------------------------------------------------------------- themes

@dataclass
class Theme:
    month: str
    fields: dict = field(default_factory=dict)
    image: Path | None = None


def load_themes(folder: Path) -> list[Theme]:
    themes: dict[str, Theme] = {}
    if not folder.is_dir():
        return []
    for p in folder.iterdir():
        if p.name.startswith(("_", ".")):
            continue
        m = MONTH_RE.match(p.stem)
        if not m:
            continue
        t = themes.setdefault(p.stem, Theme(p.stem))
        if p.suffix.lower() == ".txt":
            t.fields = parse_fields(read_text(p), THEME_KEYS)
        elif p.suffix.lower() in IMAGE_TYPES:
            t.image = p
    # Entries saved by the site editor (content/themes/*.json) override a text file
    # for the same month. Everything in them is checked before it is used.
    for p in sorted(folder.glob("*.json")):
        entry = load_theme_json(p, folder)
        if entry:
            month, fields, image = entry
            t = themes.setdefault(month, Theme(month))
            t.fields = {**t.fields, **fields}
            if image:
                t.image = image
    out = []
    for t in themes.values():
        published = is_yes(t.fields.get("published")) if t.fields else True
        if published and (t.image or t.fields.get("passage") or t.fields.get("title")):
            out.append(t)
    return sorted(out, key=lambda t: t.month)


def read_json(path: Path) -> dict | None:
    """A small JSON object from a content file, or None (with a warning) if it is not one."""
    try:
        if path.stat().st_size > 100_000:
            raise ValueError("file too large")
        data = json.loads(read_text(path))
        if not isinstance(data, dict):
            raise ValueError("not an object")
        return data
    except (OSError, ValueError) as exc:
        print(f"warning: {path.name} skipped: {type(exc).__name__}", file=sys.stderr)
        return None


def clean_text(value, limit: int) -> str:
    return str(value or "").replace("\r\n", "\n").strip()[:limit]


def load_theme_json(path: Path, folder: Path) -> tuple[str, dict, Path | None] | None:
    data = read_json(path)
    if data is None:
        return None
    month = clean_text(data.get("theme_month"), 7)
    if not MONTH_RE.match(month):
        print(f"warning: {path.name} skipped: month must look like 2027-01", file=sys.stderr)
        return None
    fields = {
        "title": clean_text(data.get("title"), 120),
        "passage": clean_text(data.get("passage"), 1200),
        "reference": clean_text(data.get("reference"), 80),
        "translation": clean_text(data.get("translation"), 20),
        "image description": clean_text(data.get("image_description"), 600),
        "daily verses": clean_text(data.get("daily_verses"), 2000),
        "published": "yes" if data.get("published", True) is not False else "no",
    }
    image = None
    name = Path(str(data.get("image") or "")).name   # a file name only: no folders, no "..", no web addresses
    if name:
        candidate = folder / name
        if candidate.suffix.lower() in IMAGE_TYPES and candidate.is_file():
            image = candidate
        else:
            print(f"warning: {path.name}: picture {name[:60]} not found or not a JPG, PNG or WebP", file=sys.stderr)
    return month, {k: v for k, v in fields.items() if v}, image


# ---------------------------------------------------------------- Sunday words

@dataclass
class SundayWord:
    sunday: dt.date
    word: str


def load_sunday_words(folder: Path) -> list[SundayWord]:
    """Words the pastor saves in the site editor, one file per Sunday."""
    out = []
    if not folder.is_dir():
        return out
    for p in sorted(folder.glob("*.json")):
        data = read_json(p)
        if data is None:
            continue
        try:
            sunday = dt.date.fromisoformat(str(data.get("sunday", ""))[:10])
        except ValueError:
            print(f"warning: {p.name} skipped: no valid Sunday date", file=sys.stderr)
            continue
        word = str(data.get("word") or "").replace("\r\n", "\n").strip()
        if not word:
            continue
        if len(word) > SUNDAY_WORD_LIMIT:
            print(f"warning: {p.name} skipped: {len(word)} characters, the limit is {SUNDAY_WORD_LIMIT}",
                  file=sys.stderr)
            continue
        out.append(SundayWord(sunday, word))
    return sorted(out, key=lambda w: w.sunday)


def pick_sunday_word(words: list[SundayWord], today: dt.date) -> SundayWord | None:
    """The most recent word dated on or before today."""
    earlier = [w for w in words if w.sunday <= today]
    return earlier[-1] if earlier else None


def pick_theme(themes: list[Theme], today: dt.date) -> Theme | None:
    """This month's theme, else the most recent earlier one, else none."""
    this_month = f"{today.year:04d}-{today.month:02d}"
    earlier = [t for t in themes if t.month <= this_month]
    return earlier[-1] if earlier else None


def month_label(month: str) -> str:
    y, m = month.split("-")
    return dt.date(int(y), int(m), 1).strftime("%B %Y")


# ---------------------------------------------------------------- photos and pastor's word

# name, largest width, shape (width / height)
PHOTO_SLOTS = (("church", 2000, 16 / 9), ("visit", 1200, 16 / 9), ("pastor", 800, 1),
               ("verse", 1600, 16 / 9), ("online", 1600, 16 / 9))
LOGO_MAX_HEIGHT = 112   # shown at 52px tall, so this is sharp on high density screens


def process_logo(src: Path, out_dir: Path) -> tuple[str, int, int]:
    """Re-encode the logo as PNG, keeping transparency and dropping hidden data."""
    if src.stat().st_size > MAX_UPLOAD_BYTES:
        raise ValueError(f"{src.name} is over 15 MB")
    with Image.open(src) as im:
        im = im.convert("RGBA")
        if im.height > LOGO_MAX_HEIGHT:
            w = round(im.width * LOGO_MAX_HEIGHT / im.height)
            im = im.resize((w, LOGO_MAX_HEIGHT), Image.LANCZOS)
        clean = Image.new("RGBA", im.size)
        clean.paste(im)
        clean.save(out_dir / "logo.png", "PNG", optimize=True)
        return "logo.png", clean.width, clean.height


def load_pastor_word(content: Path) -> dict:
    path = content / "pastor.txt"
    return parse_fields(read_text(path), PASTOR_KEYS) if path.is_file() else {}


# ---------------------------------------------------------------- pathways

@dataclass
class Pathway:
    slug: str
    fields: dict
    image: Path | None


def load_pathways(folder: Path, include_drafts: bool = False) -> list[Pathway]:
    """Published pathways in order. include_drafts is only for the section library."""
    out = []
    if not folder.is_dir():
        return out
    for p in sorted(folder.glob("*.txt")):
        slug = p.stem
        if not SLUG_RE.match(slug):
            print(f"warning: pathway file name {p.name} is not allowed, skipped", file=sys.stderr)
            continue
        f = parse_fields(read_text(p), PATHWAY_KEYS)
        if not is_yes(f.get("published")) and not include_drafts:
            continue
        if not include_drafts and not all(f.get(k) for k in ("title", "line", "intro", "body")):
            print(f"warning: pathway {slug} is published but missing text, skipped", file=sys.stderr)
            continue
        out.append(Pathway(slug, f, find_image(folder, slug)))

    def order(pw: Pathway) -> int:
        try:
            return int(pw.fields.get("order", "99"))
        except ValueError:
            return 99
    return sorted(out, key=order)


# ---------------------------------------------------------------- verse of the day

API = "https://api.youversion.com/v1"


def _get_json(url: str, key: str, opener) -> dict:
    req = urllib.request.Request(url, headers={"X-YVP-App-Key": key, "Accept": "application/json"})
    with opener(req, timeout=10) as resp:
        if resp.status != 200:
            raise RuntimeError(f"status {resp.status}")
        return json.loads(resp.read(1_000_000).decode("utf-8"))


# Bible book names as people type them, mapped to the USFM codes the API uses.
_BOOKS = {
    "GEN": "genesis gen", "EXO": "exodus exod ex", "LEV": "leviticus lev", "NUM": "numbers num",
    "DEU": "deuteronomy deut", "JOS": "joshua josh", "JDG": "judges judg", "RUT": "ruth",
    "1SA": "1 samuel 1 sam", "2SA": "2 samuel 2 sam", "1KI": "1 kings 1 kgs", "2KI": "2 kings 2 kgs",
    "1CH": "1 chronicles 1 chron", "2CH": "2 chronicles 2 chron", "EZR": "ezra", "NEH": "nehemiah neh",
    "EST": "esther esth", "JOB": "job", "PSA": "psalm psalms ps psa", "PRO": "proverbs prov",
    "ECC": "ecclesiastes eccl", "SNG": "song of songs song of solomon song", "ISA": "isaiah isa",
    "JER": "jeremiah jer", "LAM": "lamentations lam", "EZK": "ezekiel ezek", "DAN": "daniel dan",
    "HOS": "hosea hos", "JOL": "joel", "AMO": "amos", "OBA": "obadiah obad", "JON": "jonah",
    "MIC": "micah mic", "NAM": "nahum nah", "HAB": "habakkuk hab", "ZEP": "zephaniah zeph",
    "HAG": "haggai hag", "ZEC": "zechariah zech", "MAL": "malachi mal",
    "MAT": "matthew matt mt", "MRK": "mark mk", "LUK": "luke lk", "JHN": "john jn",
    "ACT": "acts", "ROM": "romans rom", "1CO": "1 corinthians 1 cor", "2CO": "2 corinthians 2 cor",
    "GAL": "galatians gal", "EPH": "ephesians eph", "PHP": "philippians phil",
    "COL": "colossians col", "1TH": "1 thessalonians 1 thess", "2TH": "2 thessalonians 2 thess",
    "1TI": "1 timothy 1 tim", "2TI": "2 timothy 2 tim", "TIT": "titus", "PHM": "philemon philem",
    "HEB": "hebrews heb", "JAS": "james jas", "1PE": "1 peter 1 pet", "2PE": "2 peter 2 pet",
    "1JN": "1 john", "2JN": "2 john", "3JN": "3 john", "JUD": "jude", "REV": "revelation rev",
}
BOOK_NAMES: dict[str, str] = {}
for _code, _names in _BOOKS.items():
    _words = _names.split()
    _i = 0
    while _i < len(_words):
        # numbered books are written as two words: "1 samuel", "1 sam"
        if _words[_i].isdigit():
            BOOK_NAMES[f"{_words[_i]} {_words[_i + 1]}"] = _code
            _i += 2
        else:
            _j = _i
            # multi word names such as "song of songs"
            if _words[_i] == "song" and _i + 2 < len(_words) and _words[_i + 1] == "of":
                BOOK_NAMES[" ".join(_words[_i:_i + 3])] = _code
                _i += 3
                continue
            BOOK_NAMES[_words[_j]] = _code
            _i += 1

REF_RE = re.compile(r"^\s*([1-3]?\s*[A-Za-z][A-Za-z ]*?)\.?\s+(\d{1,3})\s*[:.]\s*(\d{1,3})(?:\s*-\s*(\d{1,3}))?\s*$")


def to_usfm(reference: str) -> str | None:
    """'Matthew 19:26' -> 'MAT.19.26'; 'Phil 4:6-7' -> 'PHP.4.6-7'. None if not understood."""
    m = REF_RE.match(reference or "")
    if not m:
        return None
    book = re.sub(r"\s+", " ", m.group(1).strip().lower())
    book = re.sub(r"^([1-3])(?=[a-z])", r"\1 ", book)
    code = BOOK_NAMES.get(book)
    if not code:
        return None
    usfm = f"{code}.{int(m.group(2))}.{int(m.group(3))}"
    if m.group(4):
        if int(m.group(4)) <= int(m.group(3)):
            return None
        usfm += f"-{int(m.group(4))}"
    return usfm if PASSAGE_RE.match(usfm) else None


def daily_verses(theme: Theme | None) -> dict[int, str]:
    """Read the theme's 'Daily verses' list: one line per day, '4: Philippians 4:13'."""
    out: dict[int, str] = {}
    if not theme:
        return out
    for line in theme.fields.get("daily verses", "").splitlines():
        m = re.match(r"^\s*(\d{1,2})\s*[:.)]\s*(.+)$", line)
        if not m or not 1 <= int(m.group(1)) <= 31:
            continue
        usfm = to_usfm(m.group(2))
        if usfm:
            out[int(m.group(1))] = usfm
        else:
            print(f"warning: daily verse for day {m.group(1)} not understood: {m.group(2)[:40]}", file=sys.stderr)
    return out


def theme_passage_for(theme: Theme | None, today: dt.date) -> str | None:
    """Today's verse from this month's theme list, if the church gave one."""
    if not theme or theme.month != f"{today.year:04d}-{today.month:02d}":
        return None
    return daily_verses(theme).get(today.day)


def fetch_verse(key: str | None, version: str, today: dt.date,
                opener=urllib.request.urlopen, passage_id: str | None = None) -> dict | None:
    """Return {reference, text, version, copyright, from_theme} or None. Never raises.
    With passage_id (from the theme's daily list) that verse is fetched;
    otherwise YouVersion's own verse of the day."""
    if not key:
        return None
    if not str(version).isdigit():
        version = DEFAULTS["bible version"]
    try:
        from_theme = bool(passage_id)
        if not passage_id:
            day = today.timetuple().tm_yday
            votd = _get_json(f"{API}/verse-of-the-days/{day}", key, opener)
            passage_id = str(votd.get("passage_id", ""))
        if not PASSAGE_RE.match(passage_id):
            raise RuntimeError("unexpected passage id")
        passage = _get_json(f"{API}/bibles/{version}/passages/{passage_id}?format=text", key, opener)
        bible = _get_json(f"{API}/bibles/{version}", key, opener)
        text = re.sub(r"<[^>]+>", " ", str(passage.get("content", "")))
        text = re.sub(r"\s+", " ", text).strip()
        reference = str(passage.get("reference", "")).strip()
        if not text or not reference:
            raise RuntimeError("empty passage")
        return {
            "reference": reference[:80],
            "text": text[:1200],
            "version": str(bible.get("abbreviation", "")).strip().strip('"')[:20],
            "copyright": str(bible.get("copyright", "")).strip().strip('"')[:600],
            "from_theme": from_theme,
        }
    except Exception as exc:  # network, status, JSON or shape problems
        # Only the kind of error is printed, never the key or the response.
        print(f"verse of the day unavailable: {type(exc).__name__}", file=sys.stderr)
        return None


# ---------------------------------------------------------------- icons

ICONS = {
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "compass": '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>',
    "heart": '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
    "people": '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/>'
              '<circle cx="17" cy="9" r="2.5"/><path d="M16 14.2c2.8.4 5 2.8 5 5.8"/>',
    "star": '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>',
    "book": '<path d="M4 5.5C6.5 4 9.5 4 12 5.5v14C9.5 18 6.5 18 4 19.5zM20 5.5C17.5 4 14.5 4 12 5.5v14c2.5-1.5 5.5-1.5 8 0z"/>',
    "cross": '<path d="M12 3v18M7 8h10"/>',
    "building": '<path d="M4 20V9l8-5 8 5v11"/><path d="M10 20v-5h4v5M3 20h18"/>',
    "screen": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M10 8l4 2-4 2z M8 20h8"/>',
    "child": '<circle cx="12" cy="6" r="2.5"/><path d="M8 12l4-2 4 2M12 10v5M9 21l3-6 3 6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "pin": '<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    "pause": '<path d="M9 6v12M15 6v12"/>',
    "play": '<path d="M8 5.5v13l11-6.5z"/>',
    "external": '<path d="M14 4h6v6M20 4l-9 9"/><path d="M19 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5"/>',
    "instagram": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/>'
                 '<circle cx="17.3" cy="6.7" r="0.8" fill="currentColor" stroke="none"/>',
    "facebook": '<path d="M14.5 21v-7.5h2.6l.4-3h-3V8.6c0-.9.3-1.5 1.5-1.5H17.6V4.4c-.3 0-1.2-.1-2.3-.1'
                '-2.3 0-3.8 1.4-3.8 3.9v2.3H9v3h2.5V21"/>',
}


def icon(name: str, size: int = 24) -> str:
    body = ICONS.get(name, ICONS["compass"])
    return (f'<svg class="icon" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true" focusable="false">{body}</svg>')


# ---------------------------------------------------------------- page parts

NEW_TAB = ' target="_blank" rel="noopener noreferrer"'
NEW_TAB_NOTE = '<span class="sr-only"> (opens in a new tab)</span>'


NAV_LINKS = (("#sunday", "Sundays"), ("#theme", "This month"), ("#visit", "Visit"), ("#pastor", "Pastor's word"))


def head(title: str, description: str, prefix: str) -> str:
    """Page head and header. The header sits over the dark band every page opens with.
    The phone menu is a details element, so it opens and closes without a script."""
    logo = SITE.get("logo")
    logo_img = (f'<img class="logo" src="{prefix}images/{logo[0]}" width="{logo[1]}" height="{logo[2]}" alt="">'
                if logo else "")
    home = f"{prefix}index.html"
    links = "".join(f'<li><a href="{home}{h}">{e(label)}</a></li>' for h, label in NAV_LINKS)
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta name="theme-color" content="#0b1630">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="preload" href="{prefix}assets/fonts/montserrat-latin-700-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}assets/css/site.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="nav">
  <div class="wrap nav-inner">
    <a class="nav-logo" href="{home}">{logo_img}<span class="{'sr-only' if logo_img else 'nav-word'}">KICC Romford</span></a>
    <nav class="nav-links" aria-label="Main"><ul>{links}</ul></nav>
    <a class="btn btn-gold btn-sm nav-cta" href="{home}#tell-us">Tell us you visited</a>
    <details class="nav-menu">
      <summary><span class="nav-menu-icon" aria-hidden="true"></span><span class="sr-only">Menu</span></summary>
      <nav class="nav-menu-panel" aria-label="Main, phone"><ul>{links}<li><a href="{home}#tell-us">Tell us you visited</a></li></ul></nav>
    </details>
  </div>
</header>
"""


def button(href: str, label: str, external: bool = False, small: bool = False, ic: str = "arrow") -> str:
    """Every action on the site is a gold button. Outside links open in a new tab and say so."""
    ext = NEW_TAB if external else ""
    note = NEW_TAB_NOTE if external else ""
    size = " btn-sm" if small else ""
    return f'<a class="btn btn-gold{size}" href="{e(href)}"{ext}>{e(label)} {icon(ic, 18)}{note}</a>'


def connect_card(form_url: str | None) -> str:
    """Closing call to action: tell us you visited, on a deep navy stage with a soft glow."""
    if form_url:
        action = button(form_url, "Fill in the welcome form", external=True, ic="external")
    else:
        action = button(f"mailto:{CHURCH['email']}", "Email us to say hello")
    return f"""
<section class="section cta-wrap" id="tell-us" aria-labelledby="connect-title">
  <div class="wrap">
    <div class="cta reveal">
      <div class="cta-glow" aria-hidden="true"></div>
      <div class="cta-text">
        <p class="eyebrow eyebrow-gold">New here?</p>
        <h2 id="connect-title">Tell us you visited</h2>
        <p class="cta-lead">It takes about two minutes, and one form covers your whole family or group. We ask for your name, a mobile number and how you would like us to get in touch. Everything else is optional.</p>
        <p class="cta-note">Someone from our welcome team will be in touch within 48 hours. Only the KICC Romford welcome and pastoral team see your answers.</p>
        <div class="actions">{action}</div>
        <p class="cta-privacy">Read how we use your details in the <a href="{CHURCH["privacy"]}"{NEW_TAB}>KICC privacy policy{NEW_TAB_NOTE}</a>.</p>
      </div>
    </div>
  </div>
</section>
"""


def footer() -> str:
    """Footer on every page."""
    year = dt.datetime.now(LONDON).year
    social = []
    if SITE.get("instagram"):
        social.append(f'<a class="social" href="{e(SITE["instagram"])}"{NEW_TAB}>{icon("instagram", 20)} Instagram{NEW_TAB_NOTE}</a>')
    if SITE.get("facebook"):
        social.append(f'<a class="social" href="{e(SITE["facebook"])}"{NEW_TAB}>{icon("facebook", 20)} Facebook{NEW_TAB_NOTE}</a>')
    social_html = f'<p class="socials">{" ".join(social)}</p>' if social else ""
    return f"""<footer class="foot">
  <div class="wrap foot-inner">
    <div>
      <p class="foot-name">KICC Romford</p>
      <p>{e(CHURCH["address"])}</p>
      <p>{e(CHURCH["time"])}</p>
    </div>
    <div>
      <p>Email <a href="mailto:{CHURCH["email"]}">{e(CHURCH["email"])}</a></p>
      <p>Part of <a href="{CHURCH["kicc"]}"{NEW_TAB}>Kingsway International Christian Centre{NEW_TAB_NOTE}</a></p>
      {social_html}
    </div>
  </div>
  <div class="wrap"><p class="copy">© {year} KICC Romford</p></div>
</footer>
</body>
</html>
"""


# ---------------------------------------------------------------- home page sections
# Each section is its own function so the home page and the section library
# (tools/build_library.py) use exactly the same markup. Names match DESIGN.md.

def next_sunday(today: dt.date) -> dt.date:
    """The Sunday of the next service: today if it is Sunday. The site is rebuilt
    every night, so the date on the page moves on by itself."""
    return today + dt.timedelta(days=(6 - today.weekday()) % 7)


def day_label(day: dt.date) -> str:
    return day.strftime("%A ") + str(day.day) + day.strftime(" %B")


def section_hero(headline: str, lead: str, church: Picture | None, prefix: str = "",
                 today: dt.date | None = None) -> str:
    """Hero: the opening screen. The hall photo fills a rounded frame under a side
    shade; the words sit low on the left and the next service card on the right."""
    hero_img = img_tag(church, f"{prefix}images/",
                       "The main hall at KICC Romford, set out with rows of white chairs facing the stage",
                       "100vw", "hero-img", lazy=False) if church else ""
    when = day_label(next_sunday(today or dt.datetime.now(LONDON).date()))
    return f"""
<section class="hero-wrap" aria-labelledby="hero-title">
  <div class="hero">
    <div class="hero-media">{hero_img}</div>
    <div class="wrap hero-inner">
      <div class="hero-text">
        <p class="hero-eyebrow">First time guest at KICC Romford?</p>
        <h1 id="hero-title">{e(headline)}</h1>
        <p class="hero-lead">{e(lead)}</p>
        <p class="hero-time">{icon("clock", 18)} {e(CHURCH["time"])}</p>
        <div class="actions">
          {button("#visit", "Plan your visit")}
          {button("#tell-us", "Tell us you visited")}
        </div>
      </div>
      <aside class="next-service" aria-label="Next service">
        <p class="next-label"><span class="dot" aria-hidden="true"></span>Next service</p>
        <p class="next-when">{e(when)}</p>
        <p class="next-line">{icon("clock", 16)} 11am to 1.30pm</p>
        <p class="next-line">{icon("pin", 16)} 1A Carlisle Road, Romford</p>
      </aside>
    </div>
  </div>
</section>"""


STRIP_FACTS = ("Every Sunday, 11am to 1.30pm", "Free parking on site", "Step free entry",
               "Children's services for ages 3 to 17", "Live on YouTube",
               "Part of Kingsway International Christian Centre")


def section_fact_strip() -> str:
    """A slow moving strip of facts that are already on the page. Two identical
    groups slide by half the track so the loop is seamless; the copy is hidden from
    screen readers. A checkbox pauses it without a script, it also stops on hover
    and keyboard focus, and it stands still for anyone who asks for less motion."""
    items = "".join(f'<li><span class="star" aria-hidden="true"></span>{e(f)}</li>' for f in STRIP_FACTS)
    return f"""
<section class="strip" aria-label="At a glance">
  <input class="strip-toggle sr-only" type="checkbox" id="strip-pause">
  <label class="strip-pause" for="strip-pause"><span class="when-on">{icon("pause", 16)}</span><span class="when-off">{icon("play", 16)}</span><span class="sr-only">Pause the moving strip</span></label>
  <div class="strip-viewport">
    <div class="strip-track">
      <ul class="strip-group">{items}</ul>
      <ul class="strip-group strip-copy" aria-hidden="true">{items}</ul>
    </div>
  </div>
</section>"""


def section_card_panel(pathways: list[Pathway]) -> str:
    """Card panel: "Where would you like to start?". Shown only when at least one
    pathway is published, because a single card would only repeat "Plan your visit"."""
    if not pathways:
        return ""
    cards = [("#visit", "compass", "I'm new here", "Times, directions, parking and what happens for children.")]
    cards += [(f"start/{p.slug}/index.html", p.fields.get("icon", "compass"), p.fields["title"],
               p.fields["line"]) for p in pathways]
    card_html = "\n".join(f"""
        <li><a class="card card-link" href="{e(href)}">
          <span class="card-icon">{icon(ic, 28)}</span>
          <span class="card-title">{e(title)}</span>
          <span class="card-line">{e(line)}</span>
          <span class="card-more">Find out more {icon("arrow", 18)}</span>
        </a></li>""" for href, ic, title, line in cards)
    return f"""
<section class="section section-tight" aria-labelledby="start-title">
  <div class="wrap">
    <h2 id="start-title" class="h2 section-title">Where would you like to start?</h2>
    <ul class="card-grid reveal" role="list">{card_html}
    </ul>
  </div>
</section>"""


def verse_card(verse: dict | None, today: dt.date, theme: Theme | None,
               verse_pic: Picture | None, prefix: str = "") -> str:
    """Verse of the day as the wide card of the second row. The verse comes from the
    theme's daily list when there is one, otherwise YouVersion's verse of the day;
    without either, a button to the Bible App."""
    if verse_pic:
        pic_html = img_tag(verse_pic, f"{prefix}images/", "An open Bible on a wooden table by a sunny window",
                           "(min-width: 1000px) 640px, 100vw")
    else:
        pic_html = f'<div class="verse-placeholder" aria-hidden="true">{icon("book", 72)}</div>'
    date_text = day_label(today)
    if verse:
        theme_line = ""
        if verse.get("from_theme") and theme and theme.fields.get("title"):
            theme_line = f'<p class="verse-theme">Part of this month\'s theme, {e(theme.fields["title"])}</p>'
        cite = f'{verse["reference"]} ({verse["version"]})' if verse["version"] else verse["reference"]
        body = f"""
        <p class="eyebrow">Verse of the day, {e(date_text)}</p>
        {theme_line}
        <blockquote class="verse-quote"><p>{e(verse["text"])}</p></blockquote>
        <p class="cite">{e(cite)}</p>"""
    else:
        body = f"""
        <p class="eyebrow">Verse of the day, {e(date_text)}</p>
        <h3 class="h3">A verse for every day</h3>
        <p>Read today's verse, and the whole Bible, free in the Bible App.</p>
        <div>{button(CHURCH["bible_app"], "Read today's verse", external=True, small=True, ic="external")}</div>"""
    return f"""
      <article class="card card-wide card-split card-verse" aria-label="Verse of the day">
        <div class="card-split-img">{pic_html}</div>
        <div class="card-split-text">{body}
        </div>
      </article>"""


def section_three_columns(youtube: str | None, visit: Picture | None = None, online: Picture | None = None,
                          verse: dict | None = None, today: dt.date | None = None,
                          theme: Theme | None = None, verse_pic: Picture | None = None,
                          prefix: str = "") -> str:
    """Join us on Sunday: four cards in two rows. In person (wide, with the stage
    photo) and Online (narrow, the livestream picture behind it), then Children
    (narrow) and the verse of the day (wide)."""
    today = today or dt.datetime.now(LONDON).date()
    visit_img = img_tag(visit, f"{prefix}images/", "The stage at KICC Romford, with the KICC logo on the lectern",
                        "(min-width: 1000px) 640px, 100vw") if visit else ""
    online_img = img_tag(online, f"{prefix}images/",
                         "A laptop and a phone on a dark desk, both showing the Sunday service live stream",
                         "(min-width: 1000px) 480px, 100vw", "online-img") if online else ""
    if youtube:
        online_text = "Can't make it in person? Watch the Sunday service live on our YouTube channel."
        online_action = button(youtube, "Watch our live service", external=True, small=True, ic="external")
    else:
        online_text = "Can't make it in person? Email us and we will send you the link to join online."
        online_action = button(f"mailto:{CHURCH['email']}", "Ask us for the link", small=True)
    return f"""
<section class="section" id="sunday" aria-labelledby="join-title">
  <div class="wrap">
    <div class="section-head reveal">
      <h2 id="join-title" class="h2">Join us on Sunday</h2>
      <p class="lead">Whether you come in person or join online, you are welcome.</p>
    </div>
    <div class="bento reveal">
      <article class="card card-wide card-split card-tinted">
        <div class="card-split-text">
          <h3 class="h3">In person</h3>
          <p>Every Sunday, 11am to 1.30pm, at 1A Carlisle Road, Romford.</p>
          <div>{button("#visit", "Plan your visit", small=True)}</div>
        </div>
        <div class="card-split-img">{visit_img}</div>
      </article>
      <article class="card card-online{'' if online_img else ' no-img'}">
        {online_img}
        <div class="online-text">
          <p class="eyebrow eyebrow-gold">Live every Sunday at 11am</p>
          <h3 class="h3">Online</h3>
          <p>{online_text}</p>
          <div>{online_action}</div>
        </div>
      </article>
      <article class="card">
        <h3 class="h3">Children</h3>
        <p>Our children's services for ages 3 to 17 run at the same time as the main service.</p>
        <div>{button("#children", "What to expect", small=True)}</div>
      </article>
      {verse_card(verse, today, theme, verse_pic, prefix)}
    </div>
  </div>
</section>"""


# From the church, 6 December 2026.
CHILDREN_GROUPS = (
    ("Two classes", "Preteen classes", "Two preteen classes, taught at the same time as the main service."),
    ("One class", "Teenage class", "A class for teenagers, at the same time as the main service."),
    ("Over 18s", "KICC Royals", "Our group for over 18s, organising programmes for young adults."),
)


def section_children() -> str:
    """Children and young people: what "What to expect" points to."""
    cards = "".join(f"""
      <article class="card card-tinted group-card">
        <p class="group-detail"><span class="star" aria-hidden="true"></span>{e(detail)}</p>
        <h3 class="h3">{e(title)}</h3>
        <p>{e(text)}</p>
      </article>""" for detail, title, text in CHILDREN_GROUPS)
    return f"""
<section class="section section-tight" id="children" aria-labelledby="children-title">
  <div class="wrap">
    <div class="section-head reveal">
      <p class="eyebrow">Children and young people</p>
      <h2 id="children-title" class="h2">Something for every age</h2>
      <p class="lead">Our children's services for ages 3 to 17 run at the same time as the main service, so the whole family can come together.</p>
    </div>
    <div class="group-grid reveal">{cards}
    </div>
    <div class="actions">{button("#visit", "Plan your visit")}</div>
  </div>
</section>"""


def section_feature(theme: Theme | None, theme_pic: Picture | None, prefix: str = "") -> str:
    """Theme of the month on a dark stage: the church's own graphic, shown whole,
    beside the title and passage. Empty when there is no theme."""
    if not theme:
        return ""
    f = theme.fields
    title = f.get("title") or "This month's theme"
    alt = f.get("image description") or f"The {month_label(theme.month)} theme graphic for KICC Romford"
    pic_html = img_tag(theme_pic, f"{prefix}images/", alt, "(min-width: 1000px) 760px, 100vw",
                       "theme-img") if theme_pic else ""
    quote = ""
    if f.get("passage"):
        ref = f.get("reference", "")
        tr = f.get("translation", "")
        cite = f"{ref} ({tr})" if ref and tr else (ref or tr)
        quote = (f'<blockquote class="showcase-quote"><p>{lines_br(f["passage"])}</p></blockquote>'
                 f'<p class="showcase-ref">{e(cite)}</p>')
    enc = f'<p class="showcase-enc">{e(f["encouragement"])}</p>' if f.get("encouragement") else ""
    return f"""
<section class="section section-tight" id="theme" aria-labelledby="theme-title">
  <div class="wrap">
    <div class="showcase{'' if pic_html else ' no-img'} reveal">
      {f'<div class="showcase-art">{pic_html}</div>' if pic_html else ''}
      <div class="showcase-text">
        <p class="eyebrow eyebrow-gold">This month's theme, {e(month_label(theme.month))}</p>
        <h2 id="theme-title" class="h2">{e(title)}</h2>
        {quote}
        {enc}
      </div>
    </div>
  </div>
</section>"""


# Questions guests often ask, built only from facts already on the page.
QUESTIONS = (
    ("When is the service?", "Every Sunday, 11am to 1.30pm.", None),
    ("Where do I go?", "1A Carlisle Road, off Victoria Road, Romford RM1 2QP.", None),
    ("Is there parking?", "Yes. Free parking and disabled parking on site.", None),
    ("Is the building accessible?", "Yes. There is step free entry into the auditorium.", None),
    ("Can I get there by train or bus?", "From Romford station, take the 496 towards Harold Wood station and get off "
     "at Albert Road, or walk in about 8 to 10 minutes.", None),
    ("Is there anything for children?", "Yes. Our children's services for ages 3 to 17 run at the same time as the "
     "main service.", None),
    ("Is there anything for young adults?", "Yes. KICC Royals is our group for over 18s, organising programmes for "
     "young adults.", None),
    ("What if I can't come in person?", "Watch the Sunday service live on our YouTube channel.", "youtube"),
)


def section_info_panel(visit: Picture | None = None, prefix: str = "", youtube: str | None = None) -> str:
    """Plan your Sunday visit: the facts on a white card, beside questions guests
    often ask (native details elements, so they open with a keyboard and no script)."""
    qs = []
    for q, a, link in QUESTIONS:
        action = ""
        if link == "youtube":
            if youtube:
                action = f'<div class="qa-action">{button(youtube, "Watch our live service", external=True, small=True, ic="external")}</div>'
            else:
                a = "Email us and we will send you the link to join online."
        qs.append(f"""
        <details class="qa">
          <summary><span>{e(q)}</span><span class="qa-mark" aria-hidden="true"></span></summary>
          <p>{e(a)}</p>{action}
        </details>""")
    return f"""
<section class="section section-tight" id="visit" aria-labelledby="visit-title">
  <div class="wrap visit-grid">
    <div class="card visit-card reveal">
      <h2 id="visit-title" class="h2">Plan your Sunday visit</h2>
      <dl class="facts">
        <div><dt>When</dt><dd>Every Sunday, 11am to 1.30pm</dd></div>
        <div class="fact-wide"><dt>Where</dt><dd>1A Carlisle Road, off Victoria Road, Romford RM1 2QP</dd></div>
        <div><dt>By car</dt><dd>Free parking and disabled parking on site.</dd></div>
        <div><dt>Access</dt><dd>Step free entry into the auditorium.</dd></div>
        <div class="fact-wide"><dt>By train and bus</dt><dd>From Romford station, take the 496 towards Harold Wood station and get off at Albert Road, or walk in about 8 to 10 minutes.</dd></div>
      </dl>
      {button(CHURCH["maps"], "Get directions", external=True, ic="pin")}
    </div>
    <div class="questions reveal" id="questions">
      <h2 class="h3">Questions guests often ask</h2>
      <div class="qa-list">{"".join(qs)}
      </div>
    </div>
  </div>
</section>"""


def pastor_message(theme: Theme | None, word: dict) -> str:
    """This month's word from the theme file once the pastor has approved it,
    otherwise the standing message in content/pastor.txt (which may be empty)."""
    if theme and theme.fields.get("word from the pastor") and is_yes(theme.fields.get("pastor approved")):
        return theme.fields["word from the pastor"]
    return word.get("message", "")


def section_pastor_word(pastor: Picture | None, word: dict, message: str = "", prefix: str = "",
                        sunday: dt.date | None = None) -> str:
    """Pastor's word corner: the pastor's photo in a circle beside his message.
    Ends with a thank you, then a short line on who leads the church."""
    pastor_img = img_tag(pastor, f"{prefix}images/", "Pastor Bimbo Odunsi", "(min-width: 1000px) 360px, 70vw",
                         "pastor-img") if pastor else ""
    title = word.get("title") or "A word from our pastor"
    signed = word.get("signed") or "Pastor Bimbo Odunsi"
    sunday_label = (", Sunday " + str(sunday.day) + sunday.strftime(" %B")) if sunday and message else ""
    if message:
        body = f"""
      <blockquote class="pastor-quote">{paragraphs(message)}</blockquote>
      <p class="pastor-thanks">Thank you for worshipping with us.</p>
      <div><p class="pastor-sign">{e(signed)}</p>
      <p class="pastor-role">Pastor, KICC Romford</p></div>"""
    else:
        body = """
      <p class="pastor-thanks">Thank you for worshipping with us.</p>"""
    return f"""
<section class="section pastor" id="pastor" aria-labelledby="pastor-title">
  <div class="wrap pastor-grid">
    <div class="pastor-photo reveal">{pastor_img}</div>
    <div class="pastor-text reveal">
      <p class="eyebrow">Pastor's word corner{sunday_label}</p>
      <h2 id="pastor-title" class="h2">{e(title)}</h2>{body}
      <p class="pastor-led">KICC Romford is led by Pastor Bimbo Odunsi and is part of Kingsway International Christian Centre.</p>
    </div>
  </div>
</section>"""


# ---------------------------------------------------------------- home page

def build_home(settings: dict, photos: dict, theme: Theme | None, theme_pic: Picture | None,
               pathways: list[Pathway], verse: dict | None, today: dt.date,
               pastor_word: dict | None = None, sunday_word: SundayWord | None = None) -> str:
    form_url = safe_url(settings.get("form link"), FORM_HOSTS)
    youtube = safe_url(settings.get("youtube link"), YOUTUBE_HOSTS)
    headline = settings.get("headline") or DEFAULTS["headline"]
    lead = settings.get("lead") or DEFAULTS["lead"]

    out = [head("Welcome to KICC Romford",
                "Planning a visit to KICC Romford? Sunday service runs 11am to 1.30pm at "
                "1A Carlisle Road, Romford RM1 2QP, with free parking, step free entry and children's services.",
                "")]
    out.append('<main id="main">')
    out.append(section_hero(headline, lead, photos.get("church"), today=today))
    out.append(section_fact_strip())
    out.append(section_card_panel(pathways))
    out.append(section_three_columns(youtube, photos.get("visit"), photos.get("online"), verse, today, theme,
                                     photos.get("verse")))
    out.append(section_children())
    out.append(section_feature(theme, theme_pic))
    out.append(section_info_panel(photos.get("visit"), youtube=youtube))
    if sunday_word:
        out.append(section_pastor_word(photos.get("pastor"), pastor_word or {}, sunday_word.word,
                                       sunday=sunday_word.sunday))
    else:
        out.append(section_pastor_word(photos.get("pastor"), pastor_word or {},
                                       pastor_message(theme, pastor_word or {})))
    out.append(connect_card(form_url))
    out.append("</main>")
    out.append(footer())
    return "\n".join(out)


# ---------------------------------------------------------------- pathway page

def page_band(title: str, intro: str, back: str, ic: str | None = None) -> str:
    """The dark band that opens every page other than the home page."""
    chip = f'<span class="card-icon on-dark">{icon(ic, 28)}</span>' if ic else ""
    intro_html = f'<p class="hero-lead">{e(intro)}</p>' if intro else ""
    return f"""
<section class="hero-wrap" aria-labelledby="page-title">
  <div class="page-band">
    <div class="wrap page-band-inner">
      <a class="back" href="{back}">Back to the welcome page</a>
      {chip}
      <h1 id="page-title">{e(title)}</h1>
      {intro_html}
    </div>
  </div>
</section>"""


def build_pathway(p: Pathway, pic: Picture | None, form_url: str | None) -> str:
    f = p.fields
    link = safe_url(f.get("button link")) or form_url
    label = f.get("button label") or "Fill in the welcome form"
    action = button(link, label, external=True, ic="external") if link else button(f"mailto:{CHURCH['email']}", label)
    img_html = ""
    if pic:
        alt = f.get("image description") or f["title"]
        img_html = img_tag(pic, "../../images/", alt, "(min-width: 760px) 720px, 100vw", "round-img wide-img")
    out = [head(f'{f["title"]} | KICC Romford', f["intro"], "../../")]
    out.append(f"""<main id="main">
{page_band(f["title"], f["intro"], "../../index.html", f.get("icon", "compass"))}
<section class="section">
  <div class="wrap reading">
    {paragraphs(f["body"])}
    {img_html}
  </div>
</section>
<section class="section section-tight">
  <div class="wrap reading">
    <div class="card next-step">
      <h2 class="h3">Your next step</h2>
      <p>{e(f.get("next step") or "We would love to hear from you.")}</p>
      <div>{action}</div>
    </div>
  </div>
</section>
{connect_card(form_url)}
</main>""")
    out.append(footer())
    return "\n".join(out)


SHORT_LINK = "welcome"   # kiccromford.github.io/welcome forwards to the welcome form


def forward_page(form_url: str) -> str:
    """A tiny page that sends people straight on to the welcome form.

    No script: a meta refresh does the forwarding and a plain link is there if a
    browser blocks it. The address comes only from settings.txt and must already
    have passed the form host allow list, so this page cannot be pointed anywhere else.
    """
    url = e(form_url)
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={url}">
<title>Welcome to KICC Romford</title>
</head>
<body>
<p>Taking you to the KICC Romford welcome form. If nothing happens, <a href="{url}">open the welcome form</a>.</p>
</body>
</html>
"""


def build_404() -> str:
    return "\n".join([head("Page not found | KICC Romford", "This page could not be found.", "/"),
                      '<main id="main">',
                      page_band("Page not found", "Sorry, we could not find that page.", "/"),
                      f"""<section class="section"><div class="wrap reading">
<p>The page may have moved. Everything for your Sunday visit is on the welcome page.</p>
<div class="actions">{button("/", "Go to the welcome page")}</div>
</div></section></main>""", footer()])


# ---------------------------------------------------------------- site editor (/admin)

# Third party code in the editor: Sveltia CMS 5.4.1, self hosted in assets/admin
# (see assets/admin/SOURCE.txt and secure-build/third-party.toml). The editor page
# gets its own content security policy: scripts only from this site, network
# calls only to GitHub, the church's sign in helper and the CMS's own pinned
# language files, fonts only from the pinned font folder the CMS uses.
CMS_LOCALES = "https://unpkg.com/@sveltia/cms@5.4.1/locales/"
CMS_FONTS = "https://cdn.jsdelivr.net/fontsource/fonts/"


def editor_helper(settings: dict) -> str | None:
    url = safe_url(settings.get("editor sign in helper"))
    if not url:
        return None
    host = urllib.parse.urlsplit(url).hostname or ""
    return url.rstrip("/") if host.endswith(".workers.dev") else None


def yaml_str(value: str) -> str:
    """A YAML double quoted string (JSON strings are valid YAML)."""
    return json.dumps(value, ensure_ascii=False)


def editor_config(repo: str, helper: str) -> str:
    return f"""# Site editor settings, written by tools/build.py. Edit tools/build.py, not this file.
backend:
  name: github
  repo: {yaml_str(repo)}
  branch: main
  base_url: {yaml_str(helper)}
  auth_scope: public_repo
site_url: https://{repo.split("/")[1] if repo.split("/")[1].endswith(".github.io") else ""}
media_folder: content/uploads
public_folder: /content/uploads
collections:
  - name: sunday_words
    label: Sunday word
    label_singular: Sunday word
    description: The pastor's word for the welcome page. The newest word dated on or before today is shown.
    folder: content/sunday-words
    extension: json
    format: json
    create: true
    delete: true
    slug: "{{{{sunday}}}}"
    identifier_field: sunday
    summary: "{{{{sunday}}}}"
    sortable_fields: [sunday]
    fields:
      - name: sunday
        label: Sunday
        widget: datetime
        time_format: false
        format: YYYY-MM-DD
        picker_utc: true
        hint: The Sunday this word is for.
      - name: word
        label: Word for this Sunday
        widget: text
        maxlength: {SUNDAY_WORD_LIMIT}
        pattern: ['^[\\s\\S]{{1,{SUNDAY_WORD_LIMIT}}}$', 'Please keep it to {SUNDAY_WORD_LIMIT} characters or fewer']
        hint: Up to {SUNDAY_WORD_LIMIT} characters. "Thank you for worshipping with us." is added at the end by itself.
  - name: themes
    label: Theme of the month
    label_singular: Theme
    folder: content/themes
    extension: json
    format: json
    create: true
    delete: false
    slug: "{{{{theme_month}}}}"
    identifier_field: title
    summary: "{{{{theme_month}}}}: {{{{title}}}}"
    sortable_fields: [theme_month]
    media_folder: ""
    public_folder: ""
    fields:
      - name: theme_month
        label: Month
        widget: string
        pattern: ['^[0-9]{{4}}-(0[1-9]|1[0-2])$', 'Write the year, a hyphen, then the month: 2027-01 for January 2027']
        hint: Year then month, for example 2027-01. It switches on by itself on the 1st of that month.
      - name: title
        label: Theme title
        widget: string
      - name: image
        label: Theme picture
        widget: image
        required: false
        hint: 1920 by 1080 pixels, JPG or PNG, under 15 MB. Please use the website version without the church address and phone number.
      - name: image_description
        label: Describe the picture in a sentence
        widget: text
        required: false
        hint: For people who cannot see the picture, for example blind visitors using a screen reader.
      - name: passage
        label: Bible passage
        widget: text
      - name: reference
        label: Reference
        widget: string
        hint: For example Matthew 19:26
      - name: translation
        label: Translation
        widget: string
        default: NIV
      - name: daily_verses
        label: Daily verses (optional)
        widget: text
        required: false
        hint: "One line per day: the day number, a colon, then the reference. For example 4: Philippians 4:13"
      - name: published
        label: Show on the website
        widget: boolean
        default: true
"""


def editor_page(ready: bool, helper: str | None) -> str:
    connect = " ".join(x for x in ("https://api.github.com", helper or "", CMS_LOCALES) if x)
    csp = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
           f"font-src 'self' {CMS_FONTS}; img-src 'self' data: blob: https://avatars.githubusercontent.com "
           f"https://raw.githubusercontent.com; connect-src 'self' {connect}; media-src 'self' blob:; "
           "worker-src 'self' blob:; base-uri 'none'; form-action 'none'")
    if ready:
        body = '<script src="../assets/admin/sveltia-cms.js"></script>'
    else:
        body = ("<main style=\"font-family:system-ui;max-width:40rem;margin:4rem auto;padding:0 1rem\">"
                "<h1>Site editor not set up yet</h1><p>Add the GitHub repository and the editor sign in helper "
                "to content/settings.txt. The setup guide explains how.</p></main>")
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{e(csp)}">
<meta name="referrer" content="no-referrer">
<meta name="robots" content="noindex, nofollow">
<title>KICC Romford site editor</title>
</head>
<body>
{body}
</body>
</html>
"""


def build_editor(settings: dict, out: Path) -> bool:
    repo = (settings.get("github repository") or "").strip()
    helper = editor_helper(settings)
    ready = bool(REPO_RE.match(repo) and helper)
    admin = out / "admin"
    admin.mkdir(parents=True, exist_ok=True)
    (admin / "index.html").write_text(editor_page(ready, helper), encoding="utf-8")
    if ready:
        (admin / "config.yml").write_text(editor_config(repo, helper), encoding="utf-8")
    return ready


# ---------------------------------------------------------------- main

def set_site(settings: dict, content: Path, out: Path) -> None:
    """Fill SITE with the logo and social links shared by every page."""
    logo_src = find_image(content / "photos", "logo")
    SITE["logo"] = process_logo(logo_src, out / "images") if logo_src else None
    SITE["instagram"] = safe_url(settings.get("instagram link"), INSTAGRAM_HOSTS)
    SITE["facebook"] = safe_url(settings.get("facebook link"), FACEBOOK_HOSTS)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", help="build as if today were YYYY-MM-DD (for testing)")
    ap.add_argument("--out", default=str(DIST))
    ap.add_argument("--content", default=str(CONTENT), help="content folder (tests use a sample one)")
    args = ap.parse_args(argv)
    today = (dt.date.fromisoformat(args.today) if args.today
             else dt.datetime.now(LONDON).date())
    out = Path(args.out)
    content = Path(args.content)

    if out.exists():
        shutil.rmtree(out)
    (out / "images").mkdir(parents=True)
    shutil.copytree(ASSETS, out / "assets", ignore=shutil.ignore_patterns("library.css"))
    (out / ".nojekyll").write_text("")

    settings = parse_fields(read_text(content / "settings.txt"), SETTINGS_KEYS)
    set_site(settings, content, out)

    photos: dict[str, Picture | None] = {}
    for name, width, aspect in PHOTO_SLOTS:
        src = find_image(content / "photos", name)
        photos[name] = process_image(src, out / "images", name, width, aspect) if src else None

    theme = pick_theme(load_themes(content / "themes"), today)
    theme_pic = process_image(theme.image, out / "images", f"theme-{theme.month}", 1920) \
        if theme and theme.image else None

    pathways = load_pathways(content / "pathways")
    sunday_word = pick_sunday_word(load_sunday_words(content / "sunday-words"), today)
    verse = fetch_verse(os.environ.get("YOUVERSION_APP_KEY"),
                        settings.get("bible version") or DEFAULTS["bible version"], today,
                        passage_id=theme_passage_for(theme, today))
    pastor_word = load_pastor_word(content)

    (out / "index.html").write_text(
        build_home(settings, photos, theme, theme_pic, pathways, verse, today, pastor_word, sunday_word),
        encoding="utf-8")
    form_url = safe_url(settings.get("form link"), FORM_HOSTS)
    for p in pathways:
        pic = process_image(p.image, out / "images", f"start-{p.slug}", 1440, 16 / 9) if p.image else None
        page_dir = out / "start" / p.slug
        page_dir.mkdir(parents=True)
        (page_dir / "index.html").write_text(build_pathway(p, pic, form_url), encoding="utf-8")
    if form_url:
        (out / SHORT_LINK).mkdir()
        (out / SHORT_LINK / "index.html").write_text(forward_page(form_url), encoding="utf-8")
    (out / "404.html").write_text(build_404(), encoding="utf-8")
    editor_ready = build_editor(settings, out)

    verse_state = "fallback" if not verse else ("theme" if verse["from_theme"] else "votd")
    print(f"built {today.isoformat()}: theme={'yes' if theme else 'none'}, "
          f"pathways={len(pathways)}, verse={verse_state}, "
          f"sunday word={sunday_word.sunday.isoformat() if sunday_word else 'none'}, "
          f"editor={'ready' if editor_ready else 'not set up'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
