"""Original native Linux pet + local voice, explicitly scripted public source only.

No hardware microphone, screen/input lease, API or DSH fixture. A genuine
voice-button press is still required. The single scripted wake is NOT speech
recognition evidence; the final public audio actually uses the pinned ASR.
"""
import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
from types import SimpleNamespace
from unittest.mock import patch
import wave

from desktop import host
from desktop.voice import mic
from desktop.voice.controller import FOLLOW_SILENT_END, SILENT_END
from desktop.voice.local_asr import LocalASR
from desktop.voice.test_mic import PortAudio

_SAMPLE_SHA = "668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250"
_LABEL = "公开音源演练（未使用真实麦克风）"
_QUIET, _LOUD = bytes(960), b"\x00\x04"*480


class PublicAudioDriver(PortAudio):
    """Only this one fake endpoint; no fallback to any installed audio driver."""
    def RawInputStream(self, **options):
        if "open" in self.names():
            raise OSError("one public-source rehearsal only")
        return super().RawInputStream(**options)


def public_frames(root):
    path=root/"test_wavs"/"0.wav"
    if (path.is_symlink() or not path.is_file() or path.stat().st_size!=179646
            or hashlib.sha256(path.read_bytes()).hexdigest()!=_SAMPLE_SHA):
        raise ValueError("需要指定的官方公开测试音源及固定校验值。")
    with wave.open(str(path)) as audio:
        if (audio.getframerate(),audio.getnchannels(),audio.getsampwidth())!=(16000,1,2):
            raise ValueError("公开样音格式不正确。")
        pcm=audio.readframes(audio.getnframes())
    return [pcm[i:i+960].ljust(960,b"\0") for i in range(0,len(pcm),960)]+[_QUIET]*FOLLOW_SILENT_END


def source_loop(core, driver, frames, stopped, evidence):
    voice=core.voice
    def sample_state():
        evidence["partialObserved"] |= bool(voice.view().get("partial"))
        with core.lock:
            evidence["draftObserved"] |= core._voice_draft is not None
            evidence["taskObserved"] |= core.task is not None or core._dsh_task is not None
    def await_stage(stage, capture=None, timeout=15):
        end=time.monotonic()+timeout
        while not stopped.is_set() and time.monotonic()<end:
            if capture is not None and voice._capture is not capture:return False
            sample_state()
            if voice.view()["stage"]==stage:return True
            stopped.wait(.02)
        return False
    def push(chunks, capture):
        adc=driver.time+.002
        for pcm in chunks:
            if (stopped.is_set() or voice._capture is not capture
                    or voice._signal is None or voice._signal.is_set()):
                return False
            driver.time=adc+.03
            try:driver.feed(pcm,adc=adc)
            except driver.CallbackAbort:return False
            adc+=.03
            sample_state()
            if stopped.wait(.03):return False
        return True
    try:
        # Do not arm or enable recording. The real clicked native Host must
        # first ask its existing Capture to open this script-only endpoint.
        if not await_stage("wake",timeout=55):return
        capture=voice._capture
        if not isinstance(capture,mic.Capture):return
        if not push([_LOUD]*20+[_QUIET]*SILENT_END,capture):return
        if not await_stage("instruction",capture):return
        if not push(frames,capture):return
        while not stopped.wait(.03):
            sample_state()
    except Exception:
        evidence["fixtureError"]=True
        core.mute_voice()  # failure is not an invitation to use a real source


def main():
    p=argparse.ArgumentParser(description=_LABEL)
    p.add_argument("--model-dir",type=Path,required=True)
    p.add_argument("--seconds",type=int,default=60,choices=range(20,61))
    p.add_argument("--self-check",action="store_true",help="核验固定本机资产，不打开任何窗口/设备")
    a=p.parse_args()
    if sys.platform!="linux":p.error("此演练仅用于 Linux。")
    try:
        frames=public_frames(a.model_dir)
        LocalASR(a.model_dir).validate()
    except Exception:
        p.exit(2,"公开音源或已锁本机识别器未就绪；未启动演练设备。\n")
    if a.self_check:
        print(json.dumps({"assetsVerified":True,"publicFrames":len(frames),"realMic":False}))
        return 0

    driver,stopped=PublicAudioDriver(),Event()
    evidence={"partialObserved":False,"draftObserved":False,"taskObserved":False,
              "fixtureError":False,"scriptedWake":0,"actualOfflineDecodes":0,"draftTakes":0}
    threads=[]
    prepare,configure,take=host._prepare_native,host.Host.configure_voice,host.Host.take_voice_draft
    def no_real_audio(module):
        if module!="sounddevice":raise ImportError("only scripted audio source")
        return driver
    def configured(core, *args, **kwargs):
        configure(core,*args,**kwargs)
        voice=core.voice
        decode,view=voice._decode,voice.view
        def scripted_wake_then_original(pcm):
            if evidence["scriptedWake"]==0:
                evidence["scriptedWake"]=1
                return "你好虚空"
            result=decode(pcm)
            evidence["actualOfflineDecodes"]+=1
            return result
        def labeled_view():
            state=view()
            state["hint"]=_LABEL+" · "+state["hint"]
            return state
        voice._decode,voice.view=scripted_wake_then_original,labeled_view
        t=Thread(target=source_loop,args=(core,driver,frames,stopped,evidence),daemon=True)
        threads.append(t);t.start()
    def counted_take(core,key):
        ok=take(core,key)
        evidence["draftTakes"]+=int(ok)
        return ok
    def timed_native():
        native=prepare()
        from gi.repository import Gtk,GLib
        def run(server):
            # End only this temporary native process, through original
            # runner shutdown/Host device-release path. Never signal others.
            def end():
                if Gtk.main_level():Gtk.main_quit()
                return False
            timer=GLib.timeout_add_seconds(a.seconds,end)
            try:return native(server)
            finally:
                if GLib.MainContext.default().find_source_by_id(timer):GLib.source_remove(timer)
        return run
    print(_LABEL+"。请主动点原小球麦克风按钮；仅一轮固定公开语音，退出或关麦后不重新播放。",flush=True)
    with TemporaryDirectory(prefix="kouwen-public-local-voice-") as profile, ExitStack() as stack:
        stack.enter_context(patch.object(sys,"argv",["desktop.host","--native","--voice-model-dir",
            str(a.model_dir),"--voice-partials","--profile",profile]))
        stack.enter_context(patch.object(mic,"importlib",SimpleNamespace(import_module=no_real_audio)))
        stack.enter_context(patch.object(host,"_prepare_native",timed_native))
        stack.enter_context(patch.object(host.Host,"configure_voice",configured))
        stack.enter_context(patch.object(host.Host,"take_voice_draft",counted_take))
        stack.enter_context(patch("desktop.assistant.dsh.DshGateway",side_effect=AssertionError("no DSH in public audio QA")))
        for client in ("ChatEndpoint","HermesGateway"):
            stack.enter_context(patch.object(host,client,side_effect=AssertionError("no models in public audio QA")))
        try:host.main()
        finally:
            stopped.set()
            for t in threads:t.join(1)
            evidence.update(realMic=False,scriptedOpens=driver.names().count("open"),
                            scriptedCloses=driver.names().count("close"))
            print(json.dumps(evidence,ensure_ascii=False),flush=True)
    return 2 if evidence["fixtureError"] else 0


if __name__=="__main__":
    raise SystemExit(main())
