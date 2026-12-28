//! KouWen first-decision extension of the existing authenticated owner wire.
//! No media, API credentials, executable or raw C command travels here.
use serde::{Deserialize,Serialize};
pub const KIND:&str="kouwen.first.v1";
const MAX_FIRST:usize=131072;

fn required_option<'de,D,T>(d:D)->Result<Option<T>,D::Error>
where D:serde::Deserializer<'de>,T:Deserialize<'de>{Option::<T>::deserialize(d)}
fn hex(s:&str,min:usize,max:usize)->bool{
    (min..=max).contains(&s.len()) && s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b))
}
fn bounded(s:&str,cap:usize)->bool{s.len()<=cap&&!s.contains('\0')}
fn reference(s:&str)->bool{!s.is_empty()&&bounded(s,512)&&!s.chars().any(|c|c.is_whitespace()||c.is_control())}
fn common(v:u8,r:&str,n:&str,h:&str)->bool{v==1&&hex(r,24,64)&&hex(n,64,64)&&hex(h,64,64)}
fn optional_ref(s:&Option<String>)->bool{s.as_ref().map_or(true,|s|reference(s))}
fn wire_size<T:Serialize>(value:&T)->bool{serde_json::to_vec(value).map_or(false,|v|v.len()<=MAX_FIRST)}

fn present<'de,D,T>(d:D)->Result<Option<T>,D::Error> where D:serde::Deserializer<'de>,T:Deserialize<'de>{T::deserialize(d).map(Some)}
fn scope_rank(s:&str)->Option<u8>{match s{"none"=>Some(0),"selected-window"=>Some(1),"selected-display"=>Some(2),_=>None}}
fn valid_route_relation(r:&str,rel:&Option<String>)->bool{
    match r{"A"=>rel.is_none(),"C"|"D"=>rel.as_deref().is_some_and(relation),_=>false}
}
#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DirectGrant{
    pub configuration:String,
    #[serde(deserialize_with="required_option")]pub dsh_configuration:Option<String>,
    pub screen:String,pub input:String,pub allowed:Vec<(String,Option<String>)>,
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub prior_c:Option<NativeCRef>,
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub target_signature:Option<String>,
}
impl DirectGrant{
    fn valid(&self,want_frame:bool)->bool{
        hex(&self.configuration,64,64)&&self.dsh_configuration.as_ref().is_none_or(|s|hex(s,64,64))
        && scope_rank(&self.screen).zip(scope_rank(&self.input)).is_some_and(|(a,b)|b<=a)
        &&self.prior_c.as_ref().is_none_or(NativeCRef::valid)
        &&self.target_signature.as_ref().is_none_or(|s|self.screen=="selected-display"&&hex(s,64,64))
        &&want_frame==(self.screen!="none")
        &&(1..=7).contains(&self.allowed.len())&&self.allowed.iter().any(|(r,rel)|r=="A"&&rel.is_none())
        &&self.allowed.iter().enumerate().all(|(i,(r,rel))|valid_route_relation(r,rel)
            &&!self.allowed[..i].contains(&(r.clone(),rel.clone()))
            &&(r!="C"||self.input!="none")&&(r!="D"||self.dsh_configuration.is_some()))
    }
}
#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DirectAccept{
    pub route:String,#[serde(deserialize_with="required_option")]pub relation:Option<String>,
    pub task_id:String,pub revision:u64,pub authority_epoch:u64,
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub retained_final:Option<String>,
    #[serde(deserialize_with="required_option")]pub frame_hash:Option<String>,
    pub configuration:String,
    #[serde(deserialize_with="required_option")]pub dsh_configuration:Option<String>,
}
impl DirectAccept{
    fn valid(&self)->bool{
        valid_route_relation(&self.route,&self.relation)&&reference(&self.task_id)
        &&self.retained_final.as_ref().is_none_or(|s|hex(s,64,64)&&self.route=="C"&&matches!(self.relation.as_deref(),Some("continue"|"revise")))
        &&self.revision>0&&self.revision<=i64::MAX as u64&&self.authority_epoch<=i64::MAX as u64
        &&self.frame_hash.as_ref().is_none_or(|s|hex(s,64,64))
        &&hex(&self.configuration,64,64)&&self.dsh_configuration.as_ref().is_none_or(|s|hex(s,64,64))
    }
}

