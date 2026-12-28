use std::{thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,CaptureDetailRequest,CaptureDetailImage,Frame},
    fakes::{self,FakeHandles},owner::{self,Role},privacy::{CapturePlan,CaptureScope,WindowInfo},protocol::{DisplayInfo,Mode},
    transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="fixture-owner-detail-0123456789abcdef";
/// Synthetic detail metadata/bytes only: actual ROI pixel/JPEG implementation
/// is separately tested in freefall-linux::owner_pixels. This proves the
/// original authenticated Client performs only one actual capture call/seq.
struct DetailCapture{
 inner:Box<dyn Capture>,pending:Option<CaptureDetailRequest>,ready:Option<CaptureDetailImage>,supported:bool,
}
impl Capture for DetailCapture{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{self.inner.display_bounds(id)}
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn arm_detail(&mut self,r:CaptureDetailRequest)->bool{
    if self.supported&&self.pending.is_none(){self.pending=Some(r);true}else{false}
 }
 fn retire_detail(&mut self){self.pending=None;self.ready=None}
 fn take_detail(&mut self)->Option<CaptureDetailImage>{self.ready.take()}
 fn grab(&mut self,id:u32,plan:&CapturePlan)->Result<Frame,String>{
    let frame=self.inner.grab(id,plan)?;
    if let Some(r)=self.pending.take(){
       let source_size=[2560,1600];
       if let Some(rect)=r.raw_rect(source_size).filter(|_|r.expected_region==plan.region){
           let factor=rect[2].div_ceil(1920);
           // Opaque synthetic JPEG marker; Linux real encoder tests verify
           // actual canvas/JPEG output and privacy independently.
           self.ready=Some(CaptureDetailImage{request:r,source_size,raw_rect:rect,size:[rect[2]/factor,rect[3]/factor],jpeg:vec![0xff,0xd8,0xff,0xd9]});
       }
    }
    Ok(frame)
 }
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed"),
}}}
fn reply(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt_owner","session":"s_detail","ts":1.0,"data":data}).to_string()).unwrap();
}
fn drain(t:&mut MemTransport){while t.recv(Duration::from_millis(5)).unwrap().is_some(){}}
fn meta(t:&mut MemTransport)->Value{loop{let m=recv(t);if m["type"]=="media.frame.meta"{return m["data"].clone()}}}
fn fixture(supported:bool)->(Client<MemTransport>,MemTransport,FakeHandles){
 let(a,mut b)=mem_pair();let(mut backends,h)=fakes::backends(None);
 backends.capture=Box::new(DetailCapture{inner:backends.capture,pending:None,ready:None,supported});
 let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.mode=Mode::Guide;cfg.owner_token=Some(TOKEN.into());
 let mut c=Client::new(cfg,a,backends);
 assert!(c.request_native_detail(1,[10,10,20,20]).is_err());
 let th=thread::spawn(move||{
    let msg=recv(&mut b);let n=msg["data"]["owner_nonce"].as_str().unwrap();
    reply(&mut b,"session.created",json!({"session":"s_detail","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,n)}));b
 });
 c.start(T).unwrap();let b=th.join().unwrap();(c,b,h)
}
#[test]
fn same_original_frame_capture_once_roi_local_one_use_and_native_clock(){
 let(mut c,mut b,h)=fixture(true);
 assert!(c.capture_once().unwrap());let m=meta(&mut b);drain(&mut b);
 assert_eq!(m["seq"],1);assert_eq!(m["width"],1280);assert_eq!(m["height"],800);
 assert!(c.request_native_detail(99,[0,0,10,10]).is_err());
 assert!(c.request_native_detail(1,[1279,0,10,10]).is_err());
 let before=*h.grabs.borrow();c.request_native_detail(1,[20,30,100,50]).unwrap();
 assert!(c.request_native_detail(1,[20,30,100,50]).is_err());
 assert!(c.capture_once().unwrap());let m=meta(&mut b);drain(&mut b);
 assert_eq!(*h.grabs.borrow(),before+1);assert_eq!(m["seq"],2);assert_eq!(m["width"],1280);assert_eq!(m["height"],800);
 let d=c.take_native_detail(2).expect("same actual captured frame's local ROI");
 assert_eq!(d.frame_seq,2);assert_eq!(d.main_size,[1280,800]);assert_eq!(d.captured_at,m["captured"].as_f64().unwrap());
 assert_eq!(d.detail.request.from_seq,1);assert_eq!(d.detail.raw_rect,[40,60,200,100]);assert_eq!(d.detail.size,[200,100]);
 assert!(c.take_native_detail(2).is_none());assert_eq!(*h.grabs.borrow(),before+1);
}
#[test]
fn old_scope_failed_capture_and_stop_discard_local_detail(){
 let(mut c,mut b,h)=fixture(true);
 assert!(c.capture_once().unwrap());drain(&mut b);
 c.request_native_detail(1,[20,30,100,50]).unwrap();
 c.cfg.scope=CaptureScope::FullScreen{display:2};
 assert!(c.capture_once().is_err());
 c.cfg.scope=CaptureScope::FullScreen{display:1};
 assert!(c.capture_once().unwrap());drain(&mut b);assert!(c.take_native_detail(2).is_none());
 c.request_native_detail(2,[20,30,100,50]).unwrap();
 let before=*h.grabs.borrow();c.stop_owner().unwrap();assert!(c.stopped());assert!(!c.capture_once().unwrap());
 assert!(c.take_native_detail(2).is_none());assert_eq!(*h.grabs.borrow(),before);
}
#[test]
fn scope_change_after_capture_before_take_retires_local_roi(){
 let(mut c,mut b,_)=fixture(true);
 assert!(c.capture_once().unwrap());drain(&mut b);
 c.request_native_detail(1,[20,30,100,50]).unwrap();
 assert!(c.capture_once().unwrap());drain(&mut b);
 c.cfg.scope=CaptureScope::FullScreen{display:2};
 assert!(c.take_native_detail(2).is_none());
 c.cfg.scope=CaptureScope::FullScreen{display:1};
 assert!(c.take_native_detail(2).is_none());
}
#[test]
fn no_requested_roi_or_unsupported_backend_keeps_old_frame_path(){
 let(mut c,mut b,h)=fixture(false);assert!(c.capture_once().unwrap());drain(&mut b);
 assert!(c.request_native_detail(1,[20,30,100,50]).is_err());
 assert!(c.capture_once().unwrap());drain(&mut b);assert!(c.take_native_detail(2).is_none());
 assert_eq!(*h.grabs.borrow(),2);
}
