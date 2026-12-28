"""Strictly private native Wayland acceptance diagnostics, never an authority."""
from .native_frame_factory import exact,uint,hex64,pair,CLOCK,parse_portal_diagnostic
FIELDS={"v","status","reason","source","reviewed_source_target","producer_binding",
        "installed_artifact_reviewed","continuous_producer_binding_proved","strict_readback_accepted",
        "pre","ack","post","checks"}
OBS={"frame_seq","display","capture_epoch","layout_revision","scope_kind","scope_ref","clock_ref",
     "source_size","frame_size","buffer_seq","buffer_observed_ns","diagnostic"}
CHECKS=("same_source_epoch","same_clock","review_target_preconditions","pre_header_valid",
        "post_header_valid","distinct_producer_buffer","pre_observed_before_ack","post_pts_at_or_after_ack",
        "candidate_ordering_consistent")
REASONS={"initial","source-changed","source-unavailable","ack-refused","ack-missing-pre",
         "ack-clock-unavailable","ack-pending","post-observed"}
def _clock(v):return type(v) is str and CLOCK.fullmatch(v) is not None
def _u32(v):return uint(v,1,(1<<32)-1)
def _u64(v):return uint(v,1,(1<<64)-1)
def _obs(v):
    if v is None:return None
    if (not exact(v,OBS) or not _u32(v["frame_seq"]) or not _u32(v["display"])
        or not _u64(v["capture_epoch"]) or not _u64(v["layout_revision"])
        or v["scope_kind"] not in ("screen","private") or not hex64(v["scope_ref"])
        or v["clock_ref"] is not None and not _clock(v["clock_ref"])
        or not pair(v["source_size"]) or not pair(v["frame_size"])
        or v["buffer_seq"] is not None and not _u64(v["buffer_seq"])
        or v["buffer_observed_ns"] is not None and not uint(v["buffer_observed_ns"],1)):
        raise ValueError("invalid local Portal observation")
    d=v["diagnostic"]
    return (v,None if d is None else parse_portal_diagnostic(d))
def _ack(v):
    if v is None:return None
    if (not exact(v,{"command_sha256","frame_seq","ok","clock"}) or not hex64(v["command_sha256"])
        or v["frame_seq"] is not None and not _u32(v["frame_seq"])
        or type(v["ok"]) is not bool):
        raise ValueError("invalid local Portal action ACK")
    c=v["clock"]
    if c is not None and (not exact(c,{"clock_ref","mono_ns"}) or not _clock(c["clock_ref"])
                          or not uint(c["mono_ns"],1)):
        raise ValueError("invalid local Portal absolute ACK")
    return v
def _producer(q):
    return q[1].producer if q is not None and q[1] is not None else None
def _same_source(a,b):
    keys=("display","capture_epoch","layout_revision","scope_kind","scope_ref","clock_ref","source_size","frame_size")
    return all(a[0][k]==b[0][k] for k in keys) and _producer(a)==_producer(b)
def _review(q):
    if q is None:return False
    v,d=q;p=_producer(q)
    return bool(d is not None and p is not None and v["scope_kind"]=="screen" and d.memory_kind=="memfd"
        and not d.format_has_modifier and p.family=="gnome-shell" and p.secure_same_uid and
        p.time_namespace_match is True and p.node_serial is not None and p.node_serial>0
        and p.client_id is not None and p.artifact_sha256 is not None)
def _header(q):
    if q is None:return None
    v,d=q;h=d.header if d is not None else None;at=v["buffer_observed_ns"]
    return (h.pts_ns,h.producer_seq) if (h is not None and at is not None and 0<h.pts_ns<=at
        and h.flags==0 and h.producer_seq>0) else None
def _checks(pre,ack,post):
    c={k:False for k in CHECKS}
    c["review_target_preconditions"]=_review(pre) and (post is None or _review(post))
    a,b=_header(pre),_header(post)
    c["pre_header_valid"]=a is not None;c["post_header_valid"]=b is not None
    if pre is None or ack is None or post is None:return c
    c["same_source_epoch"]=_same_source(pre,post)
    x,y=pre[0],post[0];clock=ack["clock"]
    if clock is None or x["clock_ref"] is None or y["clock_ref"] is None:return c
    n=clock["mono_ns"]
    c["same_clock"]=clock["clock_ref"]==x["clock_ref"]==y["clock_ref"]
    c["pre_observed_before_ack"]=x["buffer_observed_ns"] is not None and x["buffer_observed_ns"]<=n
    unique=(x["buffer_seq"] is not None and y["buffer_seq"] is not None
            and y["buffer_seq"]>x["buffer_seq"] and y["frame_seq"]>x["frame_seq"])
    if a is not None and b is not None:
        c["distinct_producer_buffer"]=unique and b[0]>a[0] and b[1]>a[1]
        c["post_pts_at_or_after_ack"]=b[0]>=n and y["buffer_observed_ns"] is not None and y["buffer_observed_ns"]>=n
    c["candidate_ordering_consistent"]=(ack["ok"] and ack["frame_seq"]==x["frame_seq"]
        and all(c[k] for k in CHECKS if k!="candidate_ordering_consistent"))
    return c
def validate_portal_report(report):
    """Accept exact nonsecret metadata only from the actual private owner pipe.

    Even consistent time ordering has no execution or readback authority.
    """
    if (not exact(report,FIELDS) or type(report["v"]) is not int or report["v"]!=1
        or report["status"]!="diagnostic-only" or report["reason"] not in REASONS
        or report["source"]!="portal_cached" or report["reviewed_source_target"]!="gnome-mutter-48.0-monitor-memfd-no-modifier"
        or report["producer_binding"]!="initial-registry-snapshot"
        or any(report[k] is not False for k in ("installed_artifact_reviewed",
            "continuous_producer_binding_proved","strict_readback_accepted"))
        or not exact(report["checks"],CHECKS)
        or any(type(v) is not bool for v in report["checks"].values())):raise ValueError("invalid nonsecret Portal report")
    a,k,b=_obs(report["pre"]),_ack(report["ack"]),_obs(report["post"])
    if report["checks"]!=_checks(a,k,b):raise ValueError("inconsistent local Portal timestamps")
    reason=report["reason"]
    # Only the native diagnostic state machine's actual bounded shapes.
    if (reason=="source-unavailable" and any(v is not None for v in (a,k,b))
        or reason=="initial" and (a is None or k is not None or b is not None)
        or reason=="source-changed" and (a is None or (k is None)!=(b is None)
            or b is not None and report["checks"]["same_source_epoch"])
        or reason in ("ack-refused","ack-missing-pre","ack-clock-unavailable","ack-pending") and (k is None or b is not None)
        or reason=="post-observed" and (a is None or k is None or b is None)):
        raise ValueError("invalid local Portal report stage")
    return report
