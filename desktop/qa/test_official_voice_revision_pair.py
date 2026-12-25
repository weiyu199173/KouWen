"""Actual 44.1k Capture/VAD and two official ASR fake-receiver calls.

Owned software only. The combined case keeps a real official Agent/Session
first model response held during a second original source onset/final. In
cloud the actual AF_UNIX syscall is denied; explicitly use isolated pipes
and actual HMAC boundary, not a production fallback. No real input device,
customer data, profile or provider call.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from threading import Event,Thread
import json,os,select,shutil,socket,subprocess,time,unittest
from desktop.assistant.ordinary_audio_consent import fixture_approval,revision_fixture_approval
from desktop.assistant.official_desktop_link import _json,_mac
from desktop.assistant.official_voice_revision_pair import RevisionSpeechPair
from desktop.voice.continuous import ContinuousSpeechSource
from desktop.voice.test_continuous import Driver,wait


class RevisionVoicePairFixture(unittest.TestCase):
    def prepare(self,revision=True,*,root=None,task_id=None,bind_capture=True):
        self.root=root if root is not None else Path(self.enterContext(TemporaryDirectory(dir='/tmp')))
        self.driver=Driver(self,rate=44100,ordered=True);self.driver.device.time=0.
        self.owner=object();self.events=[]
        self.approval=revision_fixture_approval(self.owner) if revision else fixture_approval(self.owner,profile='long')
        def opened(token,deadline):return self.source.attend(token)
        def onset(token,ordinal,begin):
            self.events.append((ordinal,self.pair._first_task.veto.is_set() if self.pair and self.pair._first_task else None))
            return True
        self.pair=None
        self.source=ContinuousSpeechSource(decode=None,on_open=opened,on_onset=onset,on_final=lambda *_:self.fail('local decoder not allowed'),
            on_retire=lambda *_:None,on_incomplete=lambda *_:True,read_mode='ordered_pcm',chat_only=True,diagnostics=True,
            ordinary_audio=(self.approval,self.owner))
        self.addCleanup(lambda:(self.source.stop(),self.source.join(3)))
        if revision:
            self.pair=RevisionSpeechPair(self.root,'a'*64,SimpleNamespace(pid=-1),self.approval,self.owner,task_id or 'b'*32,fixture_only=True)
            self.addCleanup(self.pair.reset)
        self.assertEqual(self.driver.device.names(),[])
        self.assertIsNone(self.source.start(authorized=False))
        self.token=self.source.start(authorized=True,seconds=60.)
        self.assertIsNotNone(self.token);self.assertTrue(wait(lambda:self.source._awake))
        self.feed([0]*38)
        if bind_capture:
            self.proof=self.take(lambda:self.source.take_ordinary_audio_proof(self.owner))
            self.grant=self.approval.bind_capture(self.owner,self.proof);self.assertIsNotNone(self.grant)
            self.assertTrue(self.approval.current(self.owner,self.grant))
    def feed(self,values):
        for v in values:self.driver.push(self.driver.frame(v),missing=True)
    def take(self,get,timeout=3):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            x=get()
            if x is not None:return x
            time.sleep(.005)
        self.fail('bounded original source receipt missing: '+str(self.source.diagnostic_view()))
    def final(self,values):
        self.feed(values)
        snap=self.take(lambda:self.source.take_ordinary_audio_snapshot(self.owner,self.proof))
        self.assertTrue(snap.complete);self.assertTrue(self.approval.snapshot_current(self.owner,self.grant,snap))
        return snap
    def first(self):return self.final([0]*6+[3200]*42+[0]*35+[3300]*18+[0]*54)
    def run_while_listening(self,fn,value=0):
        stop=Event()
        def feeder():
            while not stop.wait(.025):self.feed([value])
        t=Thread(target=feeder,daemon=True);t.start()
        try:return fn()
        finally:stop.set();t.join(1)
    def synthetic_receipt(self,req,text):
        # Only local contract tests. The joined positive below actually calls
        # the official provider software with the exact WAV and a 127 receiver.
        import hashlib
        g=req.speech();goal=hashlib.sha256(text.encode()).hexdigest()
        ready={"kind":"speech-ready","nonce":g['nonce'],"requestId":g['requestId'],"protocol":"kouwen-speech-v1",
            "proof":_mac(self.pair.secret,["kouwen-speech-ready-v1",g['nonce'],g['requestId'],g['epoch'],g['ordinal'],g['audioHash']])}
        final={"kind":"speech-final","nonce":g['nonce'],"requestId":g['requestId'],"frames":g['frames'],"audioHash":g['audioHash'],"goalHash":goal,"text":text,
            "proof":_mac(self.pair.secret,["kouwen-speech-final-v1",g['nonce'],g['requestId'],g['audioHash'],goal])}
        return ready,final
    def admit_fixture(self,receipt):
        # Exact internal original-source receipt, but intentionally no original
        # CompanionHost SQLite task transaction in this software slice yet.
        self.assertIs(receipt.request.snapshot.proof,self.proof)
        return self.approval.snapshot_current(self.owner,self.grant,receipt.request.snapshot)
    def accept(self,req,ready,final):
        self.assertTrue(self.pair.accept_ready(req,ready));self.assertFalse(self.pair.accept_ready(req,ready))
        r=self.pair.accept_final(req,final);self.assertIsNotNone(r)
        ticket=self.pair.accept_task(self.owner,r,str(req.revision+4)*24,self.admit_fixture)
        self.assertIsNotNone(ticket);return ticket
    def test_first_accepted_then_second_source_onset_and_two_final_cap(self):
        self.prepare();a=self.first();ra=self.pair.begin_speech(self.owner,self.grant,a);self.assertIsNotNone(ra)
        self.assertIsNone(self.pair.begin_speech(self.owner,self.grant,a))
        t1=self.accept(ra,*self.synthetic_receipt(ra,'虚构甲'))
        self.assertEqual(self.events,[(1,None)]);self.assertTrue(self.pair.task_current(t1))
        self.feed([0]*6+[4000]*20)
        self.assertTrue(wait(lambda:len(self.events)==2));self.assertEqual(self.events[-1],(2,True))
        self.assertFalse(self.pair.task_current(t1));self.assertFalse(self.approval.snapshot_current(self.owner,self.grant,a))
        onset=self.pair.take_onset(self.owner,t1);self.assertEqual(onset['ordinal'],2);self.assertIsNone(self.pair.take_onset(self.owner,t1))
        b=self.final([4000]*40+[0]*54);rb=self.pair.begin_speech(self.owner,self.grant,b);self.assertIsNotNone(rb)
        t2=self.accept(rb,*self.synthetic_receipt(rb,'虚构改乙'))
        self.assertEqual((t1.pair.task_id,t2.pair.task_id),('b'*32,'b'*32));self.assertTrue(self.pair.task_current(t2))
        self.assertEqual((t1.revision,t2.revision),(1,2));self.assertIs(t1.receipt.request.snapshot.proof,t2.receipt.request.snapshot.proof)
        self.assertNotEqual(ra.speech()['audioHash'],rb.speech()['audioHash']);self.assertNotEqual(ra.speech()['nonce'],rb.speech()['nonce'])
        self.feed([0]*6+[3200]*25+[0]*60);self.assertTrue(wait(lambda:self.driver.index==self.driver.scheduled))
        self.assertIsNone(self.source.take_ordinary_audio_snapshot(self.owner,self.proof));self.assertEqual(len(self.events),2)
        self.assertTrue(self.pair.task_current(t2));self.assertEqual(self.pair.report()['attempts'],2)
        self.source.stop();self.assertTrue(self.source.join(2));self.assertTrue(self.source.release_known)
        self.assertTrue(t2.veto.is_set());self.assertFalse(self.pair.task_current(t2));self.assertEqual((self.driver.device.names().count('open'),self.driver.device.names().count('close')),(1,1))
    def test_during_unaccepted_first_asr_new_onset_is_not_a_second_grant(self):
        self.prepare();a=self.first();r=self.pair.begin_speech(self.owner,self.grant,a);self.assertIsNotNone(r)
        self.feed([0]*6+[4000]*15);self.assertTrue(wait(lambda:len(self.events)==2))
        self.assertIsNone(self.pair.accept_final(r,self.synthetic_receipt(r,'旧不可用')[1]));self.assertFalse(self.approval.is_current(self.owner))
        self.assertEqual(self.pair.report()['attempts'],1)
    def test_only_next_onset_partial_does_not_restore_or_send_third(self):
        self.prepare();a=self.first();r=self.pair.begin_speech(self.owner,self.grant,a);t=self.accept(r,*self.synthetic_receipt(r,'虚构甲'))
        # Too short for the actual original minimum VAD utterance.
        self.feed([0]*6+[4400]+[0]*55)
        self.assertTrue(wait(lambda:len(self.events)==2));self.assertTrue(t.veto.is_set())
        self.assertTrue(wait(lambda:self.source.diagnostic_view()['incompleteCount']>=1))
        self.assertIsNone(self.source.take_ordinary_audio_snapshot(self.owner,self.proof));self.assertFalse(self.pair.task_current(t));self.assertEqual(self.pair.report()['attempts'],1)
    def test_bad_final_signature_and_reset_block_further_speech(self):
        self.prepare();a=self.first();r=self.pair.begin_speech(self.owner,self.grant,a)
        ready,final=self.synthetic_receipt(r,'虚构合法')
        self.assertTrue(self.pair.accept_ready(r,ready))
        final['proof']='0'*64
        self.assertIsNone(self.pair.accept_final(r,final));self.assertTrue(self.pair.report()['retired'])
        self.assertIsNone(self.pair.begin_speech(self.owner,self.grant,a));self.assertTrue(self.source.join(3))
        self.assertTrue(self.source.release_known)
    def test_old_one_shot_keeps_original_hard_seal(self):
        self.prepare(revision=False);a=self.first()
        self.feed([0]*6+[4000]*42+[0]*60);self.assertTrue(wait(lambda:self.driver.index==self.driver.scheduled))
        self.assertEqual(len(self.events),1);self.assertTrue(self.approval.snapshot_current(self.owner,self.grant,a))
        self.assertIsNone(self.source.take_ordinary_audio_snapshot(self.owner,self.proof))

    def test_actual_joined_source_two_official_asr_and_same_official_held_correction(self):
        modules=os.environ.get('XK_VERIFIED_OFFICIAL_SPEECH_MODULES');kit=os.environ.get('KOUWEN_ALPHA_FIXTURE');node=shutil.which('node')
        if not modules or not kit or not node:self.skipTest('verified public ASR and alpha.1 controller fixture graphs required')
        self.prepare();self.assertEqual((self.approval.max_attempts,self.approval.max_upload_frames,self.approval.max_rounded_seconds),(2,1332,40))
        script=Path(__file__).with_name('official_revision_speech_fixture.mjs').resolve()
        model=Path(__file__).resolve().parents[2]/'packages/dsh-companion-bridge/experiments/revision-runtime/actual-runtime.mjs'
        def recognize(req,previous=None,onset=None):
            env={"PATH":os.environ['PATH'],"KOUWEN_TEST_PAIR_SECRET":self.pair.secret}
            packet={"speech":req.offer()} if previous is None else {"speech":req.offer(),"first":previous,"onset":onset}
            proc=self.run_while_listening(lambda:subprocess.run([node,str(script),modules],input=_json(packet)+b'\n'+req.wav,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=9,env=env))
            self.assertEqual(proc.returncode,0,proc.stdout.decode('utf-8',errors='replace'))
            report=json.loads(proc.stdout);r=report['report'];self.assertTrue(r['actualOfficialService'] and r['actualOfficialProvider'] and r['actualArtifactCodeMatches'])
            self.assertEqual((r['ownedPosts'],r['validated'],r['realProvider'],r['device']),(1,1,0,0));self.assertEqual(r['frames'],req.speech()['frames'])
            ticket=self.accept(req,report['ready'],report['final'])
            return ticket,{"speech":req.offer(),"final":report['final'],"task":ticket.offer()}
        a=self.first();ra=self.pair.begin_speech(self.owner,self.grant,a);self.assertIsNotNone(ra)
        t1,first=recognize(ra)
        env={'PATH':os.environ['PATH'],'KOUWEN_ALPHA_FIXTURE':kit,'KOUWEN_JOINED_PIPE':'1'}
        proc=subprocess.Popen([node,'--experimental-transform-types',str(model)],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        def clean():
            if proc.poll() is None:proc.terminate();proc.wait(4)
            for f in (proc.stdin,proc.stdout,proc.stderr):f.close()
        self.addCleanup(clean)
        def write(record):proc.stdin.write(_json(record)+b'\n');proc.stdin.flush()
        def read(value=0):
            def line():
                if not select.select([proc.stdout],[],[],8)[0]:self.fail('owned official model fixture receipt timeout')
                raw=proc.stdout.readline(24576)
                if not raw:self.fail('owned fixture failed: '+proc.stderr.read(4096).decode('utf-8',errors='replace'))
                return json.loads(raw)
            return self.run_while_listening(line,value)
        write({"kind":"first",**first})
        held=read();self.assertEqual(held,dict(kind='first-held',actualOfficial=True,posts=1,cancels=0,revision=1))
        # The real official SDK first model is now held by its private 127
        # receiver. Only the actual second capture onset can retire revision1.
        self.feed([0]*6+[4100]*20);self.assertTrue(wait(lambda:t1.veto.is_set()))
        self.assertEqual(self.events[-1],(2,True));self.assertFalse(self.pair.task_current(t1))
        onset=self.pair.take_onset(self.owner,t1);self.assertIsNotNone(onset)
        write({"kind":"onset","onset":onset});self.assertEqual(read(4100),dict(kind='onset-accepted',oldVeto=True,posts=1,cancels=0))
        b=self.final([4100]*40+[0]*54);rb=self.pair.begin_speech(self.owner,self.grant,b);self.assertIsNotNone(rb)
        t2,second=recognize(rb,first,onset)
        self.assertNotEqual(t1.receipt.goal_hash,t2.receipt.goal_hash);self.assertEqual((t1.revision,t2.revision),(1,2))
        write({"kind":"second",**second});done=read();self.assertEqual(done,dict(kind='done',actualOfficial=True,authenticatedVoiceFinals=2,
            sameOfficialSession=True,posts=2,cancels=1,streams=2,knownOldTerminal=True,latestPublished=True,oldLatePublished=False,terminalTurns=2,
            realProvider=0,device=0,blockedExternal=0))
        self.assertEqual(proc.wait(4),0);self.assertTrue(self.pair.task_current(t2));self.assertFalse(self.pair.task_current(t1))
        self.assertEqual(self.pair.report()['attempts'],2);self.assertEqual(self.driver.device.names().count('open'),1)
        self.source.stop();self.assertTrue(self.source.join(2));self.assertTrue(self.source.release_known)
        self.assertEqual(self.driver.device.names().count('close'),1)
        print(json.dumps({'actualJoined':True,'asrOwnedPosts':2,'captureOpenClose':[1,1],**done},ensure_ascii=False))

if __name__=='__main__':unittest.main()
