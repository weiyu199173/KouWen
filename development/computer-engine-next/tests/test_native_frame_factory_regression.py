"""Software original native frame geometry->actual FrameRing/Factory tests.
The cloud may have no time namespace; the fixture deliberately injects a
known equal synthetic clock_ref to test validation, not product availability.
"""
import asyncio,hashlib,json,time,unittest
from io import BytesIO
from unittest.mock import patch
from PIL import Image
from freefall.config import Config
from freefall.server.session import HEADER
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.native_frame_factory import CAPABILITY,native_factory,local_clock_ref
from computer_engine.runtime.unified_route import Binding,Authority

CLOCK="linux-monotonic:"+"a"*64
class WS:
 async def send(self,_):pass
def jpeg(color,w=960,h=540):
 b=BytesIO();Image.new("RGB",(w,h),color).save(b,format="JPEG");return b.getvalue()
class NativeFrameTests(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
    self.s=ComputerSession(Config(provider="fake",decider="fake",stt="fake",log_sessions=False),WS())
    s=self.s;s.owner=True;s.platform="linux";s.mode="drive";s.modes={"drive"};s.consent=True
    s.capture_mode="screen";s.display=1;s.capabilities={CAPABILITY}
    self.addAsyncCleanup(s.close);self.patch=patch("computer_engine.runtime.native_frame_factory.local_clock_ref",return_value=CLOCK);self.patch.start()
    self.addCleanup(self.patch.stop)
 async def frame(self,seq,color="blue",*,source=(1920,1080),layout=1,epoch=1,scope="b"*64,
                 clock=CLOCK,kind="x11_sync",mono=None,missing=False,session=None,portal_diagnostic=None,
                 target_signature=None,bad_target_source=False,size=(960,540),region=(0.,0.,1920.,1080.)):
    s=self.s;data=jpeg(color,*size);relative=seq+0.25
    await s.receive(HEADER.pack(1,relative+.01,seq)+data)
    f=s.ring.newest()
    g={"v":1,"native_session":s.id,"seq":seq,"display":1,"scope_kind":"screen","scope_ref":scope,"source_ref":"c"*64,
       "source_kind":kind,"clock_ref":clock,"capture_epoch":epoch,"layout_revision":layout,
       "source_size":list(source),"frame_size":[f.width,f.height],"region":list(region),
       "width_cap":1280,"captured_mono_ns":(time.monotonic_ns()-1000 if mono is None else mono) if kind=="x11_sync" else None,
       "buffer_observed_ns":11 if kind=="portal_cached" else None,"buffer_seq":3 if kind=="portal_cached" else None,
       "native_captured":relative}
    d={"seq":seq,"width":f.width,"height":f.height,"display":1,"scale":f.width/region[2],"captured":relative}
    if portal_diagnostic is not None:g["portal_diagnostic"]=portal_diagnostic
    if target_signature is not None:
        g["target_signature"]=target_signature
        if not bad_target_source:g["source_ref"]=hashlib.sha256(f"{s.id}:1:x11_sync:{target_signature}".encode()).hexdigest()
    if not missing:d["kouwen_geometry"]=g
    e={"type":"media.frame.meta","id":"native-event","session":session or s.id,"ts":relative+.02,"data":d}
    await s.receive(json.dumps(e));return f,g
 def bind(self,clock=CLOCK):return self.s.bind_native_frame_factory(9,clock)
 def lease(self,factory):
    i=factory.latest
    b=Binding("profile","task",1,"utt",0,1,1,9,"req","deepseek:deepseek-flash",
              time.monotonic_ns()+2_000_000_000,"open bookmarks",frame_identity=i)
    a=Authority(b,model_allowed=True,image_allowed=True,computer_allowed=True,input_allowed=True,accepted_relation="new")
    return b,factory.lease(b,lambda:a,max_age_ns=2_000_000_000)
 async def test_preexisting_actual_frame_binds_host_generation_and_exact_jpeg(self):
    f,g=await self.frame(1);factory=self.bind()
    self.assertIsNotNone(factory);i=factory.latest
    self.assertEqual(i.owner_generation,9);self.assertEqual(i.frame_seq,f.seq)
    self.assertEqual(i.captured_ns,g["captured_mono_ns"]) # not local receipt time
    self.assertEqual((i.mapping.source_width,i.mapping.source_height),(1920,1080))
    self.assertEqual((i.mapping.frame_width,i.mapping.frame_height),(960,540))
    self.assertEqual(i.mapping.layout_revision,1)
    self.assertIs(factory.latest_frame,f);self.assertIs(factory.identity_for(f,self.s),i)
    self.assertEqual(i.content_sha256,hashlib.sha256(f.jpeg).hexdigest())
    b,lease=self.lease(factory);self.assertIs(lease.take(),f.jpeg);self.assertIs(lease.original_for_owner(),f)
    next_,_=await self.frame(2)
    self.assertEqual(factory.latest.frame_seq,next_.seq)
    self.assertIs(lease.original_for_owner(),f) # exact original unchanged heartbeat, no extra grab
    self.assertTrue(factory.bound_frame_current(b,f))
    await self.frame(3,"red")
    self.assertIsNone(lease.original_for_owner())
    await self.frame(4,"blue")
    self.assertIsNone(lease.original_for_owner()) # never revive through intervening changed pixels
 async def test_precise_owner_frame_mapping_and_native_coordinate_packet(self):
    from freefall.commands import NORM1000
    from computer_engine.runtime.chained_trial import parse_c3_line
    import math
    f,_=await self.frame(1,source=(1440,900),size=(1280,800),region=(0.,0.,1440.,900.))
    factory=self.bind();self.assertIsNotNone(factory.latest)
    mapping=factory.latest.mapping
    # Exact original parser -> canonical pixel command -> existing native
    # global centre formula/floor, never scaling the normalized grid twice.
    for grid,px,point in (((0,0),(0,0),(0,0)),((500,500),(640,400),(720,450)),
                          ((250,750),(320,600),(360,675)),((999,999),(1278,799),(1438,899)),((1000,1000),(1279,799),(1439,899))):
        cmd=parse_c3_line(f"click {grid[0]} {grid[1]} left",f,NORM1000)
        self.assertIsNotNone(cmd);self.assertEqual((cmd.args["x"],cmd.args["y"]),px)
        self.assertEqual(cmd.raw,f"click {px[0]} {px[1]} left")
        self.assertEqual(tuple(map(math.floor,mapping.to_region(*px))),point)
    # A differently-sized JPEG cannot be relabelled with a guessed scale.
    with self.assertRaises(ValueError):await self.frame(2,source=(1440,900),size=(1279,800),region=(0.,0.,1440.,900.))
 async def test_precise_odd_frame_origin_and_aspect_rounding(self):
    from freefall.commands import NORM1000
    from computer_engine.runtime.chained_trial import parse_c3_line
    import math
    f,_=await self.frame(1,source=(1441,901),size=(1280,800),region=(173.,29.,1441.,901.))
    factory=self.bind();mapping=factory.latest.mapping
    cmd=parse_c3_line("move 500 500",f,NORM1000)
    self.assertEqual(cmd.raw,"move 640 400")
    self.assertEqual(tuple(map(math.floor,mapping.to_region(640,400))),(894,480))
    with self.assertRaises(ValueError):mapping.to_region(1280,800)
 async def test_actual_source_layout_revision_and_scope_retirement(self):
    await self.frame(1);factory=self.bind();b,lease=self.lease(factory);lease.take()
    old_mailbox=factory.mailbox
    f,_=await self.frame(2,source=(2880,1620),layout=2)
    self.assertEqual(factory.latest.mapping.source_width,2880)
    self.assertIsNone(lease.original_for_owner())
    await self.frame(3,source=(2880,1620),layout=3,scope="d"*64,epoch=2)
    self.assertIsNone(factory.latest);self.assertIsNone(self.bind()) # same owner cannot revive changed scope
 async def test_missing_metadata_invalidates_old_lease_and_next_actual_frame_recovers(self):
    await self.frame(1);factory=self.bind();_,lease=self.lease(factory);lease.take()
    old_mailbox=factory.mailbox
    await self.frame(2,missing=True);self.assertIsNone(factory.latest);self.assertIsNone(lease.original_for_owner())
    await self.frame(3);self.assertIsNot(factory.mailbox,old_mailbox);self.assertIsNotNone(factory.latest)
    self.assertIsNone(lease.original_for_owner())
 async def test_clock_mismatch_future_and_portal_source_never_invent_capture(self):
    await self.frame(1,clock="linux-monotonic:"+"f"*64)
    factory=self.bind();self.assertIsNotNone(factory);self.assertIsNone(factory.latest)
    await self.frame(2,kind="portal_cached")
    self.assertIsNone(factory.latest);self.assertIsNone(factory.latest_frame)
    with self.assertRaises(ValueError):await self.frame(3,mono=time.monotonic_ns()+10_000_000_000)
    self.assertIsNone(factory.latest)
 async def test_native_hold_and_new_actual_capture_epoch_not_old_lease(self):
    await self.frame(1);factory=self.bind();_,lease=self.lease(factory);lease.take()
    await self.s.receive(json.dumps({"type":"client.state","id":"native-event","session":self.s.id,"ts":2.,"data":{"held":[],"pointer":{"x":0,"y":0},"frames_held":"window away"}}))
    self.assertIsNone(factory.latest);self.assertIsNone(lease.original_for_owner())
    await self.s.receive(json.dumps({"type":"client.state","id":"native-event","session":self.s.id,"ts":2.1,"data":{"held":[],"pointer":{"x":0,"y":0}}}))
    await self.frame(2,epoch=2)
    self.assertEqual(factory.latest.capture_epoch,2);self.assertIsNone(lease.original_for_owner())
 async def test_wrong_owner_dimensions_or_old_clients_not_trusted_frame(self):
    with self.assertRaises(ValueError):await self.frame(1,session="wrong")
    f=self.bind();self.assertIsNone(f.latest)
    with self.assertRaises(ValueError):await self.frame(2,source=(1280,800))
    self.assertIsNone(f.latest)
    # Legacy clients still receive ordinary metadata; no strict identity.
    self.s.capabilities.clear()
    await self.frame(3,missing=True)
    self.assertIsNone(native_factory(self.s).latest)
 async def test_portal_header_same_buffer_provenance_never_becomes_capture_identity(self):
    from computer_engine.runtime.native_frame_factory import latest_portal_diagnostic
    d={"header":{"pts_ns":50,"producer_seq":0,"flags":0,"offset":0,"dts_offset":0},
       "memory_kind":"memfd","format_has_modifier":False,
       "producer":{"node_id":17,"node_serial":50,"client_id":3,"secure_same_uid":True,
                   "family":"gnome-shell","time_namespace_match":True}}
    await self.frame(1,kind="portal_cached",portal_diagnostic=d)
    f=self.bind();self.assertIsNone(f.latest)
    actual=latest_portal_diagnostic(self.s)
    self.assertEqual(actual.header.pts_ns,50);self.assertEqual(actual.header.producer_seq,0)
    self.assertTrue(actual.producer.time_namespace_match)
    await self.frame(2,kind="portal_cached",portal_diagnostic=d)
    self.assertEqual(latest_portal_diagnostic(self.s),actual)
    self.assertIsNone(f.latest) # good-looking PTS still not attested capture
    await self.frame(3,kind="portal_cached",missing=True)
    self.assertIsNone(latest_portal_diagnostic(self.s))
 async def test_x11_cannot_be_relabelled_by_portal_header_or_invalid_producer(self):
    from computer_engine.runtime.native_frame_factory import parse_portal_diagnostic
    d={"header":None,"memory_kind":"dmabuf","format_has_modifier":True,"producer":None}
    with self.assertRaises(ValueError):await self.frame(1,portal_diagnostic=d)
    d["producer"]={"node_id":1,"node_serial":2,"client_id":None,"secure_same_uid":True,
                   "family":"gnome-shell","time_namespace_match":True}
    with self.assertRaises(ValueError):parse_portal_diagnostic(d)
 async def test_incomplete_next_jpeg_scope_only_grace_never_new_identity_or_input(self):
    f,_=await self.frame(1);factory=self.bind();b,lease=self.lease(factory);lease.take()
    ident=factory.latest
    await self.s.receive(HEADER.pack(1,2.26,2)+jpeg("blue"))
    self.assertIsNone(factory.latest_fresh(2_000_000_000))
    self.assertIsNone(factory.scope_observation(2_000_000_000))
    self.assertEqual(factory.scope_observation(2_000_000_000,allow_pending=True),(f,ident))
    self.assertIsNone(lease.original_for_owner())
    self.assertIsNone(lease.original_for_model())
    self.assertIsNone(factory.identity_for(self.s.ring.newest()))
    await asyncio.sleep(.06)
    self.assertIsNone(factory.scope_observation(2_000_000_000,allow_pending=True))
 async def test_pending_scope_grace_not_on_gap_hold_or_bad_meta(self):
    await self.frame(1);factory=self.bind()
    await self.s.receive(HEADER.pack(1,3.26,3)+jpeg("blue"))
    self.assertIsNone(factory.scope_observation(2_000_000_000,allow_pending=True))
    await self.frame(4);self.assertIsNotNone(factory.latest)
    await self.s.receive(HEADER.pack(1,5.26,5)+jpeg("blue"))
    self.assertIsNotNone(factory.scope_observation(2_000_000_000,allow_pending=True))
    await self.s.receive(json.dumps({"type":"client.state","id":"native-event","session":self.s.id,"ts":5.3,
        "data":{"held":[],"pointer":{"x":0,"y":0},"frames_held":"window away"}}))
    self.assertIsNone(factory.scope_observation(2_000_000_000,allow_pending=True))
 async def test_actual_selected_x11_signature_requires_exact_source_hash_and_does_not_retarget(self):
    from computer_engine.runtime.native_frame_factory import DISPLAY_WITNESS_CAPABILITY
    self.s.capabilities.add(DISPLAY_WITNESS_CAPABILITY)
    f,_=await self.frame(1,target_signature="f"*64);factory=self.bind()
    self.assertEqual(factory.receipt_for(f).target_signature,"f"*64)
    self.assertEqual(factory.latest.source_ref,hashlib.sha256(f"{self.s.id}:1:x11_sync:{'f'*64}".encode()).hexdigest())
    await self.frame(2,target_signature="e"*64)
    self.assertIsNone(factory.latest);self.assertIsNone(self.bind())
 async def test_missing_or_mismatched_native_selected_witness_refused(self):
    from computer_engine.runtime.native_frame_factory import DISPLAY_WITNESS_CAPABILITY
    self.s.capabilities.add(DISPLAY_WITNESS_CAPABILITY)
    with self.assertRaises(ValueError):await self.frame(1)
    with self.assertRaises(ValueError):await self.frame(2,target_signature="f"*64,bad_target_source=True)
    self.assertIsNone(self.bind().latest)
 async def test_true_slow_capture_cannot_be_refreshed_by_new_arrival_or_scheduler(self):
    from computer_engine.runtime.direct_owner_bootstrap import MAX_FRAME_AGE_NS
    self.assertEqual(MAX_FRAME_AGE_NS,3_000_000_000) # safety age is unchanged
    # One genuine source capture took longer than the entire strict budget.
    # Its JPEG and metadata have just arrived locally; never use that arrival
    # as a replacement for the actual capture lower bound.
    f,g=await self.frame(1,mono=time.monotonic_ns()-MAX_FRAME_AGE_NS-100_000_000)
    factory=self.bind();i=factory.latest
    self.assertIsNotNone(i);self.assertEqual(i.captured_ns,g["captured_mono_ns"])
    self.assertIsNone(factory.latest_fresh(MAX_FRAME_AGE_NS))
    self.assertIsNone(factory.scope_observation(MAX_FRAME_AGE_NS,allow_pending=True))
    b=Binding("profile","task",1,"utt",0,1,1,9,"req-stale","deepseek:deepseek-flash",
              time.monotonic_ns()+2_000_000_000,"synthetic",frame_identity=i)
    a=Authority(b,model_allowed=True,image_allowed=True,computer_allowed=True,input_allowed=True,accepted_relation="new")
    lease=factory.lease(b,lambda:a,max_age_ns=MAX_FRAME_AGE_NS)
    self.assertIsNotNone(lease);self.assertIsNone(lease.take())
    self.assertIsNone(lease.original_for_model());self.assertIsNone(lease.original_for_owner())
    # An incomplete new binary does not grant stale-frame grace either.
    await self.s.receive(HEADER.pack(1,2.26,2)+jpeg("blue"))
    self.assertIsNone(factory.scope_observation(MAX_FRAME_AGE_NS,allow_pending=True))
    # A later real same-source capture with its own fresh timestamp may be
    # used by a new request, but the old consumed lease does not revive.
    await self.frame(3)
    self.assertIsNotNone(factory.latest_fresh(MAX_FRAME_AGE_NS))
    self.assertIsNone(lease.take());self.assertIsNone(lease.original_for_owner())
 async def test_actual_cloud_local_clock_unavailable_is_not_accepted(self):
    self.patch.stop()
    actual=local_clock_ref()
    if actual is None:self.assertIsNone(self.s.bind_native_frame_factory(9,CLOCK))
    else:
        self.assertRegex(actual,r"^linux-monotonic:[0-9a-f]{64}$")
        self.assertIsNone(self.s.bind_native_frame_factory(9,CLOCK)) # fixture not actual namespace
