"""Standard-library regression tests against the actual publishing structure."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from render_homepage import START, END, ORIGIN, Parser, generate, read_stories, STORY  # noqa: E402


def feed(html):
    document = Parser(html).root
    container = next(n for n in document.walk("div") if n.attrs.get("id") == "headlines")
    return list(container.walk("article"))


def href(card):
    return next(card.walk("a")).attrs["href"]


def legacy_html(html):
    return [card for card in re.findall(r"<article\b[^>]*>.*?</article>", html, flags=re.S)
            if 'href="/archive/#/story/' in card]


class CurrentHomepageTests(unittest.TestCase):
    def setUp(self):
        self.html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.stories = read_stories(ROOT)
        self.cards = feed(self.html)

    def test_every_update_is_a_static_direct_link_once(self):
        actual = [href(c) for c in self.cards if STORY.fullmatch(href(c))]
        expected = [s.href for s in sorted(self.stories, key=lambda s: s.day, reverse=True)]
        self.assertEqual(actual, expected)
        self.assertEqual(len({href(c) for c in self.cards}), len(self.cards))

    def test_all_cards_are_chronological_same_day_archive_order(self):
        dates = [c.attrs["data-date"] for c in self.cards]
        self.assertEqual(dates, sorted(dates, reverse=True))
        for c in self.cards:
            self.assertIn("data-section", c.attrs)

    def test_images_credits_headlines_summaries_and_dates(self):
        by_href = {href(c): c for c in self.cards}
        for s in self.stories:
            c = by_href[s.href]
            self.assertEqual(c.attrs["data-section"], s.section)
            self.assertEqual(c.attrs["data-date"], s.day)
            self.assertEqual(next(c.walk("h2")).text(), s.title)
            self.assertEqual(next(c.walk("p")).text(), s.summary)
            self.assertEqual(next(c.walk("time")).text(), s.date_label)
            images = list(c.walk("img"))
            credits = [n.text() for n in c.walk("span") if n.has_class("photo-credit")]
            if s.cover:
                self.assertEqual(len(images), 1)
                img = images[0].attrs
                self.assertEqual((img["src"], img["alt"], img["width"], img["height"]),
                                 (s.cover, s.alt, str(s.width), str(s.height)))
                self.assertEqual(credits, [s.credit])
                self.assertTrue((ROOT / s.cover.lstrip("/")).is_file())
            else:
                self.assertEqual(images, [])
                self.assertEqual(credits, [])
                self.assertTrue(c.has_class("feed-text"))

    def test_idempotent_and_legacy_cards_not_rewritten(self):
        out, count, legacy = generate(ROOT, self.html)
        self.assertEqual(out, self.html)
        self.assertEqual(legacy_html(out), legacy_html(self.html))
        self.assertEqual(legacy, len(legacy_html(self.html)))
        self.assertEqual(count, len(self.stories))
        self.assertEqual(out.split(START)[0], self.html.split(START)[0])
        self.assertEqual(out.split(END)[1], self.html.split(END)[1])


class FuturePublishingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("index.html", "sitemap.xml"):
            shutil.copyfile(ROOT / name, self.root / name)
        shutil.copytree(ROOT / "updates", self.root / "updates")
        self.homepage = self.root / "index.html"
        self.archive = self.root / "updates/index.html"
        self.sitemap = self.root / "sitemap.xml"
        self.original = self.homepage.read_text(encoding="utf-8")
        self.href = "/updates/future-test-fixture/"
        self.cover = self.href + "cover.webp"
        self.before = read_stories(self.root)

    def add_story(self, day=None):
        day = day or max(s.day for s in self.before)
        marker = '<section id="routine-stories" aria-label="Latest stories">'
        self.archive.write_text(self.archive.read_text(encoding="utf-8").replace(
            marker, marker + f'<article class="entry" data-category="Transport" data-cover="{self.cover}" '
            'data-cover-alt="Fixture &amp; test" data-cover-credit="Test credit only">'
            f'<h2><a href="{self.href}">Fixture &lt;safe&gt; &amp; new</a></h2>'
            f'<div class="meta"><time datetime="{day}">{day}</time></div>'
            '<p>Simulated publication. NOT actual news.</p></article>', 1), encoding="utf-8")
        directory = self.root / self.href.lstrip("/")
        directory.mkdir()
        (directory / "index.html").write_text(
            f'<html><body><img src="{self.cover}" width="1000" height="667" alt="Fixture &amp; test"></body></html>',
            encoding="utf-8")
        # Copy a file solely to test the fixture's cover existence; nothing is published.
        sample = next(s for s in self.before if s.cover)
        shutil.copyfile(self.root / sample.cover.lstrip("/"), directory / "cover.webp")
        self.sitemap.write_text(self.sitemap.read_text(encoding="utf-8").replace(
            "</urlset>", f"<url><loc>{ORIGIN}{self.href}</loc></url>\n</urlset>"), encoding="utf-8")

    def test_future_story_is_inserted_once_and_sorted(self):
        self.add_story()
        output, count, legacy = generate(self.root, self.original)
        cards = feed(output)
        self.assertEqual(href(cards[0]), self.href)
        self.assertEqual(count, len(self.before) + 1)
        self.assertEqual(sum(href(c) == self.href for c in cards), 1)
        self.assertEqual(next(cards[0].walk("h2")).text(), "Fixture <safe> & new")
        self.assertIn("Fixture &lt;safe&gt; &amp; new", output)
        self.assertEqual(self.original.count(self.href), 0)
        self.assertEqual(legacy_html(output), legacy_html(self.original))
        self.assertEqual(generate(self.root, output)[0], output)

    def test_backdated_fixture_respects_chronology(self):
        self.add_story("2026-10-01")
        output, _, _ = generate(self.root, self.original)
        self.assertEqual(href(feed(output)[-1]), self.href)

    def test_missing_cover_fails_without_touching_homepage(self):
        self.add_story()
        (self.root / self.cover.lstrip("/")).unlink()
        with self.assertRaisesRegex(ValueError, "Missing cover file"):
            generate(self.root, self.original)
        self.assertEqual(self.homepage.read_text(encoding="utf-8"), self.original)

    def test_archive_sitemap_mismatch_fails(self):
        self.add_story()
        self.sitemap.write_text((ROOT / "sitemap.xml").read_text(encoding="utf-8"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Archive and sitemap"):
            generate(self.root, self.original)

    def test_duplicate_archive_entry_fails(self):
        self.add_story()
        html = self.archive.read_text(encoding="utf-8")
        start = html.index('<article class="entry"')
        end = html.index("</article>", start) + len("</article>")
        self.archive.write_text(html[:start] + html[start:end] + html[start:], encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate archive entry"):
            generate(self.root, self.original)

    def test_check_flags_stale_feed_and_does_not_write(self):
        self.add_story()
        cmd = [sys.executable, str(ROOT / "scripts/render_homepage.py"),
               "--root", str(self.root), "--check"]
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("stale", result.stderr)
        self.assertEqual(self.homepage.read_text(encoding="utf-8"), self.original)
        other = subprocess.run(cmd[:-1], capture_output=True, text=True)
        self.assertEqual(other.returncode, 0, other.stderr)
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
