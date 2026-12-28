"""Original Host/Capture and exact official ASR, with an explicit private
transport/session-receipt substitute. The production Unix peer is NOT proven.
No actual microphone, external model, official task or UI.
"""
import hashlib,json,os,shutil,signal,socket,subprocess,sys,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.assistant.official_desktop_speech import OfficialDesktopAsrAccess
from desktop.assistant.ordinary_audio_consent import desktop_fixture_approval
from desktop.assistant.ordinary_asr_official import OrdinaryAudioTranscript
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.qa.native_ordinary_cloud_dsh import OrdinaryAudioWorker
from desktop.qa.native_ordinary_direct_audio import prepare_direct_audio_session
from desktop.qa.test_native_ordinary_direct_audio import NativeDirectAudio
from desktop.voice.test_continuous import Driver,wait

class OfficialVoicePair(unittest.TestCase):
    frames=NativeDirectAudio.frames

    def prepare(self,mode,*,synthetic_text=None):
        modules=os.environ.get('XK_VERIFIED_OFFICIAL_SPEECH_MODULES')
        if synthetic_text is None and (not modules or not shutil.which('node')):self.skipTest('verified public official speech modules and Node required')
        root=Path(self.enterContext(TemporaryDirectory(dir='/tmp')))
        # No synthetic process identity may be mistaken for actual Unix peer
        # verification. The cloud cannot create AF_UNIX; use explicit fixture
        # boundaries below, never a production fallback.
        self.link=OfficialDesktopLink(root,'a'*64,SimpleNamespace(pid=-1),fixture=True,voice_preview=True)
        self.owner=object();self.approval=desktop_fixture_approval(self.owner,self.link)
        self.assertIsNotNone(self.approval)
        self.h=CompanionHost(Assistant(root/'synthetic.sqlite3'),dsh=self.link,dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        self.asr_reports=[];self.model_goals=[]
        def exchange(access,snapshot,wav,frames):
            self.assertIs(access._link,self.link)
            self.assertTrue(access._snapshot_current(snapshot))
            self.assertEqual(len(wav),44+frames*960)
            if synthetic_text is not None:
                self.asr_reports.append({"transcript":synthetic_text})
                return OrdinaryAudioTranscript(snapshot,synthetic_text,True)
            script=Path(__file__).with_name('official_speech_provider_probe.mjs').resolve()
            p=subprocess.run([shutil.which('node'),str(script),modules,'scoped_complete' if mode=='complete' else 'scoped_withdraw'],
                input=wav,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=6,check=True,
                env={'PATH':os.environ['PATH']})
            r=json.loads(p.stdout);self.asr_reports.append(r)
            self.assertTrue(r['actualOfficialService'] and r['actualOfficialProvider'] and r['scopedProvider'])
            self.assertEqual((r['ownedPosts'],r['validated'],r['realProvider'],r['device']),(1,1,0,0))
            self.assertEqual(r['frames'],frames)
            if mode!='complete':
                self.assertFalse(r['returned'])
                raise RuntimeError('fixture ASR withdrawn')
            self.assertTrue(r['returned']);self.assertTrue(access._snapshot_current(snapshot))
            return OrdinaryAudioTranscript(snapshot,r['transcript'],True)
        self.enterContext(patch.object(OfficialDesktopAsrAccess,'_exchange',new=exchange))
        def ask(link,owner,request_id,text,admit,*,task_id=None,revision=None,current=None,on_progress=None,**kw):
            self.assertFalse(kw)
            self.assertIs(link,self.link)
            ticket=link._voice_task_ticket
            self.assertIsNotNone(ticket)
            self.assertEqual(ticket.scope,(task_id,revision,request_id))
            self.assertEqual(ticket.goal_hash,hashlib.sha256(text.encode()).hexdigest())
            self.assertEqual(text,self.asr_reports[0]['transcript'])
            self.assertIs(self.source.release_known,True)
            self.assertTrue(current());self.assertTrue(admit());self.assertTrue(current())
            self.model_goals.append(text)
            link.session_id='session-'+'b'*32
            for p in ('handoff','sdk_received','model_step','text_formed'):on_progress(p)
            link.model_posts=1
            return '合成官方会话答复。'
        self.enterContext(patch.object(OfficialDesktopLink,'ask',new=ask))
        self.driver=Driver(self,rate=44100,ordered=True);self.driver.device.time=0.
        self.session,self.source=prepare_direct_audio_session(self.h,self.approval,self.owner)
        self.worker=OrdinaryAudioWorker(self.session,self.source,self.approval,self.owner)
        self.addCleanup(lambda:(self.worker.stop(),self.session.withdraw(),self.session.join(3),self.source.stop(),self.source.join(3)))
        self.worker.start()
        self.assertEqual(self.driver.device.names(),[])
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        self.assertTrue(wait(lambda:self.session.view()['sourceOpened'] and self.session.view()['awake']))
        self.frames([0]*38)
        self.assertTrue(wait(lambda:not self.source.diagnostic_view()['gatePending']))
        self.assertTrue(wait(lambda:self.worker.report()['source_proof_bound']))
        self.frames([0]*6+[3200]*42+[0]*35+[3300]*18+[0]*54)

    def test_original_voice_source_actual_asr_exact_task_and_known_release(self):
        self.prepare('complete')
        self.assertTrue(wait(lambda:self.h._dsh_completed is not None,8),self.worker.report())
        self.assertEqual(self.h._dsh_task.source,'voice')
        self.assertEqual(self.h._dsh_task.goal,'请用一句话形容水面上的月光。')
        self.assertEqual(self.link.model_posts,1)
        self.assertEqual(self.h._reply_source,'dsh_text_reply')
        self.assertIs(self.source.release_known,True)
        self.assertEqual(self.session.view()['ordinaryTaskCaptureRelease'],'known')
        self.assertEqual(self.session.view()['naturalAcceptedTurns'],1)
        self.assertEqual(len(self.asr_reports),1)
        self.assertEqual(len(self.model_goals),1)
        self.assertFalse(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=self.session.capture_view()['captureRevision'])))

    def test_asr_withdraw_exact_source_no_original_task(self):
        self.prepare('withdraw')
        self.assertTrue(wait(lambda:self.worker._done.is_set(),8),self.worker.report())
        self.assertIsNone(self.h._dsh_task);self.assertEqual(self.link.model_posts,0)
        self.assertEqual(len(self.asr_reports),1);self.assertEqual(self.model_goals,[])
        self.assertTrue(self.session.shutdown_confirmed(3));self.assertIs(self.source.release_known,True)

