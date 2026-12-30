//! Original authenticated native Client with synthetic native capture/input
//! seam; no actual user desktop, pointer, or accessibility.
use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,Frame,Input,NativeCommandClock,
 OwnerC3PointerKind as Kind,OwnerC3PointerReceipt as Receipt},
 fakes::{self,FakeHandles},lines::Button,owner::{self,Role},privacy::{CapturePlan,TargetBinding,WindowInfo},
 plan::PlannedEvent as Event,protocol::{DisplayInfo,Mode},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-c3-reviewed-owner-token-more-than32";
fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
fn sig()->String{"c".repeat(64)}
struct Screen{inner:Box<dyn Capture>,stamp:Rc<Cell<u64>>,changed:Rc<Cell<bool>>}
impl Capture for Screen{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{
    if self.changed.get()&&id==1{Some([0.,0.,1200.,800.])}else{self.inner.display_bounds(id)}
 }
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn owner_geometry_supported(&self)->bool{true}
 fn owner_selected_display_witness(&self,id:u32)->Option<String>{(id==1).then(sig)}
 fn owner_command_clock(&self)->Option<NativeCommandClock>{Some(NativeCommandClock{clock_ref:clock(),mono_ns:self.stamp.get()})}
 fn grab(&mut self,id:u32,p:&CapturePlan)->Result<Frame,String>{self.inner.grab(id,p)}
}
struct Actual{inner:Box<dyn Input>,supported:bool,receipt:Option<Receipt>,miss:Rc<Cell<bool>>,stamp:Rc<Cell<u64>>}
impl Input for Actual{
 fn name(&self)->&'static str{"synthetic-c3"}
 fn post(&mut self,events:&[Event],mode:Mode,target:Option<TargetBinding>)->Result<&'static str,String>{
    let r=self.inner.post(events,mode,target);self.stamp.set(self.stamp.get()+100);
    // Fixture native seam records actual original planned events. It must
    // explicitly return its own success receipt; Client cannot invent one.
    self.receipt=None;
    if self.supported&&r.is_ok()&&!self.miss.get(){
        let mut motions=0u8;let mut buttons=0u8;let mut wheels=0u8;
        for e in events{match e{Event::MouseMove{..}=>motions+=1,Event::MouseDown{..}=>buttons+=1,
          Event::Scroll{dx,dy}=>wheels=((dx.unsigned_abs()+dy.unsigned_abs())/3) as u8,_=>{}}}
        let kind=if wheels>0{Kind::Scroll}else if motions==2&&buttons==1{Kind::Drag}
          else if buttons==2{Kind::Double}else if buttons==1{Kind::Click}else{Kind::Move};
        self.receipt=Some(Receipt{v:1,kind,motion_count:motions,button_pairs:buttons,wheel_pairs:wheels,pointer_reached:true,release_known:true});
    }
    r
 }
 fn owner_c3_pointer_supported(&self)->bool{self.supported}
 fn take_owner_c3_pointer_receipt(&mut self)->Option<Receipt>{self.receipt.take()}
 fn release_receipt_supported(&self)->bool{true}
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{self.inner.let_go()}
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn send(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt","session":"c3-fixture","ts":1.0,"data":data}).to_string()).unwrap()
}
struct Fixture{c:Client<MemTransport>,b:MemTransport,h:FakeHandles,miss:Rc<Cell<bool>>,changed:Rc<Cell<bool>>}
impl Fixture{
 fn unstarted(c3:bool,support:bool)->Self{
   let(a,b)=mem_pair();let(mut backs,h)=fakes::backends(None);let stamp=Rc::new(Cell::new(1000));let miss=Rc::new(Cell::new(false));let changed=Rc::new(Cell::new(false));
   backs.capture=Box::new(Screen{inner:backs.capture,stamp:stamp.clone(),changed:changed.clone()});
   backs.input=Box::new(Actual{inner:backs.input,supported:support,receipt:None,miss:miss.clone(),stamp});
   let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());cfg.mode=Mode::Drive;cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());cfg.c2_focus=true;cfg.c3_goal=c3;
   Self{c:Client::new(cfg,a,backs),b,h,miss,changed}
 }
 fn new(c3:bool,support:bool)->Self{
   let mut f=Self::unstarted(c3,support);let(_,placeholder)=mem_pair();let mut b=std::mem::replace(&mut f.b,placeholder);
   let t=thread::spawn(move||{let m=recv(&mut b);let caps=m["data"]["capabilities"].as_array().unwrap();
      assert_eq!(caps.iter().any(|v|v=="kouwen.c3.pointer.v1"),c3&&support);
      assert_eq!(caps.iter().any(|v|v=="kouwen.c3.first-wire.v2"),c3&&support);
      assert_eq!(caps.iter().any(|v|v=="kouwen.c3.pause.v2"),c3&&support);
      assert_eq!(caps.iter().any(|v|v=="kouwen.c3.suspend.v2"),c3&&support);
      assert_eq!(caps.iter().any(|v|v=="kouwen.c3.voice-gen.v2"),c3&&support);
      let nonce=m["data"]["owner_nonce"].as_str().unwrap();
      send(&mut b,"session.created",json!({"session":"c3-fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce)}));b});
   f.c.start(T).unwrap();f.b=t.join().unwrap();
   assert!(f.c.capture_once().unwrap());loop{if recv(&mut f.b)["type"]=="media.frame.meta"{break}}
   send(&mut f.b,"task.updated",json!({"task_id":4,"state":"active","title":"fixture"}));f.c.pump(T).unwrap();
   f
 }
 fn run(&mut self,line:&str)->Value{
   send(&mut self.b,"computer.commands",json!({"cmds":[{"cmd_id":"fixture","line":line,"seq":1,"frame_seq":1,"mode":"drive"}]}));self.c.pump(T).unwrap();
   loop{let r=recv(&mut self.b);if r["type"]=="computer.command.results"{return r["data"]["results"][0].clone()}}
 }
 fn denied(&mut self,line:&str){
   let count=self.h.posted.borrow().len();let r=self.run(line);
   assert_eq!(r["ok"],false,"{line}: {r:?}");assert_eq!(self.h.posted.borrow().len(),count);
 }
}
#[test]fn exact_c3_review_distinct_old_c2_wire_and_scope(){
 use freefall_client_core::app_wire::{DirectReview,ReviewedActionProfile};
 let old=json!({"receiver":{"provider":"deepseek-direct","provider_name":"deepseek:deepseek-flash",
  "endpoint":"https://api.deepseek.com/chat/completions","configuration":"0af210d5c57c5ecff42fe5c5cc3bf9eb48040623351d58cda654de17479c44f3","owner_generation":2},
  "scope_revision":3,"screen":"selected-display","input":"selected-display","target_signature":sig(),"c2_focus":true});
 let r:DirectReview=serde_json::from_value(old.clone()).unwrap();assert!(r.valid());assert_eq!(serde_json::to_value(r).unwrap(),old);
 let mut c3=old.clone();c3.as_object_mut().unwrap().remove("c2_focus");c3["action_profile"]=json!("c3-goal-v1");
 let r:DirectReview=serde_json::from_value(c3.clone()).unwrap();assert!(r.valid());assert_eq!(r.action_profile,Some(ReviewedActionProfile::C3GoalV1));
 assert!(r.matches_mode(Mode::Drive,None));assert!(!r.matches_mode(Mode::Guide,None));
 assert_eq!(serde_json::to_value(r).unwrap(),c3);
 let mut both=c3.clone();both["c2_focus"]=true.into();let r:DirectReview=serde_json::from_value(both).unwrap();assert!(!r.valid());
 for bad in [json!(null),json!(true),json!("c3-whatever"),json!("C3-goal-v1")]{let mut x=c3.clone();x["action_profile"]=bad;assert!(serde_json::from_value::<DirectReview>(x).is_err())}
 c3["input"]=json!("none");let r:DirectReview=serde_json::from_value(c3).unwrap();assert!(!r.valid())
}
#[test]fn actual_c3_pointer_receipt_for_exact_supported_original_commands(){
 let mut f=Fixture::new(true,true);
 for (line,kind,motions,buttons,wheels) in [
    ("move 100 100","move",1,0,0),("click 100 100 right","click",1,1,0),
    ("click 100 100 middle","click",1,1,0),("double 100 100","double",1,2,0),
    ("drag 100 100 200 200","drag",2,1,0),("scroll 100 100 120 -360","scroll",1,0,4)] {
    let r=f.run(line);assert_eq!(r["ok"],true,"{line}: {r:?}");
    assert_eq!(r["observed"]["kouwen_c3_pointer"],json!({"v":1,"kind":kind,"motion_count":motions,"button_pairs":buttons,
      "wheel_pairs":wheels,"pointer_reached":true,"release_known":true}));
    assert!(r["observed"].get("kouwen_c2_scroll").is_none());
 }
 assert!(f.h.posted.borrow().iter().any(|(_,e)|matches!(e,Event::MouseDown{button:Button::Right})));
 assert!(f.h.held.borrow().is_empty());
}
#[test]fn real_c3_backend_capability_required_and_nonprofile_actions_not_posted(){
 let mut f=Fixture::unstarted(true,false);
 assert!(f.c.start(T).is_err());assert!(f.b.recv(Duration::from_millis(10)).unwrap().is_none());
 let mut f=Fixture::new(true,true);
 for line in ["scroll 100 100 240 360","scroll 100 100 1 0","scroll 100 100 0 0",
   "drag 100 100 100 100","hold mouse","open Browser","press ctrl+l","type \"no focus\"","point 100 100",
   "move 20000 100","drag 100 100 20000 100"]{f.denied(line)}
 f.changed.set(true);f.denied("click 100 100 left");
}
#[test]fn c2_old_narrow_grammar_still_excludes_all_broader_c3_commands(){
 let mut f=Fixture::new(false,true);
 for line in ["move 100 100","click 100 100 right","click 100 100 middle","double 100 100",
    "drag 100 100 200 200","scroll 100 100 120 0","scroll 100 100 0 240"]{f.denied(line)}
 let r=f.run("scroll 100 100 0 120");assert_eq!(r["ok"],true);
 assert!(r["observed"].get("kouwen_c3_pointer").is_none())
}
#[test]fn missing_actual_receipt_after_post_is_not_native_success_and_stop_blocks(){
 let mut f=Fixture::new(true,true);f.miss.set(true);
 let count=f.h.posted.borrow().len();let r=f.run("click 100 100 left");
 assert_eq!(r["ok"],false);assert!(f.h.posted.borrow().len()>count);assert!(r.get("observed").is_none()||r["observed"].is_null());
 f.c.stop_owner().unwrap();f.denied("move 100 100");
}

