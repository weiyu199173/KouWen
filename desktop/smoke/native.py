"""Native source QA: loader preflight or authorized shell-process smoke test."""
import argparse
from datetime import datetime, timezone
import hashlib
import http.client
import json
from pathlib import Path
from queue import Empty, Queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from desktop.native.qa_platform import EvidenceMissing, platform_facts, read_native

_ROOT=Path(__file__).resolve().parents[2]
_READY=re.compile(rb"http://127\.0\.0\.1:([1-9][0-9]{0,4})/#([A-Za-z0-9_-]{43})[\r\n]*\Z")

class NativeState:
    def __init__(self,line):
        m=_READY.fullmatch(line)
        if not m or int(m[1])>65535:
            raise EvidenceMissing("本产品进程未返回有效的回环观察通道。")
        self.port=int(m[1]); self._key=m[2].decode("ascii")

    def state(self):
        c=http.client.HTTPConnection("127.0.0.1",self.port,timeout=1)
        try:
            c.request("GET","/api/state",headers={"X-Xukong-Key":self._key})
            r=c.getresponse()
            if r.status!=200:raise EvidenceMissing("无法观察产品的实际任务状态。")
            state=json.loads(r.read(16384))
            if not isinstance(state,dict):raise EvidenceMissing("无有效任务状态。")
            return state
        finally:c.close()

def wait_for(view,predicate,seconds=30):
    end=time.monotonic()+seconds
    while time.monotonic() < end:
        state=view.state()
        if predicate(state):return state
        time.sleep(.04)
    raise EvidenceMissing("未在时限内观测到要求的实际状态。")

def receipt(state,task_id,status):
    r=state.get("receipt")
    return isinstance(r,dict) and r.get("taskId")==task_id and r.get("status")==status

def verify_success(r):
    if (r.get("status")!="verified" or r.get("evidence")!="native-calculator-display"
            or type(r.get("result")) is not int or r["result"]!=888 or r.get("stopRequested") is not False
            or type(r.get("submittedCount")) is not int or r["submittedCount"]!=7
            or r.get("lastNativeStage")!="invoked"):
        raise EvidenceMissing("没有完整的真实读回证据，或者显示不是 888。")

def verify_stop(r):
    if (r.get("status")!="stopped" or r.get("stopRequested") is not True or
            r.get("stopConfirmed") is not True or type(r.get("submittedCount")) is not int
            or not 2<=r["submittedCount"]<9 or "result" in r or "evidence" in r):
        raise EvidenceMissing("没有部分操作后的真实停止回执；取消授权或跑完竞态不算。")

def verify_partial_display(r, reading):
    # Number typed in the dedicated 987×654 smoke path. The in-flight
    # key may not have updated its display; only a proved partial digit
    # from this dedicated workload is accepted, never just clear/zero.
    permitted = {
        2: {9}, 3: {9, 98}, 4: {98, 987}, 5: {987},
        6: {987, 6}, 7: {6, 65}, 8: {65, 654},
    }
    if (reading is None or type(reading.value) is not int
            or reading.value not in permitted.get(r.get("submittedCount"), set())):
        raise EvidenceMissing("独立读回未证实计算器在输入数字后停止；只清零不算。")


def expect_calc(value):
    r=read_native()
    if r is None or r.value!=value:
        raise EvidenceMissing("独立观察器没有从系统计算器读到预期值。")
    return r

def begin(view,instruction):
    print(instruction,flush=True)
    state=wait_for(view,lambda s:s.get("phase")=="awaiting_approval" and isinstance(s.get("taskId"),str),90)
    return state["taskId"]

def check_profile_files():
    # Fingerprint source and shipped pet assets, not host data, third-party package files or credentials.
    out={}
    for f in sorted((_ROOT/"desktop").rglob("*")):
        if f.suffix not in (".py",".js",".css",".html",".swift",".plist",".json",".asar",".exe") or not f.is_file():
            continue
        rel=f.relative_to(_ROOT).as_posix()
        if f.is_symlink() or not f.resolve().is_relative_to(_ROOT):
            raise EvidenceMissing("源码树中有符号链接，不能建立可信的验收指纹。")
        if "__pycache__" in f.parts:continue
        out[rel]=hashlib.sha256(f.read_bytes()).hexdigest()
    return out

