//! Windows application submission and independent foreground verification.
use std::time::{Duration,Instant};
#[derive(Clone,Debug,PartialEq,Eq)] pub struct Window{pub handle:isize,pub pid:u32,pub creation:u64}
#[derive(Clone,Debug,PartialEq,Eq)]pub enum ResultState{Active(Window),Launched(Window),Submitted,Refused,Unavailable,Cancelled}
pub trait RegisteredApps{
 type App;
 fn resolve(&self,key:&str)->Option<Self::App>;
 fn windows(&self,app:&Self::App)->Vec<Window>;
 fn foreground(&self)->Option<Window>;
 fn activate(&mut self,app:&Self::App,target:&Window)->bool;
 fn launch(&mut self,app:&Self::App)->bool;
}
pub fn open<B:RegisteredApps>(backend:&mut B,key:&str,timeout:Duration)->ResultState{open_interruptible(backend,key,timeout,||false)}
pub fn open_interruptible<B:RegisteredApps>(backend:&mut B,key:&str,timeout:Duration,stop:impl Fn()->bool)->ResultState{
 if stop(){return ResultState::Cancelled}
 let Some(app)=backend.resolve(key)else{return ResultState::Unavailable};
 if stop(){return ResultState::Cancelled}
 let existing=backend.windows(&app);
 if let Some(active)=backend.foreground().filter(|w|existing.contains(w)){return ResultState::Active(active)}
 let target=existing.first();let launched=target.is_none();
 if stop(){return ResultState::Cancelled}
 let submitted=match target{Some(w)=>backend.activate(&app,w),None=>backend.launch(&app)};
 if !submitted{return ResultState::Refused}
 let deadline=Instant::now().checked_add(timeout).unwrap_or_else(Instant::now);
 loop{
  if stop(){return ResultState::Submitted}
  let visible=backend.windows(&app);
  if let Some(active)=backend.foreground().filter(|w|visible.contains(w)&&target.is_none_or(|t|t==w)){return if launched{ResultState::Launched(active)}else{ResultState::Active(active)}}
  let left=deadline.saturating_duration_since(Instant::now());if left.is_zero(){return ResultState::Submitted}
  std::thread::sleep(left.min(Duration::from_millis(80)));
 }
}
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
 #[test]fn recycled_handle_not_foreground(){let mut f=fixture(vec![w()],Some(Window{creation:43,..w()}),false);assert_eq!(open(&mut f,"known",Duration::ZERO),ResultState::Submitted);}
}