#[test]fn exact_v2_pause_on_actual_live_native_pipe_is_not_global_stop(){
 use freefall_client_core::{app_wire::{read_control,spawn_reader,Control,UiInput},protocol::FirstRequest};
 use std::io::{Cursor,BufReader,Write};
 use std::sync::{Arc,atomic::{AtomicBool,Ordering}};
 use std::os::unix::net::UnixStream;
 let p:Value=serde_json::from_str(include_str!("../../protocol/src/first_wire_c3_pause_case.json")).unwrap();
 let encode=|v:&Value|{
    let mut raw=serde_json::to_vec(&json!({"kind":"input","event":{"type":"first_decision","request":v}})).unwrap();raw.push(b'\n');raw
 };
 let m:FirstRequest=serde_json::from_value(p.clone()).unwrap();assert!(matches!(&m,FirstRequest::Pause{..})&&m.valid());
 assert_eq!(serde_json::to_value(m).unwrap(),p);
 let mut wrong=p.clone();wrong["v"]=json!(1);wrong.as_object_mut().unwrap().remove("target_set_hash");
 assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
 for key in ["request_id","nonce","header_hash","target_set_hash"]{
    let mut wrong=p.clone();wrong.as_object_mut().unwrap().remove(key);
    assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
    let mut wrong=p.clone();wrong[key]=Value::Null;assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
    let mut wrong=p.clone();wrong[key]=json!("bad");assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
 }
 let mut wrong=p.clone();wrong["scope"]=json!("task");assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
 let (reader,mut writer)=UnixStream::pair().unwrap();let stop=Arc::new(AtomicBool::new(false));
 let rx=spawn_reader(BufReader::new(reader),stop.clone()).unwrap();
 writer.write_all(&encode(&p)).unwrap();
 let Control::Input{event:UiInput::FirstDecision{request}}=rx.recv_timeout(T).unwrap()else{panic!("wrong native pause event")};
 assert!(matches!(&request,FirstRequest::Pause{..}));assert_eq!(serde_json::to_value(request).unwrap(),p);
 assert!(!stop.load(Ordering::Acquire)); // writer open, pause must not retire microphone owner
 writer.write_all(b"{\"kind\":\"stop\"}\n").unwrap();
 assert!(rx.recv_timeout(T).is_err());assert!(stop.load(Ordering::Acquire));
}