#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(tag="op",rename_all="snake_case",deny_unknown_fields)]
pub enum FirstRequest{
    Reserve{v:u8,profile_ref:String,task_id:String,revision:u64,utterance_id:String,
        utterance_revision:u64,source_epoch:u64,authority_epoch:u64,owner_generation:u64,
        request_id:String,request_seq:u64,provider_name:String,deadline_ns:u64,source:String,
        #[serde(deserialize_with="required_option")]project_ref:Option<String>,
        #[serde(deserialize_with="required_option")]dsh_session_ref:Option<String>,
        text_hash:String,context_hash:String,context_allowed:bool,want_frame:bool,clock_ref:String,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]direct_grant:Option<DirectGrant>},
    Request{v:u8,request_id:String,nonce:String,header_hash:String,text:String,context:String},
    Accept{v:u8,request_id:String,nonce:String,header_hash:String,receipt_hash:String,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]direct_accept:Option<DirectAccept>},
    Cancel{v:u8,request_id:String,nonce:String,header_hash:String},
}
impl FirstRequest{
    pub fn valid(&self)->bool{
        let ok=match self{
            Self::Reserve{v,profile_ref,task_id,revision,utterance_id,utterance_revision,
                source_epoch,authority_epoch,owner_generation,request_id,request_seq,provider_name,
                deadline_ns,source,project_ref,dsh_session_ref,text_hash,context_hash,clock_ref,want_frame,direct_grant,..}=>{
                *v==1&&hex(request_id,24,64)&&*request_seq>0&&*request_seq<=i64::MAX as u64
                &&*revision>0&&*deadline_ns>0
                &&[*revision,*utterance_revision,*source_epoch,*authority_epoch,*owner_generation,*deadline_ns]
                    .into_iter().all(|x|x<=i64::MAX as u64)
                &&[profile_ref,task_id,utterance_id,provider_name].into_iter().all(|s|reference(s))
                &&matches!(source.as_str(),"voice"|"text")&&optional_ref(project_ref)&&optional_ref(dsh_session_ref)
                &&hex(text_hash,64,64)&&hex(context_hash,64,64)&&!clock_ref.is_empty()&&clock_ref.len()<=128
                &&clock_ref.bytes().all(|b|b.is_ascii_alphanumeric()||b"._:-".contains(&b))
                &&direct_grant.as_ref().is_none_or(|g|provider_name=="deepseek:deepseek-flash"&&g.valid(*want_frame)
                    &&g.prior_c.as_ref().is_none_or(|p| &p.profile_ref==profile_ref && &p.task_id==task_id &&
                        &p.project_ref==project_ref && p.owner_generation==*owner_generation && p.revision.checked_add(1)==Some(*revision) && &p.request_id!=request_id))
            },
            Self::Request{v,request_id,nonce,header_hash,text,context}=>
                common(*v,request_id,nonce,header_hash)&&!text.trim().is_empty()&&bounded(text,16384)&&bounded(context,4096),
            Self::Accept{v,request_id,nonce,header_hash,receipt_hash,direct_accept}=>
                common(*v,request_id,nonce,header_hash)&&hex(receipt_hash,64,64)&&direct_accept.as_ref().is_none_or(DirectAccept::valid),
            Self::Cancel{v,request_id,nonce,header_hash}=>common(*v,request_id,nonce,header_hash),
        };
        ok&&wire_size(self)
    }
}

