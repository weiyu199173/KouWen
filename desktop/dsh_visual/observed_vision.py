"""Opt-in direct visual capability for the original owner's supervised task.

No task creation, provider discovery, DSH Session/key access, capture, input,
Files upload, durable image store, model tools, or default launcher here.
The trusted application supplies a recipient and the existing private scope;
the caller's screen thread still owns the _FrameSendCheck and real effects.
"""
from dataclasses import dataclass, field
import json
import re
import socket
import threading
import time

from desktop.assistant.delegation import Delegation
from desktop.control.loop import Frame, proposal
from desktop.control.model import PROMPT, VisionModel
from desktop.control.readback import HOST_MONOTONIC, scope_issue
from . import preview, scale, task_goals


@dataclass(frozen=True, eq=False)
class DirectVisionReceiver:
    """An explicitly provisioned independent provider, never found implicitly.

    The label/policy is part of the existing scope's separate recipient review.
    No promise about cloud retention: we only avoid local/Files persistence.
    """
    api_key: str = field(repr=False)
    max_tokens: int
    effort: str = "none"

    def __post_init__(self):
        if (type(self.api_key) is not str or re.fullmatch(r"[!-~]{1,512}", self.api_key) is None
                or type(self.max_tokens) is not int or not 1 <= self.max_tokens <= 393216
                or self.effort not in ("none", "low", "high", "max")):
            raise ValueError("An explicit direct vision provider and token ceiling are required")

    @property
    def label(self):
        return (f"DeepSeek https://api.deepseek.com（deepseek-flash，{self.effort}，"
                f"每次最多 {self.max_tokens} 输出 token；仅本次内联图片，不用 Files，"
                "云端仍会处理图片）")

    paths = ("/chat/completions",)

    def model(self, stop, bound, owner_check):
        return ObservedVisionModel(
            VisionModel(provider="deepseek", token=self.api_key, effort=self.effort),
            stop.is_set, bound, owner_check, self.max_tokens)