def qualify(view,steps):
    """Historical calculator evidence procedure; not wired to the product launcher."""
    def ok(k):steps.append(k);print("[通过]",k,flush=True)
    if read_native() is not None:
        raise EvidenceMissing("请先自行退出系统计算器，不要让验收工具关闭现有窗口。")
    tid=begin(view,"在虚空叩问原生浮窗输入「计算37×24」。先别按授权。")
    if read_native() is not None:
        raise EvidenceMissing("确认前已经打开了系统计算器。")
    print("在原生浮窗点取消。",flush=True)
    s=wait_for(view,lambda s:receipt(s,tid,"not-started"))
    if s.get("phase")!="paused" or read_native() is not None:
        raise EvidenceMissing("取消后不应启动系统计算器。")
    ok("consent-before-effect")

    input("自己打开系统计算器，切到标准模式，在里面保留数字 29。完成后在此按回车。")
    before=expect_calc(29)
    tid=begin(view,"在原生浮窗再输入「计算37×24」。先别按授权。")
    print("现在点授权。",flush=True)
    s=wait_for(view,lambda s:receipt(s,tid,"unavailable") or receipt(s,tid,"unverified"))
    if s["receipt"].get("submittedCount")!=0 or expect_calc(29)!=before:
        raise EvidenceMissing("未证实原有系统计算器及其内容完整保留。")
    ok("existing-calculator-kept")

    input("自行退出系统计算器（macOS 用退出，而非仅关窗）。完成后按回车。")
    if read_native() is not None:raise EvidenceMissing("计算器仍打开。")
    tid=begin(view,"在原生浮窗输入「计算37×24」。先别按授权。")
    print("点授权后不碰鼠标或键盘，等真实计算完成。",flush=True)
    s=wait_for(view,lambda s:isinstance(s.get("receipt"),dict) and s["receipt"].get("taskId")==tid)
    verify_success(s["receipt"])
    expect_calc(888)
    ok("calculator-verified-by-independent-display")

    print("切回原生浮窗，输入「一秒后提醒我核对这个结果」；先别关闭提醒。",flush=True)
    s=wait_for(view,lambda s:isinstance(s.get("reminder"),dict))
    reminder=s["reminder"]
    if not re.search(r"(?<![0-9])888(?![0-9])",reminder.get("text","")):
        raise EvidenceMissing("提醒没有引用实际已核对的 888 结果。")
    print("看到含 888 的提醒后，在原生浮窗确认提醒。",flush=True)
    wait_for(view,lambda s:s.get("reminder") is None)
    ok("verified-result-shared-with-reminder")

    input("自行退出系统计算器。接下来测试的是任务中止，不是审批前取消；准备好按回车。")
    if read_native() is not None:raise EvidenceMissing("计算器仍打开。")
    tid=begin(view,"输入「计算987×654」。先别按授权。")
    print("授权后在原生浮窗提示开始操作时立刻点停止。看到回执前别操作计算器。",flush=True)
    s=wait_for(view,lambda s:isinstance(s.get("receipt"),dict) and s["receipt"].get("taskId")==tid)
    verify_stop(s["receipt"])
    if s.get("phase")!="paused" or s.get("taskId") is not None:
        raise EvidenceMissing("停止回执后不存在已关闭的任务状态。")
    a=read_native()
    verify_partial_display(s["receipt"], a)
    time.sleep(1.0)
    b=read_native()
    if a!=b or view.state().get("receipt")!=s["receipt"]:
        raise EvidenceMissing("停止回执后仍有状态变化。")
    ok("stop-after-real-partial-action")
    print("在浮窗输入「上次结果」；已停止任务不得替换先前的 888。",flush=True)
    wait_for(view,lambda q:q.get("phase")=="done" and "888" in q.get("detail",""))
    ok("stopped-run-does-not-write-verified-result")

def _preflight():
    # Use the real launcher preparation on this short-lived QA process.
    # Do not call the returned native runner: no profile, listener or GUI.
    report = {"scope": "native-loader-preflight", "platform": None, "loader": "not-checked"}
    try:
        report["platform"] = platform_facts()
    except (EvidenceMissing, OSError, ValueError, subprocess.SubprocessError):
        report["outcome"] = "platform-not-ready"
        print("未通过专用原生桌面平台检查；没有启动应用。", file=sys.stderr)
        print(json.dumps(report, ensure_ascii=False))
        return 2
    try:
        from desktop.host import _prepare_native
        _prepare_native()
    except (ImportError, OSError, RuntimeError, ValueError):
        # Framework exceptions may include local paths. JSON uses fixed labels.
        report["loader"] = "unavailable"
        report["outcome"] = "loader-not-ready"
        print("原生启动依赖未就绪；请按原生 QA 说明核对环境。", file=sys.stderr)
        print(json.dumps(report, ensure_ascii=False))
        return 1
    report["loader"] = "prepared"
    report["outcome"] = "preflight-only"
    print(json.dumps(report, ensure_ascii=False))
    return 0