#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCRef{
    profile_ref:String,task_id:String,#[serde(deserialize_with="required_option")]project_ref:Option<String>,
    revision:u64,owner_generation:u64,native_task_id:u64,request_id:String,phase:String,
}
impl NativeCRef{
    fn valid(&self)->bool{self.phase=="scheduled"&&[self.revision,self.owner_generation,self.native_task_id].into_iter().all(|n|n>0&&n<=i64::MAX as u64)
        &&[&self.profile_ref,&self.task_id,&self.request_id].into_iter().all(|s|reference(s))&&optional_ref(&self.project_ref)}
}
#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(tag="op",rename_all="snake_case",deny_unknown_fields)]
pub enum FirstReply{
    Reserved{v:u8,request_id:String,nonce:String,header_hash:String,
        #[serde(deserialize_with="required_option")]frame_hash:Option<String>,max_tokens:u32},
    Unavailable{v:u8,request_id:String,header_hash:String},
    Submitted{v:u8,request_id:String,nonce:String,header_hash:String,local_only:bool},
    Retired{v:u8,request_id:String,nonce:String,header_hash:String,local_only:bool},
    Deferred{v:u8,request_id:String,nonce:String,header_hash:String,local_only:bool,route:String},
    ComputerState{v:u8,request_id:String,nonce:String,header_hash:String,route:String,status:String,native_ref:NativeCRef},
    Reobserve{v:u8,request_id:String,nonce:String,header_hash:String,route:String,status:String,retained_final:String,
        #[serde(deserialize_with="required_option")]frame_hash:Option<String>},
    Provisional{v:u8,request_id:String,nonce:String,header_hash:String,
        #[serde(skip_serializing_if="Option::is_none")]route:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]delta:Option<String>},
    Receipt{v:u8,request_id:String,nonce:String,header_hash:String,status:String,model_terminal:bool,
        #[serde(skip_serializing_if="Option::is_none")]route:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]disposition:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]answer:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]goal:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]relation:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]proposal_hash:Option<String>},
    Claimed{v:u8,request_id:String,nonce:String,header_hash:String,local_only:bool,route:String,
        #[serde(deserialize_with="required_option")]dsh_session_ref:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]native_ref:Option<NativeCRef>},
}
fn route(s:&str)->bool{matches!(s,"A"|"C"|"D")}
fn relation(s:&str)->bool{matches!(s,"new"|"continue"|"revise")}
impl FirstReply{
    pub fn valid(&self)->bool{
        let ok=match self{
            Self::Reserved{v,request_id,nonce,header_hash,frame_hash,max_tokens}=>
                common(*v,request_id,nonce,header_hash)&&*max_tokens>=1&&*max_tokens<=16384
                &&frame_hash.as_ref().map_or(true,|s|hex(s,64,64)),
            Self::Unavailable{v,request_id,header_hash}=>*v==1&&hex(request_id,24,64)&&hex(header_hash,64,64),
            Self::Submitted{v,request_id,nonce,header_hash,local_only}|
            Self::Retired{v,request_id,nonce,header_hash,local_only}=>
                common(*v,request_id,nonce,header_hash)&&*local_only,
            Self::ComputerState{v,request_id,nonce,header_hash,route:r,status,native_ref}=>
                common(*v,request_id,nonce,header_hash)&&r=="C"&&native_ref.valid()&&native_ref.request_id==*request_id
                &&matches!(status.as_str(),"running"|"verified"|"unknown"|"stopped"|"handoff"),
            Self::Reobserve{v,request_id,nonce,header_hash,route:r,status,retained_final,frame_hash}=>
                common(*v,request_id,nonce,header_hash)&&r=="C"&&hex(retained_final,64,64)&&match status.as_str(){
                    "ready"=>frame_hash.as_ref().is_some_and(|s|hex(s,64,64)),"unverified"=>frame_hash.is_none(),_=>false},
            Self::Deferred{v,request_id,nonce,header_hash,local_only,route:r}=>
                common(*v,request_id,nonce,header_hash)&&*local_only&&r=="C",
            Self::Provisional{v,request_id,nonce,header_hash,route:r,delta}=>{
                common(*v,request_id,nonce,header_hash)&&match (r,delta) {
                    (Some(r),None)=>route(r),
                    (None,Some(d))=>!d.is_empty()&&bounded(d,16384),
                    _=>false,
                }
            },
            Self::Receipt{v,request_id,nonce,header_hash,status,model_terminal,route:r,disposition,answer,goal,relation:rel,proposal_hash}=>{
                if !common(*v,request_id,nonce,header_hash){false}
                else if status=="completed"&&*model_terminal {
                    match r.as_deref(){
                        Some("A")=>disposition.as_deref().is_some_and(|s|matches!(s,"ready"|"clarify"))
                          &&answer.as_ref().is_some_and(|s|!s.trim().is_empty()&&bounded(s,16384))
                          &&goal.is_none()&&rel.is_none()&&proposal_hash.is_none(),
                        Some("C")|Some("D")=>disposition.is_none()&&answer.is_none()
                          &&goal.as_ref().is_some_and(|s|!s.trim().is_empty()&&bounded(s,4096))
                          &&rel.as_ref().is_some_and(|s|relation(s))
                          &&if r.as_deref()==Some("C"){proposal_hash.as_ref().is_some_and(|s|hex(s,64,64))}
                            else{proposal_hash.is_none()},
                        _=>false,
                    }
                }else{
                    matches!(status.as_str(),"unknown"|"not_admitted"|"blocked_visual")
                    &&(!*model_terminal||status=="blocked_visual")&&r.is_none()&&disposition.is_none()
                    &&answer.is_none()&&goal.is_none()&&rel.is_none()&&proposal_hash.is_none()
                }
            },
            Self::Claimed{v,request_id,nonce,header_hash,local_only,route:r,dsh_session_ref,native_ref}=>
                common(*v,request_id,nonce,header_hash)&&*local_only&&route(r)
                &&optional_ref(dsh_session_ref)&&(r=="D"||dsh_session_ref.is_none())
                &&native_ref.as_ref().is_none_or(|v|r=="C"&&v.valid()),
        };
        ok&&wire_size(self)
    }
}

#[cfg(test)]
mod tests{
    use super::*;
    use serde_json::json;
    fn reserve()->serde_json::Value{json!({"op":"reserve","v":1,"profile_ref":"fixture","task_id":"task",
        "revision":1,"utterance_id":"u","utterance_revision":1,"source_epoch":2,"authority_epoch":3,
        "owner_generation":4,"request_id":"a".repeat(32),"request_seq":5,"provider_name":"deepseek:deepseek-flash",
        "deadline_ns":1000,"source":"voice","project_ref":null,"dsh_session_ref":null,
        "text_hash":"b".repeat(64),"context_hash":"c".repeat(64),"context_allowed":false,"want_frame":true,"clock_ref":"host"})}
    #[test]fn direct_target_signature_only_exact_selected_display(){
        let mut v=reserve();v["direct_grant"]=json!({"configuration":"e".repeat(64),"dsh_configuration":null,
            "screen":"selected-display","input":"none","allowed":[["A",null]],"target_signature":"f".repeat(64)});
        let r:FirstRequest=serde_json::from_value(v.clone()).unwrap();assert!(r.valid());assert_eq!(serde_json::to_value(r).unwrap(),v);
        let mut invalid=v.clone();invalid["direct_grant"]["target_signature"]=json!("F".repeat(64));
        assert!(!serde_json::from_value::<FirstRequest>(invalid).unwrap().valid());
        let mut invalid=v.clone();invalid["direct_grant"]["screen"]=json!("selected-window");
        assert!(!serde_json::from_value::<FirstRequest>(invalid).unwrap().valid());
        let mut invalid=v;invalid["direct_grant"]["target_signature"]=json!(null);
        assert!(serde_json::from_value::<FirstRequest>(invalid).is_err());
    }
    #[test]fn direct_grant_requires_real_shape_and_no_unauthorized_c_or_d(){
        let mut v=reserve();v["direct_grant"]=json!({"configuration":"e".repeat(64),"dsh_configuration":"f".repeat(64),
            "screen":"selected-display","input":"selected-display","allowed":[["A",null],["C","new"],["D","new"]]});
        let r:FirstRequest=serde_json::from_value(v.clone()).unwrap();assert!(r.valid());assert_eq!(serde_json::to_value(r).unwrap(),v);
        let mut invalid=v.clone();invalid["direct_grant"]["input"]=json!("none");assert!(!serde_json::from_value::<FirstRequest>(invalid).unwrap().valid());
        let mut invalid=v.clone();invalid["direct_grant"]["dsh_configuration"]=json!(null);assert!(!serde_json::from_value::<FirstRequest>(invalid).unwrap().valid());
        let mut invalid=v;invalid["direct_grant"]=json!(null);assert!(serde_json::from_value::<FirstRequest>(invalid).is_err());
        let a=json!({"v":1,"op":"accept","request_id":"a".repeat(32),"nonce":"b".repeat(64),
           "header_hash":"c".repeat(64),"receipt_hash":"d".repeat(64),
           "direct_accept":{"route":"C","relation":"new","task_id":"task","revision":1,"authority_epoch":1,
             "frame_hash":"a".repeat(64),"configuration":"b".repeat(64),"dsh_configuration":null}});
        assert!(serde_json::from_value::<FirstRequest>(a).unwrap().valid());
    }
    #[test]fn strict_request_and_sequence(){
        let v=reserve();
        let r:FirstRequest=serde_json::from_value(v.clone()).unwrap();
        assert!(r.valid());assert_eq!(serde_json::to_value(&r).unwrap(),v);
        let mut invalid=v.clone();invalid["request_seq"]=json!(0);
        assert!(!serde_json::from_value::<FirstRequest>(invalid).unwrap().valid());
        let mut missing=v.clone();missing.as_object_mut().unwrap().remove("request_seq");
        assert!(serde_json::from_value::<FirstRequest>(missing).is_err());
        let mut extra=v;extra["api_key"]=json!("fixture");
        assert!(serde_json::from_value::<FirstRequest>(extra).is_err());
    }
    #[test]fn exact_c_state_is_display_only_metadata(){
        let v=json!({"op":"computer_state","v":1,"request_id":"a".repeat(32),"nonce":"b".repeat(64),
           "header_hash":"c".repeat(64),"route":"C","status":"verified",
           "native_ref":{"profile_ref":"fixture","task_id":"task","project_ref":null,"revision":2,
              "owner_generation":4,"native_task_id":7,"request_id":"a".repeat(32),"phase":"scheduled"}});
        let good:FirstReply=serde_json::from_value(v.clone()).unwrap();assert!(good.valid());
        assert_eq!(serde_json::to_value(good).unwrap(),v);
        let mut bad=v.clone();bad["native_ref"]["request_id"]=json!("d".repeat(32));
        assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
        let mut bad=v.clone();bad["status"]=json!("done");
        assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
        let mut bad=v;bad["command_line"]=json!("synthetic");
        assert!(serde_json::from_value::<FirstReply>(bad).is_err());
    }
    #[test]fn retained_reobserve_is_not_an_input_or_completion(){
        let v=json!({"v":1,"op":"reobserve","request_id":"a".repeat(32),"nonce":"b".repeat(64),
            "header_hash":"c".repeat(64),"route":"C","retained_final":"d".repeat(64),
            "status":"ready","frame_hash":"e".repeat(64)});
        let r:FirstReply=serde_json::from_value(v.clone()).unwrap();assert!(r.valid());
        let mut no=v.clone();no["frame_hash"]=serde_json::Value::Null;
        assert!(!serde_json::from_value::<FirstReply>(no.clone()).unwrap().valid());
        no["status"]=json!("unverified");assert!(serde_json::from_value::<FirstReply>(no).unwrap().valid());
        let mut extra=v;extra["proposal"]=json!("anything");assert!(serde_json::from_value::<FirstReply>(extra).is_err());
    }
    #[test]fn deferred_is_only_a_local_c_receipt(){
        let v=json!({"v":1,"op":"deferred","request_id":"a".repeat(32),"nonce":"b".repeat(64),
            "header_hash":"c".repeat(64),"route":"C","local_only":true});
        let r:FirstReply=serde_json::from_value(v.clone()).unwrap();
        assert!(r.valid());assert_eq!(serde_json::to_value(r).unwrap(),v);
        let mut bad=v.clone();bad["route"]=json!("A");
        assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
        let mut bad=v;bad["local_only"]=json!(false);
        assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
    }
    #[test]fn no_raw_model_C_action_or_media_in_receipt(){
        let v=json!({"v":1,"op":"receipt","request_id":"a".repeat(32),"nonce":"b".repeat(64),
          "header_hash":"c".repeat(64),"status":"completed","model_terminal":true,"route":"C",
          "relation":"new","goal":"fixture","proposal_hash":"d".repeat(64)});
        let r:FirstReply=serde_json::from_value(v.clone()).unwrap();
        assert!(r.valid());assert_eq!(serde_json::to_value(r).unwrap(),v);
        let mut bad=v.clone();bad["proposal"]=json!("click 500 500");
        assert!(serde_json::from_value::<FirstReply>(bad).is_err());
        let mut bad=v;bad["model_terminal"]=json!(false);
        assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
    }
}

