"""Compose Windows-only persistent owner stage after common speech/Stop.
Prerequisites: prepare_owner_stage.py and common/patch_owner_client.py run on
one isolated stage. Never apply to pristine source.
"""
from pathlib import Path
import sys
from prepare_owner_stage import replace,ROOT

def prepare(stage:Path):
    stage=stage.resolve();base=stage/'upstream/freefall/clients'
    if base.resolve()==(ROOT/'upstream/freefall/clients').resolve():raise ValueError('never modify pristine upstream')
    core=base/'core/src/session.rs';monitor=base/'windows/src/win/monitor.rs';input=base/'windows/src/win/input.rs'
    if 'pub fn stop_owner(' not in core.read_text() or 'native_effects:' not in core.read_text():raise ValueError('apply stage and common first')
    replace(core,'    owner_verified: bool,','    owner_verified: bool,\n    local_stop: Option<Box<dyn Fn()->bool>>,')
    replace(core,'            owner_verified: false,','            owner_verified: false,\n            local_stop: None,')
    replace(core,'    pub fn set_user_monitor(&mut self, monitor: UserMonitor) {','''    /// Local app Stop signal, checked before each command. Never fake an OS key.
    pub fn set_local_stop(&mut self, stop:Box<dyn Fn()->bool>){self.local_stop=Some(stop);}
    pub fn set_user_monitor(&mut self, monitor: UserMonitor) {''')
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
    replace(monitor,'pub fn user_input_count() -> u64 {','''thread_local! {
    static LOCAL_STOP: std::cell::RefCell<Option<Arc<AtomicBool>>> = const {std::cell::RefCell::new(None)};
}
/// Bound only on the owner thread performing the native action, not the
/// OS hook worker; a local Stop does not synthesize or count a user key.
pub fn set_local_stop(stop:Option<Arc<AtomicBool>>){LOCAL_STOP.with(|slot|*slot.borrow_mut()=stop);}
pub fn local_stop_requested()->bool{LOCAL_STOP.with(|slot|slot.borrow().as_ref().is_some_and(|s|s.load(Ordering::Acquire)))}
pub fn user_input_count() -> u64 {
    if local_stop_requested(){return u64::MAX;}''')
    replace(input,'        match mode {\n            Mode::Background => {','''        if monitor::local_stop_requested(){return Err("owner stopped before native post".into());}
        match mode {
            Mode::Background => {''')
if __name__=='__main__':prepare(Path(sys.argv[1]))
