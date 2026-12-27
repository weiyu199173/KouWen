//! Presentation only: existing GNOME Shell extension, after native Portal grant.
//! No substitute for capture, input, or the original user-selected scope.
use std::{fs::{self,File},os::unix::fs::MetadataExt,time::Duration};
use freefall_client_core::{owner::random_hex,privacy::{CapturePlan,ProcessProbe},protocol::{WireCommand,brain::{InkDraw,InkShape}}};
use freefall_lines::{commands::{self,Parsed,Command},draw};
use serde_json::{Value,json};
use zbus::blocking::{Connection,Proxy};
use crate::{proc::ProcProbe,registered_app::DesktopInk};
const NAME:&str="org.kouwen.ScopedWindow1";
const SHELL:&str="org.gnome.Shell";
const PATH:&str="/org/kouwen/ScopedWindow1";
fn err(e:impl std::fmt::Display)->String{format!("native drawing: {e}")}
struct Pin{pid:u32,dir:File,identity:(u64,u64,u32,u64)}
impl Pin{
 fn observe(pid:u32,dir:&File)->Option<(u64,u64,u32,u64)>{
  let p=format!("/proc/{pid}");let a=dir.metadata().ok()?;let b=fs::metadata(&p).ok()?;
  let own=fs::metadata("/proc/self").ok()?.uid();
  if (a.dev(),a.ino(),a.uid())!=(b.dev(),b.ino(),b.uid())||b.uid()!=own{return None}
  let stat=fs::read_to_string(format!("{p}/stat")).ok()?;
  let state=stat.rsplit_once(')')?.1.split_whitespace().next()?;
  if state=="Z"||state=="X"{return None}
  let start=ProcProbe.start_time(pid)?;
  let path=fs::metadata("/usr/bin/gnome-shell").ok()?;let exe=fs::metadata(format!("{p}/exe")).ok()?;
  if start==0||!path.is_file()||path.uid()!=0||path.mode()&0o022!=0||(path.dev(),path.ino())!=(exe.dev(),exe.ino()){return None}
  let c=fs::metadata(p).ok()?;if (c.dev(),c.ino(),c.uid())!=(b.dev(),b.ino(),b.uid()){return None}
  Some((b.dev(),b.ino(),b.uid(),start))
 }
 fn new(pid:u32)->Result<Self,String>{let dir=File::open(format!("/proc/{pid}")).map_err(err)?;let identity=Self::observe(pid,&dir).ok_or("Shell identity unavailable")?;Ok(Self{pid,dir,identity})}
 fn live(&self)->bool{Self::observe(self.pid,&self.dir)==Some(self.identity)}
}
fn bus(c:&Connection)->Result<Proxy<'_>,String>{Proxy::new(c,"org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus").map_err(err)}
fn owner(c:&Connection,name:&str)->Result<String,String>{bus(c)?.call("GetNameOwner",&(name,)).map_err(err)}
struct Lease{token:String,epoch:u64,geometry:[i32;4],size:[u32;2]}
pub struct GnomeInk{conn:Option<Connection>,peer:String,pin:Pin,lease:Option<Lease>}
fn geometry(p:&CapturePlan,size:[u32;2])->Option<[i32;4]>{
 if p.keep.is_some()||!p.hide.is_empty()||p.target_pid.is_some()||size[0]==0||size[1]==0||u64::from(size[0])*u64::from(size[1])>16_000_000{return None}
 if !p.region.iter().all(|v|v.is_finite()&&v.fract()==0.&&*v>=i32::MIN as f64&&*v<=i32::MAX as f64)||p.region[2]<=0.||p.region[3]<=0.{return None}
 Some(p.region.map(|v|v as i32))
}
fn parsed(c:&WireCommand,size:Option<[u32;2]>)->Option<Command>{
 let(w,h)=size.map_or((None,None),|[w,h]|(Some(w as i64),Some(h as i64)));
 match commands::parse_line(&c.line,w,h,0,None,false)?{Parsed::Command(p)if draw::is_draw_verb(&p.verb)=>Some(p),_=>None}
}
/// Original Mac InkDraw bounding geometry -> exact original PortalDraw verbs.
/// PortalDraw v1 accepts integer screenshot coordinates; no truncation or
/// replacement scope is allowed. Original legacy ignores wire color (canopy).
fn legacy_args(ink:&InkDraw,size:[u32;2])->Result<(&'static str,Value,u64),String>{
 let ttl=ink.ttl_ms.unwrap_or(1200);if ttl>9_007_199_254_740_991{return Err("legacy ttl not representable".into())}
 if matches!(ink.shape,InkShape::Clear){return Ok(("clear",json!({}),ttl))}
 let val=|key:&str|ink.params.get(key).and_then(Value::as_f64);
 let integer=|v:f64|->Result<i64,String>{if v.is_finite()&&v.fract()==0.&&v.abs()<=9_007_199_254_740_991. {Ok(v as i64)}else{Err("legacy geometry requires exact integer screenshot coordinates".into())}};
 let x=integer(val("x").unwrap_or(0.))?;let y=integer(val("y").unwrap_or(0.))?;
 let w=integer(val("w").or_else(||ink.params.get("r").map(|r|r.as_f64().unwrap_or(10.)*2.)).unwrap_or(40.))?;
 let h=integer(val("h").unwrap_or(w as f64))?;
 let inside=|a:i64,b:i64|a>=0&&b>=0&&a<i64::from(size[0])&&b<i64::from(size[1]);
 if !inside(x,y){return Err("legacy origin outside source".into())}
 let (shape,args)=match ink.shape{
  InkShape::Text=>("text",json!({"x":x,"y":y,"text":ink.params.get("text").and_then(Value::as_str).unwrap_or("")})),
  InkShape::Circle|InkShape::Rect=>{if w<=0||h<=0||x.checked_add(w).is_none_or(|v|v>i64::from(size[0]))||y.checked_add(h).is_none_or(|v|v>i64::from(size[1])){return Err("legacy bounds outside source".into())}
   (if ink.shape==InkShape::Circle{"ellipse"}else{"box"},json!({"x":x,"y":y,"w":w,"h":h}))},
  InkShape::Arrow|InkShape::Line=>{let x2=x.checked_add(w).ok_or("invalid legacy endpoint")?;let y2=y.checked_add(h).ok_or("invalid legacy endpoint")?;if !inside(x2,y2){return Err("legacy endpoint outside source".into())}
   (if ink.shape==InkShape::Arrow{"arrow"}else{"line"},json!({"x1":x,"y1":y,"x2":x2,"y2":y2}))},
  InkShape::Clear=>unreachable!()
 };Ok((shape,args,ttl))
}
impl GnomeInk{
 pub fn connect()->Result<Self,String>{
  let conn=zbus::blocking::connection::Builder::session().map_err(err)?.method_timeout(Duration::from_millis(1800)).build().map_err(err)?;
  let peer=owner(&conn,NAME)?;if !peer.starts_with(':')||owner(&conn,SHELL)?!=peer{return Err("Shell peer unavailable".into())}
  let pid:u32=bus(&conn)?.call("GetConnectionUnixProcessID",&(&peer,)).map_err(err)?;
  let pin=Pin::new(pid)?;let s=Self{conn:Some(conn),peer,pin,lease:None};
  let v:u32=s.proxy()?.call("GetPortalDrawingVersion",&()).map_err(err)?;if v!=1{return Err("Portal drawing extension version unavailable".into())}Ok(s)
 }
 fn proxy(&self)->Result<Proxy<'_>,String>{
  let c=self.conn.as_ref().ok_or("drawing channel closed")?;
  if !self.pin.live()||owner(c,NAME)?!=self.peer||owner(c,SHELL)?!=self.peer{return Err("drawing Shell owner changed".into())}
  Proxy::new(c,self.peer.as_str(),PATH,NAME).map_err(err)
 }
 fn disconnect(&mut self){self.lease=None;self.conn.take();}
 fn begin(&mut self,g:[i32;4],size:[u32;2])->Result<(),String>{
  self.clear();let token=random_hex()?[..32].to_owned();
  let(ok,epoch):(bool,u64)=self.proxy()?.call("PortalDrawBegin",&(&token,g.to_vec(),size.to_vec())).map_err(err)?;
  if !ok||epoch==0{return Err("native drawing lease not opened".into())}
  self.lease=Some(Lease{token,epoch,geometry:g,size});Ok(())
 }
 fn submit_inner(&mut self,c:&WireCommand,p:&CapturePlan,size:[u32;2])->Result<Value,String>{
  let g=geometry(p,size).ok_or("no eligible current full-monitor drawing geometry")?;
  let d=parsed(c,Some(size)).ok_or("drawing syntax or element unavailable")?;
  self.paint(g,size,&d.verb,Value::Object(d.args),Value::Null)?;Ok(json!({"via":"gnome-shell-portal-draw","painted":true}))
 }
 fn paint(&mut self,g:[i32;4],size:[u32;2],shape:&str,args:Value,ttl:Value)->Result<(),String>{
  if self.lease.as_ref().is_none_or(|l|l.geometry!=g||l.size!=size){self.begin(g,size)?}
  let l=self.lease.as_ref().ok_or("drawing lease unavailable")?;
  let payload=serde_json::to_string(&json!({"token":l.token,"epoch":l.epoch,"source":size,"shape":shape,"args":args,"ttl":ttl})).map_err(err)?;
  let painted:bool=self.proxy()?.call("PortalDrawSubmit",&(payload,)).map_err(err)?;
  if !painted{return Err("native drawing paint not acknowledged".into())}
  self.proxy()?;Ok(())
 }
}
impl DesktopInk for GnomeInk{
 fn supports(&self,c:&WireCommand)->bool{self.conn.is_some()&&parsed(c,None).is_some()}
 fn submit(&mut self,c:&WireCommand,_seq:u32,p:&CapturePlan,size:[u32;2])->Result<Value,String>{let r=self.submit_inner(c,p,size);if r.is_err(){self.disconnect()}r}
 fn legacy(&mut self,event:&InkDraw,_seq:u32,p:&CapturePlan,size:[u32;2])->Result<(),String>{
  let g=geometry(p,size).ok_or("no eligible current full-monitor drawing geometry")?;
  let(shape,args,ttl)=legacy_args(event,size)?;
  let result=self.paint(g,size,shape,args,json!(ttl));if result.is_err(){self.disconnect()}result
 }
 fn clear(&mut self){if let Some(l)=self.lease.take(){let result=self.proxy().and_then(|p|p.call::<_,_,bool>("PortalDrawFinish",&(&l.token,false)).map_err(err));if !matches!(result,Ok(true)){self.disconnect()}}}
}
impl Drop for GnomeInk{fn drop(&mut self){self.clear();self.disconnect()}}
#[cfg(test)]mod tests{use super::*;#[test]fn only_real_full_frame_geometry(){
 let mut p=CapturePlan{region:[-100.,0.,100.,100.],keep:None,hide:vec![],windows:None,target_pid:None,hide_password_managers:true};
 assert_eq!(geometry(&p,[100,100]),Some([-100,0,100,100]));p.hide.push([-90.,0.,1.,1.]);assert!(geometry(&p,[100,100]).is_none());p.hide.clear();p.keep=Some(vec![]);assert!(geometry(&p,[100,100]).is_none());p.keep=None;p.region[0]=f64::NAN;assert!(geometry(&p,[100,100]).is_none());
}}

