"""Conservative fusion for a configured local Mandarin acoustic wake detector.

A decision starts a capture/reaction only. It cannot identify the speaker,
establish liveness, permit microphone setup, grant app access, or approve action.
"""
from dataclasses import dataclass
import math
import re
from typing import Protocol

from .wake import WAKE_PHRASES, match_wake

_MAX_SECONDS = 15.0
# VAD-clipped utterance with only a small leading silence. Times are measured
# from that utterance, not wall time. i.e., do not substitute a zero on missing timestamps.
_MAX_START = .35
_MIN_SPAN = .26
_MAX_SPAN = 2.65
# A clipped/empty ASR transcript should not bypass context checks on a long clip.
_MAX_UNTRANSCRIBED_TAIL = .75

_COMPACT = re.compile(r"[ \t，,、：:—。.!！?？…]+")
_BREAK = "\r\n\v\f\x85\u2028\u2029\x00"
_QUOTE = re.compile(r"""[“”‘’"'「」『』]""")
_CONTEXT = re.compile(
    r"不要|先别|请别|请勿|别(?:喊|说|叫|唤醒|响应|启动|做)|"
    r"不(?:叫|喊|说|是|唤醒|响应|需要)|没(?:有|说|叫)|禁止|勿(?:喊|说|叫|唤醒)|"
    r"引用|举例|例如|比如|示范|举个例|唤醒词|触发词|口令|刚才说|曾经说|"
    r"重复|复述|模仿|照着念|念一遍|读一下|读出|朗读|测试|例句|台词|录音|回放|"
    r"(?:我|你|他|她|有人|对方|广播|电视|视频|旁白)(?:(?:才|刚才|正在|自己|又|会|在)*)说|"
    r"(?:说话人[ \t]*[0-9一二三]|speaker[ \t]*[0-9])\s*[:：]", re.IGNORECASE
)


class AcousticHit(Protocol):
    phrase: str
    start_s: float
    end_s: float
    utterance_s: float


@dataclass(frozen=True, slots=True)
class AcousticWake:
    """Thresholded unique exact detector hit for one finalized VAD utterance."""
    phrase: str
    start_s: float
    end_s: float
    utterance_s: float


@dataclass(frozen=True, slots=True)
class WakeDecision:
    phrase: str
    command: str | None
    source: str

    @property
    def capture_next(self) -> bool:
        return self.command is None


def _numeric(value):
    return type(value) in (float, int) and 0 <= value <= _MAX_SECONDS and math.isfinite(value)


def _freeze_audio(hit):
    try:
        p, a, b, t = hit.phrase, hit.start_s, hit.end_s, hit.utterance_s
    except (AttributeError, TypeError):
        return None
    if (not isinstance(p, str) or p not in WAKE_PHRASES or not all(_numeric(i) for i in (a, b, t))
            or a > _MAX_START or not _MIN_SPAN <= b-a <= _MAX_SPAN or b > t):
        return None
    return AcousticWake(p,a,b,t)


def decide_wake(transcript: str, acoustic: AcousticHit | None, *,
                require_acoustic: bool = True) -> WakeDecision | None:
    """Fuse exact acoustic and exact final-text wake signals.

    Set require_acoustic=False only in an explicitly ASR-only mode. With
    configured KWS, a detector miss/error must never fall through to ASR-only.
    The detector must suppress ambiguous/repeated acoustic candidates itself;
    only one canonical hit may be passed here. Any command is a draft,
    not an auto-submission; only the UI's explicit submit moves it forward.
    """
    if not isinstance(transcript, str) or len(transcript) > 2048 or any(c in transcript for c in _BREAK):
        return None
    text = transcript.strip()
    strict = match_wake(text)
    if acoustic is None:
        if require_acoustic or strict is None:
            return None
        return WakeDecision(strict.phrase, strict.command, "asr_only")
    acoustic = _freeze_audio(acoustic)
    if acoustic is None:
        return None
    if strict is not None:
        if strict.phrase != acoustic.phrase:
            return None
        return WakeDecision(strict.phrase, strict.command, "agreement")

    # Recognizer may not spell the wake correctly. Do not remove a guessed
    # textual prefix, pass raw recognition to the action pipeline, or infer
    # where within this transcript an instruction started.
    compact = _COMPACT.sub("", text)
    if any(phrase in compact for phrase in WAKE_PHRASES) or _QUOTE.search(text) or _CONTEXT.search(text):
        return None
    if not compact and acoustic.utterance_s - acoustic.end_s > _MAX_UNTRANSCRIBED_TAIL:
        return None
    return WakeDecision(acoustic.phrase, None, "acoustic_followup")

