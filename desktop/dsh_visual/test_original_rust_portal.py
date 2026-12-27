"""Actual original owner Hub, same original Session, fictional native IPC.

The private peer uses the real pinned original v1 websocket and synthetic
images, never native devices or external model requests.
"""
import hashlib,importlib.util,json,os,sqlite3,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
if importlib.util.find_spec('freefall') is None:raise unittest.SkipTest('original locked source missing')

from desktop.assistant import Assistant,delegation
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.official_root_model import OfficialRootModelLink
from desktop.assistant.test_independent_root_host import _Model
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.voice.test_continuous import wait
from .original_rust_portal import OriginalRustPortalCapability

PEER=r'''
import sys,json,time,io,os,traceback
trace=__TRACE__
def debug(s):
    with open(trace,'a') as f:f.write(str(s)+'\n')
sys.excepthook=lambda *x:debug(''.join(traceback.format_exception(*x)))
sys.path[:0]=__PATHS__
from PIL import Image,ImageDraw
from freefall.config import Config
from desktop.assistant.freefall_brain import FreefallOwnedBrain,FreefallSession
def emit(**e): print(json.dumps(e,separators=(',',':')),flush=True)
def take(): return json.loads(sys.stdin.readline())
def close():
    if client is not None:client.close()
    emit(kind='closed',opened=True,input_known=True,stream_joined=True,portal_closed=True)
client=None
emit(kind='ready_for_open',actor='original-freefall-client',protocol=1)
assert take()['kind']=='open'
emit(kind='opened',restore='disabled')
c=take();assert c['kind']=='connect'
future=FreefallOwnedBrain(Config())
future._port=int(c['url'].split(':')[-1].split('/')[0]);future._token=c['owner_token']
client=FreefallSession(future,lambda:True)
displays=[dict(id=1,width_pt=80,height_pt=60,scale=1,origin=[0,0])]
created=client.start(displays,mode=c['mode'],drive_consent=c['mode']=='drive')
emit(kind='connected',session=client.session_id,provider=created['provider'],decider=created['decider'],stt=created['stt'],displays=displays,source_serial=123)
ordinal=0
def frame():
    global ordinal
    ordinal+=1
    f=io.BytesIO();im=Image.new('RGB',(80,60),'white');draw=ImageDraw.Draw(im)
    draw.rectangle((0,0,79,39) if ordinal%2 else (0,31,79,59),fill='black')
    im.save(f,format='JPEG')
    client.observe(f.getvalue(),80,60,ordinal,captured=client._now())
while True:
    d=take()
    if d['kind']=='close':close();break
    assert d['kind']=='text'
    frame();client.task(d['text'],spoken=d['spoken'])
    end=time.monotonic()+10;terminal=False;settled=False;command_seen=False
    while time.monotonic()<end:
        e=client.next_event(.15)
        if e is None:continue
        debug((e['type'],e['data']))
        if e['type']=='computer.commands':
            command_seen=True
            for cmd in e['data']['cmds']:
                assert cmd['line'].startswith('scroll'),cmd
                client.command_result(cmd['cmd_id'],'submitted',at=client._now())
                frame()
        elif e['type'] in ('task.updated','computer.label.updated','say','say.partial','error','ink.draw'):
            emit(kind='original_event',event=e)
        if e['type']=='computer.label.updated' and e['data'].get('label') in ('Listening','Paused') and command_seen:settled=True
        if e['type']=='task.updated' and e['data'].get('state') in ('done','stopped') and command_seen:terminal=True
        if terminal and settled:
            emit(kind='settled',session=client.session_id,input_known=True);break
    else:raise RuntimeError('fictional original task did not settle')
'''

class OriginalRustPortalHostTest(unittest.TestCase):
    def test_actual_original_hub_and_unchanged_archive_across_native_peer_tasks(self):
        import freefall
        from freefall.config import Config
        root=Path(self.enterContext(tempfile.TemporaryDirectory()));root.chmod(0o700)
        app=Assistant(root/'state.sqlite3');old=delegation.start(app,'fictional','old foreground')
        self.addCleanup(app._dsh_live_creator.close)
        with delegation._db(app) as (db,_,__):prior=delegation._row(db)
        executable=root/'fictional-original-client'
        paths=[str(Path(freefall.__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[2])]
        trace=root/'fictional-wire-debug';executable.write_text('#!/usr/bin/env python3\n'+PEER.replace('__PATHS__',repr(paths)).replace('__TRACE__',repr(str(trace))));executable.chmod(0o700)
        link=OfficialOrdinaryLink(root,'a'*64,object(),fixture=True)
        self.addCleanup(link.close);self.enterContext(patch.object(link,'available',return_value=True))
        h=CompanionHost(app,dsh=link,dsh_text_only=True,plain_keyboard=True,dsh_project_name='fictional')
        self.addCleanup(h.begin_shutdown);model=_Model()
        with patch('desktop.dsh_visual.root_visual._native_environment',return_value=('unix:fictional',str(root))):
            v=OriginalRustPortalCapability(app,OfficialRootModelLink(link),executable=executable,sha256=hashlib.sha256(executable.read_bytes()).hexdigest(),
                owner_current=lambda:h._independent_root is None or h._independent_root._portal_owner_current(),decider='local',
                confirm=lambda *_:False,on_event=lambda a,t,e,c:h._independent_root.original_freefall_event(a,t,e,c),remember_desktop=False)
        self.addCleanup(v.close);world=[]
        class Lease:
            def __init__(self,current):self.live=current;self.root=root
            def current(self):return self.live()
            def original_config(self,*,data_dir,decider):
                return Config(provider='deepseek:deepseek-flash',decider=decider,stt='off',data_dir=data_dir,log_sessions=False,dry_run=False,
                    key_envs={'deepseek':['KOUWEN_FICTIONAL_CLIENT_KEY']},base_urls={'deepseek':'http://127.0.0.1:9'})
            def close(self):pass
        class Provider:
            def available(self):return True
            def bind(self,a,t,o,stop,current):
                world.append((a,t,o))
                return Lease(current)
        v.provider=Provider()
        self.enterContext(patch.dict(os.environ,{'KOUWEN_FICTIONAL_CLIENT_KEY':'fictional-only'},clear=False))
        self.assertTrue(h.bind_independent_root(model,authorized=lambda:True,authorize_dsh=lambda *_:True,visual=v))
        actors=[];sessions=[]
        try:
            for literal in ('scroll up','scroll down'):
                self.assertTrue(h.command(dict(kind='text',text=literal)))
                self.assertTrue(wait(lambda:h._local_reply is None and h.phase in ('done','error'),14),v.setup_diagnostic())
                self.assertEqual(h._independent_root.work.status,'completed',(h.detail,v.setup_diagnostic(),v.result_diagnostic(),trace.read_text() if trace.exists() else 'no fixture wire'))
                actors.append(v.actor);sessions.append(v.hub.session_id)
                self.assertIsNone(h._independent_root.work.ticket)
            self.assertIs(actors[0],actors[1]);self.assertEqual(sessions[0],sessions[1]);self.assertEqual(len(world),2)
            self.assertEqual(model.inputs,[]) # real original instant route
            with delegation._db(app) as (db,_,__):self.assertEqual(delegation._row(db),prior)
            with sqlite3.connect(app.path) as db:
                self.assertFalse(db.execute("SELECT name FROM sqlite_master WHERE name='visual_input_receipt'").fetchall())
            self.assertTrue(delegation.current(app,old))
        finally:
            v.close();self.assertTrue(v.join())
        self.assertTrue(v.guard.absent())
