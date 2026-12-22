"""Production pairing A/B with the fixed, published Mandarin pause fixture."""
from contextlib import contextmanager
from http.client import HTTPMessage
from io import BytesIO
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from threading import Event, Thread, current_thread
from types import SimpleNamespace
from unittest.mock import patch
import argparse
import json
import sys

from contextlib import ExitStack
from hashlib import sha1
from tempfile import TemporaryDirectory
import os
import stat

CHECKOUT = Path(__file__).absolute().parents[2]
REFERENCES = {
    "run_pause_qa.py": "14b9c88d18df1ca97fb3cbe50042ff78260ea834",
    "pet_fixture.cjs": "49161b5585280607e694c57dc9daea34674eba4f",
    "source-blobs.txt": "3c04c4e3d253677de4b3a378e698400fb1387587",
}
CANDIDATE = {
    "desktop/host.py": "8bd3cb88c3d2d0a15c3b7448bb6ee42ff08dad8f",
    "desktop/voice/controller.py": "5136d2732aabb4793e47529de851ebe9684e9f84",
}
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--mode",choices=("original","candidate","capture-only"),default="candidate")
parser.add_argument("--case",default="all")
parser.add_argument("--baseline-source",type=Path,required=True,help="exact e56d874 regular-file source export")
parser.add_argument("--reference-fixture",type=Path,required=True,help="exact 52f5407 published pause fixture export")
parser.add_argument("--candidate-root",type=Path,default=CHECKOUT,help="candidate checkout with the two expected blobs")
ARGS=parser.parse_args()
MODE=ARGS.mode

