"""Real offline Go service and browser; synthetic loopback model only, no weights."""
import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

from smoke_documents import run_app


CAP_DRAFT = "请一次讲完所有章节"
CAP_DOCUMENT = "请整理整份附录"
PARTIAL = "合成的未完成内容"
EARLIER_REPLY = "导读已完成。"
FAILED_STATUS = "本次回复达到生成上限，未加入对话；请拆分问题"
DEMO_ENGINE = """
import json, sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer

def arg(name):
    return sys.argv[sys.argv.index(name) + 1]

key = Path(arg("--api-key-file")).read_text().strip()

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        code = 200 if self.path == "/health" or (self.authorized() and self.path == "/v1/models") else 401
        self.send_response(code)
        self.end_headers()

    def authorized(self):
        return self.headers.get("Authorization") == "Bearer " + key

    def do_POST(self):
        if self.path != "/v1/chat/completions" or not self.authorized():
            self.send_error(401)
            return
        packet = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if packet["stream"] or packet["max_tokens"] != 512:
            self.send_error(400)
            return
        question = packet["messages"][-1]["content"]
        finish, reply = "stop", "本段已完成。"
        if question == "请给我导读":
            reply = "导读已完成。"
        if question.endswith(("请一次讲完所有章节", "请整理整份附录")):
            finish, reply = "length", "合成的未完成内容"
        data = json.dumps({"choices":[{"index":0,"finish_reason":finish,
                                      "message":{"role":"assistant","content":reply}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

HTTPServer(("127.0.0.1", int(arg("--port"))), Handler).serve_forever()
"""


def exercise(browser, app):
    with run_app(app, False, engine_code=DEMO_ENGINE) as url:
        page = browser.new_page(viewport={"width": 390, "height": 720})
        page.set_default_timeout(5500)
        chats, errors = [], []
        page.on("pageerror", lambda err: errors.append(str(err)))

        def route(req_route):
            request = req_route.request
            if not request.url.startswith(url):
                errors.append("unexpected external request: " + request.url)
                return req_route.abort()
            if request.url.startswith(url + "api/"):
                assert request.url == url + "api/chat" and request.method == "POST"
                chats.append(request.post_data_json)
            return req_route.continue_()

        page.route("**/*", route)
        page.goto(url)
        assert not page.is_visible("#consent")
        assert not page.locator("#streamChoice").count()
        status = page.locator("#status")

        def submit(question):
            page.fill("#input", question)
            page.click("#send")

        def completed(n):
            page.locator("article.theirs").nth(n - 1).wait_for()
            assert page.locator("article.theirs").count() == n

        def was_truncated(n_finished, requests):
            status.filter(has_text=FAILED_STATUS).wait_for()
            assert page.locator("article.theirs").count() == n_finished
            assert len(chats) == requests
            assert PARTIAL not in page.locator("body").inner_text()

        submit("请给我导读")
        completed(1)
        submit(CAP_DRAFT)
        was_truncated(1, 2)
        assert page.input_value("#input") == CAP_DRAFT
        assert EARLIER_REPLY in page.locator("article.theirs").first.inner_text()

        submit("只讲第一节")
        completed(2)
        assert chats[2] == {"online_ok": False, "messages": [
            {"role": "user", "content": "请给我导读"},
            {"role": "assistant", "content": EARLIER_REPLY},
            {"role": "user", "content": "只讲第一节"},
        ]}

        exact_excerpt = "资料仅摘录：研习组在柳林会合。"
        page.set_input_files("#document", {"name": "合成例子.md", "mimeType": "text/plain",
                                          "buffer": (exact_excerpt + "\n这部分不要带上").encode()})
        page.wait_for_selector("#attachment")
        page.fill("#excerpt", exact_excerpt)
        submit(CAP_DOCUMENT)
        was_truncated(2, 4)
        assert page.input_value("#input") == CAP_DOCUMENT
        assert page.input_value("#excerpt") == exact_excerpt
        assert page.is_visible("#attachment")
        assert not page.locator(".excerptReceipt").count()
        assert len(chats[3]["messages"]) == 1

        submit("只找集合地")
        completed(3)
        final_doc = chats[4]["messages"]
        assert len(final_doc) == 1 and exact_excerpt in final_doc[0]["content"]
        serialized = json.dumps(final_doc, ensure_ascii=False)
        assert all(t not in serialized for t in (CAP_DOCUMENT, PARTIAL, "这部分不要带上", EARLIER_REPLY))
        assert page.is_hidden("#attachment")
        receipt = page.locator(".excerptReceipt")
        receipt.locator("summary").click()
        assert receipt.locator("pre").text_content() == exact_excerpt

        submit("换一个话题")
        completed(4)
        assert chats[5] == {"online_ok": False, "messages": [{"role": "user", "content": "换一个话题"}]}
        assert len(chats) == 6 and not errors, errors
        for chat in chats:
            assert PARTIAL not in json.dumps(chat, ensure_ascii=False)
        print("PASS: prior answers retained; capped chat/document not shown or resent; "
              "drafts retained; manual continuations; six one-shot offline POSTs.", flush=True)
        page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=lambda p: str(Path(p).resolve()))
    parser.add_argument("--engine", choices=["chromium", "webkit"], default="chromium")
    parser.add_argument("--browser", type=lambda p: str(Path(p).resolve()))
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = getattr(pw, args.engine).launch(executable_path=args.browser)
        exercise(browser, args.app)
        browser.close()
