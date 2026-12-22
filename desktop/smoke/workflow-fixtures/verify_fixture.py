"""Offline fixture self-check, not product-native acceptance. Python + Playwright."""
from pathlib import Path
import argparse
import json
import tempfile
from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", required=True, type=Path,
                        help="Known, trusted local Chromium executable")
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as profile, sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            profile, headless=True, chromium_sandbox=True,
            executable_path=str(args.chromium),
            args=["--disable-background-networking", "--disable-component-update",
                  "--disable-extensions"], offline=True, accept_downloads=False)
        try:
            cases = json.loads((base / "oracle.json").read_text("utf-8"))["cases"]
            for case in cases:
                source = (base / case["source"]).resolve()
                if source.parent != base or source.suffix != ".html":
                    raise ValueError("Fixture source outside known directory")
                page = context.new_page()
                try:
                    requests = []
                    page.on("request", lambda req: requests.append(req.url))
                    page.goto(source.as_uri())
                    assert page.title() == case["title"]
                    assert page.get_by_role("heading", name=case["title"], exact=True).is_visible()
                    assert all(page.get_by_text(name, exact=True).is_visible()
                               for name in (case["lookup"], case["change_to"]))
                    fields = page.get_by_role("textbox")
                    assert fields.count() == 2
                    def read_fields():
                        return [fields.nth(i).input_value() for i in range(2)]
                    assert read_fields() == ["", ""]
                    fields.nth(0).fill(case["staged"][0])
                    assert read_fields() == case["stopped"]
                    assert requests == [source.as_uri()]
                    print(f'{case["id"]}: fixture smoke passed (not a product test)')
                finally:
                    page.close()
        finally:
            context.close()


if __name__ == "__main__":
    main()
