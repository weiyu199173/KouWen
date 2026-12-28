//! Private Linux original-owner handoff wire. No model proposal, raw input,
/// command line, media, credential or user text travels here.
use serde::{Deserialize,Serialize};
use crate::session::NativeReleaseReceipt;
pub const KIND:&str="kouwen.handoff.v1";
pub const MAX_WIRE:usize=65536;
fn hex(s:&str)->bool{s.len()==64&&s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b))}
fn positive(n:u64)->bool{n>0&&n<=i64::MAX as u64}
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct HandoffBinding{
 pub owner_generation:u64,pub native_task_id:u64,pub old_revision:u64,
 pub authority_epoch:u64,pub handoff_seq:u64,pub handoff_id:String,
 pub task_ref_hash:String,pub old_request_hash:String,pub scope_hash:String,
}
impl HandoffBinding{
 pub fn valid(&self)->bool{
  [self.owner_generation,self.native_task_id,self.old_revision,self.handoff_seq].into_iter().all(positive)
   &&self.authority_epoch<=i64::MAX as u64
   &&[&self.handoff_id,&self.task_ref_hash,&self.old_request_hash,&self.scope_hash].into_iter().all(|s|hex(s))
 }
}
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(tag="op",rename_all="snake_case",deny_unknown_fields)]
pub enum HandoffRequest{
 Release{v:u8,binding:HandoffBinding},
 Resume{v:u8,binding:HandoffBinding,next_revision:u64,authority_epoch:u64,
         request_hash:String,scope_hash:String,frame_seq:u32,frame_hash:String},
}
impl HandoffRequest{
 pub fn valid(&self)->bool{
  match self{
   Self::Release{v,binding}=>*v==1&&binding.valid(),
   Self::Resume{v,binding,next_revision,authority_epoch,request_hash,scope_hash,frame_seq,frame_hash}=>
    *v==1&&binding.valid()&&positive(*next_revision)
    && (*next_revision==binding.old_revision||binding.old_revision.checked_add(1)==Some(*next_revision))
    && *authority_epoch==binding.authority_epoch && scope_hash==&binding.scope_hash
    && hex(request_hash)&&request_hash!=&binding.old_request_hash&&*frame_seq>0&&hex(frame_hash),
  }
 }
}
/// Parse raw JSON directly: unlike first converting to serde_json::Value,
/// typed serde rejects duplicate fields at both envelope and binding.
#[derive(Debug,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct HandoffEnvelope{
 #[serde(rename="type")] pub kind:String,pub id:String,pub session:String,pub ts:f64,pub data:HandoffRequest,
}
impl HandoffEnvelope{
 pub fn parse(raw:&str)->Result<Self,String>{
  if raw.len()>MAX_WIRE{return Err("oversize native handoff".into());}
  let e:Self=serde_json::from_str(raw).map_err(|_|"invalid native handoff envelope".to_string())?;
  if e.kind!=KIND||e.id.is_empty()||e.id.len()>128||e.session.is_empty()||e.session.len()>256||!e.ts.is_finite()||e.ts<0.||!e.data.valid(){
   return Err("invalid native handoff fields".into())
  }
  Ok(e)
 }
}
#[derive(Debug,Clone,Serialize)]
#[serde(tag="op",rename_all="snake_case")]
pub enum HandoffReply{
 ReleaseReceipt{v:u8,binding:HandoffBinding,receipt:NativeReleaseReceipt},
 ResumeReceipt{v:u8,binding:HandoffBinding,next_revision:u64,authority_epoch:u64,
        request_hash:String,scope_hash:String,frame_seq:u32,frame_hash:String},
 Rejected{v:u8,binding:HandoffBinding,stage:&'static str},
}
