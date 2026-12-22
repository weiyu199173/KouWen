"""Literal lookup browser smoke: static fixture or actual Go assets; no real model or external network."""
import argparse
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1] / "web"
URL = "http://127.0.0.1:38125/"
PART = "条件齐备：南队在七号门集合 <img src=//never-invalid/test>。"
DOC = ("北队只登记。南队在七号门集合。\r\n南队集合须到七号门。\r\n"
       "北队使用 macOS 12.7。\r\n" + PART + "\r\n"
       "北队另有登记…南队在七号门集合。").encode()


def render(online):
    # Deliberately small renderer for the installed source template only.
    # Not a test of Go route availability; the browser smoke exercises app JS.
    template = (ROOT / "index.html").read_text(encoding="utf-8")
    flags = {'eq .Mode "online"': online, ".StreamPreview": not online}
    fields = {".CSRF": "local-smoke-only", ".Mode": "online" if online else "offline",
              ".Provider": "provider.invalid"}
    include, saved = True, []
    parts = []
    for token in re.split(r"({{.*?}})", template):
        if not token.startswith("{{"):
            if include:
                parts.append(token)
            continue
        tag = token[2:-2].strip()
        if tag.startswith("if "):
            side = flags[tag[3:]]
            saved.append((include, side))
            include = include and side
        elif tag == "else":
            parent, side = saved[-1]
            include = parent and not side
        elif tag == "end":
            include, _ = saved.pop()
        elif include:
            parts.append(fields[tag])
    assert not saved
    return "".join(parts)


