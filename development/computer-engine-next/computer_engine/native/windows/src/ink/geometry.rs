//! Native screen drawing geometry port of locked Freefall DrawGeometry.swift.
use super::{Mark,Rect,Shape};
pub fn arrow_control(a:[f64;2],b:[f64;2],straight:bool)->Option<[f64;2]>{if straight{return None}let dx=b[0]-a[0];let dy=b[1]-a[1];let d=dx.hypot(dy);if d<=1.{return None}let(mut nx,mut ny)=(-dy/d,dx/d);if ny>0.||(ny==0.&&nx>0.){nx=-nx;ny=-ny;}let bend=(d*0.2).min(80.);Some([(a[0]+b[0])/2.+nx*bend,(a[1]+b[1])/2.+ny*bend])}
pub fn arrow(a:[f64;2],b:[f64;2],straight:bool)->Vec<[f64;2]>{let Some(c)=arrow_control(a,b,straight)else{return vec![a,b]};(0..=20).map(|i|{let t=i as f64/20.;let u=1.-t;[u*u*a[0]+2.*u*t*c[0]+t*t*b[0],u*u*a[1]+2.*u*t*c[1]+t*t*b[1]]}).collect()}
pub fn head(a:[f64;2],b:[f64;2],straight:bool)->[[f64;2];3]{let c=arrow_control(a,b,straight).unwrap_or(a);let angle=(b[1]-c[1]).atan2(b[0]-c[0]);let spread=std::f64::consts::PI/7.;let corner=|a:f64|[b[0]-a.cos()*14.,b[1]-a.sin()*14.];[corner(angle-spread),b,corner(angle+spread)]}
pub fn smooth(pts:&[[f64;2]])->Vec<[f64;2]>{let Some(first)=pts.first()else{return vec![]};let mut out=vec![*first];for i in 0..pts.len().saturating_sub(1){let p0=pts[i.saturating_sub(1)];let p1=pts[i];let p2=pts[i+1];let p3=pts[(i+2).min(pts.len()-1)];let c1=[p1[0]+(p2[0]-p0[0])/6.,p1[1]+(p2[1]-p0[1])/6.];let c2=[p2[0]-(p3[0]-p1[0])/6.,p2[1]-(p3[1]-p1[1])/6.];for j in 1..=5{let t=j as f64/5.;let u=1.-t;out.push([u*u*u*p1[0]+3.*u*u*t*c1[0]+3.*u*t*t*c2[0]+t*t*t*p2[0],u*u*u*p1[1]+3.*u*u*t*c1[1]+3.*u*t*t*c2[1]+t*t*t*p2[1]])}}out}
pub fn length(pts:&[[f64;2]])->f64{pts.windows(2).map(|p|(p[1][0]-p[0][0]).hypot(p[1][1]-p[0][1])).sum()}
pub fn trim(pts:&[[f64;2]],fraction:f64)->Vec<[f64;2]>{let Some(first)=pts.first()else{return vec![]};if fraction>=1.{return pts.to_vec()}let mut out=vec![*first];let mut left=length(pts)*fraction.clamp(0.,1.);for p in pts.windows(2){let(a,b)=(p[0],p[1]);let d=(b[0]-a[0]).hypot(b[1]-a[1]);if left<=d{let k=if d==0.{0.}else{left/d};out.push([a[0]+(b[0]-a[0])*k,a[1]+(b[1]-a[1])*k]);break}out.push(b);left-=d;}out}
pub fn shape_path(mark:&Mark)->Option<Vec<[f64;2]>>{match &mark.shape{
 Shape::Pen(p)|Shape::Stroke(p)|Shape::Marker(p)=>Some(smooth(p)),
 Shape::Arrow(a,b)=>Some(arrow(*a,*b,mark.rich.straight)),
 Shape::Rect(r)|Shape::Highlight(r)=>Some(vec![[r.x,r.y],[r.x+r.w,r.y],[r.x+r.w,r.y+r.h],[r.x,r.y+r.h],[r.x,r.y]]),
 Shape::Circle(r)=>Some((0..=64).map(|i|{let a=i as f64*std::f64::consts::TAU/64.;[r.x+r.w*(1.+a.cos())/2.,r.y+r.h*(1.+a.sin())/2.]}).collect()),
 _=>None}}
