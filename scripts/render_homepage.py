#!/usr/bin/env python3
"""Regenerate the static homepage feed from the canonical updates archive."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import date
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

START = "<!-- BEGIN GENERATED FEED -->"
END = "<!-- END GENERATED FEED -->"
ORIGIN = "https://zikaotv.com.ng"
STORY = re.compile(r"/updates/[a-z0-9-]+/")
COVER = re.compile(r"/updates/[a-z0-9-]+/cover\.(?:svg|webp|jpe?g|png)")
SECTIONS = {"nigeria", "world", "business", "sports", "entertainment",
            "politics", "education", "lifestyle", "transport"}
VOID = set("area base br col embed hr img input link meta param source track wbr".split())


@dataclass
class Node:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    content: list = field(default_factory=list)

    def walk(self, tag=None):
        for child in self.content:
            if isinstance(child, Node):
                if tag is None or child.tag == tag:
                    yield child
                yield from child.walk(tag)

    def text(self):
        return "".join(c.text() if isinstance(c, Node) else c for c in self.content)

    def has_class(self, name):
        return name in self.attrs.get("class", "").split()


class Parser(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.stack = [self.root]
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {key: value or "" for key, value in attrs})
        self.stack[-1].content.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1].content.append(data)


def one(nodes, label):
    found = list(nodes)
    if len(found) != 1:
        raise ValueError(f"Expected one {label}; found {len(found)}")
    return found[0]


def must(value, label):
    if not value or not value.strip():
        raise ValueError(f"Missing {label}")
    return value.strip()


def valid_date(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"Invalid date: {value}")
    date.fromisoformat(value)
    return value


@dataclass(frozen=True)
class Story:
    href: str
    title: str
    summary: str
    day: str
    date_label: str
    category: str
    section: str
    cover: str = ""
    alt: str = ""
    credit: str = ""
    width: int = 0
    height: int = 0

    def render(self, eager=False):
        css = "feed-card" if self.cover else "feed-card feed-text"
        img = ""
        if self.cover:
            img = (f'<img class="cover" src="{escape(self.cover)}" alt="{escape(self.alt)}" '
                   f'width="{self.width}" height="{self.height}"'
                   f' loading="{"eager" if eager else "lazy"}">'
                   f'<span class="photo-credit">{escape(self.credit)}</span>')
        return (f'<article class="{css}" data-date="{self.day}" data-section="{self.section}">'
                f'<a href="{escape(self.href)}">{img}<div class="headline-copy">'
                f'<span class="kicker">{escape(self.category)}</span>'
                f'<h2>{escape(self.title)}</h2><p>{escape(self.summary)}</p>'
                f'<div class="meta"><time datetime="{self.day}">{escape(self.date_label)}</time>'
                f'</div></div></a></article>')


def read_stories(root: Path):
    """Read archive entries, cross-check crawlable URLs and local cover metadata."""
    page = Parser((root / "updates/index.html").read_text(encoding="utf-8")).root
    section = one((n for n in page.walk("section") if n.attrs.get("id") == "routine-stories"),
                  "#routine-stories")
    entries = [n for n in section.walk("article") if n.has_class("entry")]
    if not entries:
        raise ValueError("Archive contains no published entries")
    links = set()
    stories = []
    for entry in entries:
        heading = one(entry.walk("h2"), "entry heading")
        a = one(heading.walk("a"), "entry link")
        href = must(a.attrs.get("href"), "story href")
        if not STORY.fullmatch(href):
            raise ValueError(f"Unexpected story href: {href}")
        if href in links:
            raise ValueError(f"Duplicate archive entry: {href}")
        links.add(href)
        title = must(a.text(), f"title for {href}")
        summary = must(one(entry.walk("p"), "entry summary").text(), f"summary for {href}")
        t = one(entry.walk("time"), "entry date")
        day = valid_date(t.attrs.get("datetime", ""))
        date_label = must(t.text(), f"date text for {href}")
        category = entry.attrs.get("data-category") or "Nigeria"
        kind = category.split("·", 1)[0].strip().lower()
        section_name = kind if kind in SECTIONS else "nigeria"
        story_file = root / href.lstrip("/") / "index.html"
        if not story_file.is_file():
            raise ValueError(f"Missing story page: {href}")
        cover = entry.attrs.get("data-cover", "")
        alt = entry.attrs.get("data-cover-alt", "")
        credit = entry.attrs.get("data-cover-credit", "")
        width = height = 0
        if cover:
            if not COVER.fullmatch(cover) or cover.rsplit("/", 1)[0] + "/" != href:
                raise ValueError(f"Invalid cover path: {cover}")
            if not (root / cover.lstrip("/")).is_file():
                raise ValueError(f"Missing cover file: {cover}")
            alt = must(alt, f"cover alt for {href}")
            credit = must(credit, f"cover credit for {href}")
            article = Parser(story_file.read_text(encoding="utf-8")).root
            img = one((n for n in article.walk("img") if n.attrs.get("src") == cover),
                      f"story cover image {cover}")
            if img.attrs.get("alt") != alt:
                raise ValueError(f"Archive and story cover alt differ: {href}")
            width, height = int(img.attrs.get("width", "0")), int(img.attrs.get("height", "0"))
            if min(width, height) <= 0:
                raise ValueError(f"Invalid cover dimensions: {href}")
        elif alt or credit:
            raise ValueError(f"Orphaned cover metadata: {href}")
        stories.append(Story(href, title, summary, day, date_label, category, section_name,
                             cover, alt, credit, width, height))
    # Do not silently omit or insert a story when archive and sitemap disagree.
    sitemap = ET.parse(root / "sitemap.xml")
    locations = [n.text or "" for n in sitemap.findall(".//{*}loc")]
    sitemap_links = [url[len(ORIGIN):] for url in locations if url.startswith(ORIGIN)
                     and STORY.fullmatch(url[len(ORIGIN):])]
    if set(sitemap_links) != links or len(sitemap_links) != len(links):
        raise ValueError("Archive and sitemap update URLs disagree (or are duplicated)")
    return stories


def generate(root: Path, source: str):
    """Replace only marked feed content; preserve every legacy card verbatim."""
    if source.count(START) != 1 or source.count(END) != 1:
        raise ValueError("Expected exactly one begin and end feed marker")
    before, rest = source.split(START, 1)
    region, after = rest.split(END, 1)
    if not before.rstrip().endswith('<div class="headlines unified-feed" id="headlines">'):
        raise ValueError("Feed marker is not inside #headlines")
    if not after.lstrip().startswith("</div>"):
        raise ValueError("End marker is not at the end of #headlines")
    # Existing cards contain no nested articles. Fail if unexpected non-card markup
    # appears in the generated block rather than discarding it.
    cards = re.findall(r"<article\b[^>]*>.*?</article>", region, flags=re.S)
    if re.sub(r"<article\b[^>]*>.*?</article>", "", region, flags=re.S).strip():
        raise ValueError("Unexpected markup in generated feed")
    legacy = []
    seen = set()
    for markup in cards:
        node = one(Parser(markup).root.walk("article"), "feed card")
        if not node.has_class("feed-card"):
            raise ValueError("Unexpected article in marked feed")
        href = one(node.walk("a"), "feed link").attrs.get("href", "")
        if href in seen:
            raise ValueError(f"Duplicate homepage card: {href}")
        seen.add(href)
        if STORY.fullmatch(href):
            continue  # Rebuilt from the one source of truth.
        if not href.startswith("/archive/#/story/"):
            raise ValueError(f"Unknown legacy link: {href}")
        legacy.append((valid_date(node.attrs.get("data-date", "")), markup))
    stories = sorted(read_stories(root), key=lambda item: item.day, reverse=True)
    # Stable date sorting preserves publication order for stories sharing a date.
    combined = [(item.day, item.render(eager=i < 2)) for i, item in enumerate(stories)]
    combined.extend(legacy)
    combined.sort(key=lambda item: item[0], reverse=True)
    generated = before + START + "\n" + "\n".join(markup for _, markup in combined) + "\n" + END + after
    return generated, len(stories), len(legacy)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--check", action="store_true", help="Fail instead of writing if homepage is stale")
    args = ap.parse_args()
    homepage = args.root / "index.html"
    try:
        original = homepage.read_text(encoding="utf-8")
        output, count, legacy = generate(args.root, original)
        if args.check:
            if original != output:
                print("Homepage feed is stale. Run scripts/render_homepage.py before publishing.", file=sys.stderr)
                return 1
        elif original != output:
            # Complete validation before replacing the homepage.
            temporary = homepage.with_suffix(".html.tmp")
            temporary.write_text(output, encoding="utf-8")
            temporary.replace(homepage)
        print(f"Homepage feed: {count} direct update links, {legacy} legacy cards; "
              f"{'checked' if args.check else 'generated'} successfully.")
        return 0
    except (ValueError, OSError, ET.ParseError) as exc:
        print(f"Homepage generation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
