"""Real Host attention lifecycle; synthetic source and owned TLS only.

Explicit synthetic ordered speech marks and a held private SDK exchange
substitute, not actual ASR, KWS, SDK, microphone, user GUI or provider.
"""
import http.client
import json
from pathlib import Path
import shutil
import subprocess
from threading import Event
import time
import unittest
from unittest.mock import patch

from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant.public_search_wire import MODEL_PATH,SEARCH_PATH,_dump,_sources
from desktop.assistant.test_public_search_wire import wire_body
from desktop.qa import test_native_natural_next_root as existing
from desktop.qa.test_native_continuous_dsh import QUERIES


class ActiveAttention(unittest.TestCase):
    marks=existing.NextRoot.marks
    wake=existing.NextRoot.wake
    wait=existing.NextRoot.wait
    close=existing.NextRoot.close

    def setUp(self):
        # Reuse the earlier actual Host/TLS test setup, but use the original
        # launcher's 5s idle window and default one-root capability.
        def session(*a,**kw):
            return ContinuousFixtureSession(*a,**{**kw,"idle_seconds":5.})
        def access(*a,**kw):
            return NaturalDshAccess(*a,**{**kw,"allow_new_roots":False})
        with patch.object(existing,"ContinuousFixtureSession",side_effect=session),patch.object(existing,"NaturalDshAccess",side_effect=access):
            existing.NextRoot.setUp(self)

    def send(self,ticket,path,body):
        conn=http.client.HTTPConnection("127.0.0.1",self.access.port,timeout=5)
        header="Authorization" if path==SEARCH_PATH else "x-api-key"
        value=("Bearer " if path==SEARCH_PATH else "")+ticket.token
        try:
            conn.request("POST",path,body=_dump(body),headers={"Content-Type":"application/json",header:value})
            r=conn.getresponse();status,raw=r.status,r.read()
            if status!=200:raise RuntimeError("private fixture wire failed")
            return raw
        finally:conn.close()

    @unittest.skipUnless(shutil.which("node"),"original DOM fixture needs node")
    def test_accepted_task_stays_awake_then_terminal_timeout_is_fixed_failure(self):
        held,release,done=Event(),Event(),Event()
        self.addCleanup(release.set)
        self.addCleanup(self.srv.a_release.set)
        def exchange(owner,request_id,content,admit,*,current,on_progress,**kw):
            try:
                self.assertTrue(current());self.assertTrue(admit())
                ticket=self.access._active;goal=content["goal"]
                on_progress("handoff");on_progress("sdk_received");on_progress("model_step")
                self.send(ticket,MODEL_PATH,wire_body(goal))
                raw=self.send(ticket,SEARCH_PATH,dict(query=QUERIES["A"],count=3,need_content=False))
                _,_,rendered=_sources(raw,3)
                held.set()
                # This deliberately holds the SDK pipe substitute after two
                # actual local TLS receipts. No real provider is contacted.
                self.assertTrue(release.wait(9));self.assertTrue(current())
                tool=[dict(type="tool_use",id="toolu_public_1",name="web_search",input=dict(queries=[QUERIES["A"]]))]
                body=wire_body(goal,assistant=tool,result=rendered)
                body["messages"][-1]["content"][0]["tool_use_id"]="toolu_public_1"
                # The owned receiver now holds its real local final POST
                # until the original 3s fixture transport times out.
                self.send(ticket,MODEL_PATH,body)
                self.fail("terminal local TLS timeout unexpectedly became a complete reply")
            finally:done.set()
        self.enterContext(patch.object(self.h.dsh,"_exchange",side_effect=exchange))
        self.wake("第一颗人造卫星公开发射资料")
        self.wait(held.is_set)
        task=self.h._dsh_task
        first=self.h.snapshot()
        self.assertEqual(first["dshTextTurn"]["status"],"waiting")
        self.assertTrue(first["continuousVoice"]["awake"])
        self.assertEqual(self.access.report()["messages_validated"],1)
        self.assertEqual(self.access.report()["search_validated"],1)
        started=time.monotonic()
        while time.monotonic()-started<5.3:
            state=self.h.snapshot();v=state["continuousVoice"]
            self.assertIs(self.h._dsh_task,task)
            self.assertTrue(v["awake"]);self.assertTrue(v["listening"])
            self.assertEqual(v["idleReturns"],0)
            self.assertEqual((v["naturalReplies"],v["naturalFailures"]),(0,0))
            self.assertEqual(state["dshTextTurn"]["status"],"waiting")
            self.assertFalse(v["controlAuthorized"])
            self.assertIsNone(self.h._pet_preview._platform)
            self.assertIsNone(self.h._pet_preview.attempt)
            time.sleep(.05)
        elapsed=time.monotonic()-started
        second=self.h.snapshot()
        self.assertGreaterEqual(elapsed,5.3);self.assertEqual(self.standbys,[])
        release.set();self.wait(self.srv.a_wait.is_set)
        self.assertTrue(self.session.view()["awake"])
        self.wait(done.is_set)
        self.wait(lambda:self.session.view()["naturalFailures"]==1 and not self.session.view()["awake"])
        last=self.h.snapshot();v=last["continuousVoice"];report=self.access.report()
        self.assertIs(self.h._dsh_task,task)
        self.assertEqual((last["phase"],last["replySource"],last["dshTextTurn"]["status"],last["dshNaturalTurn"]["resultKind"]),
                         ("error","dsh_text_failed","failed","failed"))
        self.assertEqual((v["naturalReplies"],v["naturalFailures"],v["idleReturns"]),(0,1,0))
        self.assertTrue(v["listening"]);self.assertFalse(v["awake"]);self.assertEqual((self.opened,self.closed),(1,0))
        self.assertEqual((report["messages_attempted"],report["messages_validated"],report["search_attempted"],report["search_validated"]),(2,1,1,1))
        self.assertEqual((len(self.srv.model_calls),len(self.srv.search_calls),self.srv.denied),(2,1,0))
        self.assertEqual(len(self.standbys),1)  # genuine terminal failure, not the idle timer
        self.assertEqual(self.access.termination_diagnostics()["slots"][0]["wire"]["failure_stage"],"timeout_observed")
        # The exact original split-DOM fixture consumes actual original
        # Host snapshots in RAM. No browser/native display or raw persistence.
        fixture=Path(__file__).resolve().parents[1]/"pet/tests/test_pet_split.cjs"
        js=r"""
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),assert=require('node:assert/strict');
const p=process.argv[1],src=fs.readFileSync(p,'utf8'),i=src.indexOf('\ntest(');assert.ok(i>0);
const mod=new Module(p,module);mod.filename=p;mod.paths=Module._nodeModulePaths(path.dirname(p));
mod._compile(src.slice(0,i)+'\nmodule.exports=fixture;',p);
const [first,second,last]=JSON.parse(fs.readFileSync(0,'utf8'));
const f=mod.exports(),cards=()=>f.$('task-briefs').children;
const text=c=>c.children[0].children[0].textContent+' '+c.children[0].children[1].textContent;
f.observe(first);assert.equal(cards().length,1);assert.match(text(cards()[0]),/正在处理/);
f.observe(second);assert.equal(cards().length,1);assert.match(text(cards()[0]),/正在处理/);
assert.equal(cards()[0].dataset.fixed,'false');
f.observe(last);for(let i=0;i<35;i++)f.step(300);
assert.equal(cards().length,1);const fail=cards()[0];assert.equal(fail.dataset.fixed,'true');
assert.match(text(fail),/本次未取得答复.*可能已经发送/);assert.doesNotMatch(text(fail),/已完成|文字答复已返回/);
fail.children[0].onclick({isTrusted:true});assert.equal(f.$('detail').textContent,last.detail);
assert.equal(f.$('detail').dataset.verifiedResult,'false');
fail.children[1].onclick({isTrusted:true});assert.equal(cards().length,0);assert.equal(f.commands.length,0);
"""
        run=subprocess.run(["node","-e",js,str(fixture)],input=json.dumps([first,second,last],ensure_ascii=False),
                           text=True,capture_output=True,timeout=10)
        self.assertEqual(run.returncode,0,run.stderr)
        self.srv.a_release.set()
        self.close()
        print("held_seconds=%.3f awake_samples_all_true idle_returns=0 terminal_failure_fixed=1 model_attempted/validated=2/1 search=1/1 source_open/close=1/1 DOM_posts=0"%elapsed)

if __name__=="__main__":unittest.main()