def checked_file(path, expected):
    path=path.absolute()
    if ".." in path.parts:
        raise ValueError("parent traversal is not allowed")
    flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_DIRECTORY
    with ExitStack() as stack:
        base=os.open(path.anchor,flags)
        stack.callback(os.close,base)
        for segment in path.parts[1:-1]:
            base=os.open(segment,flags,dir_fd=base)
            stack.callback(os.close,base)
        if not stat.S_ISREG(os.stat(path.name,dir_fd=base,follow_symlinks=False).st_mode):
            raise ValueError(f"expected ordinary input file: {path}")
        fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=base)
        with os.fdopen(fd,"rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise ValueError(f"expected ordinary input file: {path}")
            raw=f.read()
    if sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()!=expected:
        raise ValueError(f"wrong Git blob: {path}")
    return raw

def prepare(private):
    files={name:checked_file(ARGS.reference_fixture/name,h) for name,h in REFERENCES.items()}
    pins={}
    for line in files["source-blobs.txt"].decode().splitlines():
        h,p=line.split("  ",1)
        path=Path(p)
        if path.is_absolute() or ".." in path.parts or p in pins:
            raise ValueError("invalid pin path")
        pins[p]=h
    if len(pins)!=27 or not CANDIDATE.keys() <= pins.keys():
        raise ValueError("incorrect source pins")
    for name,pin in pins.items():
        raw=checked_file(ARGS.baseline_source/name,pin)
        if MODE!="original" and name in CANDIDATE:
            raw=checked_file(ARGS.candidate_root/name,CANDIDATE[name])
        out=private/"source"/name
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_bytes(raw)
    (private/"run_pause_qa.py").write_bytes(files["run_pause_qa.py"])
    target=b'voiceHint:$("voice-status").textContent,'
    original=files["pet_fixture.cjs"]
    if original.count(target)!=1:
        raise ValueError("missing fixture readout point")
    extended=target+b'micPressed:$("voice").getAttribute("aria-pressed"),micLabel:$("voice").getAttribute("aria-label"),'
    (private/"pet_fixture.cjs").write_bytes(original.replace(target,extended,1))

TEMP=TemporaryDirectory(prefix="voice-draft-pair-qa-")
HERE=Path(TEMP.name)
try:
    prepare(HERE)
except (OSError,ValueError) as exc:
    parser.exit(2,f"cannot prepare pinned sources: {exc}\n")
for variable in ("NODE_OPTIONS","NODE_PATH"):
    os.environ.pop(variable,None)
SOURCE=HERE/"source"
sys.path.insert(0,str(SOURCE))
spec=spec_from_file_location("fixed_pause_qa",HERE/"run_pause_qa.py")
fixture=module_from_spec(spec);spec.loader.exec_module(fixture)
fixture.SOURCE=SOURCE

from desktop.host import Handler, Host
from desktop.voice.controller import VoiceController, FOLLOW_SILENT_END, SILENT_END
from desktop.voice.test_controller import wait

READY="已生成听写草稿"
KEY=fixture.KEY
GOOD={"X-Xukong-Key":KEY}
POST={**GOOD,"Content-Type":"application/json"}
A=fixture.TEXT["A"]


def fresh(c):
    code,payload=c.http.request("GET","/api/state",GOOD,None)
    assert code==200
    return payload


def result(c,name,**kw):
    out=c.summary()
    assert out["automatic_sends"]==out["task_or_effects"]==0
    return dict(case=name,mode=MODE,**kw,**out)


def read_command(c,**payload):
    return c.http.request("POST","/api/command",POST,json.dumps(payload))


def stage_A(c):
    c.wake();c.sequence("A",fixture.CLAUSE_FRAMES,FOLLOW_SILENT_END)
    wait(lambda:c.host.voice.view()["stage"]=="wake" and c.host._voice_draft is not None)
    state=fresh(c)
    assert state["voiceDraft"]["text"]==A
    assert READY in state["voice"]["hint"]
    return state


def hold_B(c):
    c.wake()
    entered,release=Event(),Event()
    c.asr.holds["B"]=(entered,release)
    c.sequence("B",fixture.CLAUSE_FRAMES,FOLLOW_SILENT_END)
    assert entered.wait(2)
    return release


def finish_B(c,release):
    release.set()
    wait(lambda:c.host.voice.view()["stage"]=="wake")
    state=fresh(c)
    assert state["voiceDraft"]["text"]==fixture.TEXT["B"]
    assert READY in state["voice"]["hint"]
    return state


def variants(same_text=False):
    label="same_text_new_id" if same_text else "different_text_same_generation"
    with fixture.session(True) as c,patch.dict(fixture.TEXT,{"B":A} if same_text else {}):
        first=stage_A(c)
        release_decode=hold_B(c)
        c_read,c_go=Event(),Event()
        outcomes=[]
        owner=c.host.voice
        name="view" if MODE=="original" else "try_draft_view"
        reader=getattr(owner,name)

        def after_host_first_sample():
            if current_thread().name=="qa-snapshot-pair-held":
                c_read.set()
                assert c_go.wait(4)
            return reader()

        def capture_only_negative(self,v,draft,pub):
            # Deliberately incorrect comparator for QA: same mic generation
            # alone is insufficient. It never enters production.
            state,*_=v.try_draft_view()
            assert first["voice"]["captureRevision"]==state["captureRevision"]
            return {"voice":state,"voiceDraft":dict(draft) if draft is not None else None}

        from contextlib import nullcontext
        bad=patch.object(Host,"_snapshot_voice_pair",capture_only_negative) if MODE=="capture-only" else nullcontext()
        t=Thread(name="qa-snapshot-pair-held",target=lambda:outcomes.append(fresh(c)),daemon=True)
        with bad,patch.object(owner,name,side_effect=after_host_first_sample):
            try:
                t.start()
                assert c_read.wait(2)
                final=finish_B(c,release_decode)
            finally:
                c_go.set();release_decode.set()
                t.join(3)
        assert len(outcomes)==1,outcomes
        late=outcomes[0]
        # Same generation is deliberate; only the Host draft identity changed.
        assert first["voice"]["captureRevision"]==final["voice"]["captureRevision"]
        assert first["voiceDraft"]["id"]!=final["voiceDraft"]["id"]
        assert (first["voiceDraft"]["text"]==final["voiceDraft"]["text"]) is same_text
        if MODE=="candidate":
            assert "voice" not in late and "voiceDraft" not in late,late
        else:
            assert late["voiceDraft"]==first["voiceDraft"] and late["voice"]==final["voice"]
        # A delayed manual request cannot consume the current, differently identified draft.
        denied,_=read_command(c,kind="take_voice_draft",draftId=first["voiceDraft"]["id"])
        assert denied==409 and fresh(c)["voiceDraft"]==final["voiceDraft"]
        new=fixture.Pet(c.http)
        try:
            current=new.call("poll")
            assert current["draftVisible"] and READY in current["voiceHint"] and current["value"]=="",current
            new.call("click",id="use-voice-draft")
            consumed=fresh(c)
            assert consumed["voiceDraft"] is None and consumed["voice"]["active"]
            assert (READY in consumed["voice"]["hint"]) is (MODE=="original")
        finally:
            new.close()
        return result(c,label,same_capture_revision=True,different_ids=True,
            pair_withheld="voice" not in late,old_ack_status=denied,refreshed_sees_current_pair=True,
            consuming_draft_hides_stale_success_hint=READY not in consumed["voice"]["hint"])


def before_accept():
    with fixture.session(True) as c:
        c.wake()
        before,release=Event(),Event()
        captured=[]
        owner=c.host.voice
        original=owner._deliver_passive

        def sink(text,permit):
            captured.append(permit.publication)
            before.set()
            assert release.wait(4)
            return original(text,permit)
        with patch.object(owner,"_deliver_passive",side_effect=sink):
            try:
                c.sequence("A",fixture.CLAUSE_FRAMES,FOLLOW_SILENT_END)
                assert before.wait(2)
                assert c.host._voice_draft is None and c.host._voice_draft_publication is None
                out=[]
                t=Thread(target=lambda:out.append(fresh(c)),daemon=True);t.start();t.join(.4)
                assert not t.is_alive() and len(out)==1,"snapshot must not wait on Voice"
                assert "voice" not in out[0] and "voiceDraft" not in out[0]
            finally:
                release.set()
            wait(lambda:owner.view()["stage"]=="wake")
        state=fresh(c)
        assert READY in state["voice"]["hint"] and state["voiceDraft"]["text"]==A
        private=owner.try_draft_view()
        assert c.host._voice_draft_publication is captured[0] is private[3]
        assert c.host._voice_draft_publication.owner is private[1]
        assert set(state["voiceDraft"])=={"id","text"} and "publication" not in json.dumps(state)
        # Same text installed without the accepted publication must not borrow Voice's success.
        assert c.host._store_voice_draft(A)
        changed=fresh(c)
        assert changed["voiceDraft"]["text"]==A and changed["voiceDraft"]["id"]!=state["voiceDraft"]["id"]
        assert READY not in changed["voice"]["hint"] and changed["voice"]["active"]
        return result(c,"prior_to_host_accept",pre_accept_contended_read_returned_without_voice_pair=True,
                accepted_binding_private=True,unbound_same_text_did_not_borrow_success=True)


def rejected_sink():
    with fixture.session(True) as c:
        c.wake()
        owner=c.host.voice
        # An injected affirmative sink that never calls the original permit
        # is negative: should not bind or announce an accepted edit.
        with patch.object(owner,"_deliver_passive",return_value=True) as sink:
            c.sequence("A",fixture.CLAUSE_FRAMES,FOLLOW_SILENT_END)
            wait(lambda:owner.view()["stage"]=="wake")
            sink.assert_called_once()
        removed=fresh(c)
        assert removed["voiceDraft"] is None and READY not in removed["voice"]["hint"]
        assert owner.try_draft_view()[3] is None
        return result(c,"sink_did_not_consume",unconsumed_permit_no_success=True)


def decoder_pending():
    with fixture.session(True) as c:
        first=stage_A(c)
        release=hold_B(c)
        try:
            out=[]
            t=Thread(target=lambda:out.append(fresh(c)),daemon=True);t.start();t.join(.4)
            assert not t.is_alive(), "snapshot waited on ASR"
            mid=out[0]
            assert mid["voiceDraft"]==first["voiceDraft"]
            assert mid["voice"]["stage"]=="decoding" and READY not in mid["voice"]["hint"]
        finally:
            b=finish_B(c,release)
        assert b["voiceDraft"]!=first["voiceDraft"]
        return result(c,"decoder_pending",returned_during_model_fixture_hold=True)


def recheck_lock_busy():
    with fixture.session(True) as c:
        first=stage_A(c)
        owner=c.host.voice
        observed=Event(); cap_lock=Event(); let_go=Event(); out=[]
        view=owner.try_draft_view
        def delayed_after_first_read():
            sample=view()
            observed.set()
            assert cap_lock.wait(2)
            return sample
        def acquire_after_first():
            assert observed.wait(2)
            with c.host.lock:
                cap_lock.set()
                assert let_go.wait(3)
        holder=Thread(target=acquire_after_first,daemon=True)
        requester=Thread(target=lambda:out.append(fresh(c)),daemon=True)
        with patch.object(owner,"try_draft_view",side_effect=delayed_after_first_read):
            holder.start();requester.start()
            try:
                requester.join(.8)
                assert not requester.is_alive(), "second Host lock acquisition blocked"
                assert len(out)==1 and "voice" not in out[0] and "voiceDraft" not in out[0],out
            finally:
                let_go.set();holder.join(2);requester.join(2)
        assert fresh(c)["voiceDraft"]==first["voiceDraft"]
        return result(c,"host_recheck_lock_busy",returned_untorn_partial_under_host_lock=True)


def replaced_controller():
    with fixture.session(True) as c:
        first=stage_A(c)
        owner=c.host.voice
        observed,c_go=Event(),Event()
        reader=owner.try_draft_view
        out=[]
        def blocked_old():
            if current_thread().name=="qa-retired-view":
                observed.set()
                assert c_go.wait(4)
            return reader()

        with patch.object(owner,"try_draft_view",side_effect=blocked_old):
            t=Thread(name="qa-retired-view",target=lambda:out.append(fresh(c)),daemon=True)
            try:
                t.start()
                assert observed.wait(2)
                worker=owner.mute()
                if worker: worker.join(2)
                assert not worker or not worker.is_alive()
                # Same Host, new controller (configuration itself never enables a mic).
                c.host.configure_voice("fixture",partials=True)
                assert c.host.voice is not owner
                assert c.host._voice_draft["id"]==first["voiceDraft"]["id"] # old retained internally
                new=fresh(c)
                assert new["voice"]["stage"]=="off" and new["voiceDraft"] is None
                assert READY not in new["voice"]["hint"]
            finally:
                c_go.set();t.join(3)
        assert len(out)==1 and "voice" not in out[0] and "voiceDraft" not in out[0]
        return result(c,"controller_changed",stable_new_controller_will_not_project_old_draft=True,
                      same_host_inflight_old_sample_unpublished=True)


def hardware_close_does_not_wait():
    with fixture.session(True) as c:
        first=stage_A(c)
        entered,release=Event(),Event()
        system_close=c.driver.close
        def device_release(*args,**kw):
            entered.set()
            assert release.wait(4)
            return system_close(*args,**kw)
        with patch.object(c.driver,"close",side_effect=device_release):
            try:
                # Real stock UI defers authority to the same current mic generation.
                ui_before=c.ui.call("poll")
                assert ui_before["micPressed"]=="true" and ui_before["micLabel"]=="语音静音",ui_before
                stopped=c.ui.call("click",id="voice")
                assert stopped["cmd"][0]["kind"]=="voice_capture" and stopped["cmd"][0]["enabled"] is False,stopped
                assert entered.wait(2)
                out=[]
                t=Thread(target=lambda:out.append(fresh(c)),daemon=True);t.start();t.join(.4)
                assert not t.is_alive(), "GET waited for device close"
                state=out[0]
                assert state["voice"]["stage"]=="releasing" and state["voiceDraft"] is None
                assert READY not in state["voice"]["hint"]
                ui=c.ui.call("poll")
                assert "正在等待麦克风关闭" in ui["voiceHint"] and not ui["draftVisible"],ui
            finally:
                release.set()
            wait(lambda:c.host.voice.view()["stage"]=="off")
        off=fresh(c)
        assert off["voice"]["stage"]=="off" and off["voice"]["active"] is False and off["voiceDraft"] is None
        assert off["voice"]["captureRevision"]!=first["voice"]["captureRevision"]
        code,_=read_command(c,kind="voice_capture",enabled=True,captureRevision=first["voice"]["captureRevision"])
        assert code==409
        return result(c,"bounded_device_close",off_only_after_release_receipt=True,
                       real_mute_command=True,stale_generation_reopen_http=code)


def retained_draft_when_existing_view_contended():
    with fixture.session(True) as c:
        first=stage_A(c)
        prior=c.ui.call("poll")
        assert READY in prior["voiceHint"] and prior["draftVisible"],prior
        owner=c.host.voice
        entered,release=Event(),Event()
        def hold_lock():
            with owner._lock:
                entered.set()
                assert release.wait(4)
        thread=Thread(target=hold_lock,daemon=True);thread.start()
        try:
            assert entered.wait(2)
            state=fresh(c)
            assert "voice" not in state and "voiceDraft" not in state
            ui=c.ui.call("poll")
            assert READY in ui["voiceHint"] and ui["draftVisible"]
            assert ui["micPressed"]=="true" and ui["micLabel"]=="语音静音",ui
        finally:
            release.set();thread.join(3)
        assert fresh(c)["voiceDraft"]==first["voiceDraft"]
        return result(c,"contended_browser_poll",prior_coherent_ui_unchanged=True,mute_stays_available=True)


def arm_driver_clock_busy():
    with fixture.session(True) as c:
        owner=c.host.voice
        before=Event(); release=Event()
        device=type(c.driver)
        clock=device.time
        def gated_clock(port):
            if current_thread().name=="xukong-local-voice":
                before.set()
                assert release.wait(4)
            return clock.fget(port)
        with patch.object(device,"time",property(gated_clock,clock.fset)):
            try:
                c.sequence("W",fixture.WAKE_FRAMES,SILENT_END)
                assert before.wait(2)
                out=[]
                t=Thread(target=lambda:out.append(fresh(c)),daemon=True);t.start();t.join(.4)
                assert not t.is_alive(),"GET waited for driver stream clock"
                assert len(out)==1 and "voice" not in out[0] and "voiceDraft" not in out[0]
            finally:
                release.set()
            wait(lambda:owner.view()["stage"]=="instruction")
        assert fresh(c)["voice"]["stage"]=="instruction"
        return result(c,"driver_clock_during_followup_arm",held_actual_stream_clock=True,voice_pair_withheld=True)


def stale_visible_draft_rejected():
    with fixture.session(True) as c:
        a=stage_A(c)
        first=c.ui.call("poll")
        assert first["draftVisible"] and A in first["draftText"]
        release=hold_B(c)
        b=finish_B(c,release)
        assert b["voiceDraft"]["id"]!=a["voiceDraft"]["id"]
        owner=c.host.voice
        entered,release=Event(),Event()
        def hold_voice_lock():
            with owner._lock:
                entered.set()
                assert release.wait(5)
        holder=Thread(target=hold_voice_lock,daemon=True)
        holder.start()
        try:
            assert entered.wait(2)
            for _ in range(3):
                old=c.ui.call("poll")
                assert old["draftVisible"] and A in old["draftText"] and READY in old["voiceHint"],old
            statuses=[]
            original_request=c.http.request
            def record_rejection(method,path,headers,body):
                answer=original_request(method,path,headers,body)
                if method=="POST" and json.loads(body).get("kind")=="take_voice_draft":
                    statuses.append(answer[0])
                return answer
            with patch.object(c.http,"request",side_effect=record_rejection):
                attempted=c.ui.call("click",id="use-voice-draft")
            assert statuses==[409],statuses
            assert attempted["cmd"]==[dict(kind="take_voice_draft",draftId=a["voiceDraft"]["id"])],attempted
            assert attempted["value"]=="" and c.host._voice_draft==b["voiceDraft"]
        finally:
            release.set();holder.join(3)
        newest=c.ui.call("poll")
        assert newest["draftVisible"] and fixture.TEXT["B"] in newest["draftText"] and newest["value"]==""
        return result(c,"old_draft_kept_during_repeated_omissions",old_ui_retained_across_three_polls=True,
                       stale_card_remained_clickable=True,actual_wrong_id_rejected_without_fill=True,old_visible_card_http=409,
                       next_complete_poll_replaced_the_card=True)


class InformationalHTTP(fixture.HTTP):
    """Allow the existing unread-state button's informational POST, still real Handler."""
    def __init__(self,host):
        super().__init__(host)
        self.informational=[]
    def request(self,method,path,headers,body):
        if method!="POST" or json.loads(body).get("kind")!="voice":
            return super().request(method,path,headers,body)
        assert path=="/api/command" and json.loads(body)=={"kind":"voice"}
        request=object.__new__(Handler)
        request.path=path
        request.server=SimpleNamespace(core=self._host,token=KEY,origin=fixture.ORIGIN)
        request.headers=HTTPMessage()
        request.headers["Host"]=fixture.ORIGIN.split("://")[1]
        for k,v in headers.items(): request.headers[k]=v
        request.headers["Origin"]=fixture.ORIGIN
        raw=body.encode();request.headers["Content-Length"]=str(len(raw))
        request.rfile=BytesIO(raw);request.connection=SimpleNamespace(settimeout=lambda _:None)
        responses=[]
        request.reply=lambda status, value,*_: responses.append((status,value))
        request.do_POST()
        assert len(responses)==1
        self.informational.append(responses[0][0])
        return responses[0]


def cold():
    c=fixture.Session(True)
    ip=InformationalHTTP(c.host);c.http=ip
    none=fresh(c)
    assert none["voice"]["available"] is False and none["voiceDraft"] is None
    not_configured=fixture.Pet(ip)
    try:
        ui=not_configured.call("poll")
        sent=not_configured.call("click",id="voice")
        assert sent["cmd"]==[{"kind":"voice"}],sent
        assert ip.informational==[200] and c.host.voice is None
    finally:
        not_configured.close()
    statuses=list(ip.informational)
    # A fresh configured process, not the previous unconfigured process
    # retaining its legitimate historical "unconfigured" task detail.
    c=fixture.Session(True)
    ip=InformationalHTTP(c.host);c.http=ip
    with patch.object(fixture.local_asr,"LocalASR",return_value=c.asr):
        c.host.configure_voice("fixture",partials=True)
    off=fresh(c)
    assert off["voice"]["available"] is True and off["voice"]["stage"]=="off"
    assert off["voice"]["captureRevision"]==0 and off["voiceDraft"] is None
    if MODE=="candidate":
        owner=c.host.voice
        entered,release=Event(),Event()
        def lock_view():
            with owner._lock:
                entered.set()
                assert release.wait(5)
        t=Thread(target=lock_view,daemon=True)
        t.start()
        page=None
        try:
            assert entered.wait(2)
            omitted=fresh(c)
            assert "voice" not in omitted and "voiceDraft" not in omitted
            page=fixture.Pet(ip) # has never received any configured voice state
            out=page.call("poll")
            assert not out["draftVisible"] and out["micLabel"]=="语音" and not out["voiceHint"],out
            sent=page.call("click",id="voice")
            assert sent["cmd"]==[{"kind":"voice"}] and ip.informational==[409],sent
        finally:
            release.set();t.join(3)
            if page: page.close()
        assert fresh(c)["voice"]==off["voice"]
    assert not c.driver.did and not c.http.posts and c.host.task is None
    return result(c,"cold_start",unconfigured_unchanged=True,configured_off_unchanged=True,
        no_view_never_issued_capture_request=True,informational_voice_status_codes=statuses+ip.informational)


def main():
    test={"race":variants,"same":lambda:variants(True)}
    if MODE!="capture-only":
        test["cold"]=cold
    if MODE=="candidate":
        test.update(accept=before_accept,unconsumed=rejected_sink,busy_asr=decoder_pending,
                    busy_recheck=recheck_lock_busy,replaced=replaced_controller,
                    close=hardware_close_does_not_wait,busy_ui=retained_draft_when_existing_view_contended,
                    refresh_mute=fixture.refresh_and_mute, real_driver_wait=arm_driver_clock_busy,
                    stale_visible=stale_visible_draft_rejected)
    if ARGS.case != "all" and ARGS.case not in test:
        parser.error("unsupported case for this mode")
    for key,fn in test.items():
        if ARGS.case in {"all",key}:
            print(json.dumps(fn(),ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
