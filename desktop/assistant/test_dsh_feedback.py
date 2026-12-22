"""Real Host/stdio/Node sources against a deterministic SDK seam (no real DSH/API)."""
from contextlib import closing, redirect_stderr, redirect_stdout
from http.client import HTTPConnection
from io import StringIO
import json
import os
from queue import Queue
from pathlib import Path
import secrets
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant, dsh
from desktop.host import Host, make_server

NODE = shutil.which("node")
PACKAGE = Path(__file__).resolve().parents[2] / "packages" / "xk-agent"
FIXTURE = """import {appendFileSync} from 'node:fs'
const used = new URL('./calls.log', import.meta.url)
const errorEvent=(code, detail)=>({type:'turn/end',data:{reason:{kind:'error',error:{code,message:detail}}}})
export class DeepSeekHarness {
  client={start(){},onRequest(){}}
  async close(){}
  session(){return {id:'root-synthetic',async run([block]){
    const c=block.text.split('\\n').at(-1)
    appendFileSync(used,c+'\\n')
    const detail='RAW-REMOTE-DIAGNOSTIC /private/synthetic/path '+process.env.DEEPSEEK_API_KEY
    const result={sessionId:'root-synthetic',finishReason:'error',finalResponse:detail,events:[errorEvent(c,detail)],notifications:[]}
    switch(c) {
      case 'NO_EVENT_TEXT_401': result.events=[]; result.finalResponse='HTTP 401 AUTH '+detail; break
      case 'NO_CODE': result.events=[errorEvent(undefined,detail)]; break
      case 'WRONG_SESSION': result.sessionId='foreign'; result.events=[errorEvent('AUTH',detail)]; break
      case 'EARLIER':
        result.events=[errorEvent('AUTH',detail),errorEvent('UNKNOWN',detail)]; break
      case 'EARLIER_OK':
        result.events=[errorEvent('AUTH',detail),{type:'turn/end',data:{reason:{kind:'completed'}}}]
        result.finishReason='completed'; result.finalResponse='synthetic reply'; break
      case 'ABORT':
        result.events=[errorEvent('AUTH',detail),{type:'turn/end',data:{reason:{kind:'aborted'}}}]
        result.finishReason='aborted'; break
      case 'DESCENDANT':
        result.events=[]
        result.notifications=[{method:'session.event',params:{sessionId:'child',event:errorEvent('AUTH',detail)}}]; break
      case 'UNRELATED_EVENT':
        result.events=[{...errorEvent('AUTH',detail),type:'tool/result'}]; break
      case 'CANCEL_AUTH':
        await new Promise(resolve=>setTimeout(resolve, 450)); result.events=[errorEvent('AUTH',detail)]; break
      case 'SDK_EXCEPTION':
        throw Object.assign(new Error(detail),{code:'AUTH',status:401})
    }
    return result
  }}}
}
"""


