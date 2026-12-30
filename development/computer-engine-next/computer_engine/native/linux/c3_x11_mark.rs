//! C3-only display mark: actual X11 XShape outlined, input-transparent
//! window; no XTest, no alternate capture or app launch. The original
//! selected display/frame and NativeEffects lifetime own it.
use std::{collections::VecDeque,time::{Duration,Instant}};
use freefall_client_core::{plan::Mapping,privacy::{CapturePlan,TargetBinding},protocol::WireCommand,
    session::{C3MarkReceipt,NativeEffects}};
use serde_json::Value;
use freefall_client_core::c3_annotation::Annotation;
use crate::c3_text_raster::TextApi;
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
struct Layer{born:Instant,window:Window,rect:Rect,expiry:Instant,answer:bool,answer_text:bool}
struct Renderer{conn:RustConnection,screen:usize,layers:Vec<Layer>,accent:u32,text:Option<&'static TextApi>}
impl Renderer{
    fn connect()->Result<Self,String>{
        // Capability preflight only. No window, capture or input before
        // original authenticated scoped consent completes.
        let (conn,screen)=RustConnection::connect(None).map_err(err)?;
        let shape=conn.shape_query_version().map_err(err)?.reply().map_err(err)?;
        if (shape.major_version,shape.minor_version)<(1,1){return Err("XShape input masking unavailable".into())}
        let s=&conn.setup().roots[screen];
        let accent=conn.alloc_color(s.default_colormap,0xffff,0xb928,0x3018).map_err(err)?.reply().map_err(err)?.pixel;
        let text=TextApi::open().filter(|api|api.raster("x² + √2").is_some());
        Ok(Self{conn,screen,layers:vec![],accent,text})
    }
    fn remove(&mut self,mut filter:impl FnMut(&Layer)->bool)->Result<(),String>{
        for i in (0..self.layers.len()).rev(){
            if filter(&self.layers[i]){
                let l=self.layers.remove(i);
                if std::env::var_os("KOUWEN_CORE_METRICS").is_some(){
                    eprintln!("kw_ink remove lifetime_ms={} expired={}",l.born.elapsed().as_millis(),Instant::now()>=l.expiry);
                }
                self.conn.destroy_window(l.window).map_err(err)?.check().map_err(err)?;
            }
        }
        self.conn.sync().map_err(err)?;Ok(())
    }
    fn clear(&mut self)->Result<(),String>{self.remove(|_|true)}
    fn expire(&mut self)->Result<(),String>{
        let now=Instant::now();
        if self.layers.iter().any(|l|l.expiry<=now){self.remove(|l|l.expiry<=now)?}Ok(())
    }
    fn paint(&mut self,r:Rect)->Result<(),String>{
        let thick=(f64::from(r.w.min(r.h))/4.).clamp(2.,6.);
        let bound=ring_rows(r.w,r.h,0.,thick);
        let accent=ring_rows(r.w,r.h,0.8,(thick-1.6).max(1.));
        if area(&bound)>=u64::from(r.w)*u64::from(r.h){return Err("mark outline unavailable".into())}
        self.paint_rows(r,&bound,&accent,TTL_MS,false,false)
    }
    fn paint_rows(&mut self,r:Rect,bound:&[Rectangle],accent:&[Rectangle],ttl:u64,answer:bool,answer_text:bool)->Result<(),String>{
        self.expire()?;
        let c=&self.conn;let s=&c.setup().roots[self.screen];let root=s.root;
        if self.layers.len()>=32||self.layers.iter().map(|l|u64::from(l.rect.w)*u64::from(l.rect.h)).sum::<u64>()+
            u64::from(r.w)*u64::from(r.h)>8_000_000{return Err("annotation layer budget reached; erase or clear".into())}
        if r.x<0||r.y<0||i32::from(r.x)+i32::from(r.w)>i32::from(s.width_in_pixels)
          ||i32::from(r.y)+i32::from(r.h)>i32::from(s.height_in_pixels){return Err("mark outside live X root".into())}
        if bound.is_empty()||accent.is_empty()||bound.len()>24_000||accent.len()>24_000{
            return Err("mark raster unavailable".into())
        }
        let pix=c.generate_id().map_err(err)?;
        let gc=c.generate_id().map_err(err)?;
        let w=c.generate_id().map_err(err)?;
        c.create_pixmap(s.root_depth,pix,root,r.w,r.h).map_err(err)?.check().map_err(err)?;
        c.create_gc(gc,pix,&CreateGCAux::new().foreground(s.black_pixel)).map_err(err)?.check().map_err(err)?;
        c.poly_fill_rectangle(pix,gc,&[Rectangle{x:0,y:0,width:r.w,height:r.h}]).map_err(err)?.check().map_err(err)?;
        c.change_gc(gc,&xproto::ChangeGCAux::new().foreground(self.accent)).map_err(err)?.check().map_err(err)?;
        c.poly_fill_rectangle(pix,gc,&accent).map_err(err)?.check().map_err(err)?;
        // Inspect only the private backing pixmap, never desktop contents.
        let sample=accent[0];
        let pixel=c.get_image(xproto::ImageFormat::Z_PIXMAP,pix,sample.x,sample.y,1,1,u32::MAX)
            .map_err(err)?.reply().map_err(err)?;
        if pixel.data.iter().all(|b|*b==0){return Err("empty ink backing pixel".into())}
        // Override redirect; no focus request, keyboard input, app activation,
        // pointer mutation or window-manager title. The WM_PID tags our own
        // structural surface for the existing native input exclusion.
        c.create_window(s.root_depth,w,root,r.x,r.y,r.w,r.h,0,WindowClass::INPUT_OUTPUT,s.root_visual,
            &CreateWindowAux::new().override_redirect(1).background_pixmap(pix)).map_err(err)?.check().map_err(err)?;
        self.layers.push(Layer{born:Instant::now(),window:w,rect:r,expiry:Instant::now()+Duration::from_millis(ttl),answer,answer_text});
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
        if std::env::var_os("KOUWEN_CORE_METRICS").is_some(){
            eprintln!("kw_ink mapped pixels={} layers={} ttl_ms={ttl}",area(accent),self.layers.len());
        }
        Ok(())
    }
}
impl Drop for Renderer{fn drop(&mut self){let _=self.clear();/* Connection close removes all resources if a destroy failed. */}}
fn rect_values(r:Rect)->[f64;4]{[f64::from(r.x),f64::from(r.y),f64::from(r.w),f64::from(r.h)]}
fn checked_rect(plan:&CapturePlan,x:i32,y:i32,w:i32,h:i32)->Option<Rect>{
    if plan.keep.is_some()||plan.target_pid.is_some()||plan.region.iter().any(|v|!v.is_finite())
        ||x<0||y<0||w<1||h<1||w>1024||h>1024||x>i16::MAX as i32||y>i16::MAX as i32{return None}
    let r=Rect{x:x as i16,y:y as i16,w:w as u16,h:h as u16};let v=rect_values(r);
    if v[0]<plan.region[0]||v[1]<plan.region[1]||v[0]+v[2]>plan.region[0]+plan.region[2]
      ||v[1]+v[3]>plan.region[1]+plan.region[3]||plan.hide.iter().any(|h|overlaps(v,*h)){return None}
    Some(r)
}
fn mapped_point(plan:&CapturePlan,size:[u32;2],p:[i64;2])->Option<[i32;2]>{
    if size.contains(&0)||p[0]<0||p[1]<0||p[0]>=i64::from(size[0])||p[1]>=i64::from(size[1]){return None}
    let (x,y)=Mapping{region:plan.region,frame:size}.to_global(p[0],p[1]).ok()?;
    if !x.is_finite()||!y.is_finite()||x<0.||y<0.||x>i16::MAX as f64||y>i16::MAX as f64{return None}
    Some([x.floor() as i32,y.floor() as i32])
}
fn rows(bits:&[bool],w:u16,h:u16)->Vec<Rectangle>{
    let mut out=vec![];
    for y in 0..h{
        let mut x=0;
        while x<w{
            if !bits[usize::from(y)*usize::from(w)+usize::from(x)]{x+=1;continue}
            let start=x;while x<w&&bits[usize::from(y)*usize::from(w)+usize::from(x)]{x+=1}
            out.push(Rectangle{x:start as i16,y:y as i16,width:x-start,height:1});
        }
    }
    out
}
fn halo(bits:&[bool],w:u16,h:u16)->Vec<bool>{
    let mut out=bits.to_vec();
    for y in 0..i32::from(h){for x in 0..i32::from(w){
        if !bits[(y*i32::from(w)+x) as usize]{continue}
        for j in (y-1).max(0)..=(y+1).min(i32::from(h)-1){for i in (x-1).max(0)..=(x+1).min(i32::from(w)-1){
            out[(j*i32::from(w)+i) as usize]=true;
        }}
    }}out
}
fn path_raster(plan:&CapturePlan,pts:&[[i32;2]])->Option<(Rect,Vec<bool>)>{
    if pts.len()<2||pts.len()>52||pts.iter().all(|p|*p==pts[0]){return None}
    let left=pts.iter().map(|p|p[0]).min()?-4;let top=pts.iter().map(|p|p[1]).min()?-4;
    let right=pts.iter().map(|p|p[0]).max()?+5;let bottom=pts.iter().map(|p|p[1]).max()?+5;
    let rect=checked_rect(plan,left,top,right-left,bottom-top)?;
    let w=i32::from(rect.w);let h=i32::from(rect.h);let mut bits=vec![false;(w*h) as usize];
    for pair in pts.windows(2){
        let (a,b)=(pair[0],pair[1]);let dx=b[0]-a[0];let dy=b[1]-a[1];let count=dx.abs().max(dy.abs()).max(1);
        // Integer-bounded samples of actual line in global display pixels.
        for i in 0..=count{
            let cx=a[0]+((f64::from(dx)*f64::from(i)/f64::from(count)).round() as i32)-left;
            let cy=a[1]+((f64::from(dy)*f64::from(i)/f64::from(count)).round() as i32)-top;
            for y in (cy-2).max(0)..=(cy+2).min(h-1){for x in (cx-2).max(0)..=(cx+2).min(w-1){
                if (x-cx)*(x-cx)+(y-cy)*(y-cy)<=5{bits[(y*w+x) as usize]=true}
            }}
        }
    }
    Some((rect,bits))
}
fn annotation_raster(plan:&CapturePlan,size:[u32;2],shape:&Annotation,text:Option<&TextApi>)->Option<(Rect,Vec<bool>)>{
    let map=|p|mapped_point(plan,size,p);
    match shape{
        Annotation::Line(a,b)=>path_raster(plan,&[map(*a)?,map(*b)?]),
        Annotation::Arrow(a,b)=>{
            let a=map(*a)?;let b=map(*b)?;
            let dx=f64::from(b[0]-a[0]);let dy=f64::from(b[1]-a[1]);let len=dx.hypot(dy);
            if len<5.{return None}let h=(len*0.25).clamp(5.,14.);let u=dx/len;let v=dy/len;
            let tip=|side:f64|[(f64::from(b[0])-h*u+side*h*0.6*v).round() as i32,
                              (f64::from(b[1])-h*v-side*h*0.6*u).round() as i32];
            path_raster(plan,&[a,b,tip(-1.),b,tip(1.)])
        },
        Annotation::Stroke(pts)=>path_raster(plan,&pts.iter().copied().map(map).collect::<Option<Vec<_>>>()?),
        Annotation::Highlight([x,y,w,h])=>{
            let a=map([*x,*y])?;let b=map([x+w-1,y+h-1])?;
            if b[0]<=a[0]||b[1]<=a[1]{return None}
            path_raster(plan,&[a,[b[0],a[1]],b,[a[0],b[1]],a])
        },
        Annotation::Text(p,t)|Annotation::SizedText(p,t,_)=>{
            let points=if let Annotation::SizedText(_,_,s)=shape{*s}else{13};
            let [x,y]=map(*p)?;let r=text?.sized(t,points)?;
            Some((checked_rect(plan,x,y,i32::from(r.width),i32::from(r.height))?,r.bits))
        },
        _=>None
    }
}
fn paint_annotation(renderer:&mut Renderer,plan:&CapturePlan,size:[u32;2],shape:&Annotation,raster:Option<(Rect,Vec<bool>)>,answer:bool)->Result<(),String>{
    if plan.keep.is_some()||plan.target_pid.is_some()||size.contains(&0){return Err("annotation requires exact selected display".into())}
    match shape{
        Annotation::Clear=>renderer.clear(),
        Annotation::Undo=>{
            renderer.expire()?;
            let last=renderer.layers.last().map(|l|l.window);
            renderer.remove(|l|Some(l.window)==last)
        },
        Annotation::Erase([x,y,w,h])=>{
            let a=mapped_point(plan,size,[*x,*y]).ok_or("erase origin unavailable")?;
            let b=mapped_point(plan,size,[x+w-1,y+h-1]).ok_or("erase endpoint unavailable")?;
            let r=[f64::from(a[0]),f64::from(a[1]),f64::from(b[0]-a[0]+1),f64::from(b[1]-a[1]+1)];
            renderer.remove(|l|overlaps(rect_values(l.rect),r))
        },
        _=>{
            let (r,bits)=raster.ok_or("annotation raster unavailable")?;
            let bound=rows(&halo(&bits,r.w,r.h),r.w,r.h);let accent=rows(&bits,r.w,r.h);
            renderer.paint_rows(r,&bound,&accent,u64::from(shape.ttl_ms()),answer,answer&&matches!(shape,Annotation::Text(..)|Annotation::SizedText(..)))
        }
    }
}
// Model coordinates select the column/anchor; only genuine text rectangle
// collisions get native typography spacing. Never move C marks or other A
// geometries; never cross the selected scope/private rectangles. Search the
// closest free row below, then above as a bounded fallback at the screen edge.
fn answer_text_rect(plan:&CapturePlan,r:Rect,existing:impl Iterator<Item=Rect>)->Option<Rect>{
    let existing:Vec<_>=existing.collect();
    let x=i32::from(r.x);let y=i32::from(r.y);let w=i32::from(r.w);let h=i32::from(r.h);
    let gap=4;
    let conflict=|a:Rect,b:Rect| x<i32::from(b.x)+i32::from(b.w)+gap
        &&i32::from(b.x)<x+w+gap
        &&i32::from(a.y)<i32::from(b.y)+i32::from(b.h)+gap
        &&i32::from(b.y)<i32::from(a.y)+h+gap;
    if !existing.iter().any(|b|conflict(r,*b)){return Some(r)}
    // Candidate rows come only from actual measured rectangle boundaries,
    // not arbitrary offsets. Prefer the requested vertical flow.
    let mut down:Vec<_>=existing.iter().map(|b|i32::from(b.y)+i32::from(b.h)+gap).filter(|v|*v>y).collect();
    down.sort_unstable();down.dedup();
    let mut up:Vec<_>=existing.iter().map(|b|i32::from(b.y)-h-gap).filter(|v|*v<y).collect();
    up.sort_unstable_by(|a,b|b.cmp(a));up.dedup();
    down.into_iter().chain(up).filter_map(|v|checked_rect(plan,x,v,w,h))
        .find(|a|!existing.iter().any(|b|conflict(*a,*b)))
}
struct FrameInfo{seq:u32,plan:CapturePlan,size:[u32;2],seen:Instant}
pub struct X11Mark{renderer:Option<Renderer>,active:bool,frames:VecDeque<FrameInfo>}
impl X11Mark{
    pub fn connect()->Result<Self,String>{Ok(Self{renderer:Some(Renderer::connect()?),active:true,frames:VecDeque::new()})}
    fn clear_mark(&mut self){
        if self.renderer.as_mut().is_some_and(|r|r.clear().is_err()){self.renderer.take();}
    }
    fn annotate(&mut self,seq:u32,shape:&Annotation,answer:bool,first:Option<bool>)->Result<C3MarkReceipt,String>{
        if !self.c3_annotation_available(){return Err("actual X11 annotation unavailable".into())}
        let f=self.frames.iter().find(|f|f.seq==seq&&f.seen.elapsed()<=Duration::from_secs(8)).ok_or("stale native annotation frame")?;
        let current=self.frames.back().ok_or("current native annotation frame unavailable")?;
        if f.plan!=current.plan||f.size!=current.size{return Err("native annotation mapping changed".into())}
        let renderer=self.renderer.as_mut().ok_or("native annotation renderer unavailable")?;
        // Bad model geometry or unavailable glyphs must fail without
        // removing valid prior annotations. Resolve raster before X calls.
        let mut raster=if matches!(shape,Annotation::Clear|Annotation::Erase(..)|Annotation::Undo){None}
            else{Some(annotation_raster(&f.plan,f.size,shape,renderer.text).ok_or("annotation outside actual visible geometry or font unavailable")?)};
        if answer{
            if let Err(e)=renderer.expire(){self.renderer.take();return Err(e)}
            // A new answer replaces only prior A surfaces after the first
            // valid raster is known. Explicit clear/erase retains its normal
            // semantics; C drawing is not otherwise removed.
            let replace=first==Some(false)&&raster.is_some();
            if matches!(shape,Annotation::Text(..)|Annotation::SizedText(..)){
                if let Some((r,_))=raster.as_mut(){
                    let adjusted=answer_text_rect(&f.plan,*r,renderer.layers.iter()
                        .filter(|l|l.answer_text&&!replace).map(|l|l.rect))
                        .ok_or("annotation outside actual visible geometry or font unavailable")?;
                    if adjusted!=*r&&std::env::var_os("KOUWEN_CORE_METRICS").is_some(){eprintln!("kw_ink answer_text_spacing=1");}
                    *r=adjusted;
                }
            }
            if replace{if let Err(e)=renderer.remove(|l|l.answer){self.renderer.take();return Err(e)}}
        }
        let result=paint_annotation(renderer,&f.plan,f.size,shape,raster,answer);
        if let Err(e)=result{
            // An X error cannot prove map/unmap state. Remove the dedicated
            // connection and all its surfaces rather than reporting success.
            self.renderer.take();return Err(e)
        }
        if std::env::var_os("KOUWEN_CORE_METRICS").is_some(){eprintln!("kw_ink kind={}",shape.kind())}
        Ok(C3MarkReceipt{v:2,kind:shape.kind(),mapped:true,input_passthrough:true,frame_seq:seq,ttl_ms:shape.ttl_ms(),geometry:None})
    }
}
impl NativeEffects for X11Mark{
    fn c3_mark_available(&self)->bool{self.active&&self.renderer.is_some()}
    fn frame(&mut self,seq:u32,plan:&CapturePlan,size:[u32;2]){
        if !self.active{return}
        if self.frames.back().is_some_and(|f|f.plan!=*plan||f.size!=size){self.frames.clear();self.clear_mark();}
        self.frames.push_back(FrameInfo{seq,plan:plan.clone(),size,seen:Instant::now()});
        // Core separately verifies signed capture age, epoch and source;
        // this renderer keeps only the exact corresponding capture geometry.
        while self.frames.len()>128||self.frames.front().is_some_and(|f|f.seen.elapsed()>Duration::from_secs(8)){self.frames.pop_front();}
    }
    fn frame_lost(&mut self){self.frames.clear();self.clear_mark();}
    fn presentation_tick(&mut self){
        if self.renderer.as_mut().is_some_and(|r|r.expire().is_err()){self.renderer.take();}
    }
    fn c3_circle(&mut self,seq:u32,c:[i64;2],radius:i64)->Result<C3MarkReceipt,String>{
        if !self.c3_mark_available(){return Err("actual X11 mark renderer unavailable".into())}
        let f=self.frames.iter().find(|f|f.seq==seq).ok_or("stale native mark frame")?;
        let current=self.frames.back().ok_or("current native mark frame unavailable")?;
        if f.plan!=current.plan||f.size!=current.size{return Err("native mark mapping changed".into())}
        let r=global_rect(&f.plan,f.size,c,radius).ok_or("native mark outside actual visible frame")?;
        let result=self.renderer.as_mut().ok_or("native mark renderer unavailable")?.paint(r);
        if let Err(e)=result{self.renderer.take();return Err(e)}
        if std::env::var_os("KOUWEN_CORE_METRICS").is_some(){eprintln!("kw_ink kind=circle")}
        Ok(C3MarkReceipt{v:1,kind:"circle",mapped:true,input_passthrough:true,frame_seq:seq,ttl_ms:TTL_MS as u32,geometry:Some([i32::from(r.x),i32::from(r.y),i32::from(r.w),i32::from(r.h)])})
    }
    fn c3_annotation_available(&self)->bool{self.c3_mark_available()}
    fn c3_annotation_text_available(&self)->bool{self.active&&self.renderer.as_ref().is_some_and(|r|r.text.is_some())}
    fn c3_annotation(&mut self,seq:u32,shape:&Annotation)->Result<C3MarkReceipt,String>{self.annotate(seq,shape,false,None)}
    fn c3_answer_annotation(&mut self,seq:u32,shape:&Annotation,first:Option<bool>)->Result<C3MarkReceipt,String>{self.annotate(seq,shape,true,first)}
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
    #[test]fn arrow_stroke_highlight_real_raster_clipping_and_mask(){
        let p=plan();let f=[640,400];let marks=[
            Annotation::Arrow([100,100],[170,140]),Annotation::Stroke(vec![[100,100],[120,80],[150,120],[100,100]]),
            Annotation::Highlight([100,100,60,30])];
        for shape in marks{
            let (r,bits)=annotation_raster(&p,f,&shape,None).unwrap();
            let a=rows(&bits,r.w,r.h);let b=rows(&halo(&bits,r.w,r.h),r.w,r.h);
            assert!(!a.is_empty()&&area(&a)<=area(&b));assert!(area(&b)<u64::from(r.w)*u64::from(r.h));
            let mut hidden=p.clone();hidden.hide.push(rect_values(r));
            assert!(annotation_raster(&hidden,f,&shape,None).is_none());
        }
        assert!(annotation_raster(&p,f,&Annotation::Line([0,0],[20,20]),None).is_none());
    }
    #[test]fn actual_native_formula_and_chinese_text_raster_when_available(){
        let Some(api)=TextApi::open()else{return};
        let (r,bits)=annotation_raster(&plan(),[640,400],&Annotation::Text([90,80],"解：x²+√2=3".into()),Some(api))
            .expect("installed native Chinese/formula glyph coverage");
        assert!(area(&rows(&bits,r.w,r.h))>0);
        assert!(annotation_raster(&plan(),[640,400],&Annotation::Text([639,399],"x²".into()),Some(api)).is_none());
    }
    #[test]
    #[ignore="run only with dedicated Xvfb test display; never real desktop"]
    fn isolated_xvfb_real_overlay_multi_layer_text_undo_erase_and_stop(){
        // The runner must explicitly provide a fresh Xvfb display. Reject
        // normal user DISPLAY values and require an explicit sandbox flag.
        assert_eq!(std::env::var("KOUWEN_ANNOTATION_ISOLATED_XVFB").as_deref(),Ok("yes"));
        let display=std::env::var("DISPLAY").unwrap();
        assert!(display.strip_prefix(':').and_then(|n|n.parse::<u32>().ok()).is_some_and(|n|n>=100));
        let mut mark=X11Mark::connect().unwrap();
        let p=CapturePlan{region:[0.,0.,1024.,768.],keep:None,windows:None,
            hide:vec![],target_pid:None,hide_password_managers:true};
        mark.frame(1,&p,[1024,768]);
        let pointer=|mark:&X11Mark|{
            let r=mark.renderer.as_ref().unwrap();let root=r.conn.setup().roots[r.screen].root;
            let q=r.conn.query_pointer(root).unwrap().reply().unwrap();(q.root_x,q.root_y,q.mask)
        };
        let root_pixels=|mark:&X11Mark|{
            let r=mark.renderer.as_ref().unwrap();let root=r.conn.setup().roots[r.screen].root;
            r.conn.get_image(xproto::ImageFormat::Z_PIXMAP,root,0,0,1024,768,u32::MAX).unwrap().reply().unwrap().data
        };
        let background=root_pixels(&mark);
        let initial=pointer(&mark);
        mark.c3_circle(1,[180,120],24).unwrap();
        assert_ne!(root_pixels(&mark),background);
        for a in [
            Annotation::Arrow([300,100],[380,160]),
            Annotation::Stroke(vec![[550,60],[578,145],[505,92],[595,92],[522,145],[550,60]]),
            Annotation::Highlight([80,260,140,65]),
            Annotation::Text([300,260],"解：x² + √2 = 3".into()),
        ]{
            let before=root_pixels(&mark);
            let receipt=mark.c3_annotation(1,&a).unwrap();
            assert_ne!(root_pixels(&mark),before,"no new pixels for {}",a.kind());
            assert_eq!((receipt.v,receipt.kind,receipt.frame_seq,receipt.ttl_ms),(2,a.kind(),1,60000));
            assert!(receipt.mapped&&receipt.input_passthrough);
        }
        // Invalid glyph/geometry leaves previous good layers visible.
        assert!(mark.c3_annotation(1,&Annotation::Text([1023,767],"x²".into())).is_err());
        {
            let r=mark.renderer.as_ref().unwrap();assert_eq!(r.layers.len(),5);
            for l in &r.layers{
                let c=&r.conn;
                assert_eq!(c.get_window_attributes(l.window).unwrap().reply().unwrap().map_state,MapState::VIEWABLE);
                assert!(c.shape_get_rectangles(l.window,shape::SK::INPUT).unwrap().reply().unwrap().rectangles.is_empty());
                assert!(c.shape_query_extents(l.window).unwrap().reply().unwrap().bounding_shaped);
                let image=c.get_image(xproto::ImageFormat::Z_PIXMAP,l.window,0,0,l.rect.w,l.rect.h,u32::MAX).unwrap().reply().unwrap();
                assert!(image.data.iter().any(|b|*b!=0),"actual rendered native pixels missing");
            }
        }
        assert_ne!(root_pixels(&mark),background,"visible root image must contain real ink");
        assert_eq!(pointer(&mark),initial);
        mark.c3_annotation(1,&Annotation::Undo).unwrap();
        assert_eq!(mark.renderer.as_ref().unwrap().layers.len(),4);
        mark.c3_annotation(1,&Annotation::Erase([280,85,150,100])).unwrap();
        assert_eq!(mark.renderer.as_ref().unwrap().layers.len(),3);
        mark.c3_annotation(1,&Annotation::Clear).unwrap();
        assert!(mark.renderer.as_ref().unwrap().layers.is_empty());
        assert_eq!(root_pixels(&mark),background,"clear must restore original root pixels");
        assert_eq!(pointer(&mark),initial);
        mark.c3_circle(1,[180,120],24).unwrap();
        let small=annotation_raster(&p,[1024,768],&Annotation::Text([100,300],"x²".into()),mark.renderer.as_ref().unwrap().text).unwrap().0;
        mark.c3_annotation(1,&Annotation::SizedText([100,300],"x²".into(),24)).unwrap();
        assert!(mark.renderer.as_ref().unwrap().layers.last().unwrap().rect.h>small.h);
        mark.frame_lost();
        assert!(mark.renderer.as_ref().unwrap().layers.is_empty());
        mark.stop();assert!(!mark.c3_annotation_available());
        assert!(mark.c3_annotation(1,&Annotation::Clear).is_err());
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
