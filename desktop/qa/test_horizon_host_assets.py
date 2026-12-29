"""Actual loopback production Host static asset contract, no devices or services."""
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from urllib.request import urlopen
from urllib.error import HTTPError

from desktop.assistant import Assistant
from desktop.host import Host, make_server


class LinkedAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.renderer = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "body":
            self.renderer = a.get("data-renderer")
        if tag == "script" and a.get("src"):
            self.links.append(a["src"])
        if tag == "link" and a.get("rel") == "stylesheet":
            self.links.append(a["href"])


class HorizonHostAssets(TestCase):
    def test_real_production_host_serves_exact_final_visual_and_all_links(self):
        web = Path(__file__).resolve().parents[1] / "pet" / "web"
        with TemporaryDirectory() as temp, make_server(Host(Assistant(Path(temp) / "assistant.sqlite3"))) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urlopen(server.origin + "/", timeout=3) as response:
                    self.assertEqual(response.status, 200)
                    html = response.read().decode("utf-8")
                parsed = LinkedAssets()
                parsed.feed(html)
                self.assertEqual(parsed.renderer, "horizon")
                self.assertIn("horizon.js", parsed.links)
                # Dynamic import is as essential as the static renderer.
                for link in parsed.links + ["orb-motion-contract.mjs"]:
                    with self.subTest(asset=link), urlopen(server.origin + "/" + link, timeout=3) as response:
                        self.assertEqual(response.status, 200)
                        self.assertEqual(response.read(), (web / link).read_bytes())
                for retired in ("black-hole.js", "layered-orb.js", "three-orb-preview.mjs", "face-0.webp", "disk-0.webp", "wave-10.webp"):
                    with self.subTest(retired=retired), self.assertRaises(HTTPError) as failure:
                        urlopen(server.origin + "/" + retired, timeout=3)
                    self.assertEqual(failure.exception.code, 404)
            finally:
                server.shutdown()
                thread.join(timeout=3)
