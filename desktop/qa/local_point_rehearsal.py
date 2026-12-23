"""One disposable original-pet rehearsal; no real microphone, pointer, API or OS IO.
--serve prints a loopback link for its owner. --self-check uses the shipped pet
scripts over real HTTP. All board pixels, pointer events and audio are generated.
"""
import argparse
import io
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import threading
import time
from unittest.mock import patch

from PIL import Image, ImageDraw
from desktop.assistant import Assistant
from desktop.control.loop import Frame
from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.pet_scope import ScopeAccess, Platform
from desktop.dsh_visual.point_sources import BoardSource, PointFeed, PointSlot
from desktop.dsh_visual.reference_evidence import Bounds
from desktop.host import Host, make_server
from desktop.test_dsh_delegation_flow import Gateway
from desktop.voice import mic
from desktop.voice.test_mic import PortAudio


class RehearsalHost(Host):
    """Do not expose the ordinary application's unrelated command handlers."""
    def command(self,payload):
        if not isinstance(payload,dict):return False
        if payload.get('kind')=='text':
            if (set(payload)!={'kind','text'} or payload['text'] not in
                ('DSH 虚构测试板','DSH 用户合成的清单')):return False
        elif payload.get('kind') not in ('dsh_stop',):return False
        return super().command(payload)


class FixtureBoard:
    """The unique owner of both fixture renders and scripted motion events."""
    def __init__(self):
        self.surface=Surface(55,160,100,1,12,4)
        self.source=BoardSource(self.surface,owner=self)
    def render(self,now):
        # Render once and hand that exact PNG+time support to the observer.
        # Never read a window, screenshot, camera or operating system cursor.
        start=time.monotonic_ns()
        image=Image.new('RGB',(160,100),'#112847' if now else '#faf6e9')
        pen=ImageDraw.Draw(image)
        pen.rectangle((10,18,67,81),fill='#e49b47' if now else '#398998')
        pen.rectangle((88,18,148,81),fill='#6d839b' if now else '#d4b682')
        output=io.BytesIO();image.save(output,'PNG')
        return (Frame(output.getvalue(),160,100,55,start/1e9,target_scope=self.surface.witness()),
                Bounds(start,time.monotonic_ns()))


