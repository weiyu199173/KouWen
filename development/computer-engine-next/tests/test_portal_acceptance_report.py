import asyncio,copy,json,unittest
from computer_engine.runtime.native_control import NativePipeOwner
from computer_engine.runtime.native_frame_factory import parse_portal_diagnostic
from computer_engine.runtime.portal_report import validate_portal_report
CLOCK="linux-monotonic:"+"a"*64
def obs(seq,buffer,pts,at):
    return {"frame_seq":seq,"display":1,"capture_epoch":2,"layout_revision":1,"scope_kind":"screen",
        "scope_ref":"b"*64,"clock_ref":CLOCK,"source_size":[1920,1080],"frame_size":[960,540],
        "buffer_seq":buffer,"buffer_observed_ns":at,"diagnostic":{"header":{"pts_ns":pts,"producer_seq":buffer,
            "flags":0,"offset":0,"dts_offset":0},"memory_kind":"memfd","format_has_modifier":False,
            "producer":{"node_id":4,"node_serial":19,"client_id":7,"secure_same_uid":True,"family":"gnome-shell",
                        "time_namespace_match":True,"artifact_sha256":"2a"*32}}}
def report():
    c={k:True for k in ("same_source_epoch","same_clock","review_target_preconditions","pre_header_valid",
        "post_header_valid","distinct_producer_buffer","pre_observed_before_ack","post_pts_at_or_after_ack","candidate_ordering_consistent")}
    return {"v":1,"status":"diagnostic-only","reason":"post-observed","source":"portal_cached",
        "reviewed_source_target":"gnome-mutter-48.0-monitor-memfd-no-modifier","producer_binding":"initial-registry-snapshot",
        "installed_artifact_reviewed":False,"continuous_producer_binding_proved":False,"strict_readback_accepted":False,
        "pre":obs(1,1,100,120),"ack":{"command_sha256":"c"*64,"frame_seq":1,"ok":True,
            "clock":{"clock_ref":CLOCK,"mono_ns":150}},"post":obs(2,2,160,175),"checks":c}
class Writer:
    def __init__(self):self.sent=[];self.closed=False
    def write(self,x):self.sent.append(x)
    async def drain(self):pass
    def close(self):self.closed=True
    async def wait_closed(self):pass
class Probe(unittest.TestCase):
    def test_report_timing_match_is_diagnostic_not_readback(self):
        x=report();self.assertIs(validate_portal_report(x),x)
        self.assertTrue(x["checks"]["candidate_ordering_consistent"])
        self.assertFalse(x["strict_readback_accepted"])
        for f in ("installed_artifact_reviewed","continuous_producer_binding_proved","strict_readback_accepted"):
            y=copy.deepcopy(x);y[f]=True
            with self.assertRaises(ValueError):validate_portal_report(y)
    def test_no_copied_old_pts_or_forged_clock_or_image(self):
        x=report()
        for f in (lambda y:y["post"]["diagnostic"]["header"].update(pts_ns=149),
                  lambda y:y["post"].update(buffer_seq=1),
                  lambda y:y["post"].update(clock_ref="linux-monotonic:"+"9"*64),
                  lambda y:y["pre"]["diagnostic"]["producer"].update(artifact_sha256=None),
                  lambda y:y["post"].update(jpeg="never"),
                  lambda y:y.update(raw_input="private")):
            y=copy.deepcopy(x);f(y)
            with self.assertRaises(ValueError):validate_portal_report(y)
    def test_old_producer_diagnostic_no_fingerprint_still_diagnostic(self):
        x=obs(1,1,100,120)["diagnostic"];del x["producer"]["artifact_sha256"]
        self.assertIsNone(parse_portal_diagnostic(x).producer.artifact_sha256)
class Pipe(unittest.IsolatedAsyncioTestCase):
    async def test_private_latest_only_no_forward_or_new_command_and_stop_clears(self):
        r=asyncio.StreamReader();w=Writer();events=[];p=NativePipeOwner(r,w,on_event=events.append)
        await p.start(brain_url="ws://127.0.0.1:8765/v1/session",mode="dry-run")
        r.feed_data(b'{"type":"ready","session":"local-fixture"}\n');await p.poll()
        r.feed_data((json.dumps({"type":"portal_diagnostic","data":report()})+"\n").encode());self.assertIsNone(await p.poll())
        self.assertEqual(p.portal_diagnostic["ack"]["clock"]["mono_ns"],150)
        self.assertEqual([e["type"] for e in events],["ready"])
        p.portal_diagnostic["strict_readback_accepted"]=True
        self.assertFalse(p.portal_diagnostic["strict_readback_accepted"])
        self.assertEqual(len(w.sent),1) # only original owner open
        await p.begin_stop();self.assertIsNone(p.portal_diagnostic)
        r.feed_data((json.dumps({"type":"portal_diagnostic","data":report()})+"\n").encode());self.assertIsNone(await p.poll())
        self.assertIsNone(p.portal_diagnostic)
    async def test_unexpected_field_report_retires_private_pipe(self):
        r=asyncio.StreamReader();w=Writer();p=NativePipeOwner(r,w)
        await p.start(brain_url="ws://127.0.0.1:8765/v1/session",mode="dry-run")
        r.feed_data(b'{"type":"ready","session":"local-fixture"}\n');await p.poll()
        x=report();x["secret"]="not permitted"
        r.feed_data((json.dumps({"type":"portal_diagnostic","data":x})+"\n").encode())
        with self.assertRaises(ValueError):await p.poll()
        self.assertTrue(p.closed);self.assertIsNone(p.portal_diagnostic)
