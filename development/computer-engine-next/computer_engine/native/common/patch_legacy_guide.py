"""Preserve upstream immediate ink schema and UI-only guide point on the same Client."""
from pathlib import Path
from .patch_owner_client import PRISTINE
from .patch_gui_client import replace

def patch_legacy_guide(core):
    core=Path(core).resolve()
    if core==PRISTINE.resolve() or core.is_relative_to(PRISTINE.resolve()):
        raise ValueError("Never modify pristine upstream")
    p=core/"src/session.rs"
    if "owner_verified: bool" not in p.read_text():
        raise ValueError("apply common owner first")
    replace(p,"pub trait NativeEffects {",'''#[derive(Clone,Debug,PartialEq,serde::Serialize)]
pub struct GuideTarget {
    pub x:f64,
    pub y:f64,
    pub frame_seq:u32,
    pub label:Option<String>,
}
pub trait NativeEffects {
    fn legacy_ink(&mut self,_event:&crate::protocol::brain::InkDraw)->Result<(),String>{Err("legacy ink unavailable".into())}
    fn take_guide_targets(&mut self)->Vec<GuideTarget>{Vec::new()}''')
    replace(p,"    fn flush_native_draw_events(&mut self)->Result<(),String>{",'''    /// Actual last transmitted frame sequence; never invent a source frame.
    pub fn native_frame_seq(&self)->Option<u32>{
        if self.stopped||self.frames_held.is_some(){return None}
        self.frames.back().map(|(seq,_)|*seq)
    }
    pub fn take_guide_targets(&mut self)->Vec<GuideTarget>{
        if self.stopped{return Vec::new()}
        self.native_effects.as_mut().map(|e|e.take_guide_targets()).unwrap_or_default()
    }
    fn flush_native_draw_events(&mut self)->Result<(),String>{''')
    replace(p,"        let event = BrainEvent::parse(&text)?;\n        self.handle(&event)?;",'''        let event = BrainEvent::parse(&text)?;
        // Upstream Other loses the payload. Decode only the original typed
        // InkDraw here, with the same owner and current scope/frame. Immediate
        // legacy event has no command identity: no synthetic command result.
        if matches!(&event,BrainEvent::Other(kind) if kind==ev::INK_DRAW){
            let env:crate::protocol::Envelope=serde_json::from_str(&text).map_err(|e|e.to_string())?;
            if self.owner_verified&&!self.stopped&&self.cfg.mode!=Mode::DryRun&&env.session==self.session {
                if let Some(effects)=self.native_effects.as_mut(){
                    let parsed=serde_json::from_value::<crate::protocol::brain::InkDraw>(env.data);
                    let result=parsed.map_err(|_|"invalid ink.draw".to_string()).and_then(|ink|effects.legacy_ink(&ink));
                    if let Err(why)=result{self.log.push(format!("legacy ink: {}",crate::typed::without_typed_text(&why)));}
                }
            }
        }
        self.handle(&event)?;''')
