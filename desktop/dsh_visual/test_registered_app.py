"""Local registered app selection and real original visual journal. Fictional
desktop file and fake OS launch; no app, screen, device or API is invoked."""
from pathlib import Path
import os,sqlite3,tempfile,threading,time,unittest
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
        app_info=Info(p);flag=self.root/'fictional-observed-new-window'
        app_info.after=lambda:flag.write_text('fictional window now visible')
        if mode=='unknown':app_info.result=False
        peer=self.root/'fictional-native-peer'
        script=PEER.replace('UNKNOWN','False').replace('import sys,time,json','import sys,time,json,os')
        script=script.replace('r=bytes([color,100,120])*2000',f'r=bytes([200 if os.path.exists({str(flag)!r}) else color,100,120])*2000')
        peer.write_text(script);digest=hashlib.sha256(peer.read_bytes()).hexdigest()
        cap._factory=lambda:NativeFreefallWorker(peer,digest)
        prompts=[];reviewed=[]
        if mode!='not_authorized':
            cap._app_catalog_factory=lambda a,t,current:RegisteredDesktopApps([app_info],lambda i:app_info if i==app_info.id else None,current=current)
        def ask_factory(a,t,stop,current):
            def ask(png,facts,history):
                prompts.append((dict(facts),history))
                if len(prompts)==1:
                    if mode=='changed':p.write_text('changed registration after catalog')
                    return DesktopDecision('action','none','open "fictional-viewer.desktop"','')
                if mode in ('not_authorized','changed'):return DesktopDecision('needs_user','none','','fictional refusal')
                self.assertTrue(facts['after_action']);self.assertTrue(flag.exists())
                self.assertEqual(history,({'state':'submitted','command':'open "fictional-viewer.desktop"'},))
                return DesktopDecision('done','verified','','fictional visible app')
            return ask
        cap._ask_factory=ask_factory
        cap._review=lambda a,t,c,p,current:(reviewed.append(c) is None and current())
        task=delegation.start(self.app,'fictional','fictional explicitly authorized registered app')
        result=cap.run(self.app,task,threading.Event(),progress=lambda _:True)
        with sqlite3.connect(self.app.path) as db:
            rows=db.execute("SELECT state FROM visual_input_receipt WHERE task_id=? ORDER BY step",(task.task_id,)).fetchall()
        return result,prompts,reviewed,app_info.calls,rows
    def test_registered_os_launch_through_exact_task_once_then_new_producer_verification(self):
        result,prompts,reviewed,calls,rows=self._app_task()
        self.assertEqual(result.receipts,('submitted',));self.assertEqual(reviewed,['open "fictional-viewer.desktop"'])
        self.assertEqual(calls,[([],None)]);self.assertEqual(rows,[('submitted',)])
        self.assertEqual(prompts[0][0]['available_apps'][0]['id'],'fictional-viewer.desktop')
        self.assertGreater(prompts[1][0]['ordinal'],prompts[0][0]['ordinal'])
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
