"""Real Host/stdio/Node sources against a deterministic SDK seam (no real DSH/API)."""
from concurrent.futures import ThreadPoolExecutor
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
from threading import Event, Thread
import time
import unittest
from unittest.mock import Mock, patch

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
                    metadata = {k: turn[k] for k in ("id", "taskId", "revision") if k in turn}
                    self.assertEqual(json.loads(line), {**metadata, "kind": "suggestion", "text": "synthetic reply"})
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

    def test_scoped_worker_echoes_both_ids_and_refuses_changed_or_missing_scope(self):
        task, nonce = "a" * 32, lambda: secrets.token_hex(12)
        first = {"id": nonce(), "taskId": task, "revision": 1, "goal": "EARLIER_OK"}
        for bad in ({"taskId": task, "revision": 2}, {"taskId": "b" * 32, "revision": 1}, {}):
            self._private_wire([first, {**first, "id": nonce()}], {"id": nonce(), "goal": "EARLIER_OK", **bad})
        self.assertEqual(self.calls.read_text().splitlines(), ["EARLIER_OK"] * 6)

    def test_scoped_private_request_rejects_unpaired_or_malformed_identity(self):
        for fields in ({"taskId": "a"*32}, {"revision": 1}, {"taskId": "a"*31, "revision": 1},
                       {"taskId": "a"*32, "revision": True}, {"taskId": "a"*32, "revision": 2**53}):
            with self.subTest(fields=fields):
                self._private_wire([], {"id": secrets.token_hex(12), "goal": "EARLIER_OK", **fields})
        self.assertFalse(self.calls.exists())

    def test_scoped_gateway_routes_one_request_once_and_retires_only_matching_scope(self):
        task, key = "a"*32, self.core.dsh
        def ask(rev, *, goal="EARLIER_OK", current=lambda: True):
            return key.ask("synthetic-owner", secrets.token_hex(12), goal, lambda: True,
                           task_id=task, revision=rev, current=current)
        with patch.object(dsh.subprocess, "Popen", side_effect=self.spawn):
            for rev in [1, 1, 2]:
                self.assertEqual(ask(rev), "synthetic reply")
            self.assertEqual(len(self.spawned), 2)
            key.reset_task(task, 1)
            self.assertIs(key._process, self.spawned[-1])
            current = Mock(side_effect=[True, True, False])
            with self.assertRaisesRegex(RuntimeError, "Retired"):
                ask(2, goal="AUTH", current=current)
            self.assertIsNone(key._process)
            self.assertEqual(self.calls.read_text().splitlines(), ["EARLIER_OK"]*3 + ["AUTH"])

    def test_retired_waiter_and_timer_cannot_cancel_an_inflight_successor(self):
        key, task, nonce = self.core.dsh, "a"*32, secrets.token_hex(12)
        waiting, release = [Event(), Event()], [Event(), Event()]
        def ask(which):
            def current():
                # The fixture logs actual model turns. Admission polling and
                # post-drain checks are not evidence that a result arrived.
                if self.calls.exists() and len(self.calls.read_text().splitlines()) > which:
                    waiting[which].set()
                    if not release[which].wait(5):
                        raise RuntimeError("fixture deadline")
                    return which == 1
                return True
            return key.ask("owner", nonce, "EARLIER_OK", lambda: True,
                           task_id=task, revision=which+1, current=current)
        with patch.object(dsh.subprocess, "Popen", side_effect=self.spawn), ThreadPoolExecutor(2) as pool:
            old = pool.submit(ask, 0)
            try:
                self.assertTrue(waiting[0].wait(5))
                ticket = key._ticket
                key.reset_task(task, 1)
                new = pool.submit(ask, 1)  # deliberately reuse the per-process nonce across workers
                self.assertTrue(waiting[1].wait(5))
                key._reset_ticket(ticket)  # even a late old timeout must not reset new
                key.reset_task(task, 1)
                release[0].set()
                with self.assertRaisesRegex(RuntimeError, "Retired"):
                    old.result(timeout=5)
                self.assertIs(key._process, self.spawned[1])
                self.assertEqual(key._active, nonce)
                release[1].set()
                self.assertEqual(new.result(timeout=5), "synthetic reply")
            finally:
                for e in release: e.set()
        self.assertEqual(self.calls.read_text().splitlines(), ["EARLIER_OK"]*2)

    def test_scoped_gateway_rechecks_admission_and_rejects_spoofed_reply_bindings(self):
        task, key = "b"*32, self.core.dsh
        nonce = lambda: secrets.token_hex(12)
        self.dir.joinpath("pet.ts").write_text("""
import {createInterface} from 'node:readline'
for await (const line of createInterface({input:process.stdin})) {
  const {id,taskId,revision,goal}=JSON.parse(line)
  const reply={id,taskId,revision,kind:'suggestion',text:'synthetic reply'}
  if(goal==='WRONG_TASK') reply.taskId='a'.repeat(32)
  if(goal==='WRONG_REV') reply.revision++
  if(goal==='BOOL') reply.revision=true
  if(goal==='MISSING') delete reply.revision
  console.log(JSON.stringify(reply))
}
""")
        with patch.object(dsh.subprocess, "Popen", side_effect=self.spawn):
            for goal in ("WRONG_TASK", "WRONG_REV", "MISSING", "BOOL"):
                with self.subTest(goal=goal), self.assertRaises(ValueError):
                    key.ask("owner", nonce(), goal, lambda: True, task_id=task, revision=1, current=lambda: True)
                self.assertIsNone(key._process)
            # A revision superseded during admission isn't written. The response reader never runs.
            # Tie withdrawal to actual admission, not the number of checks:
            # there can also be a pre-spawn check after a previous drain.
            admitted = Event()
            check = lambda: not admitted.is_set()
            admit = Mock(side_effect=lambda: admitted.set() or True)
            with self.assertRaisesRegex(RuntimeError, "Withdrawn"):
                key.ask("owner", nonce(), "OLD", admit, task_id=task, revision=1, current=check)
            admit.assert_called_once()
            self.assertIsNone(key._process)
            with self.assertRaises(ValueError):
                key.ask("owner", nonce(), "OLD", admit, task_id=task, revision=1)
            self.assertEqual(len(self.spawned), 5)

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
  const {id,goal,taskId,revision}=JSON.parse(line)
  const reply={id,taskId,revision,kind:'turn_failure',category:'credentials'}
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
  const {id,goal,taskId,revision}=JSON.parse(line)
  const reply={id,taskId,revision,kind:'suggestion',text:'synthetic reply'}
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

    def test_native_progress_pipe_rejects_wrong_scope_sequence_extra_and_reasoning(self):
        self.dir.joinpath("pet.ts").write_text("""
import {createInterface} from 'node:readline'
for await (const line of createInterface({input:process.stdin})) {
  const {id,goal,taskId,revision}=JSON.parse(line)
  const progress={id,taskId,revision,kind:'progress',stage:'sdk_received',sequence:1}
  if(goal==='WRONG_SCOPE') progress.taskId='b'.repeat(32)
  if(goal==='WRONG_ID') progress.id='c'.repeat(24)
  if(goal==='WRONG_SEQ') progress.sequence=2
  if(goal==='PRIVATE_TEXT') progress.text='synthetic private words'
  if(goal==='REASONING') progress.stage='hidden_reasoning'
  if(goal==='WRONG_ORDER') progress.stage='model_step'
  console.log(JSON.stringify(progress))
  if(goal==='DUPLICATE') console.log(JSON.stringify(progress))
  console.log(JSON.stringify({id,taskId,revision,kind:'suggestion',text:'synthetic reply'}))
}
""")
        with patch.object(dsh.subprocess,"Popen",side_effect=self.spawn):
            for goal in ("WRONG_SCOPE","WRONG_ID","WRONG_SEQ","PRIVATE_TEXT","REASONING","WRONG_ORDER","DUPLICATE"):
                with self.subTest(goal=goal):
                    gateway=dsh.DshGateway(self.key,native_text_only=True)
                    observed=[]
                    try:
                        with self.assertRaises(ValueError):
                            gateway.ask("synthetic",secrets.token_hex(12),goal,lambda:True,
                                task_id="a"*32,revision=1,current=lambda:True,on_progress=observed.append)
                        self.assertEqual(observed,["handoff","sdk_received"] if goal=="DUPLICATE" else ["handoff"])
                        self.assertIsNone(gateway._process)
                    finally:
                        gateway.reset()
                        self.spawned[-1].wait(timeout=5)
            self.assertEqual(len(self.spawned),7) # no automatic replay or extra worker
