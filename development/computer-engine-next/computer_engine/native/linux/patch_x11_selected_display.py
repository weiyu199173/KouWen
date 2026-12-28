"""Keep an explicit X11 display scope on the original native owner.

The original RandR monitor IDs are ordinal. Freeze the real monitor
name/output/geometry topology for this full-screen owner generation so a
hotplug/reorder never silently maps the same number onto another screen.
No screen source, input backend or capture is created by this change.
"""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("selected display hunk "+a[:110])
    return s.replace(a,b,1)

def x11(s):
    s=once(s,"    /// Monitors from RandR, primary first; the whole screen without RandR.",
        '''    /// Actual RandR monitor identity in the same primary-first ordinal
    /// ordering as displays(). Unlike the legacy whole-root fallback this
    /// is a selection witness, so a missing/ambiguous reply is unavailable.
    fn monitor_topology(&self)->Option<Vec<NativeMonitorIdentity>>{
        let reply=self.conn.randr_get_monitors(self.root,true).ok()?.reply().ok()?;
        let mut monitors=Vec::new();
        let mut names=HashSet::new();let mut outputs=HashSet::new();
        for m in reply.monitors{
            if m.name==0||m.width==0||m.height==0||m.outputs.is_empty()||!names.insert(m.name){return None}
            let mut own=m.outputs;
            own.sort_unstable();
            if own.iter().any(|o|*o==0||!outputs.insert(*o)){return None}
            monitors.push(NativeMonitorIdentity{name:m.name,primary:m.primary,automatic:m.automatic,outputs:own,
                rect:[m.x as f64,m.y as f64,m.width as f64,m.height as f64]});
        }
        if monitors.is_empty(){return None}
        monitors.sort_by_key(|m|!m.primary);
        Some(monitors)
    }

    /// Monitors from RandR, primary first; the whole screen without RandR.''')
    s=once(s,"pub struct X11Capture {",'''#[derive(Clone,Debug,PartialEq)]
struct NativeMonitorIdentity{
    name:u32,primary:bool,automatic:bool,outputs:Vec<u32>,rect:[f64;4],
}
fn same_monitor_topology(expected:&[NativeMonitorIdentity],current:Option<&[NativeMonitorIdentity]>)->bool{
    !expected.is_empty()&&current==Some(expected)
}

pub struct X11Capture {''')
    s=once(s,"    owner_encoding:Option<crate::owner_pixels::OwnerEncoding>,",
        '''    owner_encoding:Option<crate::owner_pixels::OwnerEncoding>,
    owner_topology:Option<Vec<NativeMonitorIdentity>>,''')
    s=once(s,"            owner_encoding:None,","            owner_encoding:None,owner_topology:None,")
    s=once(s,"        self.owner_encoding=profile.map(crate::owner_pixels::OwnerEncoding::new);self",
        '''        if profile.is_some()&&self.target.is_none(){
            self.owner_topology=self.x.monitor_topology();
        }
        self.owner_encoding=profile.map(crate::owner_pixels::OwnerEncoding::new);self''')
    s=once(s,'''    fn owned(&self) -> Vec<Owned> {''','''    fn owner_bounds_current(&self)->Option<Vec<[f64;4]>>{
        if let Some(expected)=self.owner_topology.as_ref(){
            let current=self.x.monitor_topology();
            if !same_monitor_topology(expected,current.as_deref()){return None}
            return Some(expected.iter().map(|m|m.rect).collect())
        }
        // Unchanged legacy/private capture fallback. A full-screen new
        // owner without a proved RandR topology does NOT advertise strict
        // frame geometry or accept an explicit selected display.
        Some(self.x.monitors())
    }
    fn owned(&self) -> Vec<Owned> {''')
    s=once(s,'''        let bounds = self.display_bounds(display).ok_or("unknown display")?;
        match (plan.keep.is_some(), self.target) {
            (false, _) => Ok((self.full(plan)?, None)),''','''        let bounds = self.display_bounds(display).ok_or("selected display unavailable")?;
        if self.owner_topology.is_some()&&(plan.keep.is_some()||plan.region!=bounds){
            return Err("selected display capture scope changed".into());
        }
        match (plan.keep.is_some(), self.target) {
            (false, _) => {
                let canvas=self.full(plan)?;
                // A layout/connector change during the actual same grab
                // discards it before any JPEG/coordinate receipt escapes.
                if self.owner_topology.is_some()&&self.display_bounds(display)!=Some(bounds){
                    return Err("selected display changed during capture".into());
                }
                Ok((canvas,None))
            },''')
    s=once(s,'''        self.x
            .monitors()
            .iter()
            .enumerate()''','''        self.owner_bounds_current().unwrap_or_default()
            .iter()
            .enumerate()''')
    s=once(s,"        self.x.monitors().get(display.checked_sub(1)? as usize).copied()",
        "        self.owner_bounds_current()?.get(display.checked_sub(1)? as usize).copied()")
    s=once(s,'''    fn owner_geometry_supported(&self)->bool{self.owner_encoding.is_some()}
    fn take_owner_geometry(&mut self)->Option<freefall_client_core::backend::CaptureGeometry>{
        self.owner_encoding.as_mut().and_then(|p|p.take_geometry())
    }''','''    fn owner_geometry_supported(&self)->bool{
        self.owner_encoding.is_some()&&(self.target.is_some()||self.owner_topology.is_some())
    }
    fn take_owner_geometry(&mut self)->Option<freefall_client_core::backend::CaptureGeometry>{
        let g=self.owner_encoding.as_mut().and_then(|p|p.take_geometry());
        if self.owner_geometry_supported(){g}else{None}
    }''')
    return s+'''
#[cfg(test)]
mod native_selected_monitor_tests{
    use super::*;
    fn monitor(name:u32,output:u32,x:f64,primary:bool)->NativeMonitorIdentity{
        NativeMonitorIdentity{name,outputs:vec![output],primary,automatic:true,rect:[x,0.,1920.,1080.]}
    }
    #[test]
    fn same_ordinal_but_reordered_replaced_or_resized_monitor_is_not_same_scope(){
        let a=monitor(4,11,0.,true);let b=monitor(5,12,1920.,false);
        let initial=vec![a.clone(),b.clone()];
        assert!(same_monitor_topology(&initial,Some(&initial)));
        assert!(!same_monitor_topology(&initial,None));
        assert!(!same_monitor_topology(&initial,Some(&[b.clone(),a.clone()])));
        let mut replaced=b.clone();replaced.outputs=vec![13];
        assert!(!same_monitor_topology(&initial,Some(&[a.clone(),replaced])));
        let mut resized=b;resized.rect[2]=2560.;
        assert!(!same_monitor_topology(&initial,Some(&[a,resized])));
    }
}
'''

