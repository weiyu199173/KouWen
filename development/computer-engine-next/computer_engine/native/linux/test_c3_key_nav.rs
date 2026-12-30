//! Original authenticated native queue + actual frame metadata/wire test.
//! Synthetic OS seams only; never capture a real screen or post user input.
use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,CaptureGeometry,Frame,Input,NativeCommandClock,
 OwnerC3KeyNavSample,OwnerC3KeyNavReceipt,OwnerC3WindowTypeReceipt},fakes::{self,FakeHandles},
 owner::{self,Role},privacy::{CapturePlan,TargetBinding,WindowInfo},
 plan::PlannedEvent,protocol::{DisplayInfo,Mode,NativeC3KeyNav},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-c3-key-navigation-owner-secret-32";
fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
fn sig()->String{"c".repeat(64)}
struct Screen{inner:Box<dyn Capture>,meta:Option<CaptureGeometry>,clock:Rc<Cell<u64>>,single:Rc<Cell<bool>>}
impl Capture for Screen{
 fn displays(&self)->Vec<DisplayInfo>{let mut d=self.inner.displays();if !self.single.get(){let mut second=d[0].clone();second.id=2;second.origin=[1280.,0.];d.push(second)}d}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{self.inner.display_bounds(id)}
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn password_manager_windows_for(&self,pid:Option<u32>)->Vec<[f64;4]>{self.inner.password_manager_windows_for(pid)}
 fn owner_geometry_supported(&self)->bool{true}
 fn owner_selected_display_witness(&self,id:u32)->Option<String>{(id==1).then(sig)}
 fn owner_command_clock(&self)->Option<NativeCommandClock>{Some(NativeCommandClock{clock_ref:clock(),mono_ns:self.clock.get()})}
 fn take_owner_geometry(&mut self)->Option<CaptureGeometry>{self.meta.take()}
 fn grab(&mut self,id:u32,p:&CapturePlan)->Result<Frame,String>{
    let f=self.inner.grab(id,p)?;let n=self.clock.get()+10;self.clock.set(n);
    self.meta=Some(CaptureGeometry{source_size:[1280,800],frame_size:[f.width,f.height],region:p.region,
        source_kind:"x11_sync",clock_ref:Some(clock()),captured_mono_ns:Some(n),buffer_seq:None,buffer_observed_ns:None,width_cap:1280,portal_diagnostic:None});Ok(f)
 }
}
struct KeyInput{inner:Box<dyn Input>,support:bool,clock:Rc<Cell<u64>>,focus:Rc<Cell<bool>>,global:Rc<Cell<bool>>,
 armed:bool,receipt:Option<OwnerC3KeyNavReceipt>,type_receipt:Option<OwnerC3WindowTypeReceipt>,window:bool,return_receipt:Rc<Cell<bool>>}
