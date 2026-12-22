"""G01 current main, real Host/controller/capture/timeline + stock JS using fixtures only."""
from collections import deque
from contextlib import contextmanager
from http.client import HTTPMessage
from io import BytesIO
from pathlib import Path
from subprocess import PIPE, Popen
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch
import argparse
import json
import sys
import time

HERE = Path(__file__).absolute().parent
SRC = HERE / "source"
sys.path.insert(0,str(SRC))

from desktop.host import Handler, Host
from desktop.voice import controller, local_asr, mic
from desktop.voice.test_controller import LOUD, QUIET, wait
from desktop.voice.test_mic import PortAudio

KEY = "a"*43
ORIGIN = "http://127.0.0.1:7421"
PROBE = "帮我选这条"
A_TEXT = "A-017"
B_TEXT = "B-025"


class Port(PortAudio):
    def __init__(self):
        self.origin = time.monotonic()
        super().__init__()

    @property
    def time(self):
        return self.offset + time.monotonic() - self.origin

    @time.setter
    def time(self, offset):
        self.offset = offset

    def blocks(self, capture, loud=8, quiet=0, timed=True):
        for block in [LOUD]*loud + [QUIET]*quiet:
            time.sleep(.013)
            now = self.time
            timing = SimpleNamespace(inputBufferAdcTime=now-.006, currentTime=now if timed else None)
            with capture._cond:
                self.cfg["callback"](block,self.cfg["blocksize"],timing,False)
            wait(lambda: not capture._queue)


class ScriptedASR:
    def __init__(self):
        self.replies = deque()
        self.calls = 0

    def validate(self):
        pass

    def decode_pcm16(self, pcm):
        assert type(pcm) is bytes and pcm
        self.calls += 1
        reply, gate, entered = self.replies.popleft()
        if gate:
            entered.set()
            assert gate.wait(15), "decoder fixture timed out"
        return reply


class Partial:
    def __init__(self, _):
        self.count = 0
    def feed(self, pcm):
        assert pcm
        self.count += 1
        return PROBE if self.count == 1 else ""


class MemoryHTTP:
    """Real production Handler with synthetic request stream, no socket."""
    def __init__(self, host):
        self.host, self.posts, self.gets = host, [], []
    def request(self, path, method="GET", headers=None, body=None):
        req = Handler.__new__(Handler)
        req.server = SimpleNamespace(origin=ORIGIN,token=KEY,core=self.host)
        req.path = path
        req.headers = HTTPMessage()
        req.headers["Host"] = ORIGIN[7:]
        for k, v in (headers or {}).items():
            req.headers[k] = v
        req.connection = SimpleNamespace(settimeout=lambda n: None)
        raw = body.encode() if body else b""
        req.headers["Content-Length"] = str(len(raw))
        req.rfile = BytesIO(raw)
        replies=[]
        req.reply = lambda status, value, *_a: replies.append((status,value))
        if method == "POST":
            self.posts.append((path,json.loads(raw)))
            req.do_POST()
        else:
            self.gets.append(path)
            req.do_GET()
        assert len(replies) == 1
        return replies[0]


class Page:
    def __init__(self, transport, candidate):
        args=["node",str(HERE/"timeline_fixture.cjs"),str(SRC)]
        if candidate: args.append(str(HERE/"candidate/desktop/pet/web/order-demo.js"))
        self.proc = Popen(args,stdin=PIPE,stdout=PIPE,text=True)
        self.transport = transport
        self.held = []
        self.hold_next = False
        self.timeline_override = None
        self.probe_override = None
    def put(self, q):
        self.proc.stdin.write(json.dumps(q,ensure_ascii=False)+"\n")
        self.proc.stdin.flush()
    def view(self, op="view", **kw):
        self.put({"op":op,**kw})
        while True:
            row = json.loads(self.proc.stdout.readline())
            assert "error" not in row, row
            if row["type"] == "view":
                return row
            assert row["type"] == "http"
            status, value = self.transport.request(row["path"],row["method"],row["headers"],row["body"])
            if row["path"] == "/api/timeline" and self.timeline_override is not None:
                status, value = self.timeline_override(status, value)
                self.timeline_override = None
            if row["path"] == "/api/order-demo":
                if self.probe_override is not None:
                    status, value = self.probe_override(status, value)
                    self.probe_override = None
                if self.hold_next:
                    assert status == 200
                    self.held.append((row["id"],status,value))
                    self.hold_next = False
                    self.put(dict(op="hold",id=row["id"]))
                    continue
            self.put(dict(op="reply",id=row["id"],status=status,payload=value))
    def release(self):
        rid,status,value = self.held.pop(0)
        self.put(dict(op="reply",id=rid,status=status,payload=value))
        return self.view()
    def close(self):
        self.proc.stdin.close()
        assert self.proc.wait(2)==0


