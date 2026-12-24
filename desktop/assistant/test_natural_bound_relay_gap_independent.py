"""Actual local cap/relay registration with no socket or SDK.

Run from exact target source root with PYTHONPATH=. python3 -B this_file.py.
--observe-known-gap permits only the historically observed middle-gap denial.
Default is the desired regression: all three legally bound cases can progress.
"""
import argparse
import json
import ssl
import time

from desktop.assistant import natural_dsh as cap
from desktop.assistant import public_search_wire as wire


def scenario(which, expect_gap=False):
    # Sentinel ports satisfy the original local fixture registration API;
    # there is no listening server, __enter__, request, network or model.
    tls = wire.LocalSearchTLS(49152, ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
    access = cap.NaturalDshAccess("offline-fixture-upstream", deadline=time.monotonic()+60,
                                  fixture=tls, search_allowed=True, max_turns=3)
    relay = access._relay
    relay.port = 49151
    root = "a"*32

    def bound(i):
        goal = "虚构原目标" if i == 1 else json.dumps({
            "原始目标（仅供理解，不再执行）":"虚构原目标",
            "当前有效目标":"虚构修订 "+str(i)
        },ensure_ascii=False)
        ticket=access.bind(goal,(root,i),str(i)*24,lambda: True)
        assert access.admit(ticket)
        return ticket

    t1=bound(1)
    if which!="first-bind-no-wire":
        assert relay._turn(relay._context_for(t1.token)).scope==t1.scope
    access.revoke((root,1));access.finish(t1)
    assert access.context(t1.token) is None

    t2=bound(2)
    if which!="middle-bind-no-wire":
        assert relay._turn(relay._context_for(t2.token)).scope==t2.scope
    access.revoke((root,2));access.finish(t2)
    assert access.context(t2.token) is None

    t3=bound(3)
    ctx=relay._context_for(t3.token)
    assert ctx.scope==t3.scope and ctx.current() is True
    denied=False
    try:
        assert relay._turn(ctx).scope==t3.scope
    except wire.PublicSearchUnavailable:
        denied=True
    records=len(relay._turns)
    report=access.report()
    assert report["bound_turns"]==3
    assert report["messages_attempted"]==report["search_attempted"]==0
    access.revoke((root,3));access.finish(t3)
    fourth_denied=False
    try:
        bound(4)
    except ValueError:
        fourth_denied=True
    assert fourth_denied and access.context(t3.token) is None
    expected_denial=expect_gap and which=="middle-bind-no-wire"
    output=dict(case=which,cap_bound=3,relay_registered=records,
                valid_rev3_context=True,rev3_denied=denied,fourth_denied=True,
                retired_tokens_rejected=True,messages_attempted=0,search_attempted=0)
    # Print only bounded synthetic case and aggregate outcomes on old failures.
    print(json.dumps(output,sort_keys=True),flush=True)
    assert denied==expected_denial, (which,denied,expected_denial)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--observe-known-gap",action="store_true")
    a=p.parse_args()
    for case in ("contiguous","middle-bind-no-wire","first-bind-no-wire"):
        scenario(case,expect_gap=a.observe_known_gap)


if __name__=="__main__":
    main()
