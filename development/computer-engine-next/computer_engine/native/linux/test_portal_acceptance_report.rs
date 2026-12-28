use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,CaptureGeometry,Frame,Input,NativeCommandClock,
    PortalBufferDiagnostic,PortalHeaderDiagnostic,PortalProducerDiagnostic},
    fakes,owner::{self,Role},privacy::{CapturePlan,TargetBinding,WindowInfo},
    plan::PlannedEvent,protocol::{DisplayInfo,Mode},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-portal-report-owner-proof-token";
fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
struct PortalFixture{inner:Box<dyn Capture>,sample:Rc<Cell<(u64,i64,u64)>>,ack:Rc<Cell<u64>>,geometry:Option<CaptureGeometry>}
impl Capture for PortalFixture{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{self.inner.display_bounds(id)}
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn owner_geometry_supported(&self)->bool{true}
 fn owner_command_clock(&self)->Option<NativeCommandClock>{Some(NativeCommandClock{clock_ref:clock(),mono_ns:self.ack.get()})}
 fn grab(&mut self,id:u32,plan:&CapturePlan)->Result<Frame,String>{
    let f=self.inner.grab(id,plan)?;let (buffer_seq,pts_ns,at)=self.sample.get();
    self.geometry=Some(CaptureGeometry{source_size:[f.width,f.height],frame_size:[f.width,f.height],
        region:plan.region,source_kind:"portal_cached",clock_ref:Some(clock()),captured_mono_ns:None,
        buffer_observed_ns:Some(at),buffer_seq:Some(buffer_seq),width_cap:1920,
        portal_diagnostic:Some(PortalBufferDiagnostic{
          header:Some(PortalHeaderDiagnostic{pts_ns,producer_seq:buffer_seq,flags:0,offset:0,dts_offset:0}),
          memory_kind:"memfd",format_has_modifier:false,producer:Some(PortalProducerDiagnostic{
          node_id:4,node_serial:Some(19),client_id:Some(7),secure_same_uid:true,family:"gnome-shell",
          time_namespace_match:Some(true),artifact_sha256:Some([42;32])})})});
    Ok(f)
 }
 fn take_owner_geometry(&mut self)->Option<CaptureGeometry>{self.geometry.take()}
}
struct ActualPostFixture{inner:Box<dyn Input>,ack:Rc<Cell<u64>>}
impl Input for ActualPostFixture{
 fn name(&self)->&'static str{"portal-synthetic-post"}
 fn post(&mut self,e:&[PlannedEvent],m:Mode,t:Option<TargetBinding>)->Result<&'static str,String>{
    let r=self.inner.post(e,m,t);self.ack.set(150);r
 }
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{self.inner.let_go()}
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn send(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt","session":"portal-report","ts":1.0,"data":data}).to_string()).unwrap()
}
#[test]
fn report_is_same_original_native_frame_and_real_wire_ack_with_no_extra_grab_or_action(){
 let(a,mut b)=mem_pair();let(mut backends,h)=fakes::backends(None);
 let sample=Rc::new(Cell::new((1,100,120)));let ack=Rc::new(Cell::new(130));
 backends.capture=Box::new(PortalFixture{inner:backends.capture,sample:sample.clone(),ack:ack.clone(),geometry:None});
 backends.input=Box::new(ActualPostFixture{inner:backends.input,ack});
 let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());
 cfg.mode=Mode::Drive;cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());
 let mut c=Client::new(cfg,a,backends);
 let t=thread::spawn(move||{
    let m=recv(&mut b);let n=m["data"]["owner_nonce"].as_str().unwrap();
    send(&mut b,"session.created",json!({"session":"portal-report","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,n)}));b
 });
 c.start(T).unwrap();let mut b=t.join().unwrap();
 // Default capture/geometry stays intact without the optional report.
 assert!(c.capture_once().unwrap());let ordinary=recv(&mut b);
 assert_eq!(ordinary["type"],"media.frame.meta");
 assert!(ordinary["data"]["kouwen_geometry"]["portal_diagnostic"].is_object());
 assert!(c.take_portal_diagnostic().is_none());assert_eq!(*h.grabs.borrow(),1);
 c.enable_portal_diagnostic_report();
 assert!(c.capture_once().unwrap());let meta=recv(&mut b);
 assert_eq!(meta["type"],"media.frame.meta");let g=&meta["data"]["kouwen_geometry"];
 let pre=c.take_portal_diagnostic().unwrap();assert_eq!(pre["pre"]["frame_seq"],g["seq"]);
 assert_eq!(pre["pre"]["diagnostic"],g["portal_diagnostic"]);
 assert!(g["captured_mono_ns"].is_null());assert_eq!(*h.grabs.borrow(),2);
 send(&mut b,"computer.commands",json!({"cmds":[{"cmd_id":"exact-native","line":"click 100 100 left","mode":"drive","frame_seq":2}]}));
 c.pump(T).unwrap();
 let r=loop{let v=recv(&mut b);if v["type"]=="computer.command.results"{break v["data"]["results"][0].clone()}};
 assert_eq!(r["ok"],true);let a=c.take_portal_diagnostic().unwrap();
 assert_eq!(a["ack"]["clock"],r["kouwen_command_clock"]);assert_eq!(a["ack"]["clock"]["mono_ns"],150);
 assert!(!h.posted.borrow().is_empty());let posts=h.posted.borrow().len();assert_eq!(*h.grabs.borrow(),2);
 // Same cached PipeWire buffer has newer native JPEG sequence but not capture.
 assert!(c.capture_once().unwrap());let second=recv(&mut b);
 let stale=c.take_portal_diagnostic().unwrap();assert_eq!(stale["post"]["frame_seq"],second["data"]["kouwen_geometry"]["seq"]);
 assert_eq!(stale["checks"]["candidate_ordering_consistent"],false);
 sample.set((2,160,175));assert!(c.capture_once().unwrap());let third=recv(&mut b);
 let post=c.take_portal_diagnostic().unwrap();assert_eq!(post["post"]["diagnostic"],third["data"]["kouwen_geometry"]["portal_diagnostic"]);
 assert_eq!(post["checks"]["candidate_ordering_consistent"],true);
 assert_eq!(post["strict_readback_accepted"],false);assert_eq!(*h.grabs.borrow(),4);
 assert_eq!(h.posted.borrow().len(),posts);assert!(!post.to_string().contains("exact-native"));
}
