"""First-decision seam on a reserved existing provider/owner.

No provider selection, credential resolution, screen capture, Session creation,
Brain construction/run, tool or input. The trusted Host must reserve its actual
configured provider, exact current task/request and (for C) its original
native Brain and frame lease. This is not a production Host activation.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from hashlib import sha256
import json

from freefall.brain.prompt import OPEN_COMMAND_LINE, system_prompt
from freefall.commands import COORDINATE_SPACES, Command, LineParser
from freefall.providers.openai_compatible import OpenAICompatibleProvider
from freefall.server.dispatch import SessionBrain
from freefall.types import Frame, Message

from .frame_lease import FrameLease
from .unified_route import Authority, Binding, Decision, DecisionTurn, ROUTE_CONTRACT

# Shared with the isolated prepared-C experiment: no second pointer model,
# hidden tool, memory/task mutation, held input or model-declared completion.
FIRST_VERBS = frozenset(("click", "double", "drag", "open", "scroll", "press", "type"))
CONTEXT_BYTES = 4096
AUTHORITY_POLL = 0.025


def action_grammar(brain: SessionBrain, verbs: frozenset[str]) -> str:
    """Use the original Freefall grammar for the owner's exact model space.

    The owner explicitly attests verbs at every admission. In particular open
    is not inferred from OS/model name. Never include the original conflicting
    command-only output instructions in the JSON first-decision contract.
    """
    if (not isinstance(brain, SessionBrain) or brain.space not in COORDINATE_SPACES
            or type(verbs) is not frozenset or not verbs or not verbs <= FIRST_VERBS
            or brain.cfg.guide):
        raise ValueError("original acting brain and scoped first verbs required")
    prompt = system_prompt(brain.space, pointer=False, elements=False, guide=False,
                           platform=brain.cfg.platform, app_client=brain.cfg.app_client,
                           draw=False, draw_visible=False)
    if prompt.count("Commands (") != 1 or prompt.count("\nHow to work:") != 1:
        raise ValueError("original command grammar changed")
    part = prompt.split("Commands (", 1)[1].split("\nHow to work:", 1)[0]
    lines = part.splitlines()
    base = ["Commands (" + lines[0]]
    entries = {verb: [] for verb in verbs}
    for line in lines[1:] + OPEN_COMMAND_LINE.splitlines():
        token = line.split(None, 1)[0] if line.strip() else ""
        if token in entries and line not in entries[token]:
            entries[token].append(line)
    if any(not group for group in entries.values()):
        raise ValueError("original command grammar incomplete")
    for verb in sorted(entries):
        base.extend(entries[verb])
    return "\n".join(base)


def _proposal_valid(decision, frame, space, verbs):
    # Validate, do not transform the original model line into a new raw/user
    # command. The original Brain's real action parser still owns dispatch.
    line = decision.proposal
    if type(line) is not str or line.split(" ", 1)[0] not in verbs:
        return False
    parser = LineParser(width=frame.width, height=frame.height, space=space, elements=None)
    parsed = parser.feed(line + "\n")
    return (len(parsed) == 1 and isinstance(parsed[0], Command)
            and parsed[0].verb in verbs and not parser.prose and not parser.buffer)


@dataclass(frozen=True, slots=True)
class FirstDecisionResult:
    status: str
    turn: DecisionTurn | None = field(default=None, repr=False)
    decision: Decision | None = field(default=None, repr=False)
    space: str | None = None
    # Only the original same-process owner gets the existing C lease.
    # Never serialize the lease or its frame to the renderer.
    lease: FrameLease | None = field(default=None, repr=False)


class FirstDecisionAttempt:
    """One model stream on the reserved original provider.

    reserve_once(binding, provider) is a trusted Host global request claim.
    authority(binding) returns the exact current task/revision/source grant.
    owner_current(binding, provider, brain, space, max_tokens, verbs) must
    attest the existing actual provider selection/reservation, recipient,
    metadata capabilities, cap, owner generation and scope. It cannot be
    implemented as a caller string equality. A provider timing object is
    mutable: do not reserve a provider already streaming elsewhere.
    frame_lease is the original owner's one-use authorized FrameLease.
    take() returns the exact existing JPEG; original_for_model() rechecks
    its current model/image scope, separately from original_for_owner()'s
    C input scope. No new frame is relabeled under an old binding.
    On completed C, caller retains this same lease until same-lifecycle
    gate/dispatch or retires it; all other outcomes retire here.
    These are admission hooks, not grants. The existing transport/owner must
    still gate the last network send and input dispatch and revoke independently.
    """

    def __init__(self, binding: Binding, provider: OpenAICompatibleProvider, *,
                 brain: SessionBrain | None = None, verbs=frozenset(),
                 reserve_once, authority, owner_current, now_ns, stop: asyncio.Event,
                 max_tokens: int, minimal_context="", context_allowed=False,
                 frame_lease: FrameLease | None = None,
                 on_route=lambda _: None, on_text=lambda _: None):
        if (type(binding) is not Binding or not isinstance(provider, OpenAICompatibleProvider)
                or provider.name != binding.provider_name or provider.strict_action_stream is not True
                or type(max_tokens) is not int or not 1 <= max_tokens <= 16384
                or type(verbs) is not frozenset or not verbs <= FIRST_VERBS
                or type(stop) is not asyncio.Event or type(context_allowed) is not bool
                or type(minimal_context) is not str or "\x00" in minimal_context
                or not all(callable(f) for f in (reserve_once, authority, owner_current, now_ns, on_route, on_text))):
            raise ValueError("existing strict provider and Host reservation required")
        if len(minimal_context.encode("utf-8")) > CONTEXT_BYTES or minimal_context and not context_allowed:
            raise ValueError("unbounded or unauthorized context")
        self.binding, self.provider, self.brain = binding, provider, brain
        self.verbs, self.space = verbs, None
        self.session = None
        if brain is not None:
            from .session import ComputerSession
            session = getattr(brain.executor, "s", None) if isinstance(brain, SessionBrain) else None
            if (not isinstance(session, ComputerSession) or session.owner is not True
                    or brain.provider is not provider or brain.ring is not session.ring
                    or brain.cfg.guide or brain.space not in COORDINATE_SPACES
                    or type(brain.cfg.max_tokens) is not int or not max_tokens <= brain.cfg.max_tokens
                    or session.planning not in (None, brain)):
                raise ValueError("original authenticated computer owner brain required")
            self.session, self.space = session, brain.space
        f = binding.frame_identity
        if f is None:
            if verbs or frame_lease is not None:
                raise ValueError("no visual command or lease without bound frame")
            grammar = ""
        else:
            if (brain is None or not verbs or provider.supports_images is not True
                    or type(frame_lease) is not FrameLease or frame_lease.binding != binding
                    or frame_lease._ring is not brain.ring):
                raise ValueError("bound image requires original owner and lease")
            grammar = action_grammar(brain, verbs)
        self._prompt = ROUTE_CONTRACT + (
            "\nA 仅依据已获准资料直答或澄清；D 为需要现实检索、工具或工作台的实际委托。"
            "不得把聊天或操作说明作为电脑动作。只使用下方支持的真实首动作语法。"
            "无获准画面或无法确定目标时 A/clarify，不能猜测、编造结果或转为 D 执行电脑动作。"
            "C 的 proposal 是一条完整模型提议，不能调用工具、补第二条或声称实际执行。"
            "\n" + grammar if grammar else
            "\n本次没有获准的屏幕及原生动作；A 同次直答/澄清，D 只委托真实外部工作，"
            "电脑操作请求需要澄清授权，不准猜测或改为 D 执行电脑。"
        )
        self._reserve, self._authority, self._owner = reserve_once, authority, owner_current
        self._now, self._stop, self._cap = now_ns, stop, max_tokens
        self._context, self._lease = minimal_context, frame_lease
        self._on_route, self._on_text = on_route, on_text
        self._spent = False

    def _live(self):
        try:
            b, p, brain, s = self.binding, self.provider, self.brain, self.session
            now = self._now()
            if (self._stop.is_set() or type(now) is not int or not 0 <= now < b.deadline_ns
                    or p.name != b.provider_name or p.strict_action_stream is not True):
                return False
            if brain is not None and (s.owner is not True or s.closing or s.stopping
                    or brain.provider is not p or brain.space != self.space
                    or brain.ring is not s.ring or s.planning not in (None,brain)
                    or brain.killswitch.stopped):
                return False
            a = self._authority(b)
            return (type(a) is Authority and a.binding == b and a.model_allowed
                    and (b.frame_identity is None or a.image_allowed)
                    and self._owner(b,p,brain,self.space,self._cap,self.verbs) is True
                    and not self._stop.is_set())
        except Exception:
            return False

    def _same_frame(self, frame, *, latest=False):
        try:
            ident = self.binding.frame_identity
            return (type(frame) is Frame and (not latest or self.session.ring.newest() is frame)
                    and frame.seq == ident.frame_seq and type(frame.jpeg) is bytes
                    and bool(frame.jpeg) and (frame.width, frame.height) ==
                    (ident.mapping.frame_width, ident.mapping.frame_height)
                    and sha256(frame.jpeg).hexdigest() == ident.content_sha256)
        except Exception:
            return False

    async def run(self):
        if self._spent:
            return FirstDecisionResult("not_admitted")
        self._spent = True
        turn = DecisionTurn(self.binding)
        started = keep = False
        iterator = pending = stop_wait = original = None
        try:
            if not self._live() or self._reserve(self.binding,self.provider) is not True:
                return FirstDecisionResult("not_admitted")
            payload = {"utterance": self.binding.final_text}
            if self._context:
                payload["authorized_context"] = self._context
            images = []
            if self.binding.frame_identity is not None:
                jpeg = self._lease.take()
                original = self._lease.original_for_model()
                if not self._same_frame(original) or jpeg is not original.jpeg:
                    return FirstDecisionResult("not_admitted")
                # Same immutable JPEG bytes, no re-encoding or duplicate
                # capture. Keep mutable owner frame metadata out of payload.
                images = [Frame(jpeg,original.width,original.height,original.t)]
                payload["frame_size"] = [original.width,original.height]
            messages = [Message("system",self._prompt),
                        Message("user",json.dumps(payload,ensure_ascii=False,separators=(",",":"),allow_nan=False))]
            if not self._live() or original is not None and (
                    self._lease.original_for_model() is not original or not self._same_frame(original)):
                return FirstDecisionResult("not_admitted")
            iterator = self.provider.stream(messages,images=images,tools=(),max_tokens=self._cap,
                                            full_completion=True).__aiter__()
            stop_wait = asyncio.create_task(self._stop.wait())
            route_seen = None
            while self._live():
                started = True
                pending = asyncio.create_task(anext(iterator))
                while True:
                    done,_ = await asyncio.wait((pending,stop_wait),timeout=AUTHORITY_POLL,
                                                 return_when=asyncio.FIRST_COMPLETED)
                    if stop_wait in done or not self._live():
                        return FirstDecisionResult("unknown")
                    if pending in done:
                        break
                try:
                    delta = pending.result()
                except StopAsyncIteration:
                    pending = None
                    if not self._live():
                        return FirstDecisionResult("unknown")
                    d = turn.finish(self.provider,exhausted=True)
                    if d is None or not self._live():
                        return FirstDecisionResult("unknown")
                    if d.route == "C":
                        if (original is None or self._lease.original_for_owner() is not original
                                or not self._same_frame(original)
                                or not _proposal_valid(d,original,self.space,self.verbs)):
                            return FirstDecisionResult("blocked_visual")
                        if not self._live():
                            return FirstDecisionResult("unknown")
                        keep = True
                        return FirstDecisionResult("completed",turn,d,self.space,self._lease)
                    return FirstDecisionResult("completed",turn,d)
                pending = None
                if not self._live():
                    return FirstDecisionResult("unknown")
                text = turn.feed(self.provider,delta)
                if turn.failure:
                    return FirstDecisionResult("unknown")
                hint = turn.route_hint
                if hint is not None and hint != route_seen:
                    route_seen = hint
                    self._on_route(hint)  # provisional, never execute
                if text and self._live():
                    self._on_text(text)  # provisional A; withdraw on unknown
            return FirstDecisionResult("unknown" if started else "not_admitted")
        except asyncio.CancelledError:
            raise
        except Exception:
            return FirstDecisionResult("unknown" if started else "not_admitted")
        finally:
            if pending is not None:
                pending.cancel()
                await asyncio.gather(pending,return_exceptions=True)
            if stop_wait is not None:
                stop_wait.cancel()
                await asyncio.gather(stop_wait,return_exceptions=True)
            if iterator is not None:
                try:
                    await iterator.aclose()
                except Exception:
                    pass
            if self._lease is not None and not keep:
                self._lease.cancel()
