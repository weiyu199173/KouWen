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
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub c3_new_goal:Option<bool>,
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub c3_reobserve_new:Option<String>,
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub c3_resume_suspended:Option<String>,
    // Current mic activation generation is checked against the actual
    // Host voice session by the original owner. Rust only relays a strictly
    // typed positive v2 voice value, never an authorization or a task id.
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub c3_voice_generation:Option<u64>,
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub c3_intent_plan:Option<String>,
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub c3_intent_generation:Option<u64>,
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub c3_previous_context:Option<String>,
}
impl DirectGrant{
    fn valid(&self,want_frame:bool)->bool{
        hex(&self.configuration,64,64)&&self.dsh_configuration.as_ref().is_none_or(|s|hex(s,64,64))
        && scope_rank(&self.screen).zip(scope_rank(&self.input)).is_some_and(|(a,b)|b<=a)
        &&self.prior_c.as_ref().is_none_or(NativeCRef::valid)
        &&self.c3_new_goal.is_none_or(|flag|flag&&self.c3_reobserve_new.is_none()&&self.c3_resume_suspended.is_none()&&self.prior_c.is_some()
            &&self.screen=="selected-display"&&self.input=="selected-display"
            &&["new","continue","revise"].iter().all(|rel|self.allowed.iter().any(|(r,e)|r=="C"&&e.as_deref()==Some(*rel)))
            &&!self.allowed.iter().any(|(r,_)|r=="D"))
        &&self.c3_reobserve_new.as_ref().is_none_or(|h|hex(h,64,64)&&self.prior_c.is_some()
            &&self.c3_resume_suspended.is_none()&&self.screen=="selected-display"&&self.input=="selected-display"&&self.allowed.len()==2
            &&self.allowed.iter().any(|(r,rel)|r=="C"&&rel.as_deref()==Some("new")))
        // Opaque parked goal token: no new authority, only the exact old
        // reviewed C target. Actual stack/source/scope verified by owner.
        &&self.c3_resume_suspended.as_ref().is_none_or(|h|hex(h,64,64)&&self.prior_c.is_some()
            &&self.c3_new_goal.is_none()&&self.c3_reobserve_new.is_none()
            &&self.target_signature.is_some()&&self.dsh_configuration.is_none()
            &&self.screen=="selected-display"&&self.input=="selected-display"&&self.allowed.len()==2
            &&self.allowed.iter().any(|(r,rel)|r=="C"&&rel.as_deref()==Some("continue")))
        &&self.c3_voice_generation.is_none_or(|n|positive(n)&&self.target_signature.is_some()
            &&self.dsh_configuration.is_none()&&self.screen=="selected-display"&&self.input=="selected-display")
        &&self.c3_intent_plan.as_ref().is_none_or(|rel|relation(rel)&&self.target_signature.is_some()
            &&self.c3_reobserve_new.is_none()&&self.c3_resume_suspended.is_none()
            &&self.screen=="selected-display"&&self.input=="selected-display"&&self.dsh_configuration.is_none()
            &&self.allowed.iter().any(|(r,e)|r=="C"&&e.as_deref()==Some(rel.as_str()))
            &&!self.allowed.iter().any(|(r,_)|r=="D"))
        &&self.c3_intent_generation.is_none_or(|n|positive(n)&&self.target_signature.is_some()
            &&self.dsh_configuration.is_none()&&self.screen=="selected-display"&&self.input=="selected-display")
        &&self.c3_previous_context.as_ref().is_none_or(|s|self.c3_intent_generation.is_some()&&!s.is_empty()&&bounded(s,4096))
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
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub transition:Option<String>,
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]pub retained_goal_deadline_ns:Option<u64>,
    #[serde(deserialize_with="required_option")]pub frame_hash:Option<String>,
    pub configuration:String,
    #[serde(deserialize_with="required_option")]pub dsh_configuration:Option<String>,
}
impl DirectAccept{
    fn valid(&self,v:u8)->bool{
        valid_route_relation(&self.route,&self.relation)&&reference(&self.task_id)
        &&match (&self.transition,&self.retained_final,self.retained_goal_deadline_ns){
            (None,None,None)=>true,
            (None,Some(f),None)=>hex(f,64,64)&&self.route=="C"&&matches!(self.relation.as_deref(),Some("continue"|"revise")),
            (Some(t),Some(f),Some(d))=>v==2&&transition(t)&&hex(f,64,64)&&positive(d)
                &&self.route=="C"&&self.relation.as_deref()==Some("new"),
            _=>false,
        }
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
    if g.c3_reobserve_new.is_some(){
        return native.is_empty()&&ts.len()==1&&ts[0].alias=="new"
            &&g.prior_c.as_ref().is_some_and(|p|p.valid()&&p.profile_ref==profile
                && &p.project_ref==project&&p.owner_generation==generation&&p.task_id!=task&&p.request_id!=request);
    }
    if g.c3_new_goal.is_some()&&!(ts.len()==2&&ts.iter().any(|t|t.alias=="new")&&ts.iter().any(|t|t.alias=="t1")){return false}
    if g.c3_resume_suspended.is_some()&&!(ts.len()==1&&ts[0].alias=="t1"&&ts[0].task_id!=task
        &&ts[0].allowed.len()==1&&ts[0].allowed[0].0=="C"&&ts[0].allowed[0].1=="continue"
        &&native.len()==1){return false}
    // Same existing exact old TaskID/nativeTaskID/prior revision + owner
    // generation/project/profile/request distinction; never a fresh task.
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
    // C3 logical goal pause is not an app Stop, cancellation or authority.
    Pause{v:u8,request_id:String,nonce:String,header_hash:String,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,},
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
                       &&g.c3_new_goal.is_none()&&g.c3_reobserve_new.is_none()&&g.c3_resume_suspended.is_none()&&g.c3_voice_generation.is_none()&&g.c3_intent_plan.is_none()&&g.c3_intent_generation.is_none()&&g.c3_previous_context.is_none()&&g.prior_c.as_ref().is_none_or(|p| &p.profile_ref==profile_ref && &p.task_id==task_id &&
                        &p.project_ref==project_ref && p.owner_generation==*owner_generation && p.revision.checked_add(1)==Some(*revision) && &p.request_id!=request_id)),
                    2=>*revision==1&&dsh_session_ref.is_none()&&*context_allowed&&provider_name=="deepseek:deepseek-flash"
                        &&targets.as_ref().zip(direct_grant.as_ref()).is_some_and(|(ts,g)|g.valid(*want_frame)
                          &&((g.c3_resume_suspended.is_none()&&g.c3_voice_generation.is_none())||source=="voice")
                          &&valid_targets(ts,g,task_id,profile_ref,project_ref,*owner_generation,request_id)),
                    _=>false,
                }
            },
            Self::Request{v,request_id,nonce,header_hash,text,context,target_set_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&!text.trim().is_empty()&&bounded(text,16384)&&bounded(context,4096),
            Self::Accept{v,request_id,nonce,header_hash,receipt_hash,direct_accept,target_set_hash,target_alias}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&hex(receipt_hash,64,64)
                &&match *v{1=>target_alias.is_none()&&direct_accept.as_ref().is_none_or(|a|a.valid(1)),
                    2=>direct_accept.as_ref().is_some_and(|a|a.valid(2)
                        &&(if a.transition.is_some(){target_alias.as_deref()==Some("new")}
                          else{a.retained_final.as_ref().is_none_or(|_|a.route=="C"&&matches!(a.relation.as_deref(),Some("continue"|"revise"))
                            &&target_alias.as_deref().is_some_and(|a|a!="new"))})
                        &&if a.route=="A"{target_alias.is_none()}else{target_alias.as_deref().is_some_and(alias)}),_=>false},
            Self::Cancel{v,request_id,nonce,header_hash,target_set_hash}=>common_version(*v,request_id,nonce,header_hash,target_set_hash),
            Self::Pause{v,request_id,nonce,header_hash,target_set_hash}=>*v==2&&common_version(*v,request_id,nonce,header_hash,target_set_hash),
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
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]transition:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]retained_goal_deadline_ns:Option<u64>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_alias:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]execution_ref:Option<ExecutionReference>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]receipt_hash:Option<String>,},
    ComputerState{v:u8,request_id:String,nonce:String,header_hash:String,route:String,status:String,native_ref:NativeCRef,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]goal_feedback:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_alias:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]execution_ref:Option<ExecutionReference>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]receipt_hash:Option<String>},
    Reobserve{v:u8,request_id:String,nonce:String,header_hash:String,route:String,status:String,retained_final:String,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]transition:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]retained_goal_deadline_ns:Option<u64>,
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
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]transition:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]route:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]disposition:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]answer:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]overlay_count:Option<u8>,
        #[serde(skip_serializing_if="Option::is_none")]goal:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]relation:Option<String>,
        #[serde(skip_serializing_if="Option::is_none")]proposal_hash:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_alias:Option<String>,},
    Claimed{v:u8,request_id:String,nonce:String,header_hash:String,local_only:bool,route:String,
        #[serde(deserialize_with="required_option")]dsh_session_ref:Option<String>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]overlay_presented:Option<bool>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]native_ref:Option<NativeCRef>,
        #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_set_hash:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]target_alias:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]execution_ref:Option<ExecutionReference>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present")]receipt_hash:Option<String>,},
}
fn transition(s:&str)->bool{matches!(s,"replace"|"queue"|"suspend")}
/// C3 v2 retained new target differs from the old continuation token.
fn deferred_retention(v:u8,t:&Option<String>,d:&Option<u64>,target:&Option<String>,execution:&Option<ExecutionReference>)->bool{
    if v==1{return t.is_none()&&d.is_none()}
    if v!=2{return false}
    match (t,d){
        (None,None)=>execution.as_ref().is_some_and(|e|e.prior_revision.is_some()),
        (Some(t),Some(d))=>transition(t)&&positive(*d)&&target.as_deref()==Some("new")
            &&execution.as_ref().is_some_and(|e|e.prior_revision.is_none()),
        _=>false,
    }
}
/// Mirrors Python unicodedata.category(c)[0]=="C" (UCD 15.0.0).
/// Generated from the stdlib UCD, no extra runtime dependency. Rejects format,
/// private-use, unassigned and controls, not only ASCII/Rust is_control.
const NON_TEXT_C:&[(u32,u32)]=&[
    (0x0,0x1F),(0x7F,0x9F),(0xAD,0xAD),(0x378,0x379),(0x380,0x383),
    (0x38B,0x38B),(0x38D,0x38D),(0x3A2,0x3A2),(0x530,0x530),(0x557,0x558),
    (0x58B,0x58C),(0x590,0x590),(0x5C8,0x5CF),(0x5EB,0x5EE),(0x5F5,0x605),
    (0x61C,0x61C),(0x6DD,0x6DD),(0x70E,0x70F),(0x74B,0x74C),(0x7B2,0x7BF),
    (0x7FB,0x7FC),(0x82E,0x82F),(0x83F,0x83F),(0x85C,0x85D),(0x85F,0x85F),
    (0x86B,0x86F),(0x88F,0x897),(0x8E2,0x8E2),(0x984,0x984),(0x98D,0x98E),
    (0x991,0x992),(0x9A9,0x9A9),(0x9B1,0x9B1),(0x9B3,0x9B5),(0x9BA,0x9BB),
    (0x9C5,0x9C6),(0x9C9,0x9CA),(0x9CF,0x9D6),(0x9D8,0x9DB),(0x9DE,0x9DE),
    (0x9E4,0x9E5),(0x9FF,0xA00),(0xA04,0xA04),(0xA0B,0xA0E),(0xA11,0xA12),
    (0xA29,0xA29),(0xA31,0xA31),(0xA34,0xA34),(0xA37,0xA37),(0xA3A,0xA3B),
    (0xA3D,0xA3D),(0xA43,0xA46),(0xA49,0xA4A),(0xA4E,0xA50),(0xA52,0xA58),
    (0xA5D,0xA5D),(0xA5F,0xA65),(0xA77,0xA80),(0xA84,0xA84),(0xA8E,0xA8E),
    (0xA92,0xA92),(0xAA9,0xAA9),(0xAB1,0xAB1),(0xAB4,0xAB4),(0xABA,0xABB),
    (0xAC6,0xAC6),(0xACA,0xACA),(0xACE,0xACF),(0xAD1,0xADF),(0xAE4,0xAE5),
    (0xAF2,0xAF8),(0xB00,0xB00),(0xB04,0xB04),(0xB0D,0xB0E),(0xB11,0xB12),
    (0xB29,0xB29),(0xB31,0xB31),(0xB34,0xB34),(0xB3A,0xB3B),(0xB45,0xB46),
    (0xB49,0xB4A),(0xB4E,0xB54),(0xB58,0xB5B),(0xB5E,0xB5E),(0xB64,0xB65),
    (0xB78,0xB81),(0xB84,0xB84),(0xB8B,0xB8D),(0xB91,0xB91),(0xB96,0xB98),
    (0xB9B,0xB9B),(0xB9D,0xB9D),(0xBA0,0xBA2),(0xBA5,0xBA7),(0xBAB,0xBAD),
    (0xBBA,0xBBD),(0xBC3,0xBC5),(0xBC9,0xBC9),(0xBCE,0xBCF),(0xBD1,0xBD6),
    (0xBD8,0xBE5),(0xBFB,0xBFF),(0xC0D,0xC0D),(0xC11,0xC11),(0xC29,0xC29),
    (0xC3A,0xC3B),(0xC45,0xC45),(0xC49,0xC49),(0xC4E,0xC54),(0xC57,0xC57),
    (0xC5B,0xC5C),(0xC5E,0xC5F),(0xC64,0xC65),(0xC70,0xC76),(0xC8D,0xC8D),
    (0xC91,0xC91),(0xCA9,0xCA9),(0xCB4,0xCB4),(0xCBA,0xCBB),(0xCC5,0xCC5),
    (0xCC9,0xCC9),(0xCCE,0xCD4),(0xCD7,0xCDC),(0xCDF,0xCDF),(0xCE4,0xCE5),
    (0xCF0,0xCF0),(0xCF4,0xCFF),(0xD0D,0xD0D),(0xD11,0xD11),(0xD45,0xD45),
    (0xD49,0xD49),(0xD50,0xD53),(0xD64,0xD65),(0xD80,0xD80),(0xD84,0xD84),
    (0xD97,0xD99),(0xDB2,0xDB2),(0xDBC,0xDBC),(0xDBE,0xDBF),(0xDC7,0xDC9),
    (0xDCB,0xDCE),(0xDD5,0xDD5),(0xDD7,0xDD7),(0xDE0,0xDE5),(0xDF0,0xDF1),
    (0xDF5,0xE00),(0xE3B,0xE3E),(0xE5C,0xE80),(0xE83,0xE83),(0xE85,0xE85),
    (0xE8B,0xE8B),(0xEA4,0xEA4),(0xEA6,0xEA6),(0xEBE,0xEBF),(0xEC5,0xEC5),
    (0xEC7,0xEC7),(0xECF,0xECF),(0xEDA,0xEDB),(0xEE0,0xEFF),(0xF48,0xF48),
    (0xF6D,0xF70),(0xF98,0xF98),(0xFBD,0xFBD),(0xFCD,0xFCD),(0xFDB,0xFFF),
    (0x10C6,0x10C6),(0x10C8,0x10CC),(0x10CE,0x10CF),(0x1249,0x1249),(0x124E,0x124F),
    (0x1257,0x1257),(0x1259,0x1259),(0x125E,0x125F),(0x1289,0x1289),(0x128E,0x128F),
    (0x12B1,0x12B1),(0x12B6,0x12B7),(0x12BF,0x12BF),(0x12C1,0x12C1),(0x12C6,0x12C7),
    (0x12D7,0x12D7),(0x1311,0x1311),(0x1316,0x1317),(0x135B,0x135C),(0x137D,0x137F),
    (0x139A,0x139F),(0x13F6,0x13F7),(0x13FE,0x13FF),(0x169D,0x169F),(0x16F9,0x16FF),
    (0x1716,0x171E),(0x1737,0x173F),(0x1754,0x175F),(0x176D,0x176D),(0x1771,0x1771),
    (0x1774,0x177F),(0x17DE,0x17DF),(0x17EA,0x17EF),(0x17FA,0x17FF),(0x180E,0x180E),
    (0x181A,0x181F),(0x1879,0x187F),(0x18AB,0x18AF),(0x18F6,0x18FF),(0x191F,0x191F),
    (0x192C,0x192F),(0x193C,0x193F),(0x1941,0x1943),(0x196E,0x196F),(0x1975,0x197F),
    (0x19AC,0x19AF),(0x19CA,0x19CF),(0x19DB,0x19DD),(0x1A1C,0x1A1D),(0x1A5F,0x1A5F),
    (0x1A7D,0x1A7E),(0x1A8A,0x1A8F),(0x1A9A,0x1A9F),(0x1AAE,0x1AAF),(0x1ACF,0x1AFF),
    (0x1B4D,0x1B4F),(0x1B7F,0x1B7F),(0x1BF4,0x1BFB),(0x1C38,0x1C3A),(0x1C4A,0x1C4C),
    (0x1C89,0x1C8F),(0x1CBB,0x1CBC),(0x1CC8,0x1CCF),(0x1CFB,0x1CFF),(0x1F16,0x1F17),
    (0x1F1E,0x1F1F),(0x1F46,0x1F47),(0x1F4E,0x1F4F),(0x1F58,0x1F58),(0x1F5A,0x1F5A),
    (0x1F5C,0x1F5C),(0x1F5E,0x1F5E),(0x1F7E,0x1F7F),(0x1FB5,0x1FB5),(0x1FC5,0x1FC5),
    (0x1FD4,0x1FD5),(0x1FDC,0x1FDC),(0x1FF0,0x1FF1),(0x1FF5,0x1FF5),(0x1FFF,0x1FFF),
    (0x200B,0x200F),(0x202A,0x202E),(0x2060,0x206F),(0x2072,0x2073),(0x208F,0x208F),
    (0x209D,0x209F),(0x20C1,0x20CF),(0x20F1,0x20FF),(0x218C,0x218F),(0x2427,0x243F),
    (0x244B,0x245F),(0x2B74,0x2B75),(0x2B96,0x2B96),(0x2CF4,0x2CF8),(0x2D26,0x2D26),
    (0x2D28,0x2D2C),(0x2D2E,0x2D2F),(0x2D68,0x2D6E),(0x2D71,0x2D7E),(0x2D97,0x2D9F),
    (0x2DA7,0x2DA7),(0x2DAF,0x2DAF),(0x2DB7,0x2DB7),(0x2DBF,0x2DBF),(0x2DC7,0x2DC7),
    (0x2DCF,0x2DCF),(0x2DD7,0x2DD7),(0x2DDF,0x2DDF),(0x2E5E,0x2E7F),(0x2E9A,0x2E9A),
    (0x2EF4,0x2EFF),(0x2FD6,0x2FEF),(0x2FFC,0x2FFF),(0x3040,0x3040),(0x3097,0x3098),
    (0x3100,0x3104),(0x3130,0x3130),(0x318F,0x318F),(0x31E4,0x31EF),(0x321F,0x321F),
    (0xA48D,0xA48F),(0xA4C7,0xA4CF),(0xA62C,0xA63F),(0xA6F8,0xA6FF),(0xA7CB,0xA7CF),
    (0xA7D2,0xA7D2),(0xA7D4,0xA7D4),(0xA7DA,0xA7F1),(0xA82D,0xA82F),(0xA83A,0xA83F),
    (0xA878,0xA87F),(0xA8C6,0xA8CD),(0xA8DA,0xA8DF),(0xA954,0xA95E),(0xA97D,0xA97F),
    (0xA9CE,0xA9CE),(0xA9DA,0xA9DD),(0xA9FF,0xA9FF),(0xAA37,0xAA3F),(0xAA4E,0xAA4F),
    (0xAA5A,0xAA5B),(0xAAC3,0xAADA),(0xAAF7,0xAB00),(0xAB07,0xAB08),(0xAB0F,0xAB10),
    (0xAB17,0xAB1F),(0xAB27,0xAB27),(0xAB2F,0xAB2F),(0xAB6C,0xAB6F),(0xABEE,0xABEF),
    (0xABFA,0xABFF),(0xD7A4,0xD7AF),(0xD7C7,0xD7CA),(0xD7FC,0xF8FF),(0xFA6E,0xFA6F),
    (0xFADA,0xFAFF),(0xFB07,0xFB12),(0xFB18,0xFB1C),(0xFB37,0xFB37),(0xFB3D,0xFB3D),
    (0xFB3F,0xFB3F),(0xFB42,0xFB42),(0xFB45,0xFB45),(0xFBC3,0xFBD2),(0xFD90,0xFD91),
    (0xFDC8,0xFDCE),(0xFDD0,0xFDEF),(0xFE1A,0xFE1F),(0xFE53,0xFE53),(0xFE67,0xFE67),
    (0xFE6C,0xFE6F),(0xFE75,0xFE75),(0xFEFD,0xFF00),(0xFFBF,0xFFC1),(0xFFC8,0xFFC9),
    (0xFFD0,0xFFD1),(0xFFD8,0xFFD9),(0xFFDD,0xFFDF),(0xFFE7,0xFFE7),(0xFFEF,0xFFFB),
    (0xFFFE,0xFFFF),(0x1000C,0x1000C),(0x10027,0x10027),(0x1003B,0x1003B),(0x1003E,0x1003E),
    (0x1004E,0x1004F),(0x1005E,0x1007F),(0x100FB,0x100FF),(0x10103,0x10106),(0x10134,0x10136),
    (0x1018F,0x1018F),(0x1019D,0x1019F),(0x101A1,0x101CF),(0x101FE,0x1027F),(0x1029D,0x1029F),
    (0x102D1,0x102DF),(0x102FC,0x102FF),(0x10324,0x1032C),(0x1034B,0x1034F),(0x1037B,0x1037F),
    (0x1039E,0x1039E),(0x103C4,0x103C7),(0x103D6,0x103FF),(0x1049E,0x1049F),(0x104AA,0x104AF),
    (0x104D4,0x104D7),(0x104FC,0x104FF),(0x10528,0x1052F),(0x10564,0x1056E),(0x1057B,0x1057B),
    (0x1058B,0x1058B),(0x10593,0x10593),(0x10596,0x10596),(0x105A2,0x105A2),(0x105B2,0x105B2),
    (0x105BA,0x105BA),(0x105BD,0x105FF),(0x10737,0x1073F),(0x10756,0x1075F),(0x10768,0x1077F),
    (0x10786,0x10786),(0x107B1,0x107B1),(0x107BB,0x107FF),(0x10806,0x10807),(0x10809,0x10809),
    (0x10836,0x10836),(0x10839,0x1083B),(0x1083D,0x1083E),(0x10856,0x10856),(0x1089F,0x108A6),
    (0x108B0,0x108DF),(0x108F3,0x108F3),(0x108F6,0x108FA),(0x1091C,0x1091E),(0x1093A,0x1093E),
    (0x10940,0x1097F),(0x109B8,0x109BB),(0x109D0,0x109D1),(0x10A04,0x10A04),(0x10A07,0x10A0B),
    (0x10A14,0x10A14),(0x10A18,0x10A18),(0x10A36,0x10A37),(0x10A3B,0x10A3E),(0x10A49,0x10A4F),
    (0x10A59,0x10A5F),(0x10AA0,0x10ABF),(0x10AE7,0x10AEA),(0x10AF7,0x10AFF),(0x10B36,0x10B38),
    (0x10B56,0x10B57),(0x10B73,0x10B77),(0x10B92,0x10B98),(0x10B9D,0x10BA8),(0x10BB0,0x10BFF),
    (0x10C49,0x10C7F),(0x10CB3,0x10CBF),(0x10CF3,0x10CF9),(0x10D28,0x10D2F),(0x10D3A,0x10E5F),
    (0x10E7F,0x10E7F),(0x10EAA,0x10EAA),(0x10EAE,0x10EAF),(0x10EB2,0x10EFC),(0x10F28,0x10F2F),
    (0x10F5A,0x10F6F),(0x10F8A,0x10FAF),(0x10FCC,0x10FDF),(0x10FF7,0x10FFF),(0x1104E,0x11051),
    (0x11076,0x1107E),(0x110BD,0x110BD),(0x110C3,0x110CF),(0x110E9,0x110EF),(0x110FA,0x110FF),
    (0x11135,0x11135),(0x11148,0x1114F),(0x11177,0x1117F),(0x111E0,0x111E0),(0x111F5,0x111FF),
    (0x11212,0x11212),(0x11242,0x1127F),(0x11287,0x11287),(0x11289,0x11289),(0x1128E,0x1128E),
    (0x1129E,0x1129E),(0x112AA,0x112AF),(0x112EB,0x112EF),(0x112FA,0x112FF),(0x11304,0x11304),
    (0x1130D,0x1130E),(0x11311,0x11312),(0x11329,0x11329),(0x11331,0x11331),(0x11334,0x11334),
    (0x1133A,0x1133A),(0x11345,0x11346),(0x11349,0x1134A),(0x1134E,0x1134F),(0x11351,0x11356),
    (0x11358,0x1135C),(0x11364,0x11365),(0x1136D,0x1136F),(0x11375,0x113FF),(0x1145C,0x1145C),
    (0x11462,0x1147F),(0x114C8,0x114CF),(0x114DA,0x1157F),(0x115B6,0x115B7),(0x115DE,0x115FF),
    (0x11645,0x1164F),(0x1165A,0x1165F),(0x1166D,0x1167F),(0x116BA,0x116BF),(0x116CA,0x116FF),
    (0x1171B,0x1171C),(0x1172C,0x1172F),(0x11747,0x117FF),(0x1183C,0x1189F),(0x118F3,0x118FE),
    (0x11907,0x11908),(0x1190A,0x1190B),(0x11914,0x11914),(0x11917,0x11917),(0x11936,0x11936),
    (0x11939,0x1193A),(0x11947,0x1194F),(0x1195A,0x1199F),(0x119A8,0x119A9),(0x119D8,0x119D9),
    (0x119E5,0x119FF),(0x11A48,0x11A4F),(0x11AA3,0x11AAF),(0x11AF9,0x11AFF),(0x11B0A,0x11BFF),
    (0x11C09,0x11C09),(0x11C37,0x11C37),(0x11C46,0x11C4F),(0x11C6D,0x11C6F),(0x11C90,0x11C91),
    (0x11CA8,0x11CA8),(0x11CB7,0x11CFF),(0x11D07,0x11D07),(0x11D0A,0x11D0A),(0x11D37,0x11D39),
    (0x11D3B,0x11D3B),(0x11D3E,0x11D3E),(0x11D48,0x11D4F),(0x11D5A,0x11D5F),(0x11D66,0x11D66),
    (0x11D69,0x11D69),(0x11D8F,0x11D8F),(0x11D92,0x11D92),(0x11D99,0x11D9F),(0x11DAA,0x11EDF),
    (0x11EF9,0x11EFF),(0x11F11,0x11F11),(0x11F3B,0x11F3D),(0x11F5A,0x11FAF),(0x11FB1,0x11FBF),
    (0x11FF2,0x11FFE),(0x1239A,0x123FF),(0x1246F,0x1246F),(0x12475,0x1247F),(0x12544,0x12F8F),
    (0x12FF3,0x12FFF),(0x13430,0x1343F),(0x13456,0x143FF),(0x14647,0x167FF),(0x16A39,0x16A3F),
    (0x16A5F,0x16A5F),(0x16A6A,0x16A6D),(0x16ABF,0x16ABF),(0x16ACA,0x16ACF),(0x16AEE,0x16AEF),
    (0x16AF6,0x16AFF),(0x16B46,0x16B4F),(0x16B5A,0x16B5A),(0x16B62,0x16B62),(0x16B78,0x16B7C),
    (0x16B90,0x16E3F),(0x16E9B,0x16EFF),(0x16F4B,0x16F4E),(0x16F88,0x16F8E),(0x16FA0,0x16FDF),
    (0x16FE5,0x16FEF),(0x16FF2,0x16FFF),(0x187F8,0x187FF),(0x18CD6,0x18CFF),(0x18D09,0x1AFEF),
    (0x1AFF4,0x1AFF4),(0x1AFFC,0x1AFFC),(0x1AFFF,0x1AFFF),(0x1B123,0x1B131),(0x1B133,0x1B14F),
    (0x1B153,0x1B154),(0x1B156,0x1B163),(0x1B168,0x1B16F),(0x1B2FC,0x1BBFF),(0x1BC6B,0x1BC6F),
    (0x1BC7D,0x1BC7F),(0x1BC89,0x1BC8F),(0x1BC9A,0x1BC9B),(0x1BCA0,0x1CEFF),(0x1CF2E,0x1CF2F),
    (0x1CF47,0x1CF4F),(0x1CFC4,0x1CFFF),(0x1D0F6,0x1D0FF),(0x1D127,0x1D128),(0x1D173,0x1D17A),
    (0x1D1EB,0x1D1FF),(0x1D246,0x1D2BF),(0x1D2D4,0x1D2DF),(0x1D2F4,0x1D2FF),(0x1D357,0x1D35F),
    (0x1D379,0x1D3FF),(0x1D455,0x1D455),(0x1D49D,0x1D49D),(0x1D4A0,0x1D4A1),(0x1D4A3,0x1D4A4),
    (0x1D4A7,0x1D4A8),(0x1D4AD,0x1D4AD),(0x1D4BA,0x1D4BA),(0x1D4BC,0x1D4BC),(0x1D4C4,0x1D4C4),
    (0x1D506,0x1D506),(0x1D50B,0x1D50C),(0x1D515,0x1D515),(0x1D51D,0x1D51D),(0x1D53A,0x1D53A),
    (0x1D53F,0x1D53F),(0x1D545,0x1D545),(0x1D547,0x1D549),(0x1D551,0x1D551),(0x1D6A6,0x1D6A7),
    (0x1D7CC,0x1D7CD),(0x1DA8C,0x1DA9A),(0x1DAA0,0x1DAA0),(0x1DAB0,0x1DEFF),(0x1DF1F,0x1DF24),
    (0x1DF2B,0x1DFFF),(0x1E007,0x1E007),(0x1E019,0x1E01A),(0x1E022,0x1E022),(0x1E025,0x1E025),
    (0x1E02B,0x1E02F),(0x1E06E,0x1E08E),(0x1E090,0x1E0FF),(0x1E12D,0x1E12F),(0x1E13E,0x1E13F),
    (0x1E14A,0x1E14D),(0x1E150,0x1E28F),(0x1E2AF,0x1E2BF),(0x1E2FA,0x1E2FE),(0x1E300,0x1E4CF),
    (0x1E4FA,0x1E7DF),(0x1E7E7,0x1E7E7),(0x1E7EC,0x1E7EC),(0x1E7EF,0x1E7EF),(0x1E7FF,0x1E7FF),
    (0x1E8C5,0x1E8C6),(0x1E8D7,0x1E8FF),(0x1E94C,0x1E94F),(0x1E95A,0x1E95D),(0x1E960,0x1EC70),
    (0x1ECB5,0x1ED00),(0x1ED3E,0x1EDFF),(0x1EE04,0x1EE04),(0x1EE20,0x1EE20),(0x1EE23,0x1EE23),
    (0x1EE25,0x1EE26),(0x1EE28,0x1EE28),(0x1EE33,0x1EE33),(0x1EE38,0x1EE38),(0x1EE3A,0x1EE3A),
    (0x1EE3C,0x1EE41),(0x1EE43,0x1EE46),(0x1EE48,0x1EE48),(0x1EE4A,0x1EE4A),(0x1EE4C,0x1EE4C),
    (0x1EE50,0x1EE50),(0x1EE53,0x1EE53),(0x1EE55,0x1EE56),(0x1EE58,0x1EE58),(0x1EE5A,0x1EE5A),
    (0x1EE5C,0x1EE5C),(0x1EE5E,0x1EE5E),(0x1EE60,0x1EE60),(0x1EE63,0x1EE63),(0x1EE65,0x1EE66),
    (0x1EE6B,0x1EE6B),(0x1EE73,0x1EE73),(0x1EE78,0x1EE78),(0x1EE7D,0x1EE7D),(0x1EE7F,0x1EE7F),
    (0x1EE8A,0x1EE8A),(0x1EE9C,0x1EEA0),(0x1EEA4,0x1EEA4),(0x1EEAA,0x1EEAA),(0x1EEBC,0x1EEEF),
    (0x1EEF2,0x1EFFF),(0x1F02C,0x1F02F),(0x1F094,0x1F09F),(0x1F0AF,0x1F0B0),(0x1F0C0,0x1F0C0),
    (0x1F0D0,0x1F0D0),(0x1F0F6,0x1F0FF),(0x1F1AE,0x1F1E5),(0x1F203,0x1F20F),(0x1F23C,0x1F23F),
    (0x1F249,0x1F24F),(0x1F252,0x1F25F),(0x1F266,0x1F2FF),(0x1F6D8,0x1F6DB),(0x1F6ED,0x1F6EF),
    (0x1F6FD,0x1F6FF),(0x1F777,0x1F77A),(0x1F7DA,0x1F7DF),(0x1F7EC,0x1F7EF),(0x1F7F1,0x1F7FF),
    (0x1F80C,0x1F80F),(0x1F848,0x1F84F),(0x1F85A,0x1F85F),(0x1F888,0x1F88F),(0x1F8AE,0x1F8AF),
    (0x1F8B2,0x1F8FF),(0x1FA54,0x1FA5F),(0x1FA6E,0x1FA6F),(0x1FA7D,0x1FA7F),(0x1FA89,0x1FA8F),
    (0x1FABE,0x1FABE),(0x1FAC6,0x1FACD),(0x1FADC,0x1FADF),(0x1FAE9,0x1FAEF),(0x1FAF9,0x1FAFF),
    (0x1FB93,0x1FB93),(0x1FBCB,0x1FBEF),(0x1FBFA,0x1FFFF),(0x2A6E0,0x2A6FF),(0x2B73A,0x2B73F),
    (0x2B81E,0x2B81F),(0x2CEA2,0x2CEAF),(0x2EBE1,0x2F7FF),(0x2FA1E,0x2FFFF),(0x3134B,0x3134F),
    (0x323B0,0xE00FF),(0xE01F0,0x10FFFF),
];
fn goal_feedback_valid(s:&str)->bool{
    !s.is_empty()&&s==s.trim()&&s.len()<=2048&&s.chars().count()<=512
        &&s.chars().all(|c|{
            let n=c as u32;let i=NON_TEXT_C.partition_point(|(_,hi)|*hi<n);
            n!=0x2028&&n!=0x2029&&NON_TEXT_C.get(i).is_none_or(|(lo,_)|n<*lo)
        })
}
fn computer_status(v:u8,status:&str,target:&Option<String>,execution:&Option<ExecutionReference>)->bool{
    matches!(status,"running"|"verified"|"unknown"|"stopped"|"handoff")
    ||v==2&&(matches!(status,"goal_paused"|"interrupted")
        ||status=="retired_unknown"&&target.as_deref()==Some("new")
            &&execution.as_ref().is_some_and(|e|e.prior_revision.is_none()))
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
            Self::ComputerState{v,request_id,nonce,header_hash,route:r,status,native_ref,goal_feedback,target_set_hash,target_alias,execution_ref,receipt_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&r=="C"&&native_ref.valid()&&native_ref.request_id==*request_id
                &&computer_status(*v,status,target_alias,execution_ref)
                &&goal_feedback.as_ref().is_none_or(|s|*v==2&&status=="verified"&&goal_feedback_valid(s))
                &&claim_target(*v,r,request_id,target_alias,execution_ref,receipt_hash)
                &&(*v==1||execution_ref.as_ref().is_some_and(|e|e.matches_c(native_ref))),
            Self::Reobserve{v,request_id,nonce,header_hash,route:r,status,retained_final,frame_hash,transition,retained_goal_deadline_ns,target_set_hash,target_alias,execution_ref,receipt_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&r=="C"&&hex(retained_final,64,64)
                &&claim_target(*v,r,request_id,target_alias,execution_ref,receipt_hash)
                &&deferred_retention(*v,transition,retained_goal_deadline_ns,target_alias,execution_ref)
                &&match status.as_str(){
                    "ready"=>frame_hash.as_ref().is_some_and(|s|hex(s,64,64)),"unverified"=>frame_hash.is_none(),_=>false},
            Self::Deferred{v,request_id,nonce,header_hash,local_only,route:r,transition,retained_goal_deadline_ns,target_set_hash,target_alias,execution_ref,receipt_hash}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&*local_only&&r=="C"
                &&claim_target(*v,r,request_id,target_alias,execution_ref,receipt_hash)
                &&deferred_retention(*v,transition,retained_goal_deadline_ns,target_alias,execution_ref),
            Self::Provisional{v,request_id,nonce,header_hash,route:r,delta,target_set_hash}=>{
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&match (r,delta) {
                    (Some(r),None)=>route(r),
                    (None,Some(d))=>!d.is_empty()&&bounded(d,16384),
                    _=>false,
                }
            },
            Self::Receipt{v,request_id,nonce,header_hash,status,model_terminal,route:r,disposition,answer,goal,relation:rel,proposal_hash,transition:t,target_set_hash,target_alias,overlay_count}=>{
                if !common_version(*v,request_id,nonce,header_hash,target_set_hash)
                    ||overlay_count.is_some_and(|n|*v!=2||!(1..=8).contains(&n)||status!="completed"||!*model_terminal||r.as_deref()!=Some("A")||disposition.as_deref()!=Some("ready"))
                    ||*v==1&&target_alias.is_some()
                    ||t.as_ref().is_some_and(|t|*v!=2||!transition(t)||!matches!(status.as_str(),"completed"|"blocked_visual")||!*model_terminal
                        ||r.as_deref()!=Some("C")||rel.as_deref()!=Some("new")||target_alias.as_deref()!=Some("new")){false}
                else if status=="blocked_visual"&&*model_terminal&&*v==2&&r.as_deref()==Some("C"){
                    disposition.is_none()&&answer.is_none()&&proposal_hash.is_none()&&overlay_count.is_none()
                    &&goal.as_ref().is_some_and(|s|!s.trim().is_empty()&&bounded(s,4096))
                    &&rel.as_ref().is_some_and(|s|relation(s))&&target_alias.as_deref().is_some_and(alias)
                    &&(target_alias.as_deref()==Some("new"))==(rel.as_deref()==Some("new"))
                    &&t.as_ref().is_none_or(|s|s=="replace")
                }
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
            Self::Claimed{v,request_id,nonce,header_hash,local_only,route:r,dsh_session_ref,native_ref,target_set_hash,target_alias,execution_ref,receipt_hash,overlay_presented}=>
                common_version(*v,request_id,nonce,header_hash,target_set_hash)&&*local_only&&route(r)
                &&overlay_presented.is_none_or(|_|*v==2&&r=="A")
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
    #[test]fn optional_answer_overlay_fields_are_v2_only_and_checked(){
        let old=json!({"v":2,"op":"receipt","request_id":"a".repeat(32),"nonce":"b".repeat(64),
            "header_hash":"c".repeat(64),"target_set_hash":"d".repeat(64),"status":"completed",
            "model_terminal":true,"route":"A","disposition":"ready","answer":"real answer"});
        let valid=|v:serde_json::Value|serde_json::from_value::<FirstReply>(v).is_ok_and(|m|m.valid());
        assert!(valid(old.clone()));
        let mut present=old.clone();present["overlay_count"]=json!(2);assert!(valid(present.clone()));
        for n in [json!(0),json!(9),json!(true),serde_json::Value::Null]{let mut v=present.clone();v["overlay_count"]=n;assert!(!valid(v));}
        let mut v=present.clone();v["disposition"]=json!("clarify");assert!(!valid(v));
        let mut v=present;v["v"]=json!(1);v.as_object_mut().unwrap().remove("target_set_hash");assert!(!valid(v));
        let mut claim=json!({"v":2,"op":"claimed","request_id":"a".repeat(32),"nonce":"b".repeat(64),
            "header_hash":"c".repeat(64),"target_set_hash":"d".repeat(64),"local_only":true,
            "route":"A","receipt_hash":"e".repeat(64),"dsh_session_ref":null,"overlay_presented":true});
        assert!(valid(claim.clone()));claim["overlay_presented"]=json!(false);assert!(valid(claim.clone()));
        claim["overlay_presented"]=json!(1);assert!(!valid(claim));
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

#[cfg(test)]
mod c3_python_wire_parity{
    use super::*;
    use serde_json::{json,Value};
    fn cases()->std::collections::BTreeMap<String,Value>{
        serde_json::from_str(include_str!("first_wire_c3_cases.json")).unwrap()
    }
    fn request(v:&Value)->bool{serde_json::from_value::<FirstRequest>(v.clone()).is_ok_and(|m|m.valid())}
    fn reply(v:&Value)->bool{serde_json::from_value::<FirstReply>(v.clone()).is_ok_and(|m|m.valid())}
    #[test]fn actual_python_generated_17_v2_cases_roundtrip_exactly(){
        let data=cases();assert_eq!(data.len(),17);
        for (name,v) in data{
            match v["op"].as_str().unwrap(){
                "reserve"|"request"|"accept"|"cancel"=>{
                    let m:FirstRequest=serde_json::from_value(v.clone()).unwrap_or_else(|e|panic!("{name}: {e}"));
                    assert!(m.valid(),"{name}");assert_eq!(serde_json::to_value(m).unwrap(),v,"{name}");
                },
                _=>{
                    let m:FirstReply=serde_json::from_value(v.clone()).unwrap_or_else(|e|panic!("{name}: {e}"));
                    assert!(m.valid(),"{name}");assert_eq!(serde_json::to_value(m).unwrap(),v,"{name}");
                }
            }
        }
    }
    #[test]fn c3_exact_python_pause_v2_only_never_aliased_to_cancel_or_stop(){
        let p:Value=serde_json::from_str(include_str!("first_wire_c3_pause_case.json")).unwrap();
        let m:FirstRequest=serde_json::from_value(p.clone()).unwrap();
        assert!(matches!(&m,FirstRequest::Pause{..}));assert!(m.valid());
        assert_eq!(serde_json::to_value(m).unwrap(),p);
        let mut bad=p.clone();bad["v"]=json!(1);bad.as_object_mut().unwrap().remove("target_set_hash");
        assert!(!request(&bad));
        for key in ["request_id","nonce","header_hash","target_set_hash"]{
            let mut bad=p.clone();bad.as_object_mut().unwrap().remove(key);assert!(!request(&bad));
            let mut bad=p.clone();bad[key]=Value::Null;assert!(!request(&bad));
            let mut bad=p.clone();bad[key]=json!("bad");assert!(!request(&bad));
        }
        let mut bad=p.clone();bad["scope"]=json!("task");assert!(!request(&bad));
        let mut bad=p;bad["command"]=json!("pause");assert!(!request(&bad));
    }
    fn voice_generation_cases()->std::collections::BTreeMap<String,Value>{
        serde_json::from_str(include_str!("first_wire_c3_voice_generation_cases.json")).unwrap()
    }
    #[test]fn exact_python_voice_generation_roundtrips_across_tasks_and_a_only(){
        let data=voice_generation_cases();
        assert_eq!(data.len(),5);
        for (name,v) in data{
            assert_eq!(v["op"],"reserve");assert_eq!(v["source"],"voice");
            assert_eq!(v["direct_grant"]["c3_voice_generation"],7);
            let m:FirstRequest=serde_json::from_value(v.clone()).unwrap_or_else(|e|panic!("{name}: {e}"));
            assert!(m.valid(),"{name}");assert_eq!(serde_json::to_value(m).unwrap(),v,"{name}");
        }
    }
    #[test]fn voice_generation_positive_u63_v2_voice_selected_display_no_dsh(){
        let c=voice_generation_cases();
        for base in c.values(){
            for generation in [Value::Null,json!(false),json!(true),json!(0),json!(-1),json!(7.0),json!("7"),json!(1u64<<63)]{
                let mut bad=base.clone();bad["direct_grant"]["c3_voice_generation"]=generation;assert!(!request(&bad));
            }
            let mut good=base.clone();good["direct_grant"]["c3_voice_generation"]=json!(i64::MAX);assert!(request(&good));
            let mut previous=base.clone();previous["direct_grant"].as_object_mut().unwrap().remove("c3_voice_generation");assert!(request(&previous));
            for (field,value) in [("target_signature",Value::Null),("target_signature",json!("bad")),
                ("screen",json!("selected-window")),("input",json!("none")),("dsh_configuration",json!("a".repeat(64)))]{
                let mut bad=base.clone();bad["direct_grant"][field]=value;assert!(!request(&bad));
            }
            let mut bad=base.clone();bad["direct_grant"].as_object_mut().unwrap().remove("target_signature");assert!(!request(&bad));
            let mut bad=base.clone();bad["source"]=json!("text");assert!(!request(&bad));
        }
        // A valid old v1 A-only reservation remains valid but cannot carry
        // the new generation field. No generic version coercion.
        let mut v1=c["voice_a_only"].clone();v1["v"]=json!(1);
        v1.as_object_mut().unwrap().remove("targets");v1.as_object_mut().unwrap().remove("target_set_hash");
        assert!(!request(&v1));
        v1["direct_grant"].as_object_mut().unwrap().remove("c3_voice_generation");assert!(request(&v1));
    }
    #[test]fn latest_final_generation_and_history_are_exact_scoped_data(){
        let cases=voice_generation_cases();let base=cases["voice_a_only"].clone();
        let mut good=base.clone();good["direct_grant"]["c3_intent_generation"]=json!(9);
        good["direct_grant"]["c3_previous_context"]=json!("old goal, historical data only");assert!(request(&good));
        let parsed:FirstRequest=serde_json::from_value(good.clone()).unwrap();assert_eq!(serde_json::to_value(parsed).unwrap(),good);
        for val in [Value::Null,json!(0),json!(false),json!(-1),json!("9"),json!(1u64<<63)]{
            let mut bad=good.clone();bad["direct_grant"]["c3_intent_generation"]=val;assert!(!request(&bad));
        }
        let mut bad=good.clone();bad["direct_grant"].as_object_mut().unwrap().remove("c3_intent_generation");assert!(!request(&bad));
        let mut bad=good.clone();bad["direct_grant"]["c3_previous_context"]=json!("x".repeat(4097));assert!(!request(&bad));
    }
    #[test]fn intent_plan_requires_exact_reviewed_c_relation(){
        let c=voice_generation_cases();
        let base=c.values().find(|v|v["direct_grant"]["allowed"].as_array().unwrap().iter().any(|r|r==&json!(["C","new"]))&&v["direct_grant"]["c3_resume_suspended"].is_null()&&v["direct_grant"]["c3_reobserve_new"].is_null()).unwrap();
        let mut good=base.clone();good["direct_grant"]["c3_intent_plan"]=json!("new");assert!(request(&good));
        let m:FirstRequest=serde_json::from_value(good.clone()).unwrap();assert_eq!(serde_json::to_value(m).unwrap(),good);
        for bad in [Value::Null,json!(true),json!("D"),json!("click 1 2")] {
            let mut v=good.clone();v["direct_grant"]["c3_intent_plan"]=bad;assert!(!request(&v));
        }
        let mut a=c["voice_a_only"].clone();a["direct_grant"]["c3_intent_plan"]=json!("new");assert!(!request(&a));
    }
    fn suspend_cases()->std::collections::BTreeMap<String,Value>{
        serde_json::from_str(include_str!("first_wire_c3_suspend_cases.json")).unwrap()
    }
    #[test]fn actual_python_suspend_and_restore_same_old_target_wire_roundtrips(){
        let data=suspend_cases();let mut resume=false;let mut suspend_ops=std::collections::BTreeSet::new();
        for (name,v) in data{
            if v["direct_grant"]["c3_resume_suspended"].is_string(){resume=true;}
            if v["transition"]=="suspend"||v["direct_accept"]["transition"]=="suspend"{
                suspend_ops.insert(v["op"].as_str().unwrap().to_owned());
            }
            match v["op"].as_str().unwrap(){
                "reserve"|"request"|"accept"|"cancel"|"pause"=>{
                    let m:FirstRequest=serde_json::from_value(v.clone()).unwrap_or_else(|e|panic!("{name}: {e}"));
                    assert!(m.valid(),"{name}");assert_eq!(serde_json::to_value(m).unwrap(),v,"{name}");
                },
                _=>{
                    let m:FirstReply=serde_json::from_value(v.clone()).unwrap_or_else(|e|panic!("{name}: {e}"));
                    assert!(m.valid(),"{name}");assert_eq!(serde_json::to_value(m).unwrap(),v,"{name}");
                }
            }
        }
        assert!(resume);
        for op in ["receipt","accept","deferred","reobserve"]{assert!(suspend_ops.contains(op),"{op}")}
    }
    #[test]fn resume_suspended_only_voice_exact_old_t1_selected_display_and_opaque_token(){
        let c=suspend_cases();
        let r=c.values().find(|v|v["op"]=="reserve"&&v["direct_grant"]["c3_resume_suspended"].is_string()).unwrap();
        for (key,bad) in [
            ("c3_resume_suspended",Value::Null),("c3_resume_suspended",json!(false)),("c3_resume_suspended",json!("bad")),
            ("c3_new_goal",json!(true)),("c3_reobserve_new",json!("a".repeat(64))),
            ("prior_c",Value::Null),("target_signature",Value::Null),("target_signature",json!("bad")),
            ("dsh_configuration",json!("a".repeat(64))),("input",json!("none")),
            ("screen",json!("selected-window")),("allowed",json!([["A",null],["C","revise"]]))]{
            let mut v=r.clone();v["direct_grant"][key]=bad;assert!(!request(&v),"{key}");
        }
        for field in ["prior_c","target_signature"]{
            let mut v=r.clone();v["direct_grant"].as_object_mut().unwrap().remove(field);assert!(!request(&v),"{field}");
        }
        let mut v=r.clone();v["source"]=json!("text");assert!(!request(&v));
        let mut v=r.clone();v["v"]=json!(1);v.as_object_mut().unwrap().remove("targets");v.as_object_mut().unwrap().remove("target_set_hash");assert!(!request(&v));
        for (key,bad) in [("alias",json!("t2")),("native_task_id",json!(9999)),
            ("task_id",json!("other")),("prior_revision",json!(0)),("allowed",json!([["C","revise"]]))]{
            let mut v=r.clone();v["targets"][0][key]=bad;assert!(!request(&v),"{key}");
        }
        let mut v=r.clone();v["direct_grant"]["prior_c"]["owner_generation"]=json!(999);assert!(!request(&v));
        let mut v=r.clone();v["direct_grant"]["prior_c"]["request_id"]=v["request_id"].clone();assert!(!request(&v));
        let mut v=r.clone();v["direct_grant"]["prior_c"]["task_id"]=v["task_id"].clone();assert!(!request(&v));
    }
    #[test]fn suspend_transition_only_exact_new_C_retention_never_old_target_or_v1(){
        let c=suspend_cases();
        for v in c.values().filter(|v|v["transition"]=="suspend"||v["direct_accept"]["transition"]=="suspend"){
            if v["op"]=="accept"{
                for field in ["transition","retained_final","retained_goal_deadline_ns"]{
                    let mut x=v.clone();x["direct_accept"].as_object_mut().unwrap().remove(field);assert!(!request(&x),"{field}");
                }
                let mut x=v.clone();x["target_alias"]=json!("t1");assert!(!request(&x));
                let mut x=v.clone();x["direct_accept"]["retained_goal_deadline_ns"]=json!(0);assert!(!request(&x));
                let mut x=v.clone();x["direct_accept"]["relation"]=json!("continue");assert!(!request(&x));
                let mut x=v.clone();x["v"]=json!(1);x.as_object_mut().unwrap().remove("target_set_hash");x.as_object_mut().unwrap().remove("target_alias");assert!(!request(&x));
            }else{
                let mut x=v.clone();x["target_alias"]=json!("t1");assert!(!reply(&x));
                let mut x=v.clone();x["route"]=json!("D");assert!(!reply(&x));
                let mut x=v.clone();x["transition"]=Value::Null;assert!(!reply(&x));
                if v["op"]=="receipt"{
                    let mut x=v.clone();x["relation"]=json!("continue");assert!(!reply(&x));
                }else{
                    let mut x=v.clone();x.as_object_mut().unwrap().remove("retained_goal_deadline_ns");assert!(!reply(&x));
                    let mut x=v.clone();x["retained_goal_deadline_ns"]=json!(0);assert!(!reply(&x));
                }
            }
        }
    }
    #[test]fn c3_active_and_retained_new_grants_only_exact_v2_selected_scope(){
        let c=cases();let a=&c["replace_reserve"];let b=&c["resume_new_reserve"];
        for (key,value) in [("c3_new_goal",json!(false)),("c3_new_goal",json!(null)),
            ("c3_reobserve_new",json!("a".repeat(64))),("prior_c",Value::Null),
            ("input",json!("none")),("screen",json!("selected-window"))]{
            let mut v=a.clone();v["direct_grant"][key]=value;assert!(!request(&v),"{key}");
        }
        let mut x=a.clone();x["targets"][1]["alias"]=json!("t2");assert!(!request(&x));
        let mut x=a.clone();x["direct_grant"]["prior_c"]["native_task_id"]=json!(99);assert!(!request(&x));
        let mut x=a.clone();x["v"]=json!(1);x.as_object_mut().unwrap().remove("targets");x.as_object_mut().unwrap().remove("target_set_hash");
        assert!(!request(&x)); // cannot broaden v1
        for bad in [Value::Null,json!(false),json!("not-a-hash")]{
            let mut x=b.clone();x["direct_grant"]["c3_reobserve_new"]=bad;assert!(!request(&x));
        }
        let mut x=b.clone();x["direct_grant"]["prior_c"]["task_id"]=x["task_id"].clone();assert!(!request(&x));
        let mut x=b.clone();x["direct_grant"]["prior_c"]["owner_generation"]=json!(99);assert!(!request(&x));
        let mut x=b.clone();x["direct_grant"]["c3_new_goal"]=json!(true);assert!(!request(&x));
    }
    #[test]fn c3_transition_token_deadline_and_new_target_are_all_required(){
        let c=cases();
        for key in ["queue_accept","replace_accept"]{
            let a=&c[key];
            for field in ["transition","retained_final","retained_goal_deadline_ns"]{
                let mut x=a.clone();x["direct_accept"].as_object_mut().unwrap().remove(field);assert!(!request(&x),"{key} {field}");
                let mut x=a.clone();x["direct_accept"][field]=Value::Null;assert!(!request(&x),"{key} null {field}");
            }
            for bad in [json!(0),json!(1u64<<63),json!(true),json!(-1)]{
                let mut x=a.clone();x["direct_accept"]["retained_goal_deadline_ns"]=bad;assert!(!request(&x));
            }
            let mut x=a.clone();x["target_alias"]=json!("t1");assert!(!request(&x));
            let mut x=a.clone();x["direct_accept"]["relation"]=json!("continue");assert!(!request(&x));
            let mut x=a.clone();x["direct_accept"]["transition"]=json!("resume");assert!(!request(&x));
            let mut x=a.clone();x["v"]=json!(1);x.as_object_mut().unwrap().remove("target_set_hash");x.as_object_mut().unwrap().remove("target_alias");
            assert!(!request(&x));
        }
        for k in ["queue_receipt","replace_receipt"]{
            let mut x=c[k].clone();x["target_alias"]=json!("t1");assert!(!reply(&x));
            let mut x=c[k].clone();x["relation"]=json!("continue");assert!(!reply(&x));
            let mut x=c[k].clone();x["transition"]=Value::Null;assert!(!reply(&x));
            let mut x=c[k].clone();x["retained_goal_deadline_ns"]=json!(5000);assert!(!reply(&x));
        }
        for k in ["queue_deferred","replace_deferred","queue_reobserve","replace_reobserve"]{
            for field in ["transition","retained_goal_deadline_ns"]{
                let mut x=c[k].clone();x.as_object_mut().unwrap().remove(field);assert!(!reply(&x),"{k} {field}");
                let mut x=c[k].clone();x[field]=Value::Null;assert!(!reply(&x));
            }
            let mut x=c[k].clone();x["retained_goal_deadline_ns"]=json!(0);assert!(!reply(&x));
            let mut x=c[k].clone();x["execution_ref"]["native_task_id"]=json!(41);assert!(!reply(&x));
        }
    }
    #[test]fn state_feedback_and_terminal_retirement_are_v2_local_metadata_only(){
        let c=cases();
        for k in ["state_goal_paused","state_interrupted","state_retired_unknown","state_verified"]{
            let mut x=c[k].clone();x["v"]=json!(1);for key in ["target_set_hash","target_alias","execution_ref","receipt_hash"]{
                x.as_object_mut().unwrap().remove(key);
            }assert!(!reply(&x),"{k} downgraded");
        }
        for bad in [""," leading","trailing ","a\n","a\u{200b}b","a\u{E000}b","a\u{378}b","a\u{2028}b","a\u{2029}b"]{
            let mut x=c["state_verified"].clone();x["goal_feedback"]=json!(bad);assert!(!reply(&x),"{bad:?}");
        }
        let mut x=c["state_verified"].clone();x["goal_feedback"]=json!("字".repeat(513));assert!(!reply(&x));
        let mut x=c["state_verified"].clone();x["goal_feedback"]=Value::Null;assert!(!reply(&x));
        let mut x=c["state_goal_paused"].clone();x["goal_feedback"]=json!("not finished");assert!(!reply(&x));
        let mut x=c["state_retired_unknown"].clone();
        x["target_alias"]=json!("t1");x["execution_ref"]["revision"]=json!(2);x["execution_ref"]["prior_revision"]=json!(1);
        x["execution_ref"]["native_task_id"]=x["native_ref"]["native_task_id"].clone();x["native_ref"]["revision"]=json!(2);
        assert!(!reply(&x));x["status"]=json!("interrupted");assert!(reply(&x));
        // Unknown media/action payloads still fail typed deserialization.
        let mut x=c["state_verified"].clone();x["raw_command"]=json!("click 1 2");assert!(!reply(&x));
    }
}
