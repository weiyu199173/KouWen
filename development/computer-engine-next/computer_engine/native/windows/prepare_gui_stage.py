"""Compose Windows-only persistent owner stage after common speech/Stop.
Prerequisites: prepare_owner_stage.py and common/patch_owner_client.py run on
one isolated stage. Never apply to pristine source.
"""
from pathlib import Path
import sys,shutil
from prepare_owner_stage import replace,ROOT

def prepare(stage:Path):
    stage=stage.resolve();base=stage/'upstream/freefall/clients'
    if base.resolve()==(ROOT/'upstream/freefall/clients').resolve():raise ValueError('never modify pristine upstream')
    core=base/'core/src/session.rs';monitor=base/'windows/src/win/monitor.rs';input=base/'windows/src/win/input.rs'
    if 'pub fn stop_owner(' not in core.read_text() or 'native_effects:' not in core.read_text():raise ValueError('apply stage and common first')
    replace(base/'core/src/privacy.rs','pub(crate) fn private_display(','pub fn private_display(')
    sys.path.insert(0,str(ROOT))
    from computer_engine.native.common.patch_gui_client import patch_gui_client
    patch_gui_client(base/"core")
    from computer_engine.native.common.patch_legacy_guide import patch_legacy_guide
    patch_legacy_guide(base/"core")
    # Core's explicit activate bit is for Background. In Drive the original
    # open contract itself brings an app forward, including bound targets.
    replace(core,"return self.open(target,c.activate==Some(true));","return self.open(target,self.cfg.mode==Mode::Drive||c.activate==Some(true));")
    from computer_engine.native.common.patch_draw_capability import patch_draw_capability
    patch_draw_capability(base/"core")
    # Original Swift WireCommand.Picture (server sends a crop from the
    # selected frame), staged Windows only. No screen recapture/history.
    protocol=base/"protocol/src/lib.rs"
    replace(protocol,"#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]\npub struct WireCommand {",'''
#[derive(Serialize, Deserialize, Clone, PartialEq)]
pub struct Picture {
    pub png:String,
    #[serde(default)]pub width:Option<u32>,
    #[serde(default)]pub height:Option<u32>,
}
impl std::fmt::Debug for Picture {
    fn fmt(&self,f:&mut std::fmt::Formatter<'_>)->std::fmt::Result {
        f.debug_struct("Picture").field("png",&"<not logged>").field("width",&self.width).field("height",&self.height).finish()
    }
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub struct WireCommand {''')
    replace(protocol,"    pub cmd_id: String,\n    pub line: String,","    pub cmd_id: String,\n    pub line: String,\n    #[serde(default,skip_serializing_if=\"Option::is_none\")]pub image:Option<Picture>,")
    replace(core,"pub trait NativeEffects {","pub trait NativeEffects {\n    fn copy_picture(&mut self,_:&WireCommand,_:[u32;2],_:bool)->Result<Value,String>{Err(\"native clipboard unavailable\".into())}")
    replace(core,"        if self.native_effects.as_ref().is_some_and(|e|e.supports_draw(c)){",'''        if c.line.split_whitespace().next()==Some("copy"){
            safety::check_mode(self.cfg.mode,c.mode,self.cfg.drive_consent,self.binding().is_some())?;
            let seq=c.frame_seq.or(c.seq).ok_or("no_frame_mapping")?;
            let size=self.frames.iter().find(|(s,_)|*s==seq).map(|(_,mapping)|mapping.frame).ok_or("no_frame_mapping")?;
            let effects=self.native_effects.as_mut().ok_or("native clipboard unavailable")?;
            return effects.copy_picture(c,size,self.cfg.mode==Mode::DryRun);
        }
        if self.native_effects.as_ref().is_some_and(|e|e.supports_draw(c)){''')
    shutil.copy2(ROOT/"computer_engine/native/common/app_wire.rs",base/"core/src/app_wire.rs")
    replace(base/"core/src/lib.rs","pub mod backend;","pub mod backend;\npub mod app_wire;")
    replace(monitor,'/// The user-input count; `u64::MAX` once the active monitor\'s hooks are lost\n/// (Esc twice can no longer be seen, so typing stops).\npub fn user_input_count() -> u64 {','''thread_local! {
    static LOCAL_STOP: std::cell::RefCell<Option<Arc<AtomicBool>>> = const {std::cell::RefCell::new(None)};
}
/// Bound only on the owner thread performing the native action, not the
/// OS hook worker; a local Stop does not synthesize or count a user key.
pub fn set_local_stop(stop:Option<Arc<AtomicBool>>){LOCAL_STOP.with(|slot|*slot.borrow_mut()=stop);}
pub fn local_stop_requested()->bool{LOCAL_STOP.with(|slot|slot.borrow().as_ref().is_some_and(|s|s.load(Ordering::Acquire)))}
/// The user-input count; `u64::MAX` after local Stop or lost hooks.
pub fn user_input_count() -> u64 {
    if local_stop_requested(){return u64::MAX;}''')
    replace(input,'        match mode {\n            Mode::Background => {','''        if monitor::local_stop_requested(){return Err("owner stopped before native post".into());}
        match mode {
            Mode::Background => {''')
if __name__=='__main__':prepare(Path(sys.argv[1]))
