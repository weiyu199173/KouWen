"""Original Portal-only native fixture → original a85 Guide draw → Canvas.
The screen, Portal and authenticated Shell peer are fictional; no devices or
external provider. Actual GNOME extension loading is separately required.
"""
import json,os,socket,sqlite3,subprocess,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from desktop.assistant import delegation
from desktop.assistant.freefall_brain import FreefallOwnedBrain
from .freefall_brain_client import FreefallDesktopAsk
from . import freefall_draw_adapter as drawing
from .test_full_desktop import NativeDesktopTest
from .test_original_portal_policy import construct
from .test_freefall_draw_adapter import JS

STAR='stroke 25 2 29 14 45 14 32 22 38 37 25 28 12 37 18 22 5 14 21 14 25 2 yellow @star keep'

class OriginalPortalDrawingTest(unittest.TestCase):
    setUp=NativeDesktopTest.setUp
    def test_actual_a85_star_from_native_portal_witness_no_input_and_permission_close(self):
        from freefall.config import Config
        from freefall.commands import parse_line
        canonical=parse_line(STAR,width=50,height=40)
        self.assertEqual(canonical.verb,'stroke');self.assertEqual(len(canonical.args['pts']),11)
        script=self.root/'draw-script.txt';script.write_text(STAR+'\ndone "star completed"\n')
        self.enterContext(patch.dict(os.environ,{'FREEFALL_FAKE_SCRIPT_FILE':str(script)},clear=False))
        external=[];original=socket.socket.connect;ex=socket.socket.connect_ex
        def permit(sock,address,fn):
            if sock.family==socket.AF_INET and address[0]=='127.0.0.1' or sock.family==socket.AF_UNIX:return fn(sock,address)
            external.append('external');raise AssertionError('external network denied')
        self.enterContext(patch.object(socket.socket,'connect',lambda s,a:permit(s,a,original)))
        self.enterContext(patch.object(socket.socket,'connect_ex',lambda s,a:permit(s,a,ex)))
        brain=FreefallOwnedBrain(Config(provider='fake:fixture',decider='local',stt='off'));self.addCleanup(brain.close)
        module=Path(__file__).resolve().parents[1]/'native/gnome-scoped-window@kouwen/freefall-drawing.mjs'
        child=subprocess.Popen(['node','--input-type=module','-e',JS.replace('[[0,0,5,5]]','[]'),module.as_uri()],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,cwd=str(module.parent))
        def cleanup():
            if child.poll() is None:child.terminate();child.wait(5)
            for f in (child.stdin,child.stdout,child.stderr):f.close()
        self.addCleanup(cleanup)
        channels=[];paints=[];receipts=[];sessions=[];begun=[];finished=[]
        class Channel:
            def __init__(inner,policy):
                self.assertTrue(policy._grant_current());inner.policy=policy;inner._closed=False;inner._peer=':1.42'
                inner._Gio=SimpleNamespace(DBusSignalFlags=SimpleNamespace(NONE=0));inner._conn=SimpleNamespace(signal_subscribe=lambda *a:7,signal_unsubscribe=lambda _:None);channels.append(inner)
            def live(inner):return not inner._closed and inner.policy._grant_current()
            def call(inner,name,sig,args,out):
                if not inner.live():raise AssertionError('retired Portal grant')
                if name=='PortalDrawBegin':
                    self.assertEqual(args[1:],((0,0,50,40),(50,40)));begun.append(args[0]);return (True,7)
                if name=='PortalDrawSubmit':
                    p=json.loads(args[0]);self.assertEqual(p['token'],begun[-1]);self.assertEqual(p['epoch'],7)
                    child.stdin.write(json.dumps(p)+'\n');child.stdin.flush();r=json.loads(child.stdout.readline());paints.append((p,r));return (r['accepted'],)
                if name=='PortalDrawFinish':finished.append(args);return (True,)
                raise AssertionError('non-drawing RPC')
            def close(inner):inner._closed=True
        self.enterContext(patch.object(drawing,'_PortalDrawingChannel',Channel))
        def bind(app,task,stop,current):
            ask=None;session=brain.new_session(current,feature_current=lambda event,meta:ask is not None and ask.drawing_feature(event,meta));sessions.append(session)
            original_result=session.command_result
            def result(cmd_id,state,**kw):receipts.append(state);return original_result(cmd_id,state,**kw)
            session.command_result=result
            ask=FreefallDesktopAsk(session,task,stop,current,observe_only=True,recipient_current=lambda created,live:live() and created.get('provider')=='fake:fixture')
            return ask
        cap,workers,stages,reviews=construct(self,bind)
        task=delegation.start(self.app,'fictional','show a fictional star')
        r=cap.run(self.app,task,threading.Event(),progress=lambda stage:stages.append(stage) is None)
        self.assertEqual(sessions[0].capabilities,frozenset({'draw'}));self.assertEqual(len(paints),1,(r,cap.setup_diagnostic()))
        self.assertEqual(paints[0][0]['shape'],'stroke');self.assertEqual(paints[0][0]['args'],canonical.args)
        self.assertTrue(paints[0][1]['accepted']);self.assertGreater(paints[0][1]['visible'],0);self.assertEqual(receipts.count('drawn'),1)
        self.assertEqual(r.status,'observed');self.assertFalse(r.receipts or reviews);self.assertEqual(stages.count('os_consent'),1);self.assertNotIn('confirming',stages)
        self.assertEqual(finished,[(begun[0],True)]);self.assertFalse(channels[0]._closed)
        with sqlite3.connect(self.app.path) as db:self.assertEqual(db.execute('SELECT count(*) FROM visual_input_receipt').fetchone()[0],0)
        cap.close();self.assertTrue(cap.join(5));self.assertTrue(channels[0]._closed);self.assertTrue(self.guard.absent());self.assertEqual(external,[])