class OfficialVoiceUnknownStop(OfficialVoicePair):
    def run_unknown_stop(self,*,shutdown):
        from desktop.assistant import delegation
        self.prepare('complete')
        self.assertTrue(wait(lambda:self.h._dsh_completed is not None,8),self.worker.report())
        task=self.h._dsh_task
        self.assertIs(self.session._task,task)
        original=delegation.revoke
        calls=[]
        def shared(app,which):
            self.assertIs(which,task);calls.append(which)
            return False if len(calls)==1 else original(app,which)
        payload=dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision)
        with patch.object(delegation,'revoke',side_effect=shared):
            self.assertFalse(self.h.command(payload))
            self.assertIs(self.h._dsh_unknown_stop,task)
            self.assertTrue(self.session.shutdown_confirmed(3))
            self.assertFalse(self.session.view()['listening'])
            self.assertTrue(self.link._cancel.is_set())
            self.assertIs(self.h._dsh_task,task)
            self.assertEqual(self.h.snapshot()['phase'],'error')
            self.assertIn('未能确认',self.h.snapshot()['detail'])
            self.assertEqual(calls,[task])
            if shutdown:
                self.h.begin_shutdown(wait_for_voice=True)
                self.assertEqual(calls,[task])
                self.assertIs(self.h._dsh_task,task)
                self.assertEqual(self.h.snapshot()['phase'],'error')
                self.assertIn('未能确认',self.h.snapshot()['detail'])
            else:
                # A different explicit user's exact Stop remains allowed,
                # not a shutdown retry or a new task/wire call.
                self.assertTrue(self.h.command(payload))
                self.assertEqual(calls,[task,task])
                self.assertIsNone(self.h._dsh_unknown_stop)
                self.assertIsNone(self.h._dsh_task)
            self.assertEqual(len(self.asr_reports),1)
            self.assertEqual(len(self.model_goals),1)

    def test_unknown_official_voice_stop_not_replayed_by_shutdown(self):
        self.run_unknown_stop(shutdown=True)

    def test_unknown_official_voice_stop_different_explicit_retry(self):
        self.run_unknown_stop(shutdown=False)