// Separate typed no-frame provider relay. Never parsed as a route receipt
// or native computer command. Same authenticated owner WebSocket.
pub const PROVIDER_KIND:&str="kouwen.first.provider.v1";
#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(tag="op",rename_all="snake_case",deny_unknown_fields)]
pub enum FirstProviderFromBrain{
 Request{v:u8,request_id:String,nonce:String,header_hash:String,configuration:String,max_tokens:u32,system:String,text:String},
 Withdraw{v:u8,request_id:String,nonce:String,header_hash:String},
}
impl FirstProviderFromBrain{
 pub fn valid(&self)->bool{
  let ok=match self{
   Self::Request{v,request_id,nonce,header_hash,configuration,max_tokens,system,text}=>common(*v,request_id,nonce,header_hash)&&hex(configuration,64,64)&&*max_tokens>=1&&*max_tokens<=16384&&!system.is_empty()&&bounded(system,32768)&&!text.is_empty()&&bounded(text,16384),
   Self::Withdraw{v,request_id,nonce,header_hash}=>common(*v,request_id,nonce,header_hash)
  };ok&&wire_size(self)
 }
}
#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(tag="op",rename_all="snake_case",deny_unknown_fields)]
pub enum FirstProviderToBrain{
 Delta{v:u8,request_id:String,nonce:String,header_hash:String,seq:u32,text:String},
 Terminal{v:u8,request_id:String,nonce:String,header_hash:String,seq:u32,reason:String},
 Error{v:u8,request_id:String,nonce:String,header_hash:String,seq:u32,status:String},
}
impl FirstProviderToBrain{
 pub fn valid(&self)->bool{
  let ok=match self{
   Self::Delta{v,request_id,nonce,header_hash,seq,text}=>common(*v,request_id,nonce,header_hash)&&*seq>=1&&*seq<=16385&&!text.is_empty()&&bounded(text,16384),
   Self::Terminal{v,request_id,nonce,header_hash,seq,reason}=>common(*v,request_id,nonce,header_hash)&&*seq>=1&&*seq<=16385&&reason=="stop",
   Self::Error{v,request_id,nonce,header_hash,seq,status}=>common(*v,request_id,nonce,header_hash)&&*seq>=1&&*seq<=16385&&matches!(status.as_str(),"unknown"|"not_admitted"),
  };ok&&wire_size(self)
 }
}
#[cfg(test)]
mod provider_relay_tests{
 use super::*;
 use serde_json::json;
 #[test]fn no_key_media_or_fake_terminal(){
  let raw=json!({"op":"request","v":1,"request_id":"a".repeat(24),"nonce":"b".repeat(64),
   "header_hash":"c".repeat(64),"configuration":"d".repeat(64),"max_tokens":1024,"system":"fixture","text":"fixture"});
  assert!(serde_json::from_value::<FirstProviderFromBrain>(raw.clone()).unwrap().valid());
  let mut bad=raw;bad["api_key"]=json!("fixture");
  assert!(serde_json::from_value::<FirstProviderFromBrain>(bad).is_err());
  let terminal=json!({"op":"terminal","v":1,"request_id":"a".repeat(24),"nonce":"b".repeat(64),
   "header_hash":"c".repeat(64),"seq":2,"reason":"stop"});
  assert!(serde_json::from_value::<FirstProviderToBrain>(terminal.clone()).unwrap().valid());
  let mut bad=terminal;bad["reason"]=json!("unknown");
  assert!(!serde_json::from_value::<FirstProviderToBrain>(bad).unwrap().valid());
 }
}