#[test]fn exact_suspended_restore_wire_actual_native_pipe_is_not_global_stop(){
 use freefall_client_core::{app_wire::{read_control,spawn_reader,write_event,Control,UiInput,UiEvent},protocol::{FirstRequest,BrainEvent}};
 use std::io::{Cursor,BufReader,Write};
 use std::sync::{Arc,atomic::{AtomicBool,Ordering}};
 use std::os::unix::net::UnixStream;
 let c:std::collections::BTreeMap<String,Value>=serde_json::from_str(include_str!("../../protocol/src/first_wire_c3_suspend_cases.json")).unwrap();
 let encode=|v:&Value|{
    let mut raw=serde_json::to_vec(&json!({"kind":"input","event":{"type":"first_decision","request":v}})).unwrap();raw.push(b'\n');raw
 };
 let resume=c.values().find(|v|v["op"]=="reserve"&&v["direct_grant"]["c3_resume_suspended"].is_string()).unwrap();
 let mut wrong=resume.clone();wrong["source"]=json!("text");assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
 let mut wrong=resume.clone();wrong["direct_grant"]["c3_new_goal"]=json!(true);assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
 let mut wrong=resume.clone();wrong["direct_grant"]["dsh_configuration"]=json!("a".repeat(64));assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
 let mut wrong=resume.clone();wrong["direct_grant"].as_object_mut().unwrap().remove("target_signature");assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
 let mut wrong=resume.clone();wrong["targets"][0]["alias"]=json!("t2");assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
 let (reader,mut writer)=UnixStream::pair().unwrap();let stop=Arc::new(AtomicBool::new(false));
 let rx=spawn_reader(BufReader::new(reader),stop.clone()).unwrap();
 let mut requests=vec![];let mut suspend_ops=std::collections::BTreeSet::new();
 for (name,v) in &c{
    if v["transition"]=="suspend"||v["direct_accept"]["transition"]=="suspend"{
        suspend_ops.insert(v["op"].as_str().unwrap().to_owned());
    }
    if matches!(v["op"].as_str(),Some("reserve"|"request"|"accept"|"cancel"|"pause")){
        let m:FirstRequest=serde_json::from_value(v.clone()).unwrap_or_else(|e|panic!("{name}: {e}"));
        assert!(m.valid(),"{name}");assert_eq!(serde_json::to_value(m).unwrap(),*v);
        writer.write_all(&encode(v)).unwrap();requests.push(v.clone())
    }else{
        let wire=json!({"type":"kouwen.first.v1","id":"synthetic","session":"fixture","ts":1.0,"data":v}).to_string();
        let event=BrainEvent::parse(&wire).unwrap_or_else(|e|panic!("{name}: {e}"));
        let BrainEvent::FirstDecision(data)=event else{panic!("wrong original Brain event")};
        let mut out=vec![];write_event(&mut out,&UiEvent::FirstDecision{data}).unwrap();
        assert_eq!(serde_json::from_slice::<Value>(&out).unwrap(),json!({"type":"first_decision","data":v}),"{name}");
    }
 }
 for op in ["receipt","accept","deferred","reobserve"]{assert!(suspend_ops.contains(op),"{op}")}
 for expected in &requests{
    let Control::Input{event:UiInput::FirstDecision{request}}=rx.recv_timeout(T).unwrap()else{panic!("wrong original native control")};
    assert_eq!(serde_json::to_value(request).unwrap(),*expected);
 }
 assert!(!stop.load(Ordering::Acquire)); // actual open pipe, not EOF
 writer.write_all(b"{\"kind\":\"stop\"}\n").unwrap();
 assert!(rx.recv_timeout(T).is_err());assert!(stop.load(Ordering::Acquire));
}

