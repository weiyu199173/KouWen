"""C3-only two-phase native goal replacement on the original owner lane.

The original checked release is required, with an actual retained post-release
frame, authenticated task identity and exact current scope. Preparation is not
permission to post. Only the expected actual TaskUpdated active can activate a
distinct goal; legacy same-goal release/resume stays unchanged.
"""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("C3 handoff anchor "+a[:100])
    return s.replace(a,b,1)

def wire(s):
    s=once(s,'pub const MAX_WIRE:usize=65536;','''pub const MAX_WIRE:usize=65536;
pub const C3_NEW_CAPABILITY:&str="kouwen.c3.handoff-new.v1";
#[derive(Debug,Clone,PartialEq,Eq,Serialize)]
pub struct C3ResumeNew{
 pub binding:HandoffBinding,pub new_native_task_id:u64,pub new_task_ref_hash:String,
 pub new_revision:u64,pub authority_epoch:u64,pub request_hash:String,pub scope_hash:String,
 pub frame_seq:u32,pub frame_hash:String,
}
impl C3ResumeNew{
 pub fn valid(&self)->bool{
  let b=&self.binding;
  b.valid()&&positive(self.new_native_task_id)&&self.new_native_task_id!=b.native_task_id
   &&self.new_revision==1&&self.authority_epoch==b.authority_epoch&&self.scope_hash==b.scope_hash
   &&hex(&self.new_task_ref_hash)&&self.new_task_ref_hash!=b.task_ref_hash
   &&hex(&self.request_hash)&&self.request_hash!=b.old_request_hash&&self.frame_seq>0&&hex(&self.frame_hash)
 }
}
/// Parse the original TaskUpdated payload directly, not via Value (which
/// accepts duplicate nested fields). Other upstream event fields are retained
/// by the normal parser; only this private activation needs this extra check.
#[derive(Deserialize)]
struct C3TaskEventEnvelope{
 #[serde(rename="type")] kind:String,session:String,data:crate::protocol::TaskUpdated,
}
pub fn exact_c3_task_event(raw:&str,session:Option<&str>,expected:&crate::protocol::TaskUpdated)->bool{
 let Ok(e)=serde_json::from_str::<C3TaskEventEnvelope>(raw)else{return false};
 e.kind=="task.updated"&&Some(e.session.as_str())==session&&e.data==*expected
}''')
    s=once(s,'''         request_hash:String,scope_hash:String,frame_seq:u32,frame_hash:String},
}''','''         request_hash:String,scope_hash:String,frame_seq:u32,frame_hash:String},
 ResumeNew{v:u8,binding:HandoffBinding,new_native_task_id:u64,new_task_ref_hash:String,
       new_revision:u64,authority_epoch:u64,request_hash:String,scope_hash:String,frame_seq:u32,frame_hash:String},
}''')
    s=once(s,'''    && hex(request_hash)&&request_hash!=&binding.old_request_hash&&*frame_seq>0&&hex(frame_hash),
  }''','''    && hex(request_hash)&&request_hash!=&binding.old_request_hash&&*frame_seq>0&&hex(frame_hash),
   Self::ResumeNew{v,binding,new_native_task_id,new_task_ref_hash,new_revision,authority_epoch,
       request_hash,scope_hash,frame_seq,frame_hash}=>*v==1&&C3ResumeNew{
          binding:binding.clone(),new_native_task_id:*new_native_task_id,new_task_ref_hash:new_task_ref_hash.clone(),
          new_revision:*new_revision,authority_epoch:*authority_epoch,request_hash:request_hash.clone(),
          scope_hash:scope_hash.clone(),frame_seq:*frame_seq,frame_hash:frame_hash.clone()}.valid(),
  }''')
    return once(s,''' Rejected{v:u8,binding:HandoffBinding,stage:&'static str},''',''' ResumeNewPrepared{v:u8,#[serde(flatten)] request:C3ResumeNew},
 ResumeNewActivated{v:u8,#[serde(flatten)] request:C3ResumeNew},
 Rejected{v:u8,binding:HandoffBinding,stage:&'static str},''')

