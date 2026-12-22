"""Actual local panel -> sandboxed MockTextFixture -> strict pinned TLS fixture.

Test-only composition; the Host is in mock mode, not an external provider.
No service selection, credentials, native input, DNS or off-loopback request.
"""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.assistant.external_text_policy import TextMode
from desktop.assistant.test_openai_text_wire import _fixture
from desktop.assistant.test_openai_wire_tls import (
    StrictWireLoopbackTLS, _CODED_PATH, _HOST, _LOOPBACK, _TEST_TOKEN,
)
from desktop.host import EXTERNAL_MOCK_SYSTEM, Host, MockTextFixture
from desktop.pet.tests.check_mock_external import close, init


GOOD = "只向本机替身提交这一行 <b>按原样展示</b>。"
INVALID = "这是测试严格文字结构的合成请求。"
LATE = "这是随后取消的合成请求。"
GOOD_ANSWER = "计算 8 + 13 <b>只是模拟文字</b>，并不是一次电脑操作。"
LATE_ANSWER = "合成服务已返回这条迟到文字，不应盖住本机回执。"
LOCAL = "不要交给模拟服务的既有本机记忆"


class BrowserMockWireTLS(StrictWireLoopbackTLS):
    def check_panel(self):
        # Reuse the transport's private cert, literal-address connect(),
        # strict HTTP framing and real consent/codec test harness.
        self.policy.configure(TextMode.EXTERNAL_TEXT, "openai_text")
        submitted, native_calls = [], []

        def response_fixture():
            payload = _fixture()
            request = json.loads(self.server.calls[-1][-1])
            prompt = request["messages"][0]["content"]
            payload["choices"][0]["message"]["content"] = LATE_ANSWER if prompt == LATE else GOOD_ANSWER
            return payload

        self.enterContext(patch(
            "desktop.assistant.test_openai_wire_tls._fixture", side_effect=response_fixture,
        ))

        def respond(messages):
            question = messages[-1]["content"]
            assert question in (GOOD, INVALID, LATE)
            assert messages == [{"role":"system","content":EXTERNAL_MOCK_SYSTEM},
                                {"role":"user","content":question}]
            submitted.append(question)
            # Synthetic second consent only inside an already-approved in-process
            # mock call. This does not turn the Host's mock consent into live consent.
            with self.lock:
                preview = self.policy.prepare(question)
                approval = self.policy.accept(preview.ref)
            if self._run(approval) != "display":
                raise ValueError("strict local wire fixture rejected reply")
            return self.publications[-1]

        def no_native(*_args, **_kwargs):
            native_calls.append(True)
            self.fail("This scenario never authorizes a native operation")

        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            host = Host(Assistant(Path(tmp)/"panel.sqlite3"), executor=no_native,
                        draft_executor=no_native, external_mock=MockTextFixture(respond))
            browser = pw.chromium.launch(
                executable_path=os.getenv("CHROMIUM_BIN"), chromium_sandbox=True,
                args=["--disable-background-networking", "--disable-component-update",
                      "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"],
            )
            app, thread, page, outside = init(browser, host)
            errors = []
            page.on("pageerror", lambda error:errors.append(str(error)))
            try:
                message = page.locator("#message")
                headline, detail = page.locator("#phase-name"), page.locator("#detail")
                preview, confirm = page.locator("#external-preview"), page.locator("#external-confirm")
                source, busy = page.locator("#reply-source"), page.locator("#external-busy")

                def stage(text):
                    message.fill(text)
                    preview.click()
                    expect(page.locator("#external-payload")).to_have_text(text)
                    expect(confirm).to_be_enabled()
                    expect(page.locator("#approval")).to_be_hidden()
                    return host.snapshot()["externalApproval"]["requestId"]

                def command(kind, request_id):
                    reply = page.request.post(
                        app.origin + "/api/command",
                        headers={"Origin":app.origin, "X-Xukong-Key":app.token},
                        data={"kind":kind, "requestId":request_id},
                    )
                    assert reply.status == 409 and reply.json() == {"ok":False}

                assert host.command({"kind":"text","text":"记住："+LOCAL})
                expect(detail).to_contain_text(LOCAL)
                ready = stage(GOOD)
                assert self.server.calls == submitted == []
                command("external_confirm", ("f" if ready[0] != "f" else "a") + ready[1:])
                confirm.evaluate("(button)=>button.click()")  # DOM click is not trusted
                assert self.server.calls == submitted == []
                confirm.click()
                expect(headline).to_have_text("已收到模拟答复")
                expect(source).to_contain_text("非真实模型 API")
                expect(detail).to_have_text(GOOD_ANSWER)
                expect(detail.locator("b")).to_have_count(0)
                assert host.snapshot()["taskId"] is None
                command("external_confirm", ready)
                assert submitted == [GOOD] and len(self.server.calls) == 1

                self.server.mode = "tools"
                invalid = stage(INVALID)
                command("external_confirm", ready)  # the old approval ID cannot approve new text
                assert submitted == [GOOD]
                confirm.click()
                expect(headline).to_have_text("未完成")
                expect(source).to_be_hidden()
                expect(detail).to_contain_text("没有收到可用的模拟答复")
                assert submitted == [GOOD, INVALID] and len(self.server.calls) == 2

                self.server.mode = "delayed"
                self.server.received.clear()
                late = stage(LATE)
                assert late not in (ready, invalid)
                confirm.click()
                cancel = page.locator("#external-cancel")
                expect(cancel).to_be_enabled()
                assert self.server.received.wait(2)  # the simulated peer actually saw the request
                command("external_confirm", late)
                cancel.click()
                expect(headline).to_have_text("已取消模拟等待")
                expect(detail).to_contain_text("可能已收到")
                expect(busy).to_be_visible()

                message.fill("计算 8 + 13")
                page.locator("#send").click()
                expect(page.locator("#approval")).to_be_visible()
                task = host.snapshot()["taskId"]
                assert task
                page.locator("#deny").click()
                expect(headline).to_have_text("已取消，未开始")
                receipt = host.snapshot()["receipt"]
                assert receipt == {"taskId":task, "status":"not-started"}

                self.server.release.set()
                expect(busy).to_be_hidden()
                assert self.publications == [GOOD_ANSWER, LATE_ANSWER]  # late reply decoded successfully
                assert self.decoded == [GOOD_ANSWER, None, LATE_ANSWER]
                expect(headline).to_have_text("已取消，未开始")
                expect(source).to_be_hidden()
                expect(detail).not_to_contain_text(LATE_ANSWER)
                finale = host.snapshot()
                assert finale["receipt"] == receipt and finale["receiptCurrent"] is True
                assert finale["replySource"] is None and finale["taskId"] is None
                assert not native_calls and not errors
                assert submitted == [GOOD, INVALID, LATE]
                assert self.attempts == [(_LOOPBACK, self.server.server_port)] * 3
                self.live_dns.assert_not_called()
                for call, question in zip(self.server.calls, submitted, strict=True):
                    path, authority, token, addr, tls_version, raw = call
                    assert path == _CODED_PATH and authority == f"{_HOST}:{self.server.server_port}"
                    assert token == "Bearer "+_TEST_TOKEN and addr == _LOOPBACK
                    assert tls_version in ("TLSv1.2", "TLSv1.3")
                    assert json.loads(raw) == {
                        "model":"gpt-6.2-sol", "messages":[{"role":"user","content":question}],
                        "stream":False, "n":1, "max_completion_tokens":256,
                        "store":False, "service_tier":"default",
                    }
                    assert LOCAL.encode() not in raw and _TEST_TOKEN.encode() not in raw
            finally:
                self.server.release.set()
                host.begin_shutdown()
                close(app, thread, page, outside)
                browser.close()


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([BrowserMockWireTLS("check_panel")]))
    raise SystemExit(not result.wasSuccessful())
