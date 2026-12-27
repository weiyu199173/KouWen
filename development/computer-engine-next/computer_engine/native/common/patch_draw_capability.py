"""One shared original protocol draw availability advertisement, staged copies only."""
from pathlib import Path
from .patch_gui_client import replace
from .patch_owner_client import PRISTINE

def patch_draw_capability(core):
    core=Path(core).resolve()
    if core==PRISTINE.resolve() or core.is_relative_to(PRISTINE.resolve()):raise ValueError("never modify pristine upstream")
    core=core/"src/session.rs"
    # Advertise only the renderer instance actually established locally before
    # session.create. This does not attach effects or enable capture before
    # the original owner proof/disclosure path. draw.visible stays unadvertised.
    replace(core,"pub trait NativeEffects {","pub trait NativeEffects {\n    fn drawing_available(&self)->bool{false}")
    replace(core,"    native_effects: Option<Box<dyn NativeEffects>>,","    native_effects: Option<Box<dyn NativeEffects>>,\n    native_draw_capable: bool,")
    replace(core,"            native_effects: None,","            native_effects: None,\n            native_draw_capable: false,")
    replace(core,"    pub fn set_native_effects(&mut self,effects:Box<dyn NativeEffects>)","    pub fn set_native_draw_capability(&mut self,effects:&dyn NativeEffects){self.native_draw_capable=self.cfg.owner_token.as_ref().is_some_and(|t|!t.trim().is_empty())&&self.cfg.mode!=Mode::DryRun&&effects.drawing_available();}\n    pub fn set_native_effects(&mut self,effects:Box<dyn NativeEffects>)")
    replace(core,"        let mut capabilities = vec![CAPABILITIES[0].to_string()];","        let mut capabilities = vec![CAPABILITIES[0].to_string()];\n        if self.native_draw_capable{capabilities.push(\"draw\".into());}")