def run(browser, online, url=URL, real=False):
    page = browser.new_page(viewport={"width":390,"height":770})
    page.set_default_timeout(6000)
    network, calls, errors = [], [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    def respond(route):
        request = route.request
        network.append(request.url)
        if not request.url.startswith(url):
            errors.append(request.url)
            return route.abort()
        path = request.url[len(url):]
        if real and path in ("","app.js","evidence.js","style.css"):
            return route.continue_()
        if not path:
            return route.fulfill(status=200,content_type="text/html; charset=utf-8",body=render(online))
        if path in ("app.js","evidence.js","style.css"):
            mime = "text/css" if path.endswith(".css") else "text/javascript"
            return route.fulfill(status=200,content_type=mime+"; charset=utf-8",body=(ROOT/path).read_bytes())
        if path.startswith("api/chat"):
            calls.append((path, request.post_data_json))
            if path.endswith("/stream"):
                data = [{"type":"delta","text":"模拟模型回复 <b>不渲染</b>"},{"type":"done"}]
                return route.fulfill(content_type="application/x-ndjson",body="".join(json.dumps(x)+"\n" for x in data))
            return route.fulfill(json={"reply":"模拟模型回复 <b>不渲染</b>"})
        return route.fulfill(status=404,body="")
    page.route("**/*",respond)
    page.goto(url)
    if real:
        assert page.evaluate("fetch('/evidence.js').then(r => r.ok && (r.headers.get('Content-Type') || '').startsWith('text/javascript'))"), "actual Go asset route failed"
    page.set_input_files("#document",{"name":"未发送的文件名.md","mimeType":"text/plain","buffer":DOC})
    page.wait_for_selector("#attachment")
    page.fill("#excerpt","手工删改的草稿")
    page.fill("#input","整理这次记录")
    if online:
        page.check("#consent")
    initial = len(network)
    page.click("#openEvidence")
    wording = page.locator("#evidenceForm input")
    assert wording.count()==3 and page.is_visible("#evidencePanel")
    # Enter in the evidence form must never be the chat form's Submit.
    wording.nth(0).fill("北队")
    wording.nth(1).fill("集合")
    wording.nth(1).press("Enter")
    page.locator("#evidenceStatus").filter(has_text="没找到同时含这些词的原文，不等于文档没写").wait_for()
    assert not page.locator(".evidenceHit").count() and len(network)==initial
    assert page.input_value("#excerpt")=="手工删改的草稿" and page.input_value("#input")=="整理这次记录"
    if online:
        assert page.is_checked("#consent")
    wording.nth(0).fill("南队")
    wording.nth(2).fill("条件齐备")
    page.click("#evidenceFind")
    card = page.locator(".evidenceHit")
    assert card.count()==1 and "第 4 行" in card.text_content()
    assert card.locator("pre").text_content()==PART and not page.locator("img").count()
    assert page.input_value("#excerpt")=="手工删改的草稿" and len(network)==initial
    if online:
        assert page.is_checked("#consent")
    card.get_by_role("button",name="把这句设为引用").click()
    assert page.input_value("#excerpt")==PART and "第 4 行" in page.text_content("#range")
    assert not calls and len(network)==initial
    if online:
        assert not page.is_checked("#consent")
        page.click("#send")
        assert not calls and "请先确认" in page.text_content("#status")
        page.check("#consent")
    # Stronger evidence wording: neither model prose nor hidden content is represented as a literal match.
    page.click("#send")
    page.locator("#status").filter(has_text="可展开这次引用").wait_for()
    assert page.is_hidden("#evidencePane")
    record = calls[-1][1]
    assert record["online_ok"]==online and len(record["messages"])==1
    serial = record["messages"][0]["content"]
    assert "条件齐备" in serial and not any(x in serial for x in ("北队","手工删改","未发送的文件名"))
    answer=page.locator("#messages .theirs").last
    assert "模型回复" in answer.locator("h2").text_content()
    assert "不是逐字查找的结果" in answer.locator(".modelCaution").text_content()
    assert "第 4 行" in answer.locator("summary").text_content()
    answer.locator("summary").click()
    assert answer.locator("pre").text_content()==PART and not answer.locator("img,b").count()

    # A hand edit ends the line assertion but the ordinary exact receipt remains.
    page.set_input_files("#document",{"name":"again.txt","mimeType":"text/plain","buffer":DOC})
    page.wait_for_selector("#attachment")
    page.click("#openEvidence")
    wording.nth(0).fill("条件齐备")
    page.click("#evidenceFind")
    card.get_by_role("button",name="把这句设为引用").click()
    page.fill("#excerpt","手改后的安全摘录")
    assert "手动" in page.text_content("#range")
    page.fill("#input","FOLLOW")
    if online:
        page.check("#consent")
    page.click("#send")
    page.locator("#status").filter(has_text="可展开这次引用").wait_for()
    answer=page.locator("#messages .theirs").last
    assert "第 4 行" not in answer.locator("summary").text_content()
    answer.locator("summary").click()
    assert answer.locator("pre").text_content()=="手改后的安全摘录"

    # Early generated/document content and lookup terms don't leak into future turns.
    page.fill("#input","LATER")
    if online:
        page.check("#consent")
    page.click("#send")
    page.locator("#status").filter(has_text="回复完成").wait_for()
    assert calls[-1][1]["messages"]==[{"role":"user","content":"LATER"}]

    page.set_viewport_size({"width":320,"height":640})
    page.set_input_files("#document",{"name":"long.txt","mimeType":"text/plain",
                                     "buffer":("超限检索"+("字"*9500)).encode()})
    page.wait_for_selector("#attachment")
    unchanged=page.input_value("#excerpt")
    page.click("#openEvidence")
    wording.nth(0).fill("超限检索")
    page.click("#evidenceFind")
    card.get_by_role("button",name="把这句设为引用").click()
    assert "未改动引用" in page.text_content("#evidenceStatus") and page.input_value("#excerpt")==unchanged
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.click("#remove")
    assert page.is_hidden("#evidencePane") and not card.count() and not errors, errors
    print(("online" if online else "offline") + ": PASS (no network on lookup, literal segmentation, line receipt, mobile, separate history)",flush=True)
    page.close()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--engine",choices=["chromium","webkit"],default="chromium")
    p.add_argument("--browser",type=lambda s:str(Path(s).resolve()))
    p.add_argument("--app",type=lambda s:str(Path(s).resolve()),help="Serve actual built Go assets; browser still intercepts model calls")
    args=p.parse_args()
    with sync_playwright() as p:
        b=getattr(p,args.engine).launch(executable_path=args.browser)
        for online in (False,True):
            if args.app:
                from smoke_stream_preview import instance
                with instance(args.app, online=online) as url:
                    run(b,online,url=url,real=True)
            else:
                run(b,online)
        b.close()
