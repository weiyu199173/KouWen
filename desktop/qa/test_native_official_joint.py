"""Actual original Host/SQLite/private receipt with fake native peers only."""
import hashlib,json,os,queue,socket,threading,time,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from desktop.assistant import Assistant,task_history,delegation
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac,_json
from desktop.assistant.official_desktop_speech import OfficialDesktopAsrAccess
from desktop.assistant.ordinary_audio_consent import desktop_fixture_approval
from desktop.assistant.ordinary_asr_official import OrdinaryAudioTranscript
from desktop.assistant.test_official_session_history import Peer
from desktop.qa.native_official_joint import JointCompanionHost
from desktop.qa.native_ordinary_cloud_dsh import OrdinaryAudioWorker
from desktop.voice.test_continuous import Driver,wait
from desktop.qa.test_native_ordinary_direct_audio import NativeDirectAudio


class JointPeer(Peer):
    def __init__(self,arm,mode,secret,session):
        self.arm,self.mode,self.session=arm,mode,session
        self.incoming=queue.Queue();self.closed=threading.Event();self.created=threading.Event()
        self.base={k:arm[k] for k in ("taskId","revision","requestId")}
        self.frame(dict(kind="ready",**self.base,nonce=arm["nonce"],protocol="kouwen-text-v2",
            proof=_mac(secret,["kouwen-ready-v2",arm["nonce"],arm["taskId"],arm["revision"],arm["requestId"]])))
    def sendall(self,body):
        goal=json.loads(body)
        assert goal["kind"]=="goal" and goal["nonce"]==self.arm["nonce"]
        assert hashlib.sha256(goal["goal"].encode()).hexdigest()==self.arm["goalHash"]
        self.goal=goal["goal"]
        self.frame(dict(kind="session",**self.base,sessionId=self.session));self.created.set()
        if self.mode=="unknown":self.incoming.put(b"")
        else:
            self.frame(dict(kind="progress",**self.base,sessionId=self.session,stage="input_accepted"))
            self.frame(dict(kind="progress",**self.base,sessionId=self.session,stage="model_step"))
            self.frame(dict(kind="answer",**self.base,sessionId=self.session,text="fictional answer",
                actualTerminal=True,queueIdleKnown=True,modelPosts=1))


class JointListener:
    def __init__(self,link,session,mode):
        self.link,self.session,self.mode=link,session,mode;self.peer=None
    def bind(self,path):Path(path).touch()
    def listen(self,_):pass
    def settimeout(self,_):pass
    def accept(self):
        arm=json.loads((self.link.root/"grant.json").read_bytes())
        self.peer=JointPeer(arm,self.mode,self.link.secret,self.session)
        return self.peer,None
    def shutdown(self,_):pass
    def close(self):pass


