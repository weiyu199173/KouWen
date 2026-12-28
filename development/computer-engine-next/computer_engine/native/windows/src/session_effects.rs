//! Windows adapter instantiated INSIDE the same verified Freefall Client.
//! No RPC listener, extra approval, or second planner. Build with the audited
//! Windows-only staging patch, never modify pristine upstream sources.
use crate::{application::{self,RegisteredApps,ResultState,Window},ink::{Frame,InkSession,Rect,Shape,InkSurface,RichStyle}};
use freefall_client_core::{privacy::{CapturePlan,TargetBinding},protocol::{WireCommand,AxElement,brain::{DrawEvent,DrawKind,DrawBy}},session::NativeEffects};
use serde_json::{Value,json};
#[cfg(feature="owner-gui")]use crate::clipboard::{self,Picture,ClipboardReceipt};
#[cfg(feature="owner-gui")]use freefall_client_core::{protocol::brain::{InkDraw,InkShape},session::GuideTarget};
fn rect([x,y,w,h]:[f64;4])->Rect{Rect{x,y,w,h}}
fn subtract(r:Rect,h:Rect)->Vec<Rect>{
    let Some(i)=r.intersect(h)else{return vec![r]};
    [Rect{x:r.x,y:r.y,w:r.w,h:i.y-r.y},Rect{x:r.x,y:i.y+i.h,w:r.w,h:r.y+r.h-i.y-i.h},Rect{x:r.x,y:i.y,w:i.x-r.x,h:i.h},Rect{x:i.x+i.w,y:i.y,w:r.x+r.w-i.x-i.w,h:i.h}].into_iter().filter(|r|r.valid()).collect()
}
fn frame(seq:u32,plan:&CapturePlan,size:[u32;2])->Frame{
    let physical=rect(plan.region);let mut clips=plan.keep.as_ref().map(|r|r.iter().copied().map(rect).collect()).unwrap_or_else(||vec![physical]);
    for hide in &plan.hide{clips=clips.into_iter().flat_map(|r|subtract(r,rect(*hide))).collect()}
    Frame{generation:1,sequence:seq as u64,pixels:size,physical,allowed:clips}
}
/// Use the upstream Rust parser (parity with Python) for every supported
/// drawing. Rich coordinate primitives are supported here, but do not yet
/// advertise rich draw until IDs/keep/element-following/dismissal are complete.
use freefall_lines::{commands::{self,Parsed,Command,Elements},draw};
use std::time::{Duration,Instant};
enum NativeDraw{Clear,EraseName(String),EraseArea(Rect),Mark(Shape)}
fn parsed_draw(line:&str,pixels:Option<[u32;2]>)->Option<Result<Command,String>>{
    let (w,h)=pixels.map_or((None,None),|[w,h]|(Some(w as i64),Some(h as i64)));
    match commands::parse_line(line,w,h,0,None,true)?{
        Parsed::Command(c) if draw::is_any_draw_verb(&c.verb)=>Some(Ok(c)),
        Parsed::Rejected(r) if line.split_whitespace().next().is_some_and(|v|draw::is_draw_verb(&draw::alias(v))||v=="ink")=>Some(Err(r.reason)),
        _=>None
    }
}
fn native_draw(c:&Command)->Result<NativeDraw,String>{
    let a=&c.args;let n=|k:&str|a.get(k).and_then(Value::as_f64).ok_or_else(||format!("missing drawing geometry {k}"));
    let get_text=|| a.get("text").and_then(Value::as_str).map(str::to_owned).ok_or("missing drawing text".to_string());
    if c.verb.starts_with("el_"){return Err("element-linked drawing is not yet supported by this native renderer".into())}
    let point=||Ok::<_,String>([n("x")?,n("y")?]);
    let shape=match c.verb.as_str(){
      "clear"=>return Ok(NativeDraw::Clear),
      "erase"=>return Ok(if let Some(id)=a.get("id").and_then(Value::as_str){NativeDraw::EraseName(id.to_owned())}else{NativeDraw::EraseArea(Rect{x:n("x")?,y:n("y")?,w:n("w")?,h:n("h")?})}),
      "circle"=>{let r=n("r")?;Shape::Circle(Rect{x:n("x")?-r,y:n("y")?-r,w:2.*r,h:2.*r})},
      "box"|"highlight"|"ellipse"=>{let r=Rect{x:n("x")?,y:n("y")?,w:n("w")?,h:n("h")?};match c.verb.as_str(){"ellipse"=>Shape::Circle(r),"highlight"=>Shape::Highlight(r),_=>Shape::Rect(r)}},
      "line"|"arrow"=>{let p=[n("x1")?,n("y1")?];let q=[n("x2")?,n("y2")?];if c.verb=="arrow"{Shape::Arrow(p,q)}else{Shape::Pen(vec![p,q])}},
      "stroke"=>Shape::Stroke(serde_json::from_value(a["pts"].clone()).map_err(|_|"invalid stroke")?),
      "pen"|"marker"=>{let mut p=point()?;let mut pts=vec![p];let moves:Vec<[f64;2]>=serde_json::from_value(a["moves"].clone()).map_err(|_|"invalid ink moves")?;for q in moves{p[0]+=q[0];p[1]+=q[1];pts.push(p)}if c.verb=="marker"{Shape::Marker(pts)}else{Shape::Pen(pts)}},
      "label"=>Shape::Label(point()?,get_text()?),"text"=>Shape::Text(point()?,get_text()?),"card"=>Shape::Card(point()?,get_text()?),
      "step"=>Shape::Step(point()?,format!("{}{}",n("n")?,a.get("label").and_then(Value::as_str).map(|s|format!("  {s}")).unwrap_or_default())),
      "answer"=>Shape::Answer(if a.contains_key("x"){Some(point()?)}else{None},get_text()?),
      _=>return Err("unsupported drawing".into())
    };
    Ok(NativeDraw::Mark(shape))
}
fn style(c:&Command)->(Option<u32>,Option<u32>,RichStyle){
    let a=&c.args;
    let color=a.get("color").and_then(Value::as_str).and_then(|s|match s{
      "red"=>Some(0x303BFF),"orange"=>Some(0x0095FF),"yellow"=>Some(0x00CCFF),"green"=>Some(0x59C734),"mint"=>Some(0xBEC700),
      "teal"=>Some(0xC7B030),"cyan"=>Some(0xE6AD32),"blue"=>Some(0xFF7A00),"indigo"=>Some(0xD65658),"purple"=>Some(0xDE52AF),"pink"=>Some(0x552DFF),"brown"=>Some(0x5E84A2),"gray"=>Some(0x938E8E),"white"=>Some(0xFFFFFF),"black"=>Some(0),
      other=>{let hex=other.strip_prefix('#')?;let rgb=u32::from_str_radix(hex.get(..6)?,16).ok()?;Some(((rgb&255)<<16)|(rgb&0xff00)|(rgb>>16))}
    });
    (color,a.get("width").and_then(Value::as_u64).map(|w|w as u32),RichStyle{name:a.get("id").and_then(Value::as_str).map(str::to_owned),keep:c.verb=="answer"||a.get("keep").and_then(Value::as_bool)==Some(true),label:a.get("label").and_then(Value::as_str).map(str::to_owned),straight:a.get("straight").and_then(Value::as_bool)==Some(true),speed:a.get("speed").and_then(Value::as_u64).map(|v|v as u32),alpha:a.get("color").and_then(Value::as_str).filter(|s|s.starts_with('#')&&s.len()==9).and_then(|s|u8::from_str_radix(&s[7..],16).ok()),track:None,icon:a.get("icon").and_then(Value::as_str).map(str::to_owned),legacy:false})
}
/// Overlay startup is lazy; a rendering failure must not prevent the original
/// capture or keyboard/mouse session from starting.
#[cfg(windows)]
#[derive(Default)]
pub struct LazyOverlay(std::sync::Mutex<Option<crate::ink::native::NativeOverlay>>);
#[cfg(windows)]
impl LazyOverlay{
 /// A hidden click-through renderer is created locally without taking a
 /// screen frame or posting input. Failure leaves original owner usable.
 pub fn with_native_renderer()->Self{Self(std::sync::Mutex::new(crate::ink::native::NativeOverlay::new().ok()))}
}
#[cfg(windows)]
impl InkSurface for LazyOverlay {
 fn drawing_available(&self)->bool{self.0.lock().ok().is_some_and(|s|s.as_ref().is_some_and(|native|native.drawing_available()))}
    fn render_mark(&self,mark:crate::ink::Mark)->bool {
        self.0.lock().ok().is_some_and(|mut s|{
            if s.is_none(){*s=crate::ink::native::NativeOverlay::new().ok()}
            s.as_ref().is_some_and(|native|native.render_mark(mark))
        })
    }
    fn clear_marks(&self)->bool {self.0.lock().ok().is_some_and(|s|s.as_ref().is_none_or(|native|native.clear_marks()))}
 fn suspend_tracks(&self)->bool{self.0.lock().ok().is_some_and(|s|s.as_ref().is_none_or(|native|native.suspend_tracks()))}
 fn update_track(&self,mark:crate::ink::Mark)->Option<bool>{self.0.lock().ok().and_then(|s|s.as_ref().and_then(|native|native.update_track(mark)))}
 fn remove_track(&self,id:u64)->bool{self.0.lock().ok().is_some_and(|s|s.as_ref().is_some_and(|native|native.remove_track(id)))}
 fn user_clear(&self)->Option<Vec<String>>{self.0.lock().ok().and_then(|s|s.as_ref().and_then(|native|native.user_clear()))}
 fn user_dismiss(&self,name:&str)->bool{self.0.lock().ok().is_some_and(|s|s.as_ref().is_some_and(|native|native.user_dismiss(name)))}
 fn scroll_drawing(&self,id:&str,delta:i32)->bool{self.0.lock().ok().is_some_and(|s|s.as_ref().is_some_and(|native|native.scroll_drawing(id,delta)))}
 fn erase_name(&self,name:&str)->bool{self.0.lock().ok().is_some_and(|s|s.as_ref().is_none_or(|native|native.erase_name(name)))}
 fn erase_area(&self,r:Rect)->Option<usize>{self.0.lock().ok().and_then(|s|match s.as_ref(){Some(n)=>n.erase_area(r),None=>Some(0)})}
}

