"""One original Host private point -> independently approved input -> readback.

Explicit QA only. Public fixed speech sample through original Capture/FIR/ASR;
same owned test surface, real locked SDK loopback; simulated browser gestures
are not user gestures. --private-xvfb requires the existing authenticated
xvfb-run guard and real XComposite/XTEST. --cloud-contract has no device IO.
Neither opens a real microphone, user's display, paid API, or external tool.
"""
import argparse
from contextlib import ExitStack, contextmanager, nullcontext
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from http.server import ThreadingHTTPServer
import io
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
from types import SimpleNamespace
from unittest.mock import patch
import wave

from PIL import Image, ImageDraw

from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.assistant.test_dsh import SDK
from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.pet_scope import Platform, ScopeAccess
from desktop.dsh_visual.point_sources import PointSlot
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.dsh_visual.test_pet_scope import Receiver
from desktop.host import Host, make_server
from desktop.voice import mic
from desktop.voice.controller import SILENT_END
from desktop.voice.local_asr import LocalASR
from desktop.voice.test_mic import PortAudio
from .owned_point_owner import OwnedPointOwner
from .owned_window_readback import OwnedBoundary, Witness
from .owned_xvfb_window import Window, WIDTH, HEIGHT, ORIGIN, BUTTON, MARK, BEFORE, AFTER
from .test_owned_window_readback import ACTION, DONE, marker
from .test_owned_point_owner import ScriptedPointer

PUBLIC_WAV_SHA256='668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250'


class FixtureReceiver(Receiver):
    def do_POST(self):
        # No other route or unlimited turn; each actual Files/Msg counts,
        # including errors. Body remains only in this synthetic temp process.
        if self.path not in ('/v1/files','/v1/messages') or len(self.server.seen)>=5:
            self.server.denied+=1;self.send_error(409);return
        try:
            super().do_POST()
        except Exception:
            self.server.denied+=1;raise


def public_audio(directory):
    path=directory/'test_wavs'/'0.wav'
    if path.stat().st_size!=179646 or sha256(path.read_bytes()).hexdigest()!=PUBLIC_WAV_SHA256:
        raise ValueError('fixed public speech sample required')
    with wave.open(str(path)) as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth())!=(16000,1,2):
            raise ValueError('wrong public sample format')
        raw=w.readframes(w.getnframes())
    return [raw[i:i+960].ljust(960,b'\0') for i in range(0,len(raw),960)]+[bytes(960)]*(SILENT_END+10)


@contextmanager
def native_target(actual):
    if actual:
        with Window() as native:yield native
        return
    # Same boundary contract; explicitly substituted pixels, window identity,
    # event delivery and pointer. It is never used by the private-Xvfb branch.
    native=object.__new__(Window)
    native.closed=native.retired=False
    native.posts=native.presses=native.releases=native.clicks=native.grabs=0
    native.color=BEFORE
    witness=Witness(Surface(55,WIDTH,HEIGHT,1,12,4),ORIGIN)
    native.sample=lambda:witness
    def pixels():
        native.grabs+=1
        image=Image.new('RGB',(WIDTH,HEIGHT),'#182b3c');draw=ImageDraw.Draw(image)
        for rect,color in ((BUTTON,0xd5eaf6),(MARK,native.color)):
            x,y,w,h=rect;draw.rectangle((x,y,x+w-1,y+h-1),fill=tuple(color.to_bytes(3,'big')))
        return image
    def click(candidate,point):
        assert candidate==witness and native.posts==0
        native.posts+=1;native.presses+=1;native.releases+=1;native.clicks+=1
        native.color=AFTER
    native.pixels=pixels;native.click=click
    with patch('desktop.qa.owned_point_owner.OwnedX11Pointer', ScriptedPointer):yield native
    native.closed=True


