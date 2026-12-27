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
use freefall_client_core::{privacy::{CapturePlan,TargetBinding},protocol::WireCommand,session::NativeEffects};use serde_json::Value;
fn submission_receipt(s:AppSubmission)->Result<Value,String>{match s{
 AppSubmission::Submitted{id,display}=>Ok(serde_json::json!({"via":"gio-submitted","open":"app","opened_app":display,"registered_id":id,"submission_only":true})),
 AppSubmission::Refused=>Err("native application request refused".into()),
 AppSubmission::Unavailable=>Err("registered app unavailable or ambiguous".into()),
}}
/// Actual desktop renderer owns geometry and display receipt.
pub trait DesktopInk{fn supports(&self,cmd:&WireCommand)->bool;fn submit(&mut self,cmd:&WireCommand,seq:u32,plan:&CapturePlan,size:[u32;2])->Result<Value,String>;fn clear(&mut self);}
pub struct LinuxEffects{active:bool,frames:VecDeque<(u32,CapturePlan,[u32;2])>,ink:Option<Box<dyn DesktopInk>>}
impl LinuxEffects{pub fn new(ink:Option<Box<dyn DesktopInk>>)->Self{Self{active:true,frames:VecDeque::new(),ink}}}
impl NativeEffects for LinuxEffects{
 fn frame(&mut self,seq:u32,plan:&CapturePlan,size:[u32;2]){if self.active{if self.frames.back().is_some_and(|(_,p,s)|p!=plan||s!=&size){self.frames.clear();self.clear()}self.frames.push_back((seq,plan.clone(),size));while self.frames.len()>16{self.frames.pop_front();}}}
 fn frame_lost(&mut self){self.frames.clear();self.clear();}
 fn open(&mut self,name:&str,binding:Option<TargetBinding>,_activate:bool)->Result<Value,String>{if !self.active{return Err("owner stopped".into())}if binding.is_some(){return Err("native application activation requires observing the same bound instance".into())}submission_receipt(launch_registered(name))}
 fn supports_draw(&self,c:&WireCommand)->bool{self.ink.as_ref().is_some_and(|i|i.supports(c))}
 fn draw(&mut self,c:&WireCommand)->Option<Result<Value,String>>{let ink=self.ink.as_mut()?;if !ink.supports(c){return None}Some((||{if !self.active{return Err("owner stopped".into())}let origin=c.frame_seq.or(c.seq).ok_or("no_frame_mapping")?;let(seq,plan,size)=self.frames.iter().find(|(seq,_,_)|*seq==origin).ok_or("stale_target")?;ink.submit(c,*seq,plan,*size)})())}
 fn clear(&mut self){if let Some(i)=self.ink.as_mut(){i.clear()}}
 fn stop(&mut self){self.active=false;self.frame_lost()}
}
#[cfg(test)]mod tests{use super::*;use serde_json::json;
 #[test]fn submitted_is_receipt_only_not_frontmost(){let r=submission_receipt(AppSubmission::Submitted{id:"org.demo.App.desktop".into(),display:"Demo".into()}).unwrap();assert_eq!(r,json!({"via":"gio-submitted","open":"app","opened_app":"Demo","registered_id":"org.demo.App.desktop","submission_only":true}));assert!(submission_receipt(AppSubmission::Refused).is_err());assert!(submission_receipt(AppSubmission::Unavailable).is_err());}
 #[test]fn exact_id_before_name_and_ambiguity_refuses(){let v=vec![Entry{id:"one.desktop".into(),name:"Browser".into(),display:"Browser".into(),item:1},Entry{id:"two.desktop".into(),name:"Browser".into(),display:"Browser".into(),item:2}];assert_eq!(choose("ONE.DESKTOP",&v).unwrap().item,1);assert!(choose("Browser",&v).is_none());assert!(choose("",&v).is_none());assert!(choose("/tmp/new.desktop",&v).is_none());}
 #[test]fn no_renderer_no_draw_capability(){let e=LinuxEffects::new(None);let c:WireCommand=serde_json::from_value(json!({"cmd_id":"x","line":"circle 20 20 5","frame_seq":1})).unwrap();assert!(!e.supports_draw(&c));}
 struct Ink(std::rc::Rc<std::cell::Cell<u32>>);impl DesktopInk for Ink{fn supports(&self,_:&WireCommand)->bool{true}fn submit(&mut self,_:&WireCommand,_:u32,_:&CapturePlan,_:[u32;2])->Result<Value,String>{self.0.set(self.0.get()+1);Ok(json!({"via":"fixture-ink"}))}fn clear(&mut self){}}
 #[test]fn draw_matches_native_frame_and_stop(){let count=std::rc::Rc::new(std::cell::Cell::new(0));let mut e=LinuxEffects::new(Some(Box::new(Ink(count.clone()))));let p=CapturePlan{region:[-100.,0.,100.,100.],keep:None,hide:vec![],windows:None,target_pid:None,hide_password_managers:true};let c:WireCommand=serde_json::from_value(json!({"cmd_id":"x","line":"circle 20 20 5","frame_seq":1})).unwrap();e.frame(1,&p,[100,100]);assert!(e.draw(&c).unwrap().is_ok());e.frame(2,&p,[100,100]);assert!(e.draw(&c).unwrap().is_ok());let mut moved=p.clone();moved.region[0]+=1.;e.frame(3,&moved,[100,100]);assert!(e.draw(&c).unwrap().is_err());e.stop();assert!(e.draw(&c).unwrap().is_err());assert_eq!(count.get(),2);}
}
