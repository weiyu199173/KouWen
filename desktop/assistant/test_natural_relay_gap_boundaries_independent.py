"""Additional direct relay boundaries; fake local cap, no network."""
import json
import ssl
import time
from dataclasses import replace
from unittest.mock import patch
from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant.public_search_wire import (PublicSearchRelay,PublicSearchContext,PublicSearchUnavailable,
    LocalSearchTLS,MODEL_PATH,_dump)

def refused(fn, error=PublicSearchUnavailable):
    try: fn()
    except error: return
    raise AssertionError("must be refused")

def make():
    a=NaturalDshAccess("offline-fixture-upstream",deadline=time.monotonic()+60,
        fixture=LocalSearchTLS(49152,ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)),
        search_allowed=False,max_turns=3)
    a._relay.port=49151
    return a

def revision(i):
    return "虚构首轮" if i==1 else json.dumps({"原始目标（仅供理解，不再执行）":"虚构首轮",
        "当前有效目标":"虚构完整改口"+str(i)},ensure_ascii=False)

def bind(a,i):
    t=a.bind(revision(i),("a"*32,i),str(i)*24,lambda:True)
    assert a.admit(t);return t

def retire(a,t):
    a.revoke(t.scope[:2]);a.finish(t)

with patch("desktop.assistant.public_search_wire.HTTPSConnection",side_effect=AssertionError("no socket")),patch("socket.socket",side_effect=AssertionError("no network")):
    a=make();r=a._relay
    t1=bind(a,1);stale=r._context_for(t1.token)
    retire(a,t1)
    t2=bind(a,2);ctx=r._context_for(t2.token)
    # Late captured old context arrives while the current newer relay has
    # not registered yet. Even if a private old row is locally registered,
    # it cannot reserve a network attempt or make this newer scope fail.
    try: prior=r._turn(stale)
    except PublicSearchUnavailable: prior=None
    if prior is not None: refused(lambda:r._reserve(stale,prior,MODEL_PATH))
    row=r._turn(ctx)
    assert row.scope==t2.scope and r.report()["messages_attempted"]==0
    # Public model payload cannot inject internal ordinal or root epoch.
    raw={"model":"deepseek-flash","stream":True,"messages":[{"role":"user","content":[{"type":"text","text":"用户目标\n"+t2.goal}]}],
         "max_tokens":1024,"thinking":{"type":"disabled"},"system":"合成","bound_ordinal":3}
    refused(lambda:r._request(MODEL_PATH,t2.token,_dump(raw)))
    assert r.report()["messages_attempted"]==0
    retire(a,t2)
    t3=bind(a,3);current=r._context_for(t3.token)
    assert r._turn(current).scope==t3.scope
    # A single malformed internal position cannot change a seen binding.
    for bad in (replace(current,bound_ordinal=2),replace(current,root_first_ordinal=2),replace(current,root_epoch=2)):
        refused(lambda:r._turn(bad))
    assert a.report()["bound_turns"]==3 and a.report()["messages_attempted"]==0
    retire(a,t3);refused(lambda:a.bind(revision(4),("a"*32,4),"4"*24,lambda:True),ValueError)
    # The standalone legacy trusted callback still cannot bridge a gap
    # after an observed prior. Neither new bound metadata nor legacy mode
    # can switch halfway through the same relay ledger.
    context=PublicSearchContext(("b"*32,1,"r1"),"kw-search-"+"a"*44,"合成",lambda:True,lambda q:False)
    legacy=PublicSearchRelay("offline-fixture-upstream",lambda _:context,deadline=time.monotonic()+60,
        fixture=LocalSearchTLS(49152,ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)))
    legacy._turn(legacy._context_for(context.token))
    context=replace(context,scope=("b"*32,3,"r3"),token="kw-search-"+"c"*44)
    refused(lambda:legacy._turn(legacy._context_for(context.token)))
    context=replace(context,bound_ordinal=3,root_first_ordinal=1)
    refused(lambda:legacy._turn(legacy._context_for(context.token)))
    assert legacy.report()["messages_attempted"]==0
    # This exercises real software, not hardware or an actual provider.
    print(json.dumps({"late_old_before_new_current_survives":True,"raw_extra_ordinal_refused":True,
        "malformed_reused_binding_refused":3,"legacy_gap_and_mode_switch_refused":True,
        "bound":3,"messages_attempted":0,"search_attempted":0},sort_keys=True))