class Case:
    def __init__(self):
        self.effects = []
        def forbidden(*_a, **_kw):
            self.effects.append("unexpected")
            raise AssertionError("read-only fixture must not execute or submit text")
        assistant = SimpleNamespace(due=lambda: [],reply=forbidden)
        self.host = Host(assistant,executor=forbidden,draft_executor=forbidden,timeline=True)
        self.asr, self.port = ScriptedASR(), Port()
        self.http = MemoryHTTP(self.host)
        self.page = None
    def start(self,candidate):
        self.host.configure_voice("offline-scripted-fixture",partials=True)
        code, _ = self.http.request("/api/command","POST",{"X-Xukong-Key":KEY,
            "Content-Type":"application/json","Origin":ORIGIN},
            json.dumps({"kind":"voice_capture","enabled":True,"captureRevision":0}))
        assert code == 200
        wait(lambda: self.host.voice.view()["stage"] == "wake")
        self.capture = self.host.voice._capture
        self.page = Page(self.http,candidate)
        self.expect(self.page.view(),"本机已连接",[],connection=True)
        self.expect(self.page.view("open"),"重新指示",[])
    def events(self):
        return self.host.timeline.snapshot()["events"]
    def feed(self, word, following=False, timed=True, hold=None, interim=None):
        entered = Event()
        self.asr.replies.append((word,hold,entered))
        if interim is not None:
            self.port.blocks(self.capture,quiet=0,timed=timed)
            wait(lambda: self.host.voice.view().get("partial") == PROBE)
            interim()
            self.port.blocks(self.capture,loud=0,quiet=controller.FOLLOW_SILENT_END,timed=timed)
        else:
            self.port.blocks(self.capture,quiet=controller.FOLLOW_SILENT_END if following else controller.SILENT_END,
                             timed=timed)
        if hold:
            assert entered.wait(2)
        else:
            wait(lambda: self.host.voice.view()["stage"] == ("wake" if following else "instruction"))
        return self.events()[-1]["revision"]
    def wake(self):
        revision = self.feed("你好虚空")
        assert self.events()[-1]["orderCue"] is None
        self.page.view("poll")
        return revision
    def point(self,row):
        self.expect(self.page.view("pointer",row=row),"按 P",[])
    def expect(self,row,needle,hits,*,connection=False):
        assert needle in row["connection" if connection else "text"] and row["hits"] == hits, (needle,hits,row)
    def finish(self):
        voice_events = self.events()
        assert all(e["source"]=="voice" for e in voice_events)
        assert all(set(e)=={"seq","revision","source","kind","observedUs","receivedUs","lastVoicedUs","orderCue"}
                   for e in voice_events)
        state = self.host.snapshot()
        assert state["taskId"] is None and state["receipt"] is None and self.host.phase == "idle" and not self.effects
        assert all(set(body)=={"layout","x","y","rows"} for path,body in self.http.posts if path=="/api/order-demo")
        other = [(route,body.get("kind")) for route,body in self.http.posts if route!="/api/order-demo"]
        assert other==[("/api/command","voice_capture")]
        assert self.asr.calls >= 2
        return dict(readonly_local_probes=len(self.http.posts)-1, manual_mic_start=1, task_count=0,
            execution_attempts=len(self.effects), application_writes=0,
            captures=1,event_kinds=[[e["seq"],e["revision"],e["kind"],e["orderCue"]] for e in voice_events])


@contextmanager
def running(candidate=False):
    case=Case()
    from importlib import import_module
    loader=SimpleNamespace(import_module=lambda n:case.port if n=="sounddevice" else import_module(n))
    with patch.object(mic,"importlib",loader),patch.object(local_asr,"LocalASR",return_value=case.asr),\
            patch.object(local_asr,"PartialStream",Partial):
        try:
            case.start(candidate)
            yield case
        finally:
            if case.page: case.page.close()
            if case.host.voice:
                worker=case.host.voice.mute()
                if worker:
                    worker.join(4)
                    assert not worker.is_alive()


