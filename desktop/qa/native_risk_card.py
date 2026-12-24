"""Explicit original Linux pet risk card QA; no sensors, execution or model.

Only --risk-card-preview can show the original native pet. The person must
separately choose the native right-click item. No actual parent permission
is ever made available, even after a local inert confirmation fact.
"""
import argparse
import json
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory

from desktop.host import _prepare_native,serve_native
from desktop.qa.native_risk_card_support import PREVIEW_SECONDS,make_readonly_risk_server


def _memory_root():
    # Same requirement as original local recognition QA; no ASR dependency.
    root=Path("/dev/shm")
    if root.is_symlink() or not root.is_dir():raise RuntimeError("private memory directory unavailable")
    result=subprocess.run(["/usr/bin/stat","-f","-c","%T",str(root)],capture_output=True,text=True,check=True)
    if result.stdout.strip()!="tmpfs":raise RuntimeError("private memory directory unavailable")
    return root


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--risk-card-preview",action="store_true",help="explicit native read-only risk card QA")
    args=parser.parse_args(argv)
    if sys.platform!="linux" or not args.risk_card_preview:return 2
    qa=None;returned=False;result=None
    try:
        root=_memory_root()
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        runner=_prepare_native()
        from gi.repository import GLib,Gtk
        with TemporaryDirectory(prefix="kw-risk-card-qa-",dir=root) as folder:
            server,qa=make_readonly_risk_server(Path(folder)/"fictional.sqlite3")
            def bounded(s):
                timer=GLib.timeout_add_seconds(PREVIEW_SECONDS,lambda:(Gtk.main_quit(),False)[1])
                try:return runner(s)
                finally:
                    try:
                        if GLib.MainContext.default().find_source_by_id(timer):GLib.source_remove(timer)
                    finally:qa.close()
            print("仅显示原生小黑球风险卡界面演练，未开启任何设备或模型。请本人右键原小球，选择「风险确认界面演练（不授权）」；确认或取消均不会产生实际授权。本次演练窗口最多180秒。",flush=True)
            try:
                with server:serve_native(server,bounded)
                returned=True
            finally:qa.close()
        result=qa.observation()
    except Exception:
        if qa is not None:
            qa.close()
            result=qa.observation()
        else:
            result={"outcome":"native_or_setup_unavailable","qa_attempted":False}
    finally:
        if result is not None:
            # Fixed local booleans/counters only; no fact, token, URL, profile
            # path, screen data, input events, audio, text or exception.
            print(json.dumps(dict(result,native_returned=returned,scope_grant=False,
                                  microphone=False,model_provider=False,screen_source=False,system_input=False),
                             ensure_ascii=False,sort_keys=True),flush=True)
    if (returned and result is not None and result.get("presentation_cleanup_known") is True and
            result.get("outcome") in ("observed_then_vetoed","dismissed_without_fact") and
            all(result["denied"][k]==0 for k in ("screen_open","screen_lease","provider"))):
        return 0  # QA observation only, never physical user identity or grant
    return 2


if __name__=="__main__":raise SystemExit(main())
