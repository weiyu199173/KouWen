"""One immutable request Binding and a distinct optional selected C execution.

Keep all request/frame/utterance/consent checks on the exact original
Binding. A v2 C TargetClaim can name a different Host task and revision,
but it cannot rewrite that request or manufacture a legacy claim.
"""
from .unified_route import Binding,ClaimedDecision
from .multi_target_route import TargetClaim,TargetProposal,ExecutionRef


def c_coordinates(claim):
    """Return (original Decision, exact request Binding, target identity)."""
    try:
        if type(claim) is ClaimedDecision:
            d=claim.decision
            if d.route=="C" and type(d.binding) is Binding and claim.dsh_session_ref is None:
                return d,d.binding,d.binding
        elif type(claim) is TargetClaim:
            p=claim.proposal;t=claim.target;b=claim.request_binding;x=claim.execution
            if (type(p) is TargetProposal and p.decision.binding is b and type(b) is Binding
                    and p.route=="C" and t is not None and t is p.envelope.target(p.alias)
                    and (p.route,p.relation) in t.allowed and type(x) is ExecutionRef
                    and x.dsh_session_ref is None):
                return p.decision,b,x
    except (AttributeError,ValueError,TypeError):pass
    return None


def exact_c_coordinates(result,claim):
    values=c_coordinates(claim)
    if values is None:return None
    d,b,x=values
    if d is not result.decision:return None
    p=getattr(result,"target_proposal",None)
    if type(claim) is TargetClaim:
        if p is not claim.proposal or p.envelope.request is not b:return None
    elif p is not None:
        # Temporary fresh C/new adapter is lossless only when the original
        # pre-bound candidate is already identical to the selected task.
        if (p.alias!="new" or p.decision is not d or p.envelope.request is not b
                or d.relation!="new"):return None
    return values
