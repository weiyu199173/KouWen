"""Presentation contract test. A fake bridge records intent, never executes desktop actions."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import os
from playwright.sync_api import sync_playwright

WEB = Path(__file__).resolve().parents[1] / "web"

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def verify(p, width, height, bridge):
    p.set_viewport_size({"width": width, "height": height})
    p.route("**/bridge.js", lambda req: req.fulfill(content_type="text/javascript", body=(
        "window.testCommands=[];window.addEventListener('xukong-command',e=>{e.preventDefault();window.testCommands.push(e.detail);});"
        if bridge else "")))
    p.goto(URL)
    p.wait_for_function("!!window.XukongPet")
    assert p.locator("#panel").is_hidden()
    p.get_by_role("button", name="虚空叩问：待命，打开对话").click()
    p.get_by_label("给虚空叩问的指令").fill("明天提醒我练琴")
    p.get_by_role("button",name="发送指令").click()
    if not bridge:
        assert "未执行" in p.locator("#notice").text_content()
        assert p.locator("#message").input_value() == "明天提醒我练琴"
        assert p.locator("#phase-name").text_content() == "待命"
        return
    def render(**kwargs):
        return p.evaluate("s=>window.XukongPet.render(s)", kwargs)
    def last():
        return p.evaluate("window.testCommands.at(-1)")
    assert last() == {"kind":"text","text":"明天提醒我练琴"}
    p.get_by_role("button",name="语音",exact=True).click()
    assert last() == {"kind":"voice"}
    # With no known capture revision the click asks the host for its microphone
    # configuration; it must not look inert and must not claim a capture.
    assert "正在查看本机语音配置" in p.locator("#notice").text_content()
    assert p.locator("#phase-name").text_content() == "待命"
    # A known revision binds the request to exactly that revision.
    render(voice={"available":True,"active":False,"stage":"off","captureRevision":7,
                  "hint":"麦克风已关闭。"})
    p.get_by_role("button",name="开启本机语音").click()
    assert last() == {"kind":"voice_capture","enabled":True,"captureRevision":7}
    assert "已申请打开本机麦克风" in p.locator("#notice").text_content()
    for state in ["listening","thinking","awaiting_approval"]:
        assert render(phase=state,taskId="T1",detail="打开计算器")
    assert p.get_by_role("button",name="允许本次操作").is_visible()
    p.get_by_role("button",name="允许本次操作").click()
    assert last() == {"kind":"approve","taskId":"T1"}
    assert p.locator("#approve").is_disabled()
    render(phase="awaiting_approval", taskId="T1", detail="打开计算器")
    assert p.locator("#approve").is_disabled()
    render(phase="awaiting_approval", taskId="T2", detail="新任务")
    p.get_by_role("button",name="不允许").click()
    assert last() == {"kind":"deny","taskId":"T2"}
    render(phase="acting", taskId="T1", x=50,y=36,detail="执行器返回目标位置")
    assert p.locator("#agent-pointer").is_visible()
    box=p.locator("#agent-pointer").bounding_box()
    assert box["x"] == 50 and box["y"] == 36
    assert p.locator("#agent-pointer").evaluate("(e)=>getComputedStyle(e).pointerEvents")=="none"
    for s in [{"x":-1,"y":10},{"x":5},{"x":width,"y":10},{}]:
        render(phase="acting",taskId="T1",**s)
        assert p.locator("#agent-pointer").is_hidden()
    p.keyboard.press("Escape")
    assert last() == {"kind":"stop","taskId":"T1"}
    assert p.locator("#phase-name").text_content()=="执行中"
    render(phase="stopping", taskId="T1")
    assert p.locator("#phase-name").text_content()=="停止中，等待回执"
    render(reminder={"id":14,"text":"检查结果","at":1700000000})
    assert p.locator("#reminder").is_visible()
    assert p.locator("#phase-name").text_content()=="停止中，等待回执"
    p.get_by_role("button",name="关闭提醒").click()
    assert last()=={"kind":"ack_reminder","reminderId":14,"displayedAt":1700000000}
    assert p.locator("#reminder").is_visible()
    render(reminder=None)
    assert p.locator("#reminder").is_hidden()
    for phase in ["paused","done","error"]:
        context = {"receiptCurrent":True,"receipt":{"taskId":"T1","status":"stopped","stopConfirmed":True}} if phase=="paused" else {}
        render(phase=phase, detail="<script>literal</script>", **context)
        assert p.locator("#detail").text_content()=="<script>literal</script>"
        assert p.locator("#agent-pointer").is_hidden()
    assert render(phase="__proto__") is False
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    render(phase="idle")
    p.get_by_role("button",name="收起对话",exact=True).click()
    assert p.get_by_role("button",name="虚空叩问：待命，打开对话").is_visible()
    if os.getenv("PET_SCREENSHOTS"):
        # Gray pattern is only a test desktop backdrop; never distributed in the app.
        p.evaluate("document.body.style.background='#282b42'")
        p.screenshot(path=os.path.join(os.environ["PET_SCREENSHOTS"],"pet-idle-"+str(width)+".png"))
        p.get_by_role("button",name="虚空叩问：待命，打开对话").click()
        render(phase="awaiting_approval",taskId="preview",detail="允许虚空叩问在计算器内完成这次运算？")
        p.screenshot(path=os.path.join(os.environ["PET_SCREENSHOTS"],"pet-approval-"+str(width)+".png"))

if __name__=="__main__":
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(WEB)))
    URL=f"http://127.0.0.1:{server.server_port}/"
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with sync_playwright() as driver:
            browser=driver.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
            for width,height,bridge in [(320,568,True),(1280,800,True),(320,240,True),(320,568,False)]:
                p=browser.new_page()
                errors=[]
                p.on("pageerror",lambda exc:errors.append(str(exc)))
                verify(p,width,height,bridge)
                assert errors==[],errors
                p.close()
                print(f"PASS {width}x{height} bridge={bridge}")
            browser.close()
    finally:
        server.shutdown();server.server_close();thread.join()