def core(s):
    s=once(s,'''    proved: bool,
    mode:Mode,''','''    proved: bool,
    c3_released:bool,
    mode:Mode,''')
    s=once(s,'''/// This ROI is an actual same-source local observation''','''/// Only hashes/identity of the original strict post-release frames. No
/// additional capture or stored JPEG; the native mapping must still be retained.
struct C3HandoffFrame{
    seq:u32,content_sha:String,scope_sha:String,capture_epoch:u64,layout_revision:u64,captured_mono_ns:u64,
}
/// This ROI is an actual same-source local observation''')
    s=once(s,'''    handoff_active_tasks:Vec<u64>,
    owner_verified:''','''    handoff_active_tasks:Vec<u64>,
    c3_handoff_new_pending:Option<crate::handoff_wire::C3ResumeNew>,
    c3_handoff_frames:VecDeque<C3HandoffFrame>,
    c3_seen_task_ids:std::collections::HashSet<u64>,
    owner_verified:''')
    s=once(s,'''            handoff_last_active:None,
            handoff_active_tasks:''','''            handoff_last_active:None,
            c3_handoff_new_pending:None,c3_handoff_frames:VecDeque::new(),c3_seen_task_ids:Default::default(),
            handoff_active_tasks:''')
    s=once(s,'''        if self.handoff_wire_supported() {capabilities.push(crate::handoff_wire::KIND.into());}''','''        if self.handoff_wire_supported() {capabilities.push(crate::handoff_wire::KIND.into());}
        if self.c3_handoff_new_capable(){capabilities.push(crate::handoff_wire::C3_NEW_CAPABILITY.into());}''')
    s=once(s,'''                let mut data=serde_json::to_value(&meta).map_err(|_|"frame geometry metadata")?;
                data["kouwen_geometry"]=side;''','''                // The engine FrameEpoch scope_hash is over these exact
                // original sidecar values + the authenticated old owner
                // generation. Verify it natively, rather than merely echoing.
                if self.cfg.c3_goal&&self.handoff_pause.as_ref().is_some_and(|p|p.proved&&p.c3_released)
                    &&signature.is_some()&&g.clock_ref.as_ref()==self.native_command_clock_ref.as_ref(){
                    if let (Some(b),Some(ns))=(self.handoff_wire_binding.as_ref(),g.captured_mono_ns){
                        // Lexically sorted keys match the engine canonical JSON
                        // digest (all strings are fixed ASCII native refs).
                        let epoch=json!({"capture_epoch":self.capture_epoch,"clock_ref":side["clock_ref"],
                            "owner_generation":b.owner_generation,"scope_ref":side["scope_ref"],"source_ref":side["source_ref"]});
                        self.c3_handoff_frames.push_back(C3HandoffFrame{
                            seq,content_sha:crate::owner::sha256_hex(&frame.jpeg),
                            scope_sha:crate::owner::sha256_hex(epoch.to_string().as_bytes()),
                            capture_epoch:self.capture_epoch,layout_revision:self.geometry_revision,captured_mono_ns:ns});
                        while self.c3_handoff_frames.len()>KEEP_FRAMES{self.c3_handoff_frames.pop_front();}
                    }
                }
                let mut data=serde_json::to_value(&meta).map_err(|_|"frame geometry metadata")?;
                data["kouwen_geometry"]=side;''')
    s=once(s,'''        self.handle(&event)?;
        Ok(Some(event))''','''        if self.cfg.c3_goal{
            if let BrainEvent::TaskUpdated(t)=&event{
                if !crate::handoff_wire::exact_c3_task_event(&text,self.session.as_deref(),t){
                    self.c3_cancel_new("resume_new_activate")?;
                    return Err("wrong native replacement task event".into())
                }
            }
        }
        self.handle(&event)?;
        Ok(Some(event))''')
    s=once(s,'''            BrainEvent::Commands(c) => {
                self.queue.extend''','''            BrainEvent::Commands(c) => {
                // Neither an old late command nor a premature new command
                // may survive a prepared, still-paused native goal change.
                if self.c3_handoff_new_pending.is_some(){self.c3_cancel_new("resume_new_activate")?;}
                self.queue.extend''')
    s=once(s,'''            BrainEvent::TaskUpdated(t)=>{
                if let Some(id)=t.task_id.as_u64().filter(|id|*id>0) {
                    if t.state=="active" {
                        self.handoff_last_active''','''            BrainEvent::TaskUpdated(t)=>{
                let id=t.task_id.as_u64().filter(|id|*id>0);
                if self.c3_handoff_new_pending.is_some()&&self.c3_handle_new_task(id,&t.state)?{
                    return Ok(())
                }
                if let Some(id)=id {
                    if t.state=="active" {
                        if self.cfg.c3_goal&&self.c3_seen_task_ids.len()<4096{self.c3_seen_task_ids.insert(id);}
                        self.handoff_last_active''')
    s=once(s,'''        self.last_handoff_seq=seq;
        self.handoff_pause=Some(HandoffPause{seq,id:id.to_owned(),frame_floor:self.seq,proved:false,''','''        self.last_handoff_seq=seq;
        self.c3_handoff_frames.clear();
        self.handoff_pause=Some(HandoffPause{seq,id:id.to_owned(),frame_floor:self.seq,proved:false,c3_released:false,''')
    s=once(s,'''        p.proved=status!=NativeReleaseStatus::Unknown;''','''        p.proved=status!=NativeReleaseStatus::Unknown;
        p.c3_released=status==NativeReleaseStatus::Released;''')
    s=once(s,'''            || self.release_is_unknown() || self.frames_held.is_some() {
            return Err("native handoff unavailable".into());''','''            || self.release_is_unknown() || self.frames_held.is_some() || self.c3_handoff_new_pending.is_some() {
            return Err("native handoff unavailable".into());''')
    s=once(s,'''        self.handoff_pause=None;
        Ok(())
    }
    fn interrupt_pending''','''        self.handoff_pause=None;
        self.c3_handoff_frames.clear();
        Ok(())
    }
    fn interrupt_pending''')
    s=once(s,'''        if let Some(p)=self.handoff_pause.as_mut(){p.proved=false;}
        self.handoff_last_active=None;''','''        if let Some(p)=self.handoff_pause.as_mut(){p.proved=false;p.c3_released=false;}
        self.c3_handoff_frames.clear();
        self.c3_handoff_new_pending=None;
        self.handoff_last_active=None;''')
    s=once(s,'''    fn handle_handoff_wire(&mut self,request:crate::handoff_wire::HandoffRequest)''','''    fn c3_handoff_new_capable(&self)->bool{
        self.c3_pointer_capable()&&self.handoff_wire_supported()
    }
    /// Native view of the exact post-release frame and frozen old lane.
    /// The original authenticated engine remains the task/revision authority.
    fn c3_handoff_new_current(&self,r:&crate::handoff_wire::C3ResumeNew)->bool{
        let Some(p)=self.handoff_pause.as_ref()else{return false};
        let Some(f)=self.c3_handoff_frames.iter().find(|f|f.seq==r.frame_seq)else{return false};
        let Some(clock)=self.b.capture.owner_command_clock().filter(|c|c.valid())else{return false};
        r.valid()&&self.c3_handoff_new_capable()&&self.owner_verified&&!self.stopped
            &&p.proved&&p.c3_released&&p.seq==r.binding.handoff_seq&&p.id==r.binding.handoff_id
            &&self.handoff_wire_binding.as_ref()==Some(&r.binding)
            &&self.handoff_wire_generation==Some(r.binding.owner_generation)
            &&self.handoff_last_active==Some(r.binding.native_task_id)&&self.handoff_active_tasks.is_empty()
            &&self.c3_seen_task_ids.len()<4096&&!self.c3_seen_task_ids.contains(&r.new_native_task_id)
            &&self.queue.is_empty()&&self.wake.is_none()&&self.b.input.held().is_empty()&&!self.release_is_unknown()
            &&self.frames_held.is_none()&&self.guard.tripped().is_none()
            &&self.cfg.mode==p.mode&&self.cfg.scope==p.scope&&self.cfg.drive_consent==p.drive_consent
            &&self.selected_display_witness_current()==self.native_display_signature
            &&self.native_detail_main_geometry_seq.is_some()&&self.native_detail_main_geometry_seq==self.native_frame_seq()
            &&r.frame_seq>p.frame_floor&&self.frames.iter().any(|(seq,_)|*seq==r.frame_seq)
            &&f.capture_epoch==self.capture_epoch&&f.layout_revision==self.geometry_revision
            &&self.geometry_key.as_ref().is_some_and(|g|g.scope==self.cfg.scope&&g.hide==self.cfg.hide_password_managers
                &&self.b.capture.display_bounds(g.display)==Some(g.region))
            &&f.scope_sha==r.scope_hash&&f.content_sha==r.frame_hash
            &&self.native_command_clock_ref.as_ref()==Some(&clock.clock_ref)
            &&clock.mono_ns.checked_sub(f.captured_mono_ns).is_some_and(|age|age<=3_000_000_000)
    }
    fn c3_invalidate_new(&mut self){
        if let Some(p)=self.handoff_pause.as_mut(){p.proved=false;p.c3_released=false;}
        self.c3_handoff_frames.clear();self.c3_handoff_new_pending=None;
    }
    fn c3_cancel_new(&mut self,stage:&'static str)->Result<(),String>{
        let pending=self.c3_handoff_new_pending.take();
        self.c3_invalidate_new();
        if let Some(r)=pending{
            self.send(crate::handoff_wire::KIND,&crate::handoff_wire::HandoffReply::Rejected{v:1,binding:r.binding,stage})?;
        }
        Ok(())
    }
    /// Returns true when the pending replacement owns (or rejects) this
    /// event. Old task inactive updates are harmless until the new activation.
    fn c3_handle_new_task(&mut self,id:Option<u64>,state:&str)->Result<bool,String>{
        use crate::handoff_wire::{HandoffReply as Rep,KIND};
        let Some(r)=self.c3_handoff_new_pending.take()else{return Ok(false)};
        if state!="active"&&id!=Some(r.new_native_task_id){
            self.c3_handoff_new_pending=Some(r);return Ok(false)
        }
        if state!="active"||id!=Some(r.new_native_task_id)||self.poll_user()?!=Decision::Ignore
            ||!self.c3_handoff_new_current(&r)
            ||self.resume_owner_actions_checked(r.binding.handoff_seq,&r.binding.handoff_id,r.frame_seq).is_err(){
            self.c3_invalidate_new();
            self.send(KIND,&Rep::Rejected{v:1,binding:r.binding,stage:"resume_new_activate"})?;
            return Ok(true)
        }
        // Actual matching original native task is active before the second
        // exact acknowledgement. The old task cannot resume this ticket.
        self.handoff_wire_binding=None;
        self.handoff_last_active=Some(r.new_native_task_id);
        self.handoff_active_tasks.push(r.new_native_task_id);
        self.c3_seen_task_ids.insert(r.new_native_task_id);
        if let Err(e)=self.send(KIND,&Rep::ResumeNewActivated{v:1,request:r}){
            let _=self.stop_owner();return Err(e)
        }
        Ok(true)
    }
    fn handle_handoff_wire(&mut self,request:crate::handoff_wire::HandoffRequest)''')
    s=once(s,'''            Req::Resume{binding,next_revision,authority_epoch,request_hash,scope_hash,frame_seq,frame_hash,..}=>{
                if self.handoff_wire_binding''','''            Req::Resume{binding,next_revision,authority_epoch,request_hash,scope_hash,frame_seq,frame_hash,..}=>{
                if self.c3_handoff_new_pending.is_some(){self.c3_cancel_new("resume_new_activate")?;}
                if self.handoff_wire_binding''')
    s=once(s,'''                    request_hash,scope_hash,frame_seq,frame_hash})
            }
        }
    }

    /// `client.state`''','''                    request_hash,scope_hash,frame_seq,frame_hash})
            }
            Req::ResumeNew{binding,new_native_task_id,new_task_ref_hash,new_revision,authority_epoch,
                    request_hash,scope_hash,frame_seq,frame_hash,..}=>{
                let r=crate::handoff_wire::C3ResumeNew{binding,new_native_task_id,new_task_ref_hash,new_revision,
                    authority_epoch,request_hash,scope_hash,frame_seq,frame_hash};
                if self.c3_handoff_new_pending.is_some(){
                    self.c3_cancel_new("resume_new_activate")?;
                    return self.send(KIND,&Rep::Rejected{v:1,binding:r.binding,stage:"resume_new"});
                }
                if !self.c3_handoff_new_capable()||self.poll_user()?!=Decision::Ignore||!self.c3_handoff_new_current(&r){
                    // A valid C3 release ticket is one attempt, not iterative
                    // guesses at native identity or a replacement frame.
                    if self.cfg.c3_goal&&self.handoff_wire_binding.as_ref()==Some(&r.binding){self.c3_invalidate_new();}
                    return self.send(KIND,&Rep::Rejected{v:1,binding:r.binding,stage:"resume_new"});
                }
                self.c3_handoff_new_pending=Some(r.clone());
                // Deliberately still paused after this first acknowledgement.
                self.send(KIND,&Rep::ResumeNewPrepared{v:1,request:r})
            }
        }
    }

    /// `client.state`''')
    return s

def prepare_c3_handoff_new(stage:Path):
    src=stage/"clients/core/src"
    for path,fn in ((src/"handoff_wire.rs",wire),(src/"session.rs",core)):
        path.write_text(fn(path.read_text()))
    tests=stage/"clients/core/tests"
    (tests/"kouwen_c3_handoff_new.rs").write_text(Path(__file__).with_name("test_c3_handoff_new.rs").read_text())
