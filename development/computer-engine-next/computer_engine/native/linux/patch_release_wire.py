"""Wire the strict Linux release method to the existing authenticated Brain WS."""
from pathlib import Path
def once(s,a,b):
    if s.count(a)!=1:raise ValueError(f"strict handoff wire anchor: {a[:120]}")
    return s.replace(a,b,1)
def patch_session(s):
    s=once(s,"    handoff_pause: Option<HandoffPause>,","""    handoff_pause: Option<HandoffPause>,
    handoff_wire_binding:Option<crate::handoff_wire::HandoffBinding>,
    handoff_wire_generation:Option<u64>,
    handoff_last_active:Option<u64>,
    handoff_active_tasks:Vec<u64>,""")
    s=once(s,"            handoff_pause: None,","""            handoff_pause: None,
            handoff_wire_binding:None,
            handoff_wire_generation:None,
            handoff_last_active:None,
            handoff_active_tasks:Vec::new(),""")
    s=once(s,"    frame_floor: u32,\n    proved: bool,","""    frame_floor: u32,
    proved: bool,
    mode:Mode,
    scope:CaptureScope,
    drive_consent:bool,""")
    s=once(s,"        let mut capabilities = vec![CAPABILITIES[0].to_string()];","""        let mut capabilities = vec![CAPABILITIES[0].to_string()];
        if self.handoff_wire_supported() {capabilities.push(crate::handoff_wire::KIND.into());}""")
    s=once(s,"        let event = BrainEvent::parse(&text)?;","""        let event = match BrainEvent::parse(&text){
            Ok(event)=>event,
            Err(original)=>{
                // Unrecognized upstream event only: strict typed raw JSON
                // parser rejects duplicate keys, other kinds or extra fields.
                let envelope=match crate::handoff_wire::HandoffEnvelope::parse(&text){
                    Ok(envelope)=>envelope,Err(_)=>return Err(original),
                };
                if self.session.as_deref()!=Some(envelope.session.as_str()) {
                    return Err("native handoff wrong owner session".into())
                }
                self.handle_handoff_wire(envelope.data)?;
                // Private original Brain/native receipt, not a UI command.
                return Ok(None);
            }
        };""")
    s=once(s,"            BrainEvent::TaskUpdated(_) | BrainEvent::Other(_) => {}","""            BrainEvent::TaskUpdated(t)=>{
                if let Some(id)=t.task_id.as_u64().filter(|id|*id>0) {
                    if t.state=="active" {
                        self.handoff_last_active=Some(id);
                        if !self.handoff_active_tasks.contains(&id){self.handoff_active_tasks.push(id);}
                    } else {self.handoff_active_tasks.retain(|old|*old!=id);}
                }
            }
            BrainEvent::Other(_) => {}""")
    s=once(s,"""    pub fn interrupt_owner_actions_checked(&mut self, seq:u64, id:&str) -> Result<NativeReleaseReceipt,String> {
        self.poll_user()?;""","""    pub fn interrupt_owner_actions_checked(&mut self, seq:u64, id:&str) -> Result<NativeReleaseReceipt,String> {
        self.interrupt_owner_actions_checked_inner(seq,id,None)
    }
    fn interrupt_owner_actions_checked_inner(&mut self,seq:u64,id:&str,
        wire:Option<&crate::handoff_wire::HandoffBinding>)->Result<NativeReleaseReceipt,String>{
        if self.poll_user()?!=Decision::Ignore{return Err("native handoff interrupted".into())}""")
    s=once(s,"self.handoff_pause=Some(HandoffPause{seq,id:id.to_owned(),frame_floor:self.seq,proved:false});","""self.handoff_pause=Some(HandoffPause{seq,id:id.to_owned(),frame_floor:self.seq,proved:false,
            mode:self.cfg.mode,scope:self.cfg.scope.clone(),drive_consent:self.cfg.drive_consent});""")
    s=once(s,"self.interrupt_pending_result(NackScope::UserInput)?;","self.interrupt_pending_result(NackScope::UserInput,wire)?;")
    s=once(s,"""        if !p.proved || p.seq!=seq || p.id!=id || frame_seq<=p.frame_floor
            || !self.frames.iter().any(|(s,_)|*s==frame_seq) {""","""        if !p.proved || p.seq!=seq || p.id!=id || frame_seq<=p.frame_floor
            || self.cfg.mode!=p.mode || self.cfg.scope!=p.scope || self.cfg.drive_consent!=p.drive_consent
            || self.guard.tripped().is_some()
            || !self.frames.iter().any(|(s,_)|*s==frame_seq) {""")
    s=once(s,"self.interrupt_pending_result(scope).map(|_|())","""// This is an independent actual user/legacy interrupt, not the
        // checked wire's own receipt. It must never allow a later resume.
        if let Some(p)=self.handoff_pause.as_mut(){p.proved=false;}
        self.handoff_last_active=None;
        self.interrupt_pending_result(scope,None).map(|_|())""")
    s=once(s,"""    fn interrupt_pending_result(&mut self, scope:NackScope) -> Result<(NativeReleaseStatus,Vec<String>,Vec<String>,f64),String> {""","""    fn interrupt_pending_result(&mut self, scope:NackScope, wire:Option<&crate::handoff_wire::HandoffBinding>) -> Result<(NativeReleaseStatus,Vec<String>,Vec<String>,f64),String> {""")
    s=once(s,"        self.send(ev::INPUT_NACK, &nack)?;","""        if let Some(tag)=wire{
            // Legacy user Stop NACK remains unchanged. Only this exact checked
            // release's own NACK is marked; a real poll_user Stop is never
            // swallowed by treating the next arbitrary NACK as a handoff.
            let mut data=serde_json::to_value(&nack).map_err(|_|"invalid native handoff nack")?;
            data["kouwen_handoff"]=serde_json::to_value(tag).map_err(|_|"invalid native handoff binding")?;
            self.send(ev::INPUT_NACK,&data)?;
        }else{self.send(ev::INPUT_NACK, &nack)?;}""")
    s=once(s,"    /// "+chr(96)+"client.state"+chr(96)+" with the pointer and held keys.","""    fn handoff_wire_supported(&self)->bool{
        self.cfg.platform.as_deref()==Some("linux") && self.cfg.mode==Mode::Drive
          && self.cfg.drive_consent && self.b.input.release_receipt_supported()
          && self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32)
    }
    fn handle_handoff_wire(&mut self,request:crate::handoff_wire::HandoffRequest)->Result<(),String>{
        use crate::handoff_wire::{HandoffRequest as Req,HandoffReply as Rep,KIND};
        if !self.owner_verified||self.stopped||!self.handoff_wire_supported() {
            return Err("strict handoff owner not available".into());
        }
        match request{
            Req::Release{binding,..}=>{
                // The authenticated Brain owns Host task/revision mapping.
                // This original native Client additionally knows the sole
                // actual active/last-active native task (not a UI argument).
                if self.handoff_wire_binding.is_some()
                    || self.handoff_wire_generation.is_some_and(|g|g!=binding.owner_generation)
                    || self.handoff_last_active!=Some(binding.native_task_id)
                    || self.handoff_active_tasks.iter().any(|id|*id!=binding.native_task_id)
                    || self.handoff_pause.is_some() || binding.handoff_seq<=self.last_handoff_seq {
                    return self.send(KIND,&Rep::Rejected{v:1,binding,stage:"release"});
                }
                self.handoff_wire_generation=Some(binding.owner_generation);
                self.handoff_wire_binding=Some(binding.clone());
                // Err means the original transport may have failed or Stop
                // raced; there is no successful release receipt to invent.
                let receipt=self.interrupt_owner_actions_checked_inner(binding.handoff_seq,&binding.handoff_id,Some(&binding))?;
                self.send(KIND,&Rep::ReleaseReceipt{v:1,binding,receipt})
            }
            Req::Resume{binding,next_revision,authority_epoch,request_hash,scope_hash,frame_seq,frame_hash,..}=>{
                if self.handoff_wire_binding.as_ref()!=Some(&binding)
                    || self.handoff_last_active!=Some(binding.native_task_id) || !self.handoff_active_tasks.is_empty()
                    || self.resume_owner_actions_checked(binding.handoff_seq,&binding.handoff_id,frame_seq).is_err() {
                    return self.send(KIND,&Rep::Rejected{v:1,binding,stage:"resume"});
                }
                self.handoff_wire_binding=None;
                // This receipt acknowledges unlocking the native handoff
                // lane, not action execution or a new authorization.
                self.send(KIND,&Rep::ResumeReceipt{v:1,binding,next_revision,authority_epoch,
                    request_hash,scope_hash,frame_seq,frame_hash})
            }
        }
    }

    /// `client.state` with the pointer and held keys.""")
    return s

def prepare_release_wire(stage):
    stage=Path(stage).resolve();core=stage/"clients/core"
    p=core/"src/session.rs";lib=core/"src/lib.rs";wire=core/"src/handoff_wire.rs"
    test=core/"tests/kouwen_handoff_wire.rs"
    if wire.exists() or test.exists():raise FileExistsError(wire)
    source=patch_session(p.read_text())
    library=once(lib.read_text(),"pub mod backend;","pub mod backend;\npub mod handoff_wire;")
    p.write_text(source);lib.write_text(library)
    base=Path(__file__).resolve().parent
    wire.write_text((base/"handoff_wire.rs").read_text())
    test.write_text((base/"test_handoff_wire.rs").read_text())