def terminal_scenario(terminal, cue, reason, repoint, candidate=False):
    with running(candidate) as c:
        p=c.page
        c.wake(); c.point(1)
        keyA=c.feed(PROBE,following=True)
        c.expect(p.view("poll"),A_TEXT,[1])
        assert c.events()[-1]["orderCue"]=="select"
        c.wake(); c.point(1)
        p.hold_next=True
        c.feed(PROBE,following=True)
        c.expect(p.view("poll"),"正在核对",[])
        assert p.held[0][2]["ids"]==[1]  # A really accepted by Host, delivery is withheld.
        c.wake()  # The new segment itself clears in-flight waiting before its final classifier.
        c.expect(p.view(),"重新指向",[])
        if repoint: c.point(1)
        key_terminal=c.feed(terminal,following=True)
        assert c.events()[-1]["orderCue"]==cue
        terminalUI=p.view("poll")
        expected = reason if repoint or candidate else "请在明确唤醒后重新指向"
        c.expect(terminalUI,expected,[])
        c.expect(p.release(),expected,[])
        assert keyA < key_terminal
        c.wake(); c.point(2)
        keyB=c.feed(PROBE,following=True)
        c.expect(p.view("poll"),B_TEXT,[2])
        assert key_terminal < keyB
        # Arrival with newer diagnostic seq but an old spoken revision must be ignored.
        c.host.timeline.record(key_terminal,"voice","decoded",order_cue=cue)
        c.expect(p.view("poll"),B_TEXT,[2])
        c.point(1);c.expect(p.view("P"),A_TEXT,[1])
        assert p.view()["text"].startswith("手动核对")
        return dict(scenario="terminal_"+cue+("_repoint" if repoint else "_no_repoint"),
            order_A_before=True, held_actual_voice_probe_result_A=True, A_restored_after_terminal=False,
            new_B=True, manual_P=True, replayed_old_terminal_ignored=True,native_cue=cue, reason_visible=reason in terminalUI["text"],
            observed_reason=terminalUI["text"], **c.finish())


def late_decoded(candidate=False):
    with running(candidate) as c:
        p=c.page
        c.wake(); c.point(1)
        release=Event()
        # Partial actually reaches the product voice view, but must not announce a cue.
        def partial():
            assert c.events()[-1]["orderCue"] is None
            c.expect(p.view("poll"),"按 P",[])
        keyA=c.feed(PROBE,following=True,hold=release,interim=partial)
        c.expect(p.view("poll"),"等待整句识别",[])
        c.point(2)
        release.set()
        wait(lambda:c.host.voice.view()["stage"]=="wake")
        assert c.events()[-1]["revision"]==keyA and c.events()[-1]["orderCue"]=="select"
        c.expect(p.view("poll"),"按 P",[])
        no_probe=len(c.http.posts)==1
        c.wake(); c.point(2)
        release_B=Event()
        keyB=c.feed(PROBE,following=True,hold=release_B)
        try:
            assert keyB>keyA
            c.expect(p.view("poll"),"等待整句识别",[])
            # Test-only transport disturbance: re-emit real A's enum with its old revision.
            # The live audio decoder is serial; this cannot occur there naturally.
            c.host.timeline.record(keyA,"voice","decoded",order_cue="select")
            c.expect(p.view("poll"),"等待整句识别",[])
            assert len(c.http.posts)==1
        finally:
            release_B.set()
        wait(lambda:c.host.voice.view()["stage"]=="wake")
        c.expect(p.view("poll"),B_TEXT,[2])
        return dict(scenario="late_decode", original_partial_reached_voice_view=True, original_partial_had_no_cue=True,
            actual_delayed_A_emitted=True, no_probe_after_pointer_change=no_probe,
            injected_old_revision_ignored_while_B_waiting=True,new_B=True,**c.finish())


def failures(candidate=False):
    with running(candidate) as c:
        p=c.page
        c.wake()
        c.point(1); uid=c.feed(PROBE,following=True,timed=False)
        evidence=[e for e in c.events() if e["revision"]==uid]
        assert [(e["kind"],e["orderCue"]) for e in evidence]==[("untimed",None),("decoded","select")],evidence
        c.expect(p.view("poll"),"语音时刻与这次指向无法核对",[])
        assert len(c.http.posts)==1
        c.wake()
        uid2=c.feed(PROBE,following=True)
        assert c.events()[-2]["kind"]=="speech" and c.events()[-1]["orderCue"]=="select"
        row=p.view("poll")
        assert row["hits"]==[] and row["orderRequests"]==0
        c.wake();c.point(1)
        p.hold_next=True
        c.feed(PROBE,following=True)
        c.expect(p.view("poll"),"正在核对",[])
        c.expect(p.view("reorder"),"布局或内容已变化",[])
        c.expect(p.release(),"布局或内容已变化",[])
        assert p.view()["orderRequests"]==1
        c.point(2)
        p.probe_override=lambda status,value:(status,{**value,"layout":value["layout"]-1})
        c.expect(p.view("P"),"与当前页面不一致",[])
        c.point(2)
        c.expect(p.view("P"),B_TEXT,[2])
        p.timeline_override=lambda _s,_v:(503,{})
        c.expect(p.view("poll"),"本机连接或时钟不可用",[])
        c.expect(p.view("poll"),"本机已连接",[],connection=True)
        c.expect(p.view("P"),"重新指示",[])
        return dict(scenario="unproven_boundaries", missing_clock_no_probe=True, no_stable_point_no_probe=True,
                    real_old_layout_ignored=True,injected_wrong_echo_ignored=True,
                    unavailable_queue_requires_repoint=True,manual_P=True,**c.finish())


