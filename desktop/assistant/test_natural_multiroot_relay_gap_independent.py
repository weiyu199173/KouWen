"""Current multi-root receipt gap. Explicit fake local cap and no network.

The trusted synthetic seal_root call stands in for the already confirmed
local Stop; no user gesture, actual device, real provider or GUI is tested.
"""
import argparse
import json
import ssl
import time

from desktop.assistant import natural_dsh as cap
from desktop.assistant import public_search_wire as wire


def denied(fn, error):
    try:
        fn()
    except error:
        return True
    raise AssertionError("expected fail closed")


def scenario(skip_successor_first, expect_gap=False):
    fixture=wire.LocalSearchTLS(49152,ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
    access=cap.NaturalDshAccess("offline-fixture-upstream",deadline=time.monotonic()+60,
        fixture=fixture,search_allowed=True,max_turns=3,allow_new_roots=True)
    relay=access._relay
    relay.port=49151  # unused sentinel; no server/connection/actual wire
    a,b="a"*32,"b"*32
    old=access.bind("虚构前一根目标",(a,1),"1"*24,lambda: True)
    assert access.admit(old)
    first_ctx=relay._context_for(old.token)
    first_record=relay._turn(first_ctx)
    access.revoke((a,1));access.finish(old)
    # A sealed successor is an opaque trusted capability, not a number
    # supplied by the model or direct user endpoint.
    rejected_no_successor=denied(lambda:access.bind("虚构新根",(b,1),"2"*24,lambda:True),ValueError)
    proof=access.seal_root((a,1))
    assert proof is not None
    rejected_wrong_successor=denied(lambda:access.bind("虚构新根",(b,1),"2"*24,lambda:True,successor=object()),ValueError)
    second=access.bind("虚构新根",(b,1),"2"*24,lambda:True,successor=proof)
    assert access.admit(second)
    second_ctx=relay._context_for(second.token)
    if not skip_successor_first:
        assert relay._turn(second_ctx).scope==second.scope
    access.revoke((b,1));access.finish(second)
    revised=json.dumps({"原始目标（仅供理解，不再执行）":"虚构新根","当前有效目标":"虚构新根修订"},ensure_ascii=False)
    third=access.bind(revised,(b,2),"3"*24,lambda:True)
    assert access.admit(third)
    ctx=relay._context_for(third.token)
    assert ctx.current() is True
    observed_denial=False
    try:
        assert relay._turn(ctx).scope==third.scope
    except wire.PublicSearchUnavailable:
        observed_denial=True
    # The stale already-held local context is not a valid current request,
    # irrespective of whether an old row can still be internally inspected.
    denied(lambda:relay._reserve(first_ctx,first_record,wire.MODEL_PATH),wire.PublicSearchUnavailable)
    assert access.context(old.token) is access.context(second.token) is None
    report=access.report()
    assert report["bound_turns"]==3 and report["messages_attempted"]==report["search_attempted"]==0
    access.revoke((b,2));access.finish(third)
    denied(lambda:access.bind(revised,(b,3),"4"*24,lambda:True),ValueError)
    out=dict(skip_successor_first=skip_successor_first,valid_rev2_context=True,rev2_denied=observed_denial,
        relay_registered=len(relay._turns),cap_bound=3,messages_attempted=0,search_attempted=0,
        no_successor_denied=rejected_no_successor,wrong_successor_denied=rejected_wrong_successor,
        stale_context_reserve_denied=True,fourth_denied=True)
    print(json.dumps(out,sort_keys=True),flush=True)
    assert observed_denial==(skip_successor_first and expect_gap),out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--observe-known-gap",action="store_true")
    args=p.parse_args()
    scenario(False,args.observe_known_gap)
    scenario(True,args.observe_known_gap)
