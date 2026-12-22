"""In-process mock of one documented Hermes REST shape; never a connector."""
from __future__ import annotations

from dataclasses import dataclass, field
import re
import unicodedata
from typing import Callable

from .external_text_policy import _bounded_text

# Exact narrow subset of pinned NousResearch/hermes-agent b9fbeac7:
# gateway/platforms/api_server_openai_routes.py, non-stream chat completions.
# This callback does not do I/O or claim Hermes tool/memory isolation.
PATH = "/v1/chat/completions"
SESSION_HEADER = "X-Hermes-Session-Id"
MODEL = "hermes-text-fixture"
DESTINATION = "本机模拟服务 · Hermes 文字会话"
_SESSION = re.compile(r"fixture-[0-9a-f]{32}", re.ASCII)
_COMPLETION = re.compile(r"chatcmpl-[0-9a-f]{29}", re.ASCII)
# Known typed/control syntax only. Ordinary string content is displayed as
# literal text, never parsed into an action; this is not a semantic classifier.
_MARKUP = re.compile(r"<\|[^<>]+\|>|</?(?:tool_call|function_call|system|assistant|think|action)\b|"
                     r"\bmedia:|\bdata:[a-z]+/", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class FixtureResponse:
    """Only the mocked protocol fields relevant to this test; not real HTTP."""

    status: int
    headers: dict = field(repr=False)
    body: dict = field(repr=False)


def _strict_reply(result, session_id):
    if (type(result) is not FixtureResponse or type(result.status) is not int or result.status != 200
            or type(result.headers) is not dict or result.headers != {SESSION_HEADER:session_id}
            or type(result.body) is not dict):
        raise ValueError("不接受这条模拟会话回复。")
    body = result.body
    if (set(body) != {"id","object","created","model","choices","usage"}
            or body["object"] != "chat.completion" or body["model"] != MODEL
            or type(body["id"]) is not str or len(body["id"]) != 38
            or _COMPLETION.fullmatch(body["id"]) is None
            or type(body["created"]) is not int or not 0 <= body["created"] <= 10**10
            or type(body["choices"]) is not list or len(body["choices"]) != 1):
        raise ValueError("不接受这条模拟会话回复。")
    usage = body["usage"]
    choice = body["choices"][0]
    if (type(usage) is not dict or set(usage) != {"prompt_tokens","completion_tokens","total_tokens"}
            or any(type(v) is not int or not 0 <= v <= 10**7 for v in usage.values())
            or type(choice) is not dict or set(choice) != {"index","message","finish_reason"}
            or type(choice["index"]) is not int or choice["index"] != 0 or choice["finish_reason"] != "stop"
            or type(choice["message"]) is not dict or set(choice["message"]) != {"role","content"}
            or choice["message"]["role"] != "assistant"):
        raise ValueError("不接受这条模拟会话回复。")
    text = choice["message"]["content"]
    if (type(text) is not str or len(text) > 4000 or not text.strip() or _MARKUP.search(text)
            or any(c not in "\n\t" and unicodedata.category(c) in {"Cc","Cf","Cs","Zl","Zp"} for c in text)):
        raise ValueError("模拟会话没有返回可展示的普通文字。")
    return text.strip()


@dataclass(frozen=True, slots=True)
class HermesTextFixture:
    """Inject only from trusted offline engineering code. No URL, auth or default."""

    exchange: Callable[[str, dict, dict], FixtureResponse] = field(repr=False)

    def __post_init__(self):
        if not callable(self.exchange):
            raise TypeError("需要本机协议替身。")

    def complete(self, session_id, user_text):
        if (type(session_id) is not str or _SESSION.fullmatch(session_id) is None
                or not _bounded_text(user_text)):
            raise ValueError("模拟会话输入无效。")
        # No user profile, memory key, system prompt, author, provider override,
        # prior transcript, desktop results, or hardware permissions are passed.
        reply = self.exchange(PATH, {SESSION_HEADER:session_id},
                              {"model":MODEL,"messages":[{"role":"user","content":user_text}],"stream":False})
        return _strict_reply(reply,session_id)
