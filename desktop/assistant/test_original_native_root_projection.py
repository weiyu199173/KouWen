"""Real original Root -> literal original Brain/Session -> fictional native pipe.

No microphone, physical display, external provider/credential or real DSH.
The old business foreground stays untouched while the original native
Session receives and executes two user literals under one actual fixture
grant. Only the upstream official fake provider is substituted.
"""
import importlib.util,sqlite3,tempfile,unittest,threading,os,json,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
if importlib.util.find_spec('freefall') is None:raise unittest.SkipTest('original locked source missing')
from freefall.config import Config
from desktop.assistant import Assistant,delegation
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.official_root_model import OfficialRootModelLink
from desktop.assistant.test_independent_root_host import _Model
from desktop.assistant.freefall_brain import FreefallSession
from desktop.dsh_visual.official_desktop_vision import OfficialNativeDesktopCapability
from desktop.dsh_visual.official_freefall_brain import OfficialFreefallVisionLink
from desktop.dsh_visual import test_full_desktop as native_fixture
from desktop.native.linux_qa_pointer_release import QAPointerRelease
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.voice.test_continuous import wait

class OriginalNativeRootProjection(unittest.TestCase):
    def test_actual_original_literal_same_session_and_no_business_foreground_cas(self):
        self._exercise(False)

    def test_actual_original_portal_registered_open_then_native_same_session(self):
        self._exercise(True)

    def _exercise(self,portal):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()));self.root.chmod(0o700)
        self.app=Assistant(self.root/'state.sqlite3');self.guard=QAPointerRelease(self.root)
        old=delegation.start(self.app,'fictional','fictional unrelated foreground')
        self.addCleanup(self.app._dsh_live_creator.close)
        with delegation._db(self.app) as (db,_,__):old_row=delegation._row(db)
        def archive_snapshot():
            with sqlite3.connect(self.app.path,timeout=0) as db:
                names=[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
                return {n:db.execute('SELECT * FROM "'+n.replace('"','""')+'" ORDER BY rowid').fetchall()
                        for n in names if n.startswith(('visual_','observed_')) or n=='dsh_delegation'}
        old_archive=archive_snapshot();archive_lock=[None]
        def unlock():
            if archive_lock[0] is not None:
                archive_lock[0].rollback();archive_lock[0].close();archive_lock[0]=None
        self.addCleanup(unlock)
        if portal:
            from desktop.dsh_visual.test_original_portal_policy import construct,portal_peer
            from desktop.dsh_visual.test_registered_app import Info
            from desktop.dsh_visual.freefall_native import NativeFreefallWorker
            import hashlib
            from types import SimpleNamespace
            cap,workers,stages,actions=construct(self,lambda *_:None)
            consents=[]
            # Actual registered-app resolver and durable receipt, with a
            # fictional OS launch and inherited native producer. No real app.
            registered=self.root/'fictional-viewer.desktop';registered.write_text('fictional registration');registered.chmod(0o600)
            info=Info(registered);launched=self.root/'fictional-app-visible'
            info.after=lambda:launched.touch()
            Info.new=staticmethod(lambda ident:info if ident==info.id else None)
            gio=SimpleNamespace(DesktopAppInfo=Info,AppInfo=SimpleNamespace(get_all=lambda:[info],get_default_for_type=lambda *_:info))
            self.enterContext(patch('desktop.native.linux_window_portal_contract._gi',return_value=(gio,None)))
            self.addCleanup(lambda:delattr(Info,'new'))
            peer=self.root/'fictional-portal-only-worker'
            script=portal_peer().replace('import sys,time,json','import sys,time,json,os').replace(
                'r=bytes([color,100,120])*2000',f'r=bytes([(color+100)%255 if os.path.exists({str(launched)!r}) else color,100,120])*2000')
            peer.write_text(script);digest=hashlib.sha256(peer.read_bytes()).hexdigest()
            def factory():
                worker=NativeFreefallWorker(peer,digest);workers.append(worker);return worker
            cap._factory=factory
        else:cap,workers,consents,policy,_,actions=native_fixture.NativeDesktopTest.construct(self)
        # The original upstream correctly refuses scripted fake: planners in
        # full Drive. Use the actual unmodified DeepSeek streaming provider
        # against this fictional numeric loopback endpoint instead.
        requests=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*_):pass
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                assert self.path=='/chat/completions' and self.headers['Authorization']=='Bearer fictional-local-only'
                assert body['model']=='deepseek-flash' and body['stream'] is True
                requests.append(body)
                self.send_response(200);self.send_header('Content-Type','text/event-stream');self.end_headers()
                def send(content,finish=None):
                    self.wfile.write(('data: '+json.dumps({'choices':[{'delta':{'content':content},'finish_reason':finish}]})+'\n\n').encode());self.wfile.flush()
                send('open "browser"\n' if portal else 'scroll 500 500 0 -120\n')
                end=time.monotonic()+4
                while time.monotonic()<end and not cap.result_diagnostic()['submitted']:time.sleep(.01)
                send('done "fictional complete"\n','stop')
                self.wfile.write(b'data: [DONE]\n\n');self.wfile.flush()
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.daemon_threads=True
        thread=threading.Thread(target=lambda:server.serve_forever(poll_interval=.03),daemon=True);thread.start()
        self.addCleanup(lambda:(server.shutdown(),server.server_close(),thread.join(1)))
        address=f'http://127.0.0.1:{server.server_port}'
        self.enterContext(patch.dict(os.environ,{'KOUWEN_TEST_ORIGINAL_PROVIDER':'fictional-local-only','FREEFALL_DEEPSEEK_BASE_URL':address},clear=False))
        link=OfficialOrdinaryLink(self.root,'a'*64,object(),fixture=True)
        self.addCleanup(link.close);self.enterContext(patch.object(link,'available',return_value=True))
        h=CompanionHost(self.app,dsh=link,dsh_text_only=True,plain_keyboard=True,dsh_project_name='fictional')
        self.addCleanup(h.begin_shutdown);m=_Model();events=[];inputs=[];bindings=[]
        actual=OfficialFreefallVisionLink(OfficialRootModelLink(link),
            on_event=lambda app,task,event,current:(events.append(event),h._independent_root.original_freefall_event(app,task,event,current))[1])
        self.addCleanup(actual.close)
        case=self
        class Lease:
            def __init__(self,task,origin,current):
                self.root=case.root;self.task=task;self.origin=origin;self.live=current;self.closed=False
            def current(self):return not self.closed and self.live() is True
            def original_config(self,*,data_dir,decider):
                return Config(provider='deepseek:deepseek-flash',decider='local',stt='off',data_dir=data_dir,dry_run=False,key_envs={'deepseek':['KOUWEN_TEST_ORIGINAL_PROVIDER']},base_urls={'deepseek':address})
            def recipient_current(self,created,current):
                return self.current() and current() and created.get('provider')=='deepseek:deepseek-flash'
            def close(self):self.closed=True
        class Provider:
            def available(self):return True
            def bind(self,app,task,origin,stop,current):
                case.assertTrue(delegation.current(app,task));case.assertTrue(task.native_only)
                bindings.append((task.goal,origin[1].goal))
                if portal and len(bindings)==1:
                    # The accepted original physical actor must not touch the
                    # old memory/task database once routing has occurred.
                    db=sqlite3.connect(case.app.path,timeout=0,check_same_thread=False)
                    archive_lock[0]=db;db.execute('BEGIN EXCLUSIVE')
                    with case.assertRaises(sqlite3.OperationalError):
                        with sqlite3.connect(case.app.path,timeout=0) as blocked:
                            blocked.execute('SELECT name FROM sqlite_master').fetchall()
                return Lease(task,origin,current)
        actual.provider=Provider()
        def build(app,**kw):
            self.assertIs(app,self.app);cap._ask_factory=kw['ask_factory'];cap._configured=kw['configured'];cap._track_lease=not portal
            if portal:cap._app_catalog_factory=kw['app_catalog_factory'];self.assertTrue(kw['original_portal_only'])
            cap._review=lambda a,t,c,p,current:(actions.append(c) is None and kw['review_action'](a,t,c,p,current))
            return cap
        with patch('desktop.dsh_visual.full_desktop.build_native_full_desktop',side_effect=build):
            visual=OfficialNativeDesktopCapability(self.app,actual,executable=self.root/'fictional-native-peer',sha256='x',
                review_action=lambda app,t,c,p,current:h._independent_root.review_native_action(app,t,c,p,current),
                owner_current=lambda:h._independent_root is None or (h._independent_root._portal_owner_current() if portal else h._independent_root._owner_current()),original_portal_only=portal,
                authorize_app_launch=(lambda a,t,i,p:h._independent_root.authorize_native_app_launch(a,t,i,p)) if portal else None)
        self.addCleanup(visual.close);self.addCleanup(lambda:visual.join(5))
        self.assertTrue(h.bind_independent_root(m,authorized=lambda:True,authorize_dsh=lambda *_:True,share_recent=True,share_task=True,visual=visual))
        original=FreefallSession.task
        def task_spy(s,text,*a,**kw):
            inputs.append((s.session_id,text));return original(s,text,*a,**kw)
        next_event=FreefallSession.next_event
        def event_spy(s,*a,**kw):
            event=next_event(s,*a,**kw)
            if type(event) is dict and event.get('type')=='task.updated':events.append(event)
            return event
        with patch.object(FreefallSession,'task',task_spy),patch.object(FreefallSession,'next_event',event_spy):
            literal='operate the fictional visible content please'
            m.results.append(dict(kind='visual',goal='different derived routing phrase'))
            self.assertTrue(h.command(dict(kind='text',text=literal)))
            self.assertTrue(wait(lambda:h._local_reply is None and h.phase in ('done','error'),10))
            first=h._independent_root.work
            self.assertEqual(first.status,'completed' if portal else 'needs_user_verification',(h.detail,visual.setup_diagnostic(),cap.result_diagnostic()))
            if portal:self.assertIsNotNone(archive_lock[0]);unlock()
            if portal:
                self.assertEqual(info.calls,[([],None)])
                self.assertEqual(cap.result_diagnostic()['submitted_route'],'registered_launch')
                self.assertEqual(cap.result_diagnostic()['app_focus'],'unknown') # no fabricated Shell focus proof
            self.assertTrue(first.task.native_only)
            self.assertEqual(bindings[0],(literal,'different derived routing phrase'))
            self.assertEqual(inputs[0][1],literal)
            self.assertTrue(h.command(dict(kind='text',text='scroll up')))
            self.assertTrue(wait(lambda:h._local_reply is None and h.phase in ('done','error'),10))
            second=h._independent_root.work
            self.assertEqual(second.status,'completed' if portal else 'needs_user_verification',(h.detail,visual.setup_diagnostic()))
            self.assertNotEqual(first.task.task_id,second.task.task_id)
            self.assertEqual(inputs[1][1],'scroll up')
            self.assertEqual(inputs[0][0],inputs[1][0])
        if portal:
            self.assertEqual(len(workers),1);self.assertEqual(consents,[])
            self.assertEqual(actions[0],'open "fictional-viewer.desktop"')
            self.assertEqual(info.calls,[([],None)])
        else:self.assertEqual(workers,[1]);self.assertEqual(consents,[1])
        self.assertEqual(len(actions),2)
        self.assertEqual(len(m.inputs),1);self.assertEqual(len(requests),1)
        if portal:
            self.assertEqual(archive_snapshot(),old_archive)
            self.assertIsNone(first.ticket);self.assertIsNone(second.ticket)
        else:
            with delegation._db(self.app) as (db,_,__):
                self.assertEqual(delegation._row(db),old_row)
                self.assertEqual(db.execute("SELECT state FROM visual_input_receipt WHERE task_id IN (?,?) ORDER BY task_id",(first.task.task_id,second.task.task_id)).fetchall(),[('submitted',),('submitted',)])
        self.assertTrue(delegation.current(self.app,old))
        self.assertGreaterEqual(len({e['data']['task_id'] for e in events if e.get('type')=='task.updated' and e['data'].get('state')=='done'}),2)