#[cfg(test)]mod legacy_tests{use super::*;
 #[test]fn original_legacy_geometry_and_ttl_exact(){
 let input=|v:Value|serde_json::from_value::<InkDraw>(v).unwrap();
 let e=input(json!({"shape":"circle","params":{"x":20,"y":30,"r":10},"color":"#ffff00"}));
 let(shape,args,ttl)=legacy_args(&e,[100,100]).unwrap();assert_eq!(shape,"ellipse");assert_eq!(args,json!({"x":20,"y":30,"w":20,"h":20}));assert_eq!(ttl,1200);
 let e=input(json!({"shape":"arrow","params":{"x":5,"y":10,"w":10,"h":20},"ttl_ms":500}));assert_eq!(legacy_args(&e,[100,100]).unwrap(),("arrow",json!({"x1":5,"y1":10,"x2":15,"y2":30}),500));
 let e=input(json!({"shape":"rect","params":{"x":20.5,"y":30,"w":20,"h":20}}));assert!(legacy_args(&e,[100,100]).is_err());
 let e=input(json!({"shape":"rect","params":{"x":85,"y":30,"w":20,"h":20}}));assert!(legacy_args(&e,[100,100]).is_err());
 let e=input(json!({"shape":"clear","params":{}}));assert_eq!(legacy_args(&e,[100,100]).unwrap(),("clear",json!({}),1200));
 }
}