def run(self_check, *, native_runner=None, pair=False):
    stop=threading.Event()
    counts={'existing_board_renders':0,'borrowed_images':0,'real_screen_open':0,'device_input_lease':0}
    board=FixtureBoard()
    def never_open():
        counts['real_screen_open']+=1
        raise AssertionError('isolated rehearsal has no OS screen')
    def never_lease():
        counts['device_input_lease']+=1
        raise AssertionError('isolated rehearsal has no OS input')
    def until(fn,seconds):
        deadline=time.monotonic()+seconds
        while not stop.is_set() and time.monotonic()<deadline:
            if fn():return True
            stop.wait(.015)
        return False
    with TemporaryDirectory(prefix='kouwen-point-rehearsal-') as tmp:
        p=Platform();p.open=never_open;p.screen_lease=never_lease;p.focus_delay=0
        slot=p.point_slot=PointSlot()
        app=Assistant(Path(tmp)/'fiction.sqlite3')
        host=RehearsalHost(app,dsh=Gateway(),dsh_project_name='虚构测试板',scope_access=ScopeAccess(p,frozenset({'point'})))
        errors=[]
        def source_owner():
            cap=None;writers=[]
            try:
                if not until(lambda:host._dsh_task is not None,95):return
                task=host._dsh_task
                audio=PortAudio()
                # Capture.start is our real reader; the only possible configured
                # stream driver here is an in-memory fixture, never sounddevice.
                with patch.object(mic,'importlib',SimpleNamespace(import_module=lambda name:audio if name=='sounddevice' else None)):
                    cap=mic.Capture.start(authorized=True)
                segment=cap.arm_timed(pointing=True)
                slot.install(PointFeed(app,task,board.source,cap,segment))
                if not until(lambda:board.source.port is not None,75):return
                for i in range(32):
                    if (stop.is_set() or host._dsh_task is not task or
                        not host._pet_preview.attempt or host._pet_preview.attempt.stop.is_set()):break
                    t=time.monotonic_ns()
                    board.source.clock_sample(board,i,Bounds(t,t))
                    if i in (5,9):board.source.pointer(board,i,35+i%2,48)
                    if i in (7,18):
                        f,b=board.render(i==18);counts['existing_board_renders']+=1
                        def deliver(f=f,b=b):
                            if board.source.observed(board,f,b):counts['borrowed_images']+=1
                        th=threading.Thread(target=deliver);th.start();writers.append(th)
                    at=30+.002+i*.03
                    audio.time=at-.0001;cap.read_timed(segment,0)
                    stop.wait(.03)
                    audio.time=at+.03
                    audio.feed((b'\x00\x04' if 3<=i<=12 else b'\x00\x00')*480,adc=at)
                    cap.read_timed(segment,0)
                # This fixture owns the known, synthetic utterance. No decoder
                # classifies a real person's words and VAD itself cannot approve.
                turn=board.source.port
                if turn:turn.feed.resolve_utterance(segment,turn.utterance,'read_only_reference')
                for th in writers:th.join(2)
                # The separately-commissioned synthetic reader stays alive for
                # the short private viewing window; never replace/re-arm it.
                until(lambda:host._pet_preview.attempt is None or host._pet_preview.attempt.stop.is_set(),18)
            except Exception as exc:errors.append(type(exc).__name__)
            finally:
                slot.clear();board.source.retire()
                if cap:cap.close()
        try:
            with make_server(host) as server:
                serve=threading.Thread(target=server.serve_forever,daemon=True);serve.start()
                src=threading.Thread(target=source_owner);src.start()
                try:
                    if self_check:
                        f=Path(tmp)/'pet-local-session.json'
                        f.write_text(json.dumps(dict(expected='awaiting_permissions',origin=server.origin,key=server.token,mode='scope-point-pair' if pair else 'scope-point')))
                        f.chmod(0o600)
                        subprocess.run(['node',str(Path(__file__).resolve().parents[1]/'pet/tests/support/dsh_preview_pages.cjs'),str(f)],
                                       check=True,timeout=22,stdout=subprocess.DEVNULL)
                    elif native_runner is not None:
                        print('原生浮球 · 仅本机虚构演练。点击小黑洞输入「DSH 虚构测试板」；请勿输入私人内容。',flush=True)
                        native_runner(server)
                    else:
                        print('仅本机合成演练：桌面、指针和麦克风全部为程序生成。请勿提交私人内容。',flush=True)
                        print('只在自己的浏览器打开以下临时链接，不要分享：',server.origin+'/#'+server.token,flush=True)
                        print('召唤原小黑洞 → 输入“DSH 虚构测试板” → 核对看屏委托 → 发起本机预览 → 指给你看 → 核对后同意。',flush=True)
                        print('左图是虚构语音发生时记录的指针候选，右图是之后的测试板。输入后请在 30 秒内核对；取消预览随时收起，Ctrl+C 或 120 秒关闭。',flush=True)
                        until(lambda:False,120)
                finally:
                    stop.set();host.begin_shutdown();server.shutdown();serve.join(2);src.join(4)
            if errors or counts['real_screen_open'] or counts['device_input_lease']:
                raise RuntimeError('演练未核实：'+str(errors or '设备边界'))
            print(json.dumps(counts,sort_keys=True))
            if self_check and counts['borrowed_images']!=2:raise RuntimeError('missing approved renders')
        finally:stop.set();host.begin_shutdown()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--serve',action='store_true',help='explicitly serve a transient synthetic original-pet exercise for up to 120s')
    mode.add_argument('--pair-self-check',action='store_true',help='actual original private page and local pair ACK/confirmation via isolated synthetic sources')
    mode.add_argument('--self-check',action='store_true',help='exercise the same private pet and local HTTP with a controlled DOM')
    mode.add_argument('--native',action='store_true',help='Linux 原生浮球中的隔离演练（不是实际声源、指针、模型或屏幕）')
    args=p.parse_args()
    runner=None
    if args.native:
        from desktop.native.linux_overlay import prepare_startup
        try:
            ready=prepare_startup()
        except RuntimeError as exc:p.error(str(exc))
        def runner(server):
            from gi.repository import GLib, Gtk
            timer=GLib.timeout_add_seconds(120,lambda:(Gtk.main_quit(),False)[1])
            try:return ready(server)
            finally:
                if GLib.MainContext.default().find_source_by_id(timer):GLib.source_remove(timer)
    try:run(args.self_check or args.pair_self_check,native_runner=runner,pair=args.pair_self_check)
    except KeyboardInterrupt:print('已关闭本机演练。')

if __name__=='__main__':main()