impl Input for KeyInput{
 fn name(&self)->&'static str{"key-nav-fixture"}
 fn owner_c3_pointer_supported(&self)->bool{true}
 fn owner_c3_key_nav_supported(&self,b:[f64;4])->bool{self.support&&b==[0.,0.,1280.,800.]}
 fn owner_c3_key_nav_sample(&self,b:[f64;4])->Option<OwnerC3KeyNavSample>{
    if !self.owner_c3_key_nav_supported(b)||!self.focus.get(){return None}
    let n=self.clock.get()+1;self.clock.set(n);
    Some(OwnerC3KeyNavSample{token:"b".repeat(64),global_only:self.global.get(),observed_mono_ns:n})
 }
 fn owner_c3_arm_key_nav(&mut self,b:[f64;4],r:&NativeC3KeyNav)->bool{
    self.armed=self.owner_c3_key_nav_sample(b).is_some_and(|s|s.token==r.token&&s.global_only==r.global_only&&s.observed_mono_ns>=r.observed_mono_ns);self.armed
 }
 fn take_owner_c3_key_nav_receipt(&mut self)->Option<OwnerC3KeyNavReceipt>{self.receipt.take()}
 fn owner_c3_window_keyboard_supported(&self,b:[f64;4])->bool{self.window&&self.owner_c3_key_nav_supported(b)}
 fn owner_c3_arm_scope_keyboard(&mut self,b:[f64;4])->bool{self.armed=self.owner_c3_window_keyboard_supported(b);self.armed}
 fn take_owner_c3_window_type_receipt(&mut self)->Option<OwnerC3WindowTypeReceipt>{self.type_receipt.take()}
 fn post(&mut self,e:&[PlannedEvent],m:Mode,t:Option<TargetBinding>)->Result<&'static str,String>{
    self.receipt=None;self.type_receipt=None;
    if !std::mem::take(&mut self.armed){return Err("fixture not armed".into())}
    let r=self.inner.post(e,m,t);self.clock.set(self.clock.get()+10);
    if r.is_ok()&&self.return_receipt.get(){
        if let [PlannedEvent::Unicode{text}]=e{self.type_receipt=Some(OwnerC3WindowTypeReceipt{v:1,char_count:text.chars().count() as u16,release_known:true});}
        else {let ks:Vec<String>=e.iter().filter_map(|e|match e{PlannedEvent::KeyDown{key}=>Some(key.clone()),_=>None}).collect();
            self.receipt=Some(OwnerC3KeyNavReceipt{v:1,key_pairs:ks.len() as u8,keys:ks,release_known:true});}
    }
    r
 }
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_receipt_supported(&self)->bool{true}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.armed=false;self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{self.armed=false;self.inner.let_go()}
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn send(t:&mut MemTransport,kind:&str,data:Value){t.send_text(json!({"type":kind,"id":"evt","session":"key-nav-fixture","ts":1.0,"data":data}).to_string()).unwrap()}
struct F{c:Client<MemTransport>,b:MemTransport,h:FakeHandles,single:Rc<Cell<bool>>,focus:Rc<Cell<bool>>,global:Rc<Cell<bool>>,return_receipt:Rc<Cell<bool>>,clock:Rc<Cell<u64>>,meta:Value}
impl F{
 fn new(reviewed:bool,supported:bool,single_display:bool)->Self{Self::new_window(reviewed,supported,single_display,false)}
 fn new_window(reviewed:bool,supported:bool,single_display:bool,window:bool)->Self{
    let(a,mut b)=mem_pair();let(mut backs,h)=fakes::backends(None);
    let clock=Rc::new(Cell::new(1000));let single=Rc::new(Cell::new(single_display));let focus=Rc::new(Cell::new(true));
    let global=Rc::new(Cell::new(false));let rr=Rc::new(Cell::new(true));
    backs.capture=Box::new(Screen{inner:backs.capture,meta:None,clock:clock.clone(),single:single.clone()});
    backs.input=Box::new(KeyInput{inner:backs.input,support:supported,clock:clock.clone(),focus:focus.clone(),global:global.clone(),armed:false,receipt:None,type_receipt:None,window,return_receipt:rr.clone()});
    let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());cfg.mode=Mode::Drive;
    cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());cfg.c2_focus=!window;cfg.c3_goal=true;cfg.c3_key_nav=reviewed;
    let mut c=Client::new(cfg,a,backs);
    let t=thread::spawn(move||{let r=recv(&mut b);let caps=r["data"]["capabilities"].as_array().unwrap();
        assert_eq!(caps.iter().any(|x|x=="kouwen.c3.keyboard-nav.v1"),reviewed&&supported&&single_display);
        assert_eq!(caps.iter().any(|x|x=="kouwen.c3.desktop-keyboard.v1"),reviewed&&supported&&single_display&&window);
        let nonce=r["data"]["owner_nonce"].as_str().unwrap();send(&mut b,"session.created",json!({"session":"key-nav-fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce)}));b});
    c.start(T).unwrap();let b=t.join().unwrap();
    let mut f=Self{c,b,h,single,focus,global,return_receipt:rr,clock,meta:Value::Null};
    f.capture();send(&mut f.b,"task.updated",json!({"task_id":4,"state":"active","title":"fixture"}));f.c.pump(T).unwrap();f
 }
 fn capture(&mut self){assert!(self.c.capture_once().unwrap());loop{let r=recv(&mut self.b);if r["type"]=="media.frame.meta"{self.meta=r["data"].clone();break}}}
 fn proof(&self)->Value{self.meta["kouwen_key_nav"].clone()}
 fn item(&self,line:&str,p:Option<Value>)->Value{
    let seq=p.as_ref().map_or_else(||self.meta["seq"].clone(),|p|p["frame_seq"].clone());
    let mut item=json!({"cmd_id":"key-nav","line":line,"seq":seq,"frame_seq":seq,"mode":"drive"});
    if let Some(p)=p{item["kouwen_key_nav"]=p}item
 }
 fn run(&mut self,item:Value)->Value{
    send(&mut self.b,"computer.commands",json!({"cmds":[item]}));self.c.pump(T).unwrap();
    loop{let r=recv(&mut self.b);if r["type"]=="computer.command.results"{return r["data"]["results"][0].clone()}}
 }
 fn deny(&mut self,item:Value){let count=self.h.posted.borrow().len();assert_eq!(self.run(item)["ok"],false);assert_eq!(self.h.posted.borrow().len(),count)}
}
#[test]fn exact_v2_nav_review_not_v1_or_unknown_or_c2(){
 use freefall_client_core::app_wire::{DirectReview,ReviewedActionProfile};
 let v=json!({"receiver":{"provider":"deepseek-direct","provider_name":"deepseek:deepseek-flash","endpoint":"https://api.deepseek.com/chat/completions",
   "configuration":"0af210d5c57c5ecff42fe5c5cc3bf9eb48040623351d58cda654de17479c44f3","owner_generation":2},
   "scope_revision":8,"screen":"selected-display","input":"selected-display","target_signature":sig(),"action_profile":"c3-goal-v2-nav"});
 let r:DirectReview=serde_json::from_value(v.clone()).unwrap();assert!(r.valid()&&r.matches_mode(Mode::Drive,None));assert_eq!(r.action_profile,Some(ReviewedActionProfile::C3GoalV2Nav));
 assert_eq!(serde_json::to_value(r).unwrap(),v);
 let mut bad=v.clone();bad["c2_focus"]=json!(true);assert!(!serde_json::from_value::<DirectReview>(bad).unwrap().valid());
 let mut bad=v.clone();bad["input"]=json!("none");assert!(!serde_json::from_value::<DirectReview>(bad).unwrap().valid());
 let mut bad=v;bad["action_profile"]=json!("c3-goal-v3");assert!(serde_json::from_value::<DirectReview>(bad).is_err());
}
#[test]fn actual_nav_frame_sidecar_original_queue_ack_checked_counts_and_freshness(){
 let mut f=F::new(true,true,true);let p=f.proof();assert!(!p.is_null());
 assert_eq!(p["frame_seq"],f.meta["seq"]);assert_eq!(p["target_signature"],sig());
 assert!(p["observed_mono_ns"].as_u64().unwrap()>=f.meta["kouwen_geometry"]["captured_mono_ns"].as_u64().unwrap());
 let r=f.run(f.item("press option+tab",Some(p.clone())));
 assert_eq!(r["ok"],true,"{r:?}");
 assert_eq!(r["observed"]["kouwen_c3_key_nav"],json!({"v":1,"keys":["option","tab"],"key_pairs":2,"release_known":true}));
 assert!(r["kouwen_command_clock"]["mono_ns"].as_u64().unwrap()>p["observed_mono_ns"].as_u64().unwrap());
 f.deny(f.item("press tab",Some(p))); // consumed exact frame
 assert!(f.h.held.borrow().is_empty());f.capture();
 let p=f.proof();let r=f.run(f.item("press control+l",Some(p)));assert_eq!(r["ok"],true,"{r:?}");
}
#[test]fn unknown_or_changed_focus_stale_multidisplay_profile_and_nonnav_inputs_fail_closed(){
 let mut f=F::new(true,true,true);let p=f.proof();
 for line in ["press return","press control+v","press option+f4","press control+a","press ctrl+l","type secret","hold cmd","open Browser","click 100 100 left"]{f.deny(f.item(line,Some(p.clone())))}
 for field in ["token","target_signature","clock_ref"]{let mut bad=p.clone();bad[field]=json!("d".repeat(64));f.deny(f.item("press tab",Some(bad)))}
 let mut bad=p.clone();bad["extra"]=json!(true);
 assert!(serde_json::from_value::<NativeC3KeyNav>(bad).is_err()); // malformed typed wire
 let mut item=f.item("press tab",Some(p.clone()));item["target"]=json!({"x":1,"y":1});f.deny(item);
 let mut item=f.item("press tab",Some(p.clone()));item["confirmed"]=json!(true);f.deny(item);
 f.deny(f.item("press tab",None));
 f.focus.set(false);f.deny(f.item("press tab",Some(p.clone())));f.focus.set(true);
 f.single.set(false);f.deny(f.item("press tab",Some(p.clone())));f.single.set(true);
 f.clock.set(f.clock.get()+3_000_000_001);f.deny(f.item("press tab",Some(p)));
 f.global.set(true);f.capture();let p=f.proof();assert_eq!(p["global_only"],true);
 f.deny(f.item("press tab",Some(p.clone())));assert_eq!(f.run(f.item("press cmd",Some(p)))["ok"],true);
 for (r,s,d) in [(false,true,true),(true,false,true),(true,true,false)]{let mut f=F::new(r,s,d);assert!(f.proof().is_null());f.deny(f.item("press cmd",None));}
}
#[test]fn missing_native_receipt_and_stop_never_claim_nav_success(){
 let mut f=F::new(true,true,true);f.return_receipt.set(false);let p=f.proof();
 let r=f.run(f.item("press tab",Some(p)));assert_eq!(r["ok"],false);assert!(f.h.held.borrow().is_empty());
 f.capture();let p=f.proof();f.c.stop_owner().unwrap();f.deny(f.item("press cmd",Some(p)));
}

