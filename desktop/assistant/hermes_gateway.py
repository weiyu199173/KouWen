"""Explicit user text only. The local Hermes gateway owns its model and tools."""
import http.client
import json
import re
import secrets


HERMES_LOOPBACK_PORT = 8642


class HermesConnectionRefused(ConnectionError):
    """No connection could be established before sending the user message."""


class HermesAccessRejected(PermissionError):
    """The configured gateway returned an access refusal; effects are unknown."""


class HermesGateway:
    def __init__(self, key, port=HERMES_LOOPBACK_PORT):
        if not key or not re.fullmatch(r"[!-~]{1,512}", key):
            raise ValueError("请配置 XUKONG_HERMES_KEY，与本机 Hermes API_SERVER_KEY 一致")
        self._key = key
        self._port = port
        self.session = None

    def ask(self, text, session, *, before_send=None, on_response_headers=None):
        headers = {"Authorization": "Bearer " + self._key, "Content-Type": "application/json"}
        # Hermes otherwise derives the first session id from the opening text.
        requested_session = session or "xukong-" + secrets.token_hex(16)
        if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,200}", requested_session):
            raise ValueError("invalid Hermes session")
        headers["X-Hermes-Session-Id"] = requested_session
        body = json.dumps({"model": "hermes-agent", "stream": False,
                           "messages": [{"role": "user", "content": text}]})
        client = http.client.HTTPConnection("127.0.0.1", self._port, timeout=60)
        try:
            try:
                client.connect()
            except ConnectionRefusedError:
                raise HermesConnectionRefused() from None
            # The Host fences the body immediately before the socket request.
            # Admission does not imply that a byte reached the server.
            if before_send is not None and not before_send():
                return None, None
            client.request("POST", "/v1/chat/completions", body, headers)
            response = client.getresponse()
            if response.status in (401, 403):
                raise HermesAccessRejected()
            if response.status != 200:
                raise ValueError("gateway unavailable")
            maximum = 262144
            declared = response.length  # None for close-delimited or chunked HTTP.
            if declared is not None and declared > maximum:
                raise ValueError("oversize")
            # Parsing the transport header is not a delivery or tool receipt.
            # Signal before reading the body, which may still stall or fail.
            if on_response_headers is not None:
                on_response_headers()
            data = response.read(maximum + 1)
            if len(data) > maximum:
                raise ValueError("oversize")
            # HTTPResponse.read(n) can return early at EOF without raising
            # IncompleteRead. Do not publish or continue a partial response.
            if declared is not None and len(data) != declared:
                raise ValueError("incomplete body")
            choice = json.loads(data)["choices"][0]
            if choice.get("finish_reason") != "stop":
                raise ValueError("incomplete reply")
            message = choice["message"]
            answer = message.get("content")
            if (message.get("role") != "assistant" or message.get("tool_calls")
                    or not isinstance(answer, str) or not answer.strip() or len(answer) > 16000):
                raise ValueError("invalid reply")
            # The pinned API echoes an explicit session ID rather than
            # selecting a replacement conversation. A reply isn't a receipt
            # for this turn unless it carries exactly that one value.
            if response.headers.get_all("X-Hermes-Session-Id", []) != [requested_session]:
                raise ValueError("unexpected Hermes session")
            return answer.strip(), requested_session
        finally:
            client.close()
