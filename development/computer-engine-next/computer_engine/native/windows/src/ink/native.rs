//! Native layered GDI overlay, one UI thread, no keyboard/mouse window.
//! The Rust owner supplies actual frame clips; no independently sampled screen.
use super::{InkSurface,Mark,Rect,Shape};
use std::{cell::RefCell,ffi::c_void,ptr::{null,null_mut},sync::{mpsc::{self,Sender,Receiver,RecvTimeoutError},Arc,atomic::{AtomicBool,Ordering}},thread::{self,JoinHandle},time::{Duration,Instant}};
type H=isize;
#[repr(C)]#[derive(Clone,Copy,Default)]struct R{left:i32,top:i32,right:i32,bottom:i32}
#[repr(C)]#[derive(Clone,Copy,Default)]struct P{x:i32,y:i32}
#[repr(C)]struct Msg{hwnd:H,msg:u32,wparam:usize,lparam:isize,time:u32,pt:P,private:u32}
#[repr(C)]struct Paint{dc:H,erase:i32,rect:R,restore:i32,update:i32,reserved:[u8;32]}
#[repr(C)]struct Class{size:u32,style:u32,proc:Option<unsafe extern "system" fn(H,u32,usize,isize)->isize>,extra:i32,wextra:i32,instance:H,icon:H,cursor:H,background:H,menu:*const u16,name:*const u16,small:H}
#[link(name="user32")]unsafe extern "system"{
 fn RegisterClassExW(c:*const Class)->u16;fn CreateWindowExW(ext:u32,class:*const u16,title:*const u16,style:u32,x:i32,y:i32,w:i32,h:i32,parent:H,menu:H,instance:H,param:*mut c_void)->H;
 fn DestroyWindow(h:H)->i32;fn DefWindowProcW(h:H,m:u32,w:usize,l:isize)->isize;fn SetLayeredWindowAttributes(h:H,key:u32,alpha:u8,flags:u32)->i32;
 fn SetWindowDisplayAffinity(h:H,affinity:u32)->i32;fn SetWindowPos(h:H,after:H,x:i32,y:i32,cx:i32,cy:i32,flags:u32)->i32;
 fn ShowWindow(h:H,cmd:i32)->i32;fn IsWindowVisible(h:H)->i32;fn InvalidateRect(h:H,r:*const R,erase:i32)->i32;fn UpdateWindow(h:H)->i32;fn GetClientRect(h:H,r:*mut R)->i32;
 fn BeginPaint(h:H,p:*mut Paint)->H;fn EndPaint(h:H,p:*const Paint)->i32;fn FillRect(dc:H,r:*const R,brush:H)->i32;
 fn DrawTextW(dc:H,text:*const u16,count:i32,r:*mut R,format:u32)->i32;fn PeekMessageW(m:*mut Msg,h:H,min:u32,max:u32,remove:u32)->i32;fn TranslateMessage(m:*const Msg)->i32;fn DispatchMessageW(m:*const Msg)->isize;
 fn SetThreadDpiAwarenessContext(ctx:H)->H;
}
#[link(name="kernel32")]unsafe extern "system"{fn GetModuleHandleW(name:*const u16)->H;}
#[link(name="gdi32")]unsafe extern "system"{
 fn CreateSolidBrush(color:u32)->H;fn DeleteObject(obj:H)->i32;fn CreatePen(style:i32,width:i32,color:u32)->H;fn SelectObject(dc:H,obj:H)->H;fn GetStockObject(i:i32)->H;
 fn MoveToEx(dc:H,x:i32,y:i32,old:*mut P)->i32;fn LineTo(dc:H,x:i32,y:i32)->i32;fn Ellipse(dc:H,l:i32,t:i32,r:i32,b:i32)->i32;fn Rectangle(dc:H,l:i32,t:i32,r:i32,b:i32)->i32;
 fn SaveDC(dc:H)->i32;fn RestoreDC(dc:H,saved:i32)->i32;fn IntersectClipRect(dc:H,l:i32,t:i32,r:i32,b:i32)->i32;fn SetBkMode(dc:H,mode:i32)->i32;fn SetTextColor(dc:H,color:u32)->u32;
}
const KEY:u32=0x00030201;
fn wide(s:&str)->Vec<u16>{s.encode_utf16().chain(Some(0)).collect()}
#[derive(Default)]struct State{marks:Vec<(Mark,Instant)>,origin:[i32;2],painted:bool}
thread_local!{static STATE:RefCell<State>=RefCell::new(State::default());}
fn local(rect:Rect,o:[i32;2])->R{R{left:rect.x.floor() as i32-o[0],top:rect.y.floor() as i32-o[1],right:(rect.x+rect.w).ceil() as i32-o[0],bottom:(rect.y+rect.h).ceil() as i32-o[1]}}
fn point(p:[f64;2],o:[i32;2])->P{P{x:p[0].round() as i32-o[0],y:p[1].round() as i32-o[1]}}
unsafe fn path(dc:H,points:&[[f64;2]],o:[i32;2]){
 if let Some(first)=points.first(){let p=point(*first,o);unsafe{MoveToEx(dc,p.x,p.y,null_mut());for item in &points[1..]{let p=point(*item,o);LineTo(dc,p.x,p.y);}}}
}
unsafe fn label(dc:H,p:P,t:&str,color:u32,max_width:i32){
 let data=wide(t);let count=(data.len()-1).min(i32::MAX as usize) as i32;let mut bounds=R{left:p.x+6,top:p.y+3,right:p.x+max_width.max(20),bottom:p.y+240};
 let _=unsafe{DrawTextW(dc,data.as_ptr(),count,&mut bounds,0x400|0x10)};
 let bg=R{left:bounds.left-6,top:bounds.top-3,right:bounds.right+6,bottom:bounds.bottom+3};
 unsafe{let brush=CreateSolidBrush(0x24201e);if brush!=0{FillRect(dc,&bg,brush);DeleteObject(brush);}SetBkMode(dc,1);SetTextColor(dc,color);DrawTextW(dc,data.as_ptr(),count,&mut bounds,0x10);}
}
unsafe fn paint_one(dc:H,mark:&Mark,o:[i32;2]){
 let color=mark.color.filter(|c|*c!=KEY).unwrap_or(0x005cb5ff);let width=mark.stroke.unwrap_or(if matches!(mark.shape,Shape::Marker(_)){14}else{3}).clamp(1,80) as i32;
 for clip in &mark.clips{
  let r=local(*clip,o);let saved=unsafe{SaveDC(dc)};if saved==0{continue}
  unsafe{IntersectClipRect(dc,r.left,r.top,r.right,r.bottom);let pen=CreatePen(0,width,color);if pen!=0{
   let old=SelectObject(dc,pen);let oldbrush=SelectObject(dc,GetStockObject(5));
   match &mark.shape{
    Shape::Pen(p)|Shape::Marker(p)=>path(dc,p,o),
    Shape::Circle(rect)=>{let q=local(*rect,o);Ellipse(dc,q.left,q.top,q.right,q.bottom);},
    Shape::Rect(rect)=>{let q=local(*rect,o);Rectangle(dc,q.left,q.top,q.right,q.bottom);},
    Shape::Arrow(a,b)=>{path(dc,&[*a,*b],o);let d=[b[0]-a[0],b[1]-a[1]];let len=d[0].hypot(d[1]);if len>0.{let u=[d[0]/len,d[1]/len];let w=12.;let left=[b[0]-w*u[0]+w*0.5*u[1],b[1]-w*u[1]-w*0.5*u[0]];let right=[b[0]-w*u[0]-w*0.5*u[1],b[1]-w*u[1]+w*0.5*u[0]];path(dc,&[left,*b,right],o)}},
    Shape::Label(p,t)=>label(dc,point(*p,o),t,color,400),
    Shape::Caption(t)=>label(dc,P{x:r.left+20,y:(r.bottom-90).max(r.top)},t,color,(r.right-r.left-40).min(700))
   }
   SelectObject(dc,old);SelectObject(dc,oldbrush);DeleteObject(pen);
  }RestoreDC(dc,saved);}
 }
}
unsafe extern "system" fn wnd(h:H,m:u32,w:usize,l:isize)->isize{
 match m{
  0x84=>-1, // HTTRANSPARENT
  0x21=>3,  // MA_NOACTIVATE
  0x14=>1,
  0x0f=>{ // WM_PAINT
   let mut ps:Paint=unsafe{std::mem::zeroed()};let dc=unsafe{BeginPaint(h,&mut ps)};
   if dc!=0{let mut r=R::default();let brush=unsafe{CreateSolidBrush(KEY)};unsafe{GetClientRect(h,&mut r);if brush!=0{FillRect(dc,&r,brush);DeleteObject(brush);}}
    STATE.with(|s|{let mut st=s.borrow_mut();for(mark,_)in &st.marks{unsafe{paint_one(dc,mark,st.origin)}}st.painted=true;});
    unsafe{EndPaint(h,&ps);}
   }0
  },
  _=>unsafe{DefWindowProcW(h,m,w,l)}
 }
}
enum Job{Paint(Mark,Sender<bool>,Arc<AtomicBool>),Clear(Sender<bool>),Close}
pub struct NativeOverlay{tx:Sender<Job>,thread:Option<JoinHandle<()>>}
impl NativeOverlay{
 pub fn new()->Result<Self,String>{
  let(tx,rx)=mpsc::channel();let(ready,wait)=mpsc::channel();
  let thread=thread::Builder::new().name("kouwen-native-ink".into()).spawn(move||run(rx,ready)).map_err(|e|e.to_string())?;
  if wait.recv_timeout(Duration::from_secs(3)).unwrap_or(false){Ok(Self{tx,thread:Some(thread)})}else{let _=tx.send(Job::Close);Err("native ink window could not be created".into())}
 }
 fn ask(&self,job:impl FnOnce(Sender<bool>)->Job)->bool{let(tx,rx)=mpsc::channel();self.tx.send(job(tx)).is_ok()&&rx.recv_timeout(Duration::from_secs(2)).unwrap_or(false)}
}
impl InkSurface for NativeOverlay{
 fn render_mark(&self,mark:Mark)->bool{
  let canceled=Arc::new(AtomicBool::new(false));
  let result=self.ask(|reply|Job::Paint(mark,reply,Arc::clone(&canceled)));
  if !result{canceled.store(true,Ordering::Release);}
  result
 }
 fn clear_marks(&self)->bool{self.ask(Job::Clear)}
}
impl Drop for NativeOverlay{
 fn drop(&mut self){let _=self.tx.send(Job::Close);if let Some(t)=self.thread.take(){let deadline=Instant::now()+Duration::from_secs(2);while !t.is_finished()&&Instant::now()<deadline{thread::sleep(Duration::from_millis(10))}if t.is_finished(){let _=t.join();}}}
}
fn refresh(h:H)->bool{
 let area=STATE.with(|s|{let st=s.borrow();let mut it=st.marks.iter().flat_map(|(m,_)|m.clips.iter());let first=*it.next()?;Some(it.fold(first,|a,b|{let x=a.x.min(b.x);let y=a.y.min(b.y);Rect{x,y,w:(a.x+a.w).max(b.x+b.w)-x,h:(a.y+a.h).max(b.y+b.h)-y}}))});
 let Some(area)=area else{unsafe{ShowWindow(h,0)};return unsafe{IsWindowVisible(h)}==0};
 if !area.valid()||area.w>65536.||area.h>65536.{return false}
 let origin=[area.x.floor() as i32,area.y.floor() as i32];let w=(area.x+area.w).ceil() as i32-origin[0];let hgt=(area.y+area.h).ceil() as i32-origin[1];
 STATE.with(|s|{let mut st=s.borrow_mut();st.origin=origin;st.painted=false});
 unsafe{if SetWindowPos(h,-1,origin[0],origin[1],w,hgt,0x10|0x40)==0{return false}InvalidateRect(h,null(),0);UpdateWindow(h);}
 (unsafe{IsWindowVisible(h)!=0})&&STATE.with(|s|s.borrow().painted)
}
fn run(rx:Receiver<Job>,ready:Sender<bool>){
 unsafe{SetThreadDpiAwarenessContext(-4);}
 let name=wide("KouWenNativeInk");let title=wide("");let instance=unsafe{GetModuleHandleW(null())};
 let c=Class{size:std::mem::size_of::<Class>() as u32,style:0,proc:Some(wnd),extra:0,wextra:0,instance,icon:0,cursor:0,background:0,menu:null(),name:name.as_ptr(),small:0};
 unsafe{RegisterClassExW(&c);}
 let h=unsafe{CreateWindowExW(0x00080000|0x20|0x80|0x08000000, name.as_ptr(),title.as_ptr(),0x80000000,0,0,1,1,0,0,instance,null_mut())};
 if h==0{let _=ready.send(false);return}
 if unsafe{SetLayeredWindowAttributes(h,KEY,0,1)}==0{unsafe{DestroyWindow(h)};let _=ready.send(false);return}
 // Windows itself decides whether overlay capture exclusion is available.
 unsafe{SetWindowDisplayAffinity(h,0x11);}
 let _=ready.send(true);
 loop{
  let mut msg:Msg=unsafe{std::mem::zeroed()};while unsafe{PeekMessageW(&mut msg,0,0,0,1)}!=0{unsafe{TranslateMessage(&msg);DispatchMessageW(&msg);}}
  let changed=STATE.with(|s|{let mut st=s.borrow_mut();let n=st.marks.len();st.marks.retain(|(_,expires)|*expires>Instant::now());n!=st.marks.len()});
  if changed{refresh(h);}
  match rx.recv_timeout(Duration::from_millis(12)){
   Ok(Job::Paint(m,reply,cancelled))=>{
    if cancelled.load(Ordering::Acquire){let _=reply.send(false);continue}
    let expires=Instant::now()+Duration::from_millis(m.expires_ms as u64);
    STATE.with(|s|s.borrow_mut().marks.push((m,expires)));
    let ok=refresh(h);
    if !ok||cancelled.load(Ordering::Acquire)||reply.send(true).is_err(){
      STATE.with(|s|{s.borrow_mut().marks.pop();});refresh(h);
      let _=reply.send(false);
    }
   },
   Ok(Job::Clear(reply))=>{STATE.with(|s|s.borrow_mut().marks.clear());let _=reply.send(refresh(h));},
   Ok(Job::Close)|Err(RecvTimeoutError::Disconnected)=>break,
   Err(RecvTimeoutError::Timeout)=>{}
  }
 }
 STATE.with(|s|s.borrow_mut().marks.clear());unsafe{ShowWindow(h,0);DestroyWindow(h);}
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn authorized_desktop_overlay_fixture(){if std::env::var("KOUWEN_WINDOWS_E2E").as_deref()!=Ok("1"){return}let overlay=NativeOverlay::new().unwrap();let r=Rect{x:20.,y:20.,w:180.,h:180.};assert!(overlay.render_mark(Mark{shape:Shape::Circle(r),clips:vec![r],expires_ms:2000,color:Some(0x00ff66),stroke:Some(4)}));assert!(overlay.clear_marks());}
}
