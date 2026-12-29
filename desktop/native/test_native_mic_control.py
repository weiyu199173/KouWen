"""Native real mic gesture, placement and actual capture projection.

No GTK display, actual microphone, external provider or new user consent.
"""
import json,subprocess,threading,unittest
from dataclasses import replace
from types import SimpleNamespace

from .native_mic_control import MicView,NativeMicGesture,mic_slot,project_native_mic
from .linux_overlay import validated_native_mic_layout,NATIVE_MIC_SCRIPT,SCRIPT,scoped_script


class NativeMicLayout(unittest.TestCase):
    def data(self,**change):
        data=dict(w=388,h=540,scale=1,areas=[[250,420,348,516,48],[210,453,238,479,13]],
                  focus=[],placement=3,orb=[250,420,348,516],nativeMic=1)
        data.update(change);return json.dumps(data)
    def test_only_original_current_nonoverlapping_mic_slot(self):
        p=validated_native_mic_layout(self.data(),3)
        self.assertEqual(p[1],(210,453,238,479,13))
        self.assertEqual(validated_native_mic_layout(self.data(nativeMic=-1),3)[1],())
        self.assertIsNone(validated_native_mic_layout(self.data(),4))
        for c in (dict(nativeMic=0),dict(nativeMic=True),dict(nativeMic=99),
                  dict(focus=[1]),dict(areas=[[250,420,348,516,48],[230,453,258,479,13]]),
                  dict(areas=[[250,420,348,516,48],[210,453,248,479,13]])):
            with self.subTest(change=c):
                self.assertEqual(validated_native_mic_layout(self.data(**c),3)[1],())
        self.assertIsNotNone(mic_slot(((250,420,348,516,48),(190,445,239,493,14)),1,()))
    def test_existing_geometry_script_unchanged_and_native_index_tracks_visible_mic(self):
        self.assertNotIn("nativeMic:",SCRIPT);self.assertIn("nativeMic:",NATIVE_MIC_SCRIPT)
        self.assertIn("nativeMic:",scoped_script("http://127.0.0.1:49152",native_mic=True))
        self.assertNotIn("nativeMic:",scoped_script("http://127.0.0.1:49152"))
        pre="""
const posted=[];
const orb={id:'summon',hidden:false,closest:()=>null,dataset:{},addEventListener(){},
 getBoundingClientRect(){return {left:250,top:420,right:348,bottom:516}}};
const mic={id:'voice',hidden:false,closest:()=>null,addEventListener(){},
 getBoundingClientRect(){return {left:210,top:453,right:238,bottom:479}}};
globalThis.window=globalThis;globalThis.innerWidth=388;globalThis.innerHeight=540;
globalThis.visualViewport={scale:1,addEventListener(){}};
globalThis.document={getElementById(id){return id==='summon'?orb:id==='voice'?mic:null;},
 querySelectorAll(){return []},body:{dataset:{},style:{setProperty(){}}}};
globalThis.addEventListener=()=>{};globalThis.dispatchEvent=()=>{};
globalThis.requestAnimationFrame=()=>1;globalThis.ResizeObserver=class{observe(){}};
globalThis.MutationObserver=class{observe(){}};
globalThis.webkit={messageHandlers:{xukongOverlayLayout:{postMessage(s){posted.push(s)}},
 xukongPetMove:{postMessage(){throw Error('Unexpected drag')}}}};
"""
        post="""
mic.hidden=true;window.__kwNativeReport();
console.log(JSON.stringify(posted.map(JSON.parse)))
"""
        r=subprocess.run(["node","-e",pre+NATIVE_MIC_SCRIPT+post],check=True,capture_output=True,text=True,timeout=5)
        first,last=json.loads(r.stdout)
        self.assertEqual(first["nativeMic"],1);self.assertEqual(last["nativeMic"],-1)
        self.assertEqual(validated_native_mic_layout(json.dumps(first),0)[1],(210,453,238,479,13))
        self.assertEqual(validated_native_mic_layout(json.dumps(last),0)[1],())


