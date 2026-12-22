"""Pure codec for one documented Chat Completions text envelope; no connector.

A request value is not authorization. A trusted future caller must use the same
approved instance and claim dispatch separately in SessionTextConsent. No I/O,
credentials, retries, rendering, or action dispatch belongs in this module.
"""
from dataclasses import dataclass, field
from enum import Enum
import json
import re
import unicodedata

from .external_text_policy import AcceptedText, PublicTextProvider, _bounded_text, _valid_ref


class AuditedTextProfile(Enum):
    # Matches the published HTTP example. Not a live capability or default.
    OPENAI_6_2_SOL = "gpt-6.2-sol"


@dataclass(frozen=True, slots=True)
class TextWireRequest:
    body: bytes = field(repr=False)

    @property
    def origin(self) -> str:
        return PublicTextProvider.OPENAI_TEXT.origin

    @property
    def path(self) -> str:
        return PublicTextProvider.OPENAI_TEXT.path


class TextWireError(ValueError):
    """Safe local error; never includes a raw request, reply or identifier."""


MAX_COMPLETION_TOKENS = 256
MAX_REQUEST_BYTES = 4096
MAX_RESPONSE_BYTES = 65_536
MAX_REPLY_CHARS = 4096
MAX_REPLY_BYTES = 12_288
_MAX_PROMPT_TOKENS = 10_000_000
_REQUEST_ERROR = "外部文字请求不符合已审核的格式。"
_REPLY_ERROR = "外部服务没有返回一条可展示的完整文字。"
_CONTENT_TYPE = re.compile(r'(?i:application/json(?:[ \t]*;[ \t]*charset[ \t]*=[ \t]*(?:utf-8|"utf-8"))?)',
                           re.ASCII)
_COMPLETION_ID = re.compile(r"chatcmpl-[A-Za-z0-9_-]{1,100}", re.ASCII)


def encode_request(accepted: AcceptedText, profile: AuditedTextProfile) -> TextWireRequest:
    """Encode this approved user text exactly, without attaching other context."""
    if (profile is not AuditedTextProfile.OPENAI_6_2_SOL or type(accepted) is not AcceptedText
            or accepted.provider is not PublicTextProvider.OPENAI_TEXT
            or not _valid_ref(accepted.ref) or not _bounded_text(accepted.text)):
        raise TextWireError(_REQUEST_ERROR)
    body = json.dumps({
        "model": profile.value,
        "messages": [{"role": "user", "content": accepted.text}],
        "stream": False,
        "n": 1,
        "max_completion_tokens": MAX_COMPLETION_TOKENS,
        "store": False,
        "service_tier": "default",
    }, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    if len(body) > MAX_REQUEST_BYTES:
        raise TextWireError(_REQUEST_ERROR)
    return TextWireRequest(body)


def _unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError()
        out[key] = value
    return out


def _reject_number(_value):
    # No field in this audited shape requires a float or JSON extensions.
    raise ValueError()


def _parse_int(value):
    if len(value) > 18:
        raise ValueError()
    return int(value)


def _load_reply(raw):
    try:
        return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_object,
                          parse_int=_parse_int, parse_float=_reject_number, parse_constant=_reject_number)
    except (ValueError, RecursionError):
        # Do not carry the parser's raw document as exception context.
        return None


def _keys(value, required, optional=()):
    return type(value) is dict and required <= value.keys() and value.keys() <= required.union(optional)


def _count(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def _valid_details(value, allowed, limit, zero_only):
    return (_keys(value, set(), allowed) and all(_count(v,limit) for v in value.values())
            and all(value.get(k,0) == 0 for k in zero_only))


def _valid_usage(usage):
    if not _keys(usage, {"prompt_tokens","completion_tokens","total_tokens"},
                 {"prompt_tokens_details","completion_tokens_details"}):
        return False
    prompt, completion, total = (usage[k] for k in ("prompt_tokens","completion_tokens","total_tokens"))
    if (not _count(prompt,_MAX_PROMPT_TOKENS) or not _count(completion,MAX_COMPLETION_TOKENS)
            or not _count(total,_MAX_PROMPT_TOKENS + MAX_COMPLETION_TOKENS) or total != prompt + completion):
        return False
    return (
        ("prompt_tokens_details" not in usage or _valid_details(usage["prompt_tokens_details"],
            {"audio_tokens","image_tokens","cached_tokens","cache_write_tokens","text_tokens"},
            prompt, {"audio_tokens","image_tokens"}))
        and ("completion_tokens_details" not in usage or _valid_details(usage["completion_tokens_details"],
            {"accepted_prediction_tokens","rejected_prediction_tokens","audio_tokens","reasoning_tokens","text_tokens"},
            completion, {"accepted_prediction_tokens","rejected_prediction_tokens","audio_tokens"}))
    )


def _reply_text(result, profile):
    if not (_keys(result, {"id","object","created","model","choices"}, {"usage","service_tier"})
            and result["object"] == "chat.completion" and result["model"] == profile.value
            and type(result["id"]) is str and _COMPLETION_ID.fullmatch(result["id"])
            and _count(result["created"],10**10)
            and ("service_tier" not in result or result["service_tier"] == "default")
            and ("usage" not in result or _valid_usage(result["usage"]))
            and type(result["choices"]) is list and len(result["choices"]) == 1):
        return None
    choice = result["choices"][0]
    if not (_keys(choice, {"message","index","finish_reason"}, {"logprobs"})
            and type(choice["index"]) is int and choice["index"] == 0
            and choice["finish_reason"] == "stop" and choice.get("logprobs") is None):
        return None
    msg = choice["message"]
    if not (_keys(msg, {"role","content"}, {"refusal","annotations"})
            and msg["role"] == "assistant" and msg.get("refusal") is None
            and ("annotations" not in msg or msg["annotations"] == [])):
        return None
    text = msg["content"]
    if (type(text) is not str or not 0 < len(text) <= MAX_REPLY_CHARS or not text.strip()
            or any(c not in "\n\t" and unicodedata.category(c) in {"Cc","Cf","Cs","Zl","Zp"} for c in text)
            or len(text.encode("utf-8")) > MAX_REPLY_BYTES):
        return None
    return text.strip()


def decode_reply(raw: bytes, profile: AuditedTextProfile, *, status_code: int, content_type: str) -> str:
    """Normalize one complete response into a display-only string.

    Treat the return value as literal text, never HTML/Markdown/action syntax.
    The caller owns socket/TLS, duplicate HTTP header/framing checks and the
    actual transport deadline; this only sees bounded bytes and typed metadata.
    """
    if (profile is not AuditedTextProfile.OPENAI_6_2_SOL or type(status_code) is not int or status_code != 200
            or type(content_type) is not str or len(content_type) > 80
            or not _CONTENT_TYPE.fullmatch(content_type.strip(" \t"))
            or type(raw) is not bytes or not 0 < len(raw) <= MAX_RESPONSE_BYTES):
        raise TextWireError(_REPLY_ERROR)
    text = _reply_text(_load_reply(raw),profile)
    if text is None:
        raise TextWireError(_REPLY_ERROR)
    return text