pub fn draw_time(mark:&Mark)->f64{if mark.rich.legacy{return 0.}match &mark.shape{Shape::Pen(p)|Shape::Marker(p)|Shape::Stroke(p)=>(length(p)/mark.rich.speed.unwrap_or(700).max(1) as f64).clamp(0.2,6.),_=>0.45}}
pub fn anchor(mark:&Mark)->Option<[f64;2]>{match &mark.shape{Shape::Rect(r)|Shape::Circle(r)|Shape::Highlight(r)=>Some([r.x+r.w/2.,r.y+r.h]),Shape::Arrow(a,_)=>Some(*a),Shape::Pen(p)|Shape::Marker(p)|Shape::Stroke(p)=>p.last().copied(),Shape::Label(p,_)|Shape::Card(p,_)|Shape::Text(p,_)|Shape::Step(p,_)=>Some(*p),Shape::Answer(Some(p),_)=>Some(*p),Shape::Answer(None,_)|Shape::Caption(_)=>None}}
fn union(a:Rect,b:Rect)->Rect{let x=a.x.min(b.x);let y=a.y.min(b.y);Rect{x,y,w:(a.x+a.w).max(b.x+b.w)-x,h:(a.y+a.h).max(b.y+b.h)-y}}
/// Conservative local raster bounding box, clipped to exact source-frame areas.
pub fn raster_area(mark:&Mark)->Option<Rect>{let width=mark.stroke.unwrap_or(16) as f64+16.;let text_area=|p:[f64;2]|Rect{x:p[0]-20.,y:p[1]-20.,w:450.,h:1250.};let r=match &mark.shape{
 Shape::Card(..)|Shape::Answer(..)=>return super::answer::card_area(mark),Shape::Label(p,_)|Shape::Text(p,_)|Shape::Step(p,_)=>text_area(*p),Shape::Caption(_)=>{let clip=*mark.clips.first()?;Rect{x:clip.x,y:(clip.y+clip.h-500.).max(clip.y),w:clip.w.min(740.),h:clip.h.min(500.)}},
 _=>{let pts=shape_path(mark)?;let p=super::board::bounds(&pts)?;let bounds=Rect{x:p.x-width,y:p.y-width,w:p.w+2.*width,h:p.h+2.*width};if mark.rich.label.is_some(){anchor(mark).map(|a|union(bounds,text_area(a))).unwrap_or(bounds)}else{bounds}}
 };mark.clips.iter().filter_map(|clip|clip.intersect(r)).reduce(union)}
/// Source-over premultiplied BGRA pixel. Input `src` is straight BGR.
pub fn blend(dst:&mut [u8],src:[u8;3],alpha:u8){let a=alpha as u32;let inv=255-a;for i in 0..3{dst[i]=((src[i] as u32*a+dst[i] as u32*inv+127)/255).min(255) as u8;}dst[3]=(a+(dst[3] as u32*inv+127)/255).min(255) as u8;}
#[cfg(test)]mod tests{use super::*;
#[test]fn curvature_and_pacing(){assert_eq!(arrow_control([0.,0.],[100.,0.],false),Some([50.,-20.]));assert_eq!(arrow_control([0.,0.],[100.,0.],true),None);assert_eq!(trim(&[[0.,0.],[10.,0.],[10.,10.]],0.75).last(),Some(&[10.,5.]));assert_eq!(smooth(&[[0.,0.],[10.,0.],[10.,10.]]).last(),Some(&[10.,10.]));}
#[test]fn premultiplied_rgba(){let mut d=[0;4];blend(&mut d,[100,150,200],128);assert_eq!(d,[50,75,100,128]);blend(&mut d,[255,0,0],128);assert_eq!(d,[153,37,50,192]);}
}

/// Original SecureFields.covers: ink bounds with 4pt padding; text/step/card
/// anchor has a 28pt box. Do not substitute raster allocation bounds.
pub fn secure_bounds(mark:&Mark)->Option<Rect>{match &mark.shape{
 Shape::Answer(None,_)|Shape::Caption(_)=>None,
 Shape::Answer(Some(p),_)=>Some(Rect{x:p[0]-14.,y:p[1]-14.,w:28.,h:28.}),
 Shape::Label(p,_)|Shape::Card(p,_)|Shape::Text(p,_)|Shape::Step(p,_)=>Some(Rect{x:p[0]-14.,y:p[1]-14.,w:28.,h:28.}),
 Shape::Rect(r)|Shape::Circle(r)|Shape::Highlight(r)=>Some(Rect{x:r.x-4.,y:r.y-4.,w:r.w+8.,h:r.h+8.}),
 _=>{let pts=shape_path(mark)?;let r=super::board::bounds(&pts)?;Some(Rect{x:r.x-2.,y:r.y-2.,w:r.w+4.,h:r.h+4.})}
}}
pub fn center(mark:&Mark)->Option<[f64;2]>{let r=secure_bounds(mark)?;Some([r.x+r.w/2.,r.y+r.h/2.])}
pub fn translate(mark:&mut Mark,dx:f64,dy:f64){let p=|x:&mut[f64;2]|{x[0]+=dx;x[1]+=dy};match &mut mark.shape{
 Shape::Pen(points)|Shape::Stroke(points)|Shape::Marker(points)=>{for pt in points{p(pt)}},Shape::Rect(r)|Shape::Circle(r)|Shape::Highlight(r)=>{r.x+=dx;r.y+=dy},Shape::Arrow(a,b)=>{p(a);p(b)},Shape::Label(a,_)|Shape::Card(a,_)|Shape::Text(a,_)|Shape::Step(a,_)=>p(a),Shape::Answer(Some(a),_)=>p(a),Shape::Answer(None,_)|Shape::Caption(_)=>{}
}}
