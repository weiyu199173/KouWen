"""One original native Host turn through the real locked official Team fixture.

Dedicated 127.0.0.1 synthetic Messages receiver, exactly one fictional user
goal, bounded internal model/tool steps. Never a production provider, never
uses a real API key, screen, microphone or system input. Ordinary --dsh
continues to use the existing text runtime; this explicit QA injection is the
only Team fixture entry until capability/fee/permission review.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock, Timer
from unittest.mock import patch

from desktop import host
from desktop.assistant import dsh

GOAL="虚构两项文字校验，仅本机团队演练"


class TeamFixtureGateway(dsh.DshGateway):
    def __init__(self,key,*,runtime_root,native_text_only,mode,report):
        if key!="offline-fixture" or native_text_only is not True or mode not in ("complete","failure","hold","budget","generic"):
            raise ValueError("Invalid native Team fixture")
        super().__init__(key,runtime_root=runtime_root,native_text_only=True,team_fixture=True)
        self.report_path=Path(report)
        self.mode=mode
        self.owned=[]
        self._one_lock=Lock()
        self.used=False

    def can_accept_team_goal(self,text):
        with self._one_lock:
            return not self.used and text==GOAL

    def ask(self,owner,request_id,text,admit,**scope):
        with self._one_lock:
            if self.used or text!=GOAL:
                raise RuntimeError("Only one exact fictional Team goal")
            self.used=True
        return super().ask(owner,request_id,text,admit,**scope)

    def _start(self):
        entry=dsh._AGENT_PACKAGE/"experiments/native-team/bridge.mjs"
        proc=subprocess.Popen([self._node,str(entry),self.mode,str(self.report_path)],
            cwd=entry.parent,env=self._env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        self.owned.append(proc)
        return proc


def run(node_root,*,seconds=120,mode="complete"):
    if (sys.platform!="linux" or not 10<=seconds<=180 or not Path(node_root).is_absolute()
            or mode not in ("complete","failure","hold","budget","generic")):
        raise ValueError("限定 Linux 原生 Team 本机演练")
    # Never inherit a provider, secret, model config or device activation.
    keep={"DISPLAY","WAYLAND_DISPLAY","XAUTHORITY","HOME","PATH","XDG_RUNTIME_DIR",
          "DBUS_SESSION_BUS_ADDRESS","XDG_SESSION_TYPE","XDG_CURRENT_DESKTOP",
          "LANG","LANGUAGE","GDK_SCALE","GDK_DPI_SCALE","PYTHONUTF8"}
    env={k:os.environ[k] for k in os.environ if k in keep or k.startswith("LC_")}
    env.update(DEEPSEEK_API_KEY="offline-fixture",XUKONG_DSH_NODE_ROOT=str(node_root),PYTHONDONTWRITEBYTECODE="1")
    real_prepare=host._prepare_native
    gateways=[];native_returned=False
    with TemporaryDirectory(prefix="kouwen-official-team-local-") as folder:
        report=Path(folder)/"team-result.json"
        def factory(key,**kwargs):
            runtime=TeamFixtureGateway(key,mode=mode,report=report,**kwargs)
            gateways.append(runtime)
            return runtime
        def prepare():
            original=real_prepare()
            def runner(server):
                timer=Timer(seconds,lambda:os.kill(os.getpid(),signal.SIGTERM))
                timer.daemon=True;timer.start()
                try:return original(server)
                finally:timer.cancel()
            return runner
        print("本机虚构 DSH 官方 Team 演练，仅一条虚构用户任务，不接真实模型、不操作电脑。请发送：DSH "+GOAL,flush=True)
        try:
            with (patch.dict(os.environ,env,clear=True),
                  patch.object(sys,"argv",["desktop.host","--native","--dsh","--profile",folder]),
                  patch.object(dsh,"DshGateway",side_effect=factory),
                  patch.object(host,"_prepare_native",side_effect=prepare)):
                host.main();native_returned=True
        finally:
            for runtime in gateways:runtime.reset()
            processes=[p for runtime in gateways for p in runtime.owned]
            clean=True
            for p in processes:
                try:p.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    clean=False
                    if p.poll() is None:p.kill()
                    p.wait(timeout=2)
            codes=[p.returncode for p in processes]
            try:
                if report.stat().st_size>1024:raise ValueError
                evidence=json.loads(report.read_text(encoding="utf-8"))
                if (type(evidence) is not dict or set(evidence)!={"mode","syntheticRequests","actualChildren","childStreamsClosed",
                                                                 "rootTreeWait","rootReview","status","modelStreams","deniedStreams","childStarts"}
                        or type(evidence["syntheticRequests"]) is not int or not 0<=evidence["syntheticRequests"]<=20
                        or type(evidence["actualChildren"]) is not int or not 0<=evidence["actualChildren"]<=2
                        or type(evidence["childStreamsClosed"]) is not int or not 0<=evidence["childStreamsClosed"]<=2
                        or type(evidence["rootTreeWait"]) is not bool or type(evidence["rootReview"]) is not bool
                        or not all(type(evidence[k]) is int and 0<=evidence[k]<=maxn for k,maxn in (("modelStreams",20),("deniedStreams",64),("childStarts",2)))
                        or evidence["mode"] not in ("complete","failure","cancel","budget")
                        or evidence["status"] not in ("fixture-complete","incomplete","withdrawn-locally",None)):
                    raise ValueError
            except (OSError,ValueError,TypeError):
                evidence=None
            stats={"synthetic":True,"mode":mode,"native_returned":native_returned,
                   "one_user_turn":len(processes)==1 and len(gateways)==1 and gateways[0].used,
                   "direct_exit_codes":codes,"normal_direct_reap":clean and all(x==0 for x in codes),
                   "team":evidence,"real_model":0,"real_media":0,"input_executor":0}
            print(json.dumps(stats,ensure_ascii=False),flush=True)
        expected={"complete":("fixture-complete",True,True),"failure":("incomplete",True,False),
                  "hold":("withdrawn-locally",False,False),"budget":("incomplete",True,False),"generic":("fixture-complete",True,True)}[mode]
        good=(evidence is not None and evidence["actualChildren"]==2 and evidence["syntheticRequests"]>1
              and (evidence["status"],evidence["rootTreeWait"],evidence["rootReview"])==expected
              and evidence["modelStreams"]==evidence["syntheticRequests"] and evidence["childStarts"]==2
              and (mode!="hold" or evidence["childStreamsClosed"]==2)
              and (evidence["deniedStreams"]>0 and evidence["syntheticRequests"]==8 if mode=="budget" else evidence["deniedStreams"]==0))
        return 0 if native_returned and stats["one_user_turn"] and codes==[0] and clean and good else 2


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node-root",type=Path,required=True)
    parser.add_argument("--seconds",type=int,default=120)
    parser.add_argument("--scenario",choices=["complete","failure","hold","budget","generic"],default="complete")
    args=parser.parse_args()
    return run(args.node_root,seconds=args.seconds,mode=args.scenario)


if __name__=="__main__":
    raise SystemExit(main())
