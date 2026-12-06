"""Tests for tools/build.py. Run with:  python3 -m unittest discover -s tests -v

They cover the things that matter for safety and for the monthly switch:
escaping of content (AC05), link checks, which theme shows, the verse of the
day failing safely, and that the built site has no scripts.
"""
import datetime as dt
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402

SAMPLE = ROOT / "tests" / "sample-content"


class ParseFields(unittest.TestCase):
    def test_multiline_and_comments(self):
        text = "# note\nTitle: Hello\nPassage: line one\nline two\n\nline three\nReference: John 3:16\n"
        f = build.parse_fields(text, build.THEME_KEYS)
        self.assertEqual(f["title"], "Hello")
        self.assertEqual(f["passage"], "line one\nline two\n\nline three")
        self.assertEqual(f["reference"], "John 3:16")

    def test_colon_inside_passage_is_not_a_new_field(self):
        f = build.parse_fields("Passage: Matthew 5:3 says\nBlessed: are the poor\n", build.THEME_KEYS)
        self.assertIn("Blessed: are the poor", f["passage"])


class Links(unittest.TestCase):
    def test_only_https(self):
        self.assertIsNone(build.safe_url("javascript:alert(1)"))
        self.assertIsNone(build.safe_url("http://forms.office.com/x"))
        self.assertIsNone(build.safe_url("https://user:pass@forms.office.com/x"))
        self.assertEqual(build.safe_url("https://example.org/a"), "https://example.org/a")

    def test_form_host_allow_list(self):
        self.assertIsNone(build.safe_url("https://evil.example/forms.office.com", build.FORM_HOSTS))
        self.assertIsNotNone(build.safe_url("https://forms.office.com/r/abc", build.FORM_HOSTS))
        self.assertIsNotNone(build.safe_url("https://forms.cloud.microsoft/r/abc", build.FORM_HOSTS))


class Escaping(unittest.TestCase):
    def test_content_is_escaped(self):
        hostile = '<script>alert(1)</script>"><img src=x onerror=alert(1)>'
        settings = {"headline": hostile, "lead": hostile}
        theme = build.Theme("2026-12", {"title": hostile, "passage": hostile, "reference": hostile,
                                        "translation": "NIV", "encouragement": hostile})
        verse = {"reference": hostile, "text": hostile, "version": hostile, "copyright": hostile}
        page = build.build_home(settings, {}, theme, None, [], verse, dt.date(2026, 12, 4))
        self.assertNotIn("<script", page)
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;script&gt;", page)


class ThemeChoice(unittest.TestCase):
    def setUp(self):
        self.themes = build.load_themes(SAMPLE / "themes")

    def test_unpublished_is_ignored(self):
        self.assertNotIn("2027-01", [t.month for t in self.themes])

    def test_this_month(self):
        self.assertEqual(build.pick_theme(self.themes, dt.date(2026, 12, 1)).month, "2026-12")

    def test_falls_back_to_latest_earlier(self):
        self.assertEqual(build.pick_theme(self.themes, dt.date(2027, 3, 1)).month, "2026-12")

    def test_none_before_first(self):
        self.assertIsNone(build.pick_theme(self.themes, dt.date(2026, 1, 1)))

    def test_picture_only_theme_is_used(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "2027-02.jpg").write_bytes((SAMPLE / "themes" / "2026-12.jpg").read_bytes())
            themes = build.load_themes(Path(d))
            self.assertEqual([t.month for t in themes], ["2027-02"])


class FakeResponse(io.BytesIO):
    def __init__(self, data, status=200):
        super().__init__(json.dumps(data).encode())
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_opener(responses):
    def opener(req, timeout=10):
        assert req.headers.get("X-yvp-app-key") == "KEY"
        for fragment, data in responses.items():
            if req.full_url.split("?")[0].endswith(fragment):
                if isinstance(data, Exception):
                    raise data
                return FakeResponse(data)
        raise AssertionError("unexpected url " + req.full_url)
    return opener


