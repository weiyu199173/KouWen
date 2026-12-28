//! One existing Portal capture owner: diagnostic-only pre/native ACK/post.
//! No pixels, screenshot hash, command text, permissions, or readback grant.
use std::collections::VecDeque;
use serde::Serialize;
use crate::backend::{NativeCommandClock,PortalBufferDiagnostic};
use serde_json::{Value,json};

#[derive(Clone,Debug,PartialEq,Serialize)]
pub struct PortalObservation{
 pub frame_seq:u32,pub display:u32,pub capture_epoch:u64,pub layout_revision:u64,
 pub scope_kind:&'static str,pub scope_ref:String,pub clock_ref:Option<String>,
 pub source_size:[u32;2],pub frame_size:[u32;2],
 pub buffer_seq:Option<u64>,pub buffer_observed_ns:Option<u64>,pub diagnostic:Option<PortalBufferDiagnostic>,
}
#[derive(Clone,Debug,PartialEq,Serialize)]
struct PortalAck{
 command_sha256:String,frame_seq:Option<u32>,ok:bool,clock:Option<NativeCommandClock>,
}
#[derive(Clone,Debug,Default,PartialEq,Serialize)]
struct Checks{
 same_source_epoch:bool,same_clock:bool,review_target_preconditions:bool,
 pre_header_valid:bool,post_header_valid:bool,distinct_producer_buffer:bool,
 pre_observed_before_ack:bool,post_pts_at_or_after_ack:bool,candidate_ordering_consistent:bool,
}
fn producer(a:&PortalObservation)->Option<crate::backend::PortalProducerDiagnostic>{a.diagnostic?.producer}
fn same_source(a:&PortalObservation,b:&PortalObservation)->bool{
 a.display==b.display&&a.capture_epoch==b.capture_epoch&&a.layout_revision==b.layout_revision
     &&a.scope_kind==b.scope_kind&&a.scope_ref==b.scope_ref&&a.clock_ref==b.clock_ref
     &&a.source_size==b.source_size&&a.frame_size==b.frame_size
     &&producer(a)==producer(b)
}
fn review_target(a:&PortalObservation)->bool{
 let Some(d)=a.diagnostic else{return false};
 let Some(p)=d.producer else{return false};
 a.scope_kind=="screen"&&d.memory_kind=="memfd"&&!d.format_has_modifier
     &&p.family=="gnome-shell"&&p.secure_same_uid&&p.time_namespace_match==Some(true)
     &&p.node_serial.is_some_and(|s|s>0)&&p.client_id.is_some()&&p.artifact_sha256.is_some()
}
fn header(a:&PortalObservation)->Option<(u64,u64)>{
 let h=a.diagnostic?.header?;
 let pts=u64::try_from(h.pts_ns).ok()?;
 let observed=a.buffer_observed_ns?;
 (pts>0&&pts<=observed&&h.flags==0&&h.producer_seq>0).then_some((pts,h.producer_seq))
}
fn checks(pre:Option<&PortalObservation>,ack:Option<&PortalAck>,post:Option<&PortalObservation>)->Checks{
 let mut c=Checks::default();
 c.review_target_preconditions=pre.is_some_and(review_target)&&post.is_none_or(review_target);
 c.pre_header_valid=pre.and_then(header).is_some();
 c.post_header_valid=post.and_then(header).is_some();
 let (Some(pre),Some(ack),Some(post))=(pre,ack,post)else{return c};
 c.same_source_epoch=same_source(pre,post);
 let (Some(clock),Some(pre_clock),Some(post_clock))=(&ack.clock,&pre.clock_ref,&post.clock_ref)else{return c};
 c.same_clock=clock.valid()&&&clock.clock_ref==pre_clock&&&clock.clock_ref==post_clock;
 c.pre_observed_before_ack=pre.buffer_observed_ns.is_some_and(|t|t<=clock.mono_ns);
 let unique=pre.buffer_seq.zip(post.buffer_seq).is_some_and(|(a,b)|b>a)&&post.frame_seq>pre.frame_seq;
 if let (Some((pt,ps)),Some((qt,qs)))=(header(pre),header(post)){
   c.distinct_producer_buffer=unique&&qt>pt&&qs>ps;
   c.post_pts_at_or_after_ack=qt>=clock.mono_ns
       &&post.buffer_observed_ns.is_some_and(|at|at>=clock.mono_ns);
 }
 c.candidate_ordering_consistent=ack.ok&&ack.frame_seq==Some(pre.frame_seq)&&c.same_source_epoch&&c.same_clock
    &&c.review_target_preconditions&&c.pre_header_valid&&c.post_header_valid&&c.distinct_producer_buffer
    &&c.pre_observed_before_ack&&c.post_pts_at_or_after_ack;
 c
}
fn report(reason:&'static str,pre:Option<&PortalObservation>,ack:Option<&PortalAck>,post:Option<&PortalObservation>)->Value{
 // The reviewed source contract is GNOME Mutter 48.0 monitor detached paint,
 // NOT a claim about an installed distro's compiled artifact. No artifact
 // whitelist and no retained live producer-binding proof exist in this patch.
 json!({"v":1,"status":"diagnostic-only","reason":reason,"source":"portal_cached",
        "reviewed_source_target":"gnome-mutter-48.0-monitor-memfd-no-modifier",
        "producer_binding":"initial-registry-snapshot",
        "installed_artifact_reviewed":false,"continuous_producer_binding_proved":false,
        "strict_readback_accepted":false,
        "pre":pre,"ack":ack,"post":post,"checks":checks(pre,ack,post)})
}
struct Pending{pre:PortalObservation,ack:PortalAck,last_tested:Option<(Option<u64>,Option<u64>)>}
#[derive(Default)]
pub struct PortalProbe{
 enabled:bool,frames:VecDeque<PortalObservation>,pending:Option<Pending>,ready:Option<Value>,
}
impl PortalProbe{
 pub fn enable(&mut self){self.enabled=true;}
 pub fn enabled(&self)->bool{self.enabled}
 pub fn observe(&mut self,n:PortalObservation){
    if !self.enabled{return}
    let changed=self.frames.back().is_some_and(|old|!same_source(old,&n)||n.frame_seq<=old.frame_seq);
    if changed{
        self.frames.clear();self.pending=None;
        self.ready=Some(report("source-changed",Some(&n),None,None));
    }else if self.frames.is_empty(){self.ready=Some(report("initial",Some(&n),None,None));}
    self.frames.push_back(n.clone());
    while self.frames.len()>8{self.frames.pop_front();}
    if let Some(mut p)=self.pending.take(){
       if !same_source(&p.pre,&n){
          self.ready=Some(report("source-changed",Some(&p.pre),Some(&p.ack),Some(&n)));
       }else{
          // Native sends a new JPEG seq even if the compositor's cached
          // buffer stayed the same. Deduplicate actual buffer observation,
          // never relabel that buffer as a physically new capture.
          let key=(n.buffer_seq,n.buffer_observed_ns);
          if p.last_tested!=Some(key)&&n.frame_seq>p.pre.frame_seq{
             let c=checks(Some(&p.pre),Some(&p.ack),Some(&n));
             self.ready=Some(report("post-observed",Some(&p.pre),Some(&p.ack),Some(&n)));
             p.last_tested=Some(key);
             if !c.candidate_ordering_consistent{self.pending=Some(p);}
          }else{self.pending=Some(p);}
       }
    }
 }
 /// Called only after original native execute returned, using the same stamp
 /// destined for the original computer.command.results. No extra input call.
 pub fn active(&self)->bool{!self.frames.is_empty()}
 pub fn ambiguous_ack(&mut self,id:&str){
    let hash=crate::owner::sha256_hex(id.as_bytes());
    if self.pending.as_ref().is_some_and(|p|p.ack.command_sha256==hash){
        if let Some(mut p)=self.pending.take(){
            p.ack.clock=None;
            self.ready=Some(report("ack-clock-unavailable",Some(&p.pre),Some(&p.ack),None));
        }
    }
 }
 pub fn note_ack(&mut self,id:&str,frame_seq:Option<u32>,ok:bool,clock:Option<NativeCommandClock>){
    if self.frames.is_empty(){return}
    let ack=PortalAck{command_sha256:crate::owner::sha256_hex(id.as_bytes()),frame_seq,ok,clock};
    let pre=self.frames.iter().rev().find(|f|Some(f.frame_seq)==frame_seq).cloned()
        .filter(|f|self.frames.back().is_some_and(|latest|same_source(f,latest)));
    // Only one latest exact action sample is retained; a new action does not
    // let a prior unresolved command's observation count as its effect.
    self.pending=None;
    self.ready=Some(report(if !ok{"ack-refused"}else if pre.is_none(){"ack-missing-pre"}
        else if ack.clock.is_none(){"ack-clock-unavailable"}else{"ack-pending"},pre.as_ref(),Some(&ack),None));
    if ok&&ack.clock.is_some(){if let Some(pre)=pre{
        self.pending=Some(Pending{pre,ack,last_tested:None});
    }}
 }
 pub fn retire(&mut self){
    if !self.frames.is_empty()||self.pending.is_some(){
        self.ready=Some(report("source-unavailable",None,None,None));
    }
    self.frames.clear();self.pending=None;
 }
 pub fn take(&mut self)->Option<Value>{self.ready.take()}
}
#[cfg(test)]
mod tests{
 use super::*;
 use crate::backend::{PortalHeaderDiagnostic,PortalProducerDiagnostic,PortalBufferDiagnostic};
 fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
 fn obs(f:u32,b:u64,pts:i64,at:u64)->PortalObservation{
    PortalObservation{frame_seq:f,display:1,capture_epoch:2,layout_revision:1,scope_kind:"screen",
      scope_ref:"b".repeat(64),clock_ref:Some(clock()),source_size:[1920,1080],frame_size:[960,540],
      buffer_seq:Some(b),buffer_observed_ns:Some(at),diagnostic:Some(PortalBufferDiagnostic{
        header:Some(PortalHeaderDiagnostic{pts_ns:pts,producer_seq:b,flags:0,offset:0,dts_offset:0}),
        memory_kind:"memfd",format_has_modifier:false,producer:Some(PortalProducerDiagnostic{
          node_id:4,node_serial:Some(19),client_id:Some(7),secure_same_uid:true,family:"gnome-shell",
          time_namespace_match:Some(true),artifact_sha256:Some([42;32])})})}
 }
 fn ack_clock(n:u64)->NativeCommandClock{NativeCommandClock{clock_ref:clock(),mono_ns:n}}
 #[test]fn actual_cached_buffer_is_not_effect_even_if_reencoded_as_new_jpeg(){
    let mut p=PortalProbe::default();p.enable();p.observe(obs(1,1,100,120));
    let initial=p.take().unwrap();assert_eq!(initial["reason"],"initial");
    assert_eq!(initial["pre"]["diagnostic"]["producer"]["artifact_sha256"],"2a".repeat(32));
    assert_eq!(initial["ack"],Value::Null);
    p.note_ack("opaque",Some(1),true,Some(ack_clock(150)));
    let a=p.take().unwrap();assert_eq!(a["ack"]["clock"]["mono_ns"],150);
    assert_eq!(a["ack"]["command_sha256"],crate::owner::sha256_hex(b"opaque"));
    p.observe(obs(2,1,100,120));let cached=p.take().unwrap();
    assert_eq!(cached["checks"]["candidate_ordering_consistent"],false);
    assert_eq!(cached["checks"]["distinct_producer_buffer"],false);
    p.observe(obs(3,1,100,120));assert!(p.take().is_none());
    p.observe(obs(4,2,140,160));let stale=p.take().unwrap();
    assert_eq!(stale["checks"]["post_pts_at_or_after_ack"],false);
    p.observe(obs(5,3,155,175));let later=p.take().unwrap();
    assert_eq!(later["checks"]["candidate_ordering_consistent"],true);
    assert_eq!(later["post"]["diagnostic"]["header"]["pts_ns"],155);
    assert_eq!(later["strict_readback_accepted"],false);
    assert_eq!(later["installed_artifact_reviewed"],false);
    assert_eq!(later["continuous_producer_binding_proved"],false);
    assert!(!later.to_string().contains("opaque"));
 }
 #[test]fn source_clock_artifact_and_flags_never_promote_unknown(){
    let mut p=PortalProbe::default();p.enable();let a=obs(1,1,130,140);p.observe(a.clone());p.take();
    p.note_ack("act",Some(1),true,Some(ack_clock(150)));p.take();
    let mut b=obs(2,2,170,180);b.diagnostic.as_mut().unwrap().header.as_mut().unwrap().flags=1;
    p.observe(b);assert_eq!(p.take().unwrap()["checks"]["candidate_ordering_consistent"],false);
    let mut b=obs(3,3,170,180);b.diagnostic.as_mut().unwrap().producer.as_mut().unwrap().artifact_sha256=None;
    p.observe(b);let changed=p.take().unwrap();assert_eq!(changed["reason"],"source-changed");
    assert_eq!(changed["checks"]["review_target_preconditions"],false);
    p.note_ack("next",Some(1),true,Some(ack_clock(150)));
    assert_eq!(p.take().unwrap()["reason"],"ack-missing-pre");
 }
 #[test]fn failed_or_unclocked_ack_and_retire_do_not_report_success(){
    let mut p=PortalProbe::default();p.enable();p.observe(obs(1,1,100,120));p.take();
    p.note_ack("no",Some(1),false,Some(ack_clock(150)));
    assert_eq!(p.take().unwrap()["reason"],"ack-refused");
    p.note_ack("no clock",Some(1),true,None);
    assert_eq!(p.take().unwrap()["reason"],"ack-clock-unavailable");
    p.retire();let r=p.take().unwrap();
    assert_eq!(r["reason"],"source-unavailable");assert!(r["pre"].is_null());assert!(r["post"].is_null());
 }
}