class OfficialVoiceUnixPair(OfficialVoicePair):
    """Next-stage actual private Unix transport (official session still substitute).

    This environment cannot create AF_UNIX. Explicitly skip only that unavailable
    prerequisite; no fallback in production and no real official account.
    """
    def prepare(self,mode):
        try:
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM):pass
        except PermissionError:self.skipTest('execution environment denies AF_UNIX')
        modules=os.environ.get('XK_VERIFIED_OFFICIAL_SPEECH_MODULES')
        if not modules or not shutil.which('node'):self.skipTest('verified public official speech modules and Node required')
        root=Path(self.enterContext(TemporaryDirectory(dir='/tmp')))
        secret='a'*64
        script=Path(__file__).with_name('official_voice_pair_fixture.mjs').resolve()
        self.proc=subprocess.Popen([sys.executable,'-c','import subprocess,sys;sys.exit(subprocess.call(sys.argv[1:]))',
            shutil.which('node'),str(script),str(root),modules,mode],start_new_session=True,
            env={'PATH':os.environ['PATH'],'KOUWEN_TEST_PAIR_SECRET':secret},stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        def cleanup():
            if self.proc.poll() is None:
                os.killpg(self.proc.pid,signal.SIGTERM);self.proc.wait(4)
            self.proc.stdout.close()
        self.addCleanup(cleanup)
        self.link=OfficialDesktopLink(root,secret,self.proc,fixture=True,voice_preview=True)
        self.owner=object();self.approval=desktop_fixture_approval(self.owner,self.link)
        self.h=CompanionHost(Assistant(root/'synthetic.sqlite3'),dsh=self.link,dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        self.driver=Driver(self,rate=44100,ordered=True);self.driver.device.time=0.
        self.session,self.source=prepare_direct_audio_session(self.h,self.approval,self.owner)
        self.worker=OrdinaryAudioWorker(self.session,self.source,self.approval,self.owner)
        self.addCleanup(lambda:(self.worker.stop(),self.session.withdraw(),self.session.join(3),self.source.stop(),self.source.join(3)))
        self.worker.start()
        self.assertEqual(self.driver.device.names(),[])
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        self.assertTrue(wait(lambda:self.session.view()['sourceOpened'] and self.session.view()['awake']))
        self.frames([0]*38)
        self.assertTrue(wait(lambda:not self.source.diagnostic_view()['gatePending']))
        self.assertTrue(wait(lambda:self.worker.report()['source_proof_bound']))
        self.frames([0]*6+[3200]*42+[0]*35+[3300]*18+[0]*54)

    def test_original_voice_source_actual_asr_exact_task_and_known_release(self):
        self.prepare('complete')
        self.assertTrue(wait(lambda:self.h._dsh_completed is not None,12),self.worker.report())
        self.assertEqual(self.h._dsh_task.source,'voice')
        self.assertEqual(self.h._dsh_task.goal,'请用一句话形容水面上的月光。')
        self.assertEqual(self.link.model_posts,1)
        self.assertEqual(self.h._reply_source,'dsh_text_reply')
        self.assertIs(self.source.release_known,True)
        self.assertEqual(self.session.view()['ordinaryTaskCaptureRelease'],'known')
        self.assertEqual(self.session.view()['naturalAcceptedTurns'],1)
        self.assertEqual(self.proc.wait(5),0)
        self.assertEqual(json.loads(self.proc.stdout.read()),dict(actualASR=1,actualModel=0,officialTaskSubstitute=1,exactGoalHash=True,real=0))

    def test_asr_withdraw_exact_source_no_original_task(self):
        self.prepare('withdraw')
        self.assertTrue(wait(lambda:self.worker._done.is_set(),10),self.worker.report())
        self.assertIsNone(self.h._dsh_task);self.assertEqual(self.link.model_posts,0)
        self.assertEqual(self.proc.wait(5),0)
        self.assertEqual(json.loads(self.proc.stdout.read()),dict(actualASR=1,actualModel=0,officialTaskSubstitute=0,withdrawn=True,real=0))
        self.assertTrue(self.session.shutdown_confirmed(3));self.assertIs(self.source.release_known,True)


class OfficialFinalBoundary(unittest.TestCase):
    """Real ordered-source and Host logic with a synthetic ASR receipt."""
    prepare = OfficialVoicePair.prepare
    frames = NativeDirectAudio.frames

    def start_final(self, decide, *, refuse=False):
        from threading import Event
        self.started, self.release = Event(), Event()
        self.calls = []
        self.reserves = []
        original = OfficialDesktopLink.reserve_voice

        def reserve(link, receipt):
            self.reserves.append(receipt is link._voice_receipt)
            return False if refuse else original(link, receipt)

        def route(host, text):
            self.calls.append((text, host._dsh_speech is None, host.dsh.used))
            self.started.set()
            if not self.release.wait(5):
                raise TimeoutError
            return decide()

        self.enterContext(patch.object(CompanionHost, "_official_final_route", route))
        self.enterContext(patch.object(OfficialDesktopLink, "reserve_voice", reserve))
        self.prepare("complete", synthetic_text="请用一句话形容水面上的月光。")
        self.addCleanup(self.release.set)
        self.assertTrue(self.started.wait(3), self.worker.report())
        self.assertEqual(self.calls, [("请用一句话形容水面上的月光。", True, False)])
        self.assertFalse(self.session.reserve_official_voice(self.calls[0][0], lambda: True))
        self.assertFalse(self.reserves)

    def finish_without_dsh(self):
        self.release.set()
        self.assertTrue(wait(lambda: self.session._turn.final is None))
        self.assertEqual(len(self.calls), 1)
        self.assertFalse(self.reserves)
        self.assertFalse(self.link.used)
        self.assertIsNone(self.link._voice_task_ticket)
        self.assertIsNone(self.h._dsh_speech)
        self.assertIsNone(self.h._dsh_task)
        self.assertFalse(self.model_goals)

    def test_answer_does_not_reserve(self):
        self.start_final(lambda: "A")
        self.finish_without_dsh()

    def test_computer_does_not_reserve(self):
        self.start_final(lambda: "C")
        self.finish_without_dsh()

    def test_invalid_route_never_falls_back(self):
        self.start_final(lambda: "D extra")
        self.finish_without_dsh()

    def test_failed_route_never_falls_back(self):
        def fail():
            raise RuntimeError("fixture decision failed")
        self.start_final(fail)
        self.finish_without_dsh()

    def test_withdraw_during_decision(self):
        self.start_final(lambda: "D")
        self.assertTrue(self.session.withdraw())
        self.finish_without_dsh()

    def test_only_one_exact_reservation(self):
        self.start_final(lambda: "D")
        self.release.set()
        self.assertTrue(wait(lambda: self.h._dsh_completed is not None, 5))
        self.assertEqual(self.reserves, [True])
        self.assertEqual(self.model_goals, [self.calls[0][0]])
        self.assertFalse(self.session.reserve_official_voice(self.calls[0][0], lambda: True))
        self.assertEqual(self.reserves, [True])


    def test_local_stop_precedes_routing(self):
        route = self.enterContext(patch.object(CompanionHost, "_official_final_route"))
        self.prepare("complete", synthetic_text="停止。")
        self.assertTrue(wait(lambda: self.session.view()["status"] == "stopped"))
        route.assert_not_called()
        self.assertFalse(self.link.used)
        self.assertIsNone(self.h._dsh_speech)
        self.assertIsNone(self.h._dsh_task)

    def test_unrelated_task_appearing_during_decision_is_untouched(self):
        self.start_final(lambda: "D")
        other = object()
        with self.h.lock:
            self.h._dsh_task = other
        try:
            self.release.set()
            self.assertTrue(wait(lambda: self.session._turn.final is None))
            self.assertIs(self.h._dsh_task, other)
            self.assertFalse(self.h._dsh_paused)
            self.assertIsNone(self.h._dsh_speech)
            self.assertFalse(self.reserves)
        finally:
            with self.h.lock:
                self.h._dsh_task = None

    def test_rejected_reservation_releases_witness_without_retry(self):
        self.start_final(lambda: "D", refuse=True)
        self.release.set()
        self.assertTrue(wait(lambda: self.session._turn.final is None))
        self.assertEqual(self.reserves, [True])
        self.assertIsNone(self.h._dsh_speech)
        self.assertIsNone(self.h._dsh_task)
        self.assertFalse(self.link.used)
        self.assertFalse(self.model_goals)

    def test_audio_veto_during_decision(self):
        self.start_final(lambda: "D")
        self.approval.veto(self.owner)
        self.finish_without_dsh()


if __name__=='__main__':unittest.main()
