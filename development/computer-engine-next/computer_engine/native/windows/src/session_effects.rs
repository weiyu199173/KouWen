//! Windows adapter instantiated INSIDE the same verified Freefall Client.
//! No RPC listener, extra approval, or second planner. Build with the audited
//! Windows-only staging patch, never modify pristine upstream sources.
use crate::{application::{self,RegisteredApps,ResultState},ink::{Frame,InkSession,Rect,Shape,InkSurface}};
use freefall_client_core::{privacy::{CapturePlan,TargetBinding},protocol::WireCommand,session::NativeEffects};
use serde_json::{Value,json};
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
use freefall_lines::{commands::{self,Parsed,Command},draw};
enum NativeDraw{Clear,Mark(Shape)}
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
    if a.contains_key("id")||a.get("keep").and_then(Value::as_bool)==Some(true)||a.contains_key("label")||c.verb.starts_with("el_")||c.verb=="erase"{
        return Err("this native candidate has not yet implemented persistent/element-linked/labelled drawing".into());
    }
    let point=||Ok::<_,String>([n("x")?,n("y")?]);
    let shape=match c.verb.as_str(){
      "clear"=>return Ok(NativeDraw::Clear),
      "circle"=>{let r=n("r")?;Shape::Circle(Rect{x:n("x")?-r,y:n("y")?-r,w:2.*r,h:2.*r})},
      "box"|"highlight"|"ellipse"=>{let r=Rect{x:n("x")?,y:n("y")?,w:n("w")?,h:n("h")?};if c.verb=="ellipse"{Shape::Circle(r)}else{Shape::Rect(r)}},
      "line"|"arrow"=>{let p=[n("x1")?,n("y1")?];let q=[n("x2")?,n("y2")?];if c.verb=="arrow"{Shape::Arrow(p,q)}else{Shape::Pen(vec![p,q])}},
      "stroke"=>Shape::Pen(serde_json::from_value(a["pts"].clone()).map_err(|_|"invalid stroke")?),
      "pen"|"marker"=>{let mut p=point()?;let mut pts=vec![p];let moves:Vec<[f64;2]>=serde_json::from_value(a["moves"].clone()).map_err(|_|"invalid ink moves")?;for q in moves{p[0]+=q[0];p[1]+=q[1];pts.push(p)}if c.verb=="marker"{Shape::Marker(pts)}else{Shape::Pen(pts)}},
      "label"|"text"|"card"=>Shape::Label(point()?,get_text()?),
      "step"=>Shape::Label(point()?,format!("{}",n("n")?)),
      "answer"=>if a.contains_key("x"){Shape::Label(point()?,get_text()?)}else{Shape::Caption(get_text()?)},
      _=>return Err("unsupported drawing".into())
    };
    Ok(NativeDraw::Mark(shape))
}
fn style(c:&Command)->(Option<u32>,Option<u32>){
    let a=&c.args;
    let c=a.get("color").and_then(Value::as_str).and_then(|s|match s{
      "red"=>Some(0x5C68FF),"orange"=>Some(0x2989FF),"yellow"=>Some(0x47B5FF),"green"=>Some(0x6AB632),"mint"=>Some(0xA9D44E),
      "teal"=>Some(0xAAC032),"cyan"=>Some(0xFFC328),"blue"=>Some(0xFF713A),"indigo"=>Some(0xD35558),"purple"=>Some(0xDD56B0),"pink"=>Some(0xB564EE),"brown"=>Some(0x326A9B),"gray"=>Some(0x909090),"white"=>Some(0xFFFFFF),"black"=>Some(0),
      other=>{let hex=other.strip_prefix('#')?;let rgb=u32::from_str_radix(hex.get(..6)?,16).ok()?;Some(((rgb&255)<<16)|(rgb&0xff00)|(rgb>>16))}
    });
    (c,a.get("width").and_then(Value::as_u64).map(|w|w as u32))
}
/// Overlay startup is lazy; a rendering failure must not prevent the original
/// capture or keyboard/mouse session from starting.
#[cfg(windows)]
#[derive(Default)]
pub struct LazyOverlay(std::sync::Mutex<Option<crate::ink::native::NativeOverlay>>);
#[cfg(windows)]
impl InkSurface for LazyOverlay {
    fn render_mark(&self,mark:crate::ink::Mark)->bool {
        self.0.lock().ok().is_some_and(|mut s|{
            if s.is_none(){*s=crate::ink::native::NativeOverlay::new().ok()}
            s.as_ref().is_some_and(|native|native.render_mark(mark))
        })
    }
    fn clear_marks(&self)->bool {self.0.lock().ok().is_some_and(|s|s.as_ref().is_none_or(|native|native.clear_marks()))}
}

