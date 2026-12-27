//! Typed local ABI, existing owner task is authoritative. No second listener.
use std::{collections::HashMap,sync::{Arc,atomic::{AtomicBool,Ordering}},panic::{catch_unwind,AssertUnwindSafe},slice,str,sync::{Mutex,OnceLock,mpsc::{self,Sender}},thread,time::{Duration,Instant}};
use crate::{application::{self,ResultState,win::WindowsApps},ink::{Frame,InkSession,Shape,native::NativeOverlay}};
#[repr(C)]pub struct AppResult{pub status:i32,pub handle:isize,pub pid:u32,pub creation:u64}
impl AppResult{fn no(status:i32)->Self{Self{status,handle:0,pid:0,creation:0}}}
impl From<ResultState> for AppResult{fn from(s:ResultState)->Self{match s{ResultState::Active(w)=>Self{status:1,handle:w.handle,pid:w.pid,creation:w.creation},ResultState::Launched(w)=>Self{status:2,handle:w.handle,pid:w.pid,creation:w.creation},ResultState::Submitted=>Self::no(3),ResultState::Refused=>Self::no(4),ResultState::Unavailable=>Self::no(5),ResultState::Cancelled=>Self::no(6)}}}
struct AppJob{key:String,deadline:Instant,cancel:Arc<AtomicBool>,return_to:Sender<AppResult>}
static ACTIVE_APPS:OnceLock<Mutex<HashMap<u64,Arc<AtomicBool>>>>=OnceLock::new();
fn active_apps()->&'static Mutex<HashMap<u64,Arc<AtomicBool>>>{ACTIVE_APPS.get_or_init(||Mutex::new(HashMap::new()))}
static APP_WORKER:OnceLock<Sender<AppJob>>=OnceLock::new();
fn app_worker()->&'static Sender<AppJob>{APP_WORKER.get_or_init(||{let(tx,rx)=mpsc::channel::<AppJob>();thread::spawn(move||{let mut backend=WindowsApps::new().ok();while let Ok(job)=rx.recv(){let out=backend.as_mut().map(|b|AppResult::from(application::open_interruptible(b,&job.key,job.deadline.saturating_duration_since(Instant::now()),||job.cancel.load(Ordering::SeqCst)||Instant::now()>=job.deadline))).unwrap_or_else(||AppResult::no(5));let _=job.return_to.send(out);}});tx})}
unsafe fn bytes<'a>(p:*const u8,n:usize)->Option<&'a[u8]>{if p.is_null()||n==0||n>isize::MAX as usize{return None}Some(unsafe{slice::from_raw_parts(p,n)})}
#[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_open_app(p:*const u8,n:usize,timeout_ms:u32,request:u64)->AppResult{
 catch_unwind(AssertUnwindSafe(||{let Some(raw)=(unsafe{bytes(p,n)}).and_then(|v|str::from_utf8(v).ok())else{return AppResult::no(-1)};let(tx,rx)=mpsc::channel();let timeout=Duration::from_millis(timeout_ms as u64);let deadline=Instant::now()+timeout;let cancel=Arc::new(AtomicBool::new(false));{let Ok(mut active)=active_apps().lock()else{return AppResult::no(-1)};if active.contains_key(&request){return AppResult::no(4)}active.insert(request,cancel.clone());}let sent=app_worker().send(AppJob{key:raw.to_string(),deadline,cancel:cancel.clone(),return_to:tx}).is_ok();let result=if sent{rx.recv_timeout(timeout+Duration::from_secs(2)).unwrap_or_else(|_|{cancel.store(true,Ordering::SeqCst);AppResult::no(3)})}else{AppResult::no(5)};if let Ok(mut active)=active_apps().lock(){active.remove(&request);}result})).unwrap_or_else(|_|AppResult::no(-1))
}
struct InkHandle(Mutex<InkSession<NativeOverlay>>);
#[unsafe(no_mangle)]pub extern "C" fn kw_windows_ink_create()->*mut std::ffi::c_void{catch_unwind(||NativeOverlay::new().map(|s|Box::into_raw(Box::new(InkHandle(Mutex::new(InkSession::new(s))))) as *mut _).unwrap_or(std::ptr::null_mut())).unwrap_or(std::ptr::null_mut())}
unsafe fn ink_handle<'a>(h:*mut std::ffi::c_void)->Option<&'a InkHandle>{unsafe{(h as *mut InkHandle).as_ref()}}
fn guarded(f:impl FnOnce()->Option<bool>)->i32{catch_unwind(AssertUnwindSafe(f)).ok().flatten().map(i32::from).unwrap_or(-1)}
#[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_ink_begin(h:*mut std::ffi::c_void,g:u64)->i32{guarded(||Some(unsafe{ink_handle(h)}?.0.lock().ok()?.begin(g)))}
#[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_ink_frame(h:*mut std::ffi::c_void,p:*const u8,n:usize)->i32{guarded(||{let frame:Frame=serde_json::from_slice(unsafe{bytes(p,n)}?).ok()?;Some(unsafe{ink_handle(h)}?.0.lock().ok()?.frame(frame))})}
#[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_ink_render(h:*mut std::ffi::c_void,g:u64,s:u64,p:*const u8,n:usize,ttl:u32,c:u32,stroke:u32)->i32{guarded(||{let shape:Shape=serde_json::from_slice(unsafe{bytes(p,n)}?).ok()?;Some(unsafe{ink_handle(h)}?.0.lock().ok()?.render_styled(g,s,shape,ttl,(c<=0xffffff).then_some(c),(stroke>0).then_some(stroke)))})}
#[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_ink_clear(h:*mut std::ffi::c_void,g:u64,s:u64)->i32{guarded(||Some(unsafe{ink_handle(h)}?.0.lock().ok()?.clear_current(g,s)))}
#[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_ink_stop(h:*mut std::ffi::c_void,g:u64)->i32{guarded(||Some(unsafe{ink_handle(h)}?.0.lock().ok()?.stop(g)))}
#[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_ink_destroy(h:*mut std::ffi::c_void){if h.is_null(){return}let _=catch_unwind(AssertUnwindSafe(||drop(unsafe{Box::from_raw(h as *mut InkHandle)})));}
#[unsafe(no_mangle)]pub extern "C" fn kw_windows_cancel_app(request:u64)->i32{active_apps().lock().ok().and_then(|m|m.get(&request).map(|flag|{flag.store(true,Ordering::SeqCst);1})).unwrap_or(0)}
