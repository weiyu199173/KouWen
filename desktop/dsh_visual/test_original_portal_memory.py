"""Real current in-memory native owner, actual inherited protocol2 pipe and
fictional visual/OS peers. No original Portal action/lease business DB.
Legacy protected desktop remains separately tested with its old journal.
"""
from contextlib import contextmanager,ExitStack
from unittest.mock import patch
import sqlite3,threading,unittest
from desktop.assistant import delegation,visual_progress,task_history
from .full_desktop import DesktopDecision
from .test_full_desktop import NativeDesktopTest
from .test_original_portal_policy import construct
from .test_registered_app import Info
from .registered_app import RegisteredDesktopApps

@contextmanager
def no_business_db(case,*,original_brain=False):
    before=case.app.path.read_bytes()
    with ExitStack() as stack:
        for owner,name in ((delegation,'_db'),(visual_progress,'begin_linked'),(task_history,'bind_visual_retained'),(task_history,'record_visual_lease_release')):
            stack.enter_context(patch.object(owner,name,side_effect=AssertionError('original Portal used business journal: '+name)))
        connect=sqlite3.connect
        def guard(database,*args,**kw):
            # Preserve upstream Freefall's actual TaskStore(':memory:').
            # Every persistent/other SQLite path remains prohibited.
            if original_brain and database==':memory:':return connect(database,*args,**kw)
            raise AssertionError('original Portal accessed business SQLite')
        stack.enter_context(patch('sqlite3.connect',side_effect=guard))
        yield
    case.assertEqual(case.app.path.read_bytes(),before)

@contextmanager
def native_owner(case,goal,confirm=lambda:True):
    live=threading.Event();live.set()
    task=delegation.start_native_session(case.app,'fictional',goal,source='text',expected_stamp=None,expected_chat_epoch=None,
        owner_current=live.is_set,owner_confirm=confirm,portal_original=True)
    try:
        case.assertTrue(delegation.is_original_portal_owner(case.app,task));yield task
    finally:
        live.clear();delegation.retire_native_session(case.app,task)

class OriginalPortalMemoryTest(unittest.TestCase):
    setUp=NativeDesktopTest.setUp
    def test_actual_two_current_tasks_and_gio_without_durable_action_records(self):
        def bind(app,task,stop,current):
            choices=['click 1 1','press ctrl+tab','type "test"'] if task.goal=='first native' else ['open "fictional-viewer.desktop"']
            def ask(*args):
                history=args[2]
                if choices:return DesktopDecision('action','verified' if history else 'none',choices.pop(0))
                return DesktopDecision('done','verified','', 'fictional completed')
            return ask
        cap,workers,stages,reviews=construct(self,bind)
        # Even if legacy tracking was requested by an older caller, original
        # Portal is the explicit no-journal mode, never automatic fallback.
        self.assertFalse(cap._track_lease)
        p=self.root/'viewer.desktop';p.write_text('fictional registered entry');p.chmod(0o600);info=Info(p)
        cap._app_catalog_factory=lambda app,task,current:RegisteredDesktopApps([info],lambda i:info if i==info.id else None,current=current,original_portal=True)
        confirms=[]
        with no_business_db(self):
            for goal,count in (('first native',3),('second native',1)):
                with native_owner(self,goal,lambda:confirms.append(True) is None) as t:
                    r=cap.run(self.app,t,threading.Event(),progress=lambda stage:stages.append(stage) is None)
                    self.assertEqual(r.receipts,('submitted',)*count,(r,cap.setup_diagnostic(),cap.result_diagnostic()))
                    self.assertTrue(r.permission_retained and r.task_released and r.model_done)
                    self.assertIsNone(workers[0]._task)
            cap.close();self.assertTrue(cap.join(5));self.assertTrue(self.guard.absent())
        self.assertEqual(len(confirms),4);self.assertEqual(info.calls,[([],None)]);self.assertEqual(len(workers),1);self.assertEqual(stages.count('os_consent'),1);self.assertNotIn('confirming',stages)
    def test_actual_unknown_input_keeps_physical_veto_and_never_replays(self):
        cap,workers,stages,reviews=construct(self,lambda *_:lambda *_:DesktopDecision('action','none','click 2 2'),unknown=True)
        confirms=[]
        with no_business_db(self):
            with native_owner(self,'unknown original',lambda:confirms.append(True) is None) as t:
                r=cap.run(self.app,t,threading.Event(),progress=lambda _:True)
                self.assertEqual(r.receipts,('unknown',));self.assertTrue(r.uncertain_input);self.assertFalse(r.permission_retained)
            self.assertFalse(self.guard.absent());self.assertFalse(cap.available())
            with native_owner(self,'different explicit new goal') as t:
                r=cap.run(self.app,t,threading.Event(),progress=lambda _:True);self.assertFalse(r.receipts)
        self.assertEqual(len(confirms),1);self.assertEqual(len(workers),1);self.assertEqual(reviews,['click 2 2'])
    def test_actual_final_owner_refusal_is_known_not_sent(self):
        cap,workers,stages,reviews=construct(self,lambda *_:lambda *_:DesktopDecision('action','none','click 2 2'))
        confirms=[]
        with no_business_db(self):
            with native_owner(self,'declined native goal',lambda:(confirms.append(True),False)[1]) as t:
                r=cap.run(self.app,t,threading.Event(),progress=lambda _:True)
                self.assertEqual(r.receipts,('not_sent',),cap.setup_diagnostic());self.assertFalse(r.uncertain_input)
                self.assertTrue(r.task_released and r.permission_retained)
            cap.close();self.assertTrue(cap.join(5));self.assertTrue(self.guard.absent())
        self.assertEqual(len(confirms),1);self.assertEqual(reviews,['click 2 2'])
