"""Check the initial response and every published article/cover over local HTTP."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from threading import Thread
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from render_homepage import Parser, STORY, read_stories  # noqa: E402


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"

    def get(path, mime):
        with urlopen(origin + path, timeout=10) as response:
            assert response.status == 200, path
            assert response.headers.get("Content-Type", "").startswith(mime), path
            return response.read()

    try:
        html = get("/", "text/html").decode("utf-8")
        doc = Parser(html).root
        feed = next(n for n in doc.walk("div") if n.attrs.get("id") == "headlines")
        urls = [next(a.walk("a")).attrs["href"] for a in feed.walk("article")]
        stories = sorted(read_stories(ROOT), key=lambda s: s.day, reverse=True)
        assert [u for u in urls if STORY.fullmatch(u)] == [s.href for s in stories]
        images = 0
        for story in stories:
            assert get(story.href, "text/html") == (ROOT / story.href.lstrip("/") / "index.html").read_bytes()
            if story.cover:
                assert get(story.cover, "image/") == (ROOT / story.cover.lstrip("/")).read_bytes()
                images += 1
        print(f"PASS raw HTTP: {len(stories)} direct stories and {images} cover URLs returned 200 without JavaScript; bytes match local source")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
