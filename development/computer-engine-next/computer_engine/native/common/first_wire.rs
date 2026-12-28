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

// Explicit v2 on the same native event. Python original owner rechecks
// complete target/header hashes and live task permits; this is only the
// bounded typed relay, never a second authority or a route planner.
const EMPTY_HASH:&str="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";
fn version(v:u8,h:&Option<String>)->bool{match v{1=>h.is_none(),2=>h.as_ref().is_some_and(|s|hex(s,64,64)),_=>false}}
fn common_version(v:u8,r:&str,n:&str,h:&str,t:&Option<String>)->bool{
    version(v,t)&&hex(r,24,64)&&hex(n,64,64)&&hex(h,64,64)
}
fn alias(s:&str)->bool{s=="new"||((2..=3).contains(&s.len())&&s.starts_with('t')&&s.as_bytes()[1]!=b'0'&&s.as_bytes()[1..].iter().all(u8::is_ascii_digit))}
fn session_ref(s:&str)->bool{s.strip_prefix("session-").is_some_and(|val|hex(val,32,32))}
fn positive(n:u64)->bool{n>0&&n<=i64::MAX as u64}
#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct TargetManifest{
    alias:String,task_id:String,revision:u64,allowed:Vec<(String,String)>,
    #[serde(deserialize_with="required_option")]prior_revision:Option<u64>,
    #[serde(deserialize_with="required_option")]native_task_id:Option<u64>,
    #[serde(deserialize_with="required_option")]dsh_session_ref:Option<String>,
    context_hash:String,context_allowed:bool,
}
impl TargetManifest{
    fn valid(&self)->bool{
        if !alias(&self.alias)||!reference(&self.task_id)||!positive(self.revision)
            ||!hex(&self.context_hash,64,64)||(!self.context_allowed&&self.context_hash!=EMPTY_HASH)
            ||self.allowed.is_empty()||self.allowed.len()>4
            ||!self.allowed.windows(2).all(|v|v[0]<v[1])
            ||!self.allowed.iter().all(|(r,rel)|matches!(r.as_str(),"C"|"D")&&relation(rel)){return false}
        if self.alias=="new"{
            return self.revision==1&&self.prior_revision.is_none()&&self.native_task_id.is_none()&&self.dsh_session_ref.is_none()
                &&self.context_hash==EMPTY_HASH&&self.allowed.iter().all(|(_,r)|r=="new");
        }
        if !self.prior_revision.is_some_and(|p|positive(p)&&p.checked_add(1)==Some(self.revision))
            ||!self.allowed.iter().all(|(_,r)|matches!(r.as_str(),"continue"|"revise")){return false}
        if self.allowed.iter().all(|(r,_)|r=="C"){
            self.native_task_id.is_some_and(positive)&&self.dsh_session_ref.is_none()
        }else if self.allowed.iter().all(|(r,_)|r=="D"){
            self.native_task_id.is_none()&&self.dsh_session_ref.as_deref().is_some_and(session_ref)
        }else{false}
    }
}
fn valid_targets(ts:&[TargetManifest],g:&DirectGrant,task:&str,profile:&str,project:&Option<String>,generation:u64,request:&str)->bool{
    if ts.len()>8||!ts.iter().enumerate().all(|(i,t)|t.valid()&&(t.alias=="new")== (t.task_id==task)
        &&ts[..i].iter().all(|p|p.alias!=t.alias&&p.task_id!=t.task_id
            &&(t.dsh_session_ref.is_none()||p.dsh_session_ref!=t.dsh_session_ref))
        &&t.allowed.iter().all(|(r,rel)|g.allowed.contains(&(r.clone(),Some(rel.clone()))))){return false}
    if !g.allowed.iter().all(|(r,rel)|r=="A"&&rel.is_none()||rel.as_ref().is_some_and(|rel|
            ts.iter().any(|t|t.allowed.contains(&(r.clone(),rel.clone()))))){return false}
    let native:Vec<_>=ts.iter().filter(|t|t.native_task_id.is_some()).collect();
    match (native.as_slice(),g.prior_c.as_ref()){
        ([],None)=>true,
        ([t],Some(p))=>p.valid()&&p.profile_ref==profile&& &p.project_ref==project
            &&p.owner_generation==generation&&p.task_id==t.task_id&&Some(p.revision)==t.prior_revision
            &&Some(p.native_task_id)==t.native_task_id&&p.request_id!=request,
        _=>false,
    }
}
#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ExecutionReference{
    profile_ref:String,#[serde(deserialize_with="required_option")]project_ref:Option<String>,
    task_id:String,revision:u64,owner_generation:u64,request_id:String,
    #[serde(deserialize_with="required_option")]prior_revision:Option<u64>,
    #[serde(deserialize_with="required_option")]native_task_id:Option<u64>,
    #[serde(deserialize_with="required_option")]dsh_session_ref:Option<String>,
}
impl ExecutionReference{
    fn valid(&self,request:&str,route:&str,target:&str)->bool{
        if !reference(&self.profile_ref)||!reference(&self.task_id)||!optional_ref(&self.project_ref)
            ||self.request_id!=request||!positive(self.revision)||self.owner_generation>i64::MAX as u64
            ||!alias(target)||(target=="new")!=self.prior_revision.is_none(){return false}
        if self.prior_revision.is_none(){return self.revision==1&&self.native_task_id.is_none()&&self.dsh_session_ref.is_none()}
        if !self.prior_revision.is_some_and(|p|positive(p)&&p.checked_add(1)==Some(self.revision)){return false}
        if route=="C"{self.native_task_id.is_some_and(positive)&&self.dsh_session_ref.is_none()}
        else if route=="D"{self.native_task_id.is_none()&&self.dsh_session_ref.as_deref().is_some_and(session_ref)}else{false}
    }
    fn matches_c(&self,n:&NativeCRef)->bool{
        n.valid()&&n.profile_ref==self.profile_ref&&n.project_ref==self.project_ref&&n.task_id==self.task_id
        &&n.revision==self.revision&&n.owner_generation==self.owner_generation&&n.request_id==self.request_id
        &&self.native_task_id.is_none_or(|old|old==n.native_task_id)
    }
}
fn claim_target(v:u8,route:&str,request:&str,target:&Option<String>,execution:&Option<ExecutionReference>,receipt:&Option<String>)->bool{
    if v==1{return target.is_none()&&execution.is_none()&&receipt.is_none()}
    if v!=2||!receipt.as_ref().is_some_and(|h|hex(h,64,64)){return false}
    if route=="A"{target.is_none()&&execution.is_none()}
    else{target.as_ref().zip(execution.as_ref()).is_some_and(|(a,e)|e.valid(request,route,a))}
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
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]direct_grant:Option<DirectGrant>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]targets:Option<Vec<TargetManifest>>,},
    Request{v:u8,request_id:String,nonce:String,header_hash:String,text:String,context:String,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,},
    Accept{v:u8,request_id:String,nonce:String,header_hash:String,receipt_hash:String,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]direct_accept:Option<DirectAccept>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_alias:Option<String>,},
    Cancel{v:u8,request_id:String,nonce:String,header_hash:String,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,},
}
impl FirstRequest{
    pub fn valid(&self)->bool{
        let ok=match self{
            Self::Reserve{v,profile_ref,task_id,revision,utterance_id,utterance_revision,
                source_epoch,authority_epoch,owner_generation,request_id,request_seq,provider_name,
                deadline_ns,source,project_ref,dsh_session_ref,text_hash,context_hash,clock_ref,want_frame,direct_grant,context_allowed,target_set_hash,targets}=>{
                version(*v,target_set_hash)&&hex(request_id,24,64)&&*request_seq>0&&*request_seq<=i64::MAX as u64
                &&*revision>0&&*deadline_ns>0
                &&[*revision,*utterance_revision,*source_epoch,*authority_epoch,*owner_generation,*deadline_ns]
                    .into_iter().all(|x|x<=i64::MAX as u64)
                &&[profile_ref,task_id,utterance_id,provider_name].into_iter().all(|s|reference(s))
                &&matches!(source.as_str(),"voice"|"text")&&optional_ref(project_ref)&&optional_ref(dsh_session_ref)
                &&hex(text_hash,64,64)&&hex(context_hash,64,64)&&!clock_ref.is_empty()&&clock_ref.len()<=128
                &&clock_ref.bytes().all(|b|b.is_ascii_alphanumeric()||b"._:-".contains(&b))
                &&match *v{
                    1=>targets.is_none()&&direct_grant.as_ref().is_none_or(|g|provider_name=="deepseek:deepseek-flash"&&g.valid(*want_frame)
                       &&g.prior_c.as_ref().is_none_or(|p| &p.profile_ref==profile_ref && &p.task_id==task_id &&
                        &p.project_ref==project_ref && p.owner_generation==*owner_generation && p.revision.checked_add(1)==Some(*revision) && &p.request_id!=request_id)),
                    2=>*revision==1&&dsh_session_ref.is_none()&&*context_allowed&&provider_name=="deepseek:deepseek-flash"
                        &&targets.as_ref().zip(direct_grant.as_ref()).is_some_and(|(ts,g)|g.valid(*want_frame)
                          &&valid_targets(ts,g,task_id,profile_ref,project_ref,*owner_generation,request_id)),
                    _=>false,
                }
            },
            Self::Request{v,request_id,nonce,header_hash,text,context,target_set_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&!text.trim().is_empty()&&bounded(text,16384)&&bounded(context,4096),
            Self::Accept{v,request_id,nonce,header_hash,receipt_hash,direct_accept,target_set_hash,target_alias}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&hex(receipt_hash,64,64)
                &&match *v{1=>target_alias.is_none()&&direct_accept.as_ref().is_none_or(DirectAccept::valid),
                    2=>direct_accept.as_ref().is_some_and(|a|a.valid()
                        &&a.retained_final.as_ref().is_none_or(|_|a.route=="C"&&matches!(a.relation.as_deref(),Some("continue"|"revise"))
                            &&target_alias.as_deref().is_some_and(|a|a!="new"))
                        &&if a.route=="A"{target_alias.is_none()}else{target_alias.as_deref().is_some_and(alias)}),_=>false},
            Self::Cancel{v,request_id,nonce,header_hash,target_set_hash}=>common_version(*v,request_id,nonce,header_hash,target_set_hash),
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
        #[serde(deserialize_with="required_option")]frame_hash:Option<String>,max_tokens:u32,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,},
    Unavailable{v:u8,request_id:String,header_hash:String,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,},
    Submitted{v:u8,request_id:String,nonce:String,header_hash:String,local_only:bool,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,},
    Retired{v:u8,request_id:String,nonce:String,header_hash:String,local_only:bool,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,},
    Deferred{v:u8,request_id:String,nonce:String,header_hash:String,local_only:bool,route:String,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_alias:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]execution_ref:Option<ExecutionReference>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]receipt_hash:Option<String>,},
    ComputerState{v:u8,request_id:String,nonce:String,header_hash:String,route:String,status:String,native_ref:NativeCRef,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_alias:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]execution_ref:Option<ExecutionReference>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]receipt_hash:Option<String>},
    Reobserve{v:u8,request_id:String,nonce:String,header_hash:String,route:String,status:String,retained_final:String,
        #[serde(deserialize_with="required_option")]frame_hash:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_alias:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]execution_ref:Option<ExecutionReference>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]receipt_hash:Option<String>},
    Provisional{v:u8,request_id:String,nonce:String,header_hash:String,
        #[serde(skip_serializing_if="Option::is_none")]route:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]delta:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,},
    Receipt{v:u8,request_id:String,nonce:String,header_hash:String,status:String,model_terminal:bool,
        #[serde(skip_serializing_if="Option::is_none")]route:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]disposition:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]answer:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]goal:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]relation:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]proposal_hash:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_alias:Option<String>,},
    Claimed{v:u8,request_id:String,nonce:String,header_hash:String,local_only:bool,route:String,
        #[serde(deserialize_with="required_option")]dsh_session_ref:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]native_ref:Option<NativeCRef>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_alias:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]execution_ref:Option<ExecutionReference>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]receipt_hash:Option<String>,},
}
fn route(s:&str)->bool{matches!(s,"A"|"C"|"D")}
fn relation(s:&str)->bool{matches!(s,"new"|"continue"|"revise")}
impl FirstReply{
    pub fn valid(&self)->bool{
        let ok=match self{
            Self::Reserved{v,request_id,nonce,header_hash,frame_hash,max_tokens,target_set_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&*max_tokens>=1&&*max_tokens<=16384
                &&frame_hash.as_ref().map_or(true,|s|hex(s,64,64)),
            Self::Unavailable{v,request_id,header_hash,target_set_hash}=>version(*v,target_set_hash)&&hex(request_id,24,64)&&hex(header_hash,64,64),
            Self::Submitted{v,request_id,nonce,header_hash,local_only,target_set_hash}|
            Self::Retired{v,request_id,nonce,header_hash,local_only,target_set_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&*local_only,
            Self::ComputerState{v,request_id,nonce,header_hash,route:r,status,native_ref,target_set_hash,target_alias,execution_ref,receipt_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&r=="C"&&native_ref.valid()&&native_ref.request_id==*request_id
                &&matches!(status.as_str(),"running"|"verified"|"unknown"|"stopped"|"handoff")
                &&claim_target(*v,r,request_id,target_alias,execution_ref,receipt_hash)
                &&(*v==1||execution_ref.as_ref().is_some_and(|e|e.matches_c(native_ref))),
            Self::Reobserve{v,request_id,nonce,header_hash,route:r,status,retained_final,frame_hash,target_set_hash,target_alias,execution_ref,receipt_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&r=="C"&&hex(retained_final,64,64)
                &&claim_target(*v,r,request_id,target_alias,execution_ref,receipt_hash)
                &&(*v==1||execution_ref.as_ref().is_some_and(|e|e.prior_revision.is_some()))
                &&match status.as_str(){
                    "ready"=>frame_hash.as_ref().is_some_and(|s|hex(s,64,64)),"unverified"=>frame_hash.is_none(),_=>false},
            Self::Deferred{v,request_id,nonce,header_hash,local_only,route:r,target_set_hash,target_alias,execution_ref,receipt_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&*local_only&&r=="C"
                &&claim_target(*v,r,request_id,target_alias,execution_ref,receipt_hash)
                &&(*v==1||execution_ref.as_ref().is_some_and(|e|e.prior_revision.is_some())),
            Self::Provisional{v,request_id,nonce,header_hash,route:r,delta,target_set_hash}=>{
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&match (r,delta) {
                    (Some(r),None)=>route(r),
                    (None,Some(d))=>!d.is_empty()&&bounded(d,16384),
                    _=>false,
                }
            },
            Self::Receipt{v,request_id,nonce,header_hash,status,model_terminal,route:r,disposition,answer,goal,relation:rel,proposal_hash,target_set_hash,target_alias}=>{
                if !common_version(*v,request_id,nonce,header_hash,target_set_hash)
                    ||*v==1&&target_alias.is_some(){false}
                else if status=="completed"&&*model_terminal {
                    match r.as_deref(){
                        Some("A")=>disposition.as_deref().is_some_and(|s|matches!(s,"ready"|"clarify"))
                          &&answer.as_ref().is_some_and(|s|!s.trim().is_empty()&&bounded(s,16384))
                          &&goal.is_none()&&rel.is_none()&&proposal_hash.is_none()&&target_alias.is_none(),
                        Some("C")|Some("D")=>disposition.is_none()&&answer.is_none()
                          &&goal.as_ref().is_some_and(|s|!s.trim().is_empty()&&bounded(s,4096))
                          &&rel.as_ref().is_some_and(|s|relation(s))
                          &&(*v==1||target_alias.as_deref().is_some_and(alias))
                          &&if r.as_deref()==Some("C"){proposal_hash.as_ref().is_some_and(|s|hex(s,64,64))}
                            else{proposal_hash.is_none()},
                        _=>false,
                    }
                }else{
                    matches!(status.as_str(),"unknown"|"not_admitted"|"blocked_visual")
                    &&(!*model_terminal||status=="blocked_visual")&&r.is_none()&&disposition.is_none()
                    &&answer.is_none()&&goal.is_none()&&rel.is_none()&&proposal_hash.is_none()&&target_alias.is_none()
                }
            },
            Self::Claimed{v,request_id,nonce,header_hash,local_only,route:r,dsh_session_ref,native_ref,target_set_hash,target_alias,execution_ref,receipt_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&*local_only&&route(r)
                &&optional_ref(dsh_session_ref)&&(r=="D"||dsh_session_ref.is_none())
                &&native_ref.as_ref().is_none_or(|v|r=="C"&&v.valid())
                &&claim_target(*v,r,request_id,target_alias,execution_ref,receipt_hash)
                &&(*v==1||match r.as_str(){
                    "A"=>native_ref.is_none()&&dsh_session_ref.is_none(),
                    "D"=>native_ref.is_none()&&execution_ref.as_ref().is_some_and(|e|&e.dsh_session_ref==dsh_session_ref),
                    "C"=>native_ref.as_ref().zip(execution_ref.as_ref()).is_some_and(|(n,e)|e.matches_c(n)),
                    _=>false,
                }),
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
    fn v2_reserve()->serde_json::Value{
        let mut v=reserve();v["v"]=json!(2);v["context_allowed"]=json!(true);
        v["target_set_hash"]=json!("d".repeat(64));
        v["targets"]=json!([{"alias":"new","task_id":"task","revision":1,
            "allowed":[["C","new"],["D","new"]],"prior_revision":null,"native_task_id":null,
            "dsh_session_ref":null,"context_hash":EMPTY_HASH,"context_allowed":false},
            {"alias":"t1","task_id":"old-dsh","revision":5,"allowed":[["D","continue"],["D","revise"]],
              "prior_revision":4,"native_task_id":null,"dsh_session_ref":format!("session-{}","1".repeat(32)),
              "context_hash":"e".repeat(64),"context_allowed":true}]);
        v["direct_grant"]=json!({"configuration":"e".repeat(64),"dsh_configuration":"f".repeat(64),
            "screen":"selected-display","input":"selected-display","allowed":[["A",null],["C","new"],["D","continue"],["D","new"],["D","revise"]]});
        v
    }
    #[test]fn v2_computer_state_must_retain_exact_selected_claim_fields(){
        let v=json!({"v":2,"op":"computer_state","request_id":"a".repeat(32),"nonce":"b".repeat(64),
            "header_hash":"c".repeat(64),"target_set_hash":"d".repeat(64),"receipt_hash":"e".repeat(64),
            "route":"C","status":"verified","target_alias":"new",
            "execution_ref":{"profile_ref":"fixture","project_ref":null,"task_id":"task","revision":1,
              "owner_generation":4,"request_id":"a".repeat(32),"prior_revision":null,"native_task_id":null,
              "dsh_session_ref":null},
            "native_ref":{"profile_ref":"fixture","project_ref":null,"task_id":"task","revision":1,
              "owner_generation":4,"native_task_id":5,"request_id":"a".repeat(32),"phase":"scheduled"}});
        let r:FirstReply=serde_json::from_value(v.clone()).unwrap();assert!(r.valid());assert_eq!(serde_json::to_value(r).unwrap(),v);
        for field in ["target_set_hash","target_alias","execution_ref","receipt_hash"]{
            let mut bad=v.clone();bad.as_object_mut().unwrap().remove(field);
            assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
        }
        let mut bad=v;bad["native_ref"]["task_id"]=json!("other");
        assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
    }
    #[test]fn v2_exact_targets_no_v1_downgrade_or_unbound_relation(){
        let v=v2_reserve();let r:FirstRequest=serde_json::from_value(v.clone()).unwrap();
        assert!(r.valid());assert_eq!(serde_json::to_value(r).unwrap(),v);
        let mut bad=v.clone();bad["v"]=json!(1);assert!(!serde_json::from_value::<FirstRequest>(bad).unwrap().valid());
        let mut bad=v.clone();bad["targets"][1]["revision"]=json!(7);assert!(!serde_json::from_value::<FirstRequest>(bad).unwrap().valid());
        let mut bad=v.clone();bad["targets"][1]["alias"]=json!("new");assert!(!serde_json::from_value::<FirstRequest>(bad).unwrap().valid());
        let mut bad=v.clone();bad["direct_grant"]["allowed"]=json!([["A",null],["C","new"],["D","new"]]);
        assert!(!serde_json::from_value::<FirstRequest>(bad).unwrap().valid());
        let mut bad=v;bad["target_set_hash"]=json!(null);assert!(serde_json::from_value::<FirstRequest>(bad).is_err());
    }
    #[test]fn v2_claim_binds_receipt_and_separate_execution_no_raw_action(){
        let mut v=json!({"v":2,"op":"claimed","request_id":"a".repeat(32),"nonce":"b".repeat(64),
            "header_hash":"c".repeat(64),"target_set_hash":"d".repeat(64),"receipt_hash":"e".repeat(64),
            "local_only":true,"route":"D","target_alias":"t1","dsh_session_ref":format!("session-{}","1".repeat(32)),
            "execution_ref":{"profile_ref":"fixture","project_ref":null,"task_id":"old-dsh","revision":5,
              "owner_generation":4,"request_id":"a".repeat(32),"prior_revision":4,"native_task_id":null,
              "dsh_session_ref":format!("session-{}","1".repeat(32))}});
        let r:FirstReply=serde_json::from_value(v.clone()).unwrap();assert!(r.valid());assert_eq!(serde_json::to_value(r).unwrap(),v);
        let mut bad=v.clone();bad["execution_ref"]["request_id"]=json!("b".repeat(32));assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
        let mut bad=v.clone();bad["dsh_session_ref"]=json!(null);assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
        let mut bad=v.clone();bad["v"]=json!(1);assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
        let mut bad=v.clone();bad["target_alias"]=json!("new");assert!(!serde_json::from_value::<FirstReply>(bad).unwrap().valid());
        v.as_object_mut().unwrap().remove("receipt_hash");assert!(!serde_json::from_value::<FirstReply>(v).unwrap().valid());
    }
    #[test]fn v2_receipt_requires_alias_and_bound_retention(){
        let mut v=json!({"v":2,"op":"receipt","request_id":"a".repeat(32),"nonce":"b".repeat(64),
          "header_hash":"c".repeat(64),"target_set_hash":"d".repeat(64),"status":"completed","model_terminal":true,
          "route":"D","target_alias":"t1","relation":"continue","goal":"fixture"});
        assert!(serde_json::from_value::<FirstReply>(v.clone()).unwrap().valid());
        v.as_object_mut().unwrap().remove("target_alias");assert!(!serde_json::from_value::<FirstReply>(v).unwrap().valid());
        let mut a=json!({"v":2,"op":"accept","request_id":"a".repeat(32),"nonce":"b".repeat(64),
            "header_hash":"c".repeat(64),"target_set_hash":"d".repeat(64),"receipt_hash":"e".repeat(64),
            "target_alias":"t1","direct_accept":{"route":"C","relation":"continue","task_id":"old-c",
            "revision":2,"authority_epoch":1,"frame_hash":"a".repeat(64),"configuration":"b".repeat(64),"dsh_configuration":null}});
        assert!(serde_json::from_value::<FirstRequest>(a.clone()).unwrap().valid());
        a["direct_accept"]["retained_final"]=json!("f".repeat(64));
        assert!(serde_json::from_value::<FirstRequest>(a.clone()).unwrap().valid());
        let mut bad=a.clone();bad["target_alias"]=json!("new");
        assert!(!serde_json::from_value::<FirstRequest>(bad).unwrap().valid());
        a["direct_accept"]["retained_final"]=json!("not-a-token");
        assert!(!serde_json::from_value::<FirstRequest>(a).unwrap().valid());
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
