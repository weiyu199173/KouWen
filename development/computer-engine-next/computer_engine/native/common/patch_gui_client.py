"""Common native GUI support for the existing verified Client, on staged copies only."""
from pathlib import Path
from .patch_owner_client import PRISTINE

def replace(path,old,new):
    text=path.read_text()
    if text.count(old)!=1:raise ValueError(f"{path}: expected exactly one matching anchor")
    path.write_text(text.replace(old,new,1))

def patch_gui_client(core):
    core=Path(core).resolve()
    if core==PRISTINE.resolve() or core.is_relative_to(PRISTINE.resolve()):raise ValueError("Never patch pristine upstream")
    core=core/"src/session.rs"
    if "pub fn stop_owner(" not in core.read_text() or "native_effects:" not in core.read_text():raise ValueError("apply common owner first")
    replace(core,'    owner_verified: bool,','    owner_verified: bool,\n    local_stop: Option<Box<dyn Fn()->bool>>,')
    replace(core,'            owner_verified: false,','            owner_verified: false,\n            local_stop: None,')
    replace(core,'    pub fn set_user_monitor(&mut self, monitor: UserMonitor) {','''    /// Local app Stop signal, checked before each command. Never fake an OS key.
    pub fn set_local_stop(&mut self, stop:Box<dyn Fn()->bool>){self.local_stop=Some(stop);}
    pub fn set_user_monitor(&mut self, monitor: UserMonitor) {''')
    # Upstream requests one exact confirmation. Surface it to the real GUI;
    # never replace it with a blanket ConfirmPolicy::Approve or new gate.
    replace(core,'    local_stop: Option<Box<dyn Fn()->bool>>,','''    local_stop: Option<Box<dyn Fn()->bool>>,
    gui_confirmations: Option<std::collections::HashMap<String,Instant>>,
''')
    replace(core,'            local_stop: None,','            local_stop: None,\n            gui_confirmations: None,')
    replace(core,'    pub fn set_local_stop(&mut self, stop:Box<dyn Fn()->bool>){self.local_stop=Some(stop);}','''    pub fn set_local_stop(&mut self, stop:Box<dyn Fn()->bool>){self.local_stop=Some(stop);}
    pub fn enable_gui_confirmations(&mut self){if self.owner_verified&&!self.stopped{self.gui_confirmations=Some(Default::default());}}
    pub fn has_gui_confirmation(&self,id:&str)->bool{
        self.gui_confirmations.as_ref().and_then(|p|p.get(id)).is_some_and(|due|Instant::now()<*due)
    }
    pub fn send_gui_confirmation(&mut self,id:&str,approved:bool)->Result<(),String>{
        if self.stopped||!self.owner_verified{return Err("owner stopped or unverified".into())}
        let Some(due)=self.gui_confirmations.as_mut().and_then(|p|p.remove(id))else{return Err("confirmation not pending".into())};
        if Instant::now()>=due{return Err("confirmation expired".into())}
        self.send(ev::CONFIRM_REPLY,&ConfirmReply{confirm_id:id.to_string(),approved})
    }
    pub fn take_refusal_hints(&mut self)->Vec<String>{self.refusals.drain(..).map(|r|format!("{}: {}",r.cmd_id,r.hint)).collect()}
''')
    replace(core,'            BrainEvent::ConfirmRequest(r) => {\n                let approved =','''            BrainEvent::ConfirmRequest(r) => {
                if !self.stopped&&self.owner_verified&&let Some(pending)=self.gui_confirmations.as_mut(){
                    pending.retain(|_,due|*due>Instant::now());
                    if let Some(due)=Duration::try_from_secs_f64(r.countdown_s).ok().and_then(|d|Instant::now().checked_add(d)){
                        if due>Instant::now(){pending.entry(r.confirm_id.clone()).or_insert(due);return Ok(())}
                    }
                }
                let approved =''')
    replace(core,'        let released = self.release_input();\n        if let Some(effects)=self.native_effects.as_mut(){','''        let released = self.release_input();
        if let Some(pending)=self.gui_confirmations.as_mut(){pending.clear();}
        if let Some(effects)=self.native_effects.as_mut(){''')
    replace(core,'        self.interrupt_pending(scope)?;\n        Ok(d)','''        self.interrupt_pending(scope)?;
        // An actual Esc clears drawings even when it interrupted active input;
        // release first and send the original draw.event, no other user action
        // should erase the board (the upstream Mac behavior).
        if d!=Decision::KillAll&&matches!(e.kind,safety::UserEventKind::KeyDown{escape:true})&&e.tag!=safety::EVENT_TAG{self.user_clear_native_drawings()?;}
        Ok(d)''')
    replace(core,'    pub fn poll_user(&mut self) -> Result<Decision, String> {','''    pub fn poll_user(&mut self) -> Result<Decision, String> {
        if self.local_stop.as_ref().is_some_and(|f|f()){
            self.stop_owner()?;
            return Ok(Decision::KillAll);
        }''')
    # A Stop during capture may not send that late frame after the action ended.
    replace(core,'        let frame = self.b.capture.grab(display, &plan)?;','''        let frame = self.b.capture.grab(display, &plan)?;
        if self.local_stop.as_ref().is_some_and(|f|f()){
            self.stop_owner()?;
            return Ok(false);
        }''')