class Verse(unittest.TestCase):
    good = {
        "verse-of-the-days/338": {"day": 338, "passage_id": "JHN.3.16", "image_id": None},
        "passages/JHN.3.16": {"id": "JHN.3.16", "content": "For God so loved <b>the world</b>", "reference": "John 3:16"},
        "bibles/113": {"id": 113, "abbreviation": "NIVUK", "copyright": "\"Sample copyright\""},
    }

    def test_no_key_means_fallback(self):
        self.assertIsNone(build.fetch_verse(None, "113", dt.date(2026, 12, 4)))

    def test_good_response(self):
        v = build.fetch_verse("KEY", "113", dt.date(2026, 12, 4), opener=fake_opener(self.good))
        self.assertEqual(v["reference"], "John 3:16")
        self.assertEqual(v["text"], "For God so loved the world")
        self.assertEqual(v["version"], "NIVUK")
        self.assertEqual(v["copyright"], "Sample copyright")

    def test_network_error_means_fallback(self):
        bad = dict(self.good)
        bad["verse-of-the-days/338"] = OSError("down")
        self.assertIsNone(build.fetch_verse("KEY", "113", dt.date(2026, 12, 4), opener=fake_opener(bad)))

    def test_strange_passage_id_is_refused(self):
        bad = dict(self.good)
        bad["verse-of-the-days/338"] = {"day": 338, "passage_id": "../../admin"}
        self.assertIsNone(build.fetch_verse("KEY", "113", dt.date(2026, 12, 4), opener=fake_opener(bad)))


class CardPanel(unittest.TestCase):
    def test_hidden_without_pathways(self):
        self.assertEqual(build.section_card_panel([]), "")

    def test_shown_with_a_pathway(self):
        pw = build.Pathway("serve", {"title": "I want to serve", "line": "<b>x</b>"}, None)
        html_out = build.section_card_panel([pw])
        self.assertIn("I want to serve", html_out)
        self.assertIn("I&#x27;m new here", html_out)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", html_out)


class DailyVerses(unittest.TestCase):
    def test_references_become_usfm(self):
        self.assertEqual(build.to_usfm("Matthew 19:26"), "MAT.19.26")
        self.assertEqual(build.to_usfm("Phil 4:6-7"), "PHP.4.6-7")
        self.assertEqual(build.to_usfm("1 Corinthians 13:4"), "1CO.13.4")
        self.assertEqual(build.to_usfm("Psalm 23:1"), "PSA.23.1")

    def test_bad_references_are_refused(self):
        for bad in ("Mark 9", "Nothing 1:1", "John 3:16-2", "../../admin", "John 3:16; DROP"):
            self.assertIsNone(build.to_usfm(bad), bad)

    def test_list_is_read_by_day(self):
        theme = build.Theme("2026-12", {"daily verses": "1: Matthew 19:26\n4: Mark 9:23\n40: John 3:16\nnonsense"})
        self.assertEqual(build.daily_verses(theme), {1: "MAT.19.26", 4: "MRK.9.23"})
        self.assertEqual(build.theme_passage_for(theme, dt.date(2026, 12, 4)), "MRK.9.23")
        self.assertIsNone(build.theme_passage_for(theme, dt.date(2026, 12, 5)))
        # an older theme still on show next month does not supply verses
        self.assertIsNone(build.theme_passage_for(theme, dt.date(2027, 1, 4)))

    def test_theme_verse_is_fetched_without_verse_of_the_day(self):
        responses = {
            "passages/MRK.9.23": {"id": "MRK.9.23", "content": "Everything is possible", "reference": "Mark 9:23"},
            "bibles/113": {"id": 113, "abbreviation": "NIVUK", "copyright": "Sample"},
        }
        v = build.fetch_verse("KEY", "113", dt.date(2026, 12, 4), opener=fake_opener(responses),
                              passage_id="MRK.9.23")
        self.assertEqual(v["reference"], "Mark 9:23")
        self.assertTrue(v["from_theme"])


class PastorWord(unittest.TestCase):
    def test_message_is_escaped(self):
        out = build.section_pastor_word(None, {"signed": "<b>me</b>"}, "<script>x</script>")
        self.assertNotIn("<script", out)
        self.assertIn("&lt;b&gt;me&lt;/b&gt;", out)
        self.assertIn("Thank you for worshipping with us.", out)

    def test_no_message_means_no_quote(self):
        out = build.section_pastor_word(None, {})
        self.assertNotIn("pastor-quote", out)
        self.assertIn("Pastor Bimbo Odunsi", out)

    def test_monthly_word_needs_approval(self):
        theme = build.Theme("2026-12", {"word from the pastor": "Monthly word", "pastor approved": "no"})
        self.assertEqual(build.pastor_message(theme, {"message": "Standing word"}), "Standing word")
        theme.fields["pastor approved"] = "yes"
        self.assertEqual(build.pastor_message(theme, {"message": "Standing word"}), "Monthly word")


class Footer(unittest.TestCase):
    def test_social_links_are_checked(self):
        build.SITE.update({"instagram": build.safe_url("https://www.instagram.com/kiccromford/", build.INSTAGRAM_HOSTS),
                           "facebook": build.safe_url("https://evil.example/kicc", build.FACEBOOK_HOSTS)})
        out = build.footer()
        self.assertIn("instagram.com/kiccromford", out)
        self.assertNotIn("evil.example", out)
        self.assertIn("KICC Romford</p>", out)
        build.SITE.update({"instagram": None, "facebook": None})

    def test_no_bible_copyright_in_footer(self):
        self.assertNotIn("bible-notice", build.footer())