#[test]fn exact_voice_generation_actual_native_reader_keeps_current_owner_open(){
 use freefall_client_core::{app_wire::{read_control,spawn_reader,Control,UiInput},protocol::FirstRequest};
 use std::io::{Cursor,BufReader,Write};
 use std::sync::{Arc,atomic::{AtomicBool,Ordering}};
 use std::os::unix::net::UnixStream;
 let cases:std::collections::BTreeMap<String,Value>=serde_json::from_str(include_str!("../../protocol/src/first_wire_c3_voice_generation_cases.json")).unwrap();
 assert_eq!(cases.len(),5);
 let encode=|v:&Value|{let mut raw=serde_json::to_vec(&json!({"kind":"input","event":{"type":"first_decision","request":v}})).unwrap();raw.push(b'\n');raw};
 let (reader,mut writer)=UnixStream::pair().unwrap();let stop=Arc::new(AtomicBool::new(false));
 let rx=spawn_reader(BufReader::new(reader),stop.clone()).unwrap();
 for (name,base) in cases{
    let v:FirstRequest=serde_json::from_value(base.clone()).unwrap();assert!(v.valid(),"{name}");
    for n in [Value::Null,json!(false),json!(0),json!(1u64<<63)]{
        let mut wrong=base.clone();wrong["direct_grant"]["c3_voice_generation"]=n;assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
    }
    let mut wrong=base.clone();wrong["source"]=json!("text");assert!(read_control(&mut Cursor::new(encode(&wrong))).is_err());
    writer.write_all(&encode(&base)).unwrap();
    let Control::Input{event:UiInput::FirstDecision{request}}=rx.recv_timeout(T).unwrap()else{panic!("wrong native voice-generation control")};
    assert_eq!(serde_json::to_value(request).unwrap(),base,"{name}");
 }
 assert!(!stop.load(Ordering::Acquire));
 writer.write_all(b"{\"kind\":\"stop\"}\n").unwrap();
 assert!(rx.recv_timeout(T).is_err());assert!(stop.load(Ordering::Acquire));
}
