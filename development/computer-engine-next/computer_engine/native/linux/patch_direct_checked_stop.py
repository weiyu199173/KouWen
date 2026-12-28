"""Actual final release evidence for the explicit direct owner."""
from pathlib import Path
def stop_core(s):
 anchor='''    fn input_blocked(&self) -> bool {'''
 assert s.count(anchor)==1
 return s.replace(anchor,'''    /// Verified final direct-owner Stop evidence. Legacy stop_owner
    /// intentionally keeps its old return, which can discard an unknown
    /// release status to send the NACK. Never treat that as physical release.
    pub fn native_final_release_known(&self)->bool{
        self.stopped && !self.release_is_unknown() && self.b.input.held().is_empty()
            && (self.cfg.mode.posts_nothing() || self.b.input.native_input_never_held()
                || self.b.input.release_receipt_supported())
    }
'''+anchor,1)
def stop_owner(s):
 anchor=''' pub fn stop(mut self)->Result<(),String>{self.client.stop_owner()}'''
 assert s.count(anchor)==1
 return s.replace(anchor,anchor+'''
 /// Explicit actual direct owner: emit Stopped / normal native exit only
 /// after the original input backend establishes physical release.
 pub fn stop_verified(mut self)->Result<(),String>{
  self.client.stop_owner()?;
  if !self.client.native_final_release_known(){return Err("native_input_release_unknown".into())}
  Ok(())
 }
''',1)
def stop_pipe(s):
 anchor=''' owner.stop()?;
 emit(&events,&stop,UiEvent::Stopped);Ok(())'''
 assert s.count(anchor)==1
 return s.replace(anchor,''' if direct{owner.stop_verified()?;}else{owner.stop()?;}
 emit(&events,&stop,UiEvent::Stopped);Ok(())''',1)

def prepare_direct_checked_stop(stage):
 stage=Path(stage).resolve()
 changes={"clients/core/src/session.rs":stop_core,"clients/linux/src/owner_runtime.rs":stop_owner,"clients/linux/src/owner_pipe.rs":stop_pipe}
 output={stage/p:fn((stage/p).read_text()) for p,fn in changes.items()}
 for p,source in output.items():p.write_text(source)