class SundayWords(unittest.TestCase):
    def write(self, folder, name, data):
        (folder / name).write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")

    def test_latest_word_on_or_before_today(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)
            self.write(f, "a.json", {"sunday": "2026-11-29", "word": "Last week"})
            self.write(f, "b.json", {"sunday": "2026-12-06", "word": "This week"})
            self.write(f, "c.json", {"sunday": "2026-12-13", "word": "Next week"})
            words = build.load_sunday_words(f)
            self.assertEqual(build.pick_sunday_word(words, dt.date(2026, 12, 9)).word, "This week")
            self.assertIsNone(build.pick_sunday_word(words, dt.date(2026, 11, 1)))

    def test_over_the_limit_or_broken_files_are_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)
            self.write(f, "long.json", {"sunday": "2026-12-06", "word": "x" * 421})
            self.write(f, "ok.json", {"sunday": "2026-11-29", "word": "y" * 420})
            self.write(f, "nodate.json", {"sunday": "soon", "word": "z"})
            self.write(f, "broken.json", "{not json")
            self.write(f, "list.json", "[1, 2]")
            words = build.load_sunday_words(f)
            self.assertEqual([w.word for w in words], ["y" * 420])

    def test_word_is_escaped_and_dated(self):
        out = build.section_pastor_word(None, {}, "<script>x</script>", sunday=dt.date(2026, 12, 6))
        self.assertNotIn("<script", out)
        self.assertIn("Sunday 6 December", out)


class ThemeFromEditor(unittest.TestCase):
    def test_editor_entry_is_read_and_checked(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)
            (f / "jan.png").write_bytes(b"x")
            (f / "2027-01.json").write_text(json.dumps({
                "theme_month": "2027-01", "title": "New Year", "passage": "<b>Hi</b>", "image": "jan.png"}))
            (f / "bad-month.json").write_text(json.dumps({"theme_month": "next month", "title": "No"}))
            (f / "escape.json").write_text(json.dumps({
                "theme_month": "2027-02", "title": "Feb", "image": "../../../etc/passwd"}))
            themes = {t.month: t for t in build.load_themes(f)}
            self.assertEqual(themes["2027-01"].fields["title"], "New Year")
            self.assertEqual(themes["2027-01"].image, f / "jan.png")
            self.assertNotIn("next month", [t.month for t in themes.values()])
            self.assertIsNone(themes["2027-02"].image)

    def test_unpublished_entry_is_hidden(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)
            (f / "2027-03.json").write_text(json.dumps({"theme_month": "2027-03", "title": "Draft", "published": False}))
            self.assertEqual(build.load_themes(f), [])


