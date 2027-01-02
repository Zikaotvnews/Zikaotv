"""Validate article inventory and metadata not covered by homepage rendering."""
from datetime import date, datetime
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from render_homepage import ORIGIN, Parser, read_stories  # noqa: E402


def article_day(value):
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        try:
            return datetime.fromisoformat(value).date().isoformat()
        except ValueError:
            return None


def validate_articles(root):
    stories = read_stories(root)  # existing archive, sitemap, cover checks
    listed = {s.href for s in stories}
    actual = {
        "/" + p.parent.relative_to(root).as_posix() + "/"
        for p in (root / "updates").rglob("index.html")
        if p.parent != root / "updates"
    }
    if listed != actual:
        raise ValueError(
            f"Article inventory mismatch; unlisted={sorted(actual-listed)}, "
            f"missing={sorted(listed-actual)}"
        )

    for story in stories:
        path = root / story.href.lstrip("/") / "index.html"
        doc = Parser(path.read_text(encoding="utf-8")).root
        canonical = [
            n.attrs.get("href")
            for n in doc.walk("link")
            if "canonical" in n.attrs.get("rel", "").lower().split()
        ]
        if canonical != [ORIGIN + story.href]:
            raise ValueError(f"Incorrect or missing canonical: {story.href}")
        if [n.text().strip() for n in doc.walk("h1")] != [story.title]:
            raise ValueError(f"Article headline mismatch: {story.href}")
        if story.day not in [
            article_day(n.attrs.get("datetime", "")) for n in doc.walk("time")
        ]:
            raise ValueError(f"Article date mismatch: {story.href}")
        if not any(
            "Zikao TV" in n.text() and n.has_class("meta") for n in doc.walk("p")
        ):
            raise ValueError(f"Missing Zikao TV byline: {story.href}")
        sources = [
            a for n in doc.walk("ul") if n.has_class("sources") for a in n.walk("a")
        ]
        if not sources or any(
            not a.text().strip()
            or urlsplit(a.attrs.get("href", "")).scheme not in ("https", "http")
            or not urlsplit(a.attrs.get("href", "")).netloc
            for a in sources
        ):
            raise ValueError(f"Missing or invalid source links: {story.href}")
        if story.cover:
            captions = list(doc.walk("figcaption"))
            photographer = story.credit.split(" · ", 1)[0]
            if not any(photographer in n.text() for n in captions):
                raise ValueError(f"Article photo credit mismatch: {story.href}")
    return len(stories)


class PublicationIntegrityTests(unittest.TestCase):
    def test_current_site_has_complete_article_inventory_and_metadata(self):
        self.assertGreater(validate_articles(ROOT), 0)

    def fixture(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        shutil.copytree(ROOT / "updates", root / "updates")
        shutil.copyfile(ROOT / "sitemap.xml", root / "sitemap.xml")
        story = next(s for s in read_stories(root) if s.cover)
        page = root / story.href.lstrip("/") / "index.html"
        return root, story, page

    def test_unlisted_article_fails(self):
        root, _, page = self.fixture()
        orphan = root / "updates" / "unlisted-fixture"
        orphan.mkdir()
        shutil.copyfile(page, orphan / "index.html")
        with self.assertRaisesRegex(ValueError, "Article inventory mismatch"):
            validate_articles(root)

    def test_wrong_canonical_fails(self):
        root, story, page = self.fixture()
        html = page.read_text(encoding="utf-8")
        page.write_text(html.replace(
            'rel="canonical" href="' + ORIGIN + story.href + '"',
            'rel="canonical" href="' + ORIGIN + '/"', 1
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "canonical"):
            validate_articles(root)

    def test_wrong_article_date_fails(self):
        root, story, page = self.fixture()
        html = page.read_text(encoding="utf-8")
        page.write_text(html.replace('datetime="' + story.day, 'datetime="2000-01-01', 1),
                        encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "date mismatch"):
            validate_articles(root)

    def test_missing_photo_credit_fails(self):
        root, story, page = self.fixture()
        photographer = story.credit.split(" · ", 1)[0]
        page.write_text(page.read_text(encoding="utf-8").replace(
            photographer, "Unattributed photo", 1
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "photo credit"):
            validate_articles(root)

    def test_missing_sources_section_fails(self):
        root, _, page = self.fixture()
        page.write_text(page.read_text(encoding="utf-8").replace(
            'class="sources"', 'class="no-sources"', 1
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "source links"):
            validate_articles(root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
