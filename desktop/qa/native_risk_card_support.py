"""Explicit read-only risk card QA: original Host, no devices/SDK/permissions.

No native window is constructed here; original Linux _run alone binds the
actual pet. No HTTP method can request the QA card or consume its local fact.
"""
from pathlib import Path
from threading import Lock,current_thread,main_thread
import os
import stat

from desktop.assistant import Assistant,delegation
from desktop.assistant.native_parent_risk import ConfirmedRiskFact
from desktop.dsh_visual.pet_scope import Platform,ScopeAccess
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.host import Handler,Host,make_server

PREVIEW_SECONDS=180  # bounded QA window only; not a product parent deadline
QA_DURATIONS=(60,120)  # explicitly chosen on the QA card, no default
QA_CONFIRM_SECONDS=40.


def _confirmed_risk_fact(value):
    return type(value) is ConfirmedRiskFact


class _Denials:
    def __init__(self):
        self.lock=Lock()
        self.counts={"post":0,"direct":0,"screen_open":0,"screen_lease":0,"provider":0}

    def note(self,kind):
        with self.lock:self.counts[kind]+=1

    def snapshot(self):
        with self.lock:return dict(self.counts)

    def command(self,_payload):
        self.note("direct")
        return False

    def open_screen(self,*_,**__):
        self.note("screen_open")
        raise PermissionError("risk card QA cannot open a screen")

    def lease_screen(self,*_,**__):
        self.note("screen_lease")
        raise PermissionError("risk card QA cannot claim a screen or inputs")


class _NoProvider:
    """No SDK, process, key, URL or reply; even an accidental ask is denied."""
    def __init__(self,denials):self._denials=denials
    def ask(self,*_,**__):
        self._denials.note("provider")
        raise PermissionError("risk card QA cannot run a provider")
    def reset(self,*_,**__):pass
    def reset_task(self,*_,**__):pass


class ReadOnlyRiskHandler(Handler):
    """Original UI GETs only. Reject every POST before reading its body."""
    def do_POST(self):
        self.close_connection=True
        qa=getattr(self.server,"_native_risk_card_qa",None)
        if type(qa) is RiskCardQA:qa._denials.note("post")
        if not self.right_host() or not self.authorized() or self.headers.get("Origin")!=self.server.origin:
            return self.reply(404,{"error":"不可访问"})
        return self.reply(409,{"ok":False,"error":"风险确认界面演练仅查看，未授权任何设备。"})


