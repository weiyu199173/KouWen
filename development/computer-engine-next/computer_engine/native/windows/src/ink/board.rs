//! Portable original Mac DrawBoard semantics, consumed by the Win32 UI thread.
//! Every entry is a live annotation, never a durable action/task record.
use super::{Mark,Rect,Shape};
use std::time::{Duration,Instant};
pub const MAX_ON_SCREEN:usize=24;pub const MAX_KEPT:usize=8;
#[derive(Clone,Debug)]pub struct Entry{pub mark:Mark,pub start:Instant,pub until:Option<Instant>,pub scroll:i32,pub max_scroll:i32}
#[derive(Clone,Default,Debug)]pub struct Board{pub entries:Vec<Entry>}
impl Board{
 pub fn kept(&self)->usize{self.entries.iter().filter(|e|e.mark.rich.keep).count()}
 pub fn add(&mut self,mark:Mark,now:Instant)->Result<(),String>{
  let replacing=mark.rich.name.as_ref().and_then(|n|self.entries.iter().position(|e|e.mark.rich.name.as_ref()==Some(n)));
  let was_kept=replacing.map(|i|self.entries[i].mark.rich.keep).unwrap_or(false);
  if mark.rich.keep&&!was_kept&&self.kept()>=MAX_KEPT{return Err("draw_limit: at most 8 kept drawings".into())}
  let until=if mark.rich.keep{None}else{now.checked_add(Duration::from_secs_f64(super::geometry::draw_time(&mark))+Duration::from_millis(mark.expires_ms as u64))};
  let entry=Entry{mark,start:now,until,scroll:0,max_scroll:0};
  if let Some(i)=replacing{self.entries[i]=entry;return Ok(())}
  while self.entries.len()>=MAX_ON_SCREEN{let i=self.entries.iter().position(|e|!e.mark.rich.keep).ok_or("draw_limit: 24 drawings on screen; clear first")?;self.entries.remove(i);}
  self.entries.push(entry);Ok(())
 }
 pub fn suspend_tracks(&mut self){self.entries.retain(|e|e.mark.rich.track.is_some());for e in &mut self.entries{e.mark.clips.clear();}}
 pub fn update_track(&mut self,mark:Mark)->Option<bool>{let id=mark.rich.track?;let entry=self.entries.iter_mut().find(|e|e.mark.rich.track==Some(id))?;let changed=entry.mark.shape!=mark.shape||entry.mark.clips!=mark.clips;entry.mark=mark;Some(changed)}
 pub fn remove_track(&mut self,id:u64)->bool{let before=self.entries.len();self.entries.retain(|e|e.mark.rich.track!=Some(id));self.entries.len()!=before}
 pub fn expire(&mut self,now:Instant)->bool{let old=self.entries.len();self.entries.retain(|e|e.until.is_none_or(|end|end.checked_add(Duration::from_millis(if e.mark.rich.legacy{0}else{800})).is_none_or(|gone|gone>now)));old!=self.entries.len()}
 pub fn scroll_card(&mut self,id:&str,delta:i32)->bool{let item=if id=="latest"{self.entries.iter_mut().rev().find(|e|super::answer::card_text(&e.mark).is_some())}else{self.entries.iter_mut().find(|e|e.mark.rich.name.as_deref()==Some(id)&&super::answer::card_text(&e.mark).is_some())};let Some(item)=item else{return false};item.scroll=item.scroll.saturating_add(delta).clamp(0,item.max_scroll);true}
 pub fn erase_named(&mut self,name:&str)->bool{let before=self.entries.len();self.entries.retain(|e|e.mark.rich.name.as_deref()!=Some(name));self.entries.len()!=before}
 pub fn erase_area(&mut self,r:Rect)->usize{let before=self.entries.len();self.entries.retain(|e|!touches(&e.mark.shape,r));before-self.entries.len()}
 pub fn clear(&mut self){self.entries.clear();}
 pub fn clear_names(&mut self)->Option<Vec<String>>{if self.entries.is_empty(){return None}Some(self.entries.drain(..).filter_map(|e|e.mark.rich.name).collect())}
}
pub fn bounds(points:&[[f64;2]])->Option<Rect>{let first=*points.first()?;let(mut l,mut t,mut r,mut b)=(first[0],first[1],first[0],first[1]);for p in &points[1..]{l=l.min(p[0]);t=t.min(p[1]);r=r.max(p[0]);b=b.max(p[1]);}Some(Rect{x:l-2.,y:t-2.,w:r-l+4.,h:b-t+4.})}
fn touches(shape:&Shape,area:Rect)->bool{let r=match shape{
 Shape::Pen(p)|Shape::Marker(p)|Shape::Stroke(p)=>bounds(p),
 Shape::Circle(r)|Shape::Rect(r)|Shape::Highlight(r)=>Some(Rect{x:r.x-2.,y:r.y-2.,w:r.w+4.,h:r.h+4.}),
 Shape::Arrow(a,b)=>bounds(&[*a,*b]),
 Shape::Label(a,_)|Shape::Card(a,_)|Shape::Text(a,_)|Shape::Step(a,_)=>Some(Rect{x:a[0]-15.,y:a[1]-15.,w:30.,h:30.}),
 Shape::Answer(Some(a),_)=>Some(Rect{x:a[0]-15.,y:a[1]-15.,w:30.,h:30.}),Shape::Answer(None,_)|Shape::Caption(_)=>None,
 };r.is_some_and(|r|r.intersect(area).is_some())}
#[cfg(test)]mod tests{use super::*;use crate::ink::RichStyle;
fn mark(name:Option<&str>,keep:bool,x:f64)->Mark{Mark{shape:Shape::Rect(Rect{x,y:0.,w:10.,h:10.}),clips:vec![Rect{x:0.,y:0.,w:100.,h:100.}],expires_ms:6000,color:None,stroke:None,rich:RichStyle{name:name.map(str::to_owned),keep,..Default::default()}}}
#[test]fn named_replace_keep_and_expire(){let now=Instant::now();let mut board=Board::default();board.add(mark(Some("x"),true,0.),now).unwrap();board.add(mark(Some("x"),false,20.),now).unwrap();assert_eq!(board.entries.len(),1);assert_eq!(board.kept(),0);assert!(board.expire(now+Duration::from_secs(8)));assert!(board.entries.is_empty());}
#[test]fn scroll_clamps_exact_named_card(){let now=Instant::now();let mut board=Board::default();let mut m=mark(Some("note"),false,0.);m.shape=Shape::Answer(None,"answer".into());board.add(m,now).unwrap();board.entries[0].max_scroll=100;assert!(!board.scroll_card("missing",99));assert!(board.scroll_card("note",200));assert_eq!(board.entries[0].scroll,100);assert!(board.scroll_card("latest",-200));assert_eq!(board.entries[0].scroll,0);}
#[test]fn original_limits_and_eraser(){let now=Instant::now();let mut board=Board::default();for _ in 0..8{board.add(mark(None,true,0.),now).unwrap()}assert!(board.add(mark(None,true,0.),now).is_err());for i in 0..20{board.add(mark(Some(&format!("m{i}")),false,20.),now).unwrap()}assert_eq!(board.entries.len(),24);assert_eq!(board.kept(),8);assert!(!board.erase_named("m0"));assert!(board.erase_named("m19"));assert_eq!(board.erase_area(Rect{x:19.,y:0.,w:13.,h:10.}),15);board.clear();assert!(board.entries.is_empty());}
}
