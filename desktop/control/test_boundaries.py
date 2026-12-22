"""Keep the visual path independent of scenarios, shells and application adapters."""
import ast
from pathlib import Path
import unittest


class ControlBoundary(unittest.TestCase):
    def test_imports_remain_generic(self):
        root = Path(__file__).parent
        allowed = {"argparse", "base64", "dataclasses", "http", "io", "json", "os", "re",
                   "socket", "sys", "threading", "time", "tkinter", "PIL", "Xlib"}
        paths = [root.parent/"__main__.py", *root.rglob("*.py")]
        for path in paths:
            if path.name.startswith("test_"):
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom):
                    self.assertLessEqual(node.level, 1, path)
                    if node.level:
                        continue
                    imports = [node.module]
                elif isinstance(node, ast.Import):
                    imports = [alias.name for alias in node.names]
                else:
                    continue
                for name in imports:
                    if name in {"signal", "termios", "contextlib"}:
                        self.assertEqual(path, root/"request_wait.py")
                        continue
                    if not name.startswith("desktop.control."):
                        self.assertIn(name.split(".")[0], allowed, (path, name))
                    if name.split(".")[0] == "Xlib":
                        self.assertEqual(path.name, "x11.py")
                    if name.split(".")[0] == "http":
                        self.assertEqual(path.name, "model.py")

    def test_short_rules_and_next_steps_are_discoverable(self):
        repo = Path(__file__).resolve().parents[2]
        for name in ("AGENTS.md", "README.md", "ARCHITECTURE.md", "TASKS.md"):
            self.assertIn("CORE.md", (repo/name).read_text(encoding="utf-8")[:1800], name)