class Editor(unittest.TestCase):
    def test_helper_must_be_a_cloudflare_worker(self):
        self.assertIsNone(build.editor_helper({"editor sign in helper": "https://evil.example/auth"}))
        self.assertIsNone(build.editor_helper({"editor sign in helper": "http://x.workers.dev"}))
        self.assertEqual(build.editor_helper({"editor sign in helper": "https://a.b.workers.dev/"}),
                         "https://a.b.workers.dev")

    def test_editor_only_loads_when_set_up(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            self.assertFalse(build.build_editor({"github repository": "kiccromford/kiccromford.github.io"}, out))
            self.assertNotIn("<script", (out / "admin" / "index.html").read_text())
            self.assertFalse((out / "admin" / "config.yml").exists())
            ready = build.build_editor({"github repository": "kiccromford/kiccromford.github.io",
                                        "editor sign in helper": "https://a.b.workers.dev"}, out)
            self.assertTrue(ready)
            page = (out / "admin" / "index.html").read_text()
            self.assertIn('src="../assets/admin/sveltia-cms.js"', page)
            self.assertIn("script-src &#x27;self&#x27;;", page)
            config = (out / "admin" / "config.yml").read_text()
            self.assertIn("auth_scope: public_repo", config)
            self.assertIn("maxlength: 420", config)

    def test_bad_repository_name_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(build.build_editor({"github repository": "a/b\nbackend: evil",
                                                 "editor sign in helper": "https://a.b.workers.dev"}, Path(d)))

    def test_cms_files_match_their_recorded_fingerprints(self):
        admin = build.ASSETS / "admin"
        for line in (admin / "SHA256SUMS.txt").read_text().splitlines():
            digest, name = line.split(maxsplit=1)
            data = (admin / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, name)


class EditorialSections(unittest.TestCase):
    def test_next_service_is_this_or_the_coming_sunday(self):
        self.assertEqual(build.next_sunday(dt.date(2026, 12, 6)), dt.date(2026, 12, 6))    # Sunday
        self.assertEqual(build.next_sunday(dt.date(2026, 12, 7)), dt.date(2026, 12, 13))   # Monday
        self.assertEqual(build.next_sunday(dt.date(2026, 12, 12)), dt.date(2026, 12, 13))  # Saturday
        hero = build.section_hero("Hi", "Lead", None, today=dt.date(2026, 12, 9))
        self.assertIn("Sunday 13 December", hero)

    def test_fact_strip_can_be_paused_without_script(self):
        strip = build.section_fact_strip()
        self.assertIn('type="checkbox" id="strip-pause"', strip)
        self.assertIn('for="strip-pause"', strip)
        self.assertIn('class="strip-group strip-copy" aria-hidden="true"', strip)
        self.assertNotIn("<script", strip)

    def test_join_cards_and_children(self):
        cards = build.section_three_columns("https://www.youtube.com/@KICCRomford/live", today=dt.date(2026, 12, 6))
        self.assertIn("ages 3 to 17", cards)
        self.assertIn('href="#children"', cards)
        self.assertIn("card-online no-img", cards)          # no picture uploaded
        self.assertIn("A verse for every day", cards)       # no verse: Bible App button
        no_link = build.section_three_columns(None, today=dt.date(2026, 12, 6))
        self.assertIn("Ask us for the link", no_link)
        children = build.section_children()
        for name in ("Preteen classes", "Teenage class", "KICC Royals"):
            self.assertIn(name, children)
        self.assertIn('id="children"', children)

    def test_questions_link_to_the_live_service(self):
        out = build.section_info_panel(youtube="https://www.youtube.com/@KICCRomford/live")
        self.assertIn('href="https://www.youtube.com/@KICCRomford/live"', out)
        self.assertIn("<details class=\"qa\">", out)
        self.assertIn("Email us and we will send you the link", build.section_info_panel())

    def test_every_action_is_a_gold_button(self):
        with tempfile.TemporaryDirectory() as d:
            build.main(["--content", str(SAMPLE), "--out", d, "--today", "2026-12-04"])
            page = (Path(d) / "index.html").read_text()
            self.assertNotIn("pill-navy", page)
            self.assertNotIn("btn-navy", page)
            self.assertGreaterEqual(page.count('class="btn btn-gold'), 8)


class ShortLink(unittest.TestCase):
    def test_welcome_page_forwards_to_the_form_without_script(self):
        with tempfile.TemporaryDirectory() as d:
            build.main(["--content", str(SAMPLE), "--out", d, "--today", "2026-12-04"])
            page = (Path(d) / "welcome" / "index.html").read_text()
            self.assertIn('http-equiv="refresh" content="0; url=https://forms.office.com/r/SAMPLE"', page)
            self.assertIn('<a href="https://forms.office.com/r/SAMPLE">', page)
            self.assertIn('name="robots" content="noindex"', page)
            self.assertNotIn("<script", page)

    def test_no_page_when_the_form_link_is_missing_or_not_allowed(self):
        with tempfile.TemporaryDirectory() as d:
            content = Path(d) / "content"
            import shutil
            shutil.copytree(SAMPLE, content)
            settings = content / "settings.txt"
            settings.write_text(settings.read_text().replace(
                "https://forms.office.com/r/SAMPLE", "https://evil.example/forms.office.com"))
            build.main(["--content", str(content), "--out", str(Path(d) / "out"), "--today", "2026-12-04"])
            self.assertFalse((Path(d) / "out" / "welcome").exists())

    def test_link_is_escaped(self):
        page = build.forward_page('https://forms.office.com/r/a"><script>')
        self.assertNotIn('"><script>', page)


class WholeBuild(unittest.TestCase):
    def test_build_has_no_scripts_and_hides_bad_links(self):
        with tempfile.TemporaryDirectory() as d:
            build.main(["--content", str(SAMPLE), "--out", d, "--today", "2026-12-04"])
            pages = list(Path(d).rglob("*.html"))
            self.assertGreaterEqual(len(pages), 5)
            for p in pages:
                text = p.read_text()
                self.assertNotIn("<script", text, p)
                self.assertNotIn("javascript:", text, p)
            for img in (Path(d) / "images").glob("*.jpg"):
                from PIL import Image
                with Image.open(img) as im:
                    self.assertFalse(im.getexif(), f"{img.name} still has EXIF data")


if __name__ == "__main__":
    unittest.main()
