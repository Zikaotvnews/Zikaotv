"""Optional real-browser check of the local static site (no live writes)."""
from collections import Counter
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import sys
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from render_homepage import Parser, STORY, read_stories  # noqa: E402


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    stories = sorted(read_stories(ROOT), key=lambda s: s.day, reverse=True)
    parsed = Parser((ROOT / "index.html").read_text(encoding="utf-8")).root
    container = next(n for n in parsed.walk("div") if n.attrs.get("id") == "headlines")
    cards = list(container.walk("article"))
    counts = Counter(n.attrs["data-section"] for n in cards)
    nav = next(n for n in parsed.walk("nav") if n.attrs.get("aria-label") == "News sections")
    category_links = [n.attrs["href"] for n in nav.walk("a")]
    settings = {"headless": True, "args": ["--no-sandbox"]}
    if os.getenv("CHROMIUM_PATH"):
        settings["executable_path"] = os.environ["CHROMIUM_PATH"]
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(**settings)
            for name, viewport in [("desktop", {"width": 1280, "height": 900}),
                                   ("mobile", {"width": 390, "height": 844})]:
                context = browser.new_context(viewport=viewport, java_script_enabled=True)
                page = context.new_page()
                archive_requests = []
                errors = []
                page.on("request", lambda req: archive_requests.append(req.url)
                        if urlsplit(req.url).path == "/updates/" else None)
                page.on("pageerror", lambda error: errors.append(str(error)))
                # The news cards must not depend on fetching the archive.
                page.route("**/updates/", lambda route: route.abort())
                for link in category_links:
                    response = page.goto(url + link, wait_until="domcontentloaded")
                    assert response and response.status == 200, link
                    requested = link.split("section=")[-1] if "section=" in link else ""
                    expected = counts[requested] if requested else len(cards)
                    assert page.locator("#headlines .feed-card:visible").count() == expected, (name, link)
                    assert page.locator("nav[aria-label='News sections'] a[aria-current=true]").get_attribute("href") == link
                    assert page.locator("#feed-empty").is_visible() == (expected == 0)
                    if requested:
                        assert all(section == requested for section in page.locator(
                            "#headlines .feed-card:visible").evaluate_all("cards => cards.map(c => c.dataset.section)"))
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, link, "overflow")
                page.goto(url + "/?section=not-a-category")
                assert page.locator("#headlines .feed-card:visible").count() == len(cards)
                page.goto(url + "/")
                assert page.locator("#headlines .feed-card:visible").count() == len(cards)
                assert page.locator("#headlines .feed-card").first.locator("a").get_attribute("href") == stories[0].href
                first_img = page.locator("#headlines .feed-card img").first
                first_img.wait_for(state="visible")
                page.wait_for_function("document.querySelector('#headlines .feed-card img').naturalWidth > 0")
                assert page.locator("#headlines .feed-card").first.locator(".photo-credit").inner_text() == stories[0].credit
                assert not archive_requests, archive_requests
                assert not errors, errors
                with page.expect_navigation() as navigation:
                    page.locator("#headlines .feed-card").first.locator("a").click()
                assert navigation.value.status == 200
                assert urlsplit(page.url).path == stories[0].href
                print(f"PASS {name}: {len(category_links)} category links, invalid category fallback, "
                      "newest card, image/credit, no page overflow, no archive request, story navigation")
                context.close()

            context = browser.new_context(viewport={"width": 390, "height": 844},
                                          java_script_enabled=False)
            page = context.new_page()
            response = page.goto(url + "/", wait_until="domcontentloaded")
            assert response and response.status == 200
            hrefs = page.locator("#headlines .feed-card:visible a").evaluate_all("links => links.map(a => a.getAttribute('href'))")
            direct = [href for href in hrefs if STORY.fullmatch(href)]
            assert direct == [s.href for s in stories]
            assert len(hrefs) == len(cards)
            with page.expect_navigation() as nav:
                page.locator("#headlines .feed-card").first.locator("a").click()
            assert nav.value.status == 200
            print(f"PASS JavaScript disabled: {len(direct)} direct updates and {len(hrefs)-len(direct)} legacy cards visible; story opens")
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