#[test]fn actual_scope_type_and_return_receipts_without_any_focus_sample(){
 let mut f=F::new_window(true,true,true,true);assert!(f.proof().is_null());
 f.focus.set(false); // no app/OS focus proof needed, actual frame and scope only
 *f.h.ax_fail.borrow_mut()=Some("AX fixture deliberately unavailable".into());
 let current=f.item("type fixture",None);let r=f.run(current.clone());assert_eq!(r["ok"],true,"{r:?}");
 assert_eq!(r["observed"]["kouwen_c3_window_type"],json!({"v":1,"char_count":7,"release_known":true}));
 f.deny(current); // consumed source frame cannot replay
 f.capture();assert!(f.proof().is_null());let r=f.run(f.item("press return",None));assert_eq!(r["ok"],true,"{r:?}");
 assert_eq!(r["observed"]["kouwen_c3_key_nav"],json!({"v":1,"keys":["return"],"key_pairs":1,"release_known":true}));
 f.capture();f.deny(f.item("press control+v",None));f.deny(f.item("hold cmd",None));
 f.deny(f.item(&format!("type {}","x".repeat(129)),None));
 f.return_receipt.set(false);let r=f.run(f.item("type fixture",None));assert_eq!(r["ok"],false);
 assert!(f.h.ax_reads.borrow().is_empty());
 assert!(f.h.held.borrow().is_empty());
}

