use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,CaptureGeometry,Frame},fakes::{self,FakeHandles},
    owner::{self,Role},privacy::{CapturePlan,WindowInfo},protocol::{DisplayInfo,Mode},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="fixture-native-geometry-0123456789abcdef";
/// Synthetic source/clock data; real CLOCK_MONOTONIC and actual raw canvas
/// provenance are separately covered in freefall-linux unit tests.
struct GeometryCapture{inner:Box<dyn Capture>,source:Rc<Cell<[u32;2]>>,kind:&'static str,geometry:Option<CaptureGeometry>}
impl Capture for GeometryCapture{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{self.inner.display_bounds(id)}
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn owner_geometry_supported(&self)->bool{true}
 fn take_owner_geometry(&mut self)->Option<CaptureGeometry>{self.geometry.take()}
 fn grab(&mut self,id:u32,plan:&CapturePlan)->Result<Frame,String>{
    let f=self.inner.grab(id,plan)?;
    let portal=self.kind=="portal_cached";
    self.geometry=Some(CaptureGeometry{source_size:self.source.get(),frame_size:[f.width,f.height],region:plan.region,
      source_kind:self.kind,clock_ref:Some("linux-monotonic:fixture".into()),
      captured_mono_ns:(!portal).then_some(100),buffer_observed_ns:portal.then_some(88),buffer_seq:portal.then_some(7),width_cap:1280});
    Ok(f)
 }
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn meta(t:&mut MemTransport)->Value{loop{let e=recv(t);if e["type"]=="media.frame.meta"{return e["data"].clone()}}}
fn drain(t:&mut MemTransport){while t.recv(Duration::from_millis(5)).unwrap().is_some(){}}
fn fixture(kind:&'static str)->(Client<MemTransport>,MemTransport,FakeHandles,Rc<Cell<[u32;2]>>){
 let(a,mut b)=mem_pair();let(mut backends,h)=fakes::backends(None);
 let source=Rc::new(Cell::new([2560,1600]));backends.capture=Box::new(GeometryCapture{
  inner:backends.capture,source:source.clone(),kind,geometry:None});
 let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());cfg.mode=Mode::Guide;cfg.owner_token=Some(TOKEN.into());
 let mut c=Client::new(cfg,a,backends);
 let th=thread::spawn(move||{
    let e=recv(&mut b);assert!(e["data"]["capabilities"].as_array().unwrap().iter().any(|x|x=="kouwen.frame.v1"));
    let n=e["data"]["owner_nonce"].as_str().unwrap();
    b.send_text(json!({"type":"session.created","id":"evt_test","session":"geometry","ts":1.,"data":{"session":"geometry","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,n)}}).to_string()).unwrap();b
 });
 c.start(T).unwrap();let b=th.join().unwrap();(c,b,h,source)
}
#[test]
fn original_main_frame_metadata_exact_source_dims_and_layout_revision(){
 let(mut c,mut b,h,source)=fixture("x11_sync");
 assert!(c.capture_once().unwrap());let m=meta(&mut b);drain(&mut b);
 let g=&m["kouwen_geometry"];assert_eq!(g["native_session"],"geometry");assert_eq!(g["seq"],m["seq"]);
 assert_eq!(g["frame_size"],json!([1280,800]));assert_eq!(g["source_size"],json!([2560,1600]));
 assert_eq!(g["captured_mono_ns"],100);assert_eq!(g["native_captured"],m["captured"]);
 assert_eq!(g["layout_revision"],1);assert_eq!(g["capture_epoch"],1);assert_eq!(*h.grabs.borrow(),1);
 source.set([3840,2400]);assert!(c.capture_once().unwrap());let n=meta(&mut b);drain(&mut b);
 let g2=&n["kouwen_geometry"];assert_eq!(g2["frame_size"],g["frame_size"]);assert_eq!(g2["source_size"],json!([3840,2400]));
 assert_eq!(g2["layout_revision"],2);assert_eq!(g2["capture_epoch"],1);assert_eq!(*h.grabs.borrow(),2);
}
#[test]
fn cached_portal_does_not_gain_capture_time_from_new_native_frame_sequence(){
 let(mut c,mut b,h,_)=fixture("portal_cached");
 assert!(c.capture_once().unwrap());let x=meta(&mut b);drain(&mut b);
 assert!(c.capture_once().unwrap());let y=meta(&mut b);drain(&mut b);
 let(a,b)=(&x["kouwen_geometry"],&y["kouwen_geometry"]);
 assert_eq!(a["buffer_seq"],7);assert_eq!(a["buffer_seq"],b["buffer_seq"]);assert_eq!(a["buffer_observed_ns"],b["buffer_observed_ns"]);
 assert!(a["captured_mono_ns"].is_null());assert!(b["captured_mono_ns"].is_null());assert_ne!(a["seq"],b["seq"]);
 assert_eq!(*h.grabs.borrow(),2);
}

#[test]
fn precise_owner_pixel_commands_use_native_region_centres_once(){
    use freefall_client_core::{lines::parse,plan::{Mapping,plan,PlannedEvent}};
    // Canonical pixel lines asserted separately by the actual Python
    // NORM1000 parser/FrameFactory regression. This is the original native
    // mapping/plan, not a simulated second coordinate transformation.
    let m=Mapping{region:[0.,0.,1440.,900.],frame:[1280,800]};
    for (line,expected) in [("click 0 0 left",(0,0)),("click 640 400 left",(720,450)),
                           ("click 320 600 left",(360,675)),("click 1278 799 left",(1438,899))]{
        let events=plan(&parse(line).unwrap(),&m).unwrap();
        let PlannedEvent::MouseMove{x,y}=events[0] else{panic!("missing native pointer movement")};
        assert_eq!((x.floor() as i64,y.floor() as i64),expected);
        assert_eq!(events.len(),3);
    }
    let odd=Mapping{region:[173.,29.,1441.,901.],frame:[1280,800]};
    let (x,y)=odd.to_global(640,400).unwrap();assert_eq!((x.floor() as i64,y.floor() as i64),(894,480));
    assert!(odd.to_global(1280,800).is_err());
}
