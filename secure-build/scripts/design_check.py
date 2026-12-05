#!/usr/bin/env python3
"""Open a static website in a real browser and check what visitors will actually get.

Usage:
  python secure-build/scripts/design_check.py SITE_FOLDER [--pages index.html,about.html]
         [--widths 390,768,1024,1440] [--out design-check] [--browser PATH]

What it does:
  - Serves SITE_FOLDER on 127.0.0.1 only, opens each page in Chromium at each width, scrolls
    through it (so scroll animations and lazy images run), then measures the rendered page.
  - Blocks every request to any other address, and fails the page for trying. Nothing leaves
    the machine, and the page cannot phone home, load fonts from Google or pull in trackers.
  - Saves a full page screenshot per page and width in OUT/screens for a person to review.
  - Writes OUT/report.md (plain language) and OUT/report.json, and adds the summary to the
    GitHub Actions job page.

Exit codes: 0 no failures (warnings may exist), 1 failures found, 2 could not check (fails closed:
a check that could not run is never a pass).

Needs the packages in secure-build/requirements-design.txt (Playwright, pinned with fingerprints)
and a Chromium browser (python -m playwright install chromium, or --browser PATH).
The checks are machine checks. They do not judge taste: review the screenshots too.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import re
import sys
import threading
from pathlib import Path
from urllib.parse import unquote, urlparse

DEFAULT_WIDTHS = [390, 768, 1024, 1440]
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "design-check", "secure-build", "third-party",
             ".github", ".claude", ".cursor", "__pycache__"}
MAX_PAGES = 30
MIN_TARGET = 24  # WCAG 2.2 success criterion 2.5.8, target size (minimum)
IMAGE_WARN_KB = 500
IMAGE_FAIL_KB = 1024
LIMITS = {"font sizes": 9, "font families": 3, "text colours": 8}

CHECKS = {
    "D01": ("Page spills sideways", "On a phone, visitors have to scroll sideways or content is cut off."),
    "D02": ("Loads things from other websites", "Every outside request tells another company who visited. "
            "Your build rules want fonts, images and scripts served from the site itself."),
    "D03": ("Errors in the browser", "Something on the page is broken; visitors may see missing parts."),
    "D04": ("Text too faint to read", "Below WCAG 2.2 AA contrast: 4.5:1 for body text, 3:1 for large text."),
    "D05": ("Buttons or links too small to tap", f"Under {MIN_TARGET} by {MIN_TARGET} pixels (WCAG 2.2, 2.5.8). "
            "People miss them on phones."),
    "D06": ("Image with no description", "Screen reader users hear nothing, or a file name. Use alt=\"\" only for decoration."),
    "D07": ("Image may make the page jump", "No width and height, so the page shifts while it loads."),
    "D08": ("Heavy image", f"Over {IMAGE_WARN_KB} KB fails speed on mobile data; over {IMAGE_FAIL_KB} KB is a failure."),
    "D09": ("Headings out of order", "Screen readers and search engines use headings as the page outline. "
            "One h1 per page, and no skipped levels."),
    "D10": ("Page basics missing", "Language, title or mobile viewport setting is missing."),
    "D11": ("Motion ignores 'reduce motion'", "Visitors who asked their device for less motion still get animation. "
            "Some people get dizzy or sick from it."),
    "D12": ("Too many styles", "Many different sizes, fonts or colours on one page is a common sign it was not designed as one system."),
    "D13": ("First screen not doing its job", "The opening screen should stand alone with the main action visible: "
            "half of the next section peeking in, or the button below the fold, weakens the first impression."),
    "D14": ("Main headline too long", "A headline over three lines on any screen stops being read as a headline."),
    "D15": ("Uneven edges", "Sections that start at different left edges look assembled rather than designed."),
    "D16": ("Hard to read", "Reading text under 16px, lines much longer than about 75 characters, or any text under 13px."),
}

COLLECT_JS = r"""
() => {
  const vw = window.innerWidth;
  const visible = (el) => {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const describe = (el) => {
    let d = el.tagName.toLowerCase();
    if (el.id) d += '#' + el.id;
    else if (typeof el.className === 'string' && el.className.trim()) d += '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.');
    const t = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('alt') || '').trim().replace(/\s+/g, ' ');
    return t ? d + ' "' + t.slice(0, 40) + '"' : d;
  };
  const backgroundOf = (el) => {
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.backgroundImage && s.backgroundImage !== 'none') return null;
      const c = s.backgroundColor;
      const m = c.match(/rgba?\(([^)]+)\)/);
      if (m) {
        const p = m[1].split(',').map(x => parseFloat(x));
        if (p.length < 4 || p[3] > 0.99) return c;
        if (p[3] > 0) return null;  // partly see-through layers: cannot measure reliably
      }
    }
    return 'rgb(255, 255, 255)';
  };

  const overflow = document.documentElement.scrollWidth > vw + 1;
  const spill = [];
  if (overflow) {
    for (const el of document.body.querySelectorAll('*')) {
      if (spill.length >= 5) break;
      if (!visible(el)) continue;
      const r = el.getBoundingClientRect();
      if (r.right > vw + 1 && el.parentElement && el.parentElement.getBoundingClientRect().right <= vw + 1) spill.push(describe(el) + ' reaches ' + Math.round(r.right) + 'px');
    }
  }

  const texts = [];
  let unmeasured = 0;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  while (walker.nextNode() && texts.length < 600) {
    const node = walker.currentNode;
    if (!node.textContent.trim()) continue;
    const el = node.parentElement;
    if (!el || seen.has(el) || ['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(el.tagName)) continue;
    seen.add(el);
    if (!visible(el)) continue;
    const s = getComputedStyle(el);
    const bg = backgroundOf(el);
    if (bg === null) { unmeasured++; continue; }
    texts.push({what: describe(el), color: s.color, background: bg, size: parseFloat(s.fontSize),
                weight: parseInt(s.fontWeight, 10) || 400, family: s.fontFamily.split(',')[0].replace(/["']/g, '').trim()});
  }

  // WCAG 2.2, 2.5.8: a target under 24x24 still passes if a 24px circle centred on it touches
  // no other target and no other small target's circle (the spacing exception), or if it is a
  // link inside a sentence (the inline exception).
  const all = [...document.querySelectorAll('a[href], button, input:not([type=hidden]), select, textarea, summary, [role=button], [role=link]')]
    .filter(visible).map(el => ({el, r: el.getBoundingClientRect()}));
  const small = all.filter(t => Math.min(t.r.width, t.r.height) < 24);
  const centre = (r) => [r.left + r.width / 2, r.top + r.height / 2];
  const distToRect = ([x, y], r) => Math.hypot(Math.max(r.left - x, 0, x - r.right), Math.max(r.top - y, 0, y - r.bottom));
  const targets = [];
  for (const t of small) {
    if (t.el.tagName === 'A') {
      const block = t.el.closest('p, li, td, dd, blockquote, figcaption');
      if (block && (block.innerText || '').trim().length > (t.el.innerText || '').trim().length + 15) continue;  // a link inside a sentence
    }
    const c = centre(t.r);
    const crowded = all.some(o => o !== t && !o.el.contains(t.el) && !t.el.contains(o.el) && (
      small.includes(o) ? Math.hypot(c[0] - centre(o.r)[0], c[1] - centre(o.r)[1]) < 24 : distToRect(c, o.r) < 12));
    if (crowded) targets.push(describe(t.el) + ' is ' + Math.round(t.r.width) + 'x' + Math.round(t.r.height) + ' and too close to its neighbours');
  }

  const images = [];
  for (const img of document.images) {
    const s = getComputedStyle(img);
    const r = img.getBoundingClientRect();
    images.push({what: describe(img), src: img.currentSrc || img.src, hasAlt: img.hasAttribute('alt'),
                 hasSize: (img.hasAttribute('width') && img.hasAttribute('height')) || s.aspectRatio !== 'auto',
                 shown: visible(img), naturalWidth: img.naturalWidth, renderedWidth: r.width});
  }

  // First screen: the top level blocks of the page, in order
  const root = document.querySelector('main') || document.body;
  // Only pages built from section blocks: a page of loose paragraphs has no screens to judge.
  const blocks = [...root.children].filter(el => ['SECTION', 'ARTICLE', 'DIV'].includes(el.tagName) && visible(el)
    && getComputedStyle(el).position !== 'fixed');
  const vh = window.innerHeight;
  let nextShows = '', actionBelow = '';
  if (blocks.length > 1) {
    const top = blocks[1].getBoundingClientRect().top;
    if (top < vh - 24) nextShows = describe(blocks[1]) + ' starts ' + Math.round(top) + 'px down a ' + vh + 'px screen';
  }
  // Only an opening section: short, with little text. An article's "back to list" link is not a main action.
  if (blocks.length && blocks[0].getBoundingClientRect().height <= vh * 1.5 && (blocks[0].innerText || '').trim().length < 600
      && !blocks[0].matches('article') && !blocks[0].querySelector('article')) {
    const action = blocks[0].querySelector('a[href].button, a[href].btn, a[href][class*=button], a[href][class*=btn], button, a[href][role=button]');
    if (action && visible(action) && action.getBoundingClientRect().bottom > vh) actionBelow = describe(action) + ' ends at ' + Math.round(action.getBoundingClientRect().bottom) + 'px';
  }
  const h1 = document.querySelector('h1');
  let h1Lines = 0;
  if (h1 && visible(h1)) {
    const s = getComputedStyle(h1);
    const line = s.lineHeight === 'normal' ? parseFloat(s.fontSize) * 1.2 : parseFloat(s.lineHeight);
    h1Lines = Math.round(h1.getBoundingClientRect().height / line);
  }
  const edges = [...new Set([...document.querySelectorAll('h2')].filter(visible)
    .filter(h => ['left', 'start'].includes(getComputedStyle(h).textAlign))
    .map(h => Math.round(h.getBoundingClientRect().left / 4) * 4))];
  const reading = [...document.querySelectorAll('p, li, dd, blockquote')].filter(visible)
    .filter(el => (el.innerText || '').trim().length > 120)
    .map(el => ({what: describe(el), size: parseFloat(getComputedStyle(el).fontSize), width: el.getBoundingClientRect().width}));

  const headings = [...document.querySelectorAll('h1, h2, h3, h4, h5, h6')].filter(visible)
    .map(h => ({level: parseInt(h.tagName[1], 10), text: (h.innerText || '').trim().slice(0, 60)}));
  const viewport = document.querySelector('meta[name=viewport]');
  return {
    overflow, spill, texts, unmeasured, targets, images, headings, nextShows, actionBelow, h1Lines, edges, reading,
    lang: document.documentElement.getAttribute('lang') || '',
    title: document.title.trim(),
    viewport: viewport ? viewport.getAttribute('content') || '' : '',
    canvases: document.querySelectorAll('canvas').length,
  };
}
"""

RUNNING_ANIMATIONS_JS = r"""
() => document.getAnimations()
  .filter(a => a.playState === 'running')
  .map(a => {
    const t = a.effect && a.effect.getComputedTiming ? a.effect.getComputedTiming() : {};
    const el = a.effect && a.effect.target;
    const name = a.animationName || a.transitionProperty || 'animation';
    const who = el ? el.tagName.toLowerCase() + (el.id ? '#' + el.id : (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/)[0] : '')) : 'page';
    return {who, name, iterations: t.iterations === Infinity ? 'forever' : t.iterations, duration: t.duration};
  })
  .filter(a => a.iterations === 'forever' || (typeof a.duration === 'number' && a.duration > 1))
  .slice(0, 10)
"""

SCROLL_THROUGH_JS = r"""
async () => {
  const step = Math.max(200, Math.floor(window.innerHeight * 0.8));
  for (let y = 0; y < document.documentElement.scrollHeight; y += step) {
    window.scrollTo(0, y);
    await new Promise(r => setTimeout(r, 60));
  }
  window.scrollTo(0, 0);
  await new Promise(r => setTimeout(r, 300));
}
"""


# ---------- colour maths (WCAG 2.2) ----------

def parse_rgb(value: str) -> tuple[float, float, float, float] | None:
    match = re.match(r"rgba?\(([^)]+)\)", value.strip())
    if not match:
        return None
    parts = [p.strip() for p in match.group(1).replace("/", ",").split(",") if p.strip()]
    try:
        r, g, b = (float(p) for p in parts[:3])
        a = float(parts[3]) if len(parts) > 3 else 1.0
    except ValueError:
        return None
    return r, g, b, a


def blend(foreground: tuple[float, float, float, float], background: tuple[float, float, float, float]) -> tuple[float, float, float]:
    r, g, b, a = foreground
    br, bg, bb, _ = background
    return (r * a + br * (1 - a), g * a + bg * (1 - a), b * a + bb * (1 - a))


def luminance(rgb: tuple[float, float, float]) -> float:
    def channel(c: float) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(text_colour: str, background: str) -> float | None:
    fg, bg = parse_rgb(text_colour), parse_rgb(background)
    if not fg or not bg:
        return None
    a, b = luminance(blend(fg, bg)), luminance(bg[:3])
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def is_large(size_px: float, weight: int) -> bool:
    """WCAG large text: 18pt (24px), or 14pt (about 18.66px) and bold."""
    return size_px >= 24 or (size_px >= 18.66 and weight >= 700)


def required_ratio(size_px: float, weight: int) -> float:
    return 3.0 if is_large(size_px, weight) else 4.5


# ---------- local web server ----------

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002 (name set by the standard library)
        pass


def serve(folder: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(folder))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_address[1]


def find_pages(folder: Path) -> list[str]:
    pages = []
    for path in sorted(folder.rglob("*.html")):
        rel = path.relative_to(folder)
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts[:-1]):
            continue
        if len(rel.parts) > 3:
            continue
        pages.append(rel.as_posix())
    pages.sort(key=lambda p: (p != "index.html", p.count("/"), p))
    return pages[:MAX_PAGES]


# ---------- results ----------

class Results:
    def __init__(self) -> None:
        self.items: dict[tuple, dict] = {}
        self.notes: list[str] = []

    def add(self, level: str, check: str, page: str, width: int | str, detail: str) -> None:
        key = (level, check, page, detail)
        item = self.items.setdefault(key, {"level": level, "check": check, "page": page, "detail": detail, "widths": []})
        if width not in item["widths"]:
            item["widths"].append(width)

    def of(self, level: str) -> list[dict]:
        return sorted((i for i in self.items.values() if i["level"] == level), key=lambda i: (i["check"], i["page"], i["detail"]))


def evaluate_page(results: Results, page: str, width: int, data: dict, site: Path, origin: str) -> dict:
    """Turn what the browser measured into failures and warnings. Returns style counts for D12."""
    if data["overflow"]:
        detail = "; ".join(data["spill"]) or "the page is wider than the screen"
        results.add("fail", "D01", page, width, detail)

    for t in data["texts"]:
        ratio = contrast(t["color"], t["background"])
        if ratio is None:
            continue
        need = required_ratio(t["size"], t["weight"])
        if ratio + 0.005 < need:
            results.add("fail", "D04", page, width, f'{t["what"]}: {ratio:.2f}:1, needs {need:g}:1')

    for target in data["targets"][:12]:
        results.add("fail", "D05", page, width, target)

    for img in data["images"]:
        name = unquote(urlparse(img["src"]).path.rsplit("/", 1)[-1]) or img["what"]
        if not img["hasAlt"]:
            results.add("fail", "D06", page, "all", f"{name} has no alt attribute")
        if img["shown"] and not img["hasSize"]:
            results.add("warn", "D07", page, "all", f"{name} has no width and height")
        if img["src"].startswith(origin):
            file = site / unquote(urlparse(img["src"]).path).lstrip("/")
            if file.is_file():
                kb = file.stat().st_size / 1024
                if kb > IMAGE_FAIL_KB:
                    results.add("fail", "D08", page, "all", f"{name} is {kb:,.0f} KB")
                elif kb > IMAGE_WARN_KB:
                    results.add("warn", "D08", page, "all", f"{name} is {kb:,.0f} KB")
        if img["shown"] and img["renderedWidth"] and img["naturalWidth"] > img["renderedWidth"] * 3 and width == 390:
            results.add("warn", "D08", page, width, f"{name} is {img['naturalWidth']}px wide but shown at {round(img['renderedWidth'])}px on a phone")

    levels = [h["level"] for h in data["headings"]]
    if levels.count(1) != 1:
        results.add("fail", "D09", page, "all", f"{levels.count(1)} h1 headings (should be exactly 1)")
    for before, after in zip(levels, levels[1:]):
        if after > before + 1:
            results.add("warn", "D09", page, "all", f"jumps from h{before} to h{after}")
            break

    if not data["lang"]:
        results.add("fail", "D10", page, "all", "no lang attribute on <html>")
    if not data["title"]:
        results.add("fail", "D10", page, "all", "no <title>")
    if "width=device-width" not in data["viewport"].replace(" ", ""):
        results.add("fail", "D10", page, "all", "no mobile viewport setting (<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">)")

    if data["nextShows"]:
        results.add("warn", "D13", page, width, f"the next section shows on the first screen: {data['nextShows']}")
    if data["actionBelow"]:
        results.add("warn", "D13", page, width, f"the main button is below the first screen: {data['actionBelow']}")
    if data["h1Lines"] > 3:
        results.add("warn", "D14", page, width, f"the h1 runs to {data['h1Lines']} lines")
    if width >= 1024 and len(data["edges"]) > 2:
        results.add("warn", "D15", page, width, f"section headings start at {len(data['edges'])} different left edges: {', '.join(str(e) + 'px' for e in sorted(data['edges']))}")
    for r in data["reading"][:6]:
        if r["size"] < 16:
            results.add("warn", "D16", page, width, f"{r['what']}: reading text at {r['size']:g}px (aim for 16px or more)")
        elif width >= 1024 and r["width"] / r["size"] > 40:
            results.add("warn", "D16", page, width, f"{r['what']}: lines about {round(r['width'] / r['size'] * 2)} characters long (aim for 75 or fewer)")
    tiny = sorted({round(t['size'], 1) for t in data["texts"] if t["size"] < 13})
    if tiny:
        results.add("warn", "D16", page, width, f"text at {', '.join(f'{s:g}px' for s in tiny)}: nothing under 13px")
    if data["unmeasured"]:
        results.add("note", "D04", page, width, f"{data['unmeasured']} text items sit on an image, gradient or see-through layer, so contrast was not measured: check them by eye")
    if data["canvases"]:
        results.add("note", "D11", page, "all", f"{data['canvases']} canvas element(s): animation drawn by JavaScript or WebGL cannot be measured. Check by eye with 'reduce motion' on")

    return {
        "font sizes": {round(t["size"]) for t in data["texts"]},
        "font families": {t["family"] for t in data["texts"] if t["family"]},
        "text colours": {t["color"] for t in data["texts"]},
    }


def slug(page: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", page.removesuffix(".html")).strip("-") or "page"


def run(site: Path, pages: list[str], widths: list[int], out: Path, browser_path: str | None) -> tuple[Results, dict]:
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("COULD NOT CHECK: Playwright is not installed. Install the approved version:\n"
                         "  python -m pip install --only-binary :all: --require-hashes -r secure-build/requirements-design.txt\n"
                         "  python -m playwright install chromium")

    results = Results()
    server, port = serve(site)
    origin = f"http://127.0.0.1:{port}"
    screens = out / "screens"
    screens.mkdir(parents=True, exist_ok=True)
    styles: dict[str, set] = {name: set() for name in LIMITS}
    worst: dict[str, tuple[int, str, set]] = {name: (0, "", set()) for name in LIMITS}
    blocked_total = 0

    def guard(blocked: list):
        def handler(route, request):
            url = request.url
            if url.startswith(origin + "/") or url == origin or url.startswith(("data:", "blob:")):
                route.continue_()
            else:
                blocked.append(url)
                route.abort()
        return handler

    try:
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(executable_path=browser_path) if browser_path else pw.chromium.launch()
            except PlaywrightError as error:
                raise SystemExit(f"COULD NOT CHECK: the browser would not start ({str(error).splitlines()[0]}).\n"
                                 "Run: python -m playwright install chromium   or pass --browser PATH")
            for page_path in pages:
                url = f"{origin}/{page_path}"
                for width in widths:
                    context = browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=1,
                                                  service_workers="block", reduced_motion="no-preference")
                    blocked: list[str] = []
                    errors: list[str] = []
                    context.route("**/*", guard(blocked))
                    page = context.new_page()
                    page.on("console", lambda msg, e=errors: e.append(msg.text) if msg.type == "error" else None)
                    page.on("pageerror", lambda exc, e=errors: e.append(str(exc)))
                    try:
                        response = page.goto(url, wait_until="load", timeout=30000)
                        if response is None or response.status >= 400:
                            results.add("fail", "D03", page_path, width, f"page did not load (HTTP {response.status if response else 'no response'})")
                            context.close()
                            continue
                        page.evaluate(SCROLL_THROUGH_JS)
                        page.wait_for_timeout(500)
                        data = page.evaluate(COLLECT_JS)
                        page.screenshot(path=str(screens / f"{slug(page_path)}-{width}.png"), full_page=True)
                    except PlaywrightError as error:
                        results.add("fail", "D03", page_path, width, f"the browser could not finish: {str(error).splitlines()[0][:160]}")
                        context.close()
                        continue
                    for name, values in evaluate_page(results, page_path, width, data, site, origin).items():
                        styles[name] |= values
                        if len(values) > worst[name][0]:
                            worst[name] = (len(values), f"{page_path} at {width}px", values)
                    for b in sorted(set(blocked)):
                        host = urlparse(b).netloc or b[:60]
                        results.add("fail", "D02", page_path, width, f"tried to load from {host} (blocked): {b[:120]}")
                    blocked_total += len(blocked)
                    for e in errors:
                        if "net::ERR_FAILED" in e and blocked:
                            continue  # the error caused by our own blocking, already reported as D02
                        results.add("fail", "D03", page_path, width, e[:200])
                    context.close()

                # Reduced motion: does animation stop when the visitor asks for less?
                context = browser.new_context(viewport={"width": max(widths), "height": 900}, reduced_motion="reduce", service_workers="block")
                context.route("**/*", guard([]))
                page = context.new_page()
                try:
                    page.goto(url, wait_until="load", timeout=30000)
                    page.evaluate(SCROLL_THROUGH_JS)
                    page.wait_for_timeout(1500)
                    for anim in page.evaluate(RUNNING_ANIMATIONS_JS):
                        how_long = "forever" if anim["iterations"] == "forever" else f"{anim['duration']:.0f} ms"
                        results.add("fail", "D11", page_path, "reduce", f"{anim['who']} still animates ({anim['name']}, {how_long})")
                except PlaywrightError as error:
                    results.add("fail", "D03", page_path, "reduce", f"the browser could not finish: {str(error).splitlines()[0][:160]}")
                context.close()
            browser.close()
    finally:
        server.shutdown()

    for name, limit in LIMITS.items():
        count, where, values = worst[name]
        if count > limit:
            shown = ", ".join(sorted(str(v) for v in values))[:200]
            results.add("warn", "D12", where.split(" at ")[0], "all", f"{count} {name} on one screen width ({where}; aim for {limit} or fewer): {shown}")
    summary = {name: sorted(str(v) for v in values) for name, values in styles.items()}
    summary["blocked requests"] = blocked_total
    return results, summary


def write_report(results: Results, out: Path, site: Path, pages: list[str], widths: list[int], styles: dict) -> str:
    fails, warns, notes = results.of("fail"), results.of("warn"), results.of("note")
    verdict = "FAIL" if fails else "PASS"
    lines = [
        "# Design check",
        "",
        f"**{verdict}**: {len(fails)} failure(s), {len(warns)} warning(s), {len(notes)} note(s).",
        f"Site: `{site}` · pages: {len(pages)} · widths: {', '.join(map(str, widths))} px, plus a 'reduce motion' pass.",
        "",
        "Machine checks only. They catch broken, unreadable, slow and leaky pages. They cannot judge taste: "
        "look at the screenshots in `screens/` against the securxpert-design review checklist and rejection list.",
        "",
    ]
    for title, items in (("Failures", fails), ("Warnings", warns), ("Not measured: check by eye", notes)):
        if not items:
            continue
        lines += [f"## {title}", "", "| Check | Page | Width | What was found |", "| --- | --- | --- | --- |"]
        for i in items:
            name = CHECKS[i["check"]][0]
            width = ", ".join(str(w) for w in i["widths"])
            detail = i["detail"].replace("|", "\\|")
            lines.append(f"| {i['check']} {name} | {i['page']} | {width} | {detail} |")
        lines.append("")
    used = sorted({i["check"] for i in fails + warns})
    if used:
        lines += ["## Why these matter", ""]
        lines += [f"- **{c} {CHECKS[c][0]}:** {CHECKS[c][1]}" for c in used]
        lines.append("")
    lines += ["## Styles in use", ""]
    for name in LIMITS:
        lines.append(f"- {name}: {len(styles[name])} ({', '.join(styles[name])[:160]})")
    lines.append("")
    text = "\n".join(lines)
    (out / "report.md").write_text(text, encoding="utf-8")
    (out / "report.json").write_text(json.dumps({"verdict": verdict, "failures": fails, "warnings": warns,
                                                 "notes": notes, "styles": styles, "pages": pages, "widths": widths},
                                                indent=2), encoding="utf-8")
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a static website in a real browser.")
    parser.add_argument("site", help="folder that holds the website (index.html and friends)")
    parser.add_argument("--pages", default="", help="comma separated pages relative to the site folder (default: all .html files)")
    parser.add_argument("--widths", default=",".join(map(str, DEFAULT_WIDTHS)), help="comma separated screen widths in pixels")
    parser.add_argument("--out", default="design-check", help="folder for the report and screenshots")
    parser.add_argument("--browser", default=os.environ.get("DESIGN_CHECK_BROWSER") or None,
                        help="path to a Chromium or Chrome executable (default: the one Playwright installed)")
    args = parser.parse_args(argv)

    site = Path(args.site).resolve()
    if not site.is_dir():
        print(f"COULD NOT CHECK: {site} is not a folder.")
        return 2
    pages = [p.strip().lstrip("/") for p in args.pages.split(",") if p.strip()] or find_pages(site)
    pages = [p for p in pages if (site / p).is_file() and (site / p).resolve().is_relative_to(site)]
    if not pages:
        print(f"COULD NOT CHECK: no .html pages found in {site}.")
        return 2
    try:
        widths = sorted({int(w) for w in args.widths.split(",") if w.strip()})
    except ValueError:
        print("COULD NOT CHECK: --widths must be numbers, e.g. 390,768,1024,1440")
        return 2
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    try:
        results, styles = run(site, pages, widths, out, args.browser)
    except SystemExit as stop:
        print(stop)
        return 2
    text = write_report(results, out, site, pages, widths, styles)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    return 1 if results.of("fail") else 0


if __name__ == "__main__":
    sys.exit(main())