class Sources:
    def __init__(self,host,boundary,asr,chunks,actual):
        self.host,self.boundary,self.asr,self.chunks,self.actual=host,boundary,asr,chunks,actual
        self.owner=self.driver=None
        self.errors=[];self.starts=0;self.audio_frames=0;self.points=0;self.images=0;self.decoded=False
        self.position=-1
        self.worker_threads=[]
        self.stop=None

    def prepare(self,a,s,current):
        # Trusted initial point scope grant has occurred and is still current.
        if self.starts or current() is not True or s.provider.owned_window_only is not True:
            raise PermissionError('only one separately granted source')
        if self.host.voice is not None:
            # Actual later native entry may have had an original listening
            # session. Never substitute its old reader or assume mute=release.
            voice=self.host.voice
            thread=self.host.mute_voice()
            if thread is not None:thread.join(.8)
            with voice._lock:
                if (voice._capture is not None or voice._thread is not None and voice._thread.is_alive()
                        or voice._stage not in ('off','error','expired')):
                    raise PermissionError('original microphone release unconfirmed')
        self.starts+=1
        self.driver=PortAudio(48000)
        with patch.object(mic,'importlib',SimpleNamespace(import_module=lambda _:self.driver)):
            cap=mic.Capture.start(authorized=True,cancelled=s.stop,seconds=15,request_deadline=s.active_until)
        try:
            scope=cap.arm_timed(pointing=True)
            self.owner=OwnedPointOwner(self.boundary,app=a.app,task=a.task,capture=cap,scope=scope,
                                      asr=self.asr,owner_current=current)
            return self.owner
        except BaseException:
            cap.close();raise

    def run(self,owner,current):
        assert owner is self.owner
        self.stop=stop=Event()
        past_frame=Event();current_frame=Event();draft_ready=Event()
        def live():return not stop.is_set() and current() and owner.current()
        def failed(label):
            self.errors.append(label)
            stop.set()
            owner.cancel()
        def audio():
            draft=None
            index=0
            start=time.monotonic()
            try:
                while live():
                    adc=30+.002+index*.03
                    pcm=self.chunks[index] if index<len(self.chunks) else bytes(960)
                    self.driver.time=adc-.0001
                    owner.audio_step(0)
                    if stop.wait(max(0,start+(index+1)*.03-time.monotonic())):break
                    if not live():break
                    self.driver.time=adc+.03
                    self.driver.feed(b''.join(pcm[j:j+2]*3 for j in range(0,len(pcm),2)),adc=adc)
                    d=owner.audio_step(0)
                    self.audio_frames+=1;self.position=index;index+=1
                    if d is not None:
                        if draft is not None:raise ValueError('second unexpected draft')
                        draft=d;self.decoded=bool(draft.text);draft_ready.set()
                    if draft is not None and current_frame.is_set() and owner.source_witness() is None:
                        # Fixed public QA sample + explicit fixture scope only;
                        # this is not a classifier of a human's spoken intent.
                        if not owner.resolve(draft,'read_only_reference',owner_current=current):
                            raise PermissionError('explicit fixture reference refused')
            except Exception as e:failed('audio:'+type(e).__name__)
        def pointer():
            try:
                marks=[(30,10,10),(80,12,10)]
                while live():
                    t=owner.pointer_begin()
                    if t is None:
                        if not live():break
                        stop.wait(.004);continue
                    stop.wait(.005)
                    if marks and self.position>=marks[0][0]:
                        _,x,y=marks.pop(0)
                        if self.actual:
                            n=self.boundary.native
                            with n.lock:
                                n.private._check_current()
                                if not n.motion(n.d,n.screen,ORIGIN[0]+x,ORIGIN[1]+y,0):
                                    raise RuntimeError('private motion refused')
                                n._sync()
                        else:owner.pointer.motion=(x,y)
                        self.points+=1
                    stop.wait(.005)
                    if not owner.pointer_finish(t):raise PermissionError('point witness lost')
                    # Yield the existing visual lock to the two actual frame
                    # acquisition attempts; keep native witness within120ms.
                    stop.wait(.01)
            except Exception as e:failed('pointer:'+type(e).__name__)
        def frames():
            try:
                while live():
                    if not past_frame.is_set() and self.position>=50 and self.points==1:
                        if owner.observe_frame():past_frame.set();self.images+=1
                    elif past_frame.is_set() and self.points==2 and draft_ready.is_set() and not current_frame.is_set():
                        if owner.observe_frame():current_frame.set();self.images+=1
                    if current_frame.is_set():return
                    stop.wait(.005)
            except Exception as e:failed('frame:'+type(e).__name__)
        self.worker_threads=[Thread(target=f,name='one-local-source-'+f.__name__,daemon=True) for f in (pointer,audio,frames)]
        for t in self.worker_threads:t.start()
        def quiesce():
            stop.set()
            # Each loop ends promptly; no Host lock or permission wait here.
            deadline=time.monotonic()+.4
            for t in self.worker_threads:t.join(max(0,deadline-time.monotonic()))
            return not self.errors and not any(t.is_alive() for t in self.worker_threads)
        return quiesce

    def close(self):
        if self.stop:self.stop.set()
        for t in self.worker_threads:t.join(.4)
        if self.owner:self.owner.close()


