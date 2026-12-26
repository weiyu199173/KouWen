"""Actual upstream Brain instant/dynamic protocol + original native pipe and SQLite.

The native peer is the existing fictional protected-screen QA worker, not an
actual device. External network is denied; use only owned loopback Brain. The
original instant command code runs, not a second planner or hardcoded action.
"""
import socket, sqlite3, threading, time, unittest
from unittest.mock import patch

import importlib.util
if importlib.util.find_spec("freefall") is None:
    raise unittest.SkipTest("exact original Freefall runtime not installed")

from freefall.config import Config

from desktop.assistant import delegation
from desktop.assistant.freefall_brain import FreefallOwnedBrain
from .freefall_brain_client import FreefallDesktopAsk
from .test_full_desktop import NativeDesktopTest


class OriginalNativeBrainTest(unittest.TestCase):
    # Reuse actual native worker, temporary original Assistant and SQLite
    # receipt tests without inheriting the original entire test suite.
    setUp=NativeDesktopTest.setUp

    def setup_brain(self,provider='fake:demo'):
        self.external=[]
        old=socket.socket.connect;oldex=socket.socket.connect_ex
        def permit(sock,addr,fn):
            if (sock.family==socket.AF_INET and addr[0]=='127.0.0.1') or sock.family==socket.AF_UNIX:
                return fn(sock,addr)
            self.external.append('nonlocal');raise AssertionError('external unavailable in offline test')
        a=patch.object(socket.socket,'connect',lambda sock,addr:permit(sock,addr,old));a.start();self.addCleanup(a.stop)
        b=patch.object(socket.socket,'connect_ex',lambda sock,addr:permit(sock,addr,oldex));b.start();self.addCleanup(b.stop)
        brain=FreefallOwnedBrain(Config(provider=provider,decider='local',stt='off'))
        self.addCleanup(brain.close)
        return brain

    def test_original_instant_scroll_native_receipt_new_frame_and_second_task(self):
        brain=self.setup_brain()
        cap,workers,confirm,policy,_,actions=NativeDesktopTest.construct(self)
        events=[];recipients=[];sessions=[]
        def bind(app,task,stop,current):
            session=brain.new_session(current);sessions.append(session)
            def approved(created,live):
                recipients.append(created.get('provider'))
                return live() and created.get('provider')=='fake:demo'
            return FreefallDesktopAsk(session,task,stop,current,recipient_current=approved,on_event=events.append)
        cap._ask_factory=bind
        for goal in ('scroll down','scroll up'):
            task=delegation.start(self.app,'fictional',goal)
            result=cap.run(self.app,task,threading.Event(),progress=lambda s:True)
            with sqlite3.connect(self.app.path) as db:
                ledger=db.execute('SELECT state FROM visual_input_receipt WHERE task_id=?',(task.task_id,)).fetchall()
            self.assertEqual(result.receipts,('submitted',),(goal,result,actions,cap.setup_diagnostic(),ledger))
            self.assertEqual(ledger,[('submitted',)])
            self.assertTrue(result.readback_changed)
            self.assertTrue(result.task_released and result.permission_retained)
            self.assertTrue(result.model_done)
            # Actual original task finished, independent effect still needs
            # verification. Its native transport ACK is not a goal receipt.
            self.assertEqual(result.status,'needs_user_verification')
        self.assertEqual(len(actions),2)
        self.assertTrue(all(a.startswith('scroll ') for a in actions))
        self.assertEqual(workers,confirm);self.assertEqual(workers,[1])
        self.assertEqual(recipients,['fake:demo','fake:demo'])
        self.assertTrue(all(s.closed for s in sessions));self.assertEqual(self.external,[])
        cap.close();self.assertTrue(cap.join(5));self.assertTrue(self.guard.absent())

    def test_recipient_not_approved_zero_input(self):
        brain=self.setup_brain();cap,workers,confirm,policy,_,actions=NativeDesktopTest.construct(self)
        sent=[]
        def bind(app,task,stop,current):
            s=brain.new_session(current)
            original=s.observe
            def observe(*a,**kw):sent.append(1);return original(*a,**kw)
            s.observe=observe
            return FreefallDesktopAsk(s,task,stop,current,recipient_current=lambda *_:False)
        cap._ask_factory=bind
        task=delegation.start(self.app,'fictional','scroll down')
        r=cap.run(self.app,task,threading.Event(),progress=lambda _:True)
        self.assertFalse(r.receipts or actions or sent)
        self.assertEqual(self.external,[])

    def test_unknown_native_input_never_reports_failed_or_successful_ack(self):
        brain=self.setup_brain();cap,*_=NativeDesktopTest.construct(self,unknown=True)
        reported=[];sessions=[]
        def bind(app,task,stop,current):
            session=brain.new_session(current);sessions.append(session)
            original=session.command_result
            def report(cmd_id,state,**kw):
                reported.append(state);return original(cmd_id,state,**kw)
            session.command_result=report
            return FreefallDesktopAsk(session,task,stop,current,recipient_current=lambda created,live:live() and created.get('provider')=='fake:demo')
        cap._ask_factory=bind
        task=delegation.start(self.app,'fictional','scroll down')
        r=cap.run(self.app,task,threading.Event(),progress=lambda _:True)
        self.assertEqual(r.receipts,('unknown',));self.assertTrue(r.uncertain_input)
        self.assertFalse(r.permission_retained or r.model_done)
        self.assertNotIn('submitted',reported);self.assertNotIn('not_sent',reported)
        self.assertTrue(sessions[0].closed);self.assertEqual(self.external,[])
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute('SELECT state FROM visual_input_receipt WHERE task_id=?',(task.task_id,)).fetchall(),[('unknown',)])

    def test_original_guide_ink_event_is_not_native_input(self):
        # Actual original Brain planner streams an offline fictional guide.
        # Original inspect is pure local observation and emits ink.draw;
        # the unchanged original event reaches the presentation sink.
        source=self.root/'guide-script.txt'
        source.write_text('inspect 12 10 18 15\nsay "fictional marked region"\ndone "finished guide"\n')
        import os
        self.enterContext(patch.dict(os.environ,{'FREEFALL_FAKE_SCRIPT_FILE':str(source)},clear=False))
        brain=self.setup_brain('fake:fixture')
        cap,workers,confirm,policy,_,actions=NativeDesktopTest.construct(self)
        events=[];modes=[]
        def bind(app,task,stop,current):
            session=brain.new_session(current)
            original=session.start
            def start(*a,**kw):
                modes.append((kw.get('mode'),kw.get('drive_consent')));return original(*a,**kw)
            session.start=start
            return FreefallDesktopAsk(session,task,stop,current,
                recipient_current=lambda created,live:live() and created.get('provider')=='fake:fixture',
                on_event=events.append,observe_only=True)
        cap._ask_factory=bind
        task=delegation.start(self.app,'fictional','show the fictional target region')
        r=cap.run(self.app,task,threading.Event(),progress=lambda _:True)
        self.assertEqual(modes,[('guide',False)])
        self.assertFalse(actions or r.receipts)
        ink=[e for e in events if e['type']=='ink.draw']
        self.assertTrue(ink,(r,cap.setup_diagnostic(),events))
        self.assertEqual(ink[0]['data']['shape'],'rect')
        self.assertEqual(self.external,[])
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute('SELECT state FROM visual_input_receipt WHERE task_id=?',(task.task_id,)).fetchall(),[])

    def test_original_click_variants_use_same_protected_point(self):
        from freefall.commands import Command,parse_line
        from .desktop_policy import canonical_pointer_command,review_frame_reason
        from .freefall_native import NativeFrame
        from .desktop_policy import DesktopPolicySample
        from .freefall_brain_client import _native_line
        now=time.monotonic_ns()
        frame=NativeFrame(1,1,now,(0,0,100,100),100,100,bytes([50,75,100])*10000)
        policy=DesktopPolicySample(1,now,now-1,(0,0,100,100),((0,0,10,10),),2,False,(0,0,100,100))
        for raw,expected in [('click 50 50 middle x2','click 50 50 middle x2'),
                             ('rightclick 50 50 x3','click 50 50 right x3'),
                             ('click 50 50 left x2','double 50 50')]:
            parsed=parse_line(raw,width=100,height=100);self.assertIs(type(parsed),Command)
            line=_native_line(dict(verb=parsed.verb,args=parsed.args,raw=parsed.raw),())
            self.assertEqual(line,expected)
            self.assertEqual(canonical_pointer_command(line),line)
            self.assertEqual(review_frame_reason(frame,frame,line,policy,policy),'none')
        self.assertEqual(review_frame_reason(frame,frame,'click 5 5 middle x2',policy,policy),'pointer_protected_target')
        self.assertIsNone(canonical_pointer_command('click 50 50 left x9'))

    def test_original_task_stop_notifier_precedes_native_unbind(self):
        import os
        # Real upstream fake GUIDE planner is held before first synthetic
        # token. No actual device or external service is invoked.
        script=self.root/'held-guide.txt'
        script.write_text('inspect 12 10 18 15\ndone "fictional"\n')
        self.enterContext(patch.dict(os.environ,{'FREEFALL_FAKE_SCRIPT_FILE':str(script),'FREEFALL_FAKE_TTFT_MS':'3000'},clear=False))
        brain=self.setup_brain('fake:fixture')
        cap,workers,confirm,policy,_,actions=NativeDesktopTest.construct(self)
        entered=threading.Event();events=[];results=[];sessions=[]
        actual_factory=cap._factory
        def factory():
            worker=actual_factory();actual_unbind=worker.unbind
            def unbind():
                events.append('native_unbind');return actual_unbind()
            worker.unbind=unbind;return worker
        cap._factory=factory
        def bind(app,task,stop,current):
            se=brain.new_session(current);sessions.append(se)
            actual_task=se.task;actual_stop=se.request_stop
            def start(*a,**kw):
                result=actual_task(*a,**kw);entered.set();return result
            def request_stop(*a,**kw):
                events.append('original_nack_request');return actual_stop(*a,**kw)
            se.task=start;se.request_stop=request_stop
            return FreefallDesktopAsk(se,task,stop,current,observe_only=True,
                recipient_current=lambda created,live:live() and created.get('provider')=='fake:fixture')
        cap._ask_factory=bind
        task=delegation.start(self.app,'fictional','show the fictional target region')
        stop=threading.Event()
        thread=threading.Thread(target=lambda:results.append(cap.run(self.app,task,stop,progress=lambda _:True)))
        thread.start()
        try:
            self.assertTrue(entered.wait(5));self.assertTrue(cap.interrupt_task(self.app,task))
            self.assertFalse(stop.is_set())
        finally:
            thread.join(8)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(results),1)
        result=results[0]
        self.assertFalse(result.receipts or actions)
        self.assertTrue(result.task_released and result.permission_retained,(result,events,cap.setup_diagnostic()))
        self.assertIn('original_nack_request',events);self.assertIn('native_unbind',events)
        self.assertLess(events.index('original_nack_request'),events.index('native_unbind'))
        self.assertTrue(sessions[0].closed)
        self.assertEqual(workers,confirm);self.assertEqual(workers,[1]);self.assertEqual(self.external,[])

    def test_original_deepseek_stream_dispatches_native_action_before_synthetic_terminal(self):
        import json,os,subprocess
        from pathlib import Path
        here=Path(__file__).resolve().parents[2]
        peer=subprocess.Popen(["node",str(here/"packages/dsh-ordinary/freefall-native-stream-fixture.mjs")],stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        self.addCleanup(lambda:peer.terminate() if peer.poll() is None else None)
        bind=json.loads(peer.stdout.readline())
        name="KOUWEN_FREEFALL_FIXTURE_LOCAL_TOKEN"
        self.enterContext(patch.dict(os.environ,{name:bind["bearer"]},clear=False))
        config=Config(provider="deepseek:deepseek-flash",decider="local",stt="off",key_envs={"deepseek":[name]},
                      base_urls={"deepseek":bind["url"]},app_notes=False,log_sessions=False)
        brain=FreefallOwnedBrain(config);self.addCleanup(brain.close)
        cap,workers,confirm,policy,_,actions=NativeDesktopTest.construct(self)
        original_scope=[]
        def bind_action(app,task,stop,current):
            s=brain.new_session(current)
            return FreefallDesktopAsk(s,task,stop,current,
                recipient_current=lambda created,live:live() and created.get("provider")=="deepseek:deepseek-flash")
        cap._ask_factory=bind_action
        released=[];finish=threading.Event()
        def after_dispatch():
            # Provider emits a FIRST complete line but waits for the actual
            # native worker action before it may emit the terminal token.
            # A whole-response buffer or a second planner therefore fails.
            until=time.monotonic()+8
            while not finish.is_set() and not actions and time.monotonic()<until:time.sleep(.01)
            released.append(bool(actions))
            try:peer.stdin.write("release\n");peer.stdin.flush()
            except (OSError,ValueError):pass
        watcher=threading.Thread(target=after_dispatch,daemon=True);watcher.start()
        try:
            task=delegation.start(self.app,'fictional','Navigate the training document to reveal the fictional section')
            result=cap.run(self.app,task,threading.Event(),progress=lambda _:True)
            self.assertEqual(released,[True],(result,actions,cap.setup_diagnostic()))
            self.assertEqual(result.receipts,("submitted",),(result,actions,cap.setup_diagnostic()))
            self.assertTrue(result.readback_changed and result.model_done and result.task_released)
            self.assertEqual(result.status,"needs_user_verification")
            self.assertEqual(workers,confirm)
            with sqlite3.connect(self.app.path) as db:
                self.assertEqual(db.execute("SELECT state FROM visual_input_receipt WHERE task_id=?",(task.task_id,)).fetchall(),[("submitted",)])
        finally:
            finish.set();watcher.join(2);cap.close();brain.close();peer.terminate()
            try:peer.wait(timeout=3)
            except subprocess.TimeoutExpired:peer.kill();peer.wait()
            for f in (peer.stdin,peer.stdout,peer.stderr):f.close()
