"""Real Host/Chromium reminder UI; default requires the atomic SQLite backend."""
from datetime import datetime, timezone
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread

from playwright.sync_api import Error, expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Host, make_server

NOW = datetime(2026,4,3,12,tzinfo=timezone.utc)
T = int(NOW.timestamp())
DOUBLE = os.getenv("XUKONG_UI_SNOOZE_TEST_DOUBLE") == "1"
BUTTON = """btn=>{
  const b=btn.getBoundingClientRect(), hit=document.elementFromPoint(b.x+b.width/2,b.y+b.height/2);
  return b.height>=44&&b.top>=0&&b.bottom<=innerHeight+.5&&btn.contains(hit)
}"""


class Clocked(Assistant):
    def due(self, now=None):
        return super().due(now=NOW if now is None else now)

    def ack_due_reminder(self, rid, displayed_at, *, now=None):
        return super().ack_due_reminder(rid, displayed_at, now=NOW if now is None else now)

    def snooze_due_reminder(self,rid,displayed_at,*,now=None):
        if not DOUBLE:
            return super().snooze_due_reminder(rid,displayed_at,now=NOW if now is None else now)
        # Temporary browser/Host interface test only. Aggregate runs must use
        # the actual production SQLite method via the default branch above.
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            first = db.execute("SELECT id,at FROM reminders WHERE at<=? ORDER BY at,id LIMIT 1",(T,)).fetchone()
            if first!=(rid,displayed_at):
                return None
            db.execute("UPDATE reminders SET at=? WHERE id=? AND at=?",(T+300,rid,displayed_at))
        return {"id":rid,"at":T+300,"previousAt":displayed_at}

    def seed(self, text, at):
        with self._db() as db:
            rid = db.execute("INSERT INTO reminders(at,body) VALUES (?,?)",(at,text)).lastrowid
        return {"id":rid,"at":at,"text":text}


