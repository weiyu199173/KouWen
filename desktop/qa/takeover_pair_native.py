"""One bounded *synthetic* session, original pet + generated halo.

Run only on a Linux X11/XWayland test desktop:
    /usr/bin/python3 -B -m desktop.qa.takeover_pair_native

The normal desktop.host entry has no way to enable this fixture. Its local
Host is temporary and read-only; the halo is a program-generated surface.
Neither child opens a real model, microphone, screen capture, or OS input
executor. Both use a single local monotonic session window.
"""
from argparse import ArgumentParser, SUPPRESS
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Timer
import json
import os
import signal
import subprocess
import sys
import time

from desktop.qa.takeover_demo_clock import stage_at, validate_window


DURATION=18
PREPARE_SECONDS=5
NORMAL_EXIT_GRACE=1.5  # only process teardown, never a new visual phase
# Existing pet body phases, not a new action/task protocol.
PET_PHASE={None:"idle", "listening":"listening", "acting":"acting",
           "waiting":"awaiting_approval", "paused":"paused"}
LABEL={None:"准备或结束", "listening":"聆听", "acting":"操作态",
       "waiting":"待确认", "paused":"暂停"}


def synthetic_pet_state(start, seconds, now):
    stage=stage_at(start,seconds,now)
    return {"phase":PET_PHASE[stage],
            "detail":f"合成视觉演示 · {LABEL[stage]} · 未接管真实电脑。未启用真实麦克风、屏幕、模型或输入。",
            "taskId":None,"receipt":None,"receiptCurrent":False,"taskReview":None,
            "reminder":None,"reminderSnoozeAvailable":False}


def build_pet(start, seconds, directory, *, clock=time.monotonic):
    # Import original Host only in the pet child/test. No real provider, tool
    # or executor, and the supplied directory is uniquely created by QA.
    from desktop.assistant import Assistant
    from desktop.host import Host
    from desktop.qa.pet_brief_native_fixture import ReadOnlyFixtureHandler

    def forbidden(*_args, **_kwargs):
        raise AssertionError("Synthetic paired preview cannot dispatch a real action")

    class PairedVisualHost(Host):
        def __init__(self):
            super().__init__(Assistant(Path(directory)/"pair-fixture.sqlite3"),
                             executor=forbidden,draft_executor=forbidden)
            self.command_count=0

        def snapshot(self, *, native=False):
            s=super().snapshot(native=native)
            s.update(synthetic_pet_state(start,seconds,clock()))
            return s

        def command(self,payload):
            raise AssertionError("Every fixture command must be refused before dispatch")

    return PairedVisualHost(), ReadOnlyFixtureHandler


def _pet_child(start, seconds, scratch):
    from desktop.host import make_server, serve_native
    from desktop.native.linux_overlay import prepare_startup
    validate_window(start,seconds,time.monotonic())
    runner=prepare_startup()
    # Never accept a user profile. Only create a fresh subdirectory of the
    # coordinating QA process's disposable directory.
    with TemporaryDirectory(prefix="pet-fixture-",dir=scratch) as directory:
        host,handler=build_pet(start,seconds,directory)
        with make_server(host) as server:
            server.RequestHandlerClass=handler
            # Independent deadline in case the coordinating process dies.
            timer=Timer(max(0,start+seconds-time.monotonic()),
                        lambda: os.kill(os.getpid(),signal.SIGTERM))
            timer.daemon=True
            timer.start()
            try:
                serve_native(server,runner)
            finally:
                timer.cancel()
        print(json.dumps({"paired_pet":True,"synthetic":True,"commands_refused":host.command_count,
                          "model":0,"screen":0,"microphone":0,"input_executor":0},
                         ensure_ascii=False),flush=True)


def child_environment():
    # Preserve only native display/session prerequisites and normal locale.
    # In particular, do not pass any provider key/endpoint/credential.
    allowed={"DISPLAY","WAYLAND_DISPLAY","XAUTHORITY","HOME","PATH","XDG_RUNTIME_DIR",
             "DBUS_SESSION_BUS_ADDRESS","XDG_SESSION_TYPE","XDG_CURRENT_DESKTOP",
             "LANG","LANGUAGE","GDK_SCALE","GDK_DPI_SCALE","PYTHONUTF8"}
    env={k:v for k,v in os.environ.items() if k in allowed or k.startswith("LC_")}
    env["PYTHONDONTWRITEBYTECODE"]="1"
    return env


def child_commands(start, seconds, scratch, *, reduced=False, executable=None):
    exe=executable or sys.executable
    pet=[exe,"-B","-m","desktop.qa.takeover_pair_native","--pet-child",
         "--fixture-start-at",repr(start),"--seconds",str(seconds),"--scratch-root",str(scratch)]
    halo=[exe,"-B","-m","desktop.qa.takeover_halo_native",
          "--fixture-start-at",repr(start),"--seconds",str(seconds)]
    if reduced:halo.append("--reduce-motion")
    return pet,halo


