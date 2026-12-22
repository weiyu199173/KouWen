"""Exercise the approved visual presentation via the production Host.
Run in a test profile with Playwright and a sandboxed Chromium binary.
This does not exercise a microphone, external model, or OS desktop.
"""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect

from desktop.assistant import Assistant
from desktop.host import ASSETS, Host, make_server


def verify():
    invocations = []
    def never_execute(*args, **kwargs):
        invocations.append((args, kwargs))
        raise AssertionError("This test denies; desktop execution is not expected")
    with TemporaryDirectory() as home, make_server(
        Host(Assistant(Path(home) / "visual.sqlite3"), executor=never_execute)
    ) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            for path, (_, mime) in ASSETS.items():
                with urlopen(server.origin + path, timeout=5) as response:
                    assert response.status == 200 and response.headers.get_content_type() == mime
            for path in ("/orb-source-private.png", "/does-not-exist.webp"):
                try:
                    urlopen(server.origin + path, timeout=5)
                except HTTPError as err:
                    assert err.code == 404
                else:
                    raise AssertionError(path)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"), chromium_sandbox=True,
                    args=["--enable-unsafe-swiftshader", "--use-gl=angle", "--use-angle=swiftshader"])
                page = browser.new_page(viewport={"width": 920, "height": 710})
                failures = []
                page.on("pageerror", lambda error: failures.append(str(error)))
                epoch = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
                page.clock.install(time=epoch)
                page.goto(server.origin + "/#" + server.token)
                orb = page.locator("#summon")
                expect(orb).to_have_attribute("data-reference-pose", "calm")
                assert page.locator("#rehearsal-action-select").count() == 0
                # Use UTC datetimes: numeric pause_at values are Unix seconds,
                # not Date.now() milliseconds. Freeze before the real click.
                page.clock.pause_at(epoch + timedelta(seconds=60))
                try:
                    point = orb.evaluate("""e => {
                        const r=e.getBoundingClientRect(), x=r.x+r.width/2,y=r.y+r.height/2;
                        return e.contains(document.elementFromPoint(x,y)) ? [x,y] : null;
                    }""")
                    assert point, "Float button is not hit-testable"
                    # A 60s seek may put the avatar into its idle sleep pose.
                    # Approach with the real mouse, allowing a low-power frame
                    # to refresh in virtual time before measuring the click.
                    page.mouse.move(*point)
                    page.clock.run_for(320)
                    assert orb.get_attribute("data-visual-pose") in ("calm", "close", "shy")
                    page.mouse.click(*point)  # bypass actionability waits on frozen animation
                    expect(page.locator("#panel")).to_be_visible()
                    page.clock.run_for(32)
                    assert orb.get_attribute("data-eye-track") == "jumpStart"
                    page.clock.run_for(658)
                    assert orb.get_attribute("data-eye-track") == "jumpLand"
                    page.clock.run_for(510)
                    assert orb.get_attribute("data-eye-track") not in ("jumpStart", "jumpLand")
                finally:
                    page.clock.resume()
                page.locator("#appearance-open").click()
                expect(page.locator("#appearance-settings")).to_be_visible()
                assert "blur" in page.locator("#panel").evaluate(
                    "e=>getComputedStyle(e).backdropFilter")
                page.locator("#appearance-done").click()
                page.locator("#message").fill("计算 37+24")
                page.locator("#send").click()
                expect(page.locator("#deny")).to_be_enabled()
                assert not invocations
                page.locator("#deny").click()
                expect(page.locator("#approval")).to_be_hidden()
                assert not invocations and not failures, (invocations, failures)
                page.set_viewport_size({"width": 240, "height": 160})
                page.emulate_media(forced_colors="active", reduced_motion="reduce")
                expect(page.locator("#stop")).to_be_visible()
                assert page.locator("#panel").evaluate("e=>getComputedStyle(e).backdropFilter") == "none"
                browser.close()
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    verify()
    print("PASS approved presentation, production Host, real deny, asset allowlist, compact/high-contrast controls")