def _observe_idle_shell(view):
    state = view.state()
    if (state.get("phase") != "idle" or "taskId" not in state or state["taskId"] is not None
            or "receipt" not in state or state["receipt"] is not None):
        raise EvidenceMissing("全新档案未报告空闲状态，不能核对原生启动。")


def run():
    p=argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--preflight", action="store_true", help="检查专用目标机和启动依赖，不启动窗口或写报告文件。")
    mode.add_argument("--shell-only", action="store_true", help="只核对进程空闲与正常退出，不执行任务。")
    p.add_argument("--output",type=Path,help="仅供 --shell-only，指定全新 JSON 证据路径。")
    p.add_argument("--confirm-interactive",action="store_true",
                   help="仅在授权的、专门用于测试的真实客户端桌面启动。")
    args=p.parse_args()
    if args.preflight:
        if args.confirm_interactive or args.output is not None:
            p.error("--preflight 不启动桌面，也不写报告文件。")
        return _preflight()
    if not args.shell_only:
        p.error("当前产品未接通原生计算器执行；请选择 --preflight 或 --shell-only。")
    if not args.confirm_interactive or args.output is None:
        p.error("--shell-only 需要 --confirm-interactive 及全新的 --output。")
    try:
        facts=platform_facts()
    except (EvidenceMissing, OSError, ValueError, subprocess.SubprocessError):
        print("未执行原生验收：Linux、非目标平台或不符合专用图形会话条件。",file=sys.stderr)
        return 2
    if args.output.exists() or args.output.is_symlink():
        p.error("目标证据文件已存在，不会覆盖。")
    inputs=check_profile_files()
    report={"scope":"native-shell-process-not-release","platform":facts,
        "timestamp":datetime.now(timezone.utc).isoformat(),"source_sha256":inputs,
        "checks":[],"outcome":"not-observed",
        "notVerified":["visible-window","native-input","native-readback","input-release","installation"]}
    temp=Path(tempfile.mkdtemp(prefix="xukong-native-qa-"))
    child=None
    try:
        child=subprocess.Popen([sys.executable,"-E","-s","-m","desktop.host",
                                "--native","--print-local-url","--profile",str(temp)],
                               cwd=_ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        ready=Queue(maxsize=1)
        threading.Thread(target=lambda:ready.put(child.stdout.readline(128)),daemon=True).start()
        try:view=NativeState(ready.get(timeout=20))
        except Empty:raise EvidenceMissing("原生宿主进程未在时限内开放观察通道。") from None
        _observe_idle_shell(view)
        report["checks"].append("isolated-profile-idle-observed")
        print("已从本机进程观察到空闲状态。请自行核查是否出现原生浮窗，并正常退出；本报告不判断窗口是否可见。",flush=True)
        if child.wait(timeout=30)!=0:
            raise EvidenceMissing("原生应用未正常退出。")
        if check_profile_files()!=inputs:
            raise EvidenceMissing("验收过程中源码发生变化，本次报告不计入。")
        report["checks"].append("clean-app-exit")
        report["outcome"]="shell-process-pass"
    except (EvidenceMissing,ImportError,OSError,ValueError,subprocess.TimeoutExpired,http.client.HTTPException) as e:
        # No exception formatting from arbitrary native bindings or HTTP payloads in reports.
        report["reason"]=str(e) if type(e) is EvidenceMissing else type(e).__name__
        print("本次未通过/未完成。请正常关闭任何仍开着的测试浮窗。",file=sys.stderr)
    except (KeyboardInterrupt, EOFError):
        report["reason"]="operator-cancelled"
        print("本次未完成。请正常关闭任何仍开着的测试浮窗。",file=sys.stderr)
    finally:
        if child is not None and child.poll() is None:
            try:child.wait(timeout=10)
            except subprocess.TimeoutExpired:pass  # Never kill an executing app to fabricate a stop.
        if child is None or child.poll() is not None:
            shutil.rmtree(temp)
        else:
            print("测试应用未退出；临时档案暂保留于 "+str(temp),file=sys.stderr)
        with args.output.open("x",encoding="utf-8") as file:
            json.dump(report,file,ensure_ascii=False,indent=2)
            file.write("\n")
    return 0 if report["outcome"]=="shell-process-pass" else 1

if __name__=="__main__":raise SystemExit(run())