def run(directory,actual,stop_before_step):
    if not SDK.is_dir():raise RuntimeError('actual locked SDK required; never substitute')
    chunks=public_audio(directory)
    asr=LocalASR(directory);asr.validate()
    with ExitStack() as stack:
        native=stack.enter_context(native_target(actual));boundary=OwnedBoundary(native)
        directory=Path(stack.enter_context(TemporaryDirectory(prefix='kw-one-delegation-')))
        api=stack.enter_context(ThreadingHTTPServer(('127.0.0.1',0),FixtureReceiver))
        api.seen=[];api.calls=[];api.files=[];api.file_status=200;api.hold=False;api.denied=0
        observed=[]
        def answer(body):
            if not any(c.get('type')=='image' for m in body.get('messages',[]) for c in m.get('content',[])):
                return '本机虚构文字委托已接收。'
            raw=api.files[-1];delimiter=raw.split(b'\r\n',1)[0][2:]
            parts=BytesParser(policy=policy.default).parsebytes(
                b'Content-Type: multipart/form-data; boundary='+delimiter+b'\r\n\r\n'+raw)
            part=next(p for p in parts.iter_parts() if p.get_filename())
            with Image.open(io.BytesIO(part.get_payload(decode=True))) as im:
                color=marker(im);observed.append(color)
            if color==tuple(BEFORE.to_bytes(3,'big')):return json.dumps(ACTION)
            if color==tuple(AFTER.to_bytes(3,'big')):return json.dumps(DONE)
            return json.dumps(dict(action='ask',evidence='unknown synthetic pixels',expected='stop'))
        api.answer=answer
        thread=Thread(target=api.serve_forever,daemon=True);thread.start()
        stack.callback(thread.join,2);stack.callback(api.shutdown)
        p=Platform();p.focus_delay=0;p.owned_window_only=True;p.point_then_input=True
        p.point_slot=PointSlot();p.open=boundary.open;p.screen_lease=nullcontext
        p.destination=LoopbackReceiver(api.server_port)
        app=Assistant(directory/'state.sqlite3')
        gateway=DshGateway('offline-fixture',fixture_port=api.server_port)
        stack.callback(gateway.reset)
        # Only this disposable QA startup provisions a separate source.
        # No normal CLI, arbitrary target IDs/mic sources, or external URLs.
        sources_ref=[]
        p.point_source_factory=lambda *args:sources_ref[0].prepare(*args)
        p.point_source_run=lambda *args:sources_ref[0].run(*args)
        host=Host(app,dsh=gateway,dsh_project_name='单次虚构委托',
                  scope_access=ScopeAccess(p,frozenset({'point','input'})))
        sources=Sources(host,boundary,asr,chunks,actual);sources_ref.append(sources)
        stack.callback(sources.close)
        stack.callback(host.begin_shutdown)
        server=stack.enter_context(make_server(host))
        srv=Thread(target=server.serve_forever,daemon=True);srv.start()
        stack.callback(srv.join,2);stack.callback(server.shutdown)
        opts=directory/'original-page.json'
        opts.write_text(json.dumps(dict(expected='awaiting_permissions',origin=server.origin,key=server.token,
                                        mode='scope-owned-stop' if stop_before_step else 'scope-owned-flow')))
        opts.chmod(0o600)
        js=Path(__file__).resolve().parents[1]/'pet/tests/support/dsh_preview_pages.cjs'
        try:
            subprocess.run(['node',str(js),str(opts)],check=True,timeout=36)
        finally:
            # Content-free local observation, even on a rejecting run.
            a=host._pet_preview.attempt
            phase=a.scope.phase if a and a.scope else None
            out=dict(actual_private_xvfb=actual,real_model=0,real_mic=0,
                     source_starts=sources.starts,public_sample_frames=sources.audio_frames,
                     actual_asr_nonempty=sources.decoded,points=sources.points,point_images=sources.images,
                     source_released=sources.owner is not None and sources.owner._release is True,
                     errors=sources.errors,owned_grabs=native.grabs,owned_inputs=native.posts,receiver_paths=[r[0] for r in api.seen],
                     receiver_denied=api.denied,phase=phase,terminal=a.visual_terminal if a else None,
                     independent_pixel_markers=len(observed))
            print(json.dumps(out,sort_keys=True),flush=True)
        assert not sources.errors and sources.decoded and sources.images==2 and sources.points==2
        assert sources.owner._release is True and sources.driver.closed
        assert api.denied==0
        expected=['/v1/messages','/v1/files','/v1/messages']
        if stop_before_step:
            assert native.posts==0 and [r[0] for r in api.seen]==expected
        else:
            assert native.posts==native.presses==native.releases==native.clicks==1
            assert [r[0] for r in api.seen]==expected+['/v1/files','/v1/messages']
            assert observed==[tuple(BEFORE.to_bytes(3,'big')),tuple(AFTER.to_bytes(3,'big'))]
            assert host._pet_preview.attempt.visual_terminal=='user_verified'
            with sqlite3.connect(app.path) as db:
                assert db.execute('SELECT state FROM visual_input_receipt').fetchall()==[('submitted',)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--private-xvfb',action='store_true')
    modes.add_argument('--cloud-contract',action='store_true',help='no native display/input; source and target explicitly substituted')
    p.add_argument('--public-model',required=True,type=Path)
    p.add_argument('--stop-before-step',action='store_true')
    args=p.parse_args()
    run(args.public_model,args.private_xvfb,args.stop_before_step)


if __name__=='__main__':main()
