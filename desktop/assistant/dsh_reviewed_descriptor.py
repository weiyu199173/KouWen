"""Nonsecret canonical exact D-only workspace/role/recipient descriptor.

This digest matches the original RC.1 D-only bridge. It is NOT an API
credential, provider-ready signal, interaction permission or Session.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
import unicodedata

D_ENDPOINT="https://api.deepseek.com/anthropic/v1/messages"
D_SELECTION=("workspaceId","workspacePath","agentPreset","provider","model","reasoningEffort")
D_FIELDS=(*D_SELECTION,"endpoint","configuration")
D_HEX=re.compile(r"[0-9a-f]{64}\Z")


def _token(v):
    return (type(v) is str and 0<len(v.encode("utf-8"))<=512
            and not any(c.isspace() or unicodedata.category(c) in ("Cc","Cf","Cs") for c in v))


def valid_d_workspace_selection(workspace_id,workspace_path,agent_preset):
    try:
        return (_token(workspace_id) and _token(agent_preset) and agent_preset!="kouwen-native-text"
                and type(workspace_path) is str and workspace_path.startswith("/")
                and "\x00" not in workspace_path and len(workspace_path.encode("utf-8"))<=4096)
    except (ValueError,TypeError,UnicodeError):return False


def reviewed_d_descriptor_sha256(d):
    """Exact JS JSON.stringify array, UTF-8; invalid descriptors fail closed."""
    try:
        if (type(d) is not dict or set(d)!=set(D_FIELDS)
                or not all(_token(d[k]) for k in ("workspaceId","agentPreset","model"))
                or d["agentPreset"]=="kouwen-native-text"
                or d["provider"] not in ("deepseek-official","deepseek-account")
                or d["reasoningEffort"] not in (None,"off","low","high","max")
                or type(d["workspacePath"]) is not str or not d["workspacePath"].startswith("/")
                or "\x00" in d["workspacePath"] or len(d["workspacePath"].encode("utf-8"))>4096
                or d["endpoint"]!=D_ENDPOINT or type(d["configuration"]) is not str
                or not D_HEX.fullmatch(d["configuration"])):
            return None
        value=["kouwen-d-only-reviewed-v1",*(d[k] for k in D_FIELDS)]
        return hashlib.sha256(json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")).hexdigest()
    except (ValueError,TypeError,UnicodeError,KeyError):return None


def scope_d_descriptor_sha256(scope,*,execution=False):
    """Project an actual D reservation or observation to its reviewed scope.

    Original D submission has no endpoint field: bridge fixes the one
    official reviewed Messages endpoint. Observation/Stop must supply it.
    No goal, audio, frame, arbitrary URL or credential is included.
    """
    try:
        if type(scope) is not dict:return None
        d={k:scope[k] for k in D_FIELDS if k!="endpoint"}
        if execution:
            if "endpoint" in scope:return None  # existing exact D execution contract
            d["endpoint"]=D_ENDPOINT
        else:d["endpoint"]=scope["endpoint"]
        return reviewed_d_descriptor_sha256(d)
    except (TypeError,KeyError,ValueError):return None


@dataclass(frozen=True,slots=True,repr=False)
class DshGoalReview:
    """Actual nonsecret selected metadata displayed at native consent.

    The durable interaction scope stores only the canonical digest plus
    receiver. An opaque restored digest alone cannot be presented as an
    explicit new workspace/preset review.
    """
    workspace_id:str
    workspace_path:str
    agent_preset:str
    provider:str
    model:str
    reasoning_effort:str|None
    endpoint:str
    configuration:str
    def __post_init__(self):
        if self.digest() is None:raise ValueError("exact D-only review descriptor required")
    @classmethod
    def from_descriptor(cls,d):
        if reviewed_d_descriptor_sha256(d) is None:raise ValueError("invalid original D descriptor")
        return cls(*(d[k] for k in D_FIELDS))
    def value(self):
        return dict(zip(D_FIELDS,(self.workspace_id,self.workspace_path,self.agent_preset,self.provider,
                                  self.model,self.reasoning_effort,self.endpoint,self.configuration)))
    def digest(self):return reviewed_d_descriptor_sha256(self.value())
    def summary(self):
        # Quote the entire selected real path; never silently elide its
        # name or infer authority from the receiver hash alone.
        return ("专业工作区："+json.dumps(self.workspace_path,ensure_ascii=False)+
                "\n原官方角色："+self.agent_preset+"；模型："+self.model+
                ("；推理："+self.reasoning_effort if self.reasoning_effort is not None else ""))