// Source table identity and current AX geometry are both provided by the
// same native Client. Never reinterpret an old coordinate frame as a new one.
#[derive(Clone)]struct Tracked{key:u64,source:AxElement,last:AxElement,command:Command,changed:Option<Instant>}
fn element_identity(a:&AxElement,b:&AxElement)->bool{a.role==b.role&&a.id==b.id&&a.title==b.title&&a.label==b.label&&a.placeholder==b.placeholder}
fn same_rect(a:&AxElement,b:&AxElement)->bool{[a.x,a.y,a.w,a.h]==[b.x,b.y,b.w,b.h]}
fn live_element<'a>(track:&Tracked,elements:&'a[AxElement])->Option<&'a AxElement>{
 let mut candidates=elements.iter().filter(|e|element_identity(&track.source,e)).collect::<Vec<_>>();
 if track.source.id.as_deref().is_none_or(str::is_empty)||candidates.len()!=1{candidates.retain(|e|same_rect(&track.last,e));}
 if candidates.len()==1{candidates.pop()}else{None}
}
fn native_element_shape(c:&Command,e:&AxElement,pixels:[u32;2],physical:Rect)->Result<Shape,String>{
 if e.role==freefall_client_core::privacy::SECURE_ROLE{return Err("draw_secure_field: never drawn over a password field".into())}
 let [w,h]=pixels.map(|x|x as f64);let sx=physical.w/w;let sy=physical.h/h;let r=Rect{x:e.x as f64,y:e.y as f64,w:e.w as f64,h:e.h as f64};if !r.valid()||!sx.is_finite()||!sy.is_finite()||sx<=0.||sy<=0.{return Err("no_frame_mapping".into())}
 let clip=|r:Rect|r.intersect(Rect{x:0.,y:0.,w,h}).ok_or("offscreen element");let p=|x:f64,y:f64|[x.clamp(0.,w-1.),y.clamp(0.,h-1.)];let expand=|dx:f64,dy:f64|Rect{x:r.x-dx/sx,y:r.y-dy/sy,w:r.w+2.*dx/sx,h:r.h+2.*dy/sy};let cx=r.x+r.w/2.;let cy=r.y+r.h/2.;
 let text=||c.args.get("text").and_then(Value::as_str).unwrap_or("").to_owned();
 Ok(match draw::base_verb(&c.verb){
  "box"=>Shape::Rect(clip(expand(4.,4.))?),"highlight"=>Shape::Highlight(clip(expand(4.,4.))?),"ellipse"=>Shape::Circle(expand(10.,8.)),
  "circle"=>{let rr=(r.w*sx).hypot(r.h*sy)/2.+4.;Shape::Circle(Rect{x:cx-rr/sx,y:cy-rr/sy,w:2.*rr/sx,h:2.*rr/sy})},
  "arrow"=>{let mut start=p(r.x-90./sx,r.y-54./sy);for(dx,dy)in [(-1.,-1.),(1.,-1.),(-1.,1.),(1.,1.)]{let x=if dx<0.{r.x}else{r.x+r.w};let y=if dy<0.{r.y}else{r.y+r.h};let candidate=[x+dx*90./sx,y+dy*54./sy];if candidate[0]>=12./sx&&candidate[0]<w-12./sx&&candidate[1]>=12./sy&&candidate[1]<h-12./sy{start=candidate;break}}
   let d=[start[0]-cx,start[1]-cy];let rx=(r.w/2.+6./sx)/d[0].abs();let ry=(r.h/2.+6./sy)/d[1].abs();let k=rx.min(ry).min(1.);Shape::Arrow(start,p(cx+d[0]*k,cy+d[1]*k))},
  "step"=>Shape::Step(p(r.x-4./sx,cy),format!("{}{}",c.args.get("n").and_then(Value::as_i64).unwrap_or(1),c.args.get("label").and_then(Value::as_str).map(|v|format!("  {v}")).unwrap_or_default())),
  "label"=>Shape::Label(p(cx,r.y+r.h+6./sy),text()),"card"=>Shape::Card(p(r.x+r.w+12./sx,r.y),text()),"answer"=>Shape::Answer(Some(p(r.x+r.w+12./sx,r.y)),text()),_=>return Err("unsupported element drawing".into())
 })
}
#[derive(Clone,Debug,PartialEq)]pub struct AnchorWindow{pub window:Window,pub rect:Rect}
#[derive(Clone)]struct WindowTrack{key:u64,last:AnchorWindow,mark:crate::ink::Mark,changed:Option<Instant>}
struct DesktopSource{windows:Box<dyn Fn()->Vec<AnchorWindow>>,secure:Box<dyn Fn(&Window)->Vec<Rect>>}
fn app_observation(display:Option<String>,foreground:bool)->Value{
 let mut observed=json!({"via":"native-app","open":"app","foreground":foreground});
 if let Some(name)=display.filter(|n|!n.is_empty()&&n.chars().count()<=256&&!n.chars().any(char::is_control)){observed["opened_app"]=json!(name)}
 observed
}
fn contains(r:Rect,p:[f64;2])->bool{p[0]>=r.x&&p[0]<r.x+r.w&&p[1]>=r.y&&p[1]<r.y+r.h}
pub struct Effects<A,S>{apps:A,overlay:InkSession<S>,frame:Option<u32>,pixels:Option<[u32;2]>,geometry:Option<(Rect,Vec<Rect>)>,active:bool,paused:bool,tracks:Vec<Tracked>,next_track:u64,secure:Vec<Rect>,draw_events:Vec<DrawEvent>,desktop:Option<DesktopSource>,window_tracks:Vec<WindowTrack>,target_pid:Option<u32>,
    #[cfg(feature="owner-gui")]guide_targets:Vec<GuideTarget>,#[cfg(feature="owner-gui")]clipboard:Option<Box<dyn FnMut(&Picture,&dyn Fn()->bool)->Result<ClipboardReceipt,String>>>,user_activity:Box<dyn Fn()->u64>}
impl<A:RegisteredApps,S:InkSurface> Effects<A,S>{
    pub fn new(apps:A,surface:S,user_activity:Box<dyn Fn()->u64>)->Self{
        let mut overlay=InkSession::new(surface);let active=overlay.begin(1);
        Self{apps,overlay,frame:None,pixels:None,geometry:None,active,paused:false,tracks:vec![],next_track:0,secure:vec![],draw_events:vec![],desktop:None,window_tracks:vec![],target_pid:None,#[cfg(feature="owner-gui")]guide_targets:vec![],#[cfg(feature="owner-gui")]clipboard:None,user_activity}
    }
    pub fn with_window_source(mut self,windows:Box<dyn Fn()->Vec<AnchorWindow>>,secure:Box<dyn Fn(&Window)->Vec<Rect>>)->Self{self.desktop=Some(DesktopSource{windows,secure});self}
    #[cfg(windows)]pub fn with_desktop_source(self)->Self{self.with_window_source(Box::new(crate::ink::native_window::windows),Box::new(crate::ink::native_window::secure_fields))}
    #[cfg(feature="owner-gui")]
    pub fn with_clipboard_writer(mut self,writer:Box<dyn FnMut(&Picture,&dyn Fn()->bool)->Result<ClipboardReceipt,String>>)->Self{self.clipboard=Some(writer);self}
    #[cfg(all(windows,feature="owner-gui"))]
    pub fn with_native_clipboard(self)->Self{self.with_clipboard_writer(Box::new(clipboard::win::write))}
    #[cfg(feature="owner-gui")]
    fn guide_point(&mut self,seq:u32,at:[f64;2],label:Option<String>)->Result<Value,String>{
      if !self.active||self.paused||(self.user_activity)()==u64::MAX||self.frame!=Some(seq){return Err("guide unavailable".into())}
      let [x,y]=self.overlay.project_point(1,seq as u64,at).ok_or("guide outside current scope")?;
      let evidence=self.overlay.make_mark(1,seq as u64,Shape::Label(at,String::new()),1200,None,None,RichStyle::default()).ok_or("no_frame_mapping")?;
      let window=self.window_at(&evidence);if self.secure_mark(&evidence,seq)||window.as_ref().is_some_and(|w|self.secure_window(&evidence,w)){return Err("draw_secure_field".into())}
      // Current owner only; the real App's one companion will present this.
      self.guide_targets.clear();self.guide_targets.push(GuideTarget{x,y,frame_seq:seq,label:label.filter(|s|!s.is_empty())});
      Ok(json!({"via":"native-guide","submitted":true}))
    }
    fn window_at(&self,mark:&crate::ink::Mark)->Option<AnchorWindow>{let p=crate::ink::geometry::center(mark)?;if !mark.clips.iter().any(|r|contains(*r,p)){return None}let source=self.desktop.as_ref()?;(source.windows)().into_iter().find(|w|self.target_pid.is_none_or(|pid|w.window.pid==pid)&&contains(w.rect,p))}
    fn secure_mark(&self,mark:&crate::ink::Mark,seq:u32)->bool{
      let Some(area)=crate::ink::geometry::secure_bounds(mark)else{return false};
      self.secure.iter().any(|r|self.overlay.project_rect(1,seq as u64,*r).is_some_and(|r|area.intersect(r).is_some()))
    }
    fn secure_window(&self,mark:&crate::ink::Mark,w:&AnchorWindow)->bool{let Some(area)=crate::ink::geometry::secure_bounds(mark)else{return false};self.desktop.as_ref().is_some_and(|source|(source.secure)(&w.window).iter().any(|r|area.intersect(*r).is_some()))}
    fn update_window_tracks(&mut self,_seq:u32){
      if self.window_tracks.is_empty(){return}let Some(source)=self.desktop.as_ref()else{return};let all=(source.windows)();let Some((_region,clips))=self.geometry.as_ref()else{return};let clips=clips.clone();let now=Instant::now();let mut keep=vec![];
      for mut track in std::mem::take(&mut self.window_tracks){
        let Some(current)=all.iter().find(|w|w.window==track.last.window)else{if self.overlay.remove_track(1,track.key){self.draw_events.push(DrawEvent{kind:DrawKind::Dismissed,ids:track.mark.rich.name.clone().map(|n|vec![n]),by:Some(DrawBy::Client)})}continue};
        let dx=current.rect.x-track.last.rect.x;let dy=current.rect.y-track.last.rect.y;let moved=dx!=0.||dy!=0.;if moved{crate::ink::geometry::translate(&mut track.mark,dx,dy);}
        track.mark.clips=clips.clone();if moved&&self.secure_window(&track.mark,current){if self.overlay.remove_track(1,track.key){self.draw_events.push(DrawEvent{kind:DrawKind::Dismissed,ids:track.mark.rich.name.clone().map(|n|vec![n]),by:Some(DrawBy::Client)})}continue}
        if let Some(changed)=self.overlay.update_track(1,track.mark.clone()){
          track.last=current.clone();if changed{track.changed=Some(now)}
          if track.changed.is_some_and(|t|now.saturating_duration_since(t)>=Duration::from_millis(500)){self.draw_events.push(DrawEvent{kind:DrawKind::Moved,ids:track.mark.rich.name.clone().map(|n|vec![n]),by:Some(DrawBy::Client)});track.changed=None;}keep.push(track)
        }else if self.overlay.remove_track(1,track.key){self.draw_events.push(DrawEvent{kind:DrawKind::Dismissed,ids:track.mark.rich.name.clone().map(|n|vec![n]),by:Some(DrawBy::Client)});}
      }self.window_tracks=keep;
    }
}
impl<A:RegisteredApps,S:InkSurface> NativeEffects for Effects<A,S>{
    #[cfg(feature="owner-gui")]
    fn copy_picture(&mut self,c:&WireCommand,frame:[u32;2],dry_run:bool)->Result<Value,String>{
      if !self.active{return Err("owner stopped".into())}
      let picture=clipboard::prepare(c,frame)?;
      if dry_run{return Ok(json!({"via":"dry-run","copied":"picture"}))}
      let baseline=(self.user_activity)();let activity=&self.user_activity;let stopped=||{let current=activity();current==u64::MAX||current!=baseline};
      if stopped(){return Err("interrupted before native clipboard request".into())}
      let receipt=self.clipboard.as_mut().ok_or("native clipboard unavailable")?(&picture,&stopped)?;
      if !receipt.png&&!receipt.dib{return Err("copy_failed".into())}
      Ok(json!({"via":"clipboard","copied":"picture","png":receipt.png,"dib":receipt.dib}))
    }
    #[cfg(feature="owner-gui")]fn drawing_available(&self)->bool{self.active&&self.overlay.drawing_available()}
    #[cfg(feature="owner-gui")]
    fn legacy_ink(&mut self,event:&InkDraw)->Result<(),String>{
      if !self.active||(self.user_activity)()==u64::MAX{return Err("drawing unavailable".into())}
      let seq=self.frame.ok_or("no_frame_mapping")?;
      if matches!(event.shape,InkShape::Clear){self.tracks.clear();self.window_tracks.clear();return self.overlay.clear_owner(1).then_some(()).ok_or("native clear unavailable".into())}
      if self.paused{return Err("drawing paused".into())}
      let n=|k:&str|event.params.get(k).and_then(Value::as_f64);
      let x=n("x").unwrap_or(0.);let y=n("y").unwrap_or(0.);
      let w=n("w").or_else(||event.params.get("r").map(|r|r.as_f64().unwrap_or(10.)*2.)).unwrap_or(40.);let h=n("h").unwrap_or(w);
      let r=Rect{x,y,w,h};if !r.valid(){return Err("invalid legacy ink geometry".into())}
      let shape=match event.shape{InkShape::Circle=>Shape::Circle(r),InkShape::Rect=>Shape::Rect(r),
        InkShape::Arrow=>Shape::Arrow([x,y],[x+w,y+h]),InkShape::Line=>Shape::Pen(vec![[x,y],[x+w,y+h]]),
        InkShape::Text=>Shape::Text([x,y],event.params.get("text").and_then(Value::as_str).unwrap_or("").to_owned()),InkShape::Clear=>unreachable!()};
      // Mac's legacy event uses theme canopy, not the optional wire color.
      let mut mark=self.overlay.make_mark(1,seq as u64,shape,1200,Some(0x003362ff),None,RichStyle::default()).ok_or("no_frame_mapping")?;
      mark.rich.legacy=true;mark.expires_ms=event.ttl_ms.unwrap_or(1200).min(u32::MAX as u64) as u32;
      let window=self.window_at(&mark);if self.secure_mark(&mark,seq)||window.as_ref().is_some_and(|w|self.secure_window(&mark,w)){return Err("draw_secure_field".into())}
      self.overlay.submit_mark(mark).then_some(()).ok_or("native drawing not submitted".into())
    }
    #[cfg(feature="owner-gui")]
    fn take_guide_targets(&mut self)->Vec<GuideTarget>{std::mem::take(&mut self.guide_targets)}
    fn frame(&mut self,seq:u32,plan:&CapturePlan,size:[u32;2]){
        if !self.active{return}
        let f=frame(seq,plan,size);self.target_pid=plan.target_pid;
        let geometry=(f.physical,f.allowed.clone());
        if self.geometry.as_ref().is_some_and(|old|old!=&geometry){self.overlay.suspend_tracks(1);}
        if self.overlay.frame(f){self.frame=Some(seq);self.pixels=Some(size);self.geometry=Some(geometry);self.update_window_tracks(seq)}
    }
    fn frame_elements(&mut self,seq:u32,elements:&[AxElement],size:[u32;2]){
      self.secure=elements.iter().filter(|e|e.role==freefall_client_core::privacy::SECURE_ROLE).map(|e|Rect{x:e.x as f64,y:e.y as f64,w:e.w as f64,h:e.h as f64}).collect();
      if !self.active||self.frame!=Some(seq){return}
      let Some((physical,_))=self.geometry.as_ref()else{return};let physical=*physical;let now=Instant::now();
      let mut keep=vec![];for mut track in std::mem::take(&mut self.tracks){
        let current=live_element(&track,elements).cloned();let result=current.as_ref().and_then(|e|native_element_shape(&track.command,e,size,physical).ok()).and_then(|shape|{let(color,width,mut rich)=style(&track.command);rich.track=Some(track.key);self.overlay.make_mark(1,seq as u64,shape,6000,color,width,rich)}).filter(|mark|!self.secure_mark(mark,seq)).and_then(|mark|self.overlay.update_track(1,mark));
        match result{
          Some(changed)=>{
            if let Some(mut current)=current{current.value=None;current.dialog=None;track.last=current;}
            if changed{track.changed=Some(now)}
            if track.changed.is_some_and(|t|now.saturating_duration_since(t)>=Duration::from_millis(500)){
              self.draw_events.push(DrawEvent{kind:DrawKind::Moved,ids:track.command.args.get("id").and_then(Value::as_str).map(|n|vec![n.to_owned()]),by:Some(DrawBy::Client)});track.changed=None;
            }keep.push(track);
          },
          None=>{if self.overlay.remove_track(1,track.key){self.draw_events.push(DrawEvent{kind:DrawKind::Dismissed,ids:track.command.args.get("id").and_then(Value::as_str).map(|n|vec![n.to_owned()]),by:Some(DrawBy::Client)});}}
        }
      }self.tracks=keep;
    }
    fn draw_element(&mut self,c:&WireCommand,source:&AxElement,current:&AxElement,seq:u32)->Option<Result<Value,String>>{Some((||{
      if !self.active||self.paused||(self.user_activity)()==u64::MAX{return Err("drawing unavailable".into())}
      if self.frame!=Some(seq){return Err("stale_target".into())}let pixels=self.pixels.ok_or("no_frame_mapping")?;let reference=c.element.as_ref().ok_or("no element table")?;
      let element=serde_json::to_value(source).map_err(|e|e.to_string())?;
      let table=Elements{table:json!(reference.table),items:std::collections::BTreeMap::from([(reference.n as i64,element)])};
      let command=match commands::parse_line(&c.line,Some(pixels[0] as i64),Some(pixels[1] as i64),0,Some(&table),true){Some(Parsed::Command(cmd)) if cmd.verb.starts_with("el_")=>cmd,Some(Parsed::Rejected(r))=>return Err(r.reason),_=>return Err("bad element drawing".into())};
      #[cfg(feature="owner-gui")]
      if command.verb=="el_point"{
        if current.role==freefall_client_core::privacy::SECURE_ROLE{return Err("draw_secure_field".into())}
        let at=[current.x as f64+current.w as f64/2.,current.y as f64+current.h as f64/2.];
        let label=command.args.get("label").and_then(Value::as_str).map(str::to_owned);
        let result=self.guide_point(seq,at,label)?;
        let mut outline_command=command.clone();outline_command.verb="el_box".into();
        let physical=self.geometry.as_ref().ok_or("no_frame_mapping")?.0;
        if let Ok(shape)=native_element_shape(&outline_command,current,pixels,physical){
          if let Some(mark)=self.overlay.make_mark(1,seq as u64,shape,6000,None,None,RichStyle::default()).filter(|m|!self.secure_mark(m,seq)){self.overlay.submit_mark(mark);}
        }
        return Ok(result)
      }
      let physical=self.geometry.as_ref().ok_or("no_frame_mapping")?.0;let shape=native_element_shape(&command,current,pixels,physical)?;
      let(color,width,mut rich)=style(&command);self.next_track=self.next_track.checked_add(1).ok_or("drawing identity overflow")?;let key=self.next_track;rich.track=Some(key);
      let mark=self.overlay.make_mark(1,seq as u64,shape,6000,color,width,rich.clone()).ok_or("no_frame_mapping")?;
      if self.secure_mark(&mark,seq){return Err("draw_secure_field: never drawn over a password field".into())}
      if !self.overlay.submit_mark(mark){return Err("native drawing not submitted".into())}
      if let Some(name)=rich.name.as_deref(){self.tracks.retain(|t|t.command.args.get("id").and_then(Value::as_str)!=Some(name));self.window_tracks.retain(|t|t.mark.rich.name.as_deref()!=Some(name));}
      self.tracks.push(Tracked{key,source:source.clone(),last:current.clone(),command,changed:None});Ok(json!({"via":"native-ink","submitted":true}))
    })())}
    fn take_draw_events(&mut self)->Vec<DrawEvent>{std::mem::take(&mut self.draw_events)}
    fn open(&mut self,name:&str,binding:Option<TargetBinding>,activate:bool)->Result<Value,String>{
        if !self.active{return Err("owner stopped".into())}
        let count=(self.user_activity)();
        let stopped=||{let now=(self.user_activity)();now==u64::MAX||now!=count};
        if stopped(){return Err("interrupted by user".into())}
        // The original allowlisted URL and actual folder route are distinct
        // from the registered app lookup. An invalid target never falls back.
        if let Some(target)=application::targets::classify(name)?{
          use application::targets::{AuxiliaryTarget,AuxiliaryOutcome};
          // Explorer or the default protocol handler may target another
          // process. A private owner must not be silently rebound.
          if binding.is_some(){return Err("off_target_app".into())}
          let kind=match &target{AuxiliaryTarget::Folder(_)=>"folder",AuxiliaryTarget::Link{scheme,..} if scheme=="mailto"=>"draft",_=>"url"};
          return match self.apps.open_auxiliary(&target,activate,&stopped){
            AuxiliaryOutcome::Observed{foreground}=>Ok(json!({"via":"native-open","open":kind,"location_verified":true,"foreground":foreground})),
            AuxiliaryOutcome::Submitted=>Ok(json!({"via":"native-open","open":kind,"submission_only":true})),
            AuxiliaryOutcome::Unavailable=>Err("open_not_found".into()),
            AuxiliaryOutcome::Refused=>Err("open_failed".into()),
            AuxiliaryOutcome::Cancelled=>Err("interrupted before native request".into()),
          }
        }
        // Private app remains the exact process already bound, never a new instance.
        if let Some(b)=binding{
            let app=self.apps.resolve(name).ok_or("registered app unavailable")?;
            let display=self.apps.display_name(&app);
            let windows=self.apps.windows(&app);let bound=windows.iter().filter(|w|w.pid==b.pid&&w.creation==b.start_time).cloned().collect::<Vec<_>>();
            let target=bound.first().ok_or("off_target_app")?;
            if stopped(){return Err("interrupted by user".into())}
            if self.apps.foreground().is_some_and(|w|bound.contains(&w)){return Ok(app_observation(display,true))}
            if !activate{
              // Original background open leaves the already-bound app in
              // background. Exact live registration/window identity is the
              // readback; no activation, launch or target rebind.
              return Ok(app_observation(display,false))
            }
            if !self.apps.activate_interruptible(&app,target,&stopped){return Err(if stopped(){"interrupted before native request"}else{"native request refused"}.into())}
            // This is a foreground request; observe that exact existing window.
            let deadline=std::time::Instant::now()+std::time::Duration::from_secs(4);
            loop{
                if stopped(){return Err("native application request submitted; result unobserved".into())}
                if self.apps.foreground().as_ref()==Some(target)&&self.apps.windows(&app).contains(target){return Ok(app_observation(display,true))}
                if std::time::Instant::now()>=deadline{return Err("native application request submitted; result unobserved".into())}
                std::thread::sleep(std::time::Duration::from_millis(80));
            }
        }
        let(state,display)=application::open_with_receipt(&mut self.apps,name,std::time::Duration::from_secs(4),|| stopped());
        match state{
          ResultState::Active(_)|ResultState::Launched(_)=>Ok(app_observation(display,true)),
          ResultState::Submitted=>Err("native application request submitted; result unobserved".into()),
          ResultState::Unavailable=>Err("registered app unavailable".into()),ResultState::Refused=>Err("native request refused".into()),
          ResultState::Cancelled=>Err("interrupted before native request".into()),
        }
    }
    fn draw(&mut self,c:&WireCommand)->Option<Result<Value,String>>{
        #[cfg(feature="owner-gui")]
        if c.line.split_whitespace().next()==Some("point"){
          let pixels=self.pixels?;
          if let Some(parsed)=commands::parse_line(&c.line,Some(pixels[0] as i64),Some(pixels[1] as i64),0,None,true){
            return Some(match parsed{
              Parsed::Command(cmd) if cmd.verb=="point_at"=>{let seq=c.frame_seq.or(c.seq);let at=[cmd.args["x"].as_f64().unwrap_or(f64::NAN),cmd.args["y"].as_f64().unwrap_or(f64::NAN)];let label=cmd.args.get("label").and_then(Value::as_str).map(str::to_owned);seq.ok_or("no_frame_mapping".into()).and_then(|seq|self.guide_point(seq,at,label))},
              Parsed::Rejected(r)=>Err(r.reason),_=>Err("point requires bound coordinate or element".into())
            })
          }
        }
        let item=parsed_draw(&c.line,self.pixels)?;
        Some((||{
          if !self.active||(self.user_activity)()==u64::MAX{return Err("drawing unavailable".into())}
          let item=item?;let (color,width,rich)=style(&item);let command=native_draw(&item)?;
          let ok=match command{
            NativeDraw::Clear=>{self.tracks.clear();self.window_tracks.clear();self.overlay.clear_owner(1)},
            NativeDraw::EraseName(id)=>{self.tracks.retain(|t|t.command.args.get("id").and_then(Value::as_str)!=Some(id.as_str()));self.window_tracks.retain(|t|t.mark.rich.name.as_deref()!=Some(id.as_str()));self.overlay.erase_named(1,&id)},
            NativeDraw::EraseArea(r)=>{let seq=c.frame_seq.or(c.seq).ok_or("no_frame_mapping")?;if Some(seq)!=self.frame{return Err("stale_target".into())}self.overlay.erase_area(1,seq as u64,r).is_some()},
            NativeDraw::Mark(s)=>{if self.paused{return Err("draw_paused: the user turned drawing off".into())}let seq=c.frame_seq.or(c.seq).or_else(||if matches!(s,Shape::Answer(None,_)){self.frame}else{None}).ok_or("no_frame_mapping")?;if Some(seq)!=self.frame{return Err("stale_target".into())}let mut mark=self.overlay.make_mark(1,seq as u64,s,6000,color,width,rich).ok_or("no_frame_mapping")?;
               let window=self.window_at(&mark);if self.secure_mark(&mark,seq)||window.as_ref().is_some_and(|w|self.secure_window(&mark,w)){return Err("draw_secure_field: never drawn over a password field".into())}
               if let Some(w)=window{self.next_track=self.next_track.checked_add(1).ok_or("drawing identity overflow")?;let key=self.next_track;mark.rich.track=Some(key);if self.overlay.submit_mark(mark.clone()){
                  if let Some(name)=mark.rich.name.as_deref(){self.tracks.retain(|t|t.command.args.get("id").and_then(Value::as_str)!=Some(name));self.window_tracks.retain(|t|t.mark.rich.name.as_deref()!=Some(name));}
                  self.window_tracks.push(WindowTrack{key,last:w,mark,changed:None});true
               }else{false}}else{self.overlay.submit_mark(mark)}}
          };
          if ok {Ok(json!({"via":"native-ink","submitted":true}))}else{Err("native drawing not submitted".into())}
        })())
    }
    fn supports_draw(&self,c:&WireCommand)->bool{#[cfg(feature="owner-gui")]if c.line.split_whitespace().next()==Some("point")&&c.line.split_whitespace().nth(1).is_some_and(|v|v.starts_with('#')||v.chars().next().is_some_and(|c|c.is_ascii_digit()||c=='-')){return true}parsed_draw(&c.line,self.pixels).is_some()}
    fn frame_lost(&mut self){#[cfg(feature="owner-gui")]self.guide_targets.clear();self.target_pid=None;self.frame=None;self.pixels=None;self.geometry=None;self.secure.clear();for t in self.window_tracks.drain(..){if self.overlay.remove_track(1,t.key){self.draw_events.push(DrawEvent{kind:DrawKind::Dismissed,ids:t.mark.rich.name.map(|n|vec![n]),by:Some(DrawBy::Client)})}}for t in self.tracks.drain(..){if self.overlay.remove_track(1,t.key){self.draw_events.push(DrawEvent{kind:DrawKind::Dismissed,ids:t.command.args.get("id").and_then(Value::as_str).map(|n|vec![n.to_owned()]),by:Some(DrawBy::Client)})}}self.overlay.invalidate_frame(1);}
    fn scroll_drawing(&mut self,id:&str,delta:i32)->bool{self.overlay.scroll_drawing(1,id,delta)}
    fn user_clear(&mut self)->Option<Vec<String>>{self.tracks.clear();self.window_tracks.clear();self.overlay.user_clear(1)}
    fn user_dismiss(&mut self,id:&str)->bool{let removed=self.overlay.user_dismiss(1,id);if removed{self.tracks.retain(|t|t.command.args.get("id").and_then(Value::as_str)!=Some(id));self.window_tracks.retain(|t|t.mark.rich.name.as_deref()!=Some(id));}removed}
    fn set_draw_paused(&mut self,paused:bool)->bool{if !self.active||self.paused==paused{return false}self.paused=paused;if paused{self.tracks.clear();self.window_tracks.clear();self.overlay.clear_owner(1);}true}
    fn clear(&mut self){
        if let Some(seq)=self.frame{self.overlay.clear_current(1,seq as u64);}
    }
    fn stop(&mut self){#[cfg(feature="owner-gui")]self.guide_targets.clear();self.active=false;self.frame=None;self.pixels=None;self.geometry=None;self.tracks.clear();self.window_tracks.clear();self.secure.clear();self.overlay.stop(1);}
}
#[cfg(test)]mod tests{
 use super::*;use crate::ink::Mark;
 struct Apps;impl RegisteredApps for Apps{type App=();fn resolve(&self,_:&str)->Option<()>{Some(())}fn windows(&self,_:&())->Vec<Window>{vec![]}fn foreground(&self)->Option<Window>{None}fn activate(&mut self,_:&(),_:&Window)->bool{panic!("wrong activation")}fn launch(&mut self,_:&())->bool{panic!("unexpected launch")}}
 struct Ink;impl InkSurface for Ink{fn render_mark(&self,_:Mark)->bool{true}fn clear_marks(&self)->bool{true}}
 fn cmd(seq:u32)->WireCommand{serde_json::from_value(json!({"cmd_id":"x","line":"circle 20 20 5","frame_seq":seq})).unwrap()}
 #[test]fn same_frame_then_stop(){let mut e=Effects::new(Apps,Ink,Box::new(||0));let p=CapturePlan{region:[-100.,0.,100.,100.],keep:None,hide:vec![],windows:None,target_pid:None,hide_password_managers:true};e.frame(10,&p,[100,100]);assert!(e.draw(&cmd(10)).unwrap().is_ok());e.frame(11,&p,[100,100]);assert!(e.draw(&cmd(10)).unwrap().is_err());e.stop();assert!(e.draw(&cmd(11)).unwrap().is_err());}
 #[test]fn no_rebind_private_process(){let mut e=Effects::new(Apps,Ink,Box::new(||0));assert!(e.open("known",Some(TargetBinding{pid:2,start_time:7}),true).is_err());}
 #[test]fn upstream_parser_handles_pen_and_aliases(){
   let p=parsed_draw("pen 20 20 10 0 -10 10 0 -10",Some([100,100])).unwrap().unwrap();
   let NativeDraw::Mark(Shape::Pen(points))=native_draw(&p).unwrap()else{panic!("not the original pen")};
   assert_eq!(points,vec![[20.,20.],[30.,20.],[20.,30.],[20.,20.]]);
   let p=parsed_draw("rect 10 15 20 30",Some([100,100])).unwrap().unwrap();assert!(matches!(native_draw(&p).unwrap(),NativeDraw::Mark(Shape::Rect(_))));
   assert!(parsed_draw("pen 95 95 20 20",Some([100,100])).unwrap().is_err());
 }
 #[test]fn original_owner_client_wire_draw_uses_sent_frame_and_mode(){
   use freefall_client_core::{Client,ClientConfig,fakes,owner,protocol::{Envelope,Mode,ev,encode},transport::{Transport,Incoming,mem_pair}};
   use std::{time::Duration,cell::Cell,rc::Rc};
   const TOKEN:&str="fixture-owned-brain-not-a-real-key";
   let (transport,mut brain)=mem_pair();
   let worker=std::thread::spawn(move||{
     let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("create missing")};
     let e:Envelope=serde_json::from_str(&t).unwrap();let nonce=e.data["owner_nonce"].as_str().unwrap();
     assert_eq!(e.data["platform"],"windows");assert_eq!(e.data["owner_proof"],owner::proof(TOKEN,owner::Role::App,nonce));
     brain.send_text(encode(ev::SESSION_CREATED,Some("fixture"),0.,1,&json!({"session":"fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,owner::Role::Brain,nonce)}))).unwrap();
     let mut seen_frame=0;
     while seen_frame<2{
       let Some(message)=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("frame timeout")};
       if let Incoming::Text(t)=message{let e:Envelope=serde_json::from_str(&t).unwrap();if e.kind==ev::FRAME_META{seen_frame=e.data["seq"].as_u64().unwrap();}}
     }
     brain.send_text(encode(ev::COMMANDS,Some("fixture"),0.2,2,&json!({"cmds":[
       {"cmd_id":"stale","line":"circle 20 20 5","frame_seq":1,"mode":"guide"},
       {"cmd_id":"wrong-mode","line":"circle 20 20 5","frame_seq":2,"mode":"background"},
       {"cmd_id":"fresh","line":"circle 20 20 5","frame_seq":2,"mode":"guide"},
       {"cmd_id":"not-input","line":"click 20 20","frame_seq":2,"mode":"guide"}]}))).unwrap();
     let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("results missing")};
     let e:Envelope=serde_json::from_str(&t).unwrap();assert_eq!(e.kind,ev::COMMAND_RESULTS);
     let results=e.data["results"].as_array().unwrap();
     assert_eq!(results.iter().map(|r|r["ok"].as_bool().unwrap()).collect::<Vec<_>>(),vec![false,false,true,false]);
     assert_eq!(results[2]["observed"]["via"],"native-ink");
   });
   struct Count(Rc<Cell<u32>>);impl InkSurface for Count{fn render_mark(&self,_:Mark)->bool{self.0.set(self.0.get()+1);true}fn clear_marks(&self)->bool{true}}
   let count=Rc::new(Cell::new(0));
   let mut cfg=ClientConfig::new("freefall-windows/kouwen-fixture");cfg.mode=Mode::Guide;cfg.owner_token=Some(TOKEN.into());
   let mut client=Client::new(cfg,transport,fakes::backends(None).0);
   client.start(Duration::from_secs(2)).unwrap();
   client.set_native_effects(Box::new(Effects::new(Apps,Count(count.clone()),Box::new(||0))));
   assert!(client.capture_once().unwrap());assert!(client.capture_once().unwrap());client.pump(Duration::from_secs(2)).unwrap();
   assert_eq!(count.get(),1);
   worker.join().unwrap();
 }
 #[cfg(feature="owner-gui")]
 #[test]fn original_ink_wire_and_guide_current_owner_no_fake_ack(){
   use freefall_client_core::{Client,ClientConfig,fakes,owner,protocol::{Envelope,Mode,ev,encode},transport::{Transport,Incoming,mem_pair}};
   use std::{time::Duration,cell::RefCell,rc::Rc};
   const TOKEN:&str="fixture-owned-brain-not-real";
   let (transport,mut brain)=mem_pair();
   let worker=std::thread::spawn(move||{
     let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("create missing")};
     let e:Envelope=serde_json::from_str(&t).unwrap();let nonce=e.data["owner_nonce"].as_str().unwrap();
     brain.send_text(encode(ev::SESSION_CREATED,Some("fixture"),0.,1,&json!({"session":"fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,owner::Role::Brain,nonce)}))).unwrap();
     let payload=json!({"shape":"circle","params":{"x":20,"y":30,"r":10},"color":"#ff00ff","ttl_ms":1200});
     // The first immediate event arrives without an actual frame.
     brain.send_text(encode(ev::INK_DRAW,Some("fixture"),0.,2,&payload)).unwrap();
     loop{let Some(msg)=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("frame missing")};if let Incoming::Text(t)=msg{let e:Envelope=serde_json::from_str(&t).unwrap();assert_ne!(e.kind,ev::COMMAND_RESULTS);if e.kind==ev::FRAME_META{break}}}
     brain.send_text(encode(ev::INK_DRAW,Some("other-session"),0.,3,&payload)).unwrap();
     brain.send_text(encode(ev::INK_DRAW,Some("fixture"),0.,4,&payload)).unwrap();
     brain.send_text(encode(ev::COMMANDS,Some("fixture"),0.,5,&json!({"cmds":[{"cmd_id":"p","line":"point 25 35 \"Here\"","frame_seq":1,"mode":"guide"}]}))).unwrap();
     loop {let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{continue};let e:Envelope=serde_json::from_str(&t).unwrap();if e.kind==ev::COMMAND_RESULTS{let results=e.data["results"].as_array().unwrap();assert_eq!(results.len(),1);assert_eq!(results[0]["cmd_id"],"p");assert_eq!(results[0]["observed"]["via"],"native-guide");break}}
   });
   struct Surface(Rc<RefCell<Vec<Mark>>>);impl InkSurface for Surface{fn render_mark(&self,m:Mark)->bool{self.0.borrow_mut().push(m);true}fn clear_marks(&self)->bool{true}}
   let marks=Rc::new(RefCell::new(vec![]));
   let mut cfg=ClientConfig::new("freefall-windows/kouwen-fixture");cfg.mode=Mode::Guide;cfg.owner_token=Some(TOKEN.into());
   let mut client=Client::new(cfg,transport,fakes::backends(None).0);client.start(Duration::from_secs(2)).unwrap();
   client.set_native_effects(Box::new(Effects::new(Apps,Surface(marks.clone()),Box::new(||0))));
   client.pump(Duration::from_secs(2)).unwrap();assert!(marks.borrow().is_empty());
   client.capture_once().unwrap();client.pump(Duration::from_secs(2)).unwrap();assert!(marks.borrow().is_empty());
   client.pump(Duration::from_secs(2)).unwrap();assert_eq!(marks.borrow().len(),1);assert_eq!(marks.borrow()[0].expires_ms,1200);assert_eq!(marks.borrow()[0].color,Some(0x003362ff));
   client.pump(Duration::from_secs(2)).unwrap();
   let guide=client.take_guide_targets();assert_eq!(guide.len(),1);assert_eq!(guide[0].label.as_deref(),Some("Here"));assert_eq!(guide[0].frame_seq,1);
   assert!(client.take_guide_targets().is_empty());assert_eq!(marks.borrow().len(),1);worker.join().unwrap();
 }
 #[cfg(feature="owner-gui")]
 #[test]fn native_element_guide_uses_current_exact_geometry_and_zero_input(){
   use std::{cell::RefCell,rc::Rc};
   struct Surface(Rc<RefCell<Vec<Mark>>>);impl InkSurface for Surface{fn render_mark(&self,m:Mark)->bool{self.0.borrow_mut().push(m);true}fn clear_marks(&self)->bool{true}}
   let marks=Rc::new(RefCell::new(vec![]));let mut e=Effects::new(Apps,Surface(marks.clone()),Box::new(||0));
   let plan=CapturePlan{region:[-200.,20.,200.,100.],keep:None,hide:vec![],windows:None,target_pid:Some(14),hide_password_managers:true};
   e.frame(8,&plan,[100,50]);
   let source=AxElement{n:Some(2),id:Some("save-id".into()),role:"button".into(),title:Some("Save".into()),x:20,y:8,w:10,h:12,..Default::default()};
   let mut current=source.clone();current.x=40;
   let c:WireCommand=serde_json::from_value(json!({"cmd_id":"point","line":"point #2","element":{"table":"table8","n":2},"frame_seq":8,"mode":"guide"})).unwrap();
   assert!(e.draw_element(&c,&source,&current,7).unwrap().is_err());assert!(e.take_guide_targets().is_empty());
   assert!(e.draw_element(&c,&source,&current,8).unwrap().is_ok());let guide=e.take_guide_targets();assert_eq!(guide.len(),1);assert_eq!([guide[0].x,guide[0].y],[-110.,48.]);assert_eq!(guide[0].label.as_deref(),Some("Save"));assert_eq!(guide[0].frame_seq,8);assert_eq!(marks.borrow().len(),1);assert!(matches!(marks.borrow()[0].shape,Shape::Rect(_)));
   current.role=freefall_client_core::privacy::SECURE_ROLE.into();assert!(e.draw_element(&c,&source,&current,8).unwrap().is_err());assert!(e.take_guide_targets().is_empty());
   e.stop();assert!(e.draw_element(&c,&source,&source,8).unwrap().is_err());
 }
 #[test]fn native_auxiliary_open_original_wire_keeps_submission_and_observation_distinct(){
  use freefall_client_core::{Client,ClientConfig,fakes,owner,protocol::{Envelope,Mode,ev,encode},transport::{Transport,Incoming,mem_pair}};
  use std::{cell::RefCell,rc::Rc};use crate::application::targets::{AuxiliaryTarget,AuxiliaryOutcome,FolderSpec,KnownFolder};
  struct Aux(Rc<RefCell<Vec<AuxiliaryTarget>>>);impl RegisteredApps for Aux{
   type App=();fn resolve(&self,_:&str)->Option<()>{panic!("illegal or auxiliary target never falls back to app")}
   fn windows(&self,_:&())->Vec<Window>{vec![]}fn foreground(&self)->Option<Window>{None}
   fn activate(&mut self,_:&(),_:&Window)->bool{panic!("no generic activation")}fn launch(&mut self,_:&())->bool{panic!("no generic launch")}
   fn open_auxiliary(&mut self,t:&AuxiliaryTarget,activate:bool,stop:&dyn Fn()->bool)->AuxiliaryOutcome{assert!(activate);assert!(!stop());self.0.borrow_mut().push(t.clone());match t{AuxiliaryTarget::Folder(_)=>AuxiliaryOutcome::Observed{foreground:true},_=>AuxiliaryOutcome::Submitted}}
  }
  const TOKEN:&str="fixture-owned-brain-not-real";let(t,mut brain)=mem_pair();
  let worker=std::thread::spawn(move||{
    let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("create missing")};
    let e:Envelope=serde_json::from_str(&t).unwrap();let nonce=e.data["owner_nonce"].as_str().unwrap();
    brain.send_text(encode(ev::SESSION_CREATED,Some("fixture"),0.,1,&json!({"session":"fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,owner::Role::Brain,nonce)}))).unwrap();
    brain.send_text(encode(ev::COMMANDS,Some("fixture"),0.2,2,&json!({"cmds":[
      {"cmd_id":"link","line":"open \"https://example.org\"","mode":"drive"},
      {"cmd_id":"folder","line":"open \"Desktop\"","mode":"drive"},
      {"cmd_id":"bad","line":"open \"ms-settings:foo\"","mode":"drive"},
      {"cmd_id":"draft","line":"open \"mailto:user@example.org\"","mode":"drive"}
    ]}))).unwrap();
    let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("missing results")};let e:Envelope=serde_json::from_str(&t).unwrap();assert_eq!(e.kind,ev::COMMAND_RESULTS);let results=e.data["results"].as_array().unwrap();
    assert_eq!(results[0]["observed"],json!({"via":"native-open","open":"url","submission_only":true}));assert_eq!(results[1]["observed"],json!({"via":"native-open","open":"folder","location_verified":true,"foreground":true}));assert_eq!(results[2]["ok"],false);assert_eq!(results[3]["observed"],json!({"via":"native-open","open":"draft","submission_only":true}));
  });
  let calls=Rc::new(RefCell::new(vec![]));let mut cfg=ClientConfig::new("freefall-windows/kouwen-fixture");cfg.mode=Mode::Drive;cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());let(back,h)=fakes::backends(None);let mut client=Client::new(cfg,t,back);client.start(Duration::from_secs(2)).unwrap();
  client.set_native_effects(Box::new(Effects::new(Aux(calls.clone()),Ink,Box::new(||0))));client.pump(Duration::from_secs(2)).unwrap();assert!(h.posted.borrow().is_empty());assert_eq!(calls.borrow().len(),3);assert_eq!(calls.borrow()[1],AuxiliaryTarget::Folder(FolderSpec::Known(KnownFolder::Desktop)));worker.join().unwrap();
  let mut effects=Effects::new(Aux(calls.clone()),Ink,Box::new(||0));assert!(effects.open("https://example.org",Some(TargetBinding{pid:1,start_time:99}),true).is_err());assert_eq!(calls.borrow().len(),3);
 }
 #[cfg(feature="owner-gui")]
 #[test]fn original_copy_wire_validates_exact_frame_crop_and_native_mode(){
  use freefall_client_core::{Client,ClientConfig,fakes,owner,protocol::{Envelope,Mode,ev,encode},transport::{Transport,Incoming,mem_pair}};
  use std::{cell::Cell,rc::Rc};
  const PNG:&str="iVBORw0KGgoAAAANSUhEUgAAAAoAAAAICAIAAABPmPnhAAAAEUlEQVR4nGNQdsvEgxiGqzQAtmlBodJiK+QAAAAASUVORK5CYII=";
  const TOKEN:&str="fixture-copy-owner";
  for mode in [Mode::Drive,Mode::Guide,Mode::DryRun]{
   let(t,mut brain)=mem_pair();let worker=std::thread::spawn(move||{
    let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("create missing")};
    let e:Envelope=serde_json::from_str(&t).unwrap();let nonce=e.data["owner_nonce"].as_str().unwrap();
    brain.send_text(encode(ev::SESSION_CREATED,Some("fixture"),0.,1,&json!({"session":"fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,owner::Role::Brain,nonce)}))).unwrap();
    loop{if let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap(){let e:Envelope=serde_json::from_str(&t).unwrap();if e.kind==ev::FRAME_META{assert_eq!(e.data["seq"],1);break}}}
    brain.send_text(encode(ev::COMMANDS,Some("fixture"),0.2,2,&json!({"cmds":[
      {"cmd_id":"copy","line":"copy 1270 792 20 20","frame_seq":1,"mode":mode,"image":{"png":PNG,"width":10,"height":8}},
      {"cmd_id":"wrong-frame","line":"copy 1270 792 20 20","frame_seq":9,"mode":mode,"image":{"png":PNG,"width":10,"height":8}},
      {"cmd_id":"wrong-size","line":"copy 1270 792 20 20","frame_seq":1,"mode":mode,"image":{"png":PNG,"width":12,"height":8}},
      {"cmd_id":"missing","line":"copy 1270 792 20 20","frame_seq":1,"mode":mode}
    ]}))).unwrap();
    let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("missing results")};let e:Envelope=serde_json::from_str(&t).unwrap();assert_eq!(e.kind,ev::COMMAND_RESULTS);let results=e.data["results"].as_array().unwrap();
    assert_eq!(results[0]["ok"],mode!=Mode::Guide);
    if mode!=Mode::Guide{assert_eq!(results[0]["observed"]["copied"],"picture");assert_eq!(results[0]["observed"]["via"],if mode==Mode::Drive{"clipboard"}else{"dry-run"});}
    assert!(results[1..].iter().all(|r|r["ok"]==false));assert!(!e.data.to_string().contains(PNG));
   });
   let writes=Rc::new(Cell::new(0));let count=writes.clone();let effects=Effects::new(Apps,Ink,Box::new(||0)).with_clipboard_writer(Box::new(move|picture,stop|{assert!(!stop());assert_eq!(picture.size,[10,8]);assert_eq!(&picture.png[..8],b"\x89PNG\r\n\x1a\n");count.set(count.get()+1);Ok(ClipboardReceipt{png:true,dib:true})}));
   let mut cfg=ClientConfig::new("freefall-windows/kouwen-fixture");cfg.mode=mode;cfg.drive_consent=mode==Mode::Drive;cfg.owner_token=Some(TOKEN.into());let(back,h)=fakes::backends(None);let mut client=Client::new(cfg,t,back);client.start(Duration::from_secs(2)).unwrap();client.set_native_effects(Box::new(effects));
   client.capture_once().unwrap();client.pump(Duration::from_secs(2)).unwrap();assert_eq!(writes.get(),if mode==Mode::Drive{1}else{0});assert!(h.posted.borrow().is_empty());worker.join().unwrap();
  }
 }
 #[test]fn original_owner_client_wire_open_keeps_exact_private_instance(){
   use freefall_client_core::{Client,ClientConfig,fakes,owner,privacy::CaptureScope,protocol::{Envelope,Mode,ev,encode},transport::{Transport,Incoming,mem_pair}};
   use std::{time::Duration,cell::Cell,rc::Rc};
   const TOKEN:&str="fixture-owned-brain-not-a-real-key";let binding=TargetBinding{pid:7,start_time:100};
   let (transport,mut brain)=mem_pair();
   let worker=std::thread::spawn(move||{
     let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("create missing")};
     let e:Envelope=serde_json::from_str(&t).unwrap();let nonce=e.data["owner_nonce"].as_str().unwrap();
     assert_eq!(e.data["owner_proof"],owner::proof(TOKEN,owner::Role::App,nonce));
     brain.send_text(encode(ev::SESSION_CREATED,Some("fixture"),0.,1,&json!({"session":"fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,owner::Role::Brain,nonce)}))).unwrap();
     brain.send_text(encode(ev::COMMANDS,Some("fixture"),0.2,2,&json!({"cmds":[
       {"cmd_id":"off-target","line":"open other","mode":"background","activate":true},
       {"cmd_id":"already-running","line":"open fixture","mode":"background"},{"cmd_id":"same-target","line":"open fixture","mode":"background","activate":true}]}))).unwrap();
     let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("results missing")};
     let e:Envelope=serde_json::from_str(&t).unwrap();assert_eq!(e.kind,ev::COMMAND_RESULTS);
     let results=e.data["results"].as_array().unwrap();assert_eq!(results[0]["ok"],false);assert_eq!(results[1]["ok"],true);assert_eq!(results[1]["observed"],json!({"via":"native-app","open":"app","foreground":false,"opened_app":"Fixture registered app"}));assert_eq!(results[2]["ok"],true);assert_eq!(results[2]["observed"],json!({"via":"native-app","open":"app","foreground":true,"opened_app":"Fixture registered app"}));
   });
   struct Existing{count:Rc<Cell<u32>>,target:Window,foreground:bool}
   impl RegisteredApps for Existing{type App=();fn resolve(&self,k:&str)->Option<()>{assert_eq!(k,"fixture");Some(())}fn windows(&self,_:&())->Vec<Window>{vec![self.target.clone(),Window{handle:10,pid:99,creation:100}]}
     fn foreground(&self)->Option<Window>{self.foreground.then_some(self.target.clone())}
     fn display_name(&self,_:&())->Option<String>{Some("Fixture registered app".into())}
     fn activate(&mut self,_:&(),target:&Window)->bool{assert_eq!(target,&self.target);self.count.set(self.count.get()+1);self.foreground=true;true}
     fn launch(&mut self,_:&())->bool{panic!("never launch replacement private app")}}
   let count=Rc::new(Cell::new(0));let apps=Existing{count:count.clone(),target:Window{handle:9,pid:binding.pid,creation:binding.start_time},foreground:false};
   let mut cfg=ClientConfig::new("freefall-windows/kouwen-fixture");cfg.mode=Mode::Background;cfg.owner_token=Some(TOKEN.into());cfg.scope=CaptureScope::Private{display:1,binding,name:"fixture".into()};
   let mut client=Client::new(cfg,transport,fakes::backends(Some(binding)).0);client.start(Duration::from_secs(2)).unwrap();
   client.set_native_effects(Box::new(Effects::new(apps,Ink,Box::new(||0))));client.pump(Duration::from_secs(2)).unwrap();assert_eq!(count.get(),1);worker.join().unwrap();
 }
 #[test]fn exact_native_rich_board_and_user_feedback_same_wire(){
   use freefall_client_core::{Client,ClientConfig,fakes,owner,protocol::{Envelope,Mode,ev,encode},transport::{Transport,Incoming,mem_pair}};
   use std::{time::{Duration,Instant},cell::RefCell,rc::Rc};use crate::ink::board::Board;
   const TOKEN:&str="fixture-owner-rich";
   let (transport,mut brain)=mem_pair();let worker=std::thread::spawn(move||{
    let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("create missing")};let e:Envelope=serde_json::from_str(&t).unwrap();let nonce=e.data["owner_nonce"].as_str().unwrap();
    brain.send_text(encode(ev::SESSION_CREATED,Some("fixture"),0.,1,&json!({"session":"fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,owner::Role::Brain,nonce)}))).unwrap();
    loop{if let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap(){let e:Envelope=serde_json::from_str(&t).unwrap();if e.kind==ev::FRAME_META{break}}}
    brain.send_text(encode(ev::COMMANDS,Some("fixture"),0.2,2,&json!({"cmds":[{"cmd_id":"a","line":"box 10 10 20 30 \"Save\" @a keep color=#00ff0080","frame_seq":1,"mode":"guide"},{"cmd_id":"b","line":"circle 10 10 5 @b keep color=blue","frame_seq":1,"mode":"guide"}]}))).unwrap();
    let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("no results")};let e:Envelope=serde_json::from_str(&t).unwrap();assert_eq!(e.kind,ev::COMMAND_RESULTS);assert!(e.data["results"].as_array().unwrap().iter().all(|r|r["ok"]==true));
    for expected in [json!({"kind":"dismissed","ids":["b"],"by":"user"}),json!({"kind":"cleared","ids":["a"],"by":"user"}),json!({"kind":"paused","by":"user"}),json!({"kind":"resumed","by":"user"})]{let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("no native event")};let e:Envelope=serde_json::from_str(&t).unwrap();assert_eq!(e.kind,ev::DRAW_EVENT);assert_eq!(e.data,expected);}
   });
   struct Surface(Rc<RefCell<Board>>);impl InkSurface for Surface{fn render_mark(&self,m:Mark)->bool{self.0.borrow_mut().add(m,Instant::now()).is_ok()}fn clear_marks(&self)->bool{self.0.borrow_mut().clear();true}fn user_clear(&self)->Option<Vec<String>>{self.0.borrow_mut().clear_names()}fn user_dismiss(&self,id:&str)->bool{self.0.borrow_mut().erase_named(id)}fn erase_name(&self,id:&str)->bool{self.0.borrow_mut().erase_named(id);true}}
   let board=Rc::new(RefCell::new(Board::default()));let mut cfg=ClientConfig::new("freefall-windows/kouwen-fixture");cfg.mode=Mode::Guide;cfg.owner_token=Some(TOKEN.into());let mut client=Client::new(cfg,transport,fakes::backends(None).0);client.start(Duration::from_secs(2)).unwrap();client.set_native_effects(Box::new(Effects::new(Apps,Surface(board.clone()),Box::new(||0))));
   assert!(client.capture_once().unwrap());client.pump(Duration::from_secs(2)).unwrap();assert_eq!(board.borrow().kept(),2);assert_eq!(board.borrow().entries[0].mark.rich.alpha,Some(128));assert_eq!(board.borrow().entries[0].mark.rich.label.as_deref(),Some("Save"));
   client.user_dismiss_native_drawing("b").unwrap();client.user_clear_native_drawings().unwrap();client.set_native_draw_paused(true).unwrap();client.set_native_draw_paused(false).unwrap();assert!(board.borrow().entries.is_empty());worker.join().unwrap();
 }
 #[test]fn actual_owner_ax_table_element_follows_and_dismisses_without_secret(){
  use freefall_client_core::{Client,ClientConfig,fakes,owner,privacy::{CaptureScope,AxNode},protocol::{Envelope,Mode,ev,encode},transport::{Transport,Incoming,MemTransport,mem_pair}};use std::{cell::RefCell,rc::Rc};use crate::ink::board::Board;
  const TOKEN:&str="fixture-element-same-owner";let binding=TargetBinding{pid:31,start_time:99};
  fn next(brain:&mut MemTransport,kind:&str)->Envelope{loop{match brain.recv(Duration::from_secs(3)).unwrap().expect("owner message") {Incoming::Text(t)=>{let e:Envelope=serde_json::from_str(&t).unwrap();if e.kind==kind{return e}},Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
  let(t,mut brain)=mem_pair();let(done,wait_done)=std::sync::mpsc::sync_channel(1);let worker=std::thread::spawn(move||{let e=next(&mut brain,ev::SESSION_CREATE);let nonce=e.data["owner_nonce"].as_str().unwrap();brain.send_text(encode(ev::SESSION_CREATED,Some("fixture"),0.,1,&json!({"session":"fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,owner::Role::Brain,nonce)}))).unwrap();
   let table=next(&mut brain,ev::AX_ELEMENTS);let rows=table.data["elements"].as_array().unwrap();let save=rows.iter().find(|e|e["id"]=="save-id").unwrap()["n"].as_u64().unwrap();let password=rows.iter().find(|e|e["role"]=="password").unwrap()["n"].as_u64().unwrap();assert!(!table.data.to_string().contains("fixture-secret"));let id=table.data["table"].as_str().unwrap();
   brain.send_text(encode(ev::COMMANDS,Some("fixture"),0.2,2,&json!({"cmds":[{"cmd_id":"linked","line":format!("box #{save} @save keep"),"element":{"table":id,"n":save},"frame_seq":1,"mode":"guide"},{"cmd_id":"secure","line":format!("box #{password} @pw keep"),"element":{"table":id,"n":password},"frame_seq":1,"mode":"guide"}]}))).unwrap();let results=next(&mut brain,ev::COMMAND_RESULTS);assert_eq!(results.data["results"][0]["ok"],true);assert_eq!(results.data["results"][1]["ok"],false);assert!(results.data["results"][1]["error"].as_str().unwrap().contains("draw_secure_field"));
   let moved=next(&mut brain,ev::DRAW_EVENT);assert_eq!(moved.data,json!({"kind":"moved","ids":["save"],"by":"client"}));let gone=next(&mut brain,ev::DRAW_EVENT);assert_eq!(gone.data,json!({"kind":"dismissed","ids":["save"],"by":"client"}));wait_done.recv_timeout(Duration::from_secs(3)).unwrap();});
  struct Surface(Rc<RefCell<Board>>);impl InkSurface for Surface{fn render_mark(&self,m:Mark)->bool{self.0.borrow_mut().add(m,Instant::now()).is_ok()}fn clear_marks(&self)->bool{self.0.borrow_mut().clear();true}fn suspend_tracks(&self)->bool{self.0.borrow_mut().suspend_tracks();true}fn update_track(&self,m:Mark)->Option<bool>{self.0.borrow_mut().update_track(m)}fn remove_track(&self,id:u64)->bool{self.0.borrow_mut().remove_track(id)}}
  let board=Rc::new(RefCell::new(Board::default()));let (backends,h)=fakes::backends(Some(binding));let node=|x:i64|AxNode{role:"button".into(),title:Some("Save".into()),id:Some("save-id".into()),enabled:true,owner:Some(binding),rect:[x,20,40,30],..Default::default()};let secret=AxNode{role:"field".into(),secure:true,value:Some("fixture-secret".into()),enabled:true,owner:Some(binding),rect:[300,10,60,30],..Default::default()};*h.tree.borrow_mut()=vec![node(20),secret.clone()];
  let mut cfg=ClientConfig::new("freefall-windows/kouwen-fixture");cfg.mode=Mode::Guide;cfg.owner_token=Some(TOKEN.into());cfg.scope=CaptureScope::Private{display:1,binding,name:"fixture".into()};let mut client=Client::new(cfg,t,backends);client.start(Duration::from_secs(2)).unwrap();client.set_native_effects(Box::new(Effects::new(Apps,Surface(board.clone()),Box::new(||0))));
  assert!(client.capture_once().unwrap());client.pump(Duration::from_secs(3)).unwrap();assert_eq!(board.borrow().entries.len(),1);let first=board.borrow().entries[0].mark.shape.clone();let started=board.borrow().entries[0].start;
  *h.tree.borrow_mut()=vec![node(80),secret.clone()];assert!(client.capture_once().unwrap());assert_ne!(board.borrow().entries[0].mark.shape,first);assert_eq!(board.borrow().entries[0].start,started);
  std::thread::sleep(Duration::from_millis(550));assert!(client.capture_once().unwrap());*h.tree.borrow_mut()=vec![secret];assert!(client.capture_once().unwrap());assert!(board.borrow().entries.is_empty());done.send(()).unwrap();worker.join().unwrap();
 }
 #[test]fn real_window_anchor_contract_tracks_same_instance_and_secure_geometry(){
  use std::{cell::RefCell,rc::Rc};use crate::ink::board::Board;
  struct Surface(Rc<RefCell<Board>>);impl InkSurface for Surface{fn render_mark(&self,m:Mark)->bool{self.0.borrow_mut().add(m,Instant::now()).is_ok()}fn clear_marks(&self)->bool{self.0.borrow_mut().clear();true}fn suspend_tracks(&self)->bool{self.0.borrow_mut().suspend_tracks();true}fn update_track(&self,m:Mark)->Option<bool>{self.0.borrow_mut().update_track(m)}fn remove_track(&self,id:u64)->bool{self.0.borrow_mut().remove_track(id)}}
  let board=Rc::new(RefCell::new(Board::default()));let window=AnchorWindow{window:Window{handle:9,pid:4,creation:44},rect:Rect{x:0.,y:0.,w:100.,h:100.}};let windows=Rc::new(RefCell::new(vec![window.clone()]));let fields=Rc::new(RefCell::new(vec![Rect{x:18.,y:18.,w:4.,h:4.}]));let(w,f)=(windows.clone(),fields.clone());let mut e=Effects::new(Apps,Surface(board.clone()),Box::new(||0)).with_window_source(Box::new(move||w.borrow().clone()),Box::new(move |_|f.borrow().clone()));
  let plan=CapturePlan{region:[0.,0.,200.,200.],keep:None,hide:vec![],windows:None,target_pid:None,hide_password_managers:true};e.frame(1,&plan,[200,200]);assert!(e.draw(&cmd(1)).unwrap().unwrap_err().contains("secure_field"));fields.borrow_mut().clear();assert!(e.draw(&cmd(1)).unwrap().is_ok());let first=board.borrow().entries[0].mark.shape.clone();let age=board.borrow().entries[0].start;
  windows.borrow_mut()[0].rect.x+=60.;e.frame(2,&plan,[200,200]);assert_ne!(board.borrow().entries[0].mark.shape,first);assert_eq!(board.borrow().entries[0].start,age);std::thread::sleep(Duration::from_millis(550));e.frame(3,&plan,[200,200]);assert_eq!(e.take_draw_events()[0].kind,DrawKind::Moved);
  windows.borrow_mut()[0].window.creation=45;e.frame(4,&plan,[200,200]);assert!(board.borrow().entries.is_empty());assert_eq!(e.take_draw_events()[0].kind,DrawKind::Dismissed);
 }
 #[test]fn mask_subtraction(){let p=CapturePlan{region:[0.,0.,100.,100.],keep:None,hide:vec![[20.,20.,10.,10.]],windows:None,target_pid:None,hide_password_managers:true};let f=frame(3,&p,[100,100]);assert_eq!(f.allowed.iter().map(|r|r.w*r.h).sum::<f64>(),9900.);}
}
