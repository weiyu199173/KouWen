"""Materialize a Windows-only build copy from the exact audited upstream SHA.

The pristine upstream trees stay byte-identical. No target except this Windows
candidate is affected. Existing owner proof, consent, capture, mode and input
release code remain authoritative; hooks are deliberately optional.
"""
from pathlib import Path
import shutil, subprocess, sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
UP=ROOT/'upstream'/'freefall'
EXPECTED='9c899c04a16f013cac4e5ec325580dcf4c4253e4'
def replace(path,old,new):
    data=path.read_text()
    if data.count(old)!=1:raise RuntimeError(f'{path}: expected one exact hunk')
    path.write_text(data.replace(old,new))
def prepare(dest):
    if (subprocess.check_output(['git','-C',str(UP),'rev-parse','HEAD'],text=True).strip()!=EXPECTED or
        subprocess.check_output(['git','-C',str(UP),'status','--porcelain','--untracked-files=no'],text=True).strip()):
        raise RuntimeError('Wrong or altered upstream source')
    if dest.exists():raise FileExistsError(dest)
    target=dest/'computer_engine'/'native'/'windows'
    source=dest/'upstream'/'freefall'
    shutil.copytree(HERE,target,ignore=shutil.ignore_patterns('target','__pycache__'))
    shutil.copytree(UP/'clients',source/'clients',ignore=shutil.ignore_patterns('target'))
    # Core dependencies use relative proto fixtures/README paths only for
    # upstream tests; stage the exact files when present.
    for folder in ['protocol']:
        if (UP/folder).is_dir():shutil.copytree(UP/folder,source/folder)
    for name in ['LICENSE','README.md']:
        if (UP/name).is_file():shutil.copy2(UP/name,source/name)
    session=source/'clients/core/src/session.rs'
    runner=source/'clients/core/src/runner.rs'
    replace(session,'pub struct Client<T: Transport> {','''/// Optional platform native effects, owned by the same Client.
pub trait NativeEffects {
    fn frame(&mut self, seq:u32, plan:&privacy::CapturePlan, size:[u32;2]);
    fn frame_lost(&mut self);
    fn open(&mut self, name:&str, binding:Option<TargetBinding>, activate:bool)->Result<Value,String>;
    fn supports_draw(&self, cmd:&WireCommand)->bool;
    fn draw(&mut self, cmd:&WireCommand)->Option<Result<Value,String>>;
    fn clear(&mut self);
    fn stop(&mut self);
}

pub struct Client<T: Transport> {
    native_effects: Option<Box<dyn NativeEffects>>,''')
    replace(session,'            frames_held: None,','            frames_held: None,\n            native_effects: None,')
    replace(session,'    /// Read the brain socket for up to','''    pub fn set_native_effects(&mut self,effects:Box<dyn NativeEffects>){self.native_effects=Some(effects);}
    /// Read the brain socket for up to''')
    replace(session,'                self.log.push(format!("no frame: {why:?}"));','''                if let Some(e)=self.native_effects.as_mut(){e.frame_lost();}
                self.log.push(format!("no frame: {why:?}"));''')
    replace(session,'        let frame = self.b.capture.grab(display, &plan)?;','''        let frame = self.b.capture.grab(display, &plan)?;''')
    replace(session,'        self.frames.push_back((' ,'''        if let Some(e)=self.native_effects.as_mut(){
            // The actual plan and sequence sent by this Client, not a later sample.
            let mut draw_plan=plan.clone();
            draw_plan.hide=plan.hidden_after_grab(||self.b.capture.password_manager_windows_for(plan.target_pid));
            e.frame(seq,&draw_plan,size);
        }
        self.frames.push_back((''')
    replace(session,'        if !self.guard.allow(frame.owner, self.b.probe.as_ref()) {','''        if !self.guard.allow(frame.owner, self.b.probe.as_ref()) {
            if let Some(e)=self.native_effects.as_mut(){e.frame_lost();}''')
    replace(session,'        let line = lines::parse(&c.line).map_err(|e| format!("bad_command: {e}"))?;','''        // Legacy drawings post no OS input: Guide mode may draw. Match
        // the command's mode without converting it into an input command.
        if let Some(e)=self.native_effects.as_mut().filter(|e|e.supports_draw(c)){
            if c.mode.is_some_and(|mode|mode!=self.cfg.mode){return Err("bad_command: mismatched mode".into());}
            if self.cfg.mode==Mode::DryRun{return Ok(json!({"via":"dry-run","planned":[&c.line]}));}
            return e.draw(c).unwrap_or_else(||Err("native drawing unavailable".into()));
        }
        let line = lines::parse(&c.line).map_err(|e| format!("bad_command: {e}"))?;''')
    replace(session,'return self.open(target);','return self.open(target,c.activate==Some(true));')
    replace(session,'    fn open(&self, name: &str) -> Result<Value, String> {','    fn open(&mut self, name: &str, activate:bool) -> Result<Value, String> {')
    replace(session,'        Err("bad_command: this client cannot open apps or folders yet".into())','''        let target=self.binding();
        if let Some(e)=self.native_effects.as_mut(){return e.open(name,target,activate);}
        Err("bad_command: this client cannot open apps or folders yet".into())''')
    replace(session,'            Decision::Ignore => return Ok(d),','''            Decision::Ignore => {
                if matches!(e.kind,safety::UserEventKind::KeyDown{escape:true})&&e.tag!=safety::EVENT_TAG{
                    if let Some(effects)=self.native_effects.as_mut(){effects.clear();}
                }
                return Ok(d);
            },''')
    # Keep the original actual input release first. The common owner-speech
    # patch extracts this exact block to interrupt_pending; apply its narrow
    # NativeEffects hook after the extraction if supplied by the integrator.
    replace(session,'        let released = self.release_input();\n        self.wake = None;','''        let released = self.release_input();
        if let Some(effects)=self.native_effects.as_mut(){
            if scope==NackScope::Escape{effects.stop();}else{effects.clear();}
        }
        self.wake = None;''')
    replace(session,'        let _ = self.release_input();\n    }\n}\n\n#[cfg(test)]','''        let _ = self.release_input();
        if let Some(effects)=self.native_effects.as_mut(){effects.stop();}
    }
}

#[cfg(test)]''')
    replace(runner,'    mut hooks: RunHooks,\n    mut output: impl FnMut(String),\n) -> Result<(), String> {','''    hooks: RunHooks,
    output: impl FnMut(String),
) -> Result<(), String> {
    run_with_native_effects(client_name,a,backends,hooks,None,output)
}

pub fn run_with_native_effects(
    client_name:&str,a:&Args,backends:Backends,mut hooks:RunHooks,
    native_effects:Option<Box<dyn crate::session::NativeEffects>>,mut output:impl FnMut(String),
)->Result<(),String>{''')
    # Install native hooks only once the original owner has proved the
    # exact brain and the original real-run recipients are accepted.
    replace(runner,'    let sent = c.capture_once()?;','''    if let Some(effects)=native_effects{c.set_native_effects(effects);}
    let sent = c.capture_once()?;''')
    replace(target/'src/main.rs','    runner::run_with_output(CLIENT,a,backends,hooks,|line|println!("{line}"))','''    #[cfg(feature="owner-effects")]
    {
        use kouwen_windows_native::{application::win::WindowsApps,session_effects::{Effects,LazyOverlay}};
        let effects=Effects::new(WindowsApps,LazyOverlay::default(),Box::new(win::monitor::user_input_count));
        return runner::run_with_native_effects(CLIENT,a,backends,hooks,Some(Box::new(effects)),|line|println!("{line}"));
    }
    #[cfg(not(feature="owner-effects"))]
    runner::run_with_output(CLIENT,a,backends,hooks,|line|println!("{line}"))''')
    print(target)
if __name__=='__main__':
    prepare(Path(sys.argv[1]).resolve())
