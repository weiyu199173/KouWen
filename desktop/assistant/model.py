"""Explicitly configured chat completion; inert text in, inert text out. No tools."""
from dataclasses import dataclass, field
import http.client
import ipaddress
import json
import ssl
import urllib.parse

@dataclass(frozen=True)
class ChatEndpoint:
    url: str
    model: str
    api_key: str = field(default="", repr=False)
    cloud: bool = False
    timeout: int = 30

    def __post_init__(self):
        u = urllib.parse.urlsplit(self.url)
        if (not u.hostname or u.path != "/v1/chat/completions" or u.query or u.fragment
                or u.username is not None or u.password is not None or not self.model.strip()
                or len(self.model) > 200 or not (1 <= self.timeout <= 90)):
            raise ValueError("模型配置不合法。")
        try:
            local = ipaddress.ip_address(u.hostname).is_loopback
        except ValueError:
            local = False
        if (self.cloud and (u.scheme != "https" or local)) or (not self.cloud and (not local or u.scheme != "http")):
            raise ValueError("本地端点须使用回环 IP 的 HTTP，云端点须显式选择云端并使用 HTTPS。")
        if self.model.startswith(("openclaw", "openclaw:")):
            raise ValueError("不允许把工具型 Gateway 当成纯文本模型。")

    def complete(self, messages, *, cloud_consent=False):
        if self.cloud and not cloud_consent:
            raise PermissionError("这条消息未获准发送给外部模型。")
        u = urllib.parse.urlsplit(self.url)
        conn = (http.client.HTTPSConnection(u.hostname, u.port, timeout=self.timeout,
                                            context=ssl.create_default_context()) if self.cloud
                else http.client.HTTPConnection(u.hostname, u.port, timeout=self.timeout))
        try:
            body = json.dumps({"model":self.model,"messages":messages,"stream":False,
                               "max_tokens":256,"temperature":0.4},ensure_ascii=False).encode()
            headers = {"Content-Type":"application/json", "Accept":"application/json"}
            if self.api_key:
                headers["Authorization"] = "Bearer " + self.api_key
            conn.request("POST", u.path, body, headers)
            resp = conn.getresponse()
            if resp.status != 200:
                raise RuntimeError(f"模型服务返回 HTTP {resp.status}。")
            raw = resp.read(131073)
            if len(raw)>131072:
                raise RuntimeError("模型响应过大。")
            try:
                choice = json.loads(raw)["choices"][0]
                msg = choice["message"]
                content = msg["content"]
                if (msg.get("role") != "assistant" or msg.get("tool_calls") or msg.get("function_call")
                        or choice.get("finish_reason") not in ("stop","length")
                        or not isinstance(content,str) or not content.strip() or len(content) > 12000):
                    raise ValueError()
                return content.strip()
            except (ValueError,TypeError,KeyError,IndexError,AttributeError):
                raise RuntimeError("模型没有返回可展示的纯文本。") from None
        finally:
            conn.close()