@unittest.skipUnless(NODE, "requires the project's Node runtime")
class DshFeedbackTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(self.enterContext(TemporaryDirectory()))
        self.key = "fixture-" + secrets.token_hex(12)
        self.proc = subprocess.Popen
        self.spawned = []
        for filename in ("agent.ts", "pet.ts", "package.json"):
            shutil.copy2(PACKAGE / filename, self.dir / filename)
        sdk = self.dir / "node_modules/@deepseek-ai/dsh-sdk-client"
        sdk.mkdir(parents=True)
        (sdk / "package.json").write_text('{"type":"module","exports":"./index.js"}')
        (sdk / "index.js").write_text(FIXTURE)
        self.calls = sdk / "calls.log"
        self.core = Host(Assistant(self.dir / "profile/state.sqlite3"), dsh=dsh.DshGateway(self.key))
        self.addCleanup(self.core.begin_shutdown)
        self.server = self.enterContext(make_server(self.core))
        thread = Thread(target=self.server.serve_forever, args=(.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def spawn(self, args, **kwargs):
        # Inject the fixture at the selected executable/app directory only. The
        # actual DshGateway process, framing, cancellation and Host stay intact.
        proc = self.proc([NODE, str(self.dir / "pet.ts")], **{**kwargs, "cwd":self.dir})
        self.spawned.append(proc)
        return proc

    def request(self, text=None):
        server = self.server
        with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=4)) as c:
            headers = {"X-Xukong-Key":server.token, "Origin":server.origin, "Content-Type":"application/json"}
            if text is not None:
                c.request("POST","/api/command",body=json.dumps({"kind":"text","text":text}),headers=headers)
            else:
                c.request("GET","/api/state",headers=headers)
            r=c.getresponse()
            self.assertEqual(r.status,200)
            return json.load(r)

    def settle(self):
        until = time.monotonic() + 4
        while time.monotonic() < until:
            state=self.request()
            if not state.get("replyRefreshPending") and state["phase"] not in ("thinking","stopping"):
                return state
            time.sleep(.02)
        self.fail("fixture Host did not settle")

    def test_only_structured_current_root_failure_has_actionable_feedback(self):
        cases = {
            "AUTH":"认证未通过", "MISSING_CREDENTIAL":"认证未通过", "INVALID_CREDENTIAL":"认证未通过",
            "QUOTA":"额度不足", "ACCOUNT_QUOTA":"额度不足", "RATE_LIMIT":"限流",
            "TRANSPORT":"连接异常或超时", "TIMEOUT":"连接异常或超时",
            "UNKNOWN":"原因未能确认", "NO_EVENT_TEXT_401":"原因未能确认", "NO_CODE":"原因未能确认",
            "WRONG_SESSION":"原因未能确认","EARLIER":"原因未能确认", "ABORT":"原因未能确认",
            "DESCENDANT":"原因未能确认", "UNRELATED_EVENT":"原因未能确认","SDK_EXCEPTION":"原因未能确认",
            "EARLIER_OK":"synthetic reply",
        }
        captured=StringIO()
        with patch.object(dsh.subprocess,"Popen",side_effect=self.spawn), redirect_stdout(captured), redirect_stderr(captured):
            self.request()
            self.assertFalse(self.calls.exists(), "preflight cannot call the SDK")
            for case,want in cases.items():
                with self.subTest(case=case):
                    self.request("DSH "+case)
                    state=self.settle()
                    self.assertIn(want,state["detail"])
                    self.assertEqual(state["phase"],"done" if case=="EARLIER_OK" else "error")
                    self.assertFalse(state["receiptCurrent"])
                    for forbidden in (self.key, "RAW-REMOTE-DIAGNOSTIC", "/private/synthetic/path"):
                        self.assertNotIn(forbidden,json.dumps(state))
                        self.assertNotIn(forbidden,json.dumps(self.core.snapshot(native=True)))
                    if case!="EARLIER_OK":
                        self.assertIn("没有自动重试",state["detail"])
                        self.assertIsNone(self.core.dsh._process)
            self.assertEqual(self.calls.read_text().splitlines(),list(cases))
            self.assertEqual(len(self.spawned),len(cases))
        self.assertEqual(captured.getvalue(),"")

    def _private_wire(self, requests, rejected, *, visual=False):
        """Real bundled stdin bridge + deterministic SDK, no provider traffic."""
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "TEMP", "TMP", "TMPDIR") if k in os.environ}
        env["DEEPSEEK_API_KEY"] = self.key
        if visual:
            env["XK_DSH_SURFACE"] = "visual"
        with self.proc([NODE, str(self.dir / "pet.ts")], cwd=self.dir, env=env,
                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, encoding="utf-8") as worker:
            output = Queue()
            def read():
                for line in worker.stdout:
                    output.put(line)
                output.put(None)
            reader = Thread(target=read, daemon=True)
            reader.start()
            try:
                for turn in requests:
                    worker.stdin.write(json.dumps(turn) + "\n")
                    worker.stdin.flush()
                    line = output.get(timeout=5)
                    self.assertIsNotNone(line)
                    self.assertEqual(json.loads(line), {"id": turn["id"], "kind": "suggestion",
                                                        "text": "synthetic reply"})
                worker.stdin.write(json.dumps(rejected) + "\n")
                worker.stdin.flush()
                # An invalid/repeated admission must terminate this session
                # before a second SDK request. EOF is not a success receipt.
                self.assertIsNone(output.get(timeout=5), "retired request returned a reply")
                self.assertEqual(worker.wait(timeout=5), 1)
                self.assertEqual(worker.stderr.read(), "")
            finally:
                if worker.poll() is None:
                    worker.kill()
                    worker.wait(timeout=5)
                reader.join(timeout=5)

    def test_private_wire_rejects_replayed_turn_id_but_not_repeated_goal(self):
        first = {"id": secrets.token_hex(12), "goal": "EARLIER_OK"}
        second = {"id": secrets.token_hex(12), "goal": "EARLIER_OK"}
        self._private_wire([first, second], first)
        self.assertEqual(self.calls.read_text().splitlines(), ["EARLIER_OK"] * 2)

    def test_private_wire_bound_retires_worker_without_forgetting_requests(self):
        turns = [{"id": f"{n:024x}", "goal": "EARLIER_OK"} for n in range(4096)]
        self._private_wire(turns, {"id": f"{4096:024x}", "goal": "EARLIER_OK"})
        self.assertEqual(len(self.calls.read_text().splitlines()), len(turns))

    def test_private_wire_rejects_unrecognized_fields_before_sdk(self):
        self._private_wire([], {"id": secrets.token_hex(12), "goal": "EARLIER_OK", "extra": "synthetic"})
        self.assertFalse(self.calls.exists())

    def test_private_wire_rejects_empty_identifier_before_sdk(self):
        self._private_wire([], {"id": "", "goal": "EARLIER_OK"})
        self.assertFalse(self.calls.exists())

    def test_visual_wire_rejects_replayed_id_before_second_image_call(self):
        png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        turn = {"id": secrets.token_hex(12), "goal": "EARLIER_OK", "png": png}
        self._private_wire([turn], turn, visual=True)
        self.assertEqual(self.calls.read_text().splitlines(), ["EARLIER_OK"])

    def test_wrong_id_unknown_category_and_extra_diagnostics_are_not_forwarded(self):
        self.dir.joinpath("pet.ts").write_text("""
import {createInterface} from 'node:readline'
for await (const line of createInterface({input:process.stdin})) {
  const {id,goal}=JSON.parse(line)
  const reply={id,kind:'turn_failure',category:'credentials'}
  if (goal==='BAD_ID') reply.id='old-request'
  if (goal==='BAD_CAT') reply.category='RAW-REMOTE-DIAGNOSTIC'
  if (goal==='EXTRA') reply.message='/private/synthetic/path '+process.env.DEEPSEEK_API_KEY
  console.log(JSON.stringify(reply))
}
""")
        with patch.object(dsh.subprocess,"Popen",side_effect=self.spawn):
            for c in ("BAD_ID","BAD_CAT","EXTRA"):
                self.request("DSH "+c)
                state=self.settle()
                self.assertIn("原因未能确认",state["detail"])
                self.assertNotIn("认证未通过",state["detail"])
                self.assertNotIn(self.key,json.dumps(state))
        self.assertEqual(len(self.spawned),3)

    def test_ambiguous_suggestion_envelopes_are_not_published(self):
        self.dir.joinpath("pet.ts").write_text("""
import {createInterface} from 'node:readline'
for await (const line of createInterface({input:process.stdin})) {
  const {id,goal}=JSON.parse(line)
  const reply={id,kind:'suggestion',text:'synthetic reply'}
  if (goal==='EXTRA_SUGGESTION') reply.extra='foreign diagnostic'
  if (goal==='DUPLICATE_ID') {
    console.log(JSON.stringify(reply).replace('{', '{"id":"retired",'))
  } else {
    console.log(JSON.stringify(reply))
  }
}
""")
        with patch.object(dsh.subprocess, "Popen", side_effect=self.spawn):
            for goal in ("EXTRA_SUGGESTION", "DUPLICATE_ID"):
                with self.subTest(goal=goal):
                    self.request("DSH " + goal)
                    state = self.settle()
                    self.assertEqual(state["phase"], "error")
                    self.assertNotIn("synthetic reply", state["detail"])
                    self.assertNotIn("foreign diagnostic", state["detail"])
                    self.assertIsNone(self.core.dsh._process)
            self.request("DSH GOOD")
            self.assertIn("synthetic reply", self.settle()["detail"])

    def test_revoke_suppresses_even_a_later_structured_failure(self):
        with patch.object(dsh.subprocess,"Popen",side_effect=self.spawn):
            self.request("DSH CANCEL_AUTH")
            until=time.monotonic()+3
            while not self.calls.exists() and time.monotonic()<until:
                time.sleep(.01)
            self.assertTrue(self.calls.exists())
            self.assertTrue(self.core.stop_current())
            state=self.settle()
            self.assertNotIn("认证未通过",state["detail"])
            self.assertIn("未显示本轮回复",state["detail"])
            self.assertEqual(self.calls.read_text().splitlines(),["CANCEL_AUTH"])
            self.assertEqual(len(self.spawned),1)