class NativeMicGestureTest(unittest.TestCase):
    def setUp(self):
        self.g=NativeMicGesture();self.d=object();self.w=object();self.slot=(1,(210,453,238,479,13),(210,453,238,479))
        self.off=MicView(1,0,"off",False,"enable","off")
        self.live=MicView(2,1,"listening",True,"mute","listening")
    def press(self,state=None,**kw):
        args=dict(kind="pointer",device=self.d,window=self.w,event_time=100,inside=True,slot=self.slot,state=state or self.off)
        args.update(kw);return self.g.press(**args)
    def release(self,state=None,**kw):
        args=dict(kind="pointer",device=self.d,window=self.w,event_time=110,inside=True,slot=self.slot,state=state or self.off)
        args.update(kw);return self.g.release(**args)
    def test_only_exact_one_native_press_release(self):
        self.assertIsNone(self.release())
        self.assertTrue(self.press());self.assertEqual(self.release(),"enable")
        self.assertIsNone(self.release())
        self.assertTrue(self.press(self.live,event_time=120));self.assertEqual(self.release(self.live,event_time=130),"mute")
    def test_stale_generation_layout_target_window_or_outside_rejected(self):
        for c in (dict(state=self.live),dict(slot=(2,)),dict(device=object()),dict(window=object()),dict(inside=False),dict(event_time=4000)):
            with self.subTest(change=c):
                self.assertTrue(self.press());self.assertIsNone(self.release(**c))
        self.assertFalse(self.press(inside=False));self.assertIsNone(self.release())
        self.assertTrue(self.press());self.g.invalidate();self.assertIsNone(self.release())
    def test_keyboard_repeat_cannot_toggle_generation(self):
        self.assertTrue(self.press(kind="space"))
        self.assertEqual(self.release(kind="space"),"enable")
        self.assertFalse(self.press(state=self.live,kind="space",event_time=120))
        self.assertIsNone(self.release(state=self.live,kind="space",event_time=130))
        self.assertTrue(self.press(state=self.live,kind="space",event_time=600))
        self.g.invalidate()
        self.assertIsNone(self.release(state=self.live,kind="space",event_time=610))


class NativeMicProjection(unittest.TestCase):
    def test_live_keyboard_owner_is_not_a_microphone_start_request(self):
        a=SimpleNamespace(local_current=lambda:True,text_only=True)
        c=SimpleNamespace(_lock=threading.RLock(),_active=a,_serial=1,_generation=1,
                          _busy=object(),_closed=False,_durable_unknown=False)
        keyboard=project_native_mic(c,None)
        self.assertFalse(keyboard.active);self.assertEqual(keyboard.stage,"off")
        self.assertIsNone(keyboard.action);self.assertEqual(keyboard.glyph,"off")
        self.assertEqual(keyboard.voice()["stage"],"off")
        # Only a true voice-purpose request exposes the actual Stop/mute
        # action consumed by the old missing-slot safety timer.
        a.text_only=False
        voice=project_native_mic(c,None)
        self.assertFalse(voice.active);self.assertEqual(voice.stage,"starting")
        self.assertEqual(voice.action,"mute")

    def test_persisted_scope_is_not_a_live_mic_and_unknown_release_never_enables(self):
        activation=SimpleNamespace(local_current=lambda:not stopped.is_set())
        stopped=threading.Event()
        consent=SimpleNamespace(_lock=threading.RLock(),_active=None,_serial=0,_generation=0,
                                _busy=None,_closed=False,_durable_unknown=False)
        v=project_native_mic(consent,None)
        self.assertFalse(v.active);self.assertEqual(v.action,"enable")
        consent._active=activation;consent._generation=1
        v=project_native_mic(consent,None)
        self.assertFalse(v.active);self.assertEqual(v.stage,"starting")
        source=SimpleNamespace(current=lambda _:not stopped.is_set(),_token=object(),_cond=threading.RLock(),
            _reset_quiet=True,_stream_active=None,reason=None,release_known=None,join=lambda _:False)
        controller=SimpleNamespace(_control=threading.RLock(),_revision=2,_source=source,_approval=SimpleNamespace(activation=activation))
        v=project_native_mic(consent,controller)
        self.assertTrue(v.active);self.assertEqual(v.stage,"starting")
        source._reset_quiet=False;source._stream_active=object()
        v=project_native_mic(consent,controller)
        self.assertTrue(v.active);self.assertEqual(v.stage,"listening");self.assertTrue(v.asr_busy)
        original_key=v.key
        for issue,word in (("host_unaccepted","未被接纳"),("decoder_backlog","队列已满"),
                           ("segment_unconfirmed","片段未确认"),("asr_unconfirmed","转写结果未确认")):
            source._stream_issue=issue
            notice=project_native_mic(consent,controller)
            self.assertIn(word,notice.notice);self.assertIn("仍在聆听",notice.notice)
            self.assertEqual(notice.key,original_key);self.assertTrue(notice.active)
        for issue,status in (("asr_http401","401"),("asr_http402","402"),("asr_http403","403"),
                             ("asr_http429","429"),("asr_http503","503"),("asr_http5xx","5xx")):
            source._stream_issue=issue
            notice=project_native_mic(consent,controller)
            self.assertIn("HTTP "+status,notice.notice)
            self.assertEqual(notice.key,original_key);self.assertTrue(notice.active)
        source._stream_issue="unexpected raw private text"
        self.assertIsNone(project_native_mic(consent,controller).notice)
        source._stream_issue="host_unaccepted"
        stopped.set();source.reason="temporary_mute"
        v=project_native_mic(consent,controller)
        self.assertFalse(v.active);self.assertEqual(v.stage,"releasing");self.assertIsNone(v.action)
        self.assertIsNone(v.notice)
        source.join=lambda _:True;source.release_known=False
        v=project_native_mic(consent,controller)
        self.assertEqual(v.stage,"release_unknown");self.assertIsNone(v.action)
        source.release_known=True
        v=project_native_mic(consent,controller)
        self.assertEqual(v.stage,"muted");self.assertEqual(v.action,"enable")
