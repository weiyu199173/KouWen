//! Real upstream Windows WindowInfo/WinProbe identity and UIA secure geometry.
//! Query only IsPassword/IsOffscreen/bounding rect. Never text/name/value.
use super::Rect;
use crate::{application::Window,session_effects::AnchorWindow};
use freefall_windows::win::probe;
use std::mem::ManuallyDrop;
use windows::core::Interface;
use windows::Win32::Foundation::VARIANT_TRUE;
use windows::Win32::System::Com::{CLSCTX_INPROC_SERVER,CoCreateInstance};
use windows::Win32::System::Variant::{VARIANT,VARIANT_0,VARIANT_0_0,VARIANT_0_0_0,VT_BOOL};
use windows::Win32::UI::Accessibility::{CUIAutomation,CUIAutomation8,IUIAutomation,IUIAutomation2,TreeScope_Subtree,UIA_IsPasswordPropertyId};
pub fn windows()->Vec<AnchorWindow>{probe::windows().into_iter().filter(|(_,w)|w.on_screen&&w.owner.pid!=std::process::id()).map(|(hwnd,w)|{let[x,y,width,height]=w.rect;AnchorWindow{window:Window{handle:hwnd,pid:w.owner.pid,creation:w.owner.start_time},rect:Rect{x,y,w:width,h:height}}}).filter(|w|w.rect.valid()).collect()}
pub fn secure_fields(owner:&Window)->Vec<Rect>{
 let Ok(uia):Result<IUIAutomation,_>=(unsafe{CoCreateInstance(&CUIAutomation8,None,CLSCTX_INPROC_SERVER).or_else(|_|CoCreateInstance(&CUIAutomation,None,CLSCTX_INPROC_SERVER))})else{return vec![]};
 if let Ok(timeout)=uia.cast::<IUIAutomation2>(){unsafe{let _=timeout.SetConnectionTimeout(2000);let _=timeout.SetTransactionTimeout(2000);}}
 let truth=VARIANT{Anonymous:VARIANT_0{Anonymous:ManuallyDrop::new(VARIANT_0_0{vt:VT_BOOL,Anonymous:VARIANT_0_0_0{boolVal:VARIANT_TRUE},..Default::default()})}};
 let Ok(condition)= (unsafe{uia.CreatePropertyCondition(UIA_IsPasswordPropertyId,&truth)})else{return vec![]};let mut out=vec![];let mut seen=0;
 for win in windows().into_iter().filter(|w|w.window.pid==owner.pid&&w.window.creation==owner.creation){
  let native=probe::hwnd(win.window.handle);let(pid,core)=probe::owner_of(native);if pid!=owner.pid||probe::start_time(pid)!=Some(owner.creation){continue}
  let Ok(root)=(unsafe{uia.ElementFromHandle(probe::hwnd(core))})else{continue};
  // Root and descendants, actual password property only. No cached values.
  let Ok(fields)=(unsafe{root.FindAll(TreeScope_Subtree,&condition)})else{continue};let count=unsafe{fields.Length()}.unwrap_or(0);
  for i in 0..count{if seen>=3000{return out}seen+=1;let Ok(field)=(unsafe{fields.GetElement(i)})else{continue};if unsafe{field.CurrentIsOffscreen()}.is_ok_and(|v|v.as_bool()){continue}
   if let Ok(r)=unsafe{field.CurrentBoundingRectangle()}{let rect=Rect{x:r.left as f64,y:r.top as f64,w:(r.right-r.left) as f64,h:(r.bottom-r.top) as f64};if rect.valid(){out.push(rect)}}
  }
 }out
}