def terminal_control(boundary, candidate=False):
    with running(candidate) as c:
        p=c.page
        expected_before = 0
        if boundary != "no_prior_probe":
            c.wake();c.point(1)
            c.feed(PROBE,following=True)
            c.expect(p.view("poll"),A_TEXT,[1])
            first_probe_end = time.monotonic()
            expected_before=1
        c.wake()
        release=Event()
        turn=c.feed("不是这条",following=True,hold=release,timed=boundary!="untimed_terminal")
        try:
            appeared=p.view("poll")
            assert appeared["hits"]==[] and "已排除" not in appeared["text"]
            if boundary=="disconnect":
                p.timeline_override=lambda _s,_v:(503,{})
                c.expect(p.view("poll"),"本机连接或时钟不可用",[])
                c.expect(p.view("poll"),"本机已连接",[],connection=True)
            elif boundary=="close_reopen":
                assert p.view("close")["text"]==""
                c.expect(p.view("open"),"重新指示",[])
            elif boundary=="gap":
                # A retained intervening unrelated event tests a conservative
                # adjacency check. No command or real authority is injected.
                c.host.timeline.record(-1,"voice","empty")
                p.view("poll")
            elif boundary=="expired_preview":
                # Keep the authorized timeline clock synchronized while the
                # fake decoder waits past the existing ten-second preview life.
                while time.monotonic() - first_probe_end < 10.25:
                    time.sleep(.25)
                    assert p.view("poll")["connection"]=="本机已连接"
            elif boundary=="wrong_session":
                # The test browser only mirrors the trusted Handler. A
                # rejected read cannot manufacture a final cue.
                unauthorized=MemoryHTTP(c.host)
                denied,_=unauthorized.request("/api/timeline",headers={"X-Xukong-Key":"b"*43})
                assert denied==404
                p.timeline_override=lambda _s,_v:(denied,{})
                c.expect(p.view("poll"),"本机连接或时钟不可用",[])
                c.expect(p.view("poll"),"本机已连接",[],connection=True)
        finally:
            release.set()
        wait(lambda:c.host.voice.view()["stage"]=="wake")
        last=c.events()[-1]
        assert (last["orderCue"],last["revision"])==("reject",turn)
        saw=p.view("poll")
        assert saw["hits"]==[] and "已排除" not in saw["text"],saw
        assert saw["orderRequests"]==expected_before
        c.point(2); c.expect(p.view("P"),B_TEXT,[2])
        return dict(scenario="control_"+boundary, terminal_enum_received=True,
                    terminal_reason_suppressed=True,no_extra_probe=True,manual_P=True,**c.finish())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--case",choices=("reject","cancel","reject_no_repoint","cancel_no_repoint","late","failures",
                        "disconnect","close_reopen","gap","untimed_terminal","no_prior_probe","wrong_session","expired_preview","all"),default="all")
    parser.add_argument("--candidate",action="store_true")
    args=parser.parse_args()
    chosen=args.case
    cases={
        "reject":lambda:terminal_scenario("不是这条","reject","已排除原指向",True,args.candidate),
        "cancel":lambda:terminal_scenario("这条，算了","cancel","已取消试指",True,args.candidate),
        "reject_no_repoint":lambda:terminal_scenario("不是这条","reject","已排除原指向",False,args.candidate),
        "cancel_no_repoint":lambda:terminal_scenario("这条，算了","cancel","已取消试指",False,args.candidate),
        "late":lambda:late_decoded(args.candidate),"failures":lambda:failures(args.candidate)}
    for control in ("disconnect","close_reopen","gap","untimed_terminal","no_prior_probe","wrong_session","expired_preview"):
        cases[control]=lambda key=control: terminal_control(key,args.candidate)
    for key in cases:
        if chosen in {"all",key}:
            print(json.dumps(cases[key](),ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()