def core(s):
    s=once(s,'''        let mut displays = self.b.capture.displays();
        if self.cfg.platform.as_deref() == Some("windows")''','''        let mut displays = self.b.capture.displays();
        // A strict X11 owner advertises the exact selected monitor first,
        // because the pinned Python Session.create binds displays[0]. Do
        // not let later metadata implicitly choose a different display.
        if self.cfg.platform.as_deref()==Some("linux")&&self.b.capture.owner_geometry_supported()
            &&self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32)
            &&let CaptureScope::FullScreen{display}=&self.cfg.scope{
            let mut found=displays.iter().enumerate().filter(|(_,d)|d.id==*display);
            let (index,_)=found.next().ok_or("selected display unavailable")?;
            if found.next().is_some(){return Err("ambiguous selected display".into())}
            displays[..=index].rotate_right(1);
        }
        if self.cfg.platform.as_deref() == Some("windows")''')
    s=once(s,'''        let target = self.binding();
        safety::check_mode(self.cfg.mode, c.mode, self.cfg.drive_consent, target.is_some())?;''','''        let target = self.binding();
        safety::check_mode(self.cfg.mode, c.mode, self.cfg.drive_consent, target.is_some())?;
        // On the actual native post boundary, the pinned full-screen
        // owner must still have its selected display. Never veto releases:
        // stopping/letting go remains possible even if topology changes.
        if !matches!(&line,Line::Release{..})&&self.cfg.platform.as_deref()==Some("linux")
            &&self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32)
            &&self.b.capture.owner_geometry_supported()
            &&let CaptureScope::FullScreen{display}=&self.cfg.scope
            &&self.b.capture.display_bounds(*display).is_none(){
            return Err("selected display changed; no native input posted".into());
        }''')
    return s

