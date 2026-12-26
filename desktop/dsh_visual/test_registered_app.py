"""Local registered app selection and real original visual journal. Fictional
desktop file and fake OS launch; no app, screen, device or API is invoked."""
from pathlib import Path
import os,sqlite3,tempfile,threading,time,unittest
from unittest.mock import patch
from .registered_app import RegisteredDesktopApps,valid_app_choices
from .full_desktop import DesktopDecision
from .test_full_desktop import NativeDesktopTest,PEER
from .freefall_native import NativeFreefallWorker
from desktop.assistant import delegation
import hashlib

class Info:
    def __init__(self,p,identity='fictional-viewer.desktop',name='Fictional Viewer',show=True,terminal=False):
        self.p=p;self.id=identity;self.name=name;self.show=show;self.terminal=terminal;self.calls=[];self.result=True;self.after=lambda:None
    def should_show(self):return self.show
    def get_boolean(self,k):assert k=='Terminal';return self.terminal
    def get_id(self):return self.id
    def get_display_name(self):return self.name
    def get_categories(self):return 'Utility;Viewer;'
    def get_filename(self):return str(self.p)
    def launch(self,args,ctx):
        assert args==[] and ctx is None
        self.calls.append((args,ctx));self.after();return self.result

class CatalogTests(unittest.TestCase):
    def test_exact_actual_local_registration_and_no_path_argument_or_sensitive_catalog(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'fixture.desktop';p.write_text('fictional registered entry');p.chmod(0o600)
            good=Info(p);bad=Info(p,'private-wallet.desktop','Wallet');hidden=Info(p,'hidden.desktop','Hidden',show=False);terminal=Info(p,'term-script.desktop','Script',terminal=True)
            c=RegisteredDesktopApps([good,bad,hidden,terminal],lambda i:good if i==good.id else None,current=lambda:True)
            self.assertEqual(c.choices(),({'id':good.id,'name':good.name,'categories':['Utility','Viewer']},))
            self.assertTrue(valid_app_choices(c.choices()))
            for cmd in ('open "/bin/sh"','open "file:///etc/passwd"','open "unknown.desktop"','open "fictional-viewer.desktop" --flag','open "private-wallet.desktop"'):
                self.assertEqual(c._prepare(cmd)[1],'app_selection_unavailable')
            self.assertIs(c._prepare('open "fictional-viewer.desktop"')[0],good)
            p.write_text('changed actual registration');self.assertEqual(c._prepare('open "fictional-viewer.desktop"')[1],'app_registration_changed')
            self.assertEqual(good.calls,[])

class OriginalAppTaskTests(NativeDesktopTest):
    # Reuse the actual original pipe worker, current Task, owner responsive
    # and original SQLite durable effect ledger, not a second fake executor.
    def _app_task(self,*,mode='ok'):
        cap,_,_,policy,*_=self.construct()
        p=self.root/'fixture.desktop';p.write_text('fictional registered entry');p.chmod(0o600)
        app_info=Info(p);flag=self.root/'fictional-observed-new-window';started=self.root/'fictional-activation-request'
        app_info.after=lambda:started.write_text('fictional request accepted')
        peer=self.root/'fictional-native-peer'
        # First real producer frame after app dispatch remains unchanged; only
        # the next actual new frame reveals the fictional existing/started app.
        script=PEER.replace('UNKNOWN','False').replace('import sys,time,json','import sys,time,json,os')
        script=script.replace('n+=1;pts=time.monotonic_ns();r=bytes([color,100,120])*2000',
            f'n+=1;pts=time.monotonic_ns();\n if n>=3 and os.path.exists({str(started)!r}) and {mode!="no_focus"}:open({str(flag)!r},"w").close()\n r=bytes([200 if os.path.exists({str(flag)!r}) else color,100,120])*2000')
        peer.write_text(script);digest=hashlib.sha256(peer.read_bytes()).hexdigest()
        cap._factory=lambda:NativeFreefallWorker(peer,digest)
        prompts=[];reviewed=[];activations=[]
        token='a'*32
        policy.app_launch_supported=lambda:mode!='old_helper'
        def app_state(i,digest,prepare):
            self.assertEqual(i,app_info.id);self.assertEqual(digest,hashlib.sha256(p.read_bytes()).hexdigest())
            state='focused' if flag.exists() else 'existing' if mode=='existing' else 'absent'
            return dict(state=state,epoch=1,sampled_us=time.monotonic_ns()//1000,token=token if prepare and state!='focused' else '')
        def app_apply(t,deadline):
            self.assertEqual(t,token);self.assertGreater(deadline,time.monotonic_ns())
            activations.append(mode)
            if mode=='existing':started.write_text('fictional existing activation');return 'submitted_existing'
            if mode=='unknown':app_info.launch([],None);return 'unknown'
            return 'submitted_launch' if app_info.launch([],None) else 'unknown'
        policy.app_state=app_state;policy.app_apply=app_apply
        if mode!='not_authorized':
            cap._app_catalog_factory=lambda a,t,current:RegisteredDesktopApps([app_info],lambda i:app_info if i==app_info.id else None,current=current,existing_only=mode=='existing_only_absent')
        def ask_factory(a,t,stop,current):
            def ask(png,facts,history):
                prompts.append((dict(facts),history))
                if len(prompts)==1:
                    if mode=='changed':p.write_text('changed registration after catalog')
                    return DesktopDecision('action','none','open "fictional-viewer.desktop"','')
                if mode in ('not_authorized','old_helper','changed','existing_only_absent'):return DesktopDecision('needs_user','none','','fictional refusal')
                self.assertTrue(facts['after_action'])
                self.assertEqual(history,({'state':'submitted','command':'open "fictional-viewer.desktop"'},))
                # Old immediate first producer image would return unknown:
                # don't ask the model until actual selected app evidence.
                if not flag.exists() and mode!='no_focus':return DesktopDecision('needs_user','unknown','','fictional not yet appeared')
                return DesktopDecision('done','verified','','fictional visible app')
            return ask
        cap._ask_factory=ask_factory
        cap._review=lambda a,t,c,p,current:(reviewed.append(c) is None and current())
        task=delegation.start(self.app,'fictional','fictional explicitly authorized registered app')
        with patch('desktop.dsh_visual.full_desktop.APP_STARTUP_GRACE_NS',0 if mode=='no_focus' else 2_000_000_000):
            result=cap.run(self.app,task,threading.Event(),progress=lambda _:True)
        self.diag=cap.result_diagnostic();self.activations=activations
        with sqlite3.connect(self.app.path) as db:
            rows=db.execute("SELECT state FROM visual_input_receipt WHERE task_id=? ORDER BY step",(task.task_id,)).fetchall()
        return result,prompts,reviewed,app_info.calls,rows
    def test_registered_os_launch_through_exact_task_once_then_new_producer_verification(self):
        result,prompts,reviewed,calls,rows=self._app_task()
        self.assertEqual(result.receipts,('submitted',));self.assertEqual(reviewed,['open "fictional-viewer.desktop"'])
        self.assertEqual(calls,[([],None)]);self.assertEqual(rows,[('submitted',)])
        self.assertEqual(prompts[0][0]['available_apps'][0]['id'],'fictional-viewer.desktop')
        self.assertGreaterEqual(prompts[1][0]['ordinal'],prompts[0][0]['ordinal']+2)
        self.assertEqual(prompts[1][0]['after_app_focus'],'matched')
        self.assertEqual(self.diag['submitted_route'],'registered_launch');self.assertEqual(self.diag['app_focus'],'matched')
        self.assertTrue(result.readback_changed and result.model_done and result.task_released)
    def test_no_actual_app_authority_does_not_list_or_launch(self):
        result,prompts,reviewed,calls,rows=self._app_task(mode='not_authorized')
        self.assertNotIn('available_apps',prompts[0][0]);self.assertEqual(reviewed,[]);self.assertEqual(calls,[]);self.assertEqual(rows,[])
        self.assertEqual(result.receipts,('not_sent',))
    def test_registered_identity_changed_never_launches(self):
        result,prompts,reviewed,calls,rows=self._app_task(mode='changed')
        self.assertEqual(reviewed,[]);self.assertEqual(calls,[]);self.assertEqual(rows,[])
        self.assertEqual(prompts[1][0]['review_refusal'],'app_registration_changed')
        self.assertEqual(result.receipts,('not_sent',))
    def test_possible_app_activation_unknown_never_repeats(self):
        result,prompts,reviewed,calls,rows=self._app_task(mode='unknown')
        self.assertEqual(len(prompts),1);self.assertEqual(len(calls),1);self.assertEqual(rows,[('unknown',)])
        self.assertEqual(result.receipts,('unknown',));self.assertTrue(result.uncertain_input)

    def test_existing_window_uses_activation_not_another_launch(self):
        result,prompts,reviewed,calls,rows=self._app_task(mode='existing')
        self.assertEqual(result.receipts,('submitted',));self.assertEqual(calls,[]);self.assertEqual(self.activations,['existing'])
        self.assertEqual(rows,[('submitted',)]);self.assertEqual(self.diag['submitted_route'],'registered_existing')
        self.assertTrue(result.model_done and result.readback_changed)

    def test_existing_only_absent_and_old_helper_never_launch(self):
        result,prompts,reviewed,calls,rows=self._app_task(mode='existing_only_absent')
        self.assertEqual(calls,[]);self.assertEqual(rows,[]);self.assertEqual(self.activations,[])
        self.assertEqual(prompts[1][0]['review_refusal'],'app_window_unavailable')
        # New test setup for old unsupported helper; no catalog or launch.
        # Existing root method remains available for normal visual observation.

    def test_model_claim_alone_cannot_verify_exact_focus(self):
        result,prompts,reviewed,calls,rows=self._app_task(mode='no_focus')
        self.assertEqual(calls,[([],None)]);self.assertEqual(rows,[('submitted',)])
        self.assertEqual(prompts[1][0]['after_app_focus'],'not_matched')
        self.assertFalse(result.model_done);self.assertEqual(result.status,'unverified')
        self.assertEqual(result.admission_reason,'app_readback_unavailable')
        self.assertEqual(self.diag['model_readback'],'verified');self.assertEqual(self.diag['app_focus'],'not_matched')

    def test_v5_without_exact_app_state_does_not_expose_or_launch(self):
        result,prompts,reviewed,calls,rows=self._app_task(mode='old_helper')
        self.assertNotIn('available_apps',prompts[0][0]);self.assertEqual(calls,[])
        self.assertEqual(rows,[]);self.assertEqual(self.activations,[])
