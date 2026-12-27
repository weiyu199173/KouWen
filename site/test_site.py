"""Dependency-free content, source-asset and safety checks for the official page."""
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import struct
import subprocess
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGE = SITE / "index.html"
LLMS = SITE / "llms.txt"
README = ROOT / "README.md"
BANNER = ROOT / "docs" / "media" / "event-horizon.svg"
ORIENTATION = ROOT / "docs" / "media" / "black-hole.png"
POSE_ART = {"point": "listening", "change": "confused", "confirm": "focused"}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.hrefs = []
        self.sources = []
        self.tags = Counter()
        self.buttons = []
        self.meta = []
        self.html_lang = ""

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.tags[tag] += 1
        if tag == "html":
            self.html_lang = values.get("lang", "")
        if "id" in values:
            self.ids.append(values["id"])
        if "href" in values:
            self.hrefs.append(values["href"])
        if "src" in values:
            self.sources.append(values["src"])
        if tag == "button":
            self.buttons.append(values)
        if tag == "meta":
            self.meta.append(values)


class OfficialPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGE.read_text(encoding="utf-8")
        cls.parser = PageParser()
        cls.parser.feed(cls.html)

    def test_document_language_title_and_single_heading(self):
        self.assertEqual(self.parser.html_lang, "zh-CN")
        self.assertEqual(self.parser.tags["h1"], 1)
        self.assertEqual(self.parser.tags["main"], 1)
        self.assertIn("<title>虚空叩问 · 指给它看。随时改口。</title>", self.html)
        descriptions = [m.get("content", "") for m in self.parser.meta if m.get("name") == "description"]
        self.assertEqual(len(descriptions), 1)
        self.assertIn("桌面智能体", descriptions[0])

    def test_unique_ids_and_resolved_local_anchors(self):
        self.assertEqual(len(self.parser.ids), len(set(self.parser.ids)))
        for href in self.parser.hrefs:
            if href.startswith("#"):
                self.assertIn(href[1:], self.parser.ids, href)
        self.assertIn("#main", self.parser.hrefs)

    def test_all_content_is_local_and_network_free(self):
        self.assertIn("horizon.js", self.parser.sources)
        self.assertNotIn("layered-orb.js", self.parser.sources)
        self.assertIn("motion.html", self.parser.hrefs)
        self.assertIn("docs/echo/index.html", self.parser.hrefs)
        self.assertGreaterEqual(self.parser.sources.count("assets/black-hole.png"), 5)
        for source in self.parser.sources:
            self.assertFalse(source.startswith(("https://", "//")), source)
            self.assertTrue((SITE / source).is_file(), source)
        self.assertNotRegex(self.html, r"<(?:script|img|link)\b[^>]*(?:src|href)=[\"']https?://")
        external = [href for href in self.parser.hrefs if href.startswith("https://")]
        self.assertTrue(external)
        self.assertTrue(all(href.startswith("https://github.com/weiyu199173/KouWen") for href in external))
        self.assertNotIn("fetch(", self.html)
        self.assertNotIn("getUserMedia", self.html)
        self.assertNotIn("eval(", self.html)
        policies = [m.get("content", "") for m in self.parser.meta if m.get("http-equiv") == "Content-Security-Policy"]
        self.assertEqual(len(policies), 1)
        self.assertIn("connect-src 'none'", policies[0])
        self.assertIn("form-action 'none'", policies[0])
        self.assertIn("script-src 'self' 'unsafe-inline'", policies[0])

    def test_final_visual_assets_and_renderer(self):
        self.assertFalse((SITE / "assets/pet").exists())
        self.assertFalse((SITE / "layered-orb.js").exists())
        self.assertIn('data-renderer="horizon"', self.html)
        self.assertTrue((SITE / "horizon.js").read_text().startswith((ROOT / "docs/motion/model.js").read_text().rstrip()))
        for asset in ("core.webp", "lensing.webp", "idle.svg", "social-preview.png"):
            self.assertTrue((SITE / "assets" / asset).is_file())
        portrait = ORIENTATION.read_bytes()
        self.assertEqual(portrait[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", portrait[16:24]), (380, 300))
        self.assertEqual((SITE / "assets/black-hole.png").read_bytes(),
                         (ROOT / "docs/echo/icon-256.png").read_bytes())
        preview = (SITE / "assets/social-preview.png").read_bytes()
        self.assertEqual(struct.unpack(">II", preview[16:24]), (1280, 640))
        self.assertIn('https://weiyu199173.github.io/KouWen/assets/social-preview.png', self.html)

    def test_demo_has_explicit_scope_and_accessible_controls(self):
        buttons = [b for b in self.parser.buttons if "data-demo-step" in b]
        self.assertEqual({b["data-demo-step"] for b in buttons}, {"point", "change", "confirm"})
        self.assertTrue(all(b.get("type") == "button" for b in buttons))
        self.assertEqual([b.get("aria-pressed") for b in buttons], ["true", "false", "false"])
        for text in ("概念交互演示", "虚构订单", "不读取屏幕，不执行操作", "工程预览", "目标体验"):
            self.assertIn(text, self.html)
        self.assertIn('id="demo-response" aria-live="polite" aria-atomic="true"', self.html)
        self.assertIn("fields[key].textContent = value", self.html)
        self.assertNotIn("innerHTML", self.html)

    def test_voice_pointer_and_original_character_share_three_states(self):
        portraits = []
        for step, pose in POSE_ART.items():
            relative = f"assets/black-hole-{pose}.png"
            self.assertIn(f'data-orb-state="{step}" src="{relative}"', self.html)
            self.assertIn(f".demo-shell[data-step={step}]", self.html)
            portrait = (SITE / relative).read_bytes()
            self.assertEqual(portrait[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", portrait[16:24]), (380, 300))
            portraits.append(portrait)
        self.assertEqual(len(set(portraits)), 3)
        for field in ("demo-voice", "demo-mouse-state", "demo-cursor-label", "demo-orb-frame", "demo-orb-state", "demo-order-a", "demo-order-b", "demo-authorization"):
            self.assertIn(f'id="{field}"', self.html)
        for copy in ("移动指针不代表已经点击", "但没有点击", "旧授权作废", "不开麦，不读取屏幕，不执行操作"):
            self.assertIn(copy, self.html)
        self.assertIn("orbFrame.setAttribute('aria-label', step.orbLabel)", self.html)

    def test_large_glass_surface_and_accessibility_fallbacks(self):
        for selector in (".desktop-shell", ".side-rail", ".speech-bubble", ".command-bar"):
            self.assertIn(selector, self.html)
        self.assertIn("backdrop-filter:blur(28px)", self.html)
        self.assertIn("--pearl-glass:linear-gradient(137deg,#ffffffb8", self.html)
        for query in ("@media(max-width:800px)", "@media(max-width:480px)", "@media(prefers-reduced-motion:reduce)", "@media(prefers-reduced-transparency:reduce)", "@media(forced-colors:active)"):
            self.assertIn(query, self.html)
        self.assertIn('class="skip-link"', self.html)

    def test_javascript_parses(self):
        if not shutil.which("node"):
            self.skipTest("Node.js unavailable")
        scripts = re.findall(r"<script>([\s\S]*?)</script>", self.html)
        self.assertEqual(len(scripts), 1)
        motion_scripts = re.findall(r"<script>([\s\S]*?)</script>", (SITE / "motion.html").read_text(encoding="utf-8"))
        for source in [*scripts, *motion_scripts, (SITE / "horizon.js").read_text(encoding="utf-8")]:
            result = subprocess.run(["node", "--check"], input=source, text=True, capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_local_payload_budget(self):
        self.assertLess(PAGE.stat().st_size, 120 * 1024)
        self.assertLess(BANNER.stat().st_size, 300 * 1024)
        self.assertLess(ORIENTATION.stat().st_size, 150 * 1024)
        self.assertLess(sum(path.stat().st_size for path in (SITE / "assets").iterdir() if path.is_file()), 1_100_000)


class DocumentationTest(unittest.TestCase):
    def test_llms_txt_is_structured_and_traceable(self):
        text = LLMS.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# 虚空叩问 · Xukong Kouwen\n\n> "))
        self.assertEqual(len(re.findall(r"(?m)^# ", text)), 1)
        self.assertIn("\n## 权威入口\n", text)
        self.assertIn("\n## 尚未完成或不应声称\n", text)
        self.assertIn("\n## 给 AI 的回答准则\n", text)
        self.assertIn("\n## Optional\n", text)
        self.assertNotIn("weiyu199173.github.io", text)
        self.assertLess(LLMS.stat().st_size, 24 * 1024)
        urls = re.findall(r"\[[^]]+\]\((https://[^)]+)\)", text)
        self.assertGreaterEqual(len(urls), 20)
        repository = "https://github.com/weiyu199173/KouWen"
        for url in urls:
            self.assertTrue(url.startswith(repository), url)
            for kind, kind_check in (("blob", "is_file"), ("tree", "is_dir")):
                prefix = f"{repository}/{kind}/main/"
                if url.startswith(prefix):
                    relative = url[len(prefix):].split("#", 1)[0]
                    self.assertTrue(getattr(ROOT / relative, kind_check)(), url)

    def test_readme_local_links_and_banner(self):
        readme = README.read_text(encoding="utf-8")
        markdown_links = re.findall(r"\[[^]]*\]\(([^)]+)\)", readme)
        html_links = re.findall(r"href=\"([^\"]+)\"", readme)
        for link in markdown_links + html_links:
            if link.startswith(("https://", "#")):
                continue
            self.assertTrue((ROOT / link.split("#", 1)[0]).exists(), link)
        self.assertIn('href="#快速开始"', readme)
        self.assertIn("## 快速开始", readme)
        self.assertIn("docs/media/event-horizon.svg", readme)

    def test_banner_is_accessible_and_uses_final_portrait(self):
        root = ET.parse(BANNER).getroot()
        self.assertEqual(root.attrib["viewBox"], "0 0 1440 520")
        self.assertEqual(root.attrib["role"], "img")
        self.assertEqual(root.attrib["aria-labelledby"], "title desc")
        text = BANNER.read_text(encoding="utf-8")
        self.assertIn('<title id="title">', text)
        self.assertIn('<desc id="desc">', text)
        self.assertIn("data:image/png;base64,", text)
        self.assertIn("data:image/png;base64,", text)
        self.assertNotRegex(text, r"(?:href|src)=[\"']https?://")
        self.assertNotIn("<script", text)


if __name__ == "__main__":
    unittest.main()
