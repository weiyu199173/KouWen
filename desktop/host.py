"""Local integration entry point. Browser-hosted engineering build, not installer."""
import argparse
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
import hmac
import json
import math
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import threading
import time
import unicodedata
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import webbrowser
import weakref

from desktop.assistant import Assistant, ChatEndpoint
from desktop.assistant import delegation, dsh_project, visual_progress, task_history

from desktop.assistant.dsh import DesktopScopeSuggestion,DshGateway,DshTurnFailure
from desktop.assistant.hermes_gateway import (
    HERMES_LOOPBACK_PORT, HermesAccessRejected, HermesConnectionRefused, HermesGateway,
)
from desktop.assistant.session import (
    RECENT_DIALOGUE_COMMAND, RESULT_LOOKUP_COMMANDS, UnsafeProfileLink, UnsafeProfilePermission,
    is_memory_source_query,
)
from desktop.assistant.hermes_text_fixture import HermesTextFixture, DESTINATION as HERMES_FIXTURE_DESTINATION
from desktop.assistant.external_text_policy import MockTextPreview, SessionTextConsent, TextMode
from desktop.execution.calculator import validate_expression
from desktop.execution.editor_draft import canonical_text
from desktop.grounding.order_demo import match_demo
from desktop.grounding.order_pet_preview import OrderPetPreview
from desktop.observation_ledger import observation_view_identity, with_current_observation_view
from desktop.monitor_status import MONITOR_CLOSE_NOTE, MonitorTarget, stop_confirmed_target
from desktop.grounding.plan_preview_fixture import Evidence, PlanPreview, canned_stream
from desktop.grounding.vision_review import VisionProvider, VisionReview
from desktop.task_review import project_task_review
from desktop.scheduler.foreground import CalculatorReviewQueue
from desktop.timeline import Timeline
from desktop.voice.commands import normalize_calculator

_DSH_FAILURE_DETAILS = {
    "credentials": "DeepSeek 认证未通过。请核对密钥是否有效、是否有接口权限，并在本机重新填写。",
    "quota": "DeepSeek 报告额度不足。请在 DeepSeek 核对账户余额或用量上限。",
    "rate_limited": "DeepSeek 暂时限流。请稍后手动重试。",
    "connection": "DSH 连接异常或超时，无法确认服务端结果。请先检查网络，再决定是否手动重试。",
}

WEB = Path(__file__).parent / "pet" / "web"
ASSETS = {"/": ("index.html", "text/html"), "/pet.css": ("pet.css", "text/css"),
          "/pet.js": ("pet.js", "text/javascript"), "/bridge.js": ("bridge.js", "text/javascript"),
          "/task-review.js": ("task-review.js", "text/javascript"),
          "/task-briefing.js": ("task-briefing.js", "text/javascript"),
          "/pet-interaction.css": ("pet-interaction.css", "text/css"),
          "/visual-refresh.css": ("visual-refresh.css", "text/css"),
          "/pearl-components.css": ("pearl-components.css", "text/css"),
          "/window-glass.css": ("window-glass.css", "text/css"),
          "/black-hole.js": ("black-hole.js", "text/javascript"),
          "/layered-orb.js": ("layered-orb.js", "text/javascript"),
          **{f"/{asset}": (asset, "image/webp") for asset in
             (*(f"face-{i}.webp" for i in range(9)), *(f"disk-{i}.webp" for i in range(9)), "wave-10.webp")}}
TIMELINE_ASSETS = {"/order-demo.js": ("order-demo.js", "text/javascript"),
                   "/order-preview.js": ("order-preview.js", "text/javascript"),
                   "/timeline": ("timeline.html", "text/html"),
                   "/timeline.js": ("timeline.js", "text/javascript"),
                   "/timeline.css": ("timeline.css", "text/css")}
CALC = re.compile(r"(?:请\s*)?(?:帮我\s*)?(?:(?:打开)?(?:系统)?计算器[，,：:\s]*)?(?:算(?:一下)?|计算)\s*([0-9]{1,3})\s*([+\-×*÷/])\s*([0-9]{1,3})[。！!]?")


EDITOR_DRAFT = re.compile(
    r"(?:请\s*)?(?:帮我\s*)?在系统编辑器(?:里|中)?\s*"
    r"(?:写|新建|创建)(?:一份|一条)?未保存草稿[：:](.*)", re.S)

OWNED_X11_DRAFT_PREFIX = "在自有 X11 测试窗写草稿"
OWNED_X11_DRAFT = re.compile(re.escape(OWNED_X11_DRAFT_PREFIX) + r"[：:]([0-9]{4,12})")

FIRST_USE = "我在。输入「你能做什么」，看看现在能用哪些功能。"
DSH_TEAM_CLOUD_TEXT=("本轮 DSH 官方团队仅文字已在本机确认确切目标与可计费范围。发送同一目标一次，最多20次模型流、每次512输出token；不是费用硬上限。不看屏、不录音、不操作电脑。")
DSH_NATIVE_TEXT = ("已开启 DSH 仅文字通道。发送「DSH 问题」才将文字及本次 DSH 对话上下文交给 DeepSeek，"
                   "模型列表查询可能联网，对话可能计费及由服务留存。每次文字请求限定最多1024个输出 token（不是费用硬上限）。"
                   "答复以实际文字回执为准；不看屏、不录音、不操作电脑。")
DSH_NATIVE_FIXTURE_TEXT = ("DSH 仅文字通道：本机虚构 SDK 回环，不是真实模型，不发送到 DeepSeek 或计费；"
                           "仅使用虚构测试文字。每次请求限定1024个输出 token；不看屏、不录音、不操作电脑。")
VOICE_NOT_CONFIGURED = "本机语音未配置，麦克风未开启。你可以直接用文字输入。"
_QUEUE_CALC = re.compile(r"(紧急)?排队\s*((?:计算|算).{1,64})")
HELP_COMMANDS = frozenset(("你能做什么","我能做什么","功能说明"))
# A named recipient must never fall back to another model. Match Unicode
# whitespace as the delimiter without normalizing or reinterpreting the body.
HERMES_TEXT = re.compile(r"(?ai:hermes)(?:\s(.*))?", re.DOTALL)
MAX_SAFE_INTEGER = 2**53 - 1
SNOOZE_DUE_KIND = "snooze_due_reminder"
VISION_REVIEW_KINDS = frozenset(("vision_prepare", "vision_confirm", "vision_withdraw"))

EXTERNAL_MOCK_DESTINATION = "本机模拟服务"
EXTERNAL_MOCK_BUDGET_S = 6.0
_VOICE_SHUTDOWN_BUDGET_S = 1.0
_VOICE_SHUTDOWN_UNKNOWN = (
    "退出前未能确认麦克风已释放。语音指令已停用；请检查系统麦克风状态。"
)


def _voice_shutdown_confirmed(voice, worker):
    """A worker ending is not by itself proof of microphone release."""
    if worker is not None:
        if (not isinstance(worker, threading.Thread) or worker is threading.current_thread()
                or worker.ident is None):
            return False
        deadline = time.monotonic() + _VOICE_SHUTDOWN_BUDGET_S
        worker.join(timeout=max(0.0, deadline - time.monotonic()))
        if worker.is_alive():
            return False
    # Use the controller's non-blocking readiness snapshot, not a device read.
    read = getattr(voice, "try_draft_view", None)
    current = read() if callable(read) else None
    if current is None:
        return False
    state = current[0]
    return (state.get("active") is False and state.get("stage") in ("off", "error", "expired"))
EXTERNAL_MOCK_SYSTEM = "这是虚空叩问开发联调。只返回普通文字，不调用工具，不声称执行了本机操作。"

@dataclass(frozen=True, slots=True)
class MockTextFixture:
    """Explicit trusted test injection only. Never a provider or an HTTP option."""

    respond: Callable[[list[dict[str, str]]], str] = field(repr=False)

    def __post_init__(self):
        if not callable(self.respond) or isinstance(getattr(self.respond, "__self__", None), ChatEndpoint):
            raise TypeError("测试需要显式的本机模拟处理器，不能直接使用提供商端点。")

def _mock_text(value, *, limit=4000):
    if type(value) is not str or len(value) > limit:
        return None
    stripped = value.strip()
    if not stripped or any(c not in "\n\t" and unicodedata.category(c) in {"Cc", "Cf", "Cs"} for c in stripped):
        return None
    if len(stripped.encode("utf-8")) > limit * 4:
        return None
    return stripped

@dataclass(frozen=True)
class PendingTask:
    id: str
    kind: str
    args: tuple
    owned_x11_scope: tuple[Assistant, Path] | None = None

    @property
    def label(self):
        if self.owned_x11_scope is not None:
            return "自有 X11 草稿测试窗"
        return "系统编辑器" if self.kind == "editor_draft" else "系统计算器"


@dataclass(slots=True)
class _LocalReply:
    id: str = field(default_factory=lambda: secrets.token_hex(12))
    revoked: bool = False
    dsh: bool = False
    hermes: bool = False
    send_admitted: bool = False
    history_profile: tuple | None = None
    official_session: object = field(default=None,repr=False)


@dataclass(frozen=True,slots=True)
class _DesktopScopeProposal:
    task: object
    profile: object
    selection: object
    turn: _LocalReply
    serial: int
    need: str


class _TextSubmission(dict):
    """One HTTP text submission; review focus metadata is not a request field."""

    __slots__ = ("review_task_id", "blocked_by_review_task_id", "dsh_display", "dsh_text_turn")

    def __init__(self, data):
        super().__init__(data)
        self.review_task_id = None
        self.blocked_by_review_task_id = None
        self.dsh_display = None
        self.dsh_text_turn = None  # non-authority, only exact accepted native text submission


def _draft_submission_count(receipt):
    """A bounded display value is not evidence. None means the count is unknown."""
    count, sent = receipt.get("submittedCount"), receipt.get("sent")
    if type(count) is not int or count not in (0, 1) or sent is not bool(count):
        return None
    if count == 0 and (receipt.get("status") == "verified" or
                       "length" in receipt or "evidence" in receipt):
        return None
    return count


class SupervisedSession:
    """One microphone turn scope across foreground windows, never a blanket text approval."""
    def __init__(self, host, owner):
        self.host, self.owner = host, owner
        self.until = time.monotonic() + 3
        self.task_id = None
        self.ready = False

    def current(self):
        return time.monotonic() < self.until

    def pulse(self):
        if not self.current():
            return False
        self.until = time.monotonic() + 3
        self.ready = True
        return True

    @staticmethod
    def matches(text):
        return CALC.fullmatch(normalize_calculator(text).strip()) is not None

    def submit(self, text, permit):
        with self.host.lock:
            if self.host.executor is None or not self.ready or not self.current() or not self.matches(text) or not permit():
                return False
            request = _TextSubmission({"kind": "text", "text": text})
            if not self.host._command(request) or not request.review_task_id:
                return False
            self.task_id = request.review_task_id
            return self.host.approve(self.task_id)

    def end(self):
        with self.host.lock:
            self.until = 0
            if self.task_id:
                self.host.stop(self.task_id)
                self.task_id = None


@dataclass(frozen=True)
class _MonitorStopOffer:
    id: str
    profile: Assistant
    target: MonitorTarget
    deadline: float


@dataclass(frozen=True, slots=True, eq=False)
class _SpeechWitness:
    task: delegation.Delegation | None
    profile: object
    project: str | None


@dataclass(frozen=True, slots=True, eq=False)
class _VisualProgressView:
    profile: Assistant
    path: Path
    project: str | None
    selection: object
    stamp: object


