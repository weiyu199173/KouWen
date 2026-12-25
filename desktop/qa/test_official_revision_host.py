"""Original trusted Host/SQLite + exact original source + actual official
controller. Explicit private synthetic pipe, no Unix/device/provider claim.
"""
import json,os,select,shutil,sqlite3,subprocess,time
from pathlib import Path
from threading import Event,Lock,current_thread
from tempfile import TemporaryDirectory
from unittest.mock import patch

from desktop.assistant import Assistant,delegation
from desktop.assistant.official_desktop_link import _json
from desktop.assistant.official_revision_host import OfficialRevisionDesktopLink,RevisionHostBinding
from desktop.assistant.official_revision_worker import RevisionVoiceWorker
from desktop.host import Host
from desktop.qa.test_official_voice_revision_pair import RevisionVoicePairFixture
from desktop.voice.test_continuous import wait


class _OwnedPipeTransport:
    def __init__(self,case,node,model,kit):
        self.case=case;self.closed=Event();self.held=Event();self.first_record=None;self.onset_record=None;self.aggregate=None
        self._io=Lock()
        self.proc=subprocess.Popen([node,'--experimental-transform-types',str(model)],env={'PATH':os.environ['PATH'],
            'KOUWEN_ALPHA_FIXTURE':kit,'KOUWEN_JOINED_PIPE':'1','KOUWEN_JOINED_HOST':'1'},bufsize=0,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        case.addCleanup(self.cleanup)
    def write(self,record):
        if self.closed.is_set():raise RuntimeError('Owned channel retired')
        self.proc.stdin.write(_json(record)+b'\n');self.proc.stdin.flush()
    def read(self):
        if not select.select([self.proc.stdout],[],[],9)[0]:raise RuntimeError('Owned channel timed out')
        raw=self.proc.stdout.readline(24576)
        if not raw:raise RuntimeError('Owned channel closed')
        return json.loads(raw)
    def submit(self,t,current,progress,bind_session):
        rec={"speech":t.receipt.request.offer(),"final":t.receipt.final(),"task":t.offer()}
        with self._io:
            if not current():return None
            self.write({"kind":"first" if t.revision==1 else "second",**rec})
            progress('handoff')
            r=self.read()
            if t.revision==1:
                assert bind_session(r.pop('sessionId',None))
                assert r==dict(kind='first-held',actualOfficial=True,posts=1,cancels=0,revision=1)
                self.first_record=rec
                progress('sdk_received');progress('model_step');self.held.set()
            else:
                assert r['kind']=='answer' and bind_session(r['sessionId'])
                progress('sdk_received');progress('model_step')
                self.aggregate=self.read()
                return r['result']
        while current() and not self.closed.wait(.01):
            if self.proc.poll() is not None:
                t.pair.reset();raise RuntimeError("Owned pipe disconnected; effect unknown")
        return None
    def onset(self,offer):
        with self._io:
            self.write({'kind':'onset','onset':offer});r=self.read()
            if r!=dict(kind='onset-accepted',oldVeto=True,posts=1,cancels=0):return False
            self.onset_record=offer;return True
    def close(self):self.closed.set()
    def cleanup(self):
        self.closed.set()
        if self.proc.poll() is None:self.proc.terminate();self.proc.wait(4)
        for f in (self.proc.stdin,self.proc.stdout,self.proc.stderr):f.close()


class RevisionOriginalHost(RevisionVoicePairFixture):
    # Only the new focused methods are run from this inherited fixture.
    def prepare_host(self,*,bind_capture=True):
        self.modules=os.environ.get('XK_VERIFIED_OFFICIAL_SPEECH_MODULES')
        kit=os.environ.get('KOUWEN_ALPHA_FIXTURE');self.node=shutil.which('node')
        if not self.modules or not kit or not self.node:self.skipTest('verified actual official modules required')
        root=Path(self.enterContext(TemporaryDirectory(dir='/tmp')))
        profile=Assistant(root/'synthetic.sqlite3')
        reservation=delegation.reserve_revision_voice_root(profile,None)
        self.prepare(root=root,task_id=reservation.task_id,bind_capture=bind_capture)
        model=Path(__file__).resolve().parents[2]/'packages/dsh-companion-bridge/experiments/revision-runtime/actual-runtime.mjs'
        self.transport=_OwnedPipeTransport(self,self.node,model,kit)
        self.link=OfficialRevisionDesktopLink(self.pair,self.transport,fixture_only=True)
        self.h=Host(profile,dsh=self.link,dsh_text_only=True)
        self.binding=RevisionHostBinding(self.h,reservation,self.link,fixture_only=True)
        self.addCleanup(self.h.begin_shutdown)
        self.profile=profile;self.asr_posts=0
    def recognize(self,snapshot):
        req=self.pair.begin_speech(self.owner,self.grant,snapshot);self.assertIsNotNone(req)
        return self.exchange(req)
    def exchange(self,req,*,keep_feeding=True):
        script=Path(__file__).with_name('official_revision_speech_fixture.mjs').resolve()
        env={'PATH':os.environ['PATH'],'KOUWEN_TEST_PAIR_SECRET':self.pair.secret}
        packet={'speech':req.offer()}
        if req.revision==2:packet.update(first=self.transport.first_record,onset=self.transport.onset_record)
        action=lambda:subprocess.run([self.node,str(script),self.modules],input=_json(packet)+b'\n'+req.wav,
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=9,env=env)
        p=self.run_while_listening(action) if keep_feeding else action()
        self.assertEqual(p.returncode,0,p.stdout.decode(errors='replace'))
        r=json.loads(p.stdout);self.assertTrue(r['report']['actualOfficialService'] and r['report']['actualOfficialProvider'])
        self.assertEqual((r['report']['ownedPosts'],r['report']['validated'],r['report']['realProvider'],r['report']['device']),(1,1,0,0))
        self.asr_posts+=1
        self.assertTrue(self.pair.accept_ready(req,r['ready']))
        receipt=self.pair.accept_final(req,r['final']);self.assertIsNotNone(receipt)
        return receipt
    def rows(self):
        with sqlite3.connect(self.profile.path) as c:
            return c.execute('SELECT revision,status,text_events FROM observed_dsh_turn ORDER BY revision').fetchall()
    def first_held(self):
        self.prepare_host();r=self.recognize(self.first())
        self.assertTrue(self.binding.submit(r),self.h.detail)
        self.assertTrue(self.run_while_listening(lambda:self.transport.held.wait(9)),self.h.detail)
        self.assertEqual(self.h._dsh_task.goal,r.text)
        return self.h._dsh_task
    def test_actual_original_host_two_revisions_same_official_session(self):
        old=self.first_held();sid=self.link.session_id
        self.feed([0]*6+[4100]*20)
        self.assertTrue(wait(lambda:self.binding._ticket.veto.is_set()))
        self.assertTrue(self.run_while_listening(self.binding.onset,4100),self.h.detail)
        self.assertTrue(delegation.revision_pause_confirmed(self.profile,old))
        self.assertEqual(self.rows()[0][0:2],(1,'withdrawn'))
        r=self.recognize(self.final([4100]*40+[0]*54))
        self.assertTrue(self.binding.submit(r),self.h.detail)
        self.assertTrue(self.run_while_listening(lambda:wait(lambda:self.h._dsh_completed is not None,9)),self.h.detail)
        task=self.h._dsh_task;self.assertEqual((task.task_id,task.revision,task.original_goal,task.goal),(old.task_id,2,old.goal,r.text))
        self.assertEqual(self.link.session_id,sid)
        self.assertEqual(self.h._reply_source,'dsh_text_reply')
        with self.h.lock:pass
        rows=self.rows();self.assertEqual([x[:2] for x in rows],[(1,'withdrawn'),(2,'reply')])
        self.assertEqual(json.loads(rows[1][2]),['accepted','handoff','sdk_received','model_step','text_formed','reply'])
        self.assertEqual(self.transport.aggregate['posts'],2);self.assertEqual(self.transport.aggregate['cancels'],1)
        self.assertEqual(self.asr_posts,2);self.assertEqual(self.transport.proc.wait(4),0)
        self.assertTrue(self.h.command({'kind':'dsh_stop','taskId':task.task_id,'revision':task.revision}))
        self.assertTrue(self.source.join(3));self.assertTrue(self.source.release_known)
        self.assertEqual((self.driver.device.names().count('open'),self.driver.device.names().count('close')),(1,1))
        print(json.dumps({'actualOriginalHost':True,'sqliteRevisions':[1,2],'oldWithdrawn':True,'latestReply':True,
            'sameOfficialSession':True,'asrOwnedPosts':self.asr_posts,'captureOpenClose':[1,1],
            **self.transport.aggregate},ensure_ascii=False))
    def test_actual_original_host_unknown_stop_not_replayed(self):
        task=self.first_held();prior=delegation.revoke;calls=[]
        def revoke(app,exact_task):
            self.assertIs(exact_task,task);calls.append(exact_task)
            return False if len(calls)==1 else prior(app,exact_task)
        with patch.object(delegation,'revoke',side_effect=revoke):
            self.assertFalse(self.h.command({'kind':'dsh_stop','taskId':task.task_id,'revision':task.revision}))
            self.assertIs(self.h._dsh_unknown_stop,task)
            self.assertTrue(self.source.join(3));self.assertTrue(self.source.release_known)
            self.h.begin_shutdown();self.assertEqual(calls,[task])
            self.assertIs(self.h._dsh_task,task)

    def test_original_worker_two_actual_finals_same_root(self):
        self.prepare_host(bind_capture=False)
        worker=RevisionVoiceWorker(self.source,self.binding,fixture_only=True,fixture_exchange=lambda r:self.exchange(r,keep_feeding=False))
        self.addCleanup(worker.stop);self.assertTrue(worker.start())
        self.assertTrue(wait(lambda:self.approval._grant is not None))
        self.feed([0]*6+[3200]*42+[0]*35+[3300]*18+[0]*54)
        self.assertTrue(self.run_while_listening(lambda:self.transport.held.wait(9)),self.h.detail)
        old=self.h._dsh_task
        self.feed([0]*6+[4100]*20)
        self.assertTrue(self.run_while_listening(lambda:wait(lambda:self.binding._onset_witness is not None,5),4100))
        self.assertEqual(worker.accepted,1)
        self.feed([4100]*40+[0]*54)
        self.assertTrue(self.run_while_listening(lambda:wait(lambda:self.h._dsh_completed is not None,9)),self.h.detail)
        self.assertEqual(worker.accepted,2);self.assertEqual(self.asr_posts,2)
        self.assertIsNone(worker.failure)
        task=self.h._dsh_task;self.assertEqual((task.task_id,task.revision),(old.task_id,2))
        # Host publishes _dsh_completed and then persists progress under
        # its same lock; wait for that original transaction boundary.
        with self.h.lock:pass
        self.assertEqual([x[:2] for x in self.rows()],[(1,'withdrawn'),(2,'reply')])
        self.assertEqual(self.transport.proc.wait(4),0)
        worker.stop();self.assertTrue(worker.done.wait(3));self.assertTrue(self.source.join(3));self.assertTrue(self.source.release_known)

    def test_owned_pipe_disconnect_preserves_unconfirmed_original_task(self):
        task=self.first_held()
        self.transport.proc.terminate();self.transport.proc.wait(4)
        self.assertTrue(wait(lambda:self.h._local_reply is None,4))
        with self.h.lock:pass # same actual Host locks phase + observation write
        self.assertIs(self.h._dsh_task,task)
        self.assertEqual(self.h.phase,'error')
        self.assertEqual(self.rows()[0][0:2],(1,'failed'))
        self.assertIn('未确认',self.h.detail)
        self.assertEqual(self.asr_posts,1)
        self.assertFalse(self.pair._alive())
        self.assertTrue(self.source.join(3));self.assertTrue(self.source.release_known)

    def test_actual_old_reader_serializes_with_original_onset_pause(self):
        self.prepare_host(bind_capture=False)
        worker=RevisionVoiceWorker(self.source,self.binding,fixture_only=True,fixture_exchange=lambda r:self.exchange(r,keep_feeding=False))
        self.addCleanup(worker.stop);self.assertTrue(worker.start())
        self.assertTrue(wait(lambda:self.approval._grant is not None))
        self.feed([0]*6+[3200]*42+[0]*35+[3300]*18+[0]*54)
        self.assertTrue(self.run_while_listening(lambda:self.transport.held.wait(9)),self.h.detail)
        old=self.h._dsh_task;entered=Event();release=Event();once=Event()
        self.addCleanup(release.set)
        prior=delegation.current
        def held_real_read(app,task):
            if task is old and current_thread().name=='xk-dsh' and not once.is_set():
                once.set()
                # A real open zero-wait SQLite read transaction from the
                # original ask's wire_current; not a substitute pause/revise.
                with delegation._db(app) as (db,_,__):
                    valid=delegation.current_in(app,db,task)
                    entered.set();self.assertTrue(release.wait(2))
                    return valid
            return prior(app,task)
        with patch.object(delegation,'current',side_effect=held_real_read):
            self.assertTrue(entered.wait(2))
            self.feed([0]*6+[4100]*20)
            self.assertTrue(wait(lambda:self.binding._ticket.veto.is_set()))
            # The actual source veto is immediate, even while the original
            # SQLite read is held. New durable pause must wait for that local
            # read to finish; do not increase DB busy timeout or retry writes.
            self.assertFalse(wait(lambda:self.binding._onset_witness is not None or worker.failure is not None,.25))
            release.set()
            self.assertTrue(self.run_while_listening(lambda:wait(lambda:self.binding._onset_witness is not None,5),4100),self.h.detail)
        self.assertEqual(self.rows()[0][0:2],(1,'withdrawn'))
        self.feed([4100]*40+[0]*54)
        self.assertTrue(self.run_while_listening(lambda:wait(lambda:self.h._dsh_completed is not None,9)),self.h.detail)
        with self.h.lock:pass
        self.assertEqual([x[:2] for x in self.rows()],[(1,'withdrawn'),(2,'reply')])
        worker.stop();self.assertTrue(worker.done.wait(3));self.assertTrue(self.source.join(3));self.assertTrue(self.source.release_known)

    def test_exact_committed_but_unbound_unknown_stop_not_replayed(self):
        self.prepare_host();receipt=self.recognize(self.first())
        original_bind=self.binding.bind_admitted
        def retire_before_bind(task,turn):
            self.source.stop()
            return original_bind(task,turn)
        with patch.object(self.binding,'bind_admitted',side_effect=retire_before_bind):
            self.assertFalse(self.binding.submit(receipt))
        task=self.h._dsh_task
        self.assertIsNotNone(task);self.assertIs(self.binding._committed_task,task)
        self.assertIsNone(self.binding._task);self.assertIsNone(self.binding._ticket)
        self.assertTrue(self.source.join(3));self.assertTrue(self.source.release_known)
        self.assertEqual(self.rows()[0][0:2],(1,'failed'))
        self.assertFalse(self.transport.held.is_set());self.assertIsNone(self.link.session_id)
        prior=delegation.revoke;calls=[]
        def revoke(app,exact):
            self.assertIs(exact,task);calls.append(exact)
            return False if len(calls)==1 else prior(app,exact)
        with patch.object(delegation,'revoke',side_effect=revoke):
            self.assertFalse(self.h.command({'kind':'dsh_stop','taskId':task.task_id,'revision':task.revision}))
            self.assertIs(self.h._dsh_unknown_stop,task)
            self.h.begin_shutdown()
            self.assertEqual(calls,[task])
            self.assertIs(self.h._dsh_task,task);self.assertEqual(self.h.phase,'error')
