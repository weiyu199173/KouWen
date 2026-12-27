//! Win32 layered window with premultiplied per-mark alpha, native GDI text,
//! and exact owner-frame clipping. No desktop sample or keyboard/mouse post.
use super::{InkSurface,Mark,Rect,Shape,board::Board,geometry,answer::{self,Block}};
use std::{cell::RefCell,ffi::c_void,ptr::{null,null_mut},sync::{mpsc::{self,Sender,Receiver,RecvTimeoutError},Arc,atomic::{AtomicBool,Ordering}},thread::{self,JoinHandle},time::{Duration,Instant}};
type H=isize;
#[repr(C)]#[derive(Clone,Copy,Default)]struct R{left:i32,top:i32,right:i32,bottom:i32}
#[repr(C)]#[derive(Clone,Copy,Default)]struct P{x:i32,y:i32}
#[repr(C)]struct Size{cx:i32,cy:i32}
#[repr(C)]struct Blend{op:u8,flags:u8,constant:u8,format:u8}
#[repr(C)]struct BitmapHeader{size:u32,width:i32,height:i32,planes:u16,bits:u16,compression:u32,image_size:u32,xppm:i32,yppm:i32,used:u32,important:u32}
#[repr(C)]struct BitmapInfo{header:BitmapHeader,colors:[u32;1]}
#[repr(C)]struct Msg{hwnd:H,msg:u32,wparam:usize,lparam:isize,time:u32,pt:P,private:u32}
#[repr(C)]struct Class{size:u32,style:u32,proc:Option<unsafe extern "system" fn(H,u32,usize,isize)->isize>,extra:i32,wextra:i32,instance:H,icon:H,cursor:H,background:H,menu:*const u16,name:*const u16,small:H}
#[link(name="user32")]unsafe extern "system"{
 fn RegisterClassExW(c:*const Class)->u16;fn CreateWindowExW(ext:u32,class:*const u16,title:*const u16,style:u32,x:i32,y:i32,w:i32,h:i32,parent:H,menu:H,instance:H,param:*mut c_void)->H;
 fn DestroyWindow(h:H)->i32;fn DefWindowProcW(h:H,m:u32,w:usize,l:isize)->isize;
 fn SetWindowDisplayAffinity(h:H,affinity:u32)->i32;fn SetWindowPos(h:H,after:H,x:i32,y:i32,cx:i32,cy:i32,flags:u32)->i32;
 fn ShowWindow(h:H,cmd:i32)->i32;fn IsWindowVisible(h:H)->i32;fn FillRect(dc:H,r:*const R,brush:H)->i32;
 fn DrawTextW(dc:H,text:*const u16,count:i32,r:*mut R,format:u32)->i32;fn PeekMessageW(m:*mut Msg,h:H,min:u32,max:u32,remove:u32)->i32;fn TranslateMessage(m:*const Msg)->i32;fn DispatchMessageW(m:*const Msg)->isize;
 fn SetThreadDpiAwarenessContext(ctx:H)->H;fn UpdateLayeredWindow(h:H,dest:H,at:*const P,size:*const Size,src:H,from:*const P,key:u32,blend:*const Blend,flags:u32)->i32;
 fn SystemParametersInfoW(action:u32,param:u32,data:*mut c_void,flags:u32)->i32;
}
#[link(name="kernel32")]unsafe extern "system"{fn GetModuleHandleW(name:*const u16)->H;}
#[link(name="gdi32")]unsafe extern "system"{
 fn CreateSolidBrush(color:u32)->H;fn DeleteObject(obj:H)->i32;fn CreatePen(style:i32,width:i32,color:u32)->H;fn SelectObject(dc:H,obj:H)->H;fn GetStockObject(i:i32)->H;
 fn MoveToEx(dc:H,x:i32,y:i32,old:*mut P)->i32;fn LineTo(dc:H,x:i32,y:i32)->i32;fn Ellipse(dc:H,l:i32,t:i32,r:i32,b:i32)->i32;
 fn SaveDC(dc:H)->i32;fn RestoreDC(dc:H,saved:i32)->i32;fn IntersectClipRect(dc:H,l:i32,t:i32,r:i32,b:i32)->i32;fn SetBkMode(dc:H,mode:i32)->i32;fn SetTextColor(dc:H,color:u32)->u32;
 fn CreateFontW(height:i32,width:i32,esc:i32,orient:i32,weight:i32,italic:u32,underline:u32,strike:u32,charset:u32,out:u32,clip:u32,quality:u32,pitch:u32,face:*const u16)->H;
 fn CreateCompatibleDC(dc:H)->H;fn DeleteDC(dc:H)->i32;fn CreateDIBSection(dc:H,info:*const BitmapInfo,usage:u32,bits:*mut *mut c_void,section:H,offset:u32)->H;fn GdiFlush()->i32;
}
const KEY:u32=0x00030201;
fn wide(s:&str)->Vec<u16>{s.encode_utf16().chain(Some(0)).collect()}
#[derive(Default)]struct State{board:Board,reduce:bool}
thread_local!{static STATE:RefCell<State>=RefCell::new(State::default());}
struct Dib{dc:H,bmp:H,old:H,p:*mut u8,w:i32,h:i32,n:usize}
impl Dib{
 fn new(w:i32,h:i32)->Option<Self>{if w<=0||h<=0{return None}let n=(w as usize).checked_mul(h as usize)?.checked_mul(4)?;if n>isize::MAX as usize{return None}let dc=unsafe{CreateCompatibleDC(0)};if dc==0{return None}
  let info=BitmapInfo{header:BitmapHeader{size:std::mem::size_of::<BitmapHeader>() as u32,width:w,height:-h,planes:1,bits:32,compression:0,image_size:0,xppm:0,yppm:0,used:0,important:0},colors:[0]};let mut bits=null_mut();let bmp=unsafe{CreateDIBSection(dc,&info,0,&mut bits,0,0)};
  if bmp==0||bits.is_null(){unsafe{if bmp!=0{DeleteObject(bmp);}DeleteDC(dc);}return None}let old=unsafe{SelectObject(dc,bmp)};if old==0||old==-1{unsafe{DeleteObject(bmp);DeleteDC(dc);}return None}
  Some(Self{dc,bmp,old,p:bits.cast(),w,h,n})
 }
 fn pixels(&self)->&[u8]{unsafe{GdiFlush();std::slice::from_raw_parts(self.p,self.n)}}
 fn pixels_mut(&mut self)->&mut[u8]{unsafe{GdiFlush();std::slice::from_raw_parts_mut(self.p,self.n)}}
 fn fill(&self,key:u32)->bool{let brush=unsafe{CreateSolidBrush(key)};if brush==0{return false}let r=R{left:0,top:0,right:self.w,bottom:self.h};let ok=unsafe{FillRect(self.dc,&r,brush)!=0};unsafe{DeleteObject(brush);}ok}
}
impl Drop for Dib{fn drop(&mut self){unsafe{SelectObject(self.dc,self.old);DeleteObject(self.bmp);DeleteDC(self.dc);}}}
fn local(rect:Rect,o:[i32;2])->R{R{left:rect.x.floor() as i32-o[0],top:rect.y.floor() as i32-o[1],right:(rect.x+rect.w).ceil() as i32-o[0],bottom:(rect.y+rect.h).ceil() as i32-o[1]}}
fn point(p:[f64;2],o:[i32;2])->P{P{x:p[0].round() as i32-o[0],y:p[1].round() as i32-o[1]}}
unsafe fn path(dc:H,points:&[[f64;2]],o:[i32;2]){
 if let Some(first)=points.first(){let p=point(*first,o);unsafe{MoveToEx(dc,p.x,p.y,null_mut());for item in &points[1..]{let p=point(*item,o);LineTo(dc,p.x,p.y);}}}
}
unsafe fn label(dc:H,p:P,t:&str,color:u32,max_width:i32,background:bool){
 let data=wide(t);let count=(data.len()-1).min(i32::MAX as usize) as i32;let mut bounds=R{left:p.x+6,top:p.y+3,right:p.x+max_width.max(20),bottom:p.y+1200};
 let flags=0x10|0x800;let _=unsafe{DrawTextW(dc,data.as_ptr(),count,&mut bounds,0x400|flags)};
 if background{let bg=R{left:bounds.left-6,top:bounds.top-3,right:bounds.right+6,bottom:bounds.bottom+3};unsafe{let brush=CreateSolidBrush(0x24201e);if brush!=0{FillRect(dc,&bg,brush);DeleteObject(brush);}}}
 unsafe{SetBkMode(dc,1);SetTextColor(dc,color);DrawTextW(dc,data.as_ptr(),count,&mut bounds,flags);}
}
// Layout and paint the inert native answer card using real GDI measured lines.
unsafe fn font(size:i32,weight:i32,mono:bool)->H{let name=wide(if mono{"Consolas"}else{"Segoe UI"});unsafe{CreateFontW(-size,0,0,0,weight,0,0,0,1,0,0,4,0,name.as_ptr())}}
unsafe fn fill_rect(dc:H,r:R,color:u32){let brush=unsafe{CreateSolidBrush(color)};if brush!=0{unsafe{FillRect(dc,&r,brush);DeleteObject(brush);}}}
unsafe fn text_block(dc:H,r:R,text:&str,size:i32,weight:i32,mono:bool,color:u32,measure:bool)->i32{
 let f=unsafe{font(size,weight,mono)};let old=if f!=0{unsafe{SelectObject(dc,f)}}else{0};
 let mut r=r;let chars:Vec<u16>=text.encode_utf16().collect();let n=unsafe{SetBkMode(dc,1);SetTextColor(dc,color);DrawTextW(dc,chars.as_ptr(),chars.len() as i32,&mut r,0x10|0x800|if measure{0x400}else{0})};
 if f!=0{unsafe{SelectObject(dc,old);DeleteObject(f);}}n.max(size)
}
unsafe fn paint_card(dc:H,mark:&Mark,o:[i32;2],scroll:i32)->i32{
 let Some(area)=answer::card_area(mark)else{return 0};let r=local(area,o);
 if r.right-r.left<45||r.bottom-r.top<65{return 0}
 let Some(text)=answer::card_text(mark)else{return 0};
 let saved=unsafe{SaveDC(dc)};if saved==0{return 0}
 unsafe{IntersectClipRect(dc,r.left,r.top,r.right,r.bottom);fill_rect(dc,r,0x00222222);};
 let head=R{left:r.left+12,top:r.top+8,right:r.right-12,bottom:r.top+31};
 let title=format!("K  叩问  {}",mark.rich.icon.as_deref().map(answer::icon).unwrap_or(""));
 unsafe{text_block(dc,head,&title,14,600,false,0x00b7bdc3,false);fill_rect(dc,R{left:r.left+12,top:r.top+32,right:r.right-12,bottom:r.top+33},0x00555555);}
 let viewport=R{left:r.left+12,top:r.top+38,right:r.right-16,bottom:r.bottom-12};
 let mut rows=vec![];
 let blocks=if matches!(mark.shape,Shape::Answer(..)){answer::parse(text)}else{vec![Block::Paragraph(text.into())]};
 for b in blocks{let(t,size,weight,mono,inset)=match b{Block::Heading(l,t)=>(answer::inline(&t),if l==1{20}else{17},600,false,0),Block::Paragraph(t)=>(answer::inline(&t),15,400,false,0),Block::Bullet(t)=>(format!("•  {}",answer::inline(&t)),15,400,false,8),Block::Numbered(n,t)=>(format!("{n}.  {}",answer::inline(&t)),15,400,false,8),Block::Code(t)=>(t,14,400,true,6),Block::Rule=>(String::new(),1,400,false,0)};
 let measure=R{left:viewport.left+inset,top:0,right:viewport.right,bottom:0};
 let height=if size==1{10}else{(unsafe{text_block(dc,measure,&t,size,weight,mono,0x00eeeeee,true)})+6};
 rows.push((t,size,weight,mono,inset,height));}
 let total:i32=rows.iter().map(|row|row.5).sum();let max=(total-(viewport.bottom-viewport.top)).max(0);let mut y=viewport.top-scroll.clamp(0,max);
 unsafe{IntersectClipRect(dc,viewport.left,viewport.top,viewport.right,viewport.bottom);}
 for (t,size,weight,mono,inset,height) in rows{if y+height>viewport.top&&y<viewport.bottom{let row=R{left:viewport.left+inset,top:y,right:viewport.right,bottom:y+height};
 unsafe{if size==1{fill_rect(dc,R{left:row.left,top:y+4,right:row.right,bottom:y+5},0x00666666)}else{if mono{fill_rect(dc,row,0x00383838)}text_block(dc,row,&t,size,weight,mono,0x00eeeeee,false);}}}
 y+=height;}
 unsafe{RestoreDC(dc,saved);}
 if max>0{let span=viewport.bottom-viewport.top;let thumb=(span*span/total.max(1)).clamp(8.min(span),span);let at=viewport.top+((span-thumb) as i64*scroll.clamp(0,max) as i64/max as i64)as i32;unsafe{fill_rect(dc,R{left:r.right-8,top:at,right:r.right-5,bottom:at+thumb},0x00888888);}}
 max
}
unsafe fn paint_one(dc:H,mark:&Mark,o:[i32;2],progress:f64,fill:bool){
 let color=mark.color.unwrap_or(0x005cb5ff);let width=mark.stroke.unwrap_or(if matches!(mark.shape,Shape::Marker(_)){16}else{4}).clamp(1,80) as i32;
 for clip in &mark.clips{
  let r=local(*clip,o);let saved=unsafe{SaveDC(dc)};if saved==0{continue}
  unsafe{IntersectClipRect(dc,r.left,r.top,r.right,r.bottom);if fill{
   if let Shape::Rect(b)|Shape::Highlight(b)=&mark.shape{let brush=CreateSolidBrush(color);if brush!=0{FillRect(dc,&local(*b,o),brush);DeleteObject(brush);}}
  }else{let pen=CreatePen(0,width,color);if pen!=0{
   let old=SelectObject(dc,pen);let oldbrush=SelectObject(dc,GetStockObject(5));
   if let Some(points)=geometry::shape_path(mark){let trimmed=geometry::trim(&points,progress);path(dc,&trimmed,o);if progress>0.8{if let Shape::Arrow(a,b)=&mark.shape{path(dc,&geometry::head(*a,*b,mark.rich.straight),o)}}}
   match &mark.shape{
    Shape::Label(p,t)|Shape::Card(p,t)=>label(dc,point(*p,o),t,color,400,true),Shape::Text(p,t)=>label(dc,point(*p,o),t,color,400,false),
    Shape::Step(p,t)=>{let p=point(*p,o);let brush=CreateSolidBrush(color);if brush!=0{let prev=SelectObject(dc,brush);Ellipse(dc,p.x-13,p.y-13,p.x+13,p.y+13);SelectObject(dc,prev);DeleteObject(brush);}label(dc,p,t,color,400,true)},
    Shape::Caption(t)=>label(dc,P{x:r.left+20,y:(r.bottom-480).max(r.top)},t,color,(r.right-r.left-40).min(700),true),_=>{}
   }
   if progress>0.6&&!matches!(mark.shape,Shape::Step(..)){if let Some(t)=mark.rich.label.as_deref(){if let Some(a)=geometry::anchor(mark){label(dc,point(a,o),t,color,400,true)}}}
   SelectObject(dc,old);SelectObject(dc,oldbrush);DeleteObject(pen);
  }}RestoreDC(dc,saved);}
 }
}
unsafe extern "system" fn wnd(h:H,m:u32,w:usize,l:isize)->isize{match m{0x84=>-1,0x21=>3,0x14=>1,_=>unsafe{DefWindowProcW(h,m,w,l)}}}
fn union(a:Rect,b:Rect)->Rect{let x=a.x.min(b.x);let y=a.y.min(b.y);Rect{x,y,w:(a.x+a.w).max(b.x+b.w)-x,h:(a.y+a.h).max(b.y+b.h)-y}}
fn pxrect(r:Rect)->Option<(i32,i32,i32,i32)>{if !r.valid(){return None}let x=r.x.floor() as i32;let y=r.y.floor() as i32;let w=((r.x+r.w).ceil() as i32).checked_sub(x)?;let h=((r.y+r.h).ceil() as i32).checked_sub(y)?;(w>0&&h>0).then_some((x,y,w,h))}
fn composite(target:&mut Dib,source:&Dib,dx:i32,dy:i32,key:u32,alpha:u8){if alpha==0{return}let sw=source.w as usize;let tw=target.w as usize;let th=target.h as usize;let bytes=source.pixels();let out=target.pixels_mut();let key=[(key>>16) as u8,(key>>8) as u8,key as u8];for y in 0..source.h as usize{let yy=dy as i64+y as i64;if yy<0||yy>=th as i64{continue}for x in 0..sw{let xx=dx as i64+x as i64;if xx<0||xx>=tw as i64{continue}let i=(y*sw+x)*4;if bytes[i..i+3]==key{continue}let j=(yy as usize*tw+xx as usize)*4;geometry::blend(&mut out[j..j+4],[bytes[i],bytes[i+1],bytes[i+2]],alpha)}}}
fn timing(entry:&super::board::Entry,now:Instant,reduce:bool)->(f64,f64){if entry.mark.rich.legacy{return (1.,1.)}let elapsed=now.saturating_duration_since(entry.start).as_secs_f64();let fadein=(elapsed/0.15).clamp(0.,1.);let fadeout=entry.until.map(|end|if now<=end{1.}else{(1.-now.duration_since(end).as_secs_f64()/0.8).clamp(0.,1.)}).unwrap_or(1.);let u=(elapsed/geometry::draw_time(&entry.mark)).clamp(0.,1.);let progress=if reduce{1.}else if matches!(entry.mark.shape,Shape::Pen(_)|Shape::Marker(_)|Shape::Stroke(_)){u}else{1.-(1.-u).powi(3)};(fadein*fadeout,progress)}
fn refresh(h:H)->bool{
 STATE.with(|slot|{let mut st=slot.borrow_mut();let reduce=st.reduce;let now=Instant::now();let items:Vec<_>=st.board.entries.iter().enumerate().filter_map(|(i,e)|geometry::raster_area(&e.mark).map(|r|(i,r))).collect();
  let Some(area)=items.iter().map(|(_,r)|*r).reduce(union)else{unsafe{ShowWindow(h,0)};return unsafe{IsWindowVisible(h)}==0};
  let Some((x,y,w,height))=pxrect(area)else{return false};let Some(mut final_dib)=Dib::new(w,height)else{return false};final_dib.pixels_mut().fill(0);
  for (index,region) in items{let entry=&mut st.board.entries[index];let Some((mx,my,mw,mh))=pxrect(region)else{continue};let Some(scratch)=Dib::new(mw,mh)else{return false};let key=if entry.mark.color==Some(KEY){0x00fefdfc}else{KEY};let(opacity,progress)=timing(entry,now,reduce);let alpha=entry.mark.rich.alpha.unwrap_or(255) as f64*opacity;
   if progress>=1.&&matches!(entry.mark.shape,Shape::Rect(_)|Shape::Highlight(_)){if !scratch.fill(key){return false}unsafe{paint_one(scratch.dc,&entry.mark,[mx,my],progress,true)};composite(&mut final_dib,&scratch,mx-x,my-y,key,(alpha*0.08).round() as u8);}
   if !scratch.fill(key){return false}if answer::card_text(&entry.mark).is_some(){entry.max_scroll=unsafe{paint_card(scratch.dc,&entry.mark,[mx,my],entry.scroll)};entry.scroll=entry.scroll.clamp(0,entry.max_scroll);}else{unsafe{paint_one(scratch.dc,&entry.mark,[mx,my],progress,false)}}let marker=if matches!(entry.mark.shape,Shape::Marker(_)){0.38}else{1.};composite(&mut final_dib,&scratch,mx-x,my-y,key,(alpha*marker).round() as u8);
  }
  let at=P{x,y};let size=Size{cx:w,cy:height};let from=P{x:0,y:0};let blend=Blend{op:0,flags:0,constant:255,format:1};unsafe{if UpdateLayeredWindow(h,0,&at,&size,final_dib.dc,&from,0,&blend,2)==0{return false}if SetWindowPos(h,-1,x,y,w,height,0x10|0x40)==0{return false}ShowWindow(h,4);IsWindowVisible(h)!=0}
 })
}
enum Job{Paint(Mark,Sender<bool>,Arc<AtomicBool>),Clear(Sender<bool>),Suspend(Sender<bool>),Update(Mark,Sender<Option<bool>>),RemoveTrack(u64,Sender<bool>),UserClear(Sender<Option<Vec<String>>>),DismissName(String,Sender<bool>),ScrollCard(String,i32,Sender<bool>),EraseName(String,Sender<bool>),EraseArea(Rect,Sender<Option<usize>>),Close}
pub struct NativeOverlay{tx:Sender<Job>,thread:Option<JoinHandle<()>>}
impl NativeOverlay{
 pub fn new()->Result<Self,String>{Self::with_capture_visibility(false)}
 fn with_capture_visibility(visible:bool)->Result<Self,String>{
  let(tx,rx)=mpsc::channel();let(ready,wait)=mpsc::channel();
  let thread=thread::Builder::new().name("kouwen-native-ink".into()).spawn(move||run(rx,ready,visible)).map_err(|e|e.to_string())?;
  if wait.recv_timeout(Duration::from_secs(3)).unwrap_or(false){Ok(Self{tx,thread:Some(thread)})}else{let _=tx.send(Job::Close);Err("native ink window could not be created".into())}
 }
 fn ask(&self,job:impl FnOnce(Sender<bool>)->Job)->bool{let(tx,rx)=mpsc::channel();self.tx.send(job(tx)).is_ok()&&rx.recv_timeout(Duration::from_secs(2)).unwrap_or(false)}
}
impl InkSurface for NativeOverlay{
 fn drawing_available(&self)->bool{self.thread.as_ref().is_some_and(|t|!t.is_finished())}
 fn render_mark(&self,mark:Mark)->bool{
  let canceled=Arc::new(AtomicBool::new(false));
  let result=self.ask(|reply|Job::Paint(mark,reply,Arc::clone(&canceled)));
  if !result{canceled.store(true,Ordering::Release);}
  result
 }
 fn clear_marks(&self)->bool{self.ask(Job::Clear)}
 fn suspend_tracks(&self)->bool{self.ask(Job::Suspend)}
 fn update_track(&self,mark:Mark)->Option<bool>{let(tx,rx)=mpsc::channel();if !self.tx.send(Job::Update(mark,tx)).is_ok(){return None}rx.recv_timeout(Duration::from_secs(2)).ok().flatten()}
 fn remove_track(&self,id:u64)->bool{self.ask(|reply|Job::RemoveTrack(id,reply))}
 fn user_clear(&self)->Option<Vec<String>>{let(tx,rx)=mpsc::channel();if !self.tx.send(Job::UserClear(tx)).is_ok(){return None}rx.recv_timeout(Duration::from_secs(2)).ok().flatten()}
 fn user_dismiss(&self,name:&str)->bool{self.ask(|reply|Job::DismissName(name.to_owned(),reply))}
 fn scroll_drawing(&self,name:&str,delta:i32)->bool{self.ask(|reply|Job::ScrollCard(name.to_owned(),delta,reply))}
 fn erase_name(&self,name:&str)->bool{self.ask(|reply|Job::EraseName(name.to_string(),reply))}
 fn erase_area(&self,rect:Rect)->Option<usize>{let(tx,rx)=mpsc::channel();if !self.tx.send(Job::EraseArea(rect,tx)).is_ok(){return None}rx.recv_timeout(Duration::from_secs(2)).ok().flatten()}
}
impl Drop for NativeOverlay{
 fn drop(&mut self){let _=self.tx.send(Job::Close);if let Some(t)=self.thread.take(){let deadline=Instant::now()+Duration::from_secs(2);while !t.is_finished()&&Instant::now()<deadline{thread::sleep(Duration::from_millis(10))}if t.is_finished(){let _=t.join();}}}
}
fn run(rx:Receiver<Job>,ready:Sender<bool>,visible:bool){
 unsafe{SetThreadDpiAwarenessContext(-4);}
 let name=wide("KouWenNativeInk");let title=wide("");let instance=unsafe{GetModuleHandleW(null())};
 let c=Class{size:std::mem::size_of::<Class>() as u32,style:0,proc:Some(wnd),extra:0,wextra:0,instance,icon:0,cursor:0,background:0,menu:null(),name:name.as_ptr(),small:0};
 unsafe{RegisterClassExW(&c);}
 let h=unsafe{CreateWindowExW(0x00080000|0x20|0x80|0x08000000, name.as_ptr(),title.as_ptr(),0x80000000,0,0,1,1,0,0,instance,null_mut())};
 if h==0{let _=ready.send(false);return}
 // UpdateLayeredWindow owns per-pixel alpha; do not set the legacy window-wide color key.
 let mut animations:i32=1;unsafe{SystemParametersInfoW(0x1042,0,(&mut animations as *mut i32).cast(),0);}STATE.with(|s|s.borrow_mut().reduce=animations==0);
 // Windows itself decides whether overlay capture exclusion is available.
 unsafe{SetWindowDisplayAffinity(h,if visible{0}else{0x11});}
 let _=ready.send(true);
 let mut last_refresh=Instant::now();
 loop{
  let mut msg:Msg=unsafe{std::mem::zeroed()};while unsafe{PeekMessageW(&mut msg,0,0,0,1)}!=0{unsafe{TranslateMessage(&msg);DispatchMessageW(&msg);}}
  let changed=STATE.with(|s|{let mut st=s.borrow_mut();st.board.expire(Instant::now())});
  let now=Instant::now();let animating=STATE.with(|s|s.borrow().board.entries.iter().any(|e|now.saturating_duration_since(e.start).as_secs_f64()<geometry::draw_time(&e.mark).max(0.15)||e.until.is_some_and(|until|now>=until)));
  if changed||animating&&last_refresh.elapsed()>=Duration::from_millis(33){refresh(h);last_refresh=now;}
  match rx.recv_timeout(Duration::from_millis(12)){
   Ok(Job::Paint(m,reply,cancelled))=>{
    if cancelled.load(Ordering::Acquire){let _=reply.send(false);continue}
    let old=STATE.with(|s|s.borrow().board.clone());
    if STATE.with(|s|s.borrow_mut().board.add(m,Instant::now())).is_err(){let _=reply.send(false);continue;}
    let ok=refresh(h);
    if !ok||cancelled.load(Ordering::Acquire)||reply.send(true).is_err(){
      STATE.with(|s|{s.borrow_mut().board=old;});refresh(h);
      let _=reply.send(false);
    }
   },
   Ok(Job::Clear(reply))=>{STATE.with(|s|s.borrow_mut().board.clear());let _=reply.send(refresh(h));},
   Ok(Job::Suspend(reply))=>{STATE.with(|s|s.borrow_mut().board.suspend_tracks());let _=reply.send(refresh(h));},
   Ok(Job::Update(mark,reply))=>{let result=STATE.with(|s|s.borrow_mut().board.update_track(mark));let _=reply.send(if result==Some(true)&&!refresh(h){None}else{result});},
   Ok(Job::RemoveTrack(id,reply))=>{let found=STATE.with(|s|s.borrow_mut().board.remove_track(id));let _=reply.send(found&&refresh(h));},
   Ok(Job::UserClear(reply))=>{let names=STATE.with(|s|s.borrow_mut().board.clear_names());let _=reply.send(if refresh(h){names}else{None});},
   Ok(Job::DismissName(n,reply))=>{let found=STATE.with(|s|s.borrow_mut().board.erase_named(&n));let _=reply.send(refresh(h)&&found);},
   Ok(Job::ScrollCard(n,delta,reply))=>{let found=STATE.with(|s|s.borrow_mut().board.scroll_card(&n,delta));let _=reply.send(found&&refresh(h));},
   Ok(Job::EraseName(n,reply))=>{STATE.with(|s|s.borrow_mut().board.erase_named(&n));let _=reply.send(refresh(h));},
   Ok(Job::EraseArea(r,reply))=>{let removed=STATE.with(|s|s.borrow_mut().board.erase_area(r));let _=reply.send(refresh(h).then_some(removed));},
   Ok(Job::Close)|Err(RecvTimeoutError::Disconnected)=>break,
   Err(RecvTimeoutError::Timeout)=>{}
  }
 }
 STATE.with(|s|s.borrow_mut().board.clear());unsafe{ShowWindow(h,0);DestroyWindow(h);}
}
#[cfg(test)]mod tests{
 use super::*;
 /// Explicit real-Windows opt-in only. Capture an already selected test
 /// display solely in-memory; no upload, saved screen or input events.
 #[test]fn authorized_overlay_visible_from_original_wgc(){
  if std::env::var("KOUWEN_WINDOWS_E2E").as_deref()!=Ok("1"){return}
  use freefall_client_core::{backend::{Capture,Frame},privacy::{self,CaptureScope}};
  use freefall_windows::win;
  use windows::Win32::Graphics::Imaging::{CLSID_WICImagingFactory,GUID_WICPixelFormat24bppBGR,IWICImagingFactory,WICDecodeMetadataCacheOnDemand};
  use windows::Win32::System::Com::{CLSCTX_INPROC_SERVER,CoCreateInstance};
  fn pixels(f:&Frame)->Vec<u8>{unsafe{let factory:IWICImagingFactory=CoCreateInstance(&CLSID_WICImagingFactory,None,CLSCTX_INPROC_SERVER).unwrap();let stream=factory.CreateStream().unwrap();stream.InitializeFromMemory(&f.jpeg).unwrap();let decoder=factory.CreateDecoderFromStream(&stream,std::ptr::null(),WICDecodeMetadataCacheOnDemand).unwrap();let decoded=decoder.GetFrame(0).unwrap();assert_eq!(decoded.GetPixelFormat().unwrap(),GUID_WICPixelFormat24bppBGR);let mut bgr=vec![0;f.width as usize*f.height as usize*3];decoded.CopyPixels(std::ptr::null(),f.width*3,&mut bgr).unwrap();bgr}}
  win::init().unwrap();let mut capture=win::capture::WinCapture::new(None).unwrap();
  let display:u32=std::env::var("KOUWEN_WINDOWS_E2E_DISPLAY").expect("select test monitor ID explicitly").parse().unwrap();
  let bounds=capture.display_bounds(display).unwrap();assert!(bounds[2]>=320.&&bounds[3]>=240.);
  let scope=CaptureScope::FullScreen{display};let plan=privacy::plan_capture(&scope,bounds,&capture.windows()).unwrap();
  let before=capture.grab(display,&plan).unwrap();
  let overlay=NativeOverlay::with_capture_visibility(true).unwrap();let r=Rect{x:bounds[0]+80.,y:bounds[1]+80.,w:130.,h:100.};let clip=Rect{x:bounds[0],y:bounds[1],w:bounds[2],h:bounds[3]};
  assert!(overlay.render_mark(Mark{shape:Shape::Rect(r),clips:vec![clip],expires_ms:5000,color:Some(0x00ff00ff),stroke:Some(14),rich:Default::default()}));
  thread::sleep(Duration::from_millis(700));let after=capture.grab(display,&plan).unwrap();
  overlay.clear_marks();assert_eq!([before.width,before.height],[after.width,after.height]);
  let(a,b)=(pixels(&before),pixels(&after));let sx=after.width as f64/bounds[2];let sy=after.height as f64/bounds[3];
  let x0=(90.*sx) as usize;let x1=(200.*sx) as usize;let y0=(76.*sy) as usize;let y1=(85.*sy) as usize;
  let mut new=0;let mut total=0;for y in y0..y1{for x in x0..x1{let i=(y*after.width as usize+x)*3;let magenta=|p:&[u8]|p[0]>160&&p[2]>160&&p[1]<100;if magenta(&b[i..i+3])&&!magenta(&a[i..i+3]){new+=1}total+=1;}}
  assert!(total>0&&new*4>total,"original WGC did not independently see the native overlay");
 }
 #[test]fn authorized_desktop_overlay_fixture(){if std::env::var("KOUWEN_WINDOWS_E2E").as_deref()!=Ok("1"){return}let overlay=NativeOverlay::new().unwrap();let r=Rect{x:20.,y:20.,w:180.,h:180.};assert!(overlay.render_mark(Mark{shape:Shape::Circle(r),clips:vec![r],expires_ms:2000,color:Some(0x00ff66),stroke:Some(4),rich:Default::default()}));assert!(overlay.clear_marks());}
}
