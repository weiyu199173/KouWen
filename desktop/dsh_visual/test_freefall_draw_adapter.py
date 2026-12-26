"""Actual original Freefall a85 Guide wire + native task + drawing adapter.
The Shell peer and screen are fictional. The same production drawing geometry
is rasterized in a real offscreen Canvas; GNOME compositor remains untested.
"""
import json,os,socket,sqlite3,subprocess,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from freefall.config import Config
from desktop.assistant import delegation
from desktop.assistant.freefall_brain import FreefallOwnedBrain
from .freefall_brain_client import FreefallDesktopAsk
from .freefall_draw_adapter import GnomeFreefallDrawing
from .desktop_policy import GnomeDesktopProtection
from .test_full_desktop import NativeDesktopTest

JS=r"""
import readline from 'node:readline';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const {createCanvas}=require('@napi-rs/canvas');
const {DrawingStore,prepare,paintScene}=await import(process.argv[1]);
const board=new DrawingStore(),canvas=createCanvas(50,40),ctx=canvas.getContext('2d');
const css=c=>'rgba('+c.slice(0,3).map(x=>Math.round(x*255)).join(',')+','+c[3]+')';
const sink={path(p,s,f,w,close){ctx.beginPath();ctx.moveTo(...p[0]);for(const q of p.slice(1))ctx.lineTo(...q);if(close)ctx.closePath();
 if(f){ctx.fillStyle=css(f);ctx.fill()}if(s){ctx.strokeStyle=css(s);ctx.lineWidth=w;ctx.stroke()}},
 circle(p,r,f,s,w){ctx.beginPath();ctx.arc(...p,r,0,2*Math.PI);ctx.fillStyle=css(f);ctx.fill();ctx.strokeStyle=css(s);ctx.lineWidth=w;ctx.stroke()}};
let t=0;
for await(const line of readline.createInterface({input:process.stdin})){
 try{const req=JSON.parse(line);t+=.15;
 const item=prepare({shape:req.shape,args:req.args},req.source,[0,0,50,40],[[0,0,5,5]],t);
 const accepted=board.apply(item,t);ctx.clearRect(0,0,50,40);paintScene(sink,board,t+1);
 const b=ctx.getImageData(0,0,50,40).data;let visible=0;for(let i=3;i<b.length;i+=4)if(b[i])visible++;
 console.log(JSON.stringify({accepted,visible,shape:req.shape,remaining:board.items.length}));}
 catch{console.log(JSON.stringify({accepted:false,visible:0,remaining:0}));}
}
"""