def run():
    if not DOUBLE and not callable(getattr(Assistant,"snooze_due_reminder",None)):
        raise AssertionError("Run on the aggregate with the actual SQLite snooze backend.")
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        assistant=Clocked(Path(tmp)/"private.sqlite3")
        a,b,c,d,e=(assistant.seed("第"+label+"条合成提醒"+("，长中文只供测试"*12 if i==0 else ""),T-40+i)
                   for i,label in enumerate("一二三四五"))
        entered, release = Event(), Event()
        def fake_task(*_args, approved, cancelled, **_kw):
            assert approved is True
            entered.set()
            assert release.wait(8) and cancelled()
            return {"status":"stopped","submitted":["clear"]}
        core=Host(assistant,executor=fake_task)
        server=make_server(core)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"),chromium_sandbox=True)
        page=browser.new_page(viewport={"width":240,"height":160},reduced_motion="reduce",forced_colors="active")
        captured, held, outside, errors = [], [], [], []
        frozen=None
        def route(request):
            req=request.request
            if not req.url.startswith(server.origin+"/"):
                outside.append(True);request.abort();return
            if req.url.endswith("/api/state") and frozen is not None:
                request.fulfill(json=frozen);return
            if req.url.endswith("/api/command") and req.post_data_json.get("kind")=="snooze_due_reminder":
                captured.append(req.post_data_json);held.append(request);return
            request.continue_()
        page.route("**/*",route)
        page.on("pageerror",lambda err:errors.append(str(err)))
        button=page.locator("#snooze-reminder")
        status=page.locator("#reminder-snooze-status")
        reminder=page.locator("#reminder-text")
        dismiss=page.locator("#dismiss")
        def payload(row):
            return {"kind":"snooze_due_reminder","reminderId":row["id"],"displayedAt":row["at"]}
        def rejected(row_or_request, code=409):
            data=payload(row_or_request) if "id" in row_or_request else row_or_request
            r=page.request.post(server.origin+"/api/command",data=data,
                               headers={"X-Xukong-Key":server.token,"Origin":server.origin,"Content-Type":"application/json"})
            assert r.status==code
        def begin(row):
            expect(reminder).to_have_text(row["text"])
            expect(button).to_have_attribute("aria-disabled","false")
            page.locator("#reminder-copy").focus()
            page.keyboard.press("Tab")
            expect(button).to_be_focused()
            assert button.evaluate(BUTTON)
            page.keyboard.press("Enter")
            expect(button).to_have_attribute("aria-disabled","true")
            for _ in range(60):
                if held:
                    break
                page.wait_for_timeout(10)
            request=held.pop()
            assert request.request.post_data_json==payload(row)
            expect(reminder).to_have_text(row["text"])
            return request
        try:
            page.goto(f"{server.origin}/#{server.token}")
            expect(reminder).to_have_text(a["text"])
            button.evaluate("btn=>btn.click()")
            assert not captured
            assert button.evaluate(BUTTON) and dismiss.evaluate(BUTTON)
            page.locator("#summon").click()
            page.evaluate("""()=>{
              for(const node of document.querySelectorAll('#panel p,#panel button,#panel label,#reminder p,#reminder button'))node.style.fontSize='21px'
            }""")
            assert button.evaluate(BUTTON) and dismiss.evaluate(BUTTON)
            assert page.locator("#voice").evaluate(BUTTON)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

            # Verify actual precondition and exact payload while A is first.
            rejected(b)
            rejected({**payload(a),"displayedAt":a["at"]-1})
            rejected({**payload(a),"reminderId":True})
            rejected({**payload(a),"reminderId":2**53})
            rejected({**payload(a),"silent":True})
            duplicate='{"kind":"snooze_due_reminder","reminderId":1,"reminderId":1,"displayedAt":'+str(a["at"])+'}'
            assert page.request.post(server.origin+"/api/command",data=duplicate,
                       headers={"X-Xukong-Key":server.token,"Origin":server.origin,"Content-Type":"application/json"}).status==400
            assert assistant.due()[0] == a

            # Exercise approval and emergency stop layout while this same card
            # is up, with no calculator or external provider actually started.
            assert core.command({"kind":"text","text":"计算 8 + 13"})
            expect(page.locator("#approval")).to_be_visible()
            page.locator("#approve").focus()  # keyboard scroll to actual button
            assert page.locator("#approve").evaluate(BUTTON)
            page.keyboard.press("Enter")
            expect(page.locator("#phase-name")).to_have_text("执行中")
            assert entered.is_set() and page.locator("#stop").evaluate(BUTTON) and page.locator("#voice").evaluate(BUTTON)

            frozen=core.snapshot()
            pending=begin(a)
            page.keyboard.press("Enter")  # already attempted; no second request
            actual=pending.fetch()
            assert actual.status==200 and actual.json()=={"ok":True,"snooze":{"id":a["id"],"at":T+300,"previousAt":a["at"]}}
            pending.fulfill(response=actual)
            expect(status).to_contain_text("已确认稍后 5 分钟")
            expect(reminder).to_have_text(a["text"])
            assert len(captured)==1 and assistant.due()[0]==b
            rejected(a)
            frozen=None
            expect(reminder).to_have_text(b["text"])
            expect(status).to_have_text("")
            assert page.locator("#stop").evaluate(BUTTON)
            page.locator("#stop").focus()
            page.keyboard.press("Enter")
            expect(page.locator("#phase-name")).to_have_text("停止中，等待回执")
            release.set()
            expect(page.locator("#phase-name")).to_have_text("已停止")

            # Real committed update with response lost: stale card remains
            # visible until polling shows the next due ID, never a repeat.
            frozen=core.snapshot()
            pending=begin(b)
            assert pending.fetch().status==200
            pending.abort()
            expect(status).to_contain_text("未能确认是否稍后")
            expect(reminder).to_have_text(b["text"])
            assert assistant.due()[0]==c and len(captured)==2
            frozen=None
            expect(reminder).to_have_text(c["text"])

            # Actual 409 after the displayed first row was independently
            # snoozed; no optimistic hide until the next successful poll.
            frozen=core.snapshot()
            pending=begin(c)
            assert core.snooze_displayed_reminder(payload(c))["id"]==c["id"]
            actual=pending.fetch()
            assert actual.status==409
            pending.fulfill(response=actual)
            expect(status).to_contain_text("当前列表")
            expect(reminder).to_have_text(c["text"])
            assert len(captured)==3
            frozen=None
            expect(reminder).to_have_text(d["text"])

            pending=begin(d)
            pending.abort()  # offline before admission: reminder still due
            expect(status).to_contain_text("未能确认是否稍后")
            expect(reminder).to_have_text(d["text"])
            page.keyboard.press("Enter")
            assert len(captured)==4 and assistant.due()[0]==d
            page.keyboard.press("Tab")
            expect(dismiss).to_be_focused()
            page.keyboard.press("Enter")
            expect(reminder).to_have_text(e["text"])

            pending=begin(e)
            expect(status).to_contain_text("未能确认是否稍后",timeout=4600)
            assert len(captured)==5 and assistant.due()[0]==e
            expect(reminder).to_have_text(e["text"])
            try:
                pending.abort()
            except Error:
                pass  # Chromium may already have handled the AbortController deadline.
            page.wait_for_timeout(30)
            assert not outside and not errors
            with assistant._db() as db:
                rows=db.execute("SELECT id,at,body FROM reminders ORDER BY id").fetchall()
            assert rows==[(x["id"],T+300,x["text"]) for x in (a,b,c)]+[(e["id"],e["at"],e["text"])]
            result="fixture double" if DOUBLE else "actual SQLite"
            print(f"PASS actual Host + sandbox Chromium + {result}: exact local snooze, single attempt, next due, lost ACK, 409, offline, timeout, dismiss and stop/approval at 240x160")
        finally:
            release.set()
            page.unroute_all(behavior="ignoreErrors")
            page.close();browser.close()
            server.shutdown();server.server_close();thread.join()


if __name__=="__main__":
    run()