#[test]fn scope_keyboard_still_requires_reviewed_frame_and_no_known_protected_surfaces(){
 let mut f=F::new_window(true,true,true,true);f.focus.set(false);
 let mut fake=f.item("type fixture",None);fake["confirmed"]=json!(true);f.deny(fake);
 f.h.password_managers.borrow_mut().push([0.,0.,100.,100.]);
 let r=f.run(f.item("type fixture",None));assert_eq!(r["ok"],false);
 assert!(f.h.posted.borrow().is_empty());
 assert!(f.h.ax_reads.borrow().is_empty());
 f.h.password_managers.borrow_mut().clear();
 f.capture();let r=f.run(f.item("type fixture",None));assert_eq!(r["ok"],true,"{r:?}");
 assert!(f.h.ax_reads.borrow().is_empty());
 f.capture();f.clock.set(f.clock.get()+3_000_000_001);f.deny(f.item("press return",None));
 f.capture();f.c.stop_owner().unwrap();f.deny(f.item("type fixture",None));
}

#[test]fn scope_keyboard_accepts_only_exact_equivalent_key_spellings(){
 let mut f=F::new_window(true,true,true,true);f.focus.set(false);
 for line in ["press Ctrl+V","press Enter now","press c t r l+l","press Alt+F4","press Enter,","press Super then Tab"]{
   f.deny(f.item(line,None));
 }
 for (line,expected) in [("press Ctrl+L",vec!["control","l"]),("press Enter",vec!["return"]),
                         ("press Super",vec!["cmd"]),("press Alt+Tab",vec!["option","tab"])]{
   f.capture();let r=f.run(f.item(line,None));assert_eq!(r["ok"],true,"{line}: {r:?}");
   assert_eq!(r["observed"]["kouwen_c3_key_nav"]["keys"],json!(expected));
 }
 assert!(f.h.ax_reads.borrow().is_empty());assert!(f.h.held.borrow().is_empty());
}
