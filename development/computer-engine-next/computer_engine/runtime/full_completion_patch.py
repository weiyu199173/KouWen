"""Opt-in complete first-decision SSE for the pinned staged Freefall source.

Legacy live action streaming is unchanged. This patch only changes calls
that explicitly request full_completion on the original OpenAI-compatible
provider. It neither creates a provider/session nor changes any endpoint.
"""
from __future__ import annotations


def patch_sources(base, http, compatible, once):
    base = once(base, "    cut_reason: str = ''\n",
        "    cut_reason: str = ''\n"
        "    complete_body: bool = False\n"
        "    full_completion_verified: bool = False\n")

    # This mode waits for the original authenticated carrier's end instead
    # of invoking the legacy background drain after the first [DONE] marker.
    # The public prepared tree has no private DSH transport argument.
    # Match only these two known staged source shapes; never add or simulate
    # a carrier on the public tree. The original provider call remains intact.
    sig = "    transport: httpx.AsyncBaseTransport | None = None,\n"
    if sig + ") -> AsyncIterator[dict[str, Any]]:" not in http:
        sig = "    strict_action_stream: bool = False,\n"
    http = once(http, sig + ") -> AsyncIterator[dict[str, Any]]:",
        sig + "    full_completion: bool = False,\n) -> AsyncIterator[dict[str, Any]]:")
    call = "    c = client(base_url or _origin(url), transport=transport)\n"
    if call not in http:
        call = "    c = client(base_url or _origin(url))\n"
    call += '    resp = await c.send(c.build_request("POST", url, headers=headers, json=payload), stream=True)\n'
    http = once(http, call,
        "    if full_completion and (not strict_action_stream or timing is None or last is not None):\n"
        "        raise ValueError('complete response requires original strict SSE')\n" + call)
    http = once(http,
        "        lines = resp.aiter_lines()\n        pending: list[str] = []",
        "        if full_completion and (resp.status_code != 200 or\n"
        "                resp.headers.get('content-type', '').split(';', 1)[0].strip().lower() != 'text/event-stream'):\n"
        "            raise ProviderError('unexpected complete response transport')\n"
        "        lines = resp.aiter_lines()\n        pending: list[str] = []")
    http = once(http,
        "            if data is DONE:\n                if timing:\n                    timing.terminal_event = True",
        "            if data is DONE:\n"
        "                if full_completion:\n"
        "                    if pending:\n"
        "                        raise ProviderError('incomplete SSE data')\n"
        "                    async for trailing in lines:\n"
        "                        if trailing.strip():\n"
        "                            raise ProviderError('unexpected data after SSE end')\n"
        "                    timing.complete_body = True\n"
        "                    return\n"
        "                if timing:\n                    timing.terminal_event = True")
    http = once(http, "\nasync def sse_json(\n",
        """
def _complete_json_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate SSE key')
        result[key] = value
    return result


def _complete_json_constant(value):
    raise ValueError('non-finite SSE value')


async def sse_json(
""")
    http = once(http, "                event = json.loads(raw)\n",
        "                event = (json.loads(raw, object_pairs_hook=_complete_json_pairs,\n"
        "                                    parse_constant=_complete_json_constant) if full_completion else json.loads(raw))\n")
    http = once(http, "                if strict_action_stream:\n                    if timing and not timing.terminal_event:",
        "                if full_completion:\n                    raise ProviderError('malformed complete SSE event') from None\n"
        "                if strict_action_stream:\n                    if timing and not timing.terminal_event:")
    http = once(http,
        "                continue\n            if isinstance(event, dict):\n",
        "                continue\n"
        "            except (ValueError, RecursionError):\n"
        "                if full_completion:\n"
        "                    raise ProviderError('malformed complete SSE event') from None\n"
        "                raise\n"
        "            if full_completion and not isinstance(event, dict):\n"
        "                raise ProviderError('invalid complete SSE event')\n"
        "            if isinstance(event, dict):\n")
    http = once(http, "                yield event\n    finally:\n        if not handed_off:",
        "                yield event\n"
        "        if full_completion:\n"
        "            raise ProviderError('complete SSE end missing')\n"
        "    finally:\n        if not handed_off:")

    compatible = once(compatible, "\nclass OpenAICompatibleProvider:\n",
        """
def _complete_choice(event, seen_stop, seen_usage_tail, identity):
    # No second choice, tools, refusals, repeated terminal or text hidden
    # after terminal. Choices=[] is the documented optional usage-only tail:
    # it can appear once, only after the real index-zero stop.
    if event.get("object") not in (None, "chat.completion.chunk"):
        raise ProviderError("invalid complete response event type")
    for key in ("id", "model"):
        value = event.get(key)
        if value is not None:
            if type(value) is not str or not value or identity.setdefault(key,value) != value:
                raise ProviderError("changed complete response identity")
    if any(event.get(key) not in (None,"",[]) for key in
           ("tool_calls","function_call","server_tool_calls","refusal","audio")):
        raise ProviderError("unsupported complete response event")
    choices = event.get("choices")
    if type(choices) is not list:
        raise ProviderError("invalid complete response choices")
    if not choices:
        if not seen_stop or seen_usage_tail or type(event.get("usage")) is not dict:
            raise ProviderError("unexpected complete response usage event")
        return seen_stop, True
    if len(choices) != 1 or seen_stop:
        raise ProviderError("multiple or late complete response choices")
    c = choices[0]
    if type(c) is not dict or type(c.get("index")) is not int or c["index"] != 0:
        raise ProviderError("invalid complete response choice index")
    d = c.get("delta")
    if type(d) is not dict or d.get("role") not in (None, "assistant"):
        raise ProviderError("invalid complete response delta")
    if d.get("content") is not None and type(d["content"]) is not str:
        raise ProviderError("invalid complete response content")
    # An empty optional field is harmless (including optional metadata
    # emitted by some provider builds). No tool/audio/refusal/reasoning
    # content is part of the authorized first-decision text contract.
    if any(key not in {"role", "content"} and value not in (None, "", [])
           for key, value in d.items()):
        raise ProviderError("unsupported complete response content")
    if "finish_reason" not in c or c["finish_reason"] not in (None, "stop"):
        raise ProviderError("unexpected complete response finish")
    return c["finish_reason"] == "stop", seen_usage_tail


class OpenAICompatibleProvider:
""")
    compatible = once(compatible,
        "        max_tokens: int = 800,\n    ) -> AsyncIterator[str]:",
        "        max_tokens: int = 800,\n"
        "        full_completion: bool = False,\n    ) -> AsyncIterator[str]:")
    compatible = once(compatible, "        self.timing = StreamTiming()\n        async for ev in sse_json(",
        "        if full_completion and tools:\n"
        "            raise ValueError('complete first response permits no tools')\n"
        "        self.timing = StreamTiming()\n"
        "        seen_stop = seen_usage_tail = False\n"
        "        complete_identity = {}\n"
        "        async for ev in sse_json(")
    call = '            transport=getattr(self, "_dsh_transport", None),\n'
    if call + "        ):" not in compatible:
        call = "            strict_action_stream=self.strict_action_stream,\n"
    compatible = once(compatible, call + "        ):",
        call + "            full_completion=full_completion,\n        ):")
    compatible = once(compatible,
        '                raise ProviderError(f"{self.vendor} error: {redact_provider_text(msg)[:200]}")\n            for choice',
        '                raise ProviderError(f"{self.vendor} error: {redact_provider_text(msg)[:200]}")\n'
        '            if full_completion:\n'
        '                seen_stop, seen_usage_tail = _complete_choice(ev, seen_stop, seen_usage_tail, complete_identity)\n'
        '            for choice')
    # Ensure rejecting a complete event closes the real SSE response now,
    # not only when an async-generator finalizer eventually runs.
    stream_open = "        async for ev in sse_json(\n"
    stream_close = "        if self.strict_action_stream and not self.timing.terminal_event:\n"
    if compatible.count(stream_open) != 1 or compatible.count(stream_close) != 1:
        raise ValueError("unexpected provider SSE loop")
    start = compatible.index(stream_open)
    end = compatible.index(stream_close, start)
    old = compatible[start:end]
    args, separator, body = old.partition("        ):\n")
    if not separator or not body:
        raise ValueError("unexpected provider SSE iterator")
    new = args.replace(stream_open, "        events = sse_json(\n", 1) + "        )\n"
    new += "        try:\n            async for ev in events:\n"
    new += "".join("    " + line if line.strip() else line for line in body.splitlines(keepends=True))
    new += "        finally:\n            if full_completion:\n                await events.aclose()\n"
    compatible = once(compatible, old, new)
    compatible = once(compatible, "        self.timing.mark_done()\n",
        "        if full_completion:\n"
        "            if (not seen_stop or not self.timing.complete_body or\n"
        "                    not self.timing.terminal_event or self.timing.truncated or self.timing.cut_reason):\n"
        "                raise ProviderError('complete response unverified')\n"
        "            self.timing.full_completion_verified = True\n"
        "        self.timing.mark_done()\n")
    return base, http, compatible


def patch_tree(root, once):
    paths = [root / "freefall" / "providers" / name
             for name in ("base.py", "_http.py", "openai_compatible.py")]
    # Validate all exact source replacements before writing any.
    new = patch_sources(*(path.read_text() for path in paths), once)
    for path, src in zip(paths, new):
        path.write_text(src)