class Host:
    def __init__(self, assistant, executor=None, *, draft_executor=None, enable_draft=False,
                 external_mock=None, dictation_fixture=None, timeline=False, plan_fixture=None, native_fixture_preview=False,
                 hermes=None, dsh=None, dsh_project_name=None, monitor_stop=False, owned_x11_draft_executor=None, vision_provider=None,
                 scope_access=None, dsh_text_only=False):
        if type(dsh_text_only) is not bool:
            raise ValueError("invalid DSH text-only configuration")
        if dsh_text_only and (dsh is None or scope_access is not None or hermes is not None
                or timeline or monitor_stop or vision_provider is not None or executor is not None
                or draft_executor is not None or enable_draft or owned_x11_draft_executor is not None
                or dictation_fixture is not None or external_mock is not None or plan_fixture is not None
                or native_fixture_preview or getattr(assistant,"local_model",None) is not None):
            raise ValueError("DSH text-only entry cannot provide other receivers or device capabilities")
        self._dsh_scope_request_fixture=type(dsh) is DshGateway and dsh.is_scope_request_fixture
        self._dsh_natural_scope_request_fixture=type(dsh) is DshGateway and dsh.is_natural_scope_request_fixture
        if self._dsh_scope_request_fixture and (dsh_text_only!=self._dsh_natural_scope_request_fixture or scope_access is not None or hermes is not None
                or timeline or monitor_stop or vision_provider is not None or executor is not None
                or draft_executor is not None or enable_draft or owned_x11_draft_executor is not None
                or dictation_fixture is not None or external_mock is not None or plan_fixture is not None
                or native_fixture_preview or getattr(assistant,'local_model',None) is not None
                or getattr(assistant,'external_model',None) is not None):
            raise ValueError('Desktop scope-request fixture is metadata only, with no other models or device capabilities')
        self._dsh_scope_proposal=None;self._dsh_scope_serial=0
        self._dsh_text_only = dsh_text_only
        self._native_text_serial = 0
        self._native_text_brief = None
        self._native_team_brief = None
        self._task_history_ticket = None
        self._task_history_view = None
        self._task_history_latest_cursor = self._task_history_older_cursor = self._task_history_page_pending = None
        self._task_history_clear_serial = 0
        self._task_history_probe = True
        self._dsh_team_fixture = getattr(dsh, "is_team_fixture", None) is True
        self._dsh_team_mode = getattr(dsh,"is_team_mode",None) is True
        self._dsh_natural_team_fixture = type(dsh) is DshGateway and dsh.is_natural_team_fixture
        if self._dsh_team_mode and not dsh_text_only or self._dsh_team_fixture and getattr(dsh,"is_loopback_fixture",None) is not True:
            raise ValueError("Team requires explicit native text Host")
        self._dsh_text_receiver = ("local_fixture" if getattr(dsh,"is_loopback_fixture",None) is True else "deepseek") if dsh_text_only else None
        if vision_provider is not None and type(vision_provider) is not VisionProvider:
            raise TypeError("vision_provider requires trusted application configuration")
        self._monitor_stop_enabled = monitor_stop is True and sys.platform == "linux"
        self._monitor_offer = self._monitor_pending = None
        if dsh is not None and hermes is not None:
            raise ValueError("同一桌宠只能启用一个主 Agent。")
        self._dsh_project = dsh_project.validate(dsh_project_name) if dsh_project_name is not None else None
        self.dsh = dsh
        from desktop.assistant.pet_preview import PetPreview
        if scope_access is not None and dsh is None:
            raise ValueError('supervised review requires DSH')
        self._pet_preview = PetPreview(scope_access, enabled=not dsh_text_only)
        # Never adopt a persisted row on restart. Only an explicit send opens a task.
        self._dsh_task = self._dsh_profile = self._dsh_speech = self._dsh_taken = None
        self._draft_dsh_witness = self._dsh_completed = None
        self._dsh_unknown_stop = None  # exact natural task; no automatic Stop replay
        self._ordinary_amend=None
        self._dsh_paused = False
        self._continuous_voice = None  # trusted isolated continuous fixture only
        self._dsh_view = None
        self.hermes = hermes
        # Request evidence lives only in this Host. Never promote a transport
        # observation into a server task receipt or local tool authorization.
        self._hermes_request_state = "not_waiting"
        self.timeline = Timeline() if timeline else None
        self._order_preview = OrderPetPreview() if timeline else None
        self._native_fixture_preview = native_fixture_preview is True and self._order_preview is not None
        self._revision = 0
        self._assistant = assistant
        self.executor = executor
        self.draft_executor = draft_executor
        self.enable_draft = enable_draft is True
        self._owned_x11_draft_executor = (
            owned_x11_draft_executor if sys.platform == "linux" and callable(owned_x11_draft_executor) else None)
        self.lock = threading.RLock()
        self._plan_preview = (PlanPreview(self.lock, self._current_plan_evidence, plan_fixture)
                              if timeline and callable(plan_fixture) else None)
        self.cancel = threading.Event()
        self.task = None
        self.detail = (DSH_NATIVE_FIXTURE_TEXT if self._dsh_text_receiver=="local_fixture" else
                       DSH_TEAM_CLOUD_TEXT if self._dsh_team_mode else DSH_NATIVE_TEXT if self._dsh_text_only else FIRST_USE)
        self.phase = "idle"
        self._native_target = None
        self._native_seq = 0
        self._receipt = None
        # Receipt is retained for native evidence; this bit binds it only to
        # the status currently shown, not a later text/help/error response.
        self._receipt_current = False
        # Fallback for non-persistent adapters and local save failures.
        self._result_gap = None
        self._unsaved_result_readback = None
        self._worker = None
        self._execution_lease = None
        self._result_archiving = None
        self._calculator_queue = CalculatorReviewQueue()
        self._closing = False
        self._voice_ctl = threading.RLock()
        self._voice_stop_epoch = 0
        self.voice = None
        self._voice_draft = self._voice_draft_publication = None
        self._dictation_panel = None
        if dictation_fixture is not None:
            from desktop.voice.dictation_panel_fixture import DictationPanel
            self._dictation_panel = DictationPanel(dictation_fixture)
        # Deliberate test harness injection only; no CLI or browser provider/url/key settings.
        self._external_mock = external_mock if type(external_mock) in (MockTextFixture, HermesTextFixture) else None
        self._hermes_fixture_session = (
            "fixture-" + secrets.token_hex(16) if type(self._external_mock) is HermesTextFixture else None
        )
        self._external_consent = SessionTextConsent(secrets.token_hex(16))
        if self._external_mock is not None:
            self._external_consent.configure(TextMode.MOCK)
        self._external_active = None
        self._external_thread = None
        self._external_timer = None
        self._reply_source = None
        self._published_observation = None
        self._published_result = None
        self._published_memory_source = None  # exact current single-note read, memory only
        self._published_visual_progress = self._displayed_visual_progress = None
        self._visual_selection = object()
        self._published_recent_dialogue = None
        self._observation_poll = False
        self._local_reply = None
        self._vision = (VisionReview(self.lock, vision_provider, lambda: self.assistant,
                                     self._vision_context_active_locked)
                        if vision_provider is not None else None)

    @property
    def assistant(self):
        return self._assistant

    @assistant.setter
    def assistant(self, profile):
        with self.lock:
            if profile is not self._assistant:
                self._retire_dsh_owner_locked()
                self._assistant = profile

    @property
    def dsh_project(self):
        return self._dsh_project

    @dsh_project.setter
    def dsh_project(self, project):
        project = dsh_project.validate(project) if project is not None else None
        with self.lock:
            if project != self._dsh_project:
                self._retire_dsh_owner_locked()
                self._dsh_project = project

    def _reset_task_history_view_locked(self):
        self._task_history_view=None
        self._task_history_latest_cursor=self._task_history_older_cursor=self._task_history_page_pending=None

    def _retire_dsh_owner_locked(self):
        self._task_history_ticket=None
        self._reset_task_history_view_locked()
        self._task_history_clear_serial+=1
        self._task_history_probe=True
        # A -> B -> A is still a new selection. An outstanding query/edit
        # cannot adopt it even if the profile, project and run number match.
        self._visual_selection = object()
        self._dsh_scope_proposal=None
        self._published_visual_progress = self._displayed_visual_progress = None
        if self._reply_source in ("visual_progress", "visual_progress_edit", "visual_progress_stop"):
            self._reply_source = None
            self.phase, self.detail = "error", "看屏进度的项目或档案已变更，请重新查看。"
        task = self._dsh_task
        if self._task_matches(task):
            self._dsh_paused = True
            if self._dsh_unknown_stop is not task:
                delegation.revoke(self.assistant, task)
            self._reset_dsh_task(task)
            # Keep an in-flight request object only to drain its local receipt;
            # its current/admission callbacks already fail after this switch.
            if self._reply_source == "dsh_text_reply":
                self._reply_source = self._dsh_view = None
                self.phase, self.detail = "done", "档案或项目已更换，未接续旧委托。"
        self._dsh_task = self._dsh_profile = self._dsh_completed = None
        self._dsh_unknown_stop = None
        self._dsh_speech = self._dsh_taken = None

    def _vision_context_active_locked(self):
        # Independent screenshot review cannot borrow an existing DSH identity.
        return (not self._task_matches(self._dsh_task) and not self._closing and self.task is None and self._local_reply is None
                and self._external_thread is None and self._external_active is None
                and self.phase in ("idle", "done", "error", "paused"))

    def _project_vision_review(self, state):
        if self._vision is not None and not self._closing:
            state["visionReview"] = self._vision.project()
        return state

    def _mock_preview_locked(self):
        proposal = self._external_consent.pending
        return proposal if self._external_consent.mode is TextMode.MOCK and type(proposal) is MockTextPreview else None

    def _external_prepare(self, text):
        text = text.strip() if type(text) is str and len(text) <= 1000 else None
        with self.lock:
            if (text is None or self._closing or self._external_mock is None or self.task is not None
                    or self.phase in ("acting", "stopping", "thinking", "awaiting_approval")
                    or self._external_active or self._external_thread
                    or (self._vision is not None and self._vision.busy)):
                return False
            if self._task_matches(self._dsh_task) and not self._dsh_stop_locked(self._dsh_task):
                return False
            if self._external_consent.prepare_mock(text,secrets.token_hex(12)) is None:
                return False
            if self._vision is not None:
                self._vision.withdraw()
            self.phase = "awaiting_approval"
            self.detail = (
                f"接收方：{HERMES_FIXTURE_DESTINATION}。只交给本机替身本次文字；同一个会话可沿用模拟上下文。"
                "不是实际模型 API，不会执行电脑操作。"
                if self._hermes_fixture_session is not None else
                "确认后，仅把本次文字交给本机模拟服务。不是实际模型 API，不会执行电脑操作。"
            )
            self._receipt = None
            self._receipt_current = False
            self._reply_source = None
            return True

    def _rotate_hermes_fixture_locked(self):
        if self._hermes_fixture_session is not None:
            self._hermes_fixture_session = "fixture-" + secrets.token_hex(16)

    def _external_clear_request_locked(self, mode):
        if mode == "decline":
            proposal = self._mock_preview_locked()
            if proposal is None or not self._external_consent.decline(proposal.ref):
                return False
            self.detail = "已取消，文字未交给模拟服务。"
        else:
            if self._external_active is None:
                return False
            self._external_consent.cancel_mock(self._external_active.ref)
            self._external_active = None
            # The fixture may already have applied a canceled/expired turn.
            self._rotate_hermes_fixture_locked()
            if self._external_timer is not None:
                self._external_timer.cancel()
                self._external_timer = None
            if mode == "timeout":
                self.detail = "模拟请求等待超时，迟到答复将被丢弃；服务可能已收到文字。"
            else:
                self.detail = "已取消等待，迟到答复将被丢弃；服务可能已收到文字。"
        self._reply_source = None
        self.phase = "error" if mode == "timeout" else "paused"
        return True

    def _external_action(self, kind, request_id):
        if type(request_id) is not str or len(request_id) != 24:
            return False
        with self.lock:
            if self._closing:
                return False
            if kind == "external_cancel":
                return bool(self._external_active and self._external_active.request_id == request_id
                            and self._external_clear_request_locked("cancel"))
            proposal = self._mock_preview_locked()
            if proposal is None or proposal.request_id != request_id or self._external_mock is None:
                return False
            if kind == "external_decline":
                return self._external_clear_request_locked("decline")
            if kind != "external_confirm" or self._external_active or self._external_thread:
                return False
            request = self._external_consent.accept_mock(proposal.ref)
            if request is None:
                return False
            self._external_active = request
            self.phase = "thinking"
            self.detail = "正在等待本机模拟服务返回文字。"
            timer = threading.Timer(EXTERNAL_MOCK_BUDGET_S, self._external_timeout, args=(request,))
            timer.daemon = True
            worker = threading.Thread(target=self._external_execute, args=(request,), daemon=True,
                                      name="xukong-external-mock")
            self._external_timer, self._external_thread = timer, worker
            try:
                timer.start()
                worker.start()
            except RuntimeError:
                self._external_clear_request_locked("cancel")
                self._external_thread = None
                self.phase = "error"
                self.detail = "未能启动本机模拟请求。"
                return False
            return True

    def _external_timeout(self, request):
        with self.lock:
            if self._external_active is request:
                self._external_clear_request_locked("timeout")

    def _external_execute(self, request):
        answer = None
        try:
            with self.lock:
                if (self._closing or self._external_active is not request
                        or not self._external_consent.current_mock(request.ref)
                        or self._external_mock is None):
                    return
                fixture = self._external_mock
                fixture_session = self._hermes_fixture_session
            if type(fixture) is HermesTextFixture:
                answer = fixture.complete(fixture_session,request.text)
            else:
                answer = _mock_text(fixture.respond([{"role":"system","content":EXTERNAL_MOCK_SYSTEM},
                                                    {"role":"user","content":request.text}]))
        except Exception:
            pass  # No exception message, user text, credentials or endpoint in UI/logs.
        finally:
            with self.lock:
                self._external_thread = None
                if self._external_active is request:
                    current = self._external_consent.cancel_mock(request.ref)
                    self._external_active = None
                    if self._external_timer is not None:
                        self._external_timer.cancel()
                        self._external_timer = None
                    if current and not self._closing:
                        if answer is None:
                            self._rotate_hermes_fixture_locked()
                            self.phase = "error"
                            self.detail = "没有收到可用的模拟答复；未切换服务，没有执行电脑操作。"
                        else:
                            self.phase = "done"
                            self.detail = answer
                            self._reply_source = "mock_external"

    def configure_voice(self, model_dir, wake_dir=None, *, partials=False):
        if self._dsh_scope_request_fixture:
            raise RuntimeError("本机范围请求演练不能启用真实语音设备。")
        if self._dsh_text_only:
            raise RuntimeError("DSH 仅文字会话不能启用语音设备。")
        if self._dictation_panel is not None:
            raise RuntimeError("Synthetic one-shot fixture cannot coexist with real voice configuration.")
        from desktop.voice.controller import VoiceController
        from desktop.voice.local_asr import LocalASR, PartialStream
        from desktop.voice.mic import Capture, MicrophoneClosed, MicrophoneSessionExpired, SUPERVISED_LIMIT
        decoder = LocalASR(model_dir)
        detector = None
        if wake_dir is not None:
            from desktop.voice.local_kws import LocalKWS
            detector = LocalKWS(wake_dir)
        def start(cancel):
            def check():
                if cancel.is_set():
                    raise MicrophoneClosed("语音已取消。")
                if time.monotonic() >= cancel.deadline:
                    raise MicrophoneSessionExpired("本次麦克风会话已到时限。")
            check()
            if detector is not None:
                detector.validate()
                check()
            decoder.validate()
            check()
            return Capture.start(authorized=True, cancelled=cancel, request_deadline=cancel.deadline,
                                 stamp_frames=self.timeline is not None,
                                 **({"seconds": SUPERVISED_LIMIT} if getattr(cancel, "supervision", None) else {}))
        voice = VoiceController(start, decoder.decode_pcm16, None, None,
                                preview_factory=(lambda: PartialStream(decoder)) if partials else None,
                                detect_wake=detector.find_pcm16 if detector else None,
                                deliver_passive=self._store_passive_voice_draft,
                                withdraw_passive=lambda proof, permit: self._withdraw_passive_voice_draft(
                                    voice, proof, permit),
                                bind_passive_stop=self._bind_passive_voice_stop,
                                bind_dsh_onset=self._bind_dsh_onset if self.dsh is not None else None,
                                timeline=self.timeline)
        with self.lock:
            self.voice = voice

    def _store_passive_voice_draft(self, text, permit):
        with self.lock:
            if self._closing:
                return False
            witness = getattr(permit, "dsh_witness", None)
            if getattr(permit, "dsh_guarded", False) and not self._speech_current_locked(witness):
                return False
            draft = {"id": secrets.token_hex(12), "text": text}
            if witness is not None:
                draft["dshVoiceSource"] = True
            if witness is not None and witness.task is not None:
                draft["dshTask"] = {"taskId": witness.task.task_id, "revision": witness.task.revision}
            if permit() is not True:
                return False
            self._draft_dsh_witness, self._dsh_taken = witness, None
            self._voice_draft = draft
            self._voice_draft_publication = getattr(permit, "publication", None)
            return True

    def _withdraw_passive_voice_draft(self, voice, publication, permit):
        # Voice -> Host lock order. A busy or replaced Host is not evidence
        # that the draft is still current. No retry or Stop follows a miss.
        if not self.lock.acquire(blocking=False):
            return False
        try:
            if (self._closing or self.voice is not voice or publication is None
                    or self._voice_draft is None or self._voice_draft_publication is not publication
                    or permit() is not True):
                return False
            self._voice_draft = self._voice_draft_publication = None
            return True
        finally:
            self.lock.release()

    def _store_voice_draft(self, text):
        with self.lock:
            if self._closing:
                return False
            self._draft_dsh_witness = self._dsh_taken = None
            self._voice_draft = {"id": secrets.token_hex(12), "text": text}
            self._voice_draft_publication = None
            return True

    def take_voice_draft(self, key):
        with self.lock:
            if self._voice_draft and self._voice_draft["id"] == key:
                draft, witness = self._voice_draft, self._draft_dsh_witness
                self._voice_draft = self._voice_draft_publication = self._draft_dsh_witness = None
                self._dsh_taken = None
                if witness is not None:
                    if not self._speech_current_locked(witness):
                        return False
                    self._dsh_taken = draft, witness
                return True
            return False

    def mute_voice(self):
        if self._continuous_voice is not None:self._continuous_voice.withdraw()
        with self._voice_ctl:
            if self._dictation_panel is not None:
                self._dictation_panel.revoke()
            if self.voice is not None:
                thread = self.voice.mute()
                with self.lock:
                    self._dsh_speech = self._dsh_taken = self._draft_dsh_witness = None
                    self._voice_stop_epoch += 1
                    self._voice_draft = self._voice_draft_publication = None
                return thread
            return None

    def pointer(self):
        with self.lock:
            if self.phase != "acting" or not self._native_target:
                return None
            at, event = self._native_target
            return dict(event) if time.monotonic() - at < .7 else None

    def _bind_passive_voice_stop(self):
        # A busy Host grants no voice stop for this capture turn.
        if not self.lock.acquire(blocking=False):
            return None
        try:
            task, cancel = self.task, self.cancel
            scoped = self._dsh_task if self._dsh_lane_visible_locked() else None
            if not self._task_matches(scoped) and (self._closing or task is None or self.phase != "acting" or cancel.is_set()):
                return None
        finally:
            self.lock.release()
        owner_ident, spent = threading.get_ident(), False

        def request(permit):
            nonlocal spent
            if spent or threading.get_ident() != owner_ident:
                return False
            spent = True
            if not self.lock.acquire(blocking=False):
                return False
            try:
                if scoped is not None:
                    return (self._task_matches(scoped) and self._dsh_lane_visible_locked()
                            and permit() is True and self._dsh_stop_locked(scoped))
                if (self._closing or self.phase != "acting" or self.task is not task
                        or self.cancel is not cancel or cancel.is_set() or permit() is not True):
                    return False
                return self.stop(task.id)
            finally:
                self.lock.release()
        return request

    def _withdrawn_history_owner_locked(self):
        turn = self._local_reply
        if (not self._closing and self.phase == "stopping" and turn is not None
                and turn.hermes and turn.revoked and turn.history_profile is not None):
            profile, path = turn.history_profile
            if self.assistant is profile and profile.path == path:
                return turn
        return None

    def review_withdrawn_local_history(self, command):
        # This is not a new foreground turn. No model dispatch, profile write, or
        # mutation of the pending request. Only the requesting view gets text.
        if set(command) != {"kind", "replyId"} or type(command["replyId"]) is not str:
            return None
        with self.lock:
            turn = self._withdrawn_history_owner_locked()
            if turn is None or command["replyId"] != turn.id:
                return None
            profile, path = turn.history_profile
        item = profile._recent_dialogue_reply(path)
        with self.lock:
            if self._withdrawn_history_owner_locked() is turn and item["kind"] == "dialogue_history":
                return item["text"]
        return None

    def _stop_local_reply_locked(self, reply_id):
        pending = self._local_reply
        if (pending is None or pending.revoked or self.phase != "thinking"
                or type(reply_id) is not str or reply_id != pending.id):
            return False
        if pending.dsh and self._task_matches(self._dsh_task) and (self._continuous_voice is not None or self._dsh_task.backend_only is True):
            return self._dsh_stop_locked(self._dsh_task)
        pending.revoked = True
        self.phase = "stopping"
        if pending.dsh:
            self._dsh_paused = True
            self._dsh_speech = self._dsh_taken = None
            task = self._dsh_task
            stopped = self._task_matches(task) and delegation.revoke(self.assistant, task)
            if task is not None:
                self._reset_dsh_task(task)
            if stopped:
                self._dsh_task = self._dsh_profile = None
            self.detail = ("已撤回本轮显示并中断 DSH 会话，已送达的文字无法撤回。" if stopped else
                           "已撤回本机显示，未确认共享委托已停止。")
        elif pending.hermes:
            self._hermes_request_state = "withdrawn"
            self.hermes.session = None
            self.detail = (
                "已撤回本页显示。Hermes 可能仍在处理或记录请求，请在服务端核对。"
                if pending.send_admitted else "已在发送前撤回，文字不会交给 Hermes。"
            )
        else:
            self.detail = "已撤回本次文字回复，等待本机模型结束；迟到答复不会显示或入档。"
        return True

    def stop_current(self):
        with self.lock:
            vision_stopped = self._vision is not None and self._vision.withdraw()
            if self._plan_preview is not None:
                self._plan_preview.invalidate()
            if self._order_preview is not None:
                self._order_preview.revoke()
            if self.task:
                return self.stop(self.task.id)
            if self._mock_preview_locked():
                return self._external_clear_request_locked("decline")
            if self._external_active:
                return self._external_clear_request_locked("cancel")
            if self._local_reply is not None:
                return self._stop_local_reply_locked(self._local_reply.id)
            if self._task_matches(self._dsh_task):
                return self._dsh_stop_locked(self._dsh_task)
            return vision_stopped

    def begin_shutdown(self, *, wait_for_voice=False):
        with self._voice_ctl:
            if self._dictation_panel is not None:
                self._dictation_panel.revoke(closing=True)
            with self.lock:
                # Local group/source teardown remains mandatory, but the
                # exact already-unknown natural Stop is not a new user
                # instruction to retry the shared revocation.
                if self._task_matches(self._dsh_task) and self._dsh_unknown_stop is not self._dsh_task:
                    self._dsh_stop_locked(self._dsh_task)
                self._closing = True
                if self.dsh is not None:
                    self.dsh.reset()
                self._calculator_queue.clear()
                self.stop_current()
                self._external_consent.configure(TextMode.OFF)
                worker = self._worker
                voice = self.voice
            voice_worker = self.mute_voice()
        # Opted into only after the native runner has returned.
        # Neither Host nor voice-control locks may be held while the worker drains.
        if wait_for_voice and ((voice is not None and not _voice_shutdown_confirmed(voice, voice_worker))
                or (self._continuous_voice is not None and not self._continuous_voice.shutdown_confirmed())):
            if sys.stderr is not None:
                try:
                    print(_VOICE_SHUTDOWN_UNKNOWN, file=sys.stderr)
                except OSError:
                    pass  # A packaged GUI is not guaranteed to expose this stream.
        return worker

    def has_due_reminder(self):
        """Local UI presence bit. Never acknowledge or expose reminder contents."""
        return self.assistant.has_due_reminder()

    def snooze_displayed_reminder(self, payload):
        # This is an explicit action on the visible local card, not a text
        # intent. SQLite separately rechecks the first due row in its write.
        if (set(payload) != {"kind", "reminderId", "displayedAt"}
                or payload["kind"] != SNOOZE_DUE_KIND):
            return None
        rid, at = payload["reminderId"], payload["displayedAt"]
        if (type(rid) is not int or type(at) is not int
                or not 1 <= rid <= MAX_SAFE_INTEGER or not 1 <= at <= MAX_SAFE_INTEGER):
            return None
        with self.lock:
            if self._closing:
                return None
        reschedule = getattr(self.assistant,"snooze_due_reminder",None)
        if not callable(reschedule):
            return None
        due = self.assistant.due()
        if not due or due[0]["id"] != rid or due[0]["at"] != at:
            return None
        with self.lock:
            if self._closing:
                return None
        # Do not hold the Host lock across SQLite, which cannot block Stop.
        receipt = reschedule(rid,at)
        if receipt is None:
            return None
        if (type(receipt) is not dict or set(receipt) != {"id","previousAt","at"}
                or any(type(value) is not int for value in receipt.values())
                or receipt["id"] != rid or receipt["previousAt"] != at
                or not at < receipt["at"] <= MAX_SAFE_INTEGER):
            raise RuntimeError("稍后提醒的结果未能确认。")
        return receipt

    def _current_plan_evidence(self):
        if self._closing:
            return None
        raw = self._order_preview.planner_evidence(self.timeline.order_cursor()[0])
        return Evidence(*raw) if raw is not None else None

    def plan_preview_state(self):
        if self._plan_preview is not None:
            return self._plan_preview.view()
        return None

    def order_preview_command(self, data):
        if type(data) is dict and data.get("kind") in ("plan_start", "plan_cancel"):
            if set(data) != {"kind", "lease", "revision"} or type(data["revision"]) is not int:
                raise ValueError("invalid planner request")
            with self.lock:
                if self._plan_preview is None or self._closing or not self._order_preview.owns(data["lease"]):
                    return None
                evidence = self._current_plan_evidence()
                if data["kind"] == "plan_cancel":
                    return self._plan_preview.cancel(data["revision"])
            # The worker may wait for a bounded fixture fragment. No Host lock held.
            return self._plan_preview.start(evidence, data["revision"])
        with self.lock:
            if self._order_preview is None or self._closing:
                return None
            cursor = self.timeline.order_cursor()
            if type(data) is dict and data.get("kind") in ("draft_stage", "draft_take", "draft_proof", "draft_discard"):
                if not self.enable_draft:
                    return None
                return self._order_preview.draft_command(data, cursor)
            return self._order_preview.handle(data, cursor)

    def owned_fixture_read_fence(self):
        """Called before the local window's first witness check. No public input."""
        with self.lock:
            if self._native_fixture_preview and not self._closing:
                return self.timeline.order_cursor()[0]
            return None

    def prepare_owned_fixture_candidate(self, source, dataset, row, read_fence):
        with self.lock:
            if self._native_fixture_preview and not self._closing:
                return self._order_preview.prepare_native(source, dataset, row, read_fence,
                                                          self.timeline.order_cursor()[0])
            return None

    def commit_owned_fixture_candidate(self, source, ticket):
        with self.lock:
            if self._native_fixture_preview and not self._closing:
                return self._order_preview.commit_native(source, ticket, self.timeline.order_cursor()[0])
            return False

    def order_preview_scope(self):
        with self.lock:
            if self._order_preview is not None and not self._closing:
                return self._order_preview.active_scope()
            return None

    def _observation_view_locked(self, target, project_view):
        profile, path, project, run, identity = target
        if profile is not self.assistant or profile.path != path or identity is None:
            raise ValueError("observation profile changed")
        return with_current_observation_view(path, project, run, identity, project_view)

    def _history_public_locked(self,page,*,latest):
        """Bounded display continuation, not a permission or raw DB identity."""
        view=self._task_history_view
        result={k:page[k] for k in ("schema","records","hasMore")}
        result["scope"]=view[1]
        if page["hasMore"] and page["_before"] is not None and self._history_read_allowed_locked():
            anchor=page["_before"]
            prior=self._task_history_latest_cursor if latest else None
            # Keep the latest token stable while the same page remains
            # displayed by polling. Once consumed, mint a different token.
            slot=prior if prior is not None and prior[0] is view and prior[1]==anchor else (view,anchor,secrets.token_hex(16))
            result["cursor"]=slot[2]
        else:slot=None
        if latest:self._task_history_latest_cursor=slot
        else:self._task_history_older_cursor=slot
        return result

    def _history_read_allowed_locked(self):
        continuous=self._continuous_voice
        return (not self._closing and isinstance(self.assistant,Assistant)
                and not (continuous is not None and continuous.local_only)
                and not ((self._dsh_natural_team_fixture or self._dsh_natural_scope_request_fixture) and continuous is None))

    def task_history_page(self,payload):
        """Explicit, one-use, read-only older page of the current observed project."""
        if (type(payload) is not dict or set(payload)!={"kind","scope","cursor"}
                or payload["kind"]!="dsh_history_page"
                or any(type(payload[k]) is not str or re.fullmatch(r"[0-9a-f]{32}",payload[k]) is None for k in ("scope","cursor"))):
            return None
        with self.lock:
            view=self._task_history_view
            if view is None or view[1]!=payload["scope"] or self._task_history_page_pending is not None:return None
            assistant,project,epoch,serial=view[0]
            if (not self._history_read_allowed_locked() or assistant is not self.assistant or project!=self.dsh_project
                    or serial!=self._task_history_clear_serial or epoch is None):
                self._reset_task_history_view_locked()
                return None
            latest=self._task_history_latest_cursor;older=self._task_history_older_cursor
            slot=next((s for s in (latest,older) if s is not None and s[0] is view and s[2]==payload["cursor"]),None)
            if slot is None:return None
            pending=object();self._task_history_page_pending=pending
            if slot is latest:self._task_history_latest_cursor=None
            self._task_history_older_cursor=None
        try:page=task_history.list_before(assistant,project,epoch=epoch,before=slot[1])
        except Exception:page=None
        with self.lock:
            if self._task_history_page_pending is not pending:return None
            self._task_history_page_pending=None
            if (page is None or not self._history_read_allowed_locked() or self._task_history_view is not view
                    or assistant is not self.assistant or project!=self.dsh_project
                    or serial!=self._task_history_clear_serial or page["_epoch"]!=epoch
                    or not task_history.view_current(assistant,project,epoch)):
                # Once a real read has lost this exact view, an externally
                # restored old inode/epoch must not revive its display tickets.
                # Never retire a successor's independently published view.
                if self._task_history_view is view:self._reset_task_history_view_locked()
                return None
            return self._history_public_locked(page,latest=False)

    def snapshot(self, *, native=False):
        with self.lock:
            assistant=self.assistant
            observation_poll=self._observation_poll and isinstance(assistant, Assistant)
            phase, detail, source = self.phase, self.detail, self._reply_source
            sampled_task = self._dsh_task
            sampled_selection = self._visual_selection
            sampled_text_brief = self._native_text_brief
            sampled_team_brief = self._native_team_brief
            history_project, history_serial = self.dsh_project, self._task_history_clear_serial
            history_probe=self._dsh_text_only or self._task_history_probe
            dsh_view = self._dsh_view if source in ("dsh_text_reply", "dsh_text_failed", "dsh_checkpoint") else None
            observation = (self._published_observation
                           if source in ("observation_summary", "observation_resume") else None)
            result_view = self._published_result if source == "local_result_query" else None
            memory_source_view = self._published_memory_source
            if (memory_source_view is not None and
                    (phase!="done" or detail is not memory_source_view[2])):
                self._published_memory_source=memory_source_view=None
            progress_view = self._published_visual_progress if source == "visual_progress" else None
            dialogue_view = self._published_recent_dialogue
            redacted_result = result_view is not None and result_view[2] is None
            if redacted_result:
                result_view = None  # No SQL recheck or automatic reopening of that result.
            tid = self.task and self.task.id
            receipt = dict(self._receipt) if self._receipt and not redacted_result else None
            receipt_current = bool(receipt and self._receipt_current)
            voice_owner, draft, publication = self.voice, self._voice_draft, self._voice_draft_publication
            voice_stop_epoch = self._voice_stop_epoch
            ext_pending = self._mock_preview_locked()
            ext_active = self._external_active
            ext_ready = self._external_consent.mode is TextMode.MOCK and not self._closing
            ext_busy = bool(self._external_thread and not ext_active)
            monitor_offer = self._monitor_offer
            monitor_stop_offer = (
                {"offerId": monitor_offer.id} if monitor_offer and self._monitor_current(monitor_offer)
                and self._monitor_pending is None else None)
            pending = self._local_reply
            local_reply_id = pending.id if pending is not None and not pending.revoked else None
            local_reply_draining = bool(pending is not None and pending.revoked)
            history_owner = self._withdrawn_history_owner_locked()
            task_review = None if self._closing else project_task_review(
                phase, self.task.kind if self.task is not None else None, receipt,
                self.timeline.task_progress(self._revision) if phase == "acting" and self.timeline else None,
                hermes_enabled=self.hermes is not None, hermes_request_state=self._hermes_request_state)
            if (task_review and task_review["operation"] == "editor_draft"
                    and self.task.owned_x11_scope is not None):
                task_review["operation"] = "owned_x11_draft"
            snooze_available = not self._closing and callable(getattr(self.assistant,"snooze_due_reminder",None))
        # Read-only prior observations, never reopen a retired delegation or
        # start a provider. Keep disk reads outside the Host lock.
        observed_history=task_history.list_recent(assistant,history_project) if history_probe and isinstance(assistant,Assistant) else None
        if result_view is not None or dialogue_view is not None:
            due = []  # Sample reminders with the guarded read below.
        elif (redacted_result or progress_view is not None) and isinstance(assistant, Assistant):
            # Retire only the stale result, not later reminders in the currently
            # selected profile. Never open a vanished profile in create mode.
            try:
                due = assistant.read_due_view()
            except (ValueError, OSError, sqlite3.Error):
                due = []
        elif observation_poll:
            try:
                # Do not let an unrelated reminder read delay hiding an
                # observation view whose private ledger is momentarily locked.
                due = assistant.due(nonblocking=True)
            except sqlite3.OperationalError as exc:
                if (getattr(exc,"sqlite_errorcode",0) & 0xff) not in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED):
                    raise
                due = []  # This poll has no displayable reminders; nothing was dismissed.
        else:
            due = assistant.due()
        state = {"phase": phase, "detail": detail, "taskId": tid, "receipt": receipt,
                 "receiptCurrent": receipt_current, "reminder": due[0] if due else None,
                 "taskReview": task_review}
        if self._dsh_text_only:
            # This is configured scope, not a provider connection or an
            # execution receipt. There is no preview/permission offer.
            state["dshTextOnly"] = True
            state["dshTextReceiver"] = self._dsh_text_receiver
            if self._dsh_team_mode:
                state["dshTeamMode"] = True
            if self._dsh_natural_team_fixture:
                state["dshNaturalTeamFixture"] = True
            if self._dsh_natural_scope_request_fixture:
                state["dshNaturalScopeRequestFixture"] = True
        if self.hermes is not None:
            state["hermesEnabled"] = True
        if history_owner is not None:
            state["withdrawnHistoryId"] = history_owner.id
        state.update(
            reminderSnoozeAvailable=snooze_available,
            externalAvailable=ext_ready,
            externalBusy=ext_busy,
            externalApproval=({"requestId": ext_pending.request_id, "text": ext_pending.text,
                               "destination":EXTERNAL_MOCK_DESTINATION} if ext_pending else None),
            externalActive=({"requestId":ext_active.request_id} if ext_active else None),
            replySource=source,
            monitorStopOffer=monitor_stop_offer,
            localReplyId=local_reply_id,
            localReplyDraining=local_reply_draining,
        )
        if self.timeline is not None:
            state["timelineAvailable"] = True
            scope = preview = None
            with self.lock:
                if self._order_preview is not None and not self._closing:
                    voice_fence = self.timeline.order_cursor()[0]
                    scope, preview = self._order_preview.projection(voice_fence)
                    if self.enable_draft:
                        offer, taken = self._order_preview.draft_snapshot(voice_fence)
                        state["orderDraftOffer"], state["orderDraftTakenId"] = offer, taken
            state["orderPreviewScope"] = scope
            if preview is not None:
                state["orderPreview"] = preview
        if native:
            state["dueReminderOccurrences"] = tuple((item["id"], item["at"]) for item in due)
        # Sample speech only after unrelated reminder/timeline work. Voice may
        # publish to the Host, so never acquire its lock under the Host lock.
        voice_projection = self._snapshot_voice_pair(voice_owner, draft, publication)

        def publish_locked():
            if (observed_history is not None and assistant is self.assistant and not self._closing
                    and history_project==self.dsh_project and history_serial==self._task_history_clear_serial
                    and task_history.view_current(assistant,history_project,observed_history["_epoch"])):
                # This random display scope is not the internal epoch or a
                # permission. A cleared/changed profile cannot revive old UI details.
                key=(assistant,history_project,observed_history["_epoch"],history_serial)
                if self._task_history_view is None or self._task_history_view[0]!=key:
                    self._reset_task_history_view_locked()
                    self._task_history_view=(key,secrets.token_hex(16))
                self._task_history_probe=observed_history["_epoch"] is not None
                state["dshTaskHistory"]=self._history_public_locked(observed_history,latest=True)
            else:
                self._reset_task_history_view_locked()
            if source in ("visual_progress_edit", "visual_progress_stop") and (
                    self._closing or self._visual_selection is not sampled_selection
                    or self._reply_source != source or self.detail is not detail):
                denied = dict(phase="error", detail="看屏进度或项目已变更，请重新查看。",
                              replySource=None, taskId=None, receipt=None, receiptCurrent=False,
                              voiceDraft=None, reminder=None)
                if native:
                    denied["dueReminderOccurrences"] = ()
                return denied
            task_now = self._dsh_task
            task_state = delegation.text_state(self.assistant, task_now) if self._task_matches(task_now) else None
            if (task_state is None and self._dsh_paused and self._task_matches(task_now)
                    and delegation.text_stop_pending(self.assistant, task_now)):
                task_state = "paused"  # exact stop latch, DB receipt still pending; allow scoped retry
            if self._dsh_lane_visible_locked() and task_state and task_now is sampled_task:
                state["dshTask"] = {"taskId": task_now.task_id, "revision": task_now.revision,
                                    "paused": self._dsh_paused or task_state == "paused"}
                preview=self._pet_preview.view(self,task_now)
                if preview:state["dshPreview"]=preview
                proposal=self._dsh_scope_proposal
                if (self._dsh_scope_request_fixture and proposal is not None and proposal.task is task_now
                        and proposal.profile is self.assistant and proposal.selection is self._visual_selection
                        and proposal.serial==self._dsh_scope_serial and proposal.turn.send_admitted
                        and not proposal.turn.revoked and task_state=="active" and not self._dsh_paused
                        and self._local_reply is None and self._dsh_completed is task_now
                        and phase=="done" and source=="dsh_text_reply"):
                    state["dshScopeRequest"]={"taskId":task_now.task_id,"revision":task_now.revision,
                        "turn":proposal.serial,"need":proposal.need,"status":"requested_not_authorized"}
            if pending is not None and pending.dsh and (
                    self._closing or self._local_reply is not pending
                    or pending.revoked != local_reply_draining):
                # Reminders and timeline reads may outlive the sampled DSH
                # request. Never publish that request's stop ID again.
                still_draining = (not self._closing and self._local_reply is pending
                                  and pending.revoked and self.phase == "stopping")
                state.update(
                    phase="stopping" if still_draining else "idle",
                    detail=self.detail if still_draining else "文字回复状态已更新，正在刷新。",
                    taskId=None, receipt=None, receiptCurrent=False, taskReview=None,
                    replySource=None, localReplyId=None, localReplyDraining=still_draining,
                    replyRefreshPending=True,
                )
            if dsh_view is not None:
                profile, path, project, stamp = dsh_view
                same = self._dsh_view is dsh_view and self._reply_source == source
                if (not same or (source in ("dsh_text_reply", "dsh_text_failed") and
                                 (task_state != "active" or self._dsh_paused or
                                  (source == "dsh_text_reply" and self._dsh_completed is not task_now)))
                        or self._closing or self.assistant is not profile or not profile._profile_file_current(path)
                        or project != self.dsh_project or not dsh_project.matches(path, project, stamp)):
                    message = "档案或当前回复已变更，本次建议未显示。"
                    if same:
                        if self.dsh is not None:
                            self.dsh.reset()
                        self._dsh_view = self._reply_source = None
                        self.phase, self.detail = "error", message
                    denied = dict(phase="error", detail=message, replySource=None, taskId=None,
                                  receipt=None, receiptCurrent=False, voiceDraft=None, reminder=None)
                    if native:
                        denied["dueReminderOccurrences"] = ()
                    return denied
            # Display evidence only. No goal/prompt/history or authorization
            # in this field, and no generic phase may claim a DSH text turn.
            if (self._dsh_text_only and sampled_text_brief is not None
                    and self._native_text_brief is sampled_text_brief
                    and task_now is sampled_text_brief[0] and task_state == "active"
                    and not self._dsh_paused and "dshTask" in state and not state.get("replyRefreshPending")
                    and self.phase == phase and self._reply_source == source):
                _, text_turn, serial, events = sampled_text_brief
                status = ("waiting" if phase == "thinking" and pending is text_turn
                          and self._local_reply is text_turn and not text_turn.revoked else
                          "reply" if phase == "done" and source == "dsh_text_reply"
                          and dsh_view is not None and self._dsh_completed is task_now else
                          "failed" if phase == "error" and source == "dsh_text_failed"
                          and dsh_view is not None and self._local_reply is None else None)
                if status:
                    state["dshTextTurn"] = {"taskId": task_now.task_id,
                                            "revision": task_now.revision,
                                            "turn": serial, "status": status,
                                            "events": [{"sequence": i+1, "stage": stage}
                                                       for i,stage in enumerate(events)]}
                    if self._continuous_voice is not None and self._continuous_voice.natural_dsh:
                        from desktop.assistant.natural_dsh import local_task_label
                        kind=(self.dsh._natural_access.outcome((task_now.task_id,task_now.revision))
                              if status=="reply" else status)
                        if kind in ("text","search","unverified","waiting","failed"):
                            state["dshNaturalTurn"]={"taskId":task_now.task_id,"revision":task_now.revision,
                                "turn":serial,"summary":local_task_label(task_now.goal),"resultKind":kind}
                            if status in ("waiting","reply"):
                                # Current detail only, never persisted or
                                # attached to an independently revoked turn.
                                budget=self._continuous_voice.natural_budget_observation(
                                    task_now,text_turn.id,terminal=status=="reply")
                                if budget is not None:
                                    state["dshNaturalBudget"]={"taskId":task_now.task_id,
                                        "revision":task_now.revision,"turn":serial,**budget}
                    if self._continuous_voice is not None and getattr(self._continuous_voice,"official_desktop_voice",False):
                        from desktop.assistant.natural_dsh import local_task_label
                        kind=("text" if self.dsh.model_posts==1 and self.dsh.session_id is not None else "unverified") if status=="reply" else status
                        state["dshNaturalTurn"]={"taskId":task_now.task_id,"revision":task_now.revision,
                            "turn":serial,"summary":local_task_label(task_now.goal),"resultKind":kind}
                    if (self._dsh_team_mode and sampled_team_brief is not None
                            and self._native_team_brief is sampled_team_brief
                            and sampled_team_brief[0] is task_now and sampled_team_brief[1] is text_turn
                            and sampled_team_brief[2] == serial
                            and sampled_team_brief[3] is not None):
                        # The pipe already normalized this private observation.
                        # Publish an isolated copy only of the same current Host turn.
                        from copy import deepcopy
                        state["dshTeamTurn"] = deepcopy(sampled_team_brief[3])
            if self._dsh_natural_scope_request_fixture and "dshScopeRequest" in state:
                proposal_view=state["dshScopeRequest"]
                text_view=state.get("dshTextTurn")
                if (text_view is None or text_view["status"]!="reply"
                        or any(proposal_view[k]!=text_view[k] for k in ("taskId","revision","turn"))):
                    state.pop("dshScopeRequest")
            result = self._project_vision_review(state)
            if self._continuous_voice is not None:
                result["continuousVoice"]=self._continuous_voice.view()
                budget=result.get("dshNaturalBudget")
                if budget is not None:
                    voice_view=result["continuousVoice"]
                    released=(voice_view.get("listening") is False
                              and self._continuous_voice.ordinary_released_budget_current(
                                  task_now,text_turn.id,voice_view))
                    if ((voice_view.get("listening") is not True and not released)
                            or voice_view.get("naturalAcceptedTurns")!=budget["acceptedTurns"]):
                        # Source can close while snapshotting. An ordinary
                        # revoked or unknown source suppresses the old meter;
                        # only an exact known normal-release task retains it.
                        result.pop("dshNaturalBudget")
            # A local mute can finish after sampling but before publication.
            # Draft identity alone cannot detect a partial-only stop/reopen.
            if (self._voice_stop_epoch == voice_stop_epoch and self.voice is voice_owner
                    and self._voice_draft is draft and self._voice_draft_publication is publication):
                result.update(voice_projection)
                if (draft and draft.get("dshVoiceSource") and
                        not self._speech_current_locked(self._draft_dsh_witness)):
                    result["voiceDraft"] = None
            elif self._voice_draft is None:
                result["voiceDraft"] = None
            if self._continuous_voice is not None:result["voice"]=self._continuous_voice.capture_view()
            return result

        if dialogue_view is not None:
            profile, path, stamp = dialogue_view
            kept, due = False, []
            if assistant is profile:
                try:
                    kept, due = profile.poll_recent_dialogue_view(path, stamp)
                except (OSError, ValueError, sqlite3.Error):
                    pass
            msg = "对话或档案已变更，旧对话未显示；请重新查看。"
            with self.lock:
                same = self._published_recent_dialogue is dialogue_view
                selected = not self._closing and self.assistant is profile and profile.path == path
                if same and selected:
                    state["reminder"] = due[0] if due else None
                    if native:
                        state["dueReminderOccurrences"] = tuple((item["id"], item["at"]) for item in due)
                    if not kept:
                        self._published_recent_dialogue = None
                        self.phase, self.detail = "error", msg
                        state.update(phase="error", detail=msg)
                    return publish_locked()
                if same:
                    self._published_recent_dialogue = None
                    self.phase, self.detail = "error", msg
                # A delayed old request cannot retire a newer announcement.
                denied = dict(phase="error", detail=msg, replySource=None, taskId=None,
                              receipt=None, receiptCurrent=False, voiceDraft=None, reminder=None)
                if native:
                    denied["dueReminderOccurrences"] = ()
                return denied

        if result_view is not None:
            profile, path, stamp = result_view
            try:
                due = profile.poll_result_view(path, stamp)
                current = True
            except (OSError, ValueError, sqlite3.Error):
                current = False
            # Never wait on a database with the Host lock held. The read
            # describes that local snapshot, not events after it was sampled.
            with self.lock:
                same = self._published_result is result_view and self._reply_source == source
                if current and same and not self._closing and self.assistant is profile and profile.path == path:
                    state["reminder"] = due[0] if due else None
                    if native:
                        state["dueReminderOccurrences"] = tuple((item["id"], item["at"]) for item in due)
                    return publish_locked()
                msg = "此前显示的结果已变更或暂时无法核对。请重新查看上次结果；本次未执行操作。"
                if same:
                    self.phase, self.detail = "error", msg
                    self._published_result = (profile, path, None)  # Latched until explicitly queried again.
                # Do not expose an obsolete result, reminder or input offer
                # captured while the result query was still the active view.
                denied = dict(phase="error", detail=msg, replySource=None, taskId=None,
                              receipt=None, receiptCurrent=False, voiceDraft=None, reminder=None)
                if native:
                    denied["dueReminderOccurrences"] = ()
                return denied
        if progress_view is not None:
            view = progress_view
            try:
                text = visual_progress.read(view.profile, view.path, view.stamp, project=view.project)
            except (OSError, ValueError, sqlite3.Error):
                text = None
            with self.lock:
                same = self._published_visual_progress is view and self._reply_source == source
                if (text is not None and same and not self._closing
                        and self.assistant is view.profile and self.dsh_project == view.project
                        and self._visual_selection is view.selection):
                    try:
                        # The model and body read never hold the Host lock. Only
                        # the final projection holds a non-waiting read fence.
                        state["detail"] = text
                        result = visual_progress.with_current_view(
                            view.profile, view.path, view.stamp, publish_locked, project=view.project)
                        if result.get("replySource") == "visual_progress":
                            self._displayed_visual_progress = view
                        return result
                    except (OSError, ValueError, sqlite3.Error):
                        pass
                msg = "看屏进度或当前档案已变更，请重新查看。"
                if same:
                    self.phase, self.detail = "error", msg
                    self._published_visual_progress = self._displayed_visual_progress = None
                    self._reply_source = None
                denied = dict(phase="error", detail=msg, replySource=None, taskId=None,
                              receipt=None, receiptCurrent=False, voiceDraft=None, reminder=None)
                if native:
                    denied["dueReminderOccurrences"] = ()
                return denied
        if observation is not None:
            # Reminder/voice/preview assembly above may outlast a purge,
            # profile switch or newer Host turn. Authorize the completed
            # snapshot, not an early copy that has not yet been returned.
            with self.lock:
                if self._published_observation is observation and self._reply_source == source:
                    try:
                        return self._observation_view_locked(observation, publish_locked)
                    except (ValueError, OSError, sqlite3.Error):
                        self._published_observation = self._reply_source = None
                        self.phase = "error"
                        self.detail = "观察档案已变更或暂无法核对，本次结果未显示。"
                # The rejected snapshot may also contain cached drafts,
                # previews or private reminder text captured before the switch.
                # Publish only a same-shape denial, not the mixed payload.
                denied = dict(phase="error", taskId=None, replySource=None, receipt=None, receiptCurrent=False,
                              voiceDraft=None, reminder=None,
                              detail="观察档案或当前回复已变更，本次结果未显示。")
                if native:
                    denied["dueReminderOccurrences"] = ()
                return denied
        with self.lock:
            if memory_source_view is not None:
                profile,path,body=memory_source_view
                def same():
                    return (self._published_memory_source is memory_source_view
                            and self.phase=="done" and self.detail is body)
                def current():
                    return (same() and not self._closing and self.assistant is profile
                            and profile._profile_file_current(path))
                if current():
                    result=publish_locked()
                    if current():return result
                # This exact published note is no longer the selected file.
                # Drop old body and never revive it by restoring an observed
                # retired path. A later explicit query can obtain a fresh read.
                msg="档案已变更或暂无法核对，本次记忆来源未显示；请重新查看。"
                if same():
                    self._published_memory_source=None
                    self.phase,self.detail="error",msg
                    self._reply_source=None
                denied=dict(phase="error",detail=msg,replySource=None,taskId=None,
                            receipt=None,receiptCurrent=False,voiceDraft=None,reminder=None)
                if native:denied["dueReminderOccurrences"]=()
                return denied
            return publish_locked()

    def _snapshot_voice_pair(self, voice, draft, publication):
        # The existing publication path enters Voice then Host. Read here
        # without nesting either lock and never wait for a retry or a device.
        if voice is None:
            state = {"available": False, "active": False, "stage": "off", "hint": VOICE_NOT_CONFIGURED}
            return {"voice": state, "voiceDraft": dict(draft) if draft is not None else None}
        read = getattr(voice, "try_draft_view", None)
        if read is None:  # Legacy test doubles, not a configured VoiceController.
            state, owner, ready, proof = voice.view(), None, False, None
        else:
            observation = read()
            if observation is None:
                return {}  # Partial snapshot: do not claim the mic is closed or unavailable.
            state, owner, ready, proof = observation
        if not self.lock.acquire(blocking=False):
            return {}
        try:
            if (self.voice is not voice or self._voice_draft is not draft
                    or self._voice_draft_publication is not publication):
                return {}
            # A replaced controller cannot project the old controller's draft.
            if publication is not None and publication.owner is not owner:
                draft = None
            if ready and (draft is None or proof is None or proof is not publication):
                state = {**state, "hint": ""}
            return {"voice": state, "voiceDraft": dict(draft) if draft is not None else None}
        finally:
            self.lock.release()

    def _trace(self, kind, source="host", observed_ns=None):
        # Task revisions are local counters and cannot be used to approve a task.
        if self.timeline is not None:
            self.timeline.record(self._revision, source, kind, observed_ns)

    def _owned_x11_profile_current(self, task):
        scope = task.owned_x11_scope
        return scope is None or (self.assistant is scope[0] and self.assistant.path == scope[1])

    def _hide_retired_owned_x11_locked(self, task):
        if self.task is not task or self._owned_x11_profile_current(task):
            return False
        self.task = self._native_target = self._receipt = None
        self._receipt_current = False
        self.phase = "error"
        self.detail = "本机档案已变更，旧测试结果不在此处显示。请在原测试环境核对；不会自动重试。"
        return True

    def _worker_busy_locked(self):
        return self._execution_lease is not None or (self._worker is not None and self._worker.is_alive())

    def approve(self, tid):
        with self.lock:
            if (self._closing or self.phase != "awaiting_approval" or self.task is None
                    or self.task.id != tid or self._worker_busy_locked()):
                return False
            task, cancel = self.task, self.cancel
            if self._hide_retired_owned_x11_locked(task):
                return False
            lease = self._execution_lease = object()
            self.phase = "acting"
            self.detail = f"已同意本次{task.label}操作，等待实际读回。"

            def perform():
                try:
                    self._execute(task, cancel)
                finally:
                    with self.lock:
                        if self._execution_lease is lease:
                            self._execution_lease = None

            self._worker = threading.Thread(target=perform, name="xukong-desktop-task")
            self._trace("approved")
            try:
                self._worker.start()
            except RuntimeError:
                self._trace("start_failed")
                self._execution_lease = None
                self._worker = self.task = None
                self.phase, self.detail = "error", "执行线程未能启动，未提交操作。"
                return False
            return True

    def _offer_calculator_locked(self, payload, expression, detail):
        if self._task_matches(self._dsh_task) and not self._dsh_stop_locked(self._dsh_task):
            return False
        if self.executor is None:
            detail = "仅供预览，系统计算器执行已移除。通用看屏操作请运行 python3 -m desktop --help。"
        self.task = PendingTask(secrets.token_hex(12), "calculator", expression)
        self.cancel = threading.Event()
        self._receipt = None
        self._revision += 1
        self._trace(self.task.kind)
        self.phase, self.detail = "awaiting_approval", detail
        if type(payload) is _TextSubmission:
            payload.review_task_id = self.task.id
        return True

    def stop(self, tid, deny=False):
        with self.lock:
            if (self.task is None or self.task.id != tid
                    or self.phase not in ("awaiting_approval", "acting", "stopping")
                    or deny and self.phase != "awaiting_approval"):
                return False
            if self._order_preview is not None:
                self._order_preview.revoke()
            if self.phase == "awaiting_approval":
                self._trace("denied")
                target = self.task.label
                self.task = None
                self._receipt = {"taskId": tid, "status": "not-started"}
                self._receipt_current = True
                self.phase = "paused"
                self.detail = f"已取消，未操作{target}。"
                return True
            if self.phase == "acting" and not deny:
                self.cancel.set()
                self._native_target = None
                self.phase = "stopping"
                self._trace("stop_requested")
                self.detail = (
                    "已收到停止请求；本次操作已读回，正在等待本机回执，不能撤销此前操作。"
                    if self._result_archiving is self.task else "已发出停止请求，正在等待执行器退出。"
                )
                return True
            return self.phase == "stopping" and not deny

    def _execute(self, task, cancel):
        tid = task.id
        owned_x11 = task.owned_x11_scope is not None
        profile = task.owned_x11_scope[0] if owned_x11 else self.assistant
        profile_path = (task.owned_x11_scope[1] if owned_x11
                        else profile.path if isinstance(profile, Assistant) else None)
        is_draft = task.kind == "editor_draft"
        last_stage = None
        owned_steps = 0
        owned_stages = ("opened", "target", "invoked", "readback")

        def cancelled():
            # Platform callbacks may call this next to input. Never take the
            # Host lock or open a database from this revocation check.
            return cancel.is_set() or (owned_x11 and (self._closing or self.task is not task
                        or not self._owned_x11_profile_current(task)))

        def update(e):
            nonlocal last_stage, owned_steps
            observed = time.monotonic_ns() if self.timeline else None
            with self.lock:
                if self._result_archiving is task:
                    return  # Archive only the already observed outcome; do not admit late targets.
                if self.task is task and self.phase == "stopping":
                    self._trace("late_callback", "executor", observed)
                if self.task is task and self.phase == "acting" and not cancelled():
                    if not isinstance(e, dict):
                        return
                    stage, key = e.get("stage"), e.get("control")
                    if type(stage) is str and stage in ("opened", "target", "invoked", "submitted", "readback"):
                        self._trace(stage, "executor", observed)
                        last_stage = stage
                        if owned_x11:
                            owned_steps = (owned_steps + 1
                                if 0 <= owned_steps < len(owned_stages) and stage == owned_stages[owned_steps]
                                else -1)
                    if stage == "target":
                        self._native_target = None
                        x, y, space = e.get("screen_x"), e.get("screen_y"), e.get("space")
                        if (space in ("macos-ax-screen", "windows-uia-screen", "windows-uia-physical")
                                and key in (("draft",) if is_draft else ("clear", "=", "+", "-", "*", "/", *"0123456789"))
                                and all(type(v) in (int, float) and math.isfinite(v) and abs(v) <= 131072 for v in (x, y))):
                            self._native_seq += 1
                            event = {"taskId": tid, "screen_x": x, "screen_y": y, "space": space,
                                     "control": key, "stage": stage, "seq": self._native_seq}
                            self._native_target = time.monotonic(), event
                    elif stage == "invoked" and self._native_target:
                        _, prior = self._native_target
                        if prior["control"] == key:
                            self._native_seq += 1
                            self._native_target = time.monotonic(), {**prior, "stage": stage, "seq": self._native_seq}
        save_failed = False
        generation = None
        if owned_x11:
            with self.lock:
                if self._hide_retired_owned_x11_locked(task):
                    return
        if isinstance(profile, Assistant):
            try:
                generation = profile.begin_result_attempt(cancelled=cancelled)
            except Exception:
                with self.lock:
                    if self._hide_retired_owned_x11_locked(task):
                        return
                    if self.task is task:
                        self._receipt = {"taskId":tid, "status":"not-started"}
                        self._receipt_current = True
                        self.phase, self.detail = "error", "无法记录操作状态，未启动系统操作。"
                        self.task = self._native_target = None
                        self._trace("start_failed")
                return
            if generation is None:
                with self.lock:
                    if self._hide_retired_owned_x11_locked(task):
                        return
                    if self.task is task and self.cancel is cancel:
                        self._receipt = {"taskId": tid, "status": "not-started"}
                        self._receipt_current = True
                        self.phase, self.detail = "paused", f"已取消，本次未启动{task.label}。"
                        self.task = self._native_target = None
                        self._trace("stopped")
                return
        try:
            run = (self._owned_x11_draft_executor if owned_x11
                   else self.draft_executor if is_draft else self.executor)
            if cancelled():
                r = {"status":"stopped", "stopRequested":True, "stopConfirmed":True,
                     "submittedCount":0, "sent":False, "releaseConfirmed":True}  # no adapter started
            else:
                r = (run(*task.args, approved=True, cancelled=cancelled, on_event=update)
                     if run is not None else {"status":"unavailable", "submittedCount":0, "sent":False})
        except Exception:
            r = {"status": "unverified"}
        with self.lock:
            if self.task is not task or self.cancel is not cancel or self._hide_retired_owned_x11_locked(task):
                return
            if not isinstance(r, dict):
                r = {}
            state, value, evidence = r.get("status"), r.get("result"), r.get("evidence")
            buttons = r.get("submitted")
            release_unconfirmed = not is_draft and r.get("releaseConfirmed") is False
            attempted = (_draft_submission_count(r) if is_draft else min(20, len(buttons))
                         if isinstance(buttons, list) else None if release_unconfirmed else 0)
            receipt = {"taskId": tid, "taskKind":task.kind, "status": "unverified",
                       "stopConfirmed": False, "submittedCount": attempted, "lastNativeStage": last_stage}
            msg = None
            if is_draft:
                app, length = r.get("app"), r.get("length")
                readback = (evidence == "owned-x11-pixel-readback" and app == "X11OwnedDraft"
                            and owned_steps == len(owned_stages) and r.get("releaseConfirmed") is True
                            if owned_x11 else
                            evidence == "native-editor-readback" and app in ("Notepad", "TextEdit"))
                if (state == "verified" and readback and type(length) is int
                        and length == len(task.args[0].encode("utf-16-le"))//2 and attempted==1
                        and r.get("freshEmptyVerified") is True and r.get("launched") is True
                        and r.get("openSubmitted") is True and r.get("stopRequested") is False
                        and r.get("stopConfirmed") is False):
                    receipt.update(status="verified", app=app, length=length, evidence=evidence)
                    msg = ("已从自有 X11 测试窗的新画面核对草稿。本次未保存或外发。"
                           if owned_x11 else
                           "已从系统编辑器读回刚才的草稿，内容一致；虚空叩问没有执行保存操作。")
            elif (state == "verified" and not release_unconfirmed and type(value) is int
                  and evidence == "native-calculator-display"):
                a, op, b = task.args
                receipt.update(status="verified", result=value, evidence=evidence)
                msg = f"从系统计算器读回：{a} {op} {b} = {value}。"
            if msg is not None:
                self._result_archiving = task
                self._native_target = None
                if self.phase == "acting":
                    self.detail = "操作已读回，正在保存本机回执。"

        if msg is not None:
            # Slow SQLite archival must not hold the Stop lock. The worker
            # still owns the foreground until this method and its wrapper exit.
            try:
                if generation is not None:
                    if is_draft:
                        profile.record_editor_readback(generation, expected_path=profile_path)
                    else:
                        profile.record_result(msg, generation=generation, expected_path=profile_path)
                elif not is_draft:
                    profile.record_result(msg)  # Legacy non-Assistant adapter.
            except Exception:
                save_failed = True

        with self.lock:
            if self._result_archiving is task:
                self._result_archiving = None
            if self.task is not task or self.cancel is not cancel:
                return
            if not self._owned_x11_profile_current(task) or self.assistant is not profile or (
                    profile_path is not None and profile.path != profile_path):
                self.task = self._native_target = self._receipt = None
                self._receipt_current = False
                self._unsaved_result_readback = self._result_gap = None
                self.phase, self.detail = "error", "档案已变更，本次结果未显示。"
                return
            receipt["stopRequested"] = cancel.is_set()
            self._receipt = receipt
            self._receipt_current = True
            self._unsaved_result_readback = None
            if msg is not None:
                self._result_gap = "editor" if is_draft else "unsaved" if save_failed else None
                if not is_draft and save_failed and generation is not None:
                    self._unsaved_result_readback = (profile, profile_path, generation)
                if owned_x11:
                    receipt["archivedLocally"] = generation is not None and not save_failed
                self.phase = "done"
                failure = ("本机读回凭据未归档。" if owned_x11 else "但未能保存结果。") if save_failed else ""
                self.detail = msg + failure + ("停止请求晚于已完成操作。" if cancel.is_set() else "")
            elif release_unconfirmed:
                display_matched = r.get("displayMatchedBeforeRelease") is True
                self._receipt.update(releaseConfirmed=False, attemptedKeyCount=attempted,
                                     displayMatchedBeforeRelease=display_matched)
                attempts = "按键尝试次数也未确认。" if attempted is None else f"尝试提交 {attempted} 次按键，不代表已送达。"
                readback = "释放前曾读到预期显示，但本次结果仍未确认。" if display_matched else "本次结果未确认。"
                self.phase = "error"
                self.detail = "计算器接口释放未确认。" + attempts + readback + "不会自动重试；请查看系统计算器。"
            elif state == "stopped" and (not is_draft or (
                    cancel.is_set() and r.get("stopRequested") is True
                    and r.get("stopConfirmed") is True and attempted is not None
                    and (not owned_x11 or r.get("releaseConfirmed") is True)
                    and "length" not in r and "evidence" not in r)):
                self._receipt.update(status="stopped", stopConfirmed=True)
                self.phase = "paused"
                self.detail = ("本次测试输入已停止，未提交草稿。"
                               if owned_x11 and attempted == 0 else
                               "本次测试输入已停止，之前可能已提交；未重试。"
                               if owned_x11 else "执行器已退出，不会继续操作。此前可能已有部分操作。")
            elif state == "unavailable" and (not is_draft or attempted == 0):
                self._receipt.update(status="unavailable")
                self.phase, self.detail = "error", f"本系统没有可用的{task.label}操作接口，未获得执行结果。"
            else:
                self.phase, self.detail = "error", f"未能确认{task.label}的结果，不会自动重试；请查看应用当前状态。"
            if self._receipt["status"] == "unverified":
                self._result_gap = "unverified"
            if generation is not None and self._result_gap != "unsaved":
                # The profile is authoritative across restarts and other windows.
                self._result_gap = None
            self._trace(self._receipt["status"], "receipt")
            self.task = None
            self._native_target = None

    def _show_recent_dialogue_locked(self):
        profile=self.assistant
        if not isinstance(profile,Assistant):
            self.phase,self.detail="error","当前档案不支持查看已保存的对话。"
            return True
        path=profile.path
        changed="档案已变更，本次未显示对话。"
        self.phase,self.detail="thinking","正在查看已保存的本机对话。"

        def read():
            with self.lock:
                if self._closing:
                    return
                if self.assistant is not profile or profile.path != path:
                    self.phase,self.detail="error",changed
                    return
            try:
                r=profile._recent_dialogue_reply(path)
                stamp=r.get("_recent_view")
                phase,detail=("done" if r["kind"]=="dialogue_history" else "error"),r["text"]
            except Exception:
                phase,detail,stamp="error","无法读取已保存的本机对话。",None
            with self.lock:
                if self._closing:
                    return
                if self.assistant is not profile or profile.path != path:
                    phase,detail="error",changed
                self.phase,self.detail=phase,detail
                if phase == "done" and stamp is not None:
                    self._published_recent_dialogue=(profile,path,stamp)

        threading.Thread(target=read,daemon=True,name="xukong-recent-dialogue-read").start()
        return True

    def _capabilities_locked(self):
        """Local help from current settings, not model/probe results or data."""
        lines = [
            f"本机文字：试「{RECENT_DIALOGUE_COMMAND}」「查看提醒」「记住：星图在第二章」或「明早九点提醒我核对星图」。",
            "看屏任务可选仅保存状态。用「查看看屏进度」查看，之后可按提示明确填写下一项或忘掉本条。",
            "本版未接入语音播报；助手回复与操作回执显示为文字。",
            "当前桌宠没有原生计算器执行入口。Linux 通用看屏操作请运行 python3 -m desktop --help。",
            ("语音工程入口已配置。明确开启语音后才会尝试打开麦克风；普通听写先核对再发送。"
             if self.voice is not None else VOICE_NOT_CONFIGURED),
            ("已配置本机对话；能否回答以本次模型响应为准。"
             if self.assistant.local_model is not None else "未配置自由对话模型；查看最近对话、记忆和提醒不需要模型。"),
        ]
        if not self._dsh_text_only:
            lines.append("「查看记忆」核对编号后，可用「查看第1条记忆来源」查看已有本机来源和记录时间；旧资料可能未知。")
        lines.append("可用「排队算 3+4」「紧急排队算 5+6」「查看计算队列」「审阅下一项计算」或「清空计算队列」。排队不等于批准。")
        if self.hermes is not None:
            lines.append("用「Hermes 问题」发送本条文字到已配置的智能体，或用「邪月 问题」请求版本分析。服务可能使用外部模型、工具并保存记录。")
        if self.timeline is not None:
            lines.append("时间轴可用「选择窗口」或整屏共享。旧计算指令只作预览，通用看屏操作请运行 python3 -m desktop --help。")
        if self.enable_draft:
            lines.append("未保存草稿入口已开启。写入系统编辑器仍需本次授权和平台支持。")
        if self._owned_x11_draft_executor is not None:
            lines.append("已启用自有 X11 测试窗：试「在自有 X11 测试窗写草稿：1234」。仍需确认，不保存。")
        if self._external_consent.mode is TextMode.MOCK:
            name = "Hermes 文字会话替身" if type(self._external_mock) is HermesTextFixture else "模拟服务"
            lines.append(f"本机{name}仅供联调。用「预览模拟请求」再确认，不会连接真实外部模型。")
        elif self._dsh_text_only:
            lines.append(DSH_NATIVE_FIXTURE_TEXT if self._dsh_text_receiver=="local_fixture" else
                         DSH_TEAM_CLOUD_TEXT if self._dsh_team_mode else DSH_NATIVE_TEXT)
        else:
            lines.append("真实外部模型未接入。")
        return "\n".join(lines)

    def dictation_command(self, payload, ticket):
        panel = self._dictation_panel
        if panel is None or not panel.authorized(ticket):
            return None
        with self._voice_ctl:
            with self.lock:
                admitted = (not self._closing and self.voice is None and self.task is None
                            and self.phase not in {"acting", "stopping", "thinking", "awaiting_approval"})
            return panel.handle(payload, admitted=admitted)  # no controller call under Host.lock

    def _dsh_checkpoint_locked(self, action, text, *, source="text"):
        project = self.dsh_project
        profile = self.assistant
        if project is None or not isinstance(profile, Assistant):
            self.phase, self.detail = "error", "请先指定 --dsh-project 项目名。本次未发送。"
            return True
        path = profile.path
        if not profile._profile_file_current(path):
            self.phase, self.detail = "error", "当前档案已变更，未操作。"
            return True
        try:
            if action in (dsh_project.SAVE, dsh_project.DELETE, dsh_project.RESUME) and self.dsh:
                if self._task_matches(self._dsh_task):
                    if not self._dsh_stop_locked(self._dsh_task):
                        return False
                else:
                    self.dsh.reset()
            if action == dsh_project.RESUME:
                note = dsh_project.checkpoint(path, project, dsh_project.VIEW)
                if not note:
                    self.phase, self.detail = "error", "当前项目没有已保存进度。未发送。"
                    return True
                return self._ask_dsh_locked(dsh_project.resume_prompt(note[1], text), note, task_goal=text, source=source)
            note = dsh_project.checkpoint(path, project, action, text)
        except (sqlite3.Error, OSError, ValueError):
            self.phase, self.detail = "error", "请核对档案状态和输入。进度及续办目标各限 800 字。未发送。"
            return True
        self._reply_source = "dsh_checkpoint"
        self._dsh_view = (profile, path, project, note[0] if note else None) if action == dsh_project.VIEW else None
        message = {dsh_project.SAVE: "已保存本机进度。", dsh_project.DELETE: "本机进度已清除。",
                   dsh_project.VIEW: note[1] if note else "还没有进度。"}[action]
        self.phase, self.detail = "done", f"本机项目 {project} · {message}"
        return True

    def _reset_dsh_task(self, task):
        if self._dsh_scope_proposal is not None and self._dsh_scope_proposal.task is task:
            self._dsh_scope_proposal=None
        self._pet_preview.retire(task)
        # Production Gateway compares its live worker scope under its guard.
        # A delayed local receipt must not close a worker for a successor.
        scoped = getattr(type(self.dsh), "reset_task", None)
        if scoped is None:  # trusted in-process local test adapter
            self.dsh.reset()
        else:
            scoped(self.dsh, task.task_id, task.revision)

    def _dsh_lane_visible_locked(self):
        if (self.phase in ("acting", "awaiting_approval") or self._external_active
                or self._mock_preview_locked()):
            return False
        if self._local_reply is not None:
            return self._local_reply.dsh
        return self.phase not in ("thinking", "stopping")

    def _task_matches(self, task):
        return (task is not None and self._dsh_task is task and self._dsh_profile is self.assistant
                and task.project == self.dsh_project and not self._closing)

    def _persist_task_history_locked(self):
        # A failed SQLite observation write is not a reason to grant, retry,
        # or delay a model/task. The exact real current turn remains authority.
        ticket=self._task_history_ticket
        brief=self._native_text_brief
        if (ticket is None or brief is None or brief[0] is not ticket.task
                or brief[2]!=ticket.turn or self.assistant is not self._dsh_profile):
            return
        tree=self._native_team_brief
        team=tree[3] if tree is not None and tree[0] is ticket.task and tree[2]==ticket.turn else None
        receipt=brief[1].official_session
        if receipt is None:task_history.append(self.assistant,ticket,brief[3],team)
        else:task_history.append(self.assistant,ticket,brief[3],team,official_session=receipt)

    def _dsh_detach_locked(self):
        self._ordinary_amend=None
        self._dsh_scope_proposal=None
        self._native_text_brief = None
        self._native_team_brief = None
        self._task_history_ticket = None
        pending = self._local_reply
        if pending is not None and pending.dsh:
            pending.revoked = True
            self._local_reply = None
        self._dsh_view = self._reply_source = None

    def _dsh_stop_locked(self, task):
        from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
        if not self._task_matches(task):
            return False
        self._dsh_paused = True       # fail closed locally even when the external writer is busy
        self._dsh_speech = self._dsh_taken = None
        stopped = delegation.revoke(self.assistant, task)
        if stopped and self._dsh_unknown_stop is task:
            self._dsh_unknown_stop = None
        elif not stopped and type(self.dsh) is OfficialOrdinaryLink:
            self._dsh_unknown_stop=task
        elif (not stopped and self._continuous_voice is not None
              and (self._continuous_voice.natural_dsh or self._continuous_voice.official_desktop_voice)
              and self._continuous_voice._task is task):
            self._dsh_unknown_stop = task
        if stopped and self._task_history_ticket is not None and self._task_history_ticket.task is task:
            task_history.stopped(self.assistant,self._task_history_ticket)
        self._dsh_detach_locked()
        self._reset_dsh_task(task)
        if stopped:
            self._dsh_task = self._dsh_profile = None
        self.phase = "done" if stopped else "error"
        self.detail = ("已撤销这项委托，已送达的请求或操作仍需核对。" if stopped else
                       "本机已阻断旧回复，但未能确认共享委托已撤销。请核对状态后再试。")
        if self._continuous_voice is not None:self._continuous_voice.task_stopped(task,stopped)
        ordinary_voice=getattr(self,"_ordinary_voice",None)
        if ordinary_voice is not None:
            # An unknown DSH backend stop still retires its audio/receipt,
            # but cannot revoke the owner's independent ordinary dialogue
            # controller forever. A new real mic click is independent of
            # the old effect, which remains locally vetoed.
            ordinary_voice.task_stopped(task,stopped,preserve_dialogue=getattr(self,"_independent_root",None) is not None)
        return stopped

    def _bind_dsh_onset(self, permit):
        """Authenticated, invited speech only. Pausing never authorizes sending the final."""
        with self.lock:
            if self._closing or permit() is not True:
                return None
            task = self._dsh_task
            witness = _SpeechWitness(task, self.assistant, self.dsh_project)
            self._dsh_speech = witness
            if task is not None:
                if not self._task_matches(task) or not self._dsh_lane_visible_locked():
                    return None
                self._dsh_paused = True
                confirmed = delegation.pause(self.assistant, task)
                self._dsh_detach_locked()
                self._reset_dsh_task(task)  # local cancellation cannot retract an admitted turn
                if not confirmed and delegation.state(self.assistant, task) != "paused":
                    self._dsh_speech = None
                    self.phase, self.detail = "error", "已停止采用本机旧回复，未确认共享任务已暂停。"
                    return None
                self.phase, self.detail = "done", ("已暂停这项委托。核对听写后可确认改口；未发送语音或草稿。" if confirmed else
                    "已在本机阻断旧委托，未确认共享状态。可核对草稿后重新确认目标。")
            return witness

    def _natural_predecessor_locked(self, session, task):
        """Fresh voice-root handoff is not correction/pause of a finished task."""
        if (self._continuous_voice is not session or not session.natural_dsh
                or not session.natural_new_roots or self._closing or self._local_reply is not None
                or self.task is not None or not self._dsh_lane_visible_locked()
                or self._dsh_task is not task or not isinstance(self.assistant, Assistant)
                or not self.assistant._profile_file_current(self.assistant.path)):return False
        if task is None:return True  # confirmed Stop already detached it
        return (self._task_matches(task) and not self._dsh_paused and delegation.current(self.assistant,task)
                and self._native_text_brief is not None and self._native_text_brief[0] is task
                and ((self.phase=="done" and self._reply_source=="dsh_text_reply" and self._dsh_completed is task)
                     or (self.phase=="error" and self._reply_source=="dsh_text_failed")))

    def _speech_current_locked(self, witness):
        if (witness is None or witness is not self._dsh_speech or witness.profile is not self.assistant
                or witness.project != self.dsh_project or witness.task is not self._dsh_task
                or not isinstance(self.assistant, Assistant)
                or not self.assistant._profile_file_current(self.assistant.path)):
            return False
        return witness.task is None or (self._dsh_paused and
               delegation.state(self.assistant, witness.task) == "paused")

    def _dsh_control(self, payload):
        kind = payload["kind"]
        base = {"kind", "taskId", "revision"}
        expected = base if kind == "dsh_stop" else base | {"text"}
        if ("voiceDraftId" in payload and kind == "dsh_revise"):
            expected.add("voiceDraftId")
        with self.lock:
            task = self._dsh_task
            if (set(payload) != expected or not self._task_matches(task)
                    or not self.assistant._profile_file_current(task.profile_path)
                    or type(payload["taskId"]) is not str or task.task_id != payload["taskId"]
                    or type(payload["revision"]) is not int or task.revision != payload["revision"]):
                return False
            if not self._dsh_lane_visible_locked():
                return False  # a delayed scope must not replace another lane's display or Stop
            if kind == "dsh_stop":
                if (self._dsh_natural_team_fixture or self._dsh_natural_scope_request_fixture) and (self._continuous_voice is None or self._continuous_voice._task is not task):
                    return False  # this narrow fake voice lane cannot stop a neighboring task
                return self._dsh_stop_locked(task)
            if self._dsh_team_mode:
                return False  # this isolated runner admits one fixed fictional root only
            text = payload["text"]
            if type(text) is not str or not text.strip() or len(text) > 2000:
                return False
            source = "text"
            if "voiceDraftId" in payload:
                taken = self._dsh_taken
                if (not taken or not self._speech_current_locked(taken[1]) or taken[1].task is not task
                        or payload["voiceDraftId"] != taken[0]["id"] or text != taken[0]["text"]):
                    return False
                source = "voice"
            return self._ask_dsh_locked(text, revise=task, source=source)


    def _dsh_liveness_probe(self):
        reference = weakref.ref(self)
        def ready(task_id, revision):
            host = reference()
            if host is None or not host.lock.acquire(blocking=False):
                return False
            try:
                task = host._dsh_task
                if not host._task_matches(task) or task.task_id != task_id:
                    return False
                # Healthy != authorized. A paused owner may wait for a human
                # correction; never answer for it or for another revision.
                return revision is None or (not host._dsh_paused and task.revision == revision
                        and delegation.text_current(host.assistant, task))
            finally:
                host.lock.release()
        return ready

    def _ask_dsh_locked(self, prompt, note=None, *, revise=None, source="text", fresh=False, task_goal=None, submission=None, voice_current=None, voice_intent=None, on_voice_intent=None,natural_successor=None,root_dispatch=None):
        gateway = self.dsh
        if root_dispatch is not None:
            from desktop.assistant.independent_root import RootDispatch
            root=getattr(self,"_independent_root",None)
            if (type(root_dispatch) is not RootDispatch or root_dispatch.owner is not root
                    or revise is not None or not root.admit_dispatch(root_dispatch,prompt=prompt,source=source,fresh=fresh,task_goal=task_goal)):
                return False
        profile = self.assistant
        backend=bool(root_dispatch is not None and root_dispatch.backend_only is True)
        if root_dispatch is None and (getattr(self._dsh_task,"backend_only",False) or getattr(revise,"backend_only",False)):
            return False  # the alternate lane is trusted independent-root only
        natural_access=(gateway._natural_access if type(gateway) is DshGateway and gateway.is_natural_dsh else None)
        live_multi=natural_access if natural_access is not None and natural_access.confirmed_new_roots else None
        if natural_access is not None and (source!='voice' or not fresh or voice_current is None
                or self._continuous_voice is None or not self._continuous_voice.natural_dsh
                or live_multi is not None and not self._continuous_voice._real_multi
                or voice_intent is not None or note is not None
                or not natural_access.has_turn_budget()):return False
        if self._dsh_scope_request_fixture and not self._dsh_natural_scope_request_fixture and (source!='text' or note is not None or voice_current is not None
                or voice_intent is not None or natural_successor is not None):
            return False  # proposal-only fixture cannot receive device or control-voice routes
        if self._dsh_natural_scope_request_fixture and (voice_current is None or source!='voice'
                or self._continuous_voice is None or not self._continuous_voice.natural_scope_request
                or natural_successor is not None or voice_intent is not None or note is not None or not fresh):
            return False
        if self._dsh_natural_team_fixture and (voice_current is None or source!='voice'
                or self._continuous_voice is None or not self._continuous_voice.natural_team
                or natural_successor is not None or voice_intent is not None or not fresh):
            return False  # exact trusted voice owner only; no ordinary typed/preview route
        from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
        from desktop.assistant.official_ordinary_voice import OrdinaryVoiceReceipt
        if backend and (type(gateway) is not OfficialOrdinaryLink or not self._dsh_text_only
                or note is not None or revise is not None or natural_access is not None or self._continuous_voice is not None):return False
        ordinary_voice=getattr(voice_current,"__self__",None)
        normal_voice=(type(gateway) is OfficialOrdinaryLink and type(ordinary_voice) is OrdinaryVoiceReceipt
            and ordinary_voice.controller is getattr(self,"_ordinary_voice",None)
            and ordinary_voice.link is gateway and ordinary_voice.text==prompt
            and voice_current==ordinary_voice.current and source=="voice" and type(fresh) is bool
            and revise is None and note is None and self._continuous_voice is None)
        if voice_current is not None and (source!="voice" or (self._continuous_voice is None and not normal_voice)
                or not callable(voice_current) or voice_current() is not True):
            return False
        if natural_successor is not None and (voice_current is None or not fresh or revise is not None
                or self._continuous_voice is None or not self._natural_predecessor_locked(
                    self._continuous_voice,self._dsh_task)):
            return False  # no text/browser/unknown-owner bypass to a successor
        # Only the internal isolated continuous owner may supply this
        # optional one-turn structured formatting. Normal chat stays plain.
        if voice_intent is not None:
            from desktop.assistant.voice_intent import VoiceIntent
            if (voice_current is None or type(voice_intent) is not VoiceIntent or not callable(on_voice_intent)
                    or voice_intent.text!=prompt or voice_intent.prior_goal!=(revise.goal if revise is not None else None)
                    or voice_intent.original_goal!=(revise.original_goal if revise is not None else None)
                    or voice_intent.prompt() is None):return False
        elif on_voice_intent is not None:return False
        if gateway is None and type(submission) is _TextSubmission:
            submission.dsh_display = "not_connected"
            self.phase, self.detail = "error", "当前桌宠没有连接 DSH 模型。本次文字未发送给模型。"
            return True
        if gateway is None or not isinstance(profile, Assistant) or not prompt.strip():
            self.phase, self.detail = "error", "需要开启 --dsh 并在 DSH 后输入文字。本次未发送。"
            return True
        if not profile._profile_file_current(profile.path):
            gateway.reset()
            self.phase, self.detail = "error", "本机档案文件已变更或无法确认。请重新打开桌宠档案。本次未发送。"
            return True
        # A second Host may replace or delete the handoff. Never keep using
        # a runtime whose previous conversation contains the retired note.
        try:
            stamp = note[0] if note else dsh_project.revision(profile.path, self.dsh_project)
        except (OSError, ValueError, sqlite3.Error):
            self.phase, self.detail = "error", "无法核对当前项目，本次未发送。"
            gateway.reset()
            return True
        model_text = prompt
        if revise is not None:
            # A fresh worker gets only the original goal and the explicitly confirmed
            # correction. Neither field is authorization or proof of completed work.
            model_text = json.dumps({"原始目标（仅供理解，不再执行）": revise.original_goal,
                                     "当前有效目标": prompt}, ensure_ascii=False)
            if len(model_text) > 2000:
                # The user vetoed the old target, even if their replacement
                # cannot be admitted as one complete context envelope.
                self._dsh_paused = True
                delegation.pause(profile, revise)
                self._dsh_detach_locked()
                self._reset_dsh_task(revise)
                self.phase = "error"
                self.detail = "原目标和改口合计过长，未发送。请缩短改口，或明确开始新任务。"
                return False
        if voice_intent is not None:model_text=voice_intent.prompt()
        previous = self._dsh_task
        followup = (not fresh and revise is None and (source == "text" or normal_voice) and note is None
                    and self._task_matches(previous) and self._dsh_completed is previous and not self._dsh_paused
                    and (delegation.text_allow_followup if backend else delegation.allow_followup)(profile, previous,**({"expected_chat_epoch":root_dispatch.job.epoch} if root_dispatch is not None else {})))
        if root_dispatch is not None and not fresh and not followup:
            return False  # a rejected continuation never creates a new official Session
        if (previous is not None and revise is None and not followup and self._task_matches(previous)
                and natural_successor is None and root_dispatch is None):
            # A new explicit foreground task supersedes the old one even when
            # the database later refuses the replacement write.
            self._dsh_paused = True
            delegation.revoke(profile, previous)
        try:
            if backend and not followup:
                task=delegation.start_backend(profile,self.dsh_project,task_goal or prompt,source=source,
                    expected_stamp=stamp,physical_fence=root_dispatch.physical_fence,
                    expected_predecessor=previous if getattr(previous,"backend_only",False) else None,
                    expected_chat_epoch=root_dispatch.job.epoch,can_tick=self._dsh_liveness_probe())
            else:
                task = (delegation.revise(profile, revise, prompt, source=source) if revise is not None else
                        previous if followup else delegation.start(profile, self.dsh_project, task_goal or prompt,
                                                                   source=source, expected_stamp=stamp,
                                                                   can_tick=self._dsh_liveness_probe(),
                                                                   **({"expected_predecessor":root_dispatch.job.previous,"expected_chat_epoch":root_dispatch.job.epoch,"expected_stale_visual":getattr(root_dispatch.job,"stale_visual",None)} if root_dispatch is not None else
                                                                      {"expected_predecessor":previous} if natural_successor is not None or self._dsh_natural_team_fixture or self._dsh_natural_scope_request_fixture else {})))
        except (OSError, ValueError, sqlite3.Error):
            if root_dispatch is not None:return False  # stale proposal never pauses the previous owner
            if self._task_matches(previous):
                self._dsh_paused = True
                self._dsh_speech = self._dsh_taken = None
                self._dsh_detach_locked()
                self._reset_dsh_task(previous)
            self.phase, self.detail = "error", "未确认委托或修订号，本机已阻断旧回复。未发送，请刷新后重试。"
            return False
        if not followup:
            self._dsh_detach_locked()
            if previous is not None:
                self._reset_dsh_task(previous)
        self._dsh_task, self._dsh_profile, self._dsh_paused = task, profile, False
        self._dsh_unknown_stop = None
        if type(submission) is _TextSubmission:
            # Public display identity only, not a capability. Bind to this
            # command under Host.lock; never attach a later snapshot's task.
            submission.dsh_display = dict(taskId=task.task_id, revision=task.revision)
        self._dsh_speech = self._dsh_taken = self._dsh_completed = None
        owner = (profile, profile.path, self.dsh_project, stamp)
        turn = self._local_reply = _LocalReply(dsh=True)
        self._dsh_scope_proposal=None
        proposal_selection=self._visual_selection
        if self._dsh_scope_request_fixture:self._dsh_scope_serial+=1
        proposal_serial=self._dsh_scope_serial
        if self._dsh_text_only:
            self._native_text_serial += 1
            if self._dsh_natural_scope_request_fixture:
                proposal_serial=self._dsh_scope_serial=self._native_text_serial
            self._native_text_brief = (task, turn, self._native_text_serial, ["accepted"])
            if self._dsh_team_mode:
                # Visible partial projection and a held terminal; a tree
                # terminal alone never bypasses the existing final-reply gate.
                self._native_team_brief = [task, turn, self._native_text_serial, None, None]
            # Persist the new explicit fake source independently of the
            # captured tree; other receivers retain the original contract.
            from desktop.assistant.official_desktop_link import OfficialDesktopLink
            from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
            self._task_history_ticket=task_history.begin(profile,task,self._native_text_serial,
                kind="team" if self._dsh_team_mode else "text",receiver=self._dsh_text_receiver,
                **({"team_source":"dsh_voice_team_fixture"} if self._dsh_natural_team_fixture else {}),
                **({"official_request_id":turn.id} if type(gateway) in (OfficialDesktopLink,OfficialOrdinaryLink) else {}))
            if type(gateway) in (OfficialDesktopLink,OfficialOrdinaryLink) and self._task_history_ticket is not None:
                gateway.bind_history_observation(owner,task,turn.id,self._task_history_ticket)
            if type(submission) is _TextSubmission:
                submission.dsh_text_turn = self._native_text_serial
        self.phase, self.detail = "thinking", "正在等待 DSH 文字建议，可撤回本轮显示。"

        serial = self._native_text_serial
        speech_job=root_dispatch.job if root_dispatch is not None else None

        def owner_current(*,live_voice=True):
            return (not self._closing and not turn.revoked and self._local_reply is turn
                    and (not live_voice or voice_current is None or normal_voice and gateway.voice_handed_off(ordinary_voice)
                         or voice_current() is True)
                    and (not self._dsh_scope_request_fixture or proposal_selection is self._visual_selection)
                    and self._task_matches(task) and not self._dsh_paused and (delegation.text_current if backend else delegation.current)(profile, task)
                    and (not followup or (delegation.text_allow_followup if backend else delegation.allow_followup)(profile, task)))

        def current():return owner_current()
        def wire_current():return current() and dsh_project.matches(*owner[1:])

        natural_ticket=natural_observation=None
        if natural_access is not None:
            natural_observation=natural_access._note_host_accept()
            # This complete utterance has already passed the original voice
            # gate and committed its exact local delegation. Count it here,
            # before the private ask thread can be delayed or superseded.
            # A new speech onset can still immediately veto wire_current;
            # it cannot refund or erase an accepted binding. No worker TLS,
            # model admission or provider call happens under this Host lock.
            try:
                natural_ticket=natural_access.reserve_local(model_text,(task.task_id,task.revision),turn.id,
                    wire_current,accepted=lambda:owner_current(live_voice=False) and dsh_project.matches(*owner[1:]),
                    successor=natural_successor,observation=natural_observation)
            except Exception:
                pass  # As with an unavailable worker, this local task gets a fixed uncompleted result if still current.

        # Only the new explicit long direct session can detach its actual
        # already-selected audio after the original local delegation and
        # natural ticket are bound. No model/driver work under Host.lock.
        official_voice=bool(self._continuous_voice is not None
                            and getattr(self._continuous_voice,"official_desktop_voice",False))
        ordinary_session=self._continuous_voice if natural_access is not None or official_voice else None
        ordinary_release=bool(ordinary_session is not None and ordinary_session._ordinary_task_release_mode())
        ordinary_ticket=(gateway.bind_voice_task(task.task_id,task.revision,turn.id) if official_voice else natural_ticket)
        ordinary_handoff=(ordinary_session._bind_ordinary_task_capture(task,turn,ordinary_ticket)
                          if ordinary_release and ordinary_ticket is not None else None)

        def admit():
            with self.lock:
                if not current() or turn.send_admitted:
                    return False
                if not dsh_project.matches(*owner[1:]) or root_dispatch is not None and not root_dispatch.epoch_current():
                    return False
                turn.send_admitted = True
                return True

        def progress(stage,wire_request=None):
            # The progress list is local display evidence only, bounded and
            # ordered. No raw provider data or thought text crosses the pipe.
            rank = {"accepted": 0, "handoff": 1, "sdk_received": 2, "model_step": 3, "text_formed": 4}
            with self.lock:
                brief = self._native_text_brief
                if (brief is None or brief[0] is not task or brief[1] is not turn or
                        wire_request is not None and wire_request!=turn.id or
                        not current() or not turn.send_admitted or not dsh_project.matches(*owner[1:]) or
                        natural_access is not None and not natural_access.observation_current((task.task_id,task.revision),turn.id) or
                        stage not in rank or rank[stage] <= rank.get(brief[3][-1], 99)):
                    return
                if stage=="sdk_received":
                    from desktop.assistant.official_desktop_link import OfficialDesktopLink
                    from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
                    if type(gateway) in (OfficialDesktopLink,OfficialOrdinaryLink):
                        turn.official_session=gateway.accepted_session(owner,task.task_id,task.revision,turn.id)
                brief[3].append(stage)
                self._persist_task_history_locked()
                if stage=="sdk_received" and speech_job is not None and turn.official_session is not None:
                    root=getattr(self,"_independent_root",None)
                    if root is not None:
                        t,r,obs=task,turn,self._task_history_ticket
                        root._read_dsh_fact_locked(speech_job,t,obs,"dsh_received",
                            lambda:self._local_reply is r and self._task_matches(t) and not r.revoked and
                            self._task_history_ticket is obs and r.official_session is not None)

        def team_progress(observation):
            with self.lock:
                brief = self._native_team_brief
                if (not self._dsh_team_mode or brief is None or brief[0] is not task or brief[1] is not turn
                        or observation["turn"] != brief[2] or not current() or not turn.send_admitted
                        or not dsh_project.matches(*owner[1:])):
                    return
                if observation["status"] == "observing":
                    brief[3] = observation
                    self._persist_task_history_locked()
                else:
                    brief[4] = observation

        if type(gateway) is OfficialOrdinaryLink and root_dispatch is not None and self._dsh_text_only:
            def active_amend(dispatch):
                nonlocal task,turn,serial,ordinary_voice,normal_voice,voice_current,speech_job
                root=getattr(self,"_independent_root",None)
                if (root is None or not self._task_matches(task) or self._local_reply is not turn
                    or not current() or not gateway.amendable(task,turn.id)
                    or not root.admit_active_amendment(dispatch)):return False
                job=dispatch.job
                if job.previous is not task or not dsh_project.matches(*owner[1:]):return False
                new_turn=_LocalReply(dsh=True)
                old_task,old_turn=task,turn
                def transition(mode):
                    nonlocal task,turn,serial,ordinary_voice,normal_voice,voice_current,speech_job
                    if (self._local_reply is not old_turn or old_turn.revoked or not self._task_matches(old_task)
                        or not dispatch.epoch_current() or not current()
                        or not delegation.text_allow_followup(profile,old_task,expected_chat_epoch=job.epoch)):
                        raise ValueError("old ordinary owner changed")
                    old_ticket=self._task_history_ticket
                    if mode=="steer":
                        new_task=delegation.revise_active_text(profile,old_task,dispatch.proposal.goal,
                            source="voice" if job.voice is not None else "text",expected_stamp=stamp,expected_chat_epoch=job.epoch)
                    else:
                        if not delegation.text_current(profile,old_task):raise ValueError("old ordinary task changed")
                        new_task=old_task
                    if old_ticket is not None:task_history.superseded_text(profile,old_ticket,new_task)
                    old_turn.revoked=True
                    task=new_task;turn=new_turn;turn.send_admitted=True
                    self._dsh_task=task;self._local_reply=turn;self._dsh_completed=None;self._dsh_paused=False
                    speech_job=job
                    ordinary_voice=job.voice;normal_voice=ordinary_voice is not None
                    voice_current=ordinary_voice.current if normal_voice else None
                    self._native_text_serial+=1;serial=self._native_text_serial
                    self._native_text_brief=(task,turn,serial,["accepted"])
                    self._task_history_ticket=task_history.begin(profile,task,serial,kind="text",receiver=self._dsh_text_receiver,official_request_id=turn.id)
                    self.phase="thinking";self.detail="同一DSH会话接收新的继续或改口请求，等待官方回执。";self._reply_source=None
                    return task,self._task_history_ticket
                return gateway.prepare_amendment(old_task,old_turn.id,owner,new_turn.id,dispatch,transition)
            self._ordinary_amend=active_amend
        def ask():
            failure = None
            diagnostic_failure="none"
            requested_need=None
            try:
                if ordinary_release:
                    # This worker may start before the session publishes its
                    # accepted task under our Host lock. Let that exact
                    # transaction finish, then wait for verified release
                    # outside every Host/voice lock.
                    with self.lock:pass
                    if (ordinary_handoff is None
                            or not ordinary_session._await_ordinary_task_capture_release(ordinary_handoff)):
                        ordinary_session.withdraw()
                        raise ValueError("Direct audio release unconfirmed")
                options = {"on_progress":progress} if self._dsh_text_only else {}
                if root_dispatch is not None:options["root_dispatch"]=root_dispatch
                if type(gateway) is OfficialOrdinaryLink:options["on_wire_progress"]=progress
                if self._dsh_team_mode:
                    options.update(team_turn=serial, on_team_progress=team_progress)
                if natural_access is not None:
                    if natural_ticket is None:raise ValueError("Local natural-language binding unavailable")
                    options["natural_ticket"]=natural_ticket
                elif natural_successor is not None:options["natural_successor"]=natural_successor
                if self._dsh_natural_scope_request_fixture:options["scope_request_turn"]=serial
                answer = gateway.ask(owner, turn.id, model_text, admit, task_id=task.task_id, revision=task.revision,
                                     current=wire_current, **options)
                if self._dsh_scope_request_fixture:
                    if (type(answer) is not DesktopScopeSuggestion or answer.request_id!=turn.id
                            or answer.task_id!=task.task_id or type(answer.revision) is not int or answer.revision!=task.revision
                            or answer.need is not None and (type(answer.need) is not str or answer.need not in ('observe','operate'))
                            or type(answer.text) is not str or not answer.text.strip()):
                        answer=None
                    else:requested_need,answer=answer.need,answer.text
            except DshTurnFailure as error:
                failure, answer = _DSH_FAILURE_DETAILS.get(error.category), None
                diagnostic_failure=("sdk_"+error.category if error.category in
                                    ("credentials","quota","rate_limited","connection") else "unconfirmed")
            except Exception as error:
                answer = None
                diagnostic_failure=("local_binding_unavailable" if natural_access is not None and natural_ticket is None
                                    else "timeout_observed" if isinstance(error,TimeoutError) else "unconfirmed")
            def observe(result):
                if natural_access is not None:
                    natural_access._note_host_terminal(natural_observation,result,
                        "unconfirmed" if result=="failed" and diagnostic_failure=="none" else diagnostic_failure)
            with self.lock:
                if self._local_reply is not turn:
                    observe("discarded")
                    return
                self._ordinary_amend=None
                valid = current() and dsh_project.matches(*owner[1:])
                if valid and answer and natural_access is not None:
                    valid=natural_access.observation_current((task.task_id,task.revision),turn.id,terminal=True)
                if valid and self._dsh_team_mode:
                    brief = self._native_team_brief
                    terminal = brief[4] if brief is not None and brief[1] is turn else None
                    if answer and (terminal is None or terminal["status"] != gateway.team_complete_status):
                        # Never promote root reply / idle to whole-team success.
                        answer = None
                        failure = "本机团队整树结果未完整核实。"
                    if terminal is not None and ((answer and terminal["status"] == gateway.team_complete_status)
                                                or (not answer and terminal["status"] == "incomplete")):
                        brief[3] = terminal
                if valid and answer and voice_intent is not None:
                    observation=voice_intent.parse(answer)
                    if observation is None:
                        failure,answer="模型意图格式无法核对，请明确本次目标；没有执行。",None
                        on_voice_intent("clarify")
                    else:
                        status,answer=observation
                        on_voice_intent(status)
                    valid=current() and dsh_project.matches(*owner[1:])
                self._local_reply = None
                if not valid or not answer:
                    gateway.reset()
                if self._closing:
                    observe("discarded")
                    return
                if not valid:
                    self._reply_source = "local_chat_cancelled"
                    self.phase, self.detail = "done", "未显示本轮回复。已送达的文字无法撤回，请核对任务状态。"
                elif not answer:
                    if self._dsh_text_only:
                        self._reply_source, self._dsh_view = "dsh_text_failed", owner
                        if self._native_text_brief and self._native_text_brief[1] is turn:
                            self._native_text_brief[3].append("failed")
                            self._persist_task_history_locked()
                    self.phase, self.detail = "error", (
                        failure + " 本应用没有自动重试。" if failure else
                        "DSH 未返回完整建议，原因未能确认。请检查运行环境或模型配置。本应用没有自动重试。")
                else:
                    self._dsh_completed, self._dsh_view = task, owner
                    self._reply_source = "dsh_text_reply"
                    if self._dsh_text_only and self._native_text_brief and self._native_text_brief[1] is turn:
                        self._native_text_brief[3].append("reply")
                        self._persist_task_history_locked()
                    prefix = ("本机 DSH 对话进程已重启，未接续之前的对话。\n" if getattr(gateway, "restarted", False) is True else "")
                    self.phase, self.detail = "done", prefix + "DSH 文字建议 · " + answer
                    if self._dsh_scope_request_fixture and requested_need is not None and turn.send_admitted:
                        self._dsh_scope_proposal=_DesktopScopeProposal(task,profile,proposal_selection,turn,proposal_serial,requested_need)
                        label='看屏' if requested_need=='observe' else '电脑操作'
                        self.detail='DSH 本机演练提出核对'+label+'范围的请求；尚未授权、读屏或执行。\n'+self.detail
                if valid and speech_job is not None and self._dsh_text_only:
                    root=getattr(self,"_independent_root",None)
                    if root is not None:
                        t,r,obs=task,turn,self._task_history_ticket
                        code="dsh_result" if answer and r.official_session is not None else "dsh_unconfirmed" if not answer else None
                        if code is not None:
                            root._read_dsh_fact_locked(speech_job,t,obs,code,
                                lambda:self._task_matches(t) and not r.revoked and self._task_history_ticket is obs and
                                (self._dsh_completed is t if code=="dsh_result" else self.phase=="error"))
                observe("discarded" if not valid else "accepted" if answer else "failed")
                if valid and self._continuous_voice is not None and self._continuous_voice.natural_voice:
                    self._continuous_voice.natural_completed(task,bool(answer))

        threading.Thread(target=ask, name="xk-dsh", daemon=True).start()
        return True

    def _ask_hermes_locked(self, prompt):
        gateway = self.hermes
        if gateway is None:
            self.phase, self.detail = "error", "未启用本机 Hermes 网关，本次未发送。"
            return True
        profile = self.assistant
        turn = self._local_reply = _LocalReply(hermes=True, history_profile=(
            (profile, profile.path) if isinstance(profile, Assistant) else None))
        session = gateway.session
        self._hermes_request_state = "waiting"
        self.phase, self.detail = "thinking", "正在等待 Hermes。撤回仅隐藏回复，服务端任务可能继续。"

        def admit_send():
            with self.lock:
                if self._closing or self._local_reply is not turn or turn.revoked or turn.send_admitted:
                    return False
                turn.send_admitted = True
                return True
        def received_headers():
            with self.lock:
                if not self._closing and self._local_reply is turn and not turn.revoked:
                    self._hermes_request_state = "receiving"

        def ask():
            failed_state = "delivery_unknown"
            failure = "Hermes 未返回可核对的答复，服务端结果未知，未重试。"
            try:
                with self.lock:
                    current = not self._closing and self._local_reply is turn and not turn.revoked
                answer, sid = (gateway.ask(prompt, session, before_send=admit_send, on_response_headers=received_headers)
                               if current else (None, None))
            except HermesConnectionRefused:
                answer, sid = None, None
                failed_state = "not_delivered"
                failure = "未连接本机 Hermes 网关，请检查本机服务是否已启动。本次文字未发送。"
            except HermesAccessRejected:
                answer, sid = None, None
                failure = "Hermes 拒绝访问，请核对本机网关密钥和访问权限。服务端结果未知，未重试。"
            except Exception:
                answer, sid = None, None
            with self.lock:
                if self._local_reply is not turn:
                    return
                self._local_reply = None
                if self._closing:
                    return
                if turn.revoked:
                    self._hermes_request_state = "withdrawn_ended"
                    self._reply_source = "hermes_reply_withdrawn"
                    self.phase, self.detail = "done", (
                        "本页未展示回复。请在 Hermes 核对服务端任务。"
                        if turn.send_admitted else "本次已撤回，文字未发送。"
                    )
                elif answer is None:
                    self._hermes_request_state = failed_state
                    gateway.session = None
                    self.phase, self.detail = "error", failure
                else:
                    self._hermes_request_state = "text_only"
                    gateway.session = sid
                    self._reply_source = "hermes_text_reply"
                    self.phase, self.detail = "done", "Hermes · " + answer
        threading.Thread(target=ask, daemon=True, name="xukong-hermes").start()
        return True

    @staticmethod
    def _queue_command_text(payload):
        text = payload.get("text")
        if payload.get("kind") == "text" and isinstance(text, str) and 0 < len(text) <= 2000:
            return text.strip().rstrip("。！？!?").strip()
        return ""

    def command(self, payload):
        # Fixture speech is not an alternate typed command or page-issued
        # generation. Explicit Stop/withdrawal retains its original route.
        if (self._dsh_natural_team_fixture or self._dsh_natural_scope_request_fixture) and self._continuous_voice is None:return False
        if self._continuous_voice is not None:
            if payload.get("kind")=="voice_capture":
                return (set(payload)=={"kind","enabled","captureRevision"} and
                    self._continuous_voice.request_capture(payload["enabled"],payload["captureRevision"]))
            if payload.get("kind")=="voice_attention":
                return (set(payload)=={"kind","captureRevision"} and self._continuous_voice.attend(payload["captureRevision"]))
            if (self._continuous_voice.local_only or payload.get("kind") in ("text","dsh_revise")
                    or self._continuous_voice.natural_voice and payload.get("kind")!="dsh_stop"):return False
        if any(key in payload for key in ("dshTeamMode","dshTeamTurn","team_turn","on_team_progress","dshTaskHistory","scopeRequest","dshScopeRequest","dshNaturalScopeRequestFixture")):
            return False
        if set(payload)=={"kind","text"} and self._queue_command_text(payload)=="清除 DSH 任务记录":
            # Explicit local history deletion. It neither stops the current
            # task nor sends a model turn; old tickets cannot repopulate history.
            with self.lock:
                if self._closing or not isinstance(self.assistant,Assistant) or not task_history.forget(self.assistant,self.dsh_project):
                    return False
                self._task_history_ticket=None
                self._reset_task_history_view_locked()
                self._task_history_clear_serial+=1
                self._task_history_probe=True
                if self.task is None and self._local_reply is None:
                    self.phase,self.detail="done","已清除当前档案、当前项目的本机任务观察记录，未发送请求。"
                    self._reply_source="local_history_cleared"
                return True
        if self._dsh_team_mode and payload.get("kind")=="text":
            raw = payload.get("text")
            text = re.fullmatch(r"(?ai:dsh)(?:\s(.*))?", raw.strip(), re.DOTALL) if isinstance(raw,str) else None
            if text is not None:
                check = getattr(self.dsh,"can_accept_team_goal",None)
                if not callable(check) or not check((text[1] or "").strip()):
                    return False
        # A text field is either ordinary typed input or a specifically
        # claimed initial DSH voice draft. A scoped correction/stop has
        # its own exact envelope; never reinterpret its metadata as a new
        # text goal or let an invalid voice draft alter a neighboring lane.
        if payload.get("kind") == "text":
            if any(key in payload for key in ("taskId", "revision")):
                return False
            if "voiceDraftId" in payload:
                text = payload.get("text")
                if (set(payload) != {"kind", "text", "voiceDraftId"} or type(text) is not str
                        or re.fullmatch(r"(?ai:dsh)\s+.+", text.strip(), re.DOTALL) is None):
                    return False
                with self.lock:
                    taken = self._dsh_taken
                    if (not taken or not self._speech_current_locked(taken[1]) or taken[1].task is not None
                            or payload["voiceDraftId"] != taken[0]["id"] or text != taken[0]["text"]):
                        return False
        explicit = self._queue_command_text(payload)
        if _QUEUE_CALC.fullmatch(explicit) is not None or explicit == "清空计算队列":
            # Editing unapproved proposals must not revoke a separate draft.
            return self._command(payload)
        # Reject stale scoped text controls before unrelated fixture revocation.
        if payload.get("kind") == "stop" and "localReplyId" in payload:
            return self._command(payload)
        if payload.get("kind") == "voice":
            # Old clients can check availability; never replace the current turn
            # or revoke dictation. Changing capture still requires a revision.
            with self.lock:
                return set(payload) == {"kind"} and not self._closing and self.voice is None
        if self._dictation_panel is None or payload.get("kind") not in (
                "text", "voice_capture", "approve", "stop", "deny",
                "external_request", "external_confirm", "external_decline", "external_cancel"):
            return self._command(payload)
        with self._voice_ctl:
            self._dictation_panel.revoke()
            return self._command(payload)

    def _monitor_current(self, offer):
        return (not self._closing and self._monitor_offer is offer
                and self.assistant is offer.profile and self.assistant.path == offer.target.path
                and self.task is None and self.phase == "done" and self._reply_source == "monitor_status"
                and time.monotonic() < offer.deadline)

    def _stop_monitor(self, payload):
        if (set(payload) != {"kind", "offerId"} or type(payload["offerId"]) is not str
                or not re.fullmatch("[0-9a-f]{32}", payload["offerId"])):
            return False
        with self.lock:
            offer = self._monitor_offer
            if (offer is None or offer.id != payload["offerId"] or not self._monitor_current(offer)
                    or self._monitor_pending is not None):
                return False
            self._monitor_pending = offer

        @contextmanager
        def host_gate():
            # SQLite locks were acquired first. Never wait on Host while
            # holding the shared ledger read lock (some Host operations save results).
            if not self.lock.acquire(blocking=False):
                raise ValueError("host context not available")
            try:
                if not self._monitor_current(offer) or self._monitor_pending is not offer:
                    raise ValueError("monitor offer no longer current")
                yield
            finally:
                self.lock.release()

        recorded = False
        try:
            stop_confirmed_target(offer.target, guards=host_gate, operation_id=offer.id, now=lambda: int(time.time()))
            recorded = True
        except (ValueError, PermissionError, OSError, RuntimeError, TypeError, sqlite3.Error):
            pass
        finally:
            with self.lock:
                if self._monitor_pending is offer:
                    self._monitor_pending = None
                if self._monitor_offer is offer:
                    show = self._monitor_current(offer)
                    self._monitor_offer = None  # No implicit retry, including unknown results.
                    if show:
                        target = offer.target
                        self.phase = "done" if recorded else "error"
                        self.detail = (f"{target.project} / {target.run}：停止请求已由调度器确认。"
                                       "工作进程与采屏资源是否已释放未核实；简报未被本次停止。\n"
                                       + MONITOR_CLOSE_NOTE if recorded else
                                       "没有可确认的监看停止回执。请重新查看监看状态；不会自动重试。")
        # Acceptance only describes consumption of the request. A durable
        # outcome is shown separately, not inferred from HTTP success.
        return True

    def _command(self, payload):
        kind = payload.get("kind")
        if kind in ("dsh_revise", "dsh_stop"):
            return self._dsh_control(payload)
        if type(kind) is str and kind in VISION_REVIEW_KINDS:
            return self._vision is not None and self._vision.command(payload)
        if kind == "stop_monitor":
            return self._stop_monitor(payload)
        if kind == "external_request":
            return set(payload) == {"kind","text"} and self._external_prepare(payload.get("text"))
        if kind in ("external_confirm","external_decline","external_cancel"):
            return set(payload) == {"kind","requestId"} and self._external_action(kind,payload.get("requestId"))
        if kind == "supervised":
            owner = payload.get("owner")
            if (self.timeline is None or self.voice is None or self._closing
                    or set(payload) != {"kind", "action", "owner", "revision"}
                    or type(owner) is not str or not re.fullmatch("[a-f0-9]{32}", owner)):
                return False
            with self._voice_ctl:
                accepted = self.voice.supervise(payload["action"], owner, payload["revision"],
                                                 lambda key: SupervisedSession(self, key))
                if accepted and payload["action"] == "stop":
                    with self.lock:
                        self._dsh_speech = self._dsh_taken = self._draft_dsh_witness = None
                        self._voice_stop_epoch += 1
                return accepted
        if kind == "voice_capture":
            if set(payload) != {"kind", "enabled", "captureRevision"}:
                return False
            with self._voice_ctl:
                voice = self.voice
                if voice is None:
                    return False
                with self.lock:
                    if self._closing:
                        return False
                ok = voice.set_capture_target(payload["enabled"], payload["captureRevision"])
                if ok and payload["enabled"] is False:
                    with self.lock:
                        self._dsh_speech = self._dsh_taken = self._draft_dsh_witness = None
                        self._voice_stop_epoch += 1
                        self._voice_draft = self._voice_draft_publication = None
                return ok
        if kind == "take_voice_draft":
            return self.take_voice_draft(payload.get("draftId"))
        if kind == "approve":
            return self.approve(payload.get("taskId"))
        if kind in ("stop", "deny"):
            if kind == "stop" and "localReplyId" in payload:
                # Scoped withdrawal (including stale/invalid requests) never
                # falls through to global Stop or the independent preview.
                with self.lock:
                    return (not self._closing and set(payload) == {"kind", "localReplyId"}
                            and self._stop_local_reply_locked(payload["localReplyId"]))
            if kind == "stop" and payload.get("taskId") is None:
                with self.lock:
                    vision_stopped = self._vision is not None and self._vision.withdraw()
                    if self._order_preview is not None:
                        self._order_preview.revoke()
                    if self._mock_preview_locked():
                        return self._external_clear_request_locked("decline")
                    if self._external_active:
                        return self._external_clear_request_locked("cancel")
                    if vision_stopped:
                        return True
            return self.stop(payload.get("taskId"), kind == "deny")
        if kind == "ack_reminder":
            if set(payload) != {"kind", "reminderId", "displayedAt"}:
                return False
            rid, at = payload["reminderId"], payload["displayedAt"]
            if any(type(n) is not int or not 1 <= n <= MAX_SAFE_INTEGER for n in (rid, at)):
                return False
            with self.lock:
                if self._closing:
                    return False
            return self.assistant.ack_due_reminder(rid, at)
        with self.lock:
            explicit = self._queue_command_text(payload)
            if explicit and not self._closing:
                queued = _QUEUE_CALC.fullmatch(explicit)
                if queued is not None:
                    found = CALC.fullmatch(normalize_calculator(queued[2]).strip())
                    if found is None:
                        return False
                    a, op, b = found.groups()
                    left, right = int(a), int(b)
                    action, error = validate_expression(left, op, right)
                    expression = (left, action, right)
                    if error is not None or (self.task is not None and self.task.kind == "calculator"
                                             and self.task.args == expression):
                        return False
                    return self._calculator_queue.add(expression, urgent=queued[1] is not None)
                if explicit == "清空计算队列":
                    self._calculator_queue.clear()
                    return True
                if explicit == "审阅下一项计算" and (
                        self._worker_busy_locked() or self._calculator_queue.next() is None):
                    return False
            if self._closing or self.phase in ("acting", "stopping", "thinking", "awaiting_approval"):
                # Only describe a specific block when an otherwise valid text
                # submission was rejected by an actual local approval at this point.
                text = payload.get("text")
                if (not self._closing and self.phase == "awaiting_approval" and self.task is not None
                        and kind == "text" and type(payload) is _TextSubmission
                        and isinstance(text, str) and text.strip() and len(text) <= 2000):
                    payload.blocked_by_review_task_id = self.task.id
                return False
            s = payload.get("text")
            if kind != "text" or not isinstance(s, str) or not s.strip() or len(s) > 2000:
                return False
            voice_source = False
            if "voiceDraftId" in payload:
                taken = self._dsh_taken
                if (set(payload) != {"kind", "text", "voiceDraftId"} or not taken
                        or not self._speech_current_locked(taken[1]) or taken[1].task is not None
                        or payload["voiceDraftId"] != taken[0]["id"] or s != taken[0]["text"]
                        or re.fullmatch(r"(?ai:dsh)\s+.+", s.strip(), re.DOTALL) is None):
                    return False
                voice_source = True
            if self._vision is not None:
                if self._vision.busy:
                    return False  # one client request lane, including after local withdrawal
                self._vision.withdraw()
            # A separate foreground request never inherits or obscures an active
            # visual delegation. Numbered progress controls/reads are independent.
            text = s.strip()
            keep = (re.fullmatch(r"(?ai:dsh)(?:\s.*)?", text, re.DOTALL) is not None
                    or text.startswith(("停止 DSH 看屏", "结束 DSH 会话", dsh_project.VIEW,
                                        dsh_project.SAVE, dsh_project.DELETE))
                    or visual_progress.is_query(text) or visual_progress.is_mutation(text))
            if (not keep and self._task_matches(self._dsh_task)
                    and (self._dsh_paused or not delegation.allow_followup(self.assistant, self._dsh_task))
                    and not self._dsh_stop_locked(self._dsh_task)):
                return False
            # Only an accepted new turn changes the presentation context.
            # Keep the prior receipt addressable for the completed task.
            self._native_text_brief = None
            self._native_team_brief = None
            self._task_history_ticket = None
            self._reset_task_history_view_locked()
            self._receipt_current = False
            prior_progress = (self._displayed_visual_progress
                              if self._reply_source == "visual_progress" and
                              self._displayed_visual_progress is self._published_visual_progress else None)
            self._reply_source = None
            self._dsh_view = None
            self._published_observation = None
            self._published_result = None
            self._published_memory_source = None
            self._published_visual_progress = self._displayed_visual_progress = None
            self._published_recent_dialogue = None
            self._observation_poll = False
            self._monitor_offer = None
            cmd = s.strip().rstrip("。！？!?").strip()
            # Retired commands must not fall through to chat, history or a model endpoint.
            if cmd.startswith(("录入附近事件", "在 Mousepad 保存测试记录")):
                self.phase, self.detail = "error", "此专用录入入口已移除。未启动应用或写入记录。"
                return True
            if cmd == "查看计算队列":
                self._reply_source = "calculator_queue"
                regular, urgent = self._calculator_queue.counts()
                self.phase = "done"
                self.detail = f"计算队列：普通 {regular} 项，紧急 {urgent} 项，均未授权。可输入「审阅下一项计算」。"
                return True
            if cmd == "审阅下一项计算":
                next_expression = self._calculator_queue.take()
                left, action, right = next_expression
                return self._offer_calculator_locked(payload, next_expression,
                    f"允许我操作系统计算器，计算 {left} {action} {right} 并验证结果？这一项尚未提交。")
            if s.strip().startswith("停止 DSH 看屏"):
                match = re.fullmatch(r"停止 DSH 看屏 ([1-9][0-9]{0,15})", s.strip())
                try:
                    requested = (match and isinstance(self.assistant, Assistant)
                                 and visual_progress.request_stop(self.assistant, int(match[1]), project=self.dsh_project))
                except (OSError, sqlite3.Error, ValueError):
                    requested = False
                self.phase = "done" if requested else "error"
                self._reply_source = "visual_progress_stop"
                self.detail = ("已请求停止。请再查看看屏进度核对结束回执，已发出的操作可能生效。" if requested else
                               "未确认停止。请在核对窗停止或在控制终端按 Ctrl+C，检查任务编号与档案。")
                return True
            for operation in (dsh_project.SAVE, dsh_project.VIEW, dsh_project.DELETE, dsh_project.RESUME):
                if s.strip() == operation or s.strip().startswith(operation + " "):
                    arg = s.strip()[len(operation):].strip()
                    if operation in (dsh_project.VIEW, dsh_project.DELETE) and arg:
                        self.phase, self.detail = "error", "请单独输入完整项目命令。"
                        return True
                    return self._dsh_checkpoint_locked(operation, arg, source="voice" if voice_source else "text")
            # Local privacy control, not a chat turn. Only the whole command
            # (optionally with one full stop) ends a session; a question never does.
            end_command = "结束 DSH 会话"
            text = s.strip()
            if text in (end_command, end_command + "。", end_command + ".",
                        end_command + "？", end_command + "?"):
                self._reply_source = "local_chat"
                if self.dsh is None:
                    self.phase, self.detail = "done", "未启用 DSH，没有可结束的本机会话。"
                elif text.endswith(("？", "?")):
                    self.phase, self.detail = "done", "本次未结束会话。要断开，请输入「结束 DSH 会话」。"
                else:
                    if self._task_matches(self._dsh_task):
                        if not self._dsh_stop_locked(self._dsh_task):
                            return False
                    else:
                        self.dsh.reset()
                    self.phase, self.detail = "done", "已断开本机 DSH 会话，下次从新对话开始。"
                return True
            # Exact private in-process normal composer binding. The public
            # renderer never controls an official Session ID or permission.
            # Literal ordinary input (including "permission" or "new task"
            # words) is not reinterpreted by the old diagnostic grammar.
            ordinary=getattr(self,"_ordinary_dispatch",None)
            from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
            if (type(self.dsh) is OfficialOrdinaryLink and ordinary is not None
                    and ordinary[0] is payload and type(ordinary[2]) is bool):
                return self._ask_dsh_locked(ordinary[1],source="text",fresh=ordinary[2],submission=payload)
            dsh_message = re.fullmatch(r"(?ai:dsh)(?:\s(.*))?", s.strip(), re.DOTALL)
            if dsh_message:
                prompt = (dsh_message[1] or "").strip()
                if prompt == "改口" or prompt.startswith("改口 "):
                    return False  # Never reinterpret an unbound correction as a new goal.
                if prompt == "新任务":
                    return False
                fresh = prompt.startswith("新任务 ")
                return self._ask_dsh_locked(prompt[4:].strip() if fresh else prompt,
                                            source="voice" if voice_source else "text", fresh=fresh or voice_source,
                                            submission=payload)
            addressed = HERMES_TEXT.fullmatch(s.strip())
            if addressed is not None:
                prompt = addressed[1]
                if not prompt or not prompt.strip():
                    self.phase, self.detail = "error", "请在 Hermes 后输入你要交办的文字。本次未发送。"
                    return True
                return self._ask_hermes_locked(prompt)  # disabled gateway rejects without fallback
            if self.hermes is not None:
                prefix, _, prompt = s.strip().partition(" ")
                if prefix == "邪月" and prompt.strip():
                    prompt = ("请使用 xieyue_compare 对比预选的授权版本。工具不可用时明确说明。"
                              "区分静态证据与未验证的运行行为。用户问题：" + prompt)
                    return self._ask_hermes_locked(prompt)
            result_lookup = cmd in RESULT_LOOKUP_COMMANDS
            monitor_lookup = cmd.startswith("查看监看状态")
            observation = re.fullmatch(r"查看观察(?:简报|续办) (\S+) (\S+)(?: \d{1,2})?", " ".join(cmd.split()))
            progress_lookup = visual_progress.is_query(cmd)
            progress_edit = visual_progress.is_mutation(s)
            query_project, selection = self.dsh_project, self._visual_selection
            memory_source_lookup=is_memory_source_query(cmd)
            scoped_lookup = (result_lookup or monitor_lookup or observation is not None or progress_lookup or progress_edit
                             or memory_source_lookup)
            query_profile = self.assistant if scoped_lookup else None
            query_path = query_profile.path if isinstance(query_profile, Assistant) else None
            observation_target = None
            if observation and query_path is not None:
                self._observation_poll = True
                try:
                    identity = observation_view_identity(query_path)
                except OSError:
                    identity = None
                observation_target = (query_profile, query_path, *observation.groups(), identity)
            if result_lookup and self._result_gap and not isinstance(query_profile, Assistant):
                # Legacy in-process adapters have no authoritative profile. A
                # later cancelled approval may have replaced the old receipt.
                self.phase = "error" if self._result_gap != "editor" else "done"
                self._reply_source = "local_result_query"
                self.detail = {
                    "editor": "刚才已核对编辑器草稿，未保存为可引用结果。",
                    "unsaved": "最近一次系统操作已核对，但未能保存结果。请到原应用查看。",
                    "unverified": ("最近一次系统操作的结果仍未确认。请先到原应用核对，在确认前不要重复执行。"
                                   "本次查询没有重新执行操作。"),
                }[self._result_gap]
                return True
            if cmd in HELP_COMMANDS:
                self.phase,self.detail = "done",self._capabilities_locked()
                return True
            if cmd == RECENT_DIALOGUE_COMMAND:
                return self._show_recent_dialogue_locked()
            m = CALC.fullmatch(normalize_calculator(s).strip())
            if m:
                a, raw, b = m.groups()
                left, right = int(a), int(b)
                action, invalid = validate_expression(left, raw, right)
                if invalid is not None:
                    # No task or result generation exists until this check succeeds.
                    self.phase, self.detail = "done", invalid + "未操作系统计算器。"
                    self._reply_source = "local_validation_rejection"
                    return True
                return self._offer_calculator_locked(payload, (left, action, right),
                    f"允许我操作系统计算器，计算 {a} {raw} {b} 并验证结果？")
            editor = EDITOR_DRAFT.fullmatch(s.lstrip())
            owned_x11 = s.startswith(OWNED_X11_DRAFT_PREFIX)
            if editor or owned_x11:
                scope = None
                if owned_x11:
                    if self._owned_x11_draft_executor is None or not isinstance(self.assistant, Assistant):
                        self.phase, self.detail = "error", "未启用自有 X11 草稿试验；未打开或写入测试窗。"
                        return True
                    match = OWNED_X11_DRAFT.fullmatch(s)
                    if not match:
                        self.phase, self.detail = "error", "测试草稿只接受 4 至 12 位虚构数字；没有打开或写入窗口。"
                        return True
                    scope = (self.assistant, self.assistant.path)
                    text = match[1]
                    prompt = "只在本程序启动的自有 X11 测试窗写入下列虚构数字并从新画面核对？不保存、不外发。"
                else:
                    if not self.enable_draft:
                        self.phase, self.detail = "error", "系统编辑器工程入口未启用，未打开或修改任何编辑器。"
                        return True
                    text = canonical_text(editor[1])
                    if text is None:
                        self.phase, self.detail = "error", "请提供一小段非空草稿正文，不要包含控制符。"
                        return True
                    prompt = ("允许我仅在系统编辑器新窗口中写入下列草稿并核对？"
                              "虚空叩问不会主动保存；系统编辑器可能保留草稿恢复数据。"
                              "请在读回完成前不要编辑新窗口。")
                if self._task_matches(self._dsh_task) and not self._dsh_stop_locked(self._dsh_task):
                    return False
                self.task = PendingTask(secrets.token_hex(12), "editor_draft", (text,), scope)
                self.cancel = threading.Event()
                self._receipt = None
                self._revision += 1
                self._trace(self.task.kind)
                self.phase = "awaiting_approval"
                self.detail = prompt + chr(10)*2 + text
                if type(payload) is _TextSubmission:
                    payload.review_task_id = self.task.id
                return True
            self.phase, self.detail = "thinking", "正在处理这条消息。"
            explicit_reminder = self._result_gap
            readback = self._unsaved_result_readback if result_lookup else None
            turn = (_LocalReply() if isinstance(self.assistant, Assistant)
                    and self.assistant.local_model is not None else None)

            def result_profile_current():
                return (query_profile is self.assistant and
                    (not isinstance(query_profile, Assistant) or query_profile.path == query_path)
                    and (not memory_source_lookup or isinstance(query_profile,Assistant)
                         and query_profile._profile_file_current(query_path)))

            def progress_selection_current():
                return self.dsh_project == query_project and self._visual_selection is selection

            def local_reply_gate(stage):
                with self.lock:
                    if self._closing or turn.revoked or self.phase != "thinking":
                        return False
                    if stage == "start" and self._local_reply is None:
                        self._local_reply = turn
                        return True
                    if stage == "publish" and self._local_reply is turn:
                        # Point of no return for an in-process, read-only model
                        # reply; do not claim a Stop after persistence is admitted.
                        self._local_reply = None
                        return True
                    return False

            def reply():
                source = None
                monitor_target = None
                result_view = progress_view = memory_source_publication = None
                try:
                    args = {}
                    if turn is not None:
                        args["_local_reply_gate"] = local_reply_gate
                    if explicit_reminder:
                        args["require_explicit_result_reminder"] = True
                    if monitor_lookup and self._monitor_stop_enabled:
                        args["_monitor_target"] = True
                    if not scoped_lookup:
                        r = self.assistant.handle(s, **args)
                    elif not result_profile_current():
                        r = {"kind":"stale", "text":"档案已变更，本次结果未显示。"}
                    elif progress_lookup:
                        if not isinstance(query_profile, Assistant):
                            r = {"kind":"unavailable", "text":"未配置本机桌宠档案，无法查看看屏进度。"}
                        else:
                            stamp = visual_progress.witness(query_profile, query_path, project=query_project,
                                                            requested=visual_progress.query_serial(cmd))
                            progress_view = _VisualProgressView(query_profile, query_path, query_project, selection, stamp)
                            # Keep the user's text out of the cached generic reply.
                            r = {"kind":"visual_progress", "text":"本机看屏进度。"}
                    elif progress_edit:
                        stamp = (prior_progress.stamp if prior_progress is not None
                                 and prior_progress.profile is query_profile and prior_progress.path == query_path
                                 and prior_progress.project == query_project and prior_progress.selection is selection else None)
                        if not isinstance(query_profile, Assistant):
                            r = {"kind":"unavailable", "text":"未配置本机桌宠档案，未修改进度。"}
                        else:
                            @contextmanager
                            def progress_gate():
                                if not self.lock.acquire(timeout=.025):
                                    raise ValueError("local selection busy")
                                try:
                                    if (self._closing or not result_profile_current() or
                                            not progress_selection_current() or self.phase != "thinking"):
                                        raise ValueError("local selection changed")
                                    yield
                                finally:
                                    self.lock.release()
                            try:
                                text = visual_progress.mutate(query_profile, query_path, stamp, s, progress_gate,
                                                              project=query_project)
                            except (OSError, ValueError, sqlite3.Error):
                                r = {"kind":"unavailable", "text":"无法确认本机进度改动。请重新查看，未自动重试。"}
                            else:
                                r = {"kind":"visual_progress_edit", "text":text}
                    elif monitor_lookup and not isinstance(query_profile, Assistant):
                        r = {"kind":"unavailable", "text":"没有可核对的本机监看档案；状态未知。"}
                    elif result_lookup and isinstance(query_profile, Assistant):
                        hint = (readback[2] if readback is not None and
                                readback[:2] == (query_profile, query_path) else None)
                        r = query_profile._lookup_result(verified_unsaved_generation=hint, display_path=query_path)
                        result_view = (query_profile, query_path, r["_result_view"])
                    else:
                        r = query_profile.handle(s, **args)
                    monitor_target = r.get("_monitor_target") if monitor_lookup else None
                    phase, detail = ("error" if r["kind"] in ("unavailable", "stale") else "done"), r["text"]
                    if memory_source_lookup and r["kind"]=="memory_source":
                        memory_source_publication=(query_profile,query_path,detail)
                    if (r["kind"] == "chat" and r.get("source") == "local"
                            and isinstance(detail, str) and detail.strip()):
                        source = "local_chat"  # Presentation kind, not an identity or playback receipt.
                    elif r["kind"] in ("observation_resume", "monitor_status") and type(detail) is str and detail.strip():
                        source = r["kind"]  # Read-only view, not a model reply or receipt.
                    elif r["kind"] == "clarify" and type(detail) is str and detail.strip():
                        source = "local_clarification"
                    elif r["kind"] == "invalid" and type(detail) is str and detail.strip():
                        source = "local_validation_rejection"
                    elif type(detail) is str and detail.strip():
                        if progress_lookup:
                            source = "visual_progress"
                        elif progress_edit:
                            source = "visual_progress_edit"
                        elif monitor_lookup and r["kind"] == "unavailable":
                            source = "monitor_status"
                        elif result_lookup and r["kind"] in ("result", "unavailable"):
                            source = "local_result_query"
                        elif r["kind"] == "observation_summary":
                            source = "observation_summary"
                except Exception:
                    phase, detail = "error", "助手没有完成这条消息。"
                with self.lock:
                    if turn is not None and self._local_reply is turn:
                        self._local_reply = None
                    if turn is not None and turn.revoked:
                        self.phase = "done"
                        self.detail = "已撤回本次文字回复，未记入最近对话。"
                        self._reply_source = "local_chat_cancelled"
                    elif not self._closing:
                        if scoped_lookup and not result_profile_current():
                            self.phase, self.detail = "error", "档案已变更，本次结果未显示。"
                            self._reply_source = None
                        elif (progress_lookup or progress_edit) and not progress_selection_current():
                            self.phase, self.detail = "error", "看屏进度的项目或档案已变更，请重新查看。"
                            self._reply_source = None
                        elif observation_target and phase == "done" and source in ("observation_resume","observation_summary"):
                            def publish():
                                self.phase, self.detail, self._reply_source = phase, detail, source
                                self._published_observation = observation_target
                            try:
                                self._observation_view_locked(observation_target, publish)
                            except (ValueError, OSError, sqlite3.Error):
                                self.phase, self.detail = "error", "观察档案已变更或暂无法核对，本次结果未显示。"
                                self._reply_source = None
                        else:
                            self.phase, self.detail = phase, detail
                            self._reply_source = source
                            self._published_result = result_view if source == "local_result_query" else None
                            self._published_memory_source = memory_source_publication
                            self._published_visual_progress = progress_view if source == "visual_progress" else None
                            if (self._monitor_stop_enabled and phase == "done" and source == "monitor_status"
                                    and isinstance(monitor_target, MonitorTarget) and self.task is None):
                                self._monitor_offer = _MonitorStopOffer(
                                    secrets.token_hex(16), query_profile, monitor_target, time.monotonic()+45)
            threading.Thread(target=reply, daemon=True).start()
            return True


