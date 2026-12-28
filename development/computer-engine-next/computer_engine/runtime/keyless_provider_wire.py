"""Private typed model transport on the original authenticated native owner.

Only exact no-frame first provider request/delta/terminal/withdraw. It
cannot claim a route, grant a capability, create a task or move an image.
"""
from .first_decision_ipc import exact,hex64

EVENT="kouwen.first.provider.v1"
BASE={"v","op","request_id","nonce","header_hash"}
MAX=131072

def _text(v,cap,nonempty=True):
    try:return type(v) is str and (not nonempty or bool(v)) and "\x00" not in v and len(v.encode("utf-8"))<=cap
    except UnicodeError:return False

def _base(v):
    import re
    return (type(v) is dict and BASE<=set(v) and type(v["v"]) is int and v["v"]==1
            and type(v["request_id"]) is str and re.fullmatch("[0-9a-f]{24,64}",v["request_id"]) is not None
            and hex64(v["nonce"]) and hex64(v["header_hash"]))

def valid_from_brain(v):
    if not _base(v):return False
    if v["op"]=="withdraw":return exact(v,BASE)
    return (v["op"]=="request" and exact(v,BASE|{"configuration","max_tokens","system","text"})
            and hex64(v["configuration"]) and type(v["max_tokens"]) is int and 1<=v["max_tokens"]<=16384
            and _text(v["system"],32768) and _text(v["text"],16384))

def valid_from_host(v):
    if not _base(v) or type(v.get("seq")) is not int or not 1<=v["seq"]<=16385:return False
    fields=BASE|{"seq"}
    if v["op"]=="delta":return exact(v,fields|{"text"}) and _text(v["text"],16384)
    if v["op"]=="terminal":return exact(v,fields|{"reason"}) and v["reason"]=="stop"
    return v["op"]=="error" and exact(v,fields|{"status"}) and v["status"] in ("unknown","not_admitted")

def same_ticket(v,reserved):
    return type(reserved) is dict and all(v.get(k)==reserved.get(k) for k in ("request_id","nonce","header_hash"))

def envelope(reserved,op,**data):
    return {"v":1,"op":op,**{k:reserved[k] for k in ("request_id","nonce","header_hash")},**data}
