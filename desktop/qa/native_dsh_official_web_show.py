"""Explicit single synthetic official DSH workbench window, Linux QA only.

The actual original mock source -> Host -> existing official Web runtime
proof runs first. The original official page is then displayed from that
same process, not another DSH, not a recreated UI. The temporary GTK carrier
is not the product's official desktop shell. No real provider/device/key or
user workspace. The short original source deadline is not extended.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from threading import Lock, Thread
from unittest import TestSuite, TextTestRunner

from desktop.assistant.dsh import DshGateway
from desktop.qa.native_dsh_official_web_host_probe import OriginalSourceWeb
from desktop.qa.native_dsh_official_web_probe import _locked_web, _stop_owned

_ENTRY = re.compile(
    rb"dsh web: (http://127\.0\.0\.1:([1-9][0-9]{0,4})/\?token=[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048])\r?\n"
)
_PREFIX = b"dsh web:"
_MAX_LINE = 8192
_MAX_TOTAL = 1024 * 1024
_SHOW_SECONDS = 20


class _PrivateEntry:
    """One actual official stdout URL, not a CLI arg, log or public receipt.

    Unrelated bounded lines are discarded. One malformed or duplicate
    official entry, oversized output, mismatched listener or IO failure
    retires the candidate. Never return raw output to a caller on failure.
    """
    def __init__(self):
        self._lock=Lock()
        self._value=None
        self._seen=False
        self._taken=False
        self._invalid=False
        self._total=0
        self._thread=None

    def invalidate(self):
        with self._lock:
            self._invalid=True
            self._value=None

    def feed(self,line):
        with self._lock:
            if self._invalid:return
            if type(line) is not bytes or not line.endswith(b"\n") or len(line)>_MAX_LINE:
                self._invalid=True;self._value=None;return
            self._total+=len(line)
            if self._total>_MAX_TOTAL:
                self._invalid=True;self._value=None;return
            if not line.startswith(_PREFIX):return
            match=_ENTRY.fullmatch(line)
            if self._seen or match is None or int(match[2])>65535:
                self._invalid=True;self._value=None;return
            self._seen=True
            self._value=match[1].decode("ascii")

    def take(self,origin):
        with self._lock:
            if (self._invalid or self._taken or self._value is None
                    or type(origin) is not str or self._value.split("/?",1)[0]!=origin):
                self._invalid=True;self._value=None;return None
            result=self._value
            self._value=None;self._taken=True
            return result

    def valid(self):
        with self._lock:return self._taken and not self._invalid

    def start(self,stream):
        if self._thread is not None:raise RuntimeError("Entry reader already created")
        def read():
            try:
                while True:
                    data=stream.readline(_MAX_LINE+1)
                    if not data:break
                    self.feed(data)
                # Any EOF while a viewer still relies on the entry is a veto.
                self.invalidate()
            except (OSError,ValueError):
                self.invalidate()
            finally:stream.close()
        self._thread=Thread(target=read,name="official-web-private-entry",daemon=True)
        self._thread.start()

    def joined(self):
        if self._thread is None:return True
        self._thread.join(2)
        return not self._thread.is_alive()


class ShowOriginalSourceWeb(OriginalSourceWeb):
    print_entry_url=True

    def _launch_web_process(self,args,**kw):
        self.entry=_PrivateEntry()
        # Separate owned startup stdout ONLY in this explicitly requested
        # fixture. Original Gateway's scoped reply still uses anonymous FDs.
        process=subprocess.Popen(args,stdout=subprocess.PIPE,**kw)
        try:self.entry.start(process.stdout)
        except Exception:
            _stop_owned(process);raise RuntimeError("Entry capture unavailable") from None
        return process

    def _display_current(self,process,task):
        try:
            # Preserve the original Host/Gateway exact current ownership.
            # No detach/replacement, new task, permission or synthetic timer
            # can stand in for the already returned actual terminal.
            with self.h.lock:
                if (self.h._closing or self.h._dsh_task is not task
                        or self.h._dsh_completed is not task or self.h._local_reply is not None
                        or self.h._reply_source!="dsh_text_reply"):return False
                with self.h.dsh._guard:
                    g=self.h.dsh
                    if (g._process is not process or g._scope!=self.task or g._active is not None
                            or g._ticket is not None or g._waiting is not None or g._draining):return False
                    if DshGateway._natural_leader_exited(process):return False
            with self.model.lock:
                if (self.model.attempts,self.model.validated,self.model.rejected)!=(1,1,0):return False
            return time.monotonic()<self.proof.deadline-1. and self.entry.valid()
        except (OSError,ValueError,RuntimeError):return False

    def _close_display_known(self):
        # Natural source expiry may itself have already retired this exact
        # test. Never re-open or extend it merely to satisfy the UI proof.
        capture=self.session.capture_view()
        if capture["active"]:
            closed=self.h.command(dict(kind="voice_capture",enabled=False,
                         captureRevision=capture["captureRevision"]))
            with self.session._lock:
                self.assertTrue(closed or self.session._retired)
        self.assertTrue(self.session.shutdown_confirmed(3))
        self.assertTrue(self.source.release_known)
        self.h.begin_shutdown(wait_for_voice=True)
        self.assertTrue(self.h.dsh.natural_shutdown_confirmed(3))
        self.assertEqual((self.driver.device.names().count("open"),self.driver.device.names().count("close")),(1,1))
        self.assertEqual(len(self.launched),1)
        self.assertEqual(self.access.report()["messages_attempted"],0)
        self.assertEqual(self.srv.model_calls,[])

    def test_show_completed_original_session(self):
        # Import GUI implementation only on this new explicit entry.
        from desktop.qa.official_workbench_view import show_official_workbench
        self.prepare(hold=False)
        try:
            self._submit_complete_source()
            proof=self._completed_proof()
            self.assertEqual(len(self.launched),1)
            process=self.launched[0];task=self.h._dsh_completed
            # The official entry URL must have been emitted by this exact
            # runtime, and agree with the actual prior anonymous-401 origin.
            login=self.entry.take(proof["origin"])
            self.assertTrue(login is not None,"Official private entry not verified")
            self.assertTrue(self._display_current(process,task),"Original runtime no longer current")
            try:
                remaining=min(_SHOW_SECONDS,int(self.proof.deadline-time.monotonic()-1.))
                self.assertGreater(remaining,1,"Not enough original fixture lifetime to open the window")
                outcome=show_official_workbench(login,proof["origin"],
                    current=lambda:self._display_current(process,task),
                    timeout_seconds=remaining,fixture_only=True)
            finally:login=None
        finally:
            self._close_display_known()
            self.assertTrue(self.entry.joined(),"Official entry reader did not exit")
        print(json.dumps(dict(case="same_official_workbench_window",sameTaskAndRequest=True,
            actualFollowTerminal=True,officialListed=True,hostReply=1,localWebModelValidated=1,
            oldRelayMessages=0,groupInactive=True,sourceReleased=True,realProvider=0,device=0,
            windowOpened=outcome.window_opened,cleanIndexLoaded=outcome.clean_index_loaded,
            windowClosed=outcome.window_closed,proxyConfigured=outcome.proxy_configured,
            reason=outcome.reason,sessionContentIndependentlyVerifiedInWindow=False)),flush=True)
        self.assertTrue(outcome.window_opened and outcome.clean_index_loaded
                        and outcome.window_closed and outcome.proxy_configured
                        and outcome.reason in ("closed","expired","retired"))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--node-root",required=True,type=Path)
    p.add_argument("--confirmed-synthetic-official-workbench-window",action="store_true")
    args=p.parse_args()
    if not args.confirmed_synthetic_official_workbench_window or sys.platform!="linux":return 2
    try:ShowOriginalSourceWeb.node,ShowOriginalSourceWeb.cli=_locked_web(args.node_root)
    except (OSError,ValueError,KeyError,TypeError):
        print(json.dumps(dict(lockedWebAssets=False,realProvider=0,device=0)));return 2
    # This is an explicit native window run, only after existing assets and
    # the original successful single-task fixture, never default UI startup.
    suite=TestSuite([ShowOriginalSourceWeb("test_show_completed_original_session")])
    result=TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() and result.testsRun==1 and not result.skipped else 2


if __name__=="__main__":raise SystemExit(main())