def _unique_json_command(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError()
        result[key] = value
    return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def version_string(self):
        # Loopback session: no runtime/Python banner in any response or error.
        return "xukong"

    def reply(self, status, value, mime="application/json"):
        if not isinstance(value, bytes):
            value = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime if mime.startswith("image/") else mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(value)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(value)

    def authorized(self):
        return hmac.compare_digest(self.headers.get("X-Xukong-Key", "").encode("utf-8"), self.server.token.encode("ascii"))

    def right_host(self):
        return self.headers.get("Host") == self.server.origin.removeprefix("http://")

    def do_GET(self):
        if self.right_host():
            if self.path in ASSETS:
                filename, kind = ASSETS[self.path]
                return self.reply(200, (WEB / filename).read_bytes(), kind)
            if self.path in TIMELINE_ASSETS and self.server.core.timeline is not None:
                filename, kind = TIMELINE_ASSETS[self.path]
                return self.reply(200, (WEB / filename).read_bytes(), kind)
            if self.path == "/api/timeline" and self.authorized() and self.server.core.timeline is not None:
                state = self.server.core.timeline.snapshot()
                state["orderPreviewScope"] = self.server.core.order_preview_scope()
                if self.server.core.enable_draft:
                    state["orderDraftAvailable"] = True
                planner = self.server.core.plan_preview_state()
                if planner is not None:
                    state["orderPlanFixture"] = planner
                return self.reply(200, state)
            if self.path == "/api/state" and self.authorized():
                try:
                    return self.reply(200, self.server.core.snapshot())
                except Exception:
                    return self.reply(500, {"error": "无法读取助手状态。"})
        return self.reply(404, {"error": "不可访问"})

    def do_POST(self):
        if (self.path not in ("/api/command", "/api/dictation", "/api/order-demo", "/api/order-preview", "/api/task-history") or not self.right_host() or not self.authorized()
                or self.headers.get("Origin") != self.server.origin):
            return self.reply(404, {"error": "不可访问"})
        if self.path in ("/api/order-demo", "/api/order-preview") and self.server.core.timeline is None:
            return self.reply(404, {"error": "不可访问"})
        if self.path == "/api/dictation":
            # Ordinary Host and mismatched fixtures do not parse request bodies.
            panel = self.server.core._dictation_panel
            if panel is None or not panel.authorized(self.headers.get("X-Xukong-Dictation")):
                return self.reply(404, {"error": "不可访问"})
        try:
            n = int(self.headers.get("Content-Length", ""))
            if not 0 < n <= 8192 or self.headers.get_content_type() != "application/json":
                raise ValueError()
            self.connection.settimeout(3)
            data = self.rfile.read(n)
            if self.path == "/api/task-history" and (len(data)!=n or len(self.headers.get_all("Content-Length",[]))!=1
                    or self.headers.get("Transfer-Encoding") is not None):
                raise ValueError()
            if self.path == "/api/order-demo":
                result = match_demo(json.loads(data, object_pairs_hook=_unique_json_command))
                return self.reply(200, result)
            if self.path == "/api/order-preview":
                result = self.server.core.order_preview_command(json.loads(data, object_pairs_hook=_unique_json_command))
                return self.reply(200, result) if result is not None else self.reply(409, {"ok": False})
            # Parse once, before dispatch; do not choose parsing rules from
            # the last value of an ambiguous kind/identity declaration.
            command = json.loads(data, object_pairs_hook=_unique_json_command)
            if not isinstance(command, dict):
                raise ValueError()
        except (ValueError, TimeoutError, RecursionError):
            return self.reply(400, {"error": "无法读取请求"})
        try:
            if self.path=="/api/task-history":
                history=self.server.core.task_history_page(command)
                return self.reply(200,{"ok":True,"history":history}) if history is not None else self.reply(409,{"ok":False})
            continuous=getattr(self.server.core,"_continuous_voice",None)
            if (self.path=="/api/command" and (getattr(self.server.core,"_dsh_natural_team_fixture",False)
                    or getattr(self.server.core,"_dsh_natural_scope_request_fixture",False)) and continuous is None):
                return self.reply(409,{"ok":False})
            if (self.path=="/api/command" and continuous is not None and
                    (continuous.local_only or continuous.natural_voice)
                    and command.get("kind") not in (("voice_capture","voice_attention","dsh_stop")
                       if continuous.natural_voice else ("voice_capture","voice_attention"))):
                # Special-case HTTP routes otherwise bypass Host.command
                # (history, reminders, scope). This local caption preview
                # permits only its two explicit original microphone controls.
                return self.reply(409,{"ok":False})
            if self.path == "/api/dictation":
                result = self.server.core.dictation_command(command, self.headers.get("X-Xukong-Dictation"))
                if result is None:
                    return self.reply(404, {"error": "不可访问"})
                ok, state = result
                return self.reply(200 if ok else 409, {"ok": ok, **state})
            if command.get("kind") == "read_withdrawn_history":
                history = self.server.core.review_withdrawn_local_history(command)
                if history is None:
                    return self.reply(409, {"ok": False})
                return self.reply(200, {"ok": True, "history": history})
            from desktop.assistant.pet_preview import SCOPE_KINDS
            if (type(command.get("kind")) is str and command["kind"] in SCOPE_KINDS) or command.get("kind") in ("dsh_preview_prepare","dsh_preview_start","dsh_preview_cancel"):
                result=self.server.core._pet_preview.command(self.server.core,command)
                return self.reply(200, {"ok":True,**result}) if result is not None else self.reply(409,{"ok":False})
            if command.get("kind") == SNOOZE_DUE_KIND:
                receipt = self.server.core.snooze_displayed_reminder(command)
                if receipt is None:
                    return self.reply(409, {"ok": False})
                return self.reply(200, {"ok": True, "snooze": receipt})
            if command.get("kind") == "text":
                command = _TextSubmission(command)
            ok = self.server.core.command(command)
        except Exception:
            return self.reply(500, {"error": "请求未确认，请检查当前状态。"})
        receipt = {"ok": ok}
        if type(command) is _TextSubmission:
            if ok and command.dsh_display is not None:
                receipt["dshDisplay"] = command.dsh_display
                if command.dsh_text_turn is not None:
                    receipt["dshTextTurn"] = command.dsh_text_turn
            if ok and command.review_task_id is not None:
                receipt["reviewTaskId"] = command.review_task_id
            if not ok and command.blocked_by_review_task_id is not None:
                receipt["blockedByReviewTaskId"] = command.blocked_by_review_task_id
        return self.reply(200 if ok else 409, receipt)


def make_server(core):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.origin = f"http://127.0.0.1:{server.server_port}"
    server.token = secrets.token_urlsafe(32)
    server.core = core
    return server


def serve_native(server, runner, *, print_local_url=False):
    """Serve the single app session while a platform GUI owns the main thread."""
    http = threading.Thread(target=server.serve_forever, name="xukong-loopback", daemon=True)
    http.start()
    try:
        if print_local_url:
            print(server.origin + "/#" + server.token, flush=True)
        return runner(server)
    finally:
        worker = server.core.begin_shutdown(wait_for_voice=True)
        server.shutdown()
        http.join()
        if worker:
            worker.join()


def _prepare_native():
    if sys.platform == "darwin":
        from desktop.native.macos_overlay import prepare_startup
    elif sys.platform == "win32":
        from desktop.native.windows_overlay import prepare_startup
    elif sys.platform == "linux":
        from desktop.native.linux_overlay import prepare_startup
    else:
        raise RuntimeError("此系统没有已接入的原生桌宠。")
    return prepare_startup()


def _check_web_assets(*, timeline):
    # Use the same resource list as the conventional and native Host.
    # WebP layers deliberately retain their existing missing-image fallback.
    groups = (ASSETS, TIMELINE_ASSETS) if timeline else (ASSETS,)
    for group in groups:
        for filename, mime in group.values():
            if not mime.startswith("text/"):
                continue
            path = WEB / filename
            try:
                if path.is_file():
                    with path.open("rb") as asset:
                        if asset.read(1):
                            continue
            except OSError:
                pass
            raise RuntimeError(f"缺少或无法读取随附的桌宠界面文件：{filename}。请核对源码或离线包是否完整。")


def main(*, scope_access=None):
    # Deployment may provide a reviewed ceiling. CLI, page and text-model
    # configuration cannot enable screen access or choose a visual account.
    if sys.argv[1:2] == ["--visual"]:
        if scope_access is not None:
            raise SystemExit("桌宠授权配置不能转交独立视觉入口。")
        from desktop.control.cli import main as visual
        args = sys.argv[2:]
        if args[:1] == ["--dsh"]:
            from desktop.dsh_visual.__main__ import main as dsh_visual
            raise SystemExit(dsh_visual(args[1:]))
        if args[:1] == ["--progress-profile"]:
            if len(args) < 2 or not args[1] or args[1].startswith("-"):
                raise SystemExit("--visual --progress-profile 后需要本机桌宠档案目录。")
            directory = Path(args[1]).expanduser().absolute()
            def begin_progress():
                try:
                    return visual_progress.begin(directory)
                except visual_progress.UnresolvedVisualOwnership:
                    print("旧看屏记录归属无法核实，原记录已保留；先核对/备份再继续，本次未发送或输入。",
                          file=sys.stderr)
                    raise
            raise SystemExit(visual(args[2:], begin_progress=begin_progress))
        raise SystemExit(visual(args))
    p = argparse.ArgumentParser(epilog="通用看屏操作请运行 python3 -m desktop --help")
    p.add_argument("--timeline", action="store_true", help="启用时间轴、整屏观察与可选监督操作")
    p.add_argument("--dsh-project", help="本机项目进度名，只有 DSH 续办 才发送已存备注")
    agent = p.add_mutually_exclusive_group()
    agent.add_argument("--dsh", action="store_true", help="仅 DSH 前缀文字及其会话上下文发送至 DeepSeek，可能产生费用")
    p.add_argument("--dsh-team",action="store_true",help="本机明确单轮文字团队云端授权；还须在私有终端确认确切目标及费用。默认关闭。")
    agent.add_argument("--hermes", action="store_true", help="显式前缀转发到本机 Hermes，服务可调用模型和工具并记录请求")
    p.add_argument("--plan-preview-fixture", action="store_true", help="仅为内置虚构订单生成本机只读规划示例")
    p.add_argument("--monitor-stop", action="store_true",
                   help="Linux 工程选项：允许从已核对的独立监看状态面板手动发出调度停止")
    p.add_argument("--profile", type=Path)
    p.add_argument("--local-endpoint")
    p.add_argument("--local-model")
    p.add_argument("--managed-engine", type=Path)
    p.add_argument("--managed-model", type=Path)
    p.add_argument("--voice-partials", action="store_true", help="明确唤醒后显示本地临时转写，须配置语音模型")
    p.add_argument("--voice-model-dir", type=Path, help="通过本机语音模型目录开启可选语音；不会自动打开麦克风")
    p.add_argument("--wake-model-dir", type=Path, help="可选的独立本机唤醒模型目录；仍须选择本机转写模型")
    p.add_argument("--vision-pixel-review", action="store_true",
                   help="在桌宠启用内置合成图像素核对，不调用模型或操作设备")
    ui = p.add_mutually_exclusive_group()
    ui.add_argument("--no-browser", action="store_true")
    ui.add_argument("--native", action="store_true", help="试运行平台原生浮窗；不开外部浏览器")
    p.add_argument("--print-local-url", action="store_true", help="仅供受控验收：向标准输出打印本地会话链接")
    a = p.parse_args()
    # Linux default remains offline. Explicit local draft audio and the
    # existing fixed DSH text/Team channels are deliberately separate ceilings.
    # Even the local model directory never opens a microphone by itself;
    # the original versioned, explicit voice_capture request is still needed.
    linux_native = sys.platform == "linux" and a.native
    linux_local_voice = linux_native and a.voice_model_dir is not None
    if linux_native and (scope_access is not None or a.hermes or
            a.timeline or a.managed_engine or a.managed_model or a.local_endpoint or
            a.local_model or a.monitor_stop or a.vision_pixel_review or
            (linux_local_voice and (a.dsh or a.dsh_team or a.dsh_project is not None or a.print_local_url))):
        p.error("Linux 原生浮球仅支持本机界面、独立本机听写或显式 DSH 文字；听写不可与 DSH/Team、其他模型、监督或会话链接导出同开。")
    if a.dsh_team and (not linux_native or not a.dsh or a.dsh_project is not None
            or scope_access is not None or a.print_local_url or a.voice_model_dir or a.wake_model_dir or a.voice_partials or a.timeline):
        p.error("团队仅限显式原生 DSH 单次文字授权，不接受续办、麦屏、视觉或其他模式。")
    if scope_access is not None:
        from desktop.dsh_visual.pet_scope import ScopeAccess
        if (type(scope_access) is not ScopeAccess or not a.native or not a.dsh
                or a.timeline or a.print_local_url or a.vision_pixel_review):
            p.error("分项核对仅用于独立的原生 DSH 桌宠会话。")
    if a.dsh_project is not None:
        try:
            dsh_project.validate(a.dsh_project)
        except ValueError as exc:
            p.error(str(exc))
    if a.plan_preview_fixture and not a.timeline:
        p.error("--plan-preview-fixture 需要同时启用 --timeline。")
    if a.voice_partials and a.voice_model_dir is None:
        p.error("--voice-partials 需要同时提供 --voice-model-dir。")
    if a.wake_model_dir is not None and a.voice_model_dir is None:
        p.error("--wake-model-dir 需要同时提供本机转写模型。")
    if bool(a.local_endpoint) != bool(a.local_model):
        p.error("本地模型地址和名称需一同提供。")
    if a.hermes and a.local_endpoint:
        # Reserve the Hermes port while both text routes are enabled. Do
        # not infer receiver identity from a working local listener.
        try:
            local_port = urlsplit(a.local_endpoint).port
        except ValueError:
            p.error("本地模型地址或端口无效。")
        if local_port == HERMES_LOOPBACK_PORT:
            p.error("同时启用 Hermes 时，普通聊天必须使用不同的本机端口。请检查 --local-endpoint。")
    if bool(a.managed_engine) != bool(a.managed_model) or a.managed_engine and a.local_endpoint:
        p.error("请成对提供随应用启动的引擎与模型，或成对提供本机端点；不能同时使用。")
    vision_provider = None
    if a.vision_pixel_review:
        try:
            from desktop.grounding.vision_local import local_pixel_provider
            vision_provider = local_pixel_provider()
        except ImportError:
            p.error("合成图像素核对需要 Pillow。")
    native_run = None
    if a.native:
        try:
            native_run = _prepare_native()
        except RuntimeError as exc:
            p.error(str(exc))
    try:
        _check_web_assets(timeline=a.timeline)
    except RuntimeError as exc:
        p.exit(2, f"桌宠未启动：{exc}\n")
    profile = a.profile if a.profile is not None else Path.home() / ".xukong-blackhole"
    with ExitStack() as stack:
        if a.managed_engine:
            from desktop.assistant.runtime import ManagedLocalModel
            owned = ManagedLocalModel(a.managed_engine, a.managed_model)
            stack.callback(owned.close)
            model = owned.start()
        else:
            model = ChatEndpoint(a.local_endpoint, a.local_model) if a.local_endpoint else None
        gateway = None
        dsh = None
        if a.dsh:
            import os
            from desktop.assistant.dsh import DshGateway
            try:
                extra={}
                if a.dsh_team:
                    from desktop.assistant.team_consent import TeamCloudConsent,disable_team_core_dumps
                    key=os.environ.get("DEEPSEEK_API_KEY")
                    if not key or not key.strip() or key.strip()=="offline-fixture":
                        raise ValueError("未配置真实团队凭据，未联网。")
                    extra["team_consent"]=TeamCloudConsent.from_terminal()
                    disable_team_core_dumps()
                dsh = DshGateway(os.environ.get("DEEPSEEK_API_KEY"),
                                 runtime_root=os.environ.get("XUKONG_DSH_NODE_ROOT"),
                                 native_text_only=linux_native,**extra)
            except ValueError as exc:
                p.error(str(exc))
            stack.callback(dsh.reset)
        if a.hermes:
            import os
            try:
                gateway = HermesGateway(os.environ.get("XUKONG_HERMES_KEY"))
            except ValueError as exc:
                p.error(str(exc))
        try:
            assistant = Assistant(profile / "state.sqlite3", local_model=model)
        except (UnsafeProfileLink, UnsafeProfilePermission):
            p.exit(2, "桌宠未启动：本机档案须存放在仅当前用户可访问的位置，不能使用符号链接。"
                      "没有自动改动已有档案或权限。请先核对档案设置。\n")
        core = Host(assistant, monitor_stop=a.monitor_stop, hermes=gateway, dsh=dsh, dsh_project_name=a.dsh_project,
                    vision_provider=vision_provider, scope_access=scope_access,
                    dsh_text_only=linux_native and a.dsh, timeline=a.timeline, plan_fixture=canned_stream if a.plan_preview_fixture else None)
        if a.voice_model_dir:
            core.configure_voice(a.voice_model_dir, a.wake_model_dir, partials=a.voice_partials)
            stack.callback(core.mute_voice)
        s = stack.enter_context(make_server(core))
        if native_run is not None:
            serve_native(s, native_run, print_local_url=a.print_local_url)
        else:
            url = s.origin + "/#" + s.token
            if a.no_browser or (not webbrowser.open(url)) or a.print_local_url:
                print(url, flush=True)
            try:
                s.serve_forever()
            except KeyboardInterrupt:
                worker = s.core.begin_shutdown()
                if worker:
                    worker.join()



if __name__ == "__main__":
    main()
