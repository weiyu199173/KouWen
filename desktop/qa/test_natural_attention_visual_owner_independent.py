"""Original capture/source/Host -> shipped split DOM, all explicitly synthetic.

No real devices, model files, SDK, service calls, OS display or input.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import subprocess
from unittest import TestCase,main
from unittest.mock import patch
from shutil import which

from desktop.assistant import Assistant,delegation
from desktop.assistant.dsh import DshGateway
from desktop.host import Host
from desktop.qa.native_continuous_dsh import prepare_natural_session
from desktop.qa.test_native_live_multi_root import access
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.local_asr import LocalASR
from desktop.voice.local_kws import LocalKWS
from desktop.voice.kws_policy import AcousticWake
from desktop.voice.test_continuous import Driver,wait


class AttentionOwner(TestCase):
    def run_owner(self,confirmed):
        self.enterContext(patch("socket.socket",side_effect=AssertionError("no network")))
        self.enterContext(patch("desktop.assistant.public_search_wire.HTTPSConnection",side_effect=AssertionError("no external transport")))
        with TemporaryDirectory() as folder:
            path=Path(folder)
            a=access(confirmed=True,allow_new_roots=False,search_allowed=True)
            a._relay.port=12345  # original mocked real-mode capability, no listener or real key
            g=DshGateway("offline-fixture",fixture_port=a.port,native_text_only=True,natural_access=a)
            h=Host(Assistant(path/"fiction.sqlite3"),dsh=g,dsh_text_only=True)
            driver=Driver(self,rate=44100,ordered=True);driver.device.time=0
            words=iter(["你好叩问","安排一次虚构读书计划"])
            asr=LocalASR(path);kws=LocalKWS(path)
            self.enterContext(patch.object(asr,"validate"))
            self.enterContext(patch.object(kws,"validate"))
            self.enterContext(patch.object(asr,"decode_pcm16",side_effect=lambda pcm:next(words)))
            self.enterContext(patch.object(kws,"find_pcm16",return_value=AcousticWake("你好叩问",.14,.75,.93)))
            s,source=prepare_natural_session(h,asr,kws)
            entered,release,done=Event(),Event(),Event()
            def exchange(owner,request_id,content,admit,*,current,on_progress,**kw):
                try:
                    self.assertTrue(current());self.assertTrue(admit());on_progress("handoff")
                    entered.set();self.assertTrue(release.wait(5))
                    return "虚构旧答复"
                finally:done.set()
            self.enterContext(patch.object(g,"_exchange",side_effect=exchange))
            def view():return source.diagnostic_view()
            def quiet():
                for _ in range(FOLLOW_SILENT_END+5):driver.push(driver.frame(0),missing=True)
            try:
                self.assertTrue(h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
                self.assertTrue(wait(lambda:s.view()["sourceOpened"]))
                quiet();self.assertTrue(wait(lambda:bool(view()["quietGatePasses"])))
                standby=h.snapshot()
                self.assertEqual(standby["continuousVoice"]["status"],"standby")
                driver.utterance(voiced=10,quiet=FOLLOW_SILENT_END+5)
                self.assertTrue(wait(lambda:s.view()["awake"]))
                awake=h.snapshot()
                self.assertEqual(awake["continuousVoice"]["status"],"listening")
                driver.utterance(voiced=12,quiet=FOLLOW_SILENT_END+5)
                self.assertTrue(entered.wait(3))
                self.assertTrue(wait(lambda:s.view()["naturalAcceptedTurns"]==1))
                working=h.snapshot();task=h._dsh_task
                self.assertEqual(working["phase"],"thinking")
                self.assertEqual(working["continuousVoice"]["transcript"],"安排一次虚构读书计划")
                self.assertEqual(working["dshNaturalBudget"]["acceptedTurns"],1)
                self.assertEqual(working["dshNaturalBudget"]["messagesAttempted"],0)
                orig=delegation.revoke
                with patch.object(delegation,"revoke",side_effect=orig if confirmed else lambda *args:False):
                    self.assertEqual(h.command(dict(kind="dsh_stop",taskId=task.task_id,revision=task.revision)),confirmed)
                    if not confirmed:self.assertTrue(s.shutdown_confirmed(2))
                    ended=h.snapshot()
                if confirmed:
                    self.assertEqual((ended["phase"],ended["voice"]["stage"],ended["continuousVoice"]["status"]),
                        ("done","wake","stopped"))
                    self.assertEqual((ended["continuousVoice"]["awake"],ended["continuousVoice"]["listening"]),(False,True))
                    self.assertFalse(driver.device.closed)
                else:
                    self.assertEqual(ended["phase"],"error")
                    self.assertFalse(ended["continuousVoice"]["listening"])
                    self.assertTrue(driver.device.closed)
                release.set();self.assertTrue(done.wait(2))
                self.assertNotIn("dshNaturalBudget",ended)
                fixture=Path(__file__).resolve().parents[1]/"pet/tests/test_pet_split.cjs"
                js=r"""
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),assert=require('node:assert/strict');
const p=process.argv[1],src=fs.readFileSync(p,'utf8'),i=src.indexOf('\ntest(');assert.ok(i>0);
const mod=new Module(p,module);mod.filename=p;mod.paths=Module._nodeModulePaths(path.dirname(p));
mod._compile(src.slice(0,i)+'\nmodule.exports=fixture;',p);
const [standby,awake,working,ended,confirmed]=JSON.parse(fs.readFileSync(0,'utf8'));
const f=mod.exports(),{$,doc}=f;
f.observe(standby);assert.equal(doc.body.dataset.voiceAttention,'standby');assert.match($('small-label').textContent,/本机待命/);
f.observe(awake);assert.equal(doc.body.dataset.voiceAttention,'listening');assert.match($('small-label').textContent,/我在·正在聆听/);
f.observe({...awake,continuousVoice:{...awake.continuousVoice,remainingSeconds:0}});assert.equal(doc.body.dataset.voiceAttention,'');
f.observe({...awake,dshTextReceiver:'local_fixture'});assert.equal(doc.body.dataset.voiceAttention,'');
f.observe(working);
assert.equal(doc.body.dataset.phase,'thinking');assert.equal(doc.body.dataset.voiceAttention,'');
assert.match($('small-label').textContent,/任务进行中/);
assert.equal($('voice-card-text').textContent,'安排一次虚构读书计划');
assert.equal($('voice-card').dataset.localCaption,'true');
assert.equal($('natural-budget-detail').hidden,true);
f.api.openTasks();f.click('task-list-current');assert.equal($('natural-budget-detail').hidden,false);
assert.match($('natural-budget-counts').textContent,/已接纳完整委托 1\/3.*请求尝试 0\/6/);
f.api.close();
f.observe(ended);
assert.equal(doc.body.dataset.voiceAttention,confirmed?'standby':'');
if(confirmed)assert.match($('small-label').textContent,/本机待命/);
assert.equal($('voice-card-text').textContent,'');assert.equal($('natural-budget-detail').hidden,true);
assert.equal(f.commands.length,0);
f.api.forgetObservation();assert.equal(doc.body.dataset.voiceAttention,'');
"""
                run=subprocess.run(["node","-e",js,str(fixture)],input=json.dumps([standby,awake,working,ended,confirmed],ensure_ascii=False),
                              text=True,capture_output=True,timeout=10)
                self.assertEqual(run.returncode,0,run.stderr)
                self.assertEqual(a.report()["messages_attempted"],0)
                self.assertEqual(a.report()["search_attempted"],0)
            finally:
                release.set();s.withdraw();self.assertTrue(s.shutdown_confirmed(3));h.begin_shutdown()
            self.assertEqual(driver.device.names().count("open"),1)
            self.assertEqual(driver.device.names().count("close"),1)
            print("confirmed=%s -> source open/close=1/1; actual Host snapshots standby/awake/thinking/%s; wire=0; DOM commands=0"%
                  (confirmed,"standby" if confirmed else "unknown dark"))

    def test_actual_scripted_source_and_known_stop(self):self.run_owner(True)
    def test_actual_scripted_source_and_unknown_stop(self):self.run_owner(False)

if __name__=="__main__":main()
