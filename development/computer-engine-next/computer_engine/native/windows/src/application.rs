//! Windows application submission and independent foreground verification.
use std::time::{Duration,Instant};
#[derive(Clone,Debug,PartialEq,Eq)] pub struct Window{pub handle:isize,pub pid:u32,pub creation:u64}
#[derive(Clone,Debug,PartialEq,Eq)]pub enum ResultState{Active(Window),Launched(Window),Submitted,Refused,Unavailable,Cancelled}
pub trait RegisteredApps{
 type App;
 fn resolve(&self,key:&str)->Option<Self::App>;
 fn windows(&self,app:&Self::App)->Vec<Window>;
 fn foreground(&self)->Option<Window>;
 fn display_name(&self,_:&Self::App)->Option<String>{None}
 fn activate(&mut self,app:&Self::App,target:&Window)->bool;
 fn activate_interruptible(&mut self,app:&Self::App,target:&Window,stop:&dyn Fn()->bool)->bool{!stop()&&self.activate(app,target)}
 fn launch(&mut self,app:&Self::App)->bool;
 #[cfg(feature="owner-effects")]fn open_auxiliary(&mut self,_:&targets::AuxiliaryTarget,_:bool,_:&dyn Fn()->bool)->targets::AuxiliaryOutcome{targets::AuxiliaryOutcome::Unavailable}
}
pub fn open<B:RegisteredApps>(backend:&mut B,key:&str,timeout:Duration)->ResultState{open_interruptible(backend,key,timeout,||false)}
pub fn open_interruptible<B:RegisteredApps>(backend:&mut B,key:&str,timeout:Duration,stop:impl Fn()->bool)->ResultState{
 open_with_receipt(backend,key,timeout,stop).0
}
/// Same exact resolved registration supplies the user-visible actual app name;
/// never re-resolve or use the model's raw input as a verified display name.
pub fn open_with_receipt<B:RegisteredApps>(backend:&mut B,key:&str,timeout:Duration,stop:impl Fn()->bool)->(ResultState,Option<String>){
 if stop(){return (ResultState::Cancelled,None)}
 let Some(app)=backend.resolve(key)else{return (ResultState::Unavailable,None)};
 let display=backend.display_name(&app).filter(|n|!n.is_empty()&&n.chars().count()<=256&&!n.chars().any(char::is_control));
 if stop(){return (ResultState::Cancelled,display)}
 let existing=backend.windows(&app);
 if let Some(active)=backend.foreground().filter(|w|existing.contains(w)){return (ResultState::Active(active),display)}
 let target=existing.first();let launched=target.is_none();
 if stop(){return (ResultState::Cancelled,display)}
 let submitted=match target{Some(w)=>backend.activate_interruptible(&app,w,&stop),None=>backend.launch(&app)};
 if !submitted{return (if stop(){ResultState::Cancelled}else{ResultState::Refused},display)}
 let deadline=Instant::now().checked_add(timeout).unwrap_or_else(Instant::now);
 loop{
  if stop(){return (ResultState::Submitted,display)}
  let visible=backend.windows(&app);
  if let Some(active)=backend.foreground().filter(|w|visible.contains(w)&&target.is_none_or(|t|t==w)){return (if launched{ResultState::Launched(active)}else{ResultState::Active(active)},display)}
  let left=deadline.saturating_duration_since(Instant::now());if left.is_zero(){return (ResultState::Submitted,display)}
  std::thread::sleep(left.min(Duration::from_millis(80)));
 }
}
#[cfg(feature="owner-effects")]pub mod targets;
#[cfg(windows)]pub mod win;
#[cfg(test)]mod tests{
 use super::*;
 struct Fixture{visible:Vec<Window>,active:Option<Window>,activation:bool,launch_count:u8,activate_count:u8}
 impl RegisteredApps for Fixture{
  type App=();fn resolve(&self,k:&str)->Option<()>{(k=="known").then_some(())}
  fn windows(&self,_:&())->Vec<Window>{self.visible.clone()}fn foreground(&self)->Option<Window>{self.active.clone()}
  fn activate(&mut self,_:&(),target:&Window)->bool{self.activate_count+=1;if self.activation{self.active=Some(target.clone())}true}
  fn launch(&mut self,_:&())->bool{self.launch_count+=1;true}
 }
 fn w()->Window{Window{handle:1,pid:9,creation:42}}
 fn fixture(visible:Vec<Window>,active:Option<Window>,activation:bool)->Fixture{Fixture{visible,active,activation,launch_count:0,activate_count:0}}
 #[test]fn verified_existing_window(){let mut f=fixture(vec![w()],None,true);assert_eq!(open(&mut f,"known",Duration::ZERO),ResultState::Active(w()));assert_eq!((f.activate_count,f.launch_count),(1,0));}
 #[test]fn submission_without_readback(){let mut f=fixture(vec![],None,false);assert_eq!(open(&mut f,"known",Duration::ZERO),ResultState::Submitted);assert_eq!(f.launch_count,1);}
 #[test]fn existing_unconfirmed_never_launch_again(){let mut f=fixture(vec![w()],None,false);assert_eq!(open(&mut f,"known",Duration::ZERO),ResultState::Submitted);assert_eq!(f.launch_count,0);}
 #[test]fn stopped_before_native_post(){let mut f=fixture(vec![],None,false);assert_eq!(open_interruptible(&mut f,"known",Duration::ZERO,||true),ResultState::Cancelled);assert_eq!(f.launch_count,0);}
 #[test]fn submitted_restore_interrupted_does_not_launch_or_claim_foreground(){
  use std::cell::Cell;
  struct Restoring<'a>{stopped:&'a Cell<bool>,launches:u32}
  impl RegisteredApps for Restoring<'_>{type App=();fn resolve(&self,_:&str)->Option<()>{Some(())}fn windows(&self,_:&())->Vec<Window>{vec![w()]}fn foreground(&self)->Option<Window>{None}fn display_name(&self,_:&())->Option<String>{Some("Registered app".into())}
   fn activate(&mut self,_:&(),_:&Window)->bool{panic!("must use interruptible activation")}
   fn activate_interruptible(&mut self,_:&(),_:&Window,stop:&dyn Fn()->bool)->bool{assert!(!stop());self.stopped.set(true);true}
   fn launch(&mut self,_:&())->bool{self.launches+=1;true}}
  let stopped=Cell::new(false);let mut app=Restoring{stopped:&stopped,launches:0};let(state,display)=open_with_receipt(&mut app,"model alias",Duration::ZERO,||stopped.get());assert_eq!(state,ResultState::Submitted);assert_eq!(display.as_deref(),Some("Registered app"));assert_eq!(app.launches,0);
 }
 #[test]fn recycled_handle_not_foreground(){let mut f=fixture(vec![w()],Some(Window{creation:43,..w()}),false);assert_eq!(open(&mut f,"known",Duration::ZERO),ResultState::Submitted);}
}