class JointHostTest(unittest.TestCase):
    frames=NativeDirectAudio.frames
    def prepare(self,mode="known"):
        root=Path(self.enterContext(TemporaryDirectory())).resolve()
        process=SimpleNamespace(pid=-1)
        links=[]
        for n,s,voice in (("1","a",False),("2","b",True)):
            pair=root/("kouwen-dsh-"+n*32);pair.mkdir(mode=0o700)
            links.append(OfficialDesktopLink(pair,s*64,process,fixture=True,voice_preview=voice))
        self.text,self.voice=links
        self.host=JointCompanionHost(Assistant(root/"fiction.sqlite3"),text_link=self.text,voice_link=self.voice,
            epoch="3"*32,dsh_project_name="fiction")
        self.addCleanup(self.host.begin_shutdown)
        self.listeners=[JointListener(self.text,"session-"+"4"*32,mode),JointListener(self.voice,"session-"+"5"*32,"known")]
        queue_ = iter(self.listeners)
        self.enterContext(patch("desktop.assistant.official_desktop_link.socket.socket",side_effect=lambda *a,**k:next(queue_)))
        for link,listener in zip(links,self.listeners):
            self.enterContext(patch.object(link,"_same_peer",side_effect=lambda p,l=listener:p is l.peer and not p.closed.is_set()))
        self.assertFalse(self.host.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertIsNone(self.host.text_completion())
        self.assertTrue(self.host.command(dict(kind="text",text="fictional typed question")))
        self.assertTrue(wait(lambda:self.host._local_reply is None and self.host.phase in ("done","error"),5))

    def test_two_exact_tasks_original_host_source_and_distinct_receipts(self):
        self.prepare()
        proof=self.host.text_completion();self.assertIsNotNone(proof)
        old=self.host._dsh_completed
        marker=self.host.second_slot_handoff(proof)
        self.assertEqual(marker["proof"],_mac(self.text.secret,[marker[k] for k in marker if k!="proof"]))
        self.assertEqual(self.host.snapshot()["officialJointPreview"]["voiceState"],"waiting_text")
        self.assertTrue(self.host.publish_second_slot_handoff(proof))
        self.assertEqual(self.host.snapshot()["officialJointPreview"]["voiceState"],"waiting_voice")
        self.assertFalse(self.host.publish_second_slot_handoff(proof))
        self.assertEqual(json.loads((self.text.root/"joint-handoff.json").read_bytes()),marker)
        self.assertFalse(self.host.command(dict(kind="text",text="do not replay")))
        self.assertFalse(self.host.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        owner=object();approval=desktop_fixture_approval(owner,self.voice)
        self.assertIsNone(self.host.activate_voice(proof,approval,owner)) # no signed ready
        # Explicit controlled official ready receipt, not a real App or provider.
        status={"kind":"speech-provider-status","ready":True,"proof":_mac(self.voice.secret,["kouwen-speech-provider-status-v1",True])}
        p=self.voice.root/"speech-provider-status.json";p.write_bytes(_json(status));p.chmod(0o600)
        self.driver=Driver(self,rate=44100,ordered=True);self.driver.device.time=0.
        self.session,self.source=self.host.activate_voice(proof,approval,owner)
        self.assertIsNone(self.host.text_completion())
        view=self.host.snapshot()
        self.assertEqual(view["phase"],"idle")
        self.assertEqual(view["officialJointPreview"]["voiceState"],"ready")
        self.assertIs(view["officialJointPreview"]["voiceAvailable"],True)
        self.assertIs(view["voice"]["captureOpenAllowed"],True)
        self.assertEqual(view["voice"]["captureOpenReason"],"ready")
        self.assertFalse(self.host.command(dict(kind="text",text="no third task")))
        reports=[]
        def exchange(access,snapshot,wav,frames):
            self.assertIs(access._link,self.voice);self.assertTrue(access._snapshot_current(snapshot))
            self.assertEqual(len(wav),44+frames*960);reports.append(frames)
            return OrdinaryAudioTranscript(snapshot,"fictional spoken question",True)
        self.enterContext(patch.object(OfficialDesktopAsrAccess,"_exchange",new=exchange))
        self.worker=OrdinaryAudioWorker(self.session,self.source,approval,owner)
        self.addCleanup(lambda:(self.worker.stop(),self.session.withdraw(),self.session.join(3),self.source.stop(),self.source.join(3)))
        self.worker.start()
        self.assertEqual(self.driver.device.names(),[])
        self.assertTrue(self.host.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertTrue(wait(lambda:self.session.view()["sourceOpened"] and self.session.view()["awake"]))
        view=self.host.snapshot()
        self.assertEqual(view["officialJointPreview"]["voiceState"],"active")
        self.assertIs(view["voice"]["captureOpenAllowed"],False)
        self.frames([0]*38);self.assertTrue(wait(lambda:not self.source.diagnostic_view()["gatePending"]))
        self.assertTrue(wait(lambda:self.worker.report()["source_proof_bound"]))
        self.frames([0]*6+[3200]*42+[0]*35+[3300]*18+[0]*54)
        self.assertTrue(wait(lambda:self.host._dsh_completed is not None and self.host._dsh_completed is not old,8),self.worker.report())
        new=self.host._dsh_completed
        self.assertNotEqual(old.task_id,new.task_id);self.assertEqual((old.revision,new.revision),(1,1))
        self.assertEqual((old.source,new.source),("text","voice"))
        self.assertEqual((self.text.model_posts,self.voice.model_posts),(1,1))
        self.assertEqual(len(reports),1);self.assertIs(self.source.release_known,True)
        self.assertEqual(self.text.session_id,"session-"+"4"*32)
        self.assertEqual(self.voice.session_id,"session-"+"5"*32)
        # _dsh_completed is set before the terminal history write under
        # Host.lock. Read only after the actual publisher has released it.
        with self.host.lock:
            page=task_history.list_recent(self.host.assistant,self.host.dsh_project)
        self.assertEqual({r["status"] for r in page["records"]},{"reply"})
        self.assertEqual(len(page["records"]),2)
        view=self.host.snapshot()
        self.assertIs(view["voice"]["captureOpenAllowed"],False)
        self.assertIs(view["officialJointPreview"]["voiceAvailable"],False)

    def test_known_first_reply_but_unknown_local_release_never_repeats_or_activates(self):
        self.prepare()
        proof=self.host.text_completion();self.assertIsNotNone(proof)
        task=self.host._dsh_completed
        self.assertTrue(self.host.publish_second_slot_handoff(proof))
        owner=object();approval=desktop_fixture_approval(owner,self.voice)
        status={"kind":"speech-provider-status","ready":True,"proof":_mac(self.voice.secret,["kouwen-speech-provider-status-v1",True])}
        p=self.voice.root/"speech-provider-status.json";p.write_bytes(_json(status));p.chmod(0o600)
        original=delegation.revoke;calls=[]
        def revoke(app,which):
            calls.append(which)
            return False if len(calls)==1 else original(app,which)
        with patch.object(delegation,"revoke",side_effect=revoke):
            self.assertIsNone(self.host.activate_voice(proof,approval,owner))
            self.assertEqual(self.host.snapshot()["officialJointPreview"]["reason"],"handoff_unknown")
            self.assertIs(self.host._dsh_unknown_stop,task)
            self.assertIs(self.host._dsh_task,task)
            self.assertIsNone(self.host._continuous_voice)
            self.assertFalse(self.voice.used)
            self.assertFalse(self.host.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
            self.assertIsNone(self.host.second_slot_handoff(proof))
            self.host.begin_shutdown()
            self.assertEqual(calls,[task])
        self.assertEqual(self.voice.model_posts,0)

    def test_unknown_explicit_stop_of_text_slot_never_replayed_at_shutdown(self):
        self.prepare()
        task=self.host._dsh_completed
        calls=[]
        original=delegation.revoke
        def revoke(app,which):
            calls.append(which)
            return False if len(calls)==1 else original(app,which)
        with patch.object(delegation,"revoke",side_effect=revoke):
            self.assertFalse(self.host.command(dict(kind="dsh_stop",taskId=task.task_id,revision=task.revision)))
            self.assertIs(self.host._dsh_unknown_stop,task)
            self.assertIsNone(self.host.text_completion())
            self.host.begin_shutdown()
            self.assertEqual(calls,[task])
        self.assertFalse(self.voice.used)

    def test_unknown_first_slot_never_exposes_second(self):
        self.prepare("unknown")
        self.assertEqual(self.host.phase,"error")
        self.assertIsNone(self.host.text_completion())
        self.assertIsNone(self.host.second_slot_handoff(None))
        self.assertFalse(self.voice.used)
        self.assertFalse(self.host.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertFalse(self.host.command(dict(kind="text",text="not a retry")))
        self.assertEqual(self.voice.model_posts,0)

if __name__=="__main__":unittest.main()
