"""Run the exact native injected javascript in Chromium (no mock desktop execution)."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
from desktop.native.macos_overlay import SCRIPT, validated_layout, hits

WEB = Path(__file__).resolve().parents[1] / "pet" / "web"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(WEB)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_BIN"))
            tab = browser.new_page(viewport={"width":376,"height":494})
            err=[]
            tab.on("pageerror", lambda e: err.append(e))
            tab.route("**/bridge.js", lambda req: req.fulfill(content_type="text/javascript", body=""))
            tab.goto(f"http://127.0.0.1:{server.server_port}/")
            tab.evaluate("""() => {
              window.layouts=[];
              window.webkit={messageHandlers:{xukongOverlayLayout:{postMessage:s=>window.layouts.push(s)}}};
            }""")
            tab.evaluate(SCRIPT)
            tab.wait_for_function("window.layouts.length===1")
            w,h,areas=validated_layout(tab.evaluate("window.layouts.at(-1)"))
            assert (w,h,len(areas))==(376,494,1)
            assert not hits(20,20,areas) and hits(315,430,areas)
            tab.locator("#summon").click()
            tab.wait_for_function("JSON.parse(window.layouts.at(-1)).areas.length===4")
            assert tab.locator("#panel").is_hidden()
            tab.locator("#pet-keyboard").click()
            tab.wait_for_function("JSON.parse(window.layouts.at(-1)).areas.length===5")
            assert tab.locator("#panel").get_attribute("data-pet-view")=="keyboard"
            tab.evaluate("""() => XukongPet.render({phase:'acting',taskId:'one',x:30,y:40})""")
            assert tab.locator("#agent-pointer").is_hidden()
            tab.evaluate("""() => __xukongMacPointer({taskId:'wrong',x:31,y:41})""")
            assert tab.locator("#agent-pointer").is_hidden()
            tab.evaluate("""() => __xukongMacPointer({taskId:'one',x:32,y:42})""")
            pbox=tab.locator("#agent-pointer").bounding_box()
            assert pbox and (pbox["x"],pbox["y"])==(32,42)
            assert tab.locator("#agent-pointer").evaluate("(n)=>getComputedStyle(n).pointerEvents")== "none"
            tab.evaluate("""() => XukongPet.render({phase:'stopping',taskId:'one'})""")
            assert tab.locator("#agent-pointer").is_hidden()
            count=tab.evaluate("window.layouts.length")
            tab.evaluate("""() => dispatchEvent(new Event('xukong-overlay-reflow'))""")
            tab.wait_for_function("(count)=>window.layouts.length>count",arg=count)
            assert not err,err
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    print("PASS actual Chromium: areas/passthrough/focus surface, mixed-state pointer rejection and reflow")