class RiskCardQA:
    """Own one native card attempt; observe a Boolean then revoke immediately.

    The local confirmed fact is never returned to another caller, bound to an
    Attempt or used for capture, action, model or Scope.
    """
    def __init__(self,server,core,platform,receiver,denials):
        self._server,self._core=server,core
        self._profile,self._gateway,self._lane=core.assistant,core.dsh,core._pet_preview
        self._profile_path=self._profile.path
        self._platform,self._receiver,self._denials=platform,receiver,denials
        self._command,self._open,self._lease=core.command,platform.open,platform.screen_lease
        self._window=self._view=self._glib=self._thread=None
        self._presenter=self._timer=None
        self._attempted=self._closed=False
        self._outcome="not_presented"
        self._fact_observed=self._fact_vetoed=False
        self._cleanup_known=True

    def matches(self,server,window=None,view=None):
        if (self._closed or server is not self._server or server.core is not self._core or
                getattr(server,"_native_risk_card_qa",None) is not self or
                server.RequestHandlerClass is not ReadOnlyRiskHandler or
                server.server_address!=("127.0.0.1",server.server_port)):
            return False
        if window is not None or view is not None:
            if window is not self._window or view is not self._view or current_thread() is not self._thread:
                return False
        h=self._core
        try:
            with h.lock:
                if h.assistant is not self._profile or self._profile.path!=self._profile_path:return False
                delegation._scope(self._profile)
                return (not h._closing and type(h) is Host and h.assistant is self._profile and
                        h.dsh_project=="风险界面演练" and type(h.dsh) is _NoProvider and h.dsh is self._gateway and
                        h.command is self._command and h._pet_preview is self._lane and
                        self._lane.enabled is True and self._lane.attempt is None and
                        self._lane._platform is self._platform and self._lane.modes==frozenset({"input"}) and
                        type(self._platform) is Platform and self._platform.destination is self._receiver and
                        type(self._receiver) is LoopbackReceiver and self._receiver.port==server.server_port and
                        self._platform.open is self._open and self._platform.screen_lease is self._lease and
                        not h._dsh_text_only and not h.enable_draft and
                        all(v is None for v in (h.task,h._dsh_task,h._dsh_scope_proposal,h.executor,
                            h.draft_executor,h._owned_x11_draft_executor,h.voice,h._continuous_voice,
                            h._vision,h.timeline,h.hermes,h._dictation_panel,h._external_mock)))
        except Exception:return False

    def bind(self,server,window,view,glib):
        if (current_thread() is not main_thread() or self._thread is not None or
                not self.matches(server) or window is None or view is None):
            raise ValueError("original private native risk QA owner required")
        self._window,self._view,self._glib,self._thread=window,view,glib,current_thread()

    def menu_state(self,server,window,view):
        if self._thread is None or not self.matches(server,window,view):return "风险卡演练不可用（未授权）",False
        if not self._attempted:return "风险确认界面演练（不授权）",True
        if self._outcome=="observed_then_vetoed":return "演练确认已记录并撤回（未授权）",False
        if self._outcome=="presenting":return "风险卡演练进行中（未授权）",False
        return "演练已结束／未取得可用确认（未授权）",False

    def present(self,server,window,view):
        if self._attempted or not self.matches(server,window,view) or self._thread is None:return False
        self._attempted=True
        try:
            from desktop.native.linux_parent_risk import LinuxParentRiskPresentation
            self._presenter=LinuxParentRiskPresentation(server,window,view,
                duration_choices=QA_DURATIONS,confirm_seconds=QA_CONFIRM_SECONDS,qa_preview=self)
            if not self._presenter.show():raise PermissionError("risk QA presentation unavailable")
            self._outcome="presenting"
            self._timer=self._glib.timeout_add(100,self._poll)
            return True
        except Exception:
            self._outcome="unavailable"
            # A constructor that failed before returning cannot attest
            # that a partially created actual native dialog retired.
            if self._presenter is None:self._cleanup_known=False
            self._retire_presenter()
            self._exit_on_unknown()
            return False

    def _exit_on_unknown(self):
        if self._cleanup_known or current_thread() is not self._thread:return
        # Only this explicitly commissioned original QA pet, not another
        # application's window. A request is not proof of native cleanup.
        try:
            if self._window is not None and not self._window.in_destruction():
                self._window.destroy()
        except Exception:pass

    def _retire_presenter(self):
        presenter,self._presenter=self._presenter,None
        if presenter is None:return
        from desktop.native.linux_parent_risk import LinuxParentRiskPresentation
        if type(presenter) is not LinuxParentRiskPresentation:
            self._cleanup_known=False
            return
        try:
            # Permanent veto first; even cleanup failure cannot retain a fact.
            presenter.withdraw()
            if self._fact_observed:self._fact_vetoed=presenter.read_fact() is None
        except Exception:self._cleanup_known=False
        if current_thread() is not self._thread:
            # Never report GTK cleanup from another thread. The actual
            # original owner still destroys its own dialog/window at exit.
            self._cleanup_known=False
            return
        try:
            presenter.close()
            # close() returning, or an own-window destruction request, is
            # NOT a known GTK software exit. Check the actual dialog proof.
            if presenter.presentation_retired_known() is not True:self._cleanup_known=False
        except Exception:self._cleanup_known=False
        if self._fact_observed and not self._fact_vetoed:self._cleanup_known=False

    def _poll(self):
        p=self._presenter
        if p is None or not self.matches(self._server,self._window,self._view):
            self._timer=None;self._outcome="unavailable";self._retire_presenter();self._exit_on_unknown();return False
        try:
            from desktop.native.linux_parent_risk import LinuxParentRiskPresentation
            if type(p) is not LinuxParentRiskPresentation:raise TypeError("invalid risk presentation owner")
            fact=p.read_fact()  # original same-owner exact slot read
            if fact is not None and not _confirmed_risk_fact(fact):
                raise ValueError("invalid inert risk confirmation response")
            if _confirmed_risk_fact(fact):
                # No raw fact goes to the Host, renderer, disk or other caller.
                self._fact_observed=True
                self._timer=None
                self._retire_presenter()
                self._outcome="observed_then_vetoed" if self._cleanup_known and self._fact_vetoed else "veto_or_cleanup_unknown"
                self._exit_on_unknown()
                return False
            if p.presentation_pending():return True
            self._timer=None;self._outcome="dismissed_without_fact"
            self._retire_presenter()
            if not self._cleanup_known:self._outcome="dismissal_cleanup_unknown"
            self._exit_on_unknown()
            return False
        except Exception:
            self._timer=None;self._outcome="unavailable";self._retire_presenter();self._exit_on_unknown();return False

    def close(self):
        # Called by original native owner finally (and QA runner as backup).
        # No async GTK invocation in this method, and no fact reuse.
        if self._closed:return
        self._closed=True
        if self._outcome=="presenting":self._outcome="closed_without_fact"
        self._retire_presenter()
        if not self._cleanup_known and self._outcome=="closed_without_fact":
            self._outcome="close_cleanup_unknown"
        serial,self._timer=self._timer,None
        if serial is not None:
            if current_thread() is not self._thread:
                self._cleanup_known=False
                return
            try:
                if self._glib.MainContext.default().find_source_by_id(serial):self._glib.source_remove(serial)
            except Exception:self._cleanup_known=False

    def observation(self):
        return dict(outcome=self._outcome,qa_attempted=self._attempted,
                    inert_fact_observed=self._fact_observed,inert_fact_vetoed=self._fact_vetoed,
                    presentation_cleanup_known=self._cleanup_known,qa_closed=self._closed,
                    denied=self._denials.snapshot())