def owner(s):
    s=once(s,'''const IDLE_FRAME:Duration=Duration::from_secs(1);''','''const IDLE_FRAME:Duration=Duration::from_secs(1);
fn selected_full_display(displays:&[freefall_client_core::protocol::DisplayInfo],requested:Option<u32>,explicit_available:bool)->Result<u32,String>{
    let first=displays.first().ok_or("no display")?.id;
    let Some(id)=requested else{return Ok(first)};
    if !explicit_available||displays.iter().filter(|d|d.id==id).count()!=1{
        return Err("selected X11 display unavailable or ambiguous".into());
    }
    Ok(id)
}''')
    s=once(s,'''    if stop.load(Ordering::Acquire){return Err("owner stopped before open".into())}

    if token.len()<32''','''    Self::open_selected_with_stop(brain,token,mode,private,None,gate,effects,output,stop)
 }
 pub fn open_selected_with_stop(brain:&str,token:String,mode:Mode,private:Option<&str>,selected_display:Option<u32>,gate:Gate,effects:Option<Box<dyn NativeEffects>>,output:&mut dyn FnMut(String),stop:Arc<AtomicBool>)->Result<Self,String>{
    if stop.load(Ordering::Acquire){return Err("owner stopped before open".into())}
    if selected_display.is_some()&&(private.is_some()||
        crate::display::detect(&|k|std::env::var(k).ok())!=crate::display::DisplayServer::X11){
        return Err("explicit display ID needs the actual X11 full-screen selection; Wayland uses its system picker".into());
    }

    if token.len()<32''')
    s=once(s,"Self::attach_with_stop(brain,token,mode,private,t,real,gate,effects,output,stop,true)",
        "Self::attach_with_stop(brain,token,mode,private,t,real,gate,effects,output,stop,true,selected_display)")
    s=once(s,"Self::attach_with_stop(brain,token,mode,private,t,real,gate,effects,output,Arc::new(AtomicBool::new(false)),false)",
        "Self::attach_with_stop(brain,token,mode,private,t,real,gate,effects,output,Arc::new(AtomicBool::new(false)),false,None)")
    s=once(s,"stop:Arc<AtomicBool>,native_effects_allowed:bool)->Result<Self,String>{",
        "stop:Arc<AtomicBool>,native_effects_allowed:bool,selected_display:Option<u32>)->Result<Self,String>{")
    s=once(s,'''  let displays=real.backends.capture.displays();let first=displays.first().ok_or("no display")?.id;
  cfg.scope=if let Some(name)=private{let binding=real.target.ok_or("no_target_app")?;let display=private_display(binding,&displays,&real.backends.capture.windows()).unwrap_or(first);CaptureScope::Private{display,binding,name:name.into()}}else{CaptureScope::FullScreen{display:first}};''',
        '''  let displays=real.backends.capture.displays();let first=displays.first().ok_or("no display")?.id;
  if private.is_some()&&selected_display.is_some(){return Err("display cannot override the selected Private target".into())}
  cfg.scope=if let Some(name)=private{let binding=real.target.ok_or("no_target_app")?;let display=private_display(binding,&displays,&real.backends.capture.windows()).unwrap_or(first);CaptureScope::Private{display,binding,name:name.into()}}
      else{CaptureScope::FullScreen{display:selected_full_display(&displays,selected_display,real.backends.capture.owner_geometry_supported())?}};''')
    return s+'''
#[cfg(test)]
mod selected_display_tests{
    use super::*;
    fn display(id:u32,x:f64)->freefall_client_core::protocol::DisplayInfo{
       freefall_client_core::protocol::DisplayInfo{id,width_pt:1920.,height_pt:1080.,scale:1.,origin:[x,0.]}
    }
    #[test]fn exact_existing_x11_choice_or_explicit_denial_never_fallback(){
       let ds=[display(1,0.),display(2,1920.)];
       assert_eq!(selected_full_display(&ds,None,false).unwrap(),1);
       assert_eq!(selected_full_display(&ds,Some(2),true).unwrap(),2);
       assert!(selected_full_display(&ds,Some(3),true).is_err());
       assert!(selected_full_display(&ds,Some(2),false).is_err());
       assert!(selected_full_display(&[display(2,0.),display(2,1920.)],Some(2),true).is_err());
    }
}
'''

def pipe(s):
    s=once(s,''' // Linux's original backend chooses the selected Portal stream, or its
 // existing display selection. Never silently apply a different monitor ID.
 if selection.display.is_some(){return Err("Linux display selection is in the system capture chooser".into())}''',
        ''' // The actual owner checks an explicit X11 display against its
 // frozen RandR topology. Wayland still uses only the original system
 // capture picker; a numeric ID cannot silently retarget that stream.''')
    return once(s,''' let mut owner=LinuxOwner::open_with_stop(&selection.brain_url,token,mode,selection.private.as_deref(),gate,effects,''',
        ''' let mut owner=LinuxOwner::open_selected_with_stop(&selection.brain_url,token,mode,selection.private.as_deref(),selection.display,gate,effects,''')

def prepare_x11_selected_display(stage):
    stage=Path(stage).resolve()
    changes={"clients/linux/src/x11.rs":x11,"clients/core/src/session.rs":core,
             "clients/linux/src/owner_runtime.rs":owner,"clients/linux/src/owner_pipe.rs":pipe}
    output={stage/p:fn((stage/p).read_text()) for p,fn in changes.items()}
    for p,s in output.items():p.write_text(s)
    target=stage/"clients/core/tests/kouwen_selected_display.rs"
    if target.exists():raise FileExistsError(target)
    target.write_text((Path(__file__).resolve().parent/"test_selected_display.rs").read_text())
