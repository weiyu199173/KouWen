//! C3-only display mark: actual X11 XShape outlined, input-transparent
//! window; no XTest, no alternate capture or app launch. The original
//! selected display/frame and NativeEffects lifetime own it.
use std::{collections::VecDeque,time::{Duration,Instant}};
use freefall_client_core::{plan::Mapping,privacy::{CapturePlan,TargetBinding},protocol::WireCommand,
    session::{C3MarkReceipt,NativeEffects}};
use serde_json::Value;
use x11rb::{connection::Connection,protocol::{shape::{self,ConnectionExt as _},
    xproto::{self,AtomEnum,ClipOrdering,ConnectionExt as _,CreateGCAux,CreateWindowAux,MapState,Rectangle,Window,WindowClass}},
    rust_connection::RustConnection,wrapper::ConnectionExt as _};

const TTL_MS:u64=10_000;
fn err(e:impl std::fmt::Display)->String{format!("C3 native display mark: {e}")}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
struct Rect{x:i16,y:i16,w:u16,h:u16}
fn overlaps(a:[f64;4],b:[f64;4])->bool{
    a.into_iter().all(f64::is_finite)&&b.into_iter().all(f64::is_finite)
      &&a[2]>0.&&a[3]>0.&&b[2]>0.&&b[3]>0.
      &&a[0]<b[0]+b[2]&&b[0]<a[0]+a[2]&&a[1]<b[1]+b[3]&&b[1]<a[1]+a[3]
}
/// Exact original frame pixel centre and radius mapped into selected global
/// monitor, no clipping/truncation beyond conservative enclosing outline.
fn global_rect(plan:&CapturePlan,size:[u32;2],c:[i64;2],radius:i64)->Option<Rect>{
    if plan.keep.is_some()||plan.target_pid.is_some()||size.contains(&0)
        ||!(4..=256).contains(&radius)||plan.region.iter().any(|n|!n.is_finite())
        ||plan.region[2]<=0.||plan.region[3]<=0.{return None}
    let [x,y]=c;
    if x.checked_sub(radius)?<0||y.checked_sub(radius)?<0||x.checked_add(radius)?>=i64::from(size[0])
        ||y.checked_add(radius)?>=i64::from(size[1]){return None}
    let map=Mapping{region:plan.region,frame:size};let (gx,gy)=map.to_global(x,y).ok()?;
    let rx=radius as f64*plan.region[2]/f64::from(size[0]);let ry=radius as f64*plan.region[3]/f64::from(size[1]);
    let left=(gx-rx).floor();let top=(gy-ry).floor();let right=(gx+rx).ceil();let bottom=(gy+ry).ceil();
    let w=right-left;let h=bottom-top;
    if [left,top,right,bottom].iter().any(|v|!v.is_finite())
       ||left<0.||top<0.||left<i16::MIN as f64||top<i16::MIN as f64
       ||right>i16::MAX as f64||bottom>i16::MAX as f64||!(8.0..=1024.0).contains(&w)||!(8.0..=1024.0).contains(&h)
       ||left<plan.region[0]||top<plan.region[1]||right>plan.region[0]+plan.region[2]||bottom>plan.region[1]+plan.region[3]
       ||plan.hide.iter().any(|r|overlaps([left,top,w,h],*r)){return None}
    Some(Rect{x:left as i16,y:top as i16,w:w as u16,h:h as u16})
}
/// Pixel-centre ellipse scanlines, bounded two short rectangles per row.
/// The input region is separately EMPTY, even on outline pixels.
fn ring_rows(w:u16,h:u16,inset:f64,thickness:f64)->Vec<Rectangle>{
    let cx=f64::from(w)/2.;let cy=f64::from(h)/2.;
    let rx=cx-inset;let ry=cy-inset;let inner_x=rx-thickness;let inner_y=ry-thickness;
    if rx<=0.||ry<=0.||thickness<=0.{return vec![]}
    let interval=|dy:f64,rx:f64,ry:f64|->Option<(i32,i32)>{
        if rx<=0.||ry<=0.||dy.abs()>=ry{return None}
        let d=rx*(1.-(dy/ry).powi(2)).max(0.).sqrt();
        let a=((cx-d-0.5).ceil() as i32).clamp(0,i32::from(w));
        let b=((cx+d-0.5).floor() as i32+1).clamp(a,i32::from(w));
        (b>a).then_some((a,b))
    };
    let mut out=vec![];
    for y in 0..h{
        let dy=f64::from(y)+0.5-cy;
        let Some((left,right))=interval(dy,rx,ry)else{continue};
        let mut add=|a:i32,b:i32|{if b>a{out.push(Rectangle{x:a as i16,y:y as i16,width:(b-a) as u16,height:1})}};
        if let Some((a,b))=interval(dy,inner_x,inner_y){
            add(left,a.clamp(left,right));add(b.clamp(left,right),right);
        }else{add(left,right)}
    }
    out
}
fn area(rows:&[Rectangle])->u64{rows.iter().map(|r|u64::from(r.width)*u64::from(r.height)).sum()}
struct Renderer{conn:RustConnection,screen:usize,window:Option<Window>,expiry:Option<Instant>,accent:u32}
impl Renderer{
    fn connect()->Result<Self,String>{
        // Capability preflight only. No window, capture or input before
        // original authenticated scoped consent completes.
        let (conn,screen)=RustConnection::connect(None).map_err(err)?;
        let shape=conn.shape_query_version().map_err(err)?.reply().map_err(err)?;
        if (shape.major_version,shape.minor_version)<(1,1){return Err("XShape input masking unavailable".into())}
        let s=&conn.setup().roots[screen];
        let accent=conn.alloc_color(s.default_colormap,0xffff,0xb928,0x3018).map_err(err)?.reply().map_err(err)?.pixel;
        Ok(Self{conn,screen,window:None,expiry:None,accent})
    }
    fn clear(&mut self)->Result<(),String>{
        self.expiry=None;
        if let Some(w)=self.window.take(){self.conn.destroy_window(w).map_err(err)?.check().map_err(err)?;self.conn.sync().map_err(err)?;}
        Ok(())
    }
    fn paint(&mut self,r:Rect)->Result<(),String>{
        self.clear()?;
        let c=&self.conn;let s=&c.setup().roots[self.screen];let root=s.root;
        if i32::from(r.x)+i32::from(r.w)>i32::from(s.width_in_pixels)
          ||i32::from(r.y)+i32::from(r.h)>i32::from(s.height_in_pixels){return Err("mark outside live X root".into())}
        let thick=(f64::from(r.w.min(r.h))/4.).clamp(2.,6.);
        let bound=ring_rows(r.w,r.h,0.,thick);
        let accent=ring_rows(r.w,r.h,0.8,(thick-1.6).max(1.));
        if bound.is_empty()||accent.is_empty()||area(&bound)>=u64::from(r.w)*u64::from(r.h){
            return Err("mark outline unavailable".into())
        }
        let pix=c.generate_id().map_err(err)?;
        let gc=c.generate_id().map_err(err)?;
        let w=c.generate_id().map_err(err)?;
        c.create_pixmap(s.root_depth,pix,root,r.w,r.h).map_err(err)?.check().map_err(err)?;
        c.create_gc(gc,pix,&CreateGCAux::new().foreground(s.black_pixel)).map_err(err)?.check().map_err(err)?;
        c.poly_fill_rectangle(pix,gc,&[Rectangle{x:0,y:0,width:r.w,height:r.h}]).map_err(err)?.check().map_err(err)?;
        c.change_gc(gc,&xproto::ChangeGCAux::new().foreground(self.accent)).map_err(err)?.check().map_err(err)?;
        c.poly_fill_rectangle(pix,gc,&accent).map_err(err)?.check().map_err(err)?;
        // Override redirect; no focus request, keyboard input, app activation,
        // pointer mutation or window-manager title. The WM_PID tags our own
        // structural surface for the existing native input exclusion.
        c.create_window(s.root_depth,w,root,r.x,r.y,r.w,r.h,0,WindowClass::INPUT_OUTPUT,s.root_visual,
            &CreateWindowAux::new().override_redirect(1).background_pixmap(pix)).map_err(err)?.check().map_err(err)?;
        self.window=Some(w);
        let pid=c.intern_atom(false,b"_NET_WM_PID").map_err(err)?.reply().map_err(err)?.atom;
        c.change_property32(xproto::PropMode::REPLACE,w,pid,AtomEnum::CARDINAL,&[std::process::id()]).map_err(err)?.check().map_err(err)?;
        c.shape_rectangles(shape::SO::SET,shape::SK::BOUNDING,ClipOrdering::UNSORTED,w,0,0,&bound).map_err(err)?.check().map_err(err)?;
        // This is mandatory, not a WM hint. Verify it before ever mapping.
        c.shape_rectangles(shape::SO::SET,shape::SK::INPUT,ClipOrdering::UNSORTED,w,0,0,&[]).map_err(err)?.check().map_err(err)?;
        if !c.shape_get_rectangles(w,shape::SK::INPUT).map_err(err)?.reply().map_err(err)?.rectangles.is_empty(){
            return Err("native mark input region is nonempty".into())
        }
        c.free_gc(gc).map_err(err)?.check().map_err(err)?;
        c.free_pixmap(pix).map_err(err)?.check().map_err(err)?; // window retains background pixmap
        c.map_window(w).map_err(err)?.check().map_err(err)?;
        c.sync().map_err(err)?;
        let a=c.get_window_attributes(w).map_err(err)?.reply().map_err(err)?;
        let g=c.get_geometry(w).map_err(err)?.reply().map_err(err)?;
        let b=c.shape_get_rectangles(w,shape::SK::BOUNDING).map_err(err)?.reply().map_err(err)?;
        let input=c.shape_get_rectangles(w,shape::SK::INPUT).map_err(err)?.reply().map_err(err)?;
        if !a.override_redirect||a.map_state!=MapState::VIEWABLE||g.root!=root
          ||(g.x,g.y,g.width,g.height)!=(r.x,r.y,r.w,r.h)
          ||c.query_tree(w).map_err(err)?.reply().map_err(err)?.parent!=root
          ||area(&b.rectangles)!=area(&bound)||!input.rectangles.is_empty()
          ||!c.shape_query_extents(w).map_err(err)?.reply().map_err(err)?.bounding_shaped{
            return Err("native mark map/outline/input-mask witness unavailable".into())
        }
        self.expiry=Some(Instant::now()+Duration::from_millis(TTL_MS));Ok(())
    }
}
impl Drop for Renderer{fn drop(&mut self){let _=self.clear();/* Connection close removes all resources if a destroy failed. */}}
struct FrameInfo{seq:u32,plan:CapturePlan,size:[u32;2]}
pub struct X11Mark{renderer:Option<Renderer>,active:bool,frames:VecDeque<FrameInfo>}
impl X11Mark{
    pub fn connect()->Result<Self,String>{Ok(Self{renderer:Some(Renderer::connect()?),active:true,frames:VecDeque::new()})}
    fn clear_mark(&mut self){
        if self.renderer.as_mut().is_some_and(|r|r.clear().is_err()){self.renderer.take();}
    }
}
impl NativeEffects for X11Mark{
    fn c3_mark_available(&self)->bool{self.active&&self.renderer.is_some()}
    fn frame(&mut self,seq:u32,plan:&CapturePlan,size:[u32;2]){
        if !self.active{return}
        if self.frames.back().is_some_and(|f|f.plan!=*plan||f.size!=size){self.frames.clear();self.clear_mark();}
        self.frames.push_back(FrameInfo{seq,plan:plan.clone(),size});while self.frames.len()>16{self.frames.pop_front();}
    }
    fn frame_lost(&mut self){self.frames.clear();self.clear_mark();}
    fn presentation_tick(&mut self){
        if self.renderer.as_ref().and_then(|r|r.expiry).is_some_and(|until|Instant::now()>=until){self.clear_mark();}
    }
    fn c3_circle(&mut self,seq:u32,c:[i64;2],radius:i64)->Result<C3MarkReceipt,String>{
        if !self.c3_mark_available(){return Err("actual X11 mark renderer unavailable".into())}
        let f=self.frames.iter().find(|f|f.seq==seq).ok_or("stale native mark frame")?;
        let current=self.frames.back().ok_or("current native mark frame unavailable")?;
        if f.plan!=current.plan||f.size!=current.size{return Err("native mark mapping changed".into())}
        let r=global_rect(&f.plan,f.size,c,radius).ok_or("native mark outside actual visible frame")?;
        let result=self.renderer.as_mut().ok_or("native mark renderer unavailable")?.paint(r);
        if let Err(e)=result{self.renderer.take();return Err(e)}
        Ok(C3MarkReceipt{v:1,kind:"circle",mapped:true,input_passthrough:true,frame_seq:seq,ttl_ms:TTL_MS as u32})
    }
    // Never inherit the old generic registered-app/legacy draw adapter.
    fn open(&mut self,_:&str,_:Option<TargetBinding>,_:bool)->Result<Value,String>{Err("C3 mark is presentation only".into())}
    fn supports_draw(&self,_:&WireCommand)->bool{false}
    fn draw(&mut self,_:&WireCommand)->Option<Result<Value,String>>{None}
    fn clear(&mut self){self.clear_mark()}
    fn stop(&mut self){self.active=false;self.frame_lost();self.renderer.take();}
}
#[cfg(test)]mod tests{
    use super::*;
    fn plan()->CapturePlan{CapturePlan{region:[10.,20.,1280.,800.],keep:None,windows:None,
        hide:vec![],target_pid:None,hide_password_managers:true}}
    #[test]fn actual_centre_radius_scaled_bounded_unclipped_no_hidden_area(){
        let mut p=plan();let r=global_rect(&p,[640,400],[100,100],20).unwrap();
        assert_eq!(r,Rect{x:171,y:181,w:80,h:80});
        p.hide.push([208.,210.,10.,10.]);assert!(global_rect(&p,[640,400],[100,100],20).is_none());
        let p=plan();for(c,radius)in [([1,100],6),([638,100],6),([100,2],6),([100,100],257),([100,100],3)]{
           assert!(global_rect(&p,[640,400],c,radius).is_none());
        }
    }
    #[test]fn hollow_outline_bounded_scanlines_accent_never_outside(){
        for(w,h)in [(8,8),(80,80),(80,120),(1024,1024)]{
            let thick=(f64::from(w.min(h))/4.).clamp(2.,6.);
            let b=ring_rows(w,h,0.,thick);let a=ring_rows(w,h,0.8,(thick-1.6).max(1.));
            assert!(!b.is_empty()&&!a.is_empty());assert!(b.len()<=2*usize::from(h));
            assert!(area(&b)<u64::from(w)*u64::from(h));
            let inside=|x:i16,y:i16|b.iter().any(|r|x>=r.x&&i32::from(x)<i32::from(r.x)+i32::from(r.width)&&y==r.y);
            assert!(!inside((w/2) as i16,(h/2) as i16));
            for r in a{for x in r.x..r.x+r.width as i16{assert!(inside(x,r.y));}}
        }
    }
}
