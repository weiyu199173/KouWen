//! Local-only C2 focus evidence; no names, text, values, generic AX tree or
//! app identity leaves this module. Only an exact visible editable focused
//! field at the immediately preceding physical click can produce evidence.
use std::{collections::{HashMap,HashSet},time::{Duration,Instant}};
use serde::{Serialize,de::DeserializeOwned};
use zbus::blocking::Connection;
use zbus::zvariant::{DynamicType,OwnedObjectPath,OwnedValue,Type};
use freefall_client_core::privacy::TargetBinding;
use freefall_client_core::backend::OwnerFocusSample;
use crate::atspi::{has_state,ObjRef,ROLE_PASSWORD_TEXT};
const A:&str="org.a11y.atspi.Accessible";
const C:&str="org.a11y.atspi.Component";
const REG:&str="org.a11y.atspi.Registry";
const ROOT:&str="/org/a11y/atspi/accessible/root";
const MAX_MS:u64=150;
const CALL_MS:u64=35;
const MAX_DEPTH:usize=12;
const MAX_ITEMS:usize=48;
pub(crate) fn rect_contains(r:[i32;4],p:[i32;2])->bool{
    r[2]>0&&r[3]>0&&(i64::from(p[0]))>=i64::from(r[0])&&(i64::from(p[1]))>=i64::from(r[1])
        &&i64::from(p[0])<i64::from(r[0])+i64::from(r[2])&&i64::from(p[1])<i64::from(r[1])+i64::from(r[3])
}
pub(crate) fn rect_inside(r:[i32;4],b:[f64;4])->bool{
    b.iter().all(|v|v.is_finite())&&r[2]>0&&r[3]>0&&f64::from(r[0])>=b[0]&&f64::from(r[1])>=b[1]
        &&f64::from(r[0])+f64::from(r[2])<=b[0]+b[2]&&f64::from(r[1])+f64::from(r[3])<=b[1]+b[3]
}
fn visible(states:&[u32])->bool{
    !has_state(states,6)&&has_state(states,25)&&has_state(states,30)
}
fn editable(role:u32,states:&[u32],interfaces:&[String])->bool{
    // Numeric AT-SPI TEXT/EDITBAR/ENTRY; password/terminal and unknown
    // roles never satisfy. Require POSITIVE editable/effective focus.
    matches!(role,61|77|79)&&visible(states)
        &&[7,8,12,24].iter().all(|b|has_state(states,*b))
        &&interfaces.iter().any(|i|i=="org.a11y.atspi.EditableText")
}
fn navigation_location(toolbar:bool,unsafe_container:bool)->bool{toolbar&&!unsafe_container}
fn submission_container(role:u32)->bool{matches!(role,2|16|19|60|82|87|92..=96)}
fn navigation(states:&[u32],attrs:&HashMap<String,String>)->bool{
    // Standard positive role/input-purpose only. An unknown generic entry,
    // name, title, app, or arbitrary ID does not establish safe Return.
    has_state(states,26)&&!has_state(states,17)&&(
        attrs.get("xml-roles").is_some_and(|s|s.split_ascii_whitespace().any(|v|v=="searchbox"))
        ||attrs.get("text-input-type").is_some_and(|s|matches!(s.as_str(),"url"|"search")))
}
// AT-SPI NULL_PATH is not an Accessible. Keep the last real hit for
// independent field verification, or walk from root if there was no child.
fn obj(v:(String,OwnedObjectPath))->Option<ObjRef>{
    let (bus,path)=v;let path=path.as_str().to_owned();
    (!bus.is_empty()&&bus.len()<=128&&!path.is_empty()&&path.len()<=1024&&path!="/org/a11y/atspi/accessible/null"&&path!="/org/a11y/atspi/null")
        .then_some(ObjRef{bus,path})
}
// Geometry-guided fallback with finite work and unique candidate. The
// callback reads only role/state/rect and same-window child identities.
enum FocusWalk{Skip,Field,Children(Vec<ObjRef>)}
fn unique_clicked_field(root:&ObjRef,mut classify:impl FnMut(&ObjRef,usize)->Option<FocusWalk>)->Option<ObjRef>{
    let mut candidate=None;
    let mut seen=HashSet::new();
    let mut stack=vec![(root.clone(),0usize)];
    let mut visited=0usize;
    while let Some((node,depth))=stack.pop(){
        if visited>=MAX_ITEMS||depth>=MAX_DEPTH||node.bus!=root.bus||!seen.insert(node.path.clone()){return None}
        visited+=1;
        match classify(&node,depth)?{
            FocusWalk::Skip=>{},
            FocusWalk::Field=>{if candidate.replace(node).is_some(){return None}},
            FocusWalk::Children(children)=>{
                if stack.len()+children.len()+visited>MAX_ITEMS{return None}
                stack.extend(children.into_iter().rev().map(|child|(child,depth+1)));
            }
        }
    }
    candidate
}
struct ProbeStage(&'static str);
impl Drop for ProbeStage {
    fn drop(&mut self){
        if std::env::var_os("KOUWEN_CORE_METRICS").is_some(){eprintln!("kw_focus stage={}",self.0)}
    }
}
pub(crate) struct FocusProbe{conn:Connection}
impl FocusProbe{
    pub(crate) fn connect()->Option<Self>{
        // Do not turn on the system-wide accessibility setting, read app
        // names, or build an accessibility tree. The user-reviewed C2
        // accepts metadata proof only where an actual bus is available.
        let session=zbus::blocking::connection::Builder::session().ok()?
            .method_timeout(Duration::from_millis(CALL_MS)).build().ok()?;
        let r=session.call_method(Some("org.a11y.Bus"),"/org/a11y/bus",Some("org.a11y.Bus"),"GetAddress",&()).ok()?;
        let address:String=r.body().deserialize().ok()?;
        let conn=zbus::blocking::connection::Builder::address(address.as_str()).ok()?
            .method_timeout(Duration::from_millis(CALL_MS)).build().ok()?;
        Some(Self{conn})
    }
    fn call<B,R>(&self,end:Instant,dest:&str,path:&str,iface:&str,method:&str,body:&B)->Option<R>
    where B:Serialize+DynamicType,R:DeserializeOwned+Type {
        if Instant::now()>=end{return None}
        let v=self.conn.call_method(Some(dest),path,Some(iface),method,body).ok()?.body().deserialize().ok()?;
        (Instant::now()<end).then_some(v)
    }
    fn item<B,R>(&self,end:Instant,o:&ObjRef,iface:&str,method:&str,body:&B)->Option<R>
    where B:Serialize+DynamicType,R:DeserializeOwned+Type{
        self.call(end,&o.bus,&o.path,iface,method,body)
    }
    fn pid(&self,end:Instant,bus:&str)->Option<u32>{
        self.call(end,"org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus","GetConnectionUnixProcessID",&(bus,))
    }
    fn children(&self,end:Instant,o:&ObjRef)->Option<Vec<ObjRef>>{
        let raw:Vec<(String,OwnedObjectPath)>=self.item(end,o,A,"GetChildren",&())?;
        if raw.len()>MAX_ITEMS{return None}
        raw.into_iter().map(obj).collect()
    }
    fn role(&self,end:Instant,o:&ObjRef)->Option<u32>{self.item(end,o,A,"GetRole",&())}
    fn states(&self,end:Instant,o:&ObjRef)->Option<Vec<u32>>{self.item(end,o,A,"GetState",&())}
    fn extents(&self,end:Instant,o:&ObjRef)->Option<[i32;4]>{
        let (x,y,w,h)=self.item::<_,(i32,i32,i32,i32)>(end,o,C,"GetExtents",&(0u32,))?;
        Some([x,y,w,h])
    }
    fn parent(&self,end:Instant,o:&ObjRef)->Option<ObjRef>{
        let p:OwnedValue=self.item(end,o,"org.freedesktop.DBus.Properties","Get",&(A,"Parent"))?;
        obj(p.try_into().ok()?)
    }
    fn at_point(&self,end:Instant,o:&ObjRef,p:[i32;2])->Option<ObjRef>{
        obj(self.item(end,o,C,"GetAccessibleAtPoint",&(p[0],p[1],0u32))?)
    }
    /// Some AT-SPI providers return only the top-level window from
    /// GetAccessibleAtPoint. Recover using a bounded geometry-guided walk
    /// under that same verified window, never names, values, text, or other
    /// windows. A unique positively focused editable candidate still has to
    /// pass the original independent ancestor and field checks.
    fn focused_at_click(&self,end:Instant,root:&ObjRef,click:[i32;2])->Option<ObjRef>{
        unique_clicked_field(root,|node,depth|{
            if Instant::now()>=end{return None}
            let states=self.states(end,node)?;
            if !visible(&states){return Some(FocusWalk::Skip)}
            if depth!=0 {
                let Some(rect)=self.extents(end,node)else{return Some(FocusWalk::Skip)};
                if !rect_contains(rect,click){return Some(FocusWalk::Skip)}
            }
            let role=self.role(end,node)?;
            if role==ROLE_PASSWORD_TEXT||role==60{return None}
            if matches!(role,61|77|79)&&has_state(&states,12){
                let interfaces:Vec<String>=self.item(end,node,A,"GetInterfaces",&())?;
                if !editable(role,&states,&interfaces){return None}
                return Some(FocusWalk::Field)
            }
            Some(FocusWalk::Children(self.children(end,node)?))
        })
    }
    /// Query only the process currently owning native keyboard focus. The
    /// exact clicked coordinate narrows traversal to one window and field.
    /// Every D-Bus call and the overall query are bounded; no full tree scan.
    pub(crate) fn field(&self,target:TargetBinding,click:[i32;2],bounds:[f64;4],window:[i32;4],frame_rect:[i32;4],salt:&str,window_token:&str)->Option<OwnerFocusSample>{
        use freefall_client_core::privacy::ProcessProbe;
        let mut stage=ProbeStage("registry");
        let end=Instant::now()+Duration::from_millis(MAX_MS);
        let raw:Vec<(String,OwnedObjectPath)>=self.call(end,REG,ROOT,A,"GetChildren",&())?;
        if raw.len()>MAX_ITEMS{return None}
        let mut app=None;
        for item in raw{
            let o=obj(item)?;
            if self.pid(end,&o.bus)?==target.pid{
                if app.is_some(){return None} app=Some(o);
            }
        }
        let app=app?;
        stage.0="window";
        let mut visible_window=None;
        for child in self.children(end,&app)?{
            if child.bus!=app.bus{return None}
            let role=self.role(end,&child)?;
            if role==ROLE_PASSWORD_TEXT{return None}
            let states=self.states(end,&child)?;
            if !visible(&states){continue}
            let Some(r)=self.extents(end,&child) else{return None};
            // Exact native client or WM frame geometry, not merely another
            // same-process window overlapping the click.
            if rect_contains(r,click)&&(r==window||r==frame_rect){
                if visible_window.is_some(){return None} visible_window=Some(child);
            }
        }
        let root=visible_window?;
        // GetAccessibleAtPoint can return the deepest child (e.g. the
        // entry's text fragment), or just the immediate child. Descend only
        // at the actual clicked coordinate, then independently verify the
        // ancestor chain and any single positive focused editable field.
        stage.0="hit";
        let mut node=root.clone();let mut seen=HashSet::new();
        for _ in 0..MAX_DEPTH{
            if node.bus!=app.bus||!seen.insert(node.path.clone()){return None}
            let Some(next)=self.at_point(end,&node,click)else{break};
            if next==node{break}
            node=next;
        }
        if node==root{
            stage.0="bounded_walk";
            node=self.focused_at_click(end,&root,click)?;
        }
        let mut candidate=None;stage.0="ancestors";let mut parent_seen=HashSet::new();let mut reached=false;let mut toolbar=false;let mut unsafe_container=false;
        for _ in 0..MAX_DEPTH{
            if node.bus!=app.bus||!parent_seen.insert(node.path.clone()){return None}
            let role=self.role(end,&node)?;
            let states=self.states(end,&node)?;
            if role==ROLE_PASSWORD_TEXT||role==60||!visible(&states){return None}
            toolbar|=role==63;unsafe_container|=submission_container(role);
            if matches!(role,61|77|79)&&has_state(&states,12){
                let ifaces:Vec<String>=self.item(end,&node,A,"GetInterfaces",&())?;
                if !editable(role,&states,&ifaces){return None}
                let rect=self.extents(end,&node)?;
                if !rect_contains(rect,click)||!rect_inside(rect,bounds)||!rect_inside(rect,window.map(f64::from)){return None}
                // A failed metadata read is not proof of a non-protected
                // field. A successful empty attribute map can establish
                // ordinary typing, never navigation.
                stage.0="attributes";
                let attrs:HashMap<String,String>=self.item(end,&node,A,"GetAttributes",&())?;
                if attrs.get("text-input-type").is_some_and(|s|s.eq_ignore_ascii_case("password"))
                    ||attrs.get("xml-roles").is_some_and(|s|s.split_ascii_whitespace().any(|v|v=="password"))
                    ||candidate.is_some(){return None}
                let nav=navigation(&states,&attrs);
                let bytes=serde_json::to_vec(&(salt,window_token,&node.bus,&node.path,role,rect)).ok()?;
                candidate=Some((freefall_client_core::owner::sha256_hex(&bytes),rect,nav));
            }
            if node==root{reached=true;break}
            node=self.parent(end,&node)?;
        }
        if !reached||crate::proc::ProcProbe.start_time(target.pid)!=Some(target.start_time)||Instant::now()>=end{return None}
        let (token,rect,navigation)=candidate?;
        stage.0="verified_metadata";
        let observed_mono_ns=crate::owner_clock::monotonic_ns()?;
        Some(OwnerFocusSample{token,rect,navigation:navigation&&navigation_location(toolbar,unsafe_container),observed_mono_ns})
    }
}
#[cfg(test)]
mod tests{
 use super::*;
 fn states(bits:&[u32])->Vec<u32>{let mut s=vec![0;2];for b in bits{s[(b/32)as usize]|=1<<(b%32)}s}
 #[test]fn positive_editable_not_password_or_generic(){
  let s=states(&[7,8,12,24,25,30,26]);let i=vec!["org.a11y.atspi.EditableText".into()];
  assert!(editable(79,&s,&i));for role in [40,60,23,69,0,999]{assert!(!editable(role,&s,&i))}
  assert!(!editable(79,&states(&[7,8,24,25,30]),&i));assert!(!editable(79,&s,&[]));
 }
 #[test]fn return_needs_positive_standard_navigation_role_not_name(){
  let s=states(&[7,8,12,24,25,30,26]);let mut a=HashMap::new();
  a.insert("name".to_string(),"Address bar".to_string());assert!(!navigation(&s,&a));
  a.insert("text-input-type".into(),"url".into());assert!(navigation(&s,&a));
  assert!(!navigation(&states(&[17,26]),&a));a.insert("text-input-type".into(),"text".into());
  assert!(!navigation(&s,&a));a.insert("xml-roles".into(),"searchbox".into());assert!(navigation(&s,&a));
  // A URL/search-typed FORM/HTML field may submit, not navigate.
  assert!(navigation_location(true,false));assert!(!navigation_location(false,false));
  for role in [2,16,19,60,82,87,92,93,94,95,96]{assert!(submission_container(role));assert!(!navigation_location(true,submission_container(role)))}
  assert!(!submission_container(63));
 }
 #[test]fn null_reference_ends_hit_test_at_last_real_node(){
  for path in ["/org/a11y/atspi/null","/org/a11y/atspi/accessible/null"]{
   assert!(obj((":1.1".into(),OwnedObjectPath::try_from(path).unwrap())).is_none());
  }
 }
 fn objref(path:&str)->ObjRef{ObjRef{bus:":1.50".into(),path:path.into()}}
 #[test]fn fallback_finds_unique_clicked_editable_under_window(){
  let root=objref("/root");let field=objref("/field");
  let result=unique_clicked_field(&root,|node,_|match node.path.as_str(){
   "/root"=>Some(FocusWalk::Children(vec![objref("/other"),objref("/pane")])),
   "/pane"=>Some(FocusWalk::Children(vec![field.clone()])),
   "/field"=>Some(FocusWalk::Field),
   _=>Some(FocusWalk::Skip),
  });
  assert_eq!(result,Some(field));
 }
 #[test]fn fallback_rejects_ambiguity_cycles_foreign_bus_and_protected_branch(){
  let root=objref("/root");
  for nodes in [vec![objref("/a"),objref("/b")],vec![root.clone()],vec![ObjRef{bus:":9.50".into(),path:"/else".into()}],vec![objref("/blocked")]]{
   let result=unique_clicked_field(&root,|node,_|if node==&root{Some(FocusWalk::Children(nodes.clone()))}else if node.path=="/blocked"{None}else{Some(FocusWalk::Field)});
   assert!(result.is_none());
  }
  assert!(unique_clicked_field(&root,|_,_|Some(FocusWalk::Children((0..MAX_ITEMS).map(|i|objref(&format!("/n{i}"))).collect()))).is_none());
 }
 #[test]fn field_and_click_must_fit_exact_display_no_overflow(){
  assert!(rect_inside([-90,2,30,10],[-100.,0.,100.,200.]));
  assert!(rect_contains([-90,2,30,10],[-61,11]));assert!(!rect_contains([-90,2,30,10],[-60,11]));
  assert!(!rect_inside([90,2,30,10],[0.,0.,100.,200.]));assert!(!rect_inside([i32::MAX,2,30,10],[0.,0.,100.,200.]));
 }
}