pub struct Effects<A,S>{apps:A,overlay:InkSession<S>,frame:Option<u32>,pixels:Option<[u32;2]>,geometry:Option<(Rect,Vec<Rect>)>,active:bool,
    user_activity:Box<dyn Fn()->u64>}
impl<A:RegisteredApps,S:InkSurface> Effects<A,S>{
    pub fn new(apps:A,surface:S,user_activity:Box<dyn Fn()->u64>)->Self{
        let mut overlay=InkSession::new(surface);let active=overlay.begin(1);
        Self{apps,overlay,frame:None,pixels:None,geometry:None,active,user_activity}
    }
}
impl<A:RegisteredApps,S:InkSurface> NativeEffects for Effects<A,S>{
    fn frame(&mut self,seq:u32,plan:&CapturePlan,size:[u32;2]){
        if !self.active{return}
        let f=frame(seq,plan,size);
        let geometry=(f.physical,f.allowed.clone());
        if self.geometry.as_ref().is_some_and(|old|old!=&geometry){self.overlay.invalidate_frame(1);}
        if self.overlay.frame(f){self.frame=Some(seq);self.pixels=Some(size);self.geometry=Some(geometry)}
    }
    fn open(&mut self,name:&str,binding:Option<TargetBinding>,activate:bool)->Result<Value,String>{
        if !self.active{return Err("owner stopped".into())}
        let count=(self.user_activity)();
        let stopped=||{let now=(self.user_activity)();now==u64::MAX||now!=count};
        if stopped(){return Err("interrupted by user".into())}
        // Private app remains the exact process already bound, never a new instance.
        if let Some(b)=binding{
            let app=self.apps.resolve(name).ok_or("registered app unavailable")?;
            let windows=self.apps.windows(&app);let target=windows.iter().find(|w|w.pid==b.pid&&w.creation==b.start_time).ok_or("off_target_app")?;
            if self.apps.foreground().as_ref()==Some(target){return Ok(json!({"via":"native-app","foreground":true}))}
            if !activate{return Err("registered app already runs in background; no activation requested".into())}
            if stopped(){return Err("interrupted by user".into())}
            if !self.apps.activate(&app,target){return Err("native request refused".into())}
            // This is a foreground request; observe that exact existing window.
            let deadline=std::time::Instant::now()+std::time::Duration::from_secs(4);
            loop{
                if stopped(){return Err("native application request submitted; result unobserved".into())}
                if self.apps.foreground().as_ref()==Some(target)&&self.apps.windows(&app).contains(target){return Ok(json!({"via":"native-app","foreground":true}))}
                if std::time::Instant::now()>=deadline{return Err("native application request submitted; result unobserved".into())}
                std::thread::sleep(std::time::Duration::from_millis(80));
            }
        }
        match application::open_interruptible(&mut self.apps,name,std::time::Duration::from_secs(4),|| stopped()){
          ResultState::Active(_)|ResultState::Launched(_)=>Ok(json!({"via":"native-app","foreground":true})),
          ResultState::Submitted=>Err("native application request submitted; result unobserved".into()),
          ResultState::Unavailable=>Err("registered app unavailable".into()),ResultState::Refused=>Err("native request refused".into()),
          ResultState::Cancelled=>Err("interrupted before native request".into()),
        }
    }
    fn draw(&mut self,c:&WireCommand)->Option<Result<Value,String>>{
        let item=parsed_draw(&c.line,self.pixels)?;
        Some((||{
          if !self.active||(self.user_activity)()==u64::MAX{return Err("drawing unavailable".into())}
          let seq=c.frame_seq.or(c.seq).ok_or("no_frame_mapping")?;
          if Some(seq)!=self.frame{return Err("stale_target".into())}
          let item=item?;let (color,width)=style(&item);let ok=match native_draw(&item)?{NativeDraw::Clear=>self.overlay.clear_current(1,seq as u64),NativeDraw::Mark(s)=>self.overlay.render_styled(1,seq as u64,s,6500,color,width)};
          if ok {Ok(json!({"via":"native-ink","submitted":true}))}else{Err("native drawing not submitted".into())}
        })())
    }
    fn supports_draw(&self,c:&WireCommand)->bool{parsed_draw(&c.line,self.pixels).is_some()}
    fn frame_lost(&mut self){self.frame=None;self.pixels=None;self.geometry=None;self.overlay.invalidate_frame(1);}
    fn clear(&mut self){
        if let Some(seq)=self.frame{self.overlay.clear_current(1,seq as u64);}
    }
    fn stop(&mut self){self.active=false;self.frame=None;self.pixels=None;self.geometry=None;self.overlay.stop(1);}
}
#[cfg(test)]mod tests{
 use super::*;use crate::application::Window;use crate::ink::Mark;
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
       {"cmd_id":"same-target","line":"open fixture","mode":"background","activate":true}]}))).unwrap();
     let Some(Incoming::Text(t))=brain.recv(Duration::from_secs(2)).unwrap()else{panic!("results missing")};
     let e:Envelope=serde_json::from_str(&t).unwrap();assert_eq!(e.kind,ev::COMMAND_RESULTS);
     let results=e.data["results"].as_array().unwrap();assert_eq!(results[0]["ok"],false);assert_eq!(results[1]["ok"],true);assert_eq!(results[1]["observed"]["via"],"native-app");
   });
   struct Existing{count:Rc<Cell<u32>>,target:Window,foreground:bool}
   impl RegisteredApps for Existing{type App=();fn resolve(&self,k:&str)->Option<()>{assert_eq!(k,"fixture");Some(())}fn windows(&self,_:&())->Vec<Window>{vec![self.target.clone(),Window{handle:10,pid:99,creation:100}]}
     fn foreground(&self)->Option<Window>{self.foreground.then_some(self.target.clone())}
     fn activate(&mut self,_:&(),target:&Window)->bool{assert_eq!(target,&self.target);self.count.set(self.count.get()+1);self.foreground=true;true}
     fn launch(&mut self,_:&())->bool{panic!("never launch replacement private app")}}
   let count=Rc::new(Cell::new(0));let apps=Existing{count:count.clone(),target:Window{handle:9,pid:binding.pid,creation:binding.start_time},foreground:false};
   let mut cfg=ClientConfig::new("freefall-windows/kouwen-fixture");cfg.mode=Mode::Background;cfg.owner_token=Some(TOKEN.into());cfg.scope=CaptureScope::Private{display:1,binding,name:"fixture".into()};
   let mut client=Client::new(cfg,transport,fakes::backends(Some(binding)).0);client.start(Duration::from_secs(2)).unwrap();
   client.set_native_effects(Box::new(Effects::new(apps,Ink,Box::new(||0))));client.pump(Duration::from_secs(2)).unwrap();assert_eq!(count.get(),1);worker.join().unwrap();
 }
 #[test]fn mask_subtraction(){let p=CapturePlan{region:[0.,0.,100.,100.],keep:None,hide:vec![[20.,20.,10.,10.]],windows:None,target_pid:None,hide_password_managers:true};let f=frame(3,&p,[100,100]);assert_eq!(f.allowed.iter().map(|r|r.w*r.h).sum::<f64>(),9900.);}
}
