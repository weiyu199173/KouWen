//! Exact frame coordinates and current owner generation, not later screenshot guesses.
#[derive(Clone,Copy,Debug,PartialEq,serde::Deserialize,serde::Serialize)]pub struct Rect{pub x:f64,pub y:f64,pub w:f64,pub h:f64}
impl Rect{
 pub fn valid(self)->bool{[self.x,self.y,self.w,self.h,self.x+self.w,self.y+self.h].into_iter().all(f64::is_finite)&&self.w>0.&&self.h>0.}
 pub fn intersect(self,b:Self)->Option<Self>{let x=self.x.max(b.x);let y=self.y.max(b.y);let r=(self.x+self.w).min(b.x+b.w);let d=(self.y+self.h).min(b.y+b.h);(r>x&&d>y).then_some(Self{x,y,w:r-x,h:d-y})}
}
#[derive(Clone,Debug,PartialEq,serde::Deserialize,serde::Serialize)]#[serde(tag="kind",content="value",rename_all="snake_case")]
pub enum Shape{Pen(Vec<[f64;2]>),Marker(Vec<[f64;2]>),Stroke(Vec<[f64;2]>),Circle(Rect),Rect(Rect),Highlight(Rect),Arrow([f64;2],[f64;2]),Label([f64;2],String),Card([f64;2],String),Answer(Option<[f64;2]>,String),Text([f64;2],String),Step([f64;2],String),Caption(String)}
#[derive(Clone,Debug,Default)]pub struct RichStyle{pub name:Option<String>,pub keep:bool,pub label:Option<String>,pub straight:bool,pub speed:Option<u32>,pub alpha:Option<u8>,pub track:Option<u64>,pub icon:Option<String>,pub legacy:bool}
#[derive(Clone,Debug,serde::Deserialize,serde::Serialize)]pub struct Frame{pub generation:u64,pub sequence:u64,pub pixels:[u32;2],pub physical:Rect,pub allowed:Vec<Rect>}
#[derive(Clone,Debug)]pub struct Mark{pub shape:Shape,pub clips:Vec<Rect>,pub expires_ms:u32,pub color:Option<u32>,pub stroke:Option<u32>,pub rich:RichStyle}
impl Frame{
 fn point(&self,[x,y]:[f64;2])->Option<[f64;2]>{let[w,h]=self.pixels;if w==0||h==0||!x.is_finite()||!y.is_finite()||x<0.||y<0.||x>w as f64||y>h as f64{return None}Some([self.physical.x+x*self.physical.w/w as f64,self.physical.y+y*self.physical.h/h as f64])}
 fn rect(&self,r:Rect)->Option<Rect>{if !r.valid(){return None}let[x,y]=self.point([r.x,r.y])?;let[right,bottom]=self.point([r.x+r.w,r.y+r.h])?;Some(Rect{x,y,w:right-x,h:bottom-y})}
 fn circle(&self,r:Rect)->Option<Rect>{
  if !r.valid(){return None}
  let[w,h]=self.pixels;if w==0||h==0{return None}
  // Upstream permits an ellipse crossing an edge. Keep the ellipse geometry;
  // the renderer clips to the actual authorized source regions, not a later screen.
  if r.intersect(Rect{x:0.,y:0.,w:w as f64,h:h as f64}).is_none(){return None}
  let sx=self.physical.w/w as f64;let sy=self.physical.h/h as f64;
  let projected=Rect{x:self.physical.x+r.x*sx,y:self.physical.y+r.y*sy,w:r.w*sx,h:r.h*sy};
  projected.valid().then_some(projected)
 }
 pub fn project(&self,generation:u64,sequence:u64,shape:Shape,ttl_ms:u32)->Option<Mark>{
  if self.generation!=generation||self.sequence!=sequence||!self.physical.valid()||ttl_ms==0{return None}
  let clips=self.allowed.iter().copied().filter(|r|r.valid()).filter_map(|r|self.physical.intersect(r)).collect::<Vec<_>>();if clips.is_empty(){return None}
  let shape=match shape{Shape::Pen(p)=>Shape::Pen(p.into_iter().map(|p|self.point(p)).collect::<Option<Vec<_>>>()?),Shape::Marker(p)=>Shape::Marker(p.into_iter().map(|p|self.point(p)).collect::<Option<Vec<_>>>()?),Shape::Stroke(p)=>Shape::Stroke(p.into_iter().map(|p|self.point(p)).collect::<Option<Vec<_>>>()?),Shape::Circle(r)=>Shape::Circle(self.circle(r)?),Shape::Rect(r)=>Shape::Rect(self.rect(r)?),Shape::Highlight(r)=>Shape::Highlight(self.rect(r)?),Shape::Arrow(a,b)=>Shape::Arrow(self.point(a)?,self.point(b)?),Shape::Label(p,t)=>Shape::Label(self.point(p)?,t),Shape::Card(p,t)=>Shape::Card(self.point(p)?,t),Shape::Answer(p,t)=>Shape::Answer(match p{Some(p)=>Some(self.point(p)?),None=>None},t),Shape::Text(p,t)=>Shape::Text(self.point(p)?,t),Shape::Step(p,t)=>Shape::Step(self.point(p)?,t),Shape::Caption(t)=>Shape::Caption(t)};
  Some(Mark{shape,clips,expires_ms:ttl_ms.clamp(2000,20000),color:None,stroke:None,rich:RichStyle::default()})
 }
}
pub mod board;
pub mod geometry;
pub mod answer;
#[cfg(windows)]pub mod native;
#[cfg(all(windows,feature="owner-effects"))]pub mod native_window;
pub trait InkSurface{fn drawing_available(&self)->bool{false}fn render_mark(&self,mark:Mark)->bool;fn clear_marks(&self)->bool;fn suspend_tracks(&self)->bool{self.clear_marks()}fn update_track(&self,_:Mark)->Option<bool>{None}fn remove_track(&self,_:u64)->bool{false}fn user_clear(&self)->Option<Vec<String>>{self.clear_marks();None}fn user_dismiss(&self,_:&str)->bool{false}fn scroll_drawing(&self,_:&str,_:i32)->bool{false}fn erase_name(&self,_:&str)->bool{false}fn erase_area(&self,_:Rect)->Option<usize>{None}}
pub struct InkSession<S>{surface:S,generation:Option<u64>,frame:Option<Frame>}
impl<S:InkSurface> InkSession<S>{
 pub fn new(surface:S)->Self{Self{surface,generation:None,frame:None}}
 pub fn drawing_available(&self)->bool{self.generation.is_some()&&self.surface.drawing_available()}
 pub fn begin(&mut self,generation:u64)->bool{self.generation=None;self.frame=None;if !self.surface.clear_marks(){return false}self.generation=Some(generation);true}
 pub fn frame(&mut self,frame:Frame)->bool{if Some(frame.generation)!=self.generation||self.frame.as_ref().is_some_and(|old|old.sequence>=frame.sequence){return false}self.frame=Some(frame);true}
 pub fn render(&self,g:u64,s:u64,shape:Shape,ttl:u32)->bool{self.render_styled(g,s,shape,ttl,None,None)}
 pub fn render_styled(&self,g:u64,s:u64,shape:Shape,ttl:u32,color:Option<u32>,stroke:Option<u32>)->bool{self.render_rich(g,s,shape,ttl,color,stroke,RichStyle::default())}
 pub fn make_mark(&self,g:u64,s:u64,shape:Shape,ttl:u32,color:Option<u32>,stroke:Option<u32>,rich:RichStyle)->Option<Mark>{if self.generation!=Some(g){return None}let mut mark=self.frame.as_ref()?.project(g,s,shape,ttl)?;mark.color=color;mark.stroke=stroke;mark.rich=rich;Some(mark)}
 pub fn render_rich(&self,g:u64,s:u64,shape:Shape,ttl:u32,color:Option<u32>,stroke:Option<u32>,rich:RichStyle)->bool{self.make_mark(g,s,shape,ttl,color,stroke,rich).is_some_and(|mark|self.surface.render_mark(mark))}
 pub fn submit_mark(&self,mark:Mark)->bool{self.surface.render_mark(mark)}
 pub fn suspend_tracks(&self,g:u64)->bool{self.generation==Some(g)&&self.surface.suspend_tracks()}
 pub fn update_track(&self,g:u64,mark:Mark)->Option<bool>{if self.generation!=Some(g){return None}self.surface.update_track(mark)}
 pub fn remove_track(&self,g:u64,id:u64)->bool{self.generation==Some(g)&&self.surface.remove_track(id)}
 pub fn project_point(&self,g:u64,s:u64,p:[f64;2])->Option<[f64;2]>{if self.generation!=Some(g){return None}let f=self.frame.as_ref().filter(|f|f.sequence==s)?;let p=f.point(p)?;f.allowed.iter().any(|r|p[0]>=r.x&&p[0]<r.x+r.w&&p[1]>=r.y&&p[1]<r.y+r.h).then_some(p)}
 pub fn project_rect(&self,g:u64,s:u64,r:Rect)->Option<Rect>{if self.generation!=Some(g){return None}self.frame.as_ref().filter(|f|f.sequence==s)?.rect(r)}
 pub fn erase_named(&self,g:u64,name:&str)->bool{self.generation==Some(g)&&self.surface.erase_name(name)}
 pub fn erase_area(&self,g:u64,s:u64,area:Rect)->Option<usize>{if self.generation!=Some(g){return None}let f=self.frame.as_ref().filter(|f|f.sequence==s)?;self.surface.erase_area(f.rect(area)?)}
 pub fn user_clear(&self,g:u64)->Option<Vec<String>>{if self.generation!=Some(g){return None}self.surface.user_clear()}
 pub fn user_dismiss(&self,g:u64,name:&str)->bool{self.generation==Some(g)&&self.surface.user_dismiss(name)}
 pub fn scroll_drawing(&self,g:u64,id:&str,delta:i32)->bool{self.generation==Some(g)&&self.surface.scroll_drawing(id,delta)}
 pub fn clear_owner(&self,g:u64)->bool{self.generation==Some(g)&&self.surface.clear_marks()}
 pub fn clear_current(&self,g:u64,s:u64)->bool{self.generation==Some(g)&&self.frame.as_ref().is_some_and(|f|f.sequence==s)&&self.surface.clear_marks()}
 pub fn invalidate_frame(&mut self,g:u64)->bool{if self.generation!=Some(g){return false}self.frame=None;self.surface.clear_marks()}
 pub fn stop(&mut self,g:u64)->bool{if self.generation!=Some(g){return false}self.generation=None;self.frame=None;self.surface.clear_marks()}
}
#[cfg(test)]mod tests{
 use super::*;use std::cell::Cell;
 fn f()->Frame{Frame{generation:2,sequence:5,pixels:[100,100],physical:Rect{x:-300.,y:100.,w:200.,h:200.},allowed:vec![Rect{x:-300.,y:100.,w:100.,h:100.}]}}
 #[test]fn exact_dpi_negative_origin(){let mark=f().project(2,5,Shape::Pen(vec![[0.,0.],[50.,50.]]),10000).unwrap();assert_eq!(mark.shape,Shape::Pen(vec![[-300.,100.],[-200.,200.]]));assert_eq!(mark.clips.len(),1)}
 #[test]fn edge_circle_projects_and_retains_owner_clip(){let mark=f().project(2,5,Shape::Circle(Rect{x:-10.,y:-10.,w:20.,h:20.}),10000).unwrap();assert_eq!(mark.shape,Shape::Circle(Rect{x:-320.,y:80.,w:40.,h:40.}));assert_eq!(mark.clips,vec![Rect{x:-300.,y:100.,w:100.,h:100.}]);}
 #[test]fn stale_frame_never_project(){assert!(f().project(2,4,Shape::Caption("x".into()),10000).is_none());assert!(f().project(1,5,Shape::Caption("x".into()),10000).is_none());}
 #[test]fn invalid_geometry_and_unowned_regions(){assert!(f().project(2,5,Shape::Pen(vec![[f64::NAN,0.]]),1).is_none());let mut f=f();f.allowed.clear();assert!(f.project(2,5,Shape::Caption("x".into()),1).is_none());}
 struct Surface{renders:Cell<u32>,clears:Cell<u32>}impl InkSurface for Surface{fn render_mark(&self,_:Mark)->bool{self.renders.set(self.renders.get()+1);true}fn clear_marks(&self)->bool{self.clears.set(self.clears.get()+1);true}}
 #[test]fn stop_retires_exact_generation(){let mut s=InkSession::new(Surface{renders:Cell::new(0),clears:Cell::new(0)});assert!(s.begin(2));assert!(s.frame(f()));assert!(s.render(2,5,Shape::Caption("x".into()),10000));assert!(s.stop(2));assert!(!s.frame(f()));assert!(!s.render(2,5,Shape::Caption("late".into()),10000));assert_eq!(s.surface.renders.get(),1);assert_eq!(s.surface.clears.get(),2);}
}
