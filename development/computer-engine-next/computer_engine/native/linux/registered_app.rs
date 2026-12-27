//! GIO registry, native submission, no second input or capture path.
use std::ffi::{c_void,c_char,CStr};use std::{ptr,collections::VecDeque};
#[repr(C)]struct List{data:*mut c_void,next:*mut List,prev:*mut List}
#[link(name="libgio-2.0.so.0",kind="dylib",modifiers="+verbatim")]unsafe extern "C"{fn g_app_info_get_all()->*mut List;fn g_app_info_get_id(a:*mut c_void)->*const c_char;fn g_app_info_get_name(a:*mut c_void)->*const c_char;fn g_app_info_get_display_name(a:*mut c_void)->*const c_char;fn g_app_info_should_show(a:*mut c_void)->i32;fn g_app_info_launch(a:*mut c_void,files:*mut List,context:*mut c_void,error:*mut *mut c_void)->i32;}
#[link(name="libglib-2.0.so.0",kind="dylib",modifiers="+verbatim")]unsafe extern "C"{fn g_list_free_full(l:*mut List,free:unsafe extern "C" fn(*mut c_void));fn g_error_free(error:*mut c_void);}
#[link(name="libgobject-2.0.so.0",kind="dylib",modifiers="+verbatim")]unsafe extern "C"{fn g_object_unref(obj:*mut c_void);}
struct Entries(*mut List);impl Drop for Entries{fn drop(&mut self){unsafe{g_list_free_full(self.0,g_object_unref)}}}
fn s(p:*const c_char)->String{if p.is_null(){String::new()}else{unsafe{CStr::from_ptr(p)}.to_string_lossy().into_owned()}}
fn norm(s:&str)->String{s.split_whitespace().collect::<Vec<_>>().join(" ").to_lowercase()}
#[derive(Debug,Clone)]struct Entry<T>{id:String,name:String,display:String,item:T}
fn choose<'a,T>(key:&str,entries:&'a [Entry<T>])->Option<&'a Entry<T>>{let key=norm(key);if key.is_empty(){return None}let mut by_id=entries.iter().filter(|e|norm(&e.id)==key);if let Some(e)=by_id.next(){return by_id.next().is_none().then_some(e)}let mut matches=entries.iter().filter(|e|[&e.name,&e.display].iter().any(|n|norm(n)==key));let e=matches.next()?;matches.next().is_none().then_some(e)}
#[derive(Debug,PartialEq,Eq)]pub enum AppSubmission{Submitted{id:String,display:String},Unavailable,Refused}
pub fn launch_registered(key:&str)->AppSubmission{let list=Entries(unsafe{g_app_info_get_all()});let mut p=list.0;let mut entries=Vec::new();while !p.is_null(){unsafe{let a=(*p).data;if !a.is_null()&&g_app_info_should_show(a)!=0{let id=s(g_app_info_get_id(a));if !id.is_empty(){entries.push(Entry{id,name:s(g_app_info_get_name(a)),display:s(g_app_info_get_display_name(a)),item:a});}}p=(*p).next;}}
let Some(e)=choose(key,&entries)else{return AppSubmission::Unavailable};let mut error=ptr::null_mut();let ok=unsafe{g_app_info_launch(e.item,ptr::null_mut(),ptr::null_mut(),&mut error)}!=0;if !error.is_null(){unsafe{g_error_free(error)}}if ok{AppSubmission::Submitted{id:e.id.clone(),display:if e.display.is_empty(){e.name.clone()}else{e.display.clone()}}}else{AppSubmission::Refused}}
use freefall_client_core::{privacy::{CapturePlan,TargetBinding},protocol::{WireCommand,AxElement,brain::InkDraw},session::{NativeEffects,GuideTarget}};use serde_json::{Value,json};
use freefall_lines::commands::{self,Parsed,Elements};
fn submission_receipt(s:AppSubmission)->Result<Value,String>{match s{
 AppSubmission::Submitted{id,display}=>Ok(serde_json::json!({"via":"gio-submitted","open":"app","opened_app":display,"registered_id":id,"submission_only":true})),
 AppSubmission::Refused=>Err("native application request refused".into()),
 AppSubmission::Unavailable=>Err("registered app unavailable or ambiguous".into()),
}}
/// Actual desktop renderer owns geometry and display receipt.
pub trait DesktopInk{fn supports(&self,cmd:&WireCommand)->bool;fn submit(&mut self,cmd:&WireCommand,seq:u32,plan:&CapturePlan,size:[u32;2])->Result<Value,String>;fn legacy(&mut self,_:&InkDraw,_:u32,_:&CapturePlan,_:[u32;2])->Result<(),String>{Err("legacy drawing renderer unavailable".into())}fn clear(&mut self);}
pub struct LinuxEffects{active:bool,frames:VecDeque<(u32,CapturePlan,[u32;2])>,ink:Option<Box<dyn DesktopInk>>,guide:Vec<GuideTarget>,secure:Vec<[f64;4]>}
impl LinuxEffects{pub fn new(ink:Option<Box<dyn DesktopInk>>)->Self{Self{active:true,frames:VecDeque::new(),ink,guide:vec![],secure:vec![]}}}
fn contains(r:[f64;4],p:[f64;2])->bool{r.into_iter().all(f64::is_finite)&&r[2]>0.&&r[3]>0.&&p[0]>=r[0]&&p[1]>=r[1]&&p[0]<r[0]+r[2]&&p[1]<r[1]+r[3]}
fn intersects(a:[f64;4],b:[f64;4])->bool{a[0]<b[0]+b[2]&&b[0]<a[0]+a[2]&&a[1]<b[1]+b[3]&&b[1]<a[1]+a[3]}
fn project_guide(plan:&CapturePlan,size:[u32;2],p:[f64;2])->Option<[f64;2]>{
 let [w,h]=size.map(f64::from);let [x,y,rw,rh]=plan.region;
 if w<=0.||h<=0.||!plan.region.into_iter().all(f64::is_finite)||!p.into_iter().all(f64::is_finite)||rw<=0.||rh<=0.||p[0]<0.||p[1]<0.||p[0]>=w||p[1]>=h{return None}
 let global=[x+p[0]*rw/w,y+p[1]*rh/h];if !contains(plan.region,global)||plan.keep.as_ref().is_some_and(|keep|!keep.iter().any(|r|contains(*r,global)))||plan.hide.iter().any(|r|contains(*r,global)){return None}
 Some(global)
}
fn is_point(c:&WireCommand)->bool{c.line.split_whitespace().next()==Some("point")&&c.line.split_whitespace().nth(1).is_some_and(|v|v.starts_with('#')||v.chars().next().is_some_and(|c|c.is_ascii_digit()||c=='-'))}
impl LinuxEffects{
 fn point(&mut self,seq:u32,p:[f64;2],label:Option<String>)->Result<Value,String>{
  if !self.active{return Err("owner stopped".into())}
  let(_,plan,size)=self.frames.back().filter(|(current,_,_)|*current==seq).ok_or("stale_target")?;
  let [x,y]=project_guide(plan,*size,p).ok_or("guide outside current scope")?;
  let dx=14.*size[0] as f64/plan.region[2];let dy=14.*size[1] as f64/plan.region[3];let anchor=[p[0]-dx,p[1]-dy,2.*dx,2.*dy];
  if self.secure.iter().any(|r|intersects(anchor,*r)){return Err("draw_secure_field".into())}
  self.guide.clear();self.guide.push(GuideTarget{x,y,frame_seq:seq,label:label.filter(|s|!s.is_empty())});
  Ok(json!({"via":"native-guide","submitted":true}))
 }
}
impl NativeEffects for LinuxEffects{
 fn drawing_available(&self)->bool{self.active&&self.ink.is_some()}
 fn take_guide_targets(&mut self)->Vec<GuideTarget>{std::mem::take(&mut self.guide)}
 fn frame_elements(&mut self,seq:u32,els:&[AxElement],_size:[u32;2]){if self.frames.back().is_some_and(|(current,_,_)|*current==seq){self.secure=els.iter().filter(|e|e.role==freefall_client_core::privacy::SECURE_ROLE).map(|e|[e.x as f64,e.y as f64,e.w as f64,e.h as f64]).collect();}}
 fn legacy_ink(&mut self,event:&InkDraw)->Result<(),String>{
  if !self.active{return Err("owner stopped".into())}
  let(seq,plan,size)=self.frames.back().ok_or("no_frame_mapping")?;
  self.ink.as_mut().ok_or("native drawing renderer unavailable (X11 has no current overlay)")?.legacy(event,*seq,plan,*size)
 }
 fn draw_element(&mut self,c:&WireCommand,source:&AxElement,current:&AxElement,seq:u32)->Option<Result<Value,String>>{
  if !is_point(c){return self.draw(c)}
  Some((||{
   if current.role==freefall_client_core::privacy::SECURE_ROLE{return Err("draw_secure_field".into())}
   let(_,_,size)=self.frames.back().filter(|(s,_,_)|*s==seq).ok_or("stale_target")?;
   let reference=c.element.as_ref().ok_or("no element table")?;
   let table=Elements{table:json!(reference.table),items:std::collections::BTreeMap::from([(reference.n as i64,serde_json::to_value(source).map_err(|e|e.to_string())?)])};
   let command=match commands::parse_line(&c.line,Some(size[0] as i64),Some(size[1] as i64),0,Some(&table),true){Some(Parsed::Command(k)) if k.verb=="el_point"=>k,Some(Parsed::Rejected(r))=>return Err(r.reason),_=>return Err("invalid point element".into())};
   let label=command.args.get("label").and_then(Value::as_str).map(str::to_owned);
   let p=[current.x as f64+current.w as f64/2.,current.y as f64+current.h as f64/2.];
   // Original PortalDraw lease is full monitor only; do not fake a private
   // element outline. The actual App companion receives just a GuideTarget.
   self.point(seq,p,label)
  })())
 }
 fn frame(&mut self,seq:u32,plan:&CapturePlan,size:[u32;2]){if self.active{self.secure.clear();if self.frames.back().is_some_and(|(_,p,s)|p!=plan||s!=&size){self.frames.clear();self.clear()}self.frames.push_back((seq,plan.clone(),size));while self.frames.len()>16{self.frames.pop_front();}}}
 fn frame_lost(&mut self){self.frames.clear();self.guide.clear();self.secure.clear();self.clear();}
 fn open(&mut self,name:&str,binding:Option<TargetBinding>,_activate:bool)->Result<Value,String>{if !self.active{return Err("owner stopped".into())}if binding.is_some(){return Err("native application activation requires observing the same bound instance".into())}submission_receipt(launch_registered(name))}
 fn supports_draw(&self,c:&WireCommand)->bool{is_point(c)||self.ink.as_ref().is_some_and(|i|i.supports(c))}
 fn draw(&mut self,c:&WireCommand)->Option<Result<Value,String>>{
 if is_point(c){return Some((||{
  let seq=c.frame_seq.or(c.seq).ok_or("no_frame_mapping")?;
  let(_,_,size)=self.frames.back().filter(|(s,_,_)|*s==seq).ok_or("stale_target")?;
  match commands::parse_line(&c.line,Some(size[0] as i64),Some(size[1] as i64),0,None,true){
   Some(Parsed::Command(k)) if k.verb=="point_at"=>self.point(seq,[k.args["x"].as_f64().unwrap_or(f64::NAN),k.args["y"].as_f64().unwrap_or(f64::NAN)],k.args.get("label").and_then(Value::as_str).map(str::to_owned)),
   Some(Parsed::Rejected(r))=>Err(r.reason),_=>Err("point requires current coordinate or element".into())
  }
 })())}
 let ink=self.ink.as_mut()?;if !ink.supports(c){return None}Some((||{if !self.active{return Err("owner stopped".into())}let origin=c.frame_seq.or(c.seq).ok_or("no_frame_mapping")?;let(seq,plan,size)=self.frames.iter().find(|(seq,_,_)|*seq==origin).ok_or("stale_target")?;ink.submit(c,*seq,plan,*size)})())}
 fn clear(&mut self){if let Some(i)=self.ink.as_mut(){i.clear()}}
 fn stop(&mut self){self.active=false;self.frame_lost()}
}
#[cfg(test)]mod tests{use super::*;use serde_json::json;
 #[test]fn submitted_is_receipt_only_not_frontmost(){let r=submission_receipt(AppSubmission::Submitted{id:"org.demo.App.desktop".into(),display:"Demo".into()}).unwrap();assert_eq!(r,json!({"via":"gio-submitted","open":"app","opened_app":"Demo","registered_id":"org.demo.App.desktop","submission_only":true}));assert!(submission_receipt(AppSubmission::Refused).is_err());assert!(submission_receipt(AppSubmission::Unavailable).is_err());}
 #[test]fn exact_id_before_name_and_ambiguity_refuses(){let v=vec![Entry{id:"one.desktop".into(),name:"Browser".into(),display:"Browser".into(),item:1},Entry{id:"two.desktop".into(),name:"Browser".into(),display:"Browser".into(),item:2}];assert_eq!(choose("ONE.DESKTOP",&v).unwrap().item,1);assert!(choose("Browser",&v).is_none());assert!(choose("",&v).is_none());assert!(choose("/tmp/new.desktop",&v).is_none());}
 #[test]fn no_renderer_no_draw_capability(){let e=LinuxEffects::new(None);let c:WireCommand=serde_json::from_value(json!({"cmd_id":"x","line":"circle 20 20 5","frame_seq":1})).unwrap();assert!(!e.supports_draw(&c));}
 struct Ink(std::rc::Rc<std::cell::Cell<u32>>);impl DesktopInk for Ink{fn supports(&self,_:&WireCommand)->bool{true}fn submit(&mut self,_:&WireCommand,_:u32,_:&CapturePlan,_:[u32;2])->Result<Value,String>{self.0.set(self.0.get()+1);Ok(json!({"via":"fixture-ink"}))}fn clear(&mut self){}}
 #[test]fn legacy_and_guide_use_existing_owner_current_frame(){
  use std::{rc::Rc,cell::RefCell};use freefall_client_core::protocol::brain::InkShape;
  struct Legacy(Rc<RefCell<Vec<(u32,InkShape,u64)>>>);impl DesktopInk for Legacy{
   fn supports(&self,_:&WireCommand)->bool{false}
   fn submit(&mut self,_:&WireCommand,_:u32,_:&CapturePlan,_:[u32;2])->Result<Value,String>{panic!("no input or command result for legacy")}
   fn legacy(&mut self,event:&InkDraw,seq:u32,_:&CapturePlan,_:[u32;2])->Result<(),String>{self.0.borrow_mut().push((seq,event.shape,event.ttl_ms.unwrap_or(1200)));Ok(())}
   fn clear(&mut self){}
  }
  let seen=Rc::new(RefCell::new(vec![]));let mut e=LinuxEffects::new(Some(Box::new(Legacy(seen.clone()))));
  let ink:InkDraw=serde_json::from_value(json!({"shape":"circle","params":{"x":20,"y":20,"r":5}})).unwrap();
  assert!(e.legacy_ink(&ink).is_err());let p=CapturePlan{region:[-100.,0.,100.,100.],keep:Some(vec![[-90.,10.,80.,80.]]),hide:vec![[-70.,5.,10.,80.]],windows:None,target_pid:Some(2),hide_password_managers:true};
  e.frame(5,&p,[50,50]);e.frame(6,&p,[50,50]);e.legacy_ink(&ink).unwrap();assert_eq!(*seen.borrow(),vec![(6,InkShape::Circle,1200)]);
  let wire=|seq,x|serde_json::from_value::<WireCommand>(json!({"cmd_id":"point","line":format!("point {x} 20"),"frame_seq":seq})).unwrap();
  assert!(e.draw(&wire(5,25)).unwrap().is_err());assert!(e.draw(&wire(6,16)).unwrap().is_err());assert!(e.draw(&wire(6,25)).unwrap().is_ok());
  let targets=e.take_guide_targets();assert_eq!(targets.len(),1);assert_eq!([targets[0].x,targets[0].y],[-50.,40.]);
  let source=AxElement{n:Some(2),role:"button".into(),title:Some("Save".into()),x:23,y:15,w:4,h:10,..Default::default()};
  let element:WireCommand=serde_json::from_value(json!({"cmd_id":"element","line":"point #2","frame_seq":6,"element":{"table":"table","n":2}})).unwrap();
  let mut current=source.clone();current.x=26;assert!(e.draw_element(&element,&source,&current,6).unwrap().is_ok());let target=e.take_guide_targets().pop().unwrap();assert_eq!([target.x,target.y],[-44.,40.]);assert_eq!(target.label.as_deref(),Some("Save"));
  current.role=freefall_client_core::privacy::SECURE_ROLE.into();assert!(e.draw_element(&element,&source,&current,6).unwrap().is_err());
  e.stop();assert!(e.legacy_ink(&ink).is_err());assert!(e.take_guide_targets().is_empty());
 }
 #[test]fn draw_matches_native_frame_and_stop(){let count=std::rc::Rc::new(std::cell::Cell::new(0));let mut e=LinuxEffects::new(Some(Box::new(Ink(count.clone()))));let p=CapturePlan{region:[-100.,0.,100.,100.],keep:None,hide:vec![],windows:None,target_pid:None,hide_password_managers:true};let c:WireCommand=serde_json::from_value(json!({"cmd_id":"x","line":"circle 20 20 5","frame_seq":1})).unwrap();e.frame(1,&p,[100,100]);assert!(e.draw(&c).unwrap().is_ok());e.frame(2,&p,[100,100]);assert!(e.draw(&c).unwrap().is_ok());let mut moved=p.clone();moved.region[0]+=1.;e.frame(3,&moved,[100,100]);assert!(e.draw(&c).unwrap().is_err());e.stop();assert!(e.draw(&c).unwrap().is_err());assert_eq!(count.get(),2);}
}