def terminate_pair(children):
    """Signal only live session leaders started by this preview; never pkill."""
    for p in children:
        if p.poll() is None:
            try:os.killpg(p.pid,signal.SIGTERM)
            except ProcessLookupError:pass
    limit=time.monotonic()+1.5
    for p in children:
        try:p.wait(timeout=max(0,limit-time.monotonic()))
        except subprocess.TimeoutExpired:
            if p.poll() is None:
                try:os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:pass
            p.wait(timeout=1)


def supervise(children, deadline, *, clock=time.monotonic, sleep=time.sleep):
    """If either child closes unexpectedly, stop the paired demonstration."""
    while clock()<deadline:
        statuses=[p.poll() for p in children]
        if any(code not in (None,0) for code in statuses):
            return False
        if 0 in statuses and clock()<deadline-.3:
            return False
        # A clean near-deadline exit from one child is not a reason to
        # interrupt the peer's independent timer. Wait until the original
        # shared deadline, then reap the two processes without signalling.
        sleep(min(.08,max(0,deadline-clock())))
    return True


def await_normal_exit(children, deadline, *, clock=time.monotonic, sleep=time.sleep):
    """Bounded process teardown only; children's own visual timers are unchanged."""
    limit=deadline+NORMAL_EXIT_GRACE
    while True:
        statuses=[p.poll() for p in children]
        if any(code not in (None,0) for code in statuses):
            return "child_failed"
        if all(code==0 for code in statuses):
            return "normal_exit"
        remaining=limit-clock()
        if remaining<=0:
            return "cleanup_timeout"
        sleep(min(.08,remaining))


class PairStopped(Exception):
    pass


def run_pair(*, reduced=False):
    if sys.platform!="linux" or not os.environ.get("DISPLAY"):
        raise RuntimeError("仅在实际已登录 Linux X11/XWayland 桌面运行配对视觉演练。")
    children=[]
    original=signal.getsignal(signal.SIGTERM)
    def stop(_sig,_frame):raise PairStopped()
    signal.signal(signal.SIGTERM,stop)
    try:
        with TemporaryDirectory(prefix="kouwen-paired-native-") as scratch:
            start=time.monotonic()+PREPARE_SECONDS
            validate_window(start,DURATION,time.monotonic())
            deadline=start+DURATION
            print("配对视觉演示（未接管）· 原小黑洞 + 程序生成透明屏缘，共用一份18秒合成时间轴。"
                  " 无真实麦克风、采屏、模型或系统输入。关闭任一窗或 Ctrl+C 可共同退出。",flush=True)
            reached_deadline=False
            reason="startup_failed"
            try:
                for cmd in child_commands(start,DURATION,scratch,reduced=reduced):
                    children.append(subprocess.Popen(cmd,env=child_environment(),start_new_session=True))
                reached_deadline=supervise(children,deadline)
                reason=await_normal_exit(children,deadline) if reached_deadline else "early_child_exit"
            except (KeyboardInterrupt,PairStopped):
                reason="interrupted"
                print("配对演示收到退出请求。",flush=True)
            finally:
                # Already-reaped children are not signalled. Only early
                # failure/interruption or a teardown overrun needs force.
                terminate_pair(children)
            statuses=[p.returncode for p in children]
            closed=len(children)==2 and all(code is not None for code in statuses)
            clean=reached_deadline and reason=="normal_exit" and closed and all(code==0 for code in statuses)
            print(json.dumps({"paired":True,"synthetic":True,"both_closed":closed,
                              "reached_deadline":reached_deadline,"clean_exit":clean,"child_exit_codes":statuses,
                              "exit_reason":reason,"real_media_or_input":0},ensure_ascii=False),flush=True)
            return 0 if clean else 2
    finally:
        signal.signal(signal.SIGTERM,original)


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--reduce-motion",action="store_true",help="减少程序生成屏缘的动态效果")
    p.add_argument("--pet-child",action="store_true",help=SUPPRESS)
    p.add_argument("--fixture-start-at",type=float,help=SUPPRESS)
    p.add_argument("--seconds",type=int,help=SUPPRESS)
    p.add_argument("--scratch-root",help=SUPPRESS)
    args=p.parse_args()
    if args.pet_child:
        if args.fixture_start_at is None or args.seconds!=DURATION or args.scratch_root is None or args.reduce_motion:
            p.error("内部配对宠物参数不完整。")
        _pet_child(args.fixture_start_at,args.seconds,Path(args.scratch_root))
        return 0
    if any(x is not None for x in (args.fixture_start_at,args.seconds,args.scratch_root)):
        p.error("请直接使用独立配对演示入口。")
    return run_pair(reduced=args.reduce_motion)


if __name__=="__main__":
    raise SystemExit(main())