def make_readonly_risk_server(profile):
    """Before serving, one actual original Host with a strictly inert ceiling.

    Profile path must be new, under the caller's private temporary directory.
    The CLI only supplies a verified tmpfs temporary directory; tests supply a
    cloud-only fictional temp file. No CLI override to a user profile.
    """
    p=Path(profile)
    parent=p.parent
    st=parent.stat()
    if (parent.is_symlink() or not stat.S_ISDIR(st.st_mode) or stat.S_IMODE(st.st_mode)!=0o700 or
            st.st_uid!=os.getuid() or p.exists() or p.is_symlink()):
        raise ValueError("new private fictional QA profile required")
    server=make_server(None)  # reserve the sole original local UI port; not serving
    try:
        denials=_Denials()
        platform=Platform()
        receiver=LoopbackReceiver(server.server_port)
        platform.destination=receiver  # the same server denies all POSTs
        platform.open,platform.screen_lease=denials.open_screen,denials.lease_screen
        core=Host(Assistant(p),dsh=_NoProvider(denials),dsh_project_name="风险界面演练",
                  scope_access=ScopeAccess(platform,frozenset({"input"})))
        core.command=denials.command  # instance-only direct-command denial
        core.detail="本次只演练风险确认界面。右键原小黑球选择演练；不会启用麦克风、看屏、模型或电脑输入。"
        server.core=core
        server.RequestHandlerClass=ReadOnlyRiskHandler
        qa=RiskCardQA(server,core,platform,receiver,denials)
        server._native_risk_card_qa=qa
        if not qa.matches(server):raise RuntimeError("unsafe risk QA configuration")
        return server,qa
    except BaseException:
        server.server_close()
        raise