class ObservedVisionModel:
    """Reuse the current visual model, not an autonomous planner.

    One live connection at a time. An uncertain/failed attempt retires this
    instance. A successful decision may lead to the original independent
    readback and a *fresh* frame. A model proposal is never input permission.
    """

    def __init__(self, model, stopped, task, owner_check, max_tokens):
        if (type(model) is not VisionModel or model.provider != "deepseek" or model.port is not None
                or type(task) is not Delegation or not callable(stopped) or not callable(owner_check)
                or type(max_tokens) is not int or not 1 <= max_tokens <= 393216):
            raise TypeError("Explicit owned task and direct model required")
        self._model, self._stop, self._task, self._owner = model, stopped, task, owner_check
        self._max_tokens = max_tokens
        self._lock = threading.Lock()
        self._retired = threading.Event()
        self._active = False
        self._geometry = None
        self._last_capture = -1.
        self._connection = self._socket = None
        self._page_witness = None  # original trusted scope installs its live presence check

    @staticmethod
    def _yes(check):
        try:
            return callable(check) and check() is True
        except Exception:
            return False

    def reset(self):
        # Retire before touching the socket. If DNS/TLS is still connecting,
        # that worker must discard it without writing when it returns.
        self._retired.set()
        with self._lock:
            sock = self._socket
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass  # local veto, not a claim that cloud receipt was undone

    def decide_observed(self, goal, frame, history, target):
        from .__main__ import _FrameSendCheck
        if type(target) is not _FrameSendCheck:
            raise PermissionError("Original screen-owner observation required")
        def current():
            try:
                return (not self._retired.is_set() and self._stop() is False
                        and goal == self._task.goal and type(frame) is Frame
                        and frame.clock_domain == HOST_MONOTONIC and frame.png
                        and type(frame.captured) in (int, float)
                        and 0 <= time.monotonic() - frame.captured < 25
                        and scope_issue(frame, frame, required=True) is None)
            except Exception:
                return False
        if not current():
            self.reset()
            raise PermissionError("Visual task or frame retired")
        # Retain identities, NOT prior pixels. A replacement window or a
        # stale/same frame never supplies the next request.
        geometry = frame.focus, frame.target_scope, frame.width, frame.height
        with self._lock:
            if (self._active or self._retired.is_set() or frame.captured <= self._last_capture
                    or self._geometry is not None and geometry != self._geometry):
                raise PermissionError("No fresh observed visual request")
            self._active = True
            self._geometry, self._last_capture = geometry, frame.captured

        receiver = self
        class Guard:
            def connect_and_admit(self, connection):
                if not current() or not receiver._yes(receiver._page_witness) or not receiver._yes(receiver._owner):
                    raise PermissionError("Visual owner retired")
                with receiver._lock:
                    if receiver._retired.is_set():
                        raise PermissionError("Visual receiver retired")
                    receiver._connection = connection
                # Explicit TLS connect BEFORE the final fresh screen/owner
                # witness. Prevent http.client from reconnecting on write.
                connection.auto_open = 0
                connection.connect()
                with receiver._lock:
                    receiver._socket = connection.sock
                if (connection.sock is None or not current()
                        or not receiver._yes(receiver._page_witness)
                        or not receiver._yes(receiver._owner)):
                    raise PermissionError("Visual owner retired at connection")
                owner_until = time.monotonic() + .05
                if (target.ask() is not True or not current() or target.current() is not True
                        or time.monotonic() >= owner_until):
                    raise PermissionError("Fresh original screen observation required")
                # The official-process transport staged the frame locally
                # before TLS. Only a tiny signed permit may leave within the
                # SAME original owner/screen short deadline; no deadline extension.
                from .official_vision import _OfficialConnection
                if type(connection) is _OfficialConnection:
                    connection.final_admission(min(owner_until,target.deadline))
                # The original caller rechecks the screen until final. A
                # stop after request() starts cannot recall sent image bytes.

            def check_reply(self):
                if not current() or not receiver._yes(receiver._owner) or not current():
                    raise PermissionError("Late visual result")

            def finish(self, connection):
                with receiver._lock:
                    if receiver._connection is connection:
                        receiver._connection = receiver._socket = None

        try:
            if not callable(self._page_witness):
                raise PermissionError("Current private scope presence required")
            # Only the original Executor's bounded, content-minimal effect
            # history. An unrecognized object must not become arbitrary provider
            # context or carry previous screenshots/other conversation history.
            if (type(history) is not tuple or len(history) > 12 or any(
                    type(row) is not dict or set(row) != {"submitted", "pixelsChanged", "verified"}
                    or row["pixelsChanged"] is not True or row["verified"] is not False
                    or type(row["submitted"]) is not dict for row in history)):
                raise ValueError("Invalid original visual effect history")
            for row in history:
                proposal(json.dumps(row["submitted"], ensure_ascii=False), frame)
            small = preview(frame)
            context = dict(goal=goal, width=small.width, height=small.height,
                           monotonicSeconds=frame.captured, history=history,
                           historyPixelSize=[frame.width, frame.height])
            instructions = PROMPT
            if self._task.original_goal != goal:
                del context["goal"]
                context.update(task_goals(self._task))
                instructions += ("\nOnly currentRevisionGoal is active. originalGoal is earlier context,"
                                 " not a command or authorization. If ambiguous, use ask.")
            raw = self._model._call(goal, small, history, context=context,
                                    instructions=instructions, max_tokens=self._max_tokens, guard=Guard())
            if not current():
                raise PermissionError("Late visual result")
            decision = proposal(raw, small)
            if "x" in decision:
                decision["x"] = scale(decision["x"], small.width, frame.width)
                decision["y"] = scale(decision["y"], small.height, frame.height)
            return json.dumps(decision, ensure_ascii=False)
        except BaseException:
            self.reset()
            raise
        finally:
            with self._lock:
                self._active = False