class ActualOriginalDrawing(unittest.TestCase):
    setUp=NativeDesktopTest.setUp

    def test_original_guide_full_draw_commands_actual_overlay_receipts(self):
        script=self.root/'original-guide.txt'
        script.write_text('box 20 16 12 12 @first keep\ncircle 30 20 5 green\nerase @first\nclear\ndone "guide finished"\n')
        self.enterContext(patch.dict(os.environ,{'FREEFALL_FAKE_SCRIPT_FILE':str(script)},clear=False))
        external=[];original=socket.socket.connect;ex=socket.socket.connect_ex
        def permit(sock,address,fn):
            if sock.family==socket.AF_INET and address[0]=='127.0.0.1' or sock.family==socket.AF_UNIX:return fn(sock,address)
            external.append('external');raise AssertionError('external network denied in QA')
        self.enterContext(patch.object(socket.socket,'connect',lambda s,a:permit(s,a,original)))
        self.enterContext(patch.object(socket.socket,'connect_ex',lambda s,a:permit(s,a,ex)))
        brain=FreefallOwnedBrain(Config(provider='fake:fixture',decider='local',stt='off'));self.addCleanup(brain.close)
        cap,workers,confirm,fixture,_,actions=NativeDesktopTest.construct(self)
        p=object.__new__(GnomeDesktopProtection);p.sample=fixture.sample;p.withdrawn=fixture.withdrawn
        p._peer=':1.42';p._Gio=SimpleNamespace(DBusSignalFlags=SimpleNamespace(NONE=0))
        p._conn=SimpleNamespace(signal_subscribe=lambda *a:7,signal_unsubscribe=lambda _:None)
        paints=[];receipts=[];begun=[];finished=[];sessions=[]
        module=Path(__file__).resolve().parents[1]/'native/gnome-scoped-window@kouwen/freefall-drawing.mjs'
        # Use existing Node environment, no installation or actual screen.
        child=subprocess.Popen(['node','--input-type=module','-e',JS,module.as_uri()],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,text=True,cwd=str(module.parent))
        def cleanup():
            if child.poll() is None:child.terminate();child.wait(5)
            for f in (child.stdin,child.stdout,child.stderr):f.close()
        self.addCleanup(cleanup)
        def rpc(name,sig,args,out):
            if name=='GetDrawingVersion':return (1,)
            if name=='DesktopDrawBegin':
                begun.append(args[0]);self.assertEqual(args[1],fixture.sample().epoch);return (True,)
            if name=='DesktopDrawSubmit':
                row=json.loads(args[0]);self.assertEqual(row['token'],begun[0]);self.assertEqual(row['epoch'],fixture.sample().epoch)
                child.stdin.write(json.dumps(row)+'\n');child.stdin.flush()
                result=json.loads(child.stdout.readline());paints.append(result);return (result['accepted'],)
            if name=='DesktopDrawFinish':finished.append(args);return (True,)
            raise AssertionError('unrelated drawing call')
        p._call=rpc
        orig_open=GnomeFreefallDrawing.open
        self.enterContext(patch.object(GnomeFreefallDrawing,'open',side_effect=lambda policy,current:orig_open(p,current)))
        def bind(app,task,stop,current):
            ask=None
            session=brain.new_session(current,feature_current=lambda event,meta:ask is not None and ask.drawing_feature(event,meta))
            sessions.append(session)
            original_result=session.command_result
            def result(cmd_id,state,**kw):
                receipts.append(state);return original_result(cmd_id,state,**kw)
            session.command_result=result
            ask=FreefallDesktopAsk(session,task,stop,current,observe_only=True,
                recipient_current=lambda created,live:live() and created.get('provider')=='fake:fixture')
            return ask
        cap._ask_factory=bind
        task=delegation.start(self.app,'fictional','show fictional target regions')
        r=cap.run(self.app,task,threading.Event(),progress=lambda _:True)
        self.assertEqual(sessions[0].capabilities,frozenset({'draw'}))
        self.assertEqual([p['shape'] for p in paints],['box','circle','erase','clear'],(r,paints,cap.setup_diagnostic()))
        self.assertTrue(all(p['accepted'] for p in paints))
        self.assertGreater(paints[0]['visible'],0);self.assertGreater(paints[1]['visible'],0)
        self.assertEqual(paints[-1]['remaining'],0);self.assertEqual(paints[-1]['visible'],0)
        self.assertEqual(receipts.count('drawn'),4)
        self.assertFalse(actions or r.receipts);self.assertEqual(r.status,'observed')
        self.assertEqual(finished,[(begun[0],True)])
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM visual_input_receipt').fetchone()[0],0)
        self.assertEqual(external,[])

    def test_unavailable_old_helper_does_not_advertise_draw(self):
        p=object.__new__(GnomeDesktopProtection)
        cap,*_=NativeDesktopTest.construct(self);fixture=cap._policy_factory()
        p.sample=fixture.sample;p.withdrawn=fixture.withdrawn
        calls=[]
        def call(name,*_):calls.append(name);return (0,)
        p._call=call
        self.assertIsNone(GnomeFreefallDrawing.open(p,lambda:True))
        self.assertEqual(calls,['GetDrawingVersion'])
