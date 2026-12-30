"""Actual local X11 display selection witness; no screenshot/input preflight."""
from pathlib import Path
def once(s,a,b):
    if s.count(a)!=1:raise ValueError("X11 witness anchor "+a[:100])
    return s.replace(a,b,1)

def backend(s):
    return once(s,"pub trait Capture {","""pub trait Capture {
    /// The same actual selected monitor witness as the private chooser.
    /// None on older/unsupported/no-screen/Wayland backends, never guessed.
    fn owner_selected_display_witness(&self,_display:u32)->Option<String>{None}
    /// Layout witness is separate from the whole-desktop grant; no new UI consent.
    fn owner_desktop_frame_layout(&self,_display:u32)->Option<String>{None}""")

def x11(s):
    s=once(s,"    /// Monitors from RandR, primary first; the whole screen without RandR.",'''    /// Only actual local RandR names and output metadata, not pixels.
    /// Snapshot before and after the metadata roundtrip to avoid a
    /// preflight/owner race. Raw EDID bytes never leave this function.
    fn actual_root_bounds(&self)->Option<[f64;4]>{
        let g=self.conn.get_geometry(self.root).ok()?.reply().ok()?;
        // X11 XTest/annotation coordinates are signed 16-bit. Never
        // advertise an unaddressable region as fully operable.
        if g.root!=self.root||g.x!=0||g.y!=0||g.width==0||g.height==0||g.width>32768||g.height>32768{return None}
        Some([0.,0.,f64::from(g.width),f64::from(g.height)])
    }
    fn desktop_layout(&self)->Option<([f64;4],String)>{
        let root=self.actual_root_bounds()?;
        let before=self.conn.randr_get_screen_resources_current(self.root).ok()?.reply().ok()?.config_timestamp;
        let topology=self.monitor_topology()?;
        if !valid_desktop_layout(root,&topology){return None}
        let layout:Vec<_>=topology.iter().map(|m|(m.name,m.primary,m.automatic,&m.outputs,m.rect.map(|v|v as i32))).collect();
        if self.actual_root_bounds()!=Some(root)||self.conn.randr_get_screen_resources_current(self.root).ok()?.reply().ok()?.config_timestamp!=before
            ||!same_monitor_topology(&topology,self.monitor_topology().as_deref()){return None}
        let bytes=serde_json::to_vec(&("kouwen-x11-root-layout-v1",root.map(|v|v as i32),before,layout)).ok()?;
        Some((root,freefall_client_core::owner::sha256_hex(&bytes)))
    }
    fn root_signature(&self)->Option<String>{
        // Actual connected X11 root identity; topology/dimensions intentionally
        // excluded so authorized desktop remains the same after a rearrange.
        let endpoint=std::env::var("DISPLAY").ok()?;
        if endpoint.is_empty()||endpoint.len()>256{return None}
        let setup=self.conn.setup();
        let bytes=serde_json::to_vec(&("kouwen-x11-whole-desktop-v1",endpoint,self.screen,self.root,
            &setup.vendor,setup.release_number)).ok()?;
        Some(freefall_client_core::owner::sha256_hex(&bytes))
    }
    fn owner_desktop_choice(&self)->Option<OwnerDisplayChoice>{
        let (r,_)=self.desktop_layout()?;
        Some(OwnerDisplayChoice{display:DisplayInfo{id:WHOLE_DESKTOP_ID,width_pt:r[2],height_pt:r[3],scale:1.,
            origin:[r[0],r[1]]},target_signature:self.root_signature()?,label:"Whole X11 desktop".into()})
    }
    fn owner_display_choices_for(&self,topology:&[NativeMonitorIdentity])->Option<Vec<OwnerDisplayChoice>>{
        if !same_monitor_topology(topology,self.monitor_topology().as_deref())||topology.len()>32{return None}
        let resources=self.conn.randr_get_screen_resources_current(self.root).ok()?.reply().ok()?;
        let config=resources.config_timestamp;
        let active_outputs=resources.outputs.into_iter().collect::<HashSet<_>>();
        let edid_atom=self.conn.intern_atom(true,b"EDID").ok().and_then(|r|r.reply().ok()).map(|r|r.atom).filter(|n|*n!=0);
        let mut names=HashSet::new();let mut output_names=HashSet::new();
        let mut named=Vec::new();
        for m in topology{
            let name=self.conn.get_atom_name(m.name).ok()?.reply().ok()?.name;
            if name.is_empty()||name.len()>256||!names.insert(name.clone()){return None}
            let mut outputs=Vec::new();
            for id in &m.outputs{
                if !active_outputs.contains(id){return None}
                let info=self.conn.randr_get_output_info(*id,config).ok()?.reply().ok()?;
                if info.status!=x11rb::protocol::randr::SetConfig::SUCCESS
                    ||info.connection!=x11rb::protocol::randr::Connection::CONNECTED
                    ||info.name.is_empty()||info.name.len()>256||!output_names.insert(info.name.clone()){return None}
                // Stable connector/monitor names identify the actual logical
                // display endpoint. If the OS offers valid EDID, additionally
                // bind its digest; no raw hardware identity is exported.
                let edid_sha256=edid_atom.and_then(|atom|self.conn.randr_get_output_property(
                    *id,atom,u32::from(AtomEnum::ANY),0,1024,false,false).ok()?.reply().ok())
                    .filter(|r|r.format==8&&r.type_==u32::from(AtomEnum::INTEGER)&&r.bytes_after==0&&valid_edid(&r.data))
                    .map(|r|freefall_client_core::owner::sha256_hex(&r.data));
                outputs.push(OutputWitness{name:info.name,edid_sha256});
            }
            outputs.sort_by(|a,b|a.name.cmp(&b.name));
            named.push(MonitorWitness{name,primary:m.primary,automatic:m.automatic,
                rect:m.rect.map(|v|v as i32),outputs});
        }
        if !same_monitor_topology(topology,self.monitor_topology().as_deref())
            ||self.conn.randr_get_screen_resources_current(self.root).ok()?.reply().ok()?.config_timestamp!=config{return None}
        let mut choices:Vec<_>=topology.iter().zip(&named).enumerate().map(|(i,(raw,stable))|{
            let id=(i+1) as u32;let target_signature=display_signature(&named,id)?;
            let label=String::from_utf8_lossy(&stable.name).chars().filter(|c|!c.is_control()).take(80).collect::<String>();
            Some(OwnerDisplayChoice{display:DisplayInfo{id,width_pt:raw.rect[2],height_pt:raw.rect[3],
                scale:1.,origin:[raw.rect[0],raw.rect[1]]},target_signature,
                label:if label.trim().is_empty(){format!("Display {id}")}else{label}})
        }).collect::<Option<Vec<_>>>()?;
        // First item in preflight is explicitly the combined root target,
        // never an alias for monitor 1. Legacy native monitor order unchanged.
        if let Some(root)=self.owner_desktop_choice(){
            if choices.len()==32{choices.pop();}
            choices.insert(0,root);
        }
        Some(choices)
    }

    /// Monitors from RandR, primary first; the whole screen without RandR.''')
    s=once(s,"#[derive(Clone,Debug,PartialEq)]\nstruct NativeMonitorIdentity{",'''pub const WHOLE_DESKTOP_ID:u32=2147483647;
fn valid_desktop_layout(root:[f64;4],monitors:&[NativeMonitorIdentity])->bool{
    !monitors.is_empty()&&monitors.len()<=32&&root[0]==0.&&root[1]==0.
        &&root[2]>0.&&root[3]>0.&&root[2]<=32768.&&root[3]<=32768.
        &&monitors.iter().all(|m|{let [x,y,w,h]=m.rect;
            x>=0.&&y>=0.&&w>0.&&h>0.&&x+w<=root[2]&&y+h<=root[3]})
}
#[derive(serde::Serialize)]
struct OutputWitness{name:Vec<u8>,edid_sha256:Option<String>}
#[derive(serde::Serialize)]
struct MonitorWitness{name:Vec<u8>,primary:bool,automatic:bool,rect:[i32;4],outputs:Vec<OutputWitness>}
fn valid_edid(raw:&[u8])->bool{
    raw.len()>=128&&raw.len()<=4096&&raw.len()%128==0
        &&raw.starts_with(&[0,255,255,255,255,255,255,0])
        &&raw.chunks_exact(128).all(|b|b.iter().fold(0u8,|sum,val|sum.wrapping_add(*val))==0)
        &&raw.get(126).is_some_and(|ext|usize::from(*ext)+1==raw.len()/128)
}
fn display_signature(topology:&[MonitorWitness],display:u32)->Option<String>{
    topology.get(display.checked_sub(1)? as usize)?;
    // Same exact canonical serialized tuple for preflight and owner.
    // Stable X11 monitor/output names and optional EDID digest rather than
    // volatile XIDs permit the identical logical display scope after restart.
    // Raw XID and geometry identity are still frozen per active owner.
    let bytes=serde_json::to_vec(&("kouwen-x11-display-witness-v1",display,topology)).ok()?;
    Some(freefall_client_core::owner::sha256_hex(&bytes))
}
#[derive(serde::Serialize)]
pub struct OwnerDisplayChoice{
    #[serde(flatten)]pub display:DisplayInfo,
    pub target_signature:String,pub label:String,
}
/// Private GUI preflight: connect only for real monitor metadata, without
/// constructing X11Capture, input, screen stream, provider or native owner.
pub fn owner_display_choices()->Result<Vec<OwnerDisplayChoice>,String>{
    if crate::display::detect(&|k|std::env::var(k).ok())!=crate::display::DisplayServer::X11{
        return Err("X11 display chooser unavailable; Wayland uses its actual system picker".into());
    }
    let x=X11::connect()?;
    let topology=x.monitor_topology().ok_or("actual RandR monitor selection unavailable")?;
    x.owner_display_choices_for(&topology).ok_or("actual RandR monitor identity changed or unavailable").map_err(str::to_owned)
}
#[derive(Clone,Debug,PartialEq)]
struct NativeMonitorIdentity{''')
    s=once(s,"    owner_topology:Option<Vec<NativeMonitorIdentity>>,",
        "    owner_topology:Option<Vec<NativeMonitorIdentity>>,\n    owner_display_choices:Option<Vec<OwnerDisplayChoice>>,\n    owner_desktop_frame_layout:Option<String>,")
    s=once(s,"            owner_encoding:None,owner_topology:None,",
        "            owner_encoding:None,owner_topology:None,owner_display_choices:None,owner_desktop_frame_layout:None,")
    s=once(s,'''            self.owner_topology=self.x.monitor_topology();''','''            self.owner_topology=self.x.monitor_topology();
            self.owner_display_choices=self.owner_topology.as_ref().and_then(|t|self.x.owner_display_choices_for(t));''')
    s=once(s,'''    fn owner_geometry_supported(&self)->bool{
        self.owner_encoding.is_some()&&(self.target.is_some()||self.owner_topology.is_some())
    }''','''    fn owner_geometry_supported(&self)->bool{
        self.owner_encoding.is_some()&&(self.target.is_some()||self.owner_topology.is_some()&&self.owner_display_choices.is_some())
    }
    fn owner_selected_display_witness(&self,display:u32)->Option<String>{
        let choices=self.owner_display_choices.as_ref()?;
        if display==WHOLE_DESKTOP_ID{
            let before=choices.iter().find(|c|c.display.id==display)?;
            let actual=self.x.owner_desktop_choice()?;
            return (before.target_signature==actual.target_signature).then_some(actual.target_signature);
        }
        let topology=self.owner_topology.as_ref()?;
        if !same_monitor_topology(topology,self.x.monitor_topology().as_deref()){return None}
        // Recheck real names/outputs/EDID at selection/authorization boundary
        // against the frozen startup witness, not at every JPEG.
        let current=self.x.owner_display_choices_for(topology)?;
        let before=choices.iter().find(|c|c.display.id==display)?;
        let actual=current.iter().find(|c|c.display.id==display)?;
        (before.target_signature==actual.target_signature).then(||actual.target_signature.clone())
    }''')
    s=once(s,'''    fn displays(&self) -> Vec<DisplayInfo> {
        self.owner_bounds_current().unwrap_or_default()''','''    fn displays(&self) -> Vec<DisplayInfo> {
        let mut displays:Vec<_>=self.owner_bounds_current().unwrap_or_default()''')
    s=once(s,'''            .collect()
    }

    fn display_bounds(&self, display: u32) -> Option<[f64; 4]> {
        self.owner_bounds_current()?.get(display.checked_sub(1)? as usize).copied()''','''            .collect();
        if self.owner_display_choices.as_ref().is_some_and(|c|c.iter().any(|d|d.display.id==WHOLE_DESKTOP_ID)){
            if let Some(root)=self.x.owner_desktop_choice(){displays.push(root.display);}
        }
        displays
    }

    fn display_bounds(&self, display: u32) -> Option<[f64; 4]> {
        if display==WHOLE_DESKTOP_ID&&self.owner_display_choices.as_ref().is_some_and(|c|c.iter().any(|d|d.display.id==WHOLE_DESKTOP_ID)){
            return self.x.desktop_layout().map(|(r,_)|r)
        }
        self.owner_bounds_current()?.get(display.checked_sub(1)? as usize).copied()''')
    s=once(s,'''        let (mut canvas, owner) = self.grab_canvas(display, plan)?;''','''        let desktop_layout=if display==WHOLE_DESKTOP_ID{
            Some(self.x.desktop_layout().ok_or("actual desktop layout unavailable")?)
        }else{None};
        let (mut canvas, owner) = self.grab_canvas(display, plan)?;
        if let Some((r,layout))=desktop_layout{
            if r!=plan.region||self.x.desktop_layout()!=Some((r,layout.clone())){
                self.owner_desktop_frame_layout=None;
                return Err("desktop layout changed during capture".into());
            }
            self.owner_desktop_frame_layout=Some(layout);
        }else{self.owner_desktop_frame_layout=None;}''')
    s=once(s,'''    fn take_owner_geometry(&mut self)->Option<freefall_client_core::backend::CaptureGeometry>{
        let g=self.owner_encoding.as_mut().and_then(|p|p.take_geometry());
        if self.owner_geometry_supported(){g}else{None}
    }''','''    fn take_owner_geometry(&mut self)->Option<freefall_client_core::backend::CaptureGeometry>{
        let g=self.owner_encoding.as_mut().and_then(|p|p.take_geometry());
        let current=self.owner_desktop_frame_layout.as_ref().is_none_or(|_|self.owner_desktop_frame_layout(WHOLE_DESKTOP_ID).is_some());
        if self.owner_geometry_supported()&&current{g}else{None}
    }
    fn owner_desktop_frame_layout(&self,display:u32)->Option<String>{
        if display!=WHOLE_DESKTOP_ID{return None}
        let expected=self.owner_desktop_frame_layout.as_ref()?;
        let (_,actual)=self.x.desktop_layout()?;
        (expected==&actual).then_some(actual)
    }''')
    return s+'''
#[cfg(test)]
mod selected_display_witness_tests{
    use super::*;
    fn monitor(name:&[u8],output:&[u8],x:i32)->MonitorWitness{
        MonitorWitness{name:name.to_vec(),primary:x==0,automatic:true,rect:[x,0,1920,1080],
            outputs:vec![OutputWitness{name:output.to_vec(),edid_sha256:None}]}
    }
    #[test]fn stable_same_actual_scope_hash_distinguishes_display_and_topology(){
        let a=vec![monitor(b"Display-1",b"HDMI-1",0),monitor(b"Display-2",b"DP-1",1920)];
        let s=display_signature(&a,2).unwrap();
        assert_eq!(s.len(),64);
        assert_eq!(s,display_signature(&a,2).unwrap());
        assert_ne!(s,display_signature(&a,1).unwrap());
        assert!(display_signature(&a,3).is_none());
        let replaced=vec![monitor(b"Display-1",b"HDMI-1",0),monitor(b"Display-2",b"DP-2",1920)];
        assert_ne!(s,display_signature(&replaced,2).unwrap());
        let resized=vec![monitor(b"Display-1",b"HDMI-1",0),monitor(b"Display-2",b"DP-1",1900)];
        assert_ne!(s,display_signature(&resized,2).unwrap());
    }
    #[test]fn whole_root_layout_contains_both_monitors_and_negative_or_outside_rejected(){
        let a=NativeMonitorIdentity{name:1,primary:true,automatic:true,outputs:vec![11],rect:[0.,0.,1920.,1080.]};
        let b=NativeMonitorIdentity{name:2,primary:false,automatic:true,outputs:vec![12],rect:[1920.,0.,2560.,1440.]};
        assert!(valid_desktop_layout([0.,0.,4480.,1440.],&[a.clone(),b.clone()]));
        assert!(!valid_desktop_layout([0.,0.,1920.,1080.],&[a.clone(),b.clone()]));
        let mut bad=b;bad.rect[0]=-1.;
        assert!(!valid_desktop_layout([0.,0.,4480.,1440.],&[a,bad]));
        assert_eq!(WHOLE_DESKTOP_ID,2147483647);
    }
    #[test]fn invalid_edid_does_not_become_physical_identity(){
        assert!(!valid_edid(&[]));assert!(!valid_edid(&[0;128]));
        let mut raw=vec![0;128];raw[..8].copy_from_slice(&[0,255,255,255,255,255,255,0]);
        raw[127]=0u8.wrapping_sub(raw[..127].iter().fold(0u8,|s,b|s.wrapping_add(*b)));
        assert!(valid_edid(&raw));raw[126]=1;assert!(!valid_edid(&raw));
    }
}
'''

def core(s):
    s=once(s,"    source_size:[u32;2],frame_size:[u32;2],region:[f64;4],clock_ref:Option<String>,",
        "    source_size:[u32;2],frame_size:[u32;2],region:[f64;4],clock_ref:Option<String>,target_signature:Option<String>,desktop_layout:Option<String>,")
    s=once(s,"    capture_epoch:u64,\n    native_detail_request:",
        "    capture_epoch:u64,\n    native_display_signature:Option<String>,\n    native_detail_request:")
    s=once(s,"geometry_key:None,geometry_revision:0,capture_epoch:0,",
        "geometry_key:None,geometry_revision:0,capture_epoch:0,native_display_signature:None,")
    s=once(s,"    pub fn request_native_detail(&mut self,from_seq:u32,rect:[u32;4])->Result<(),String>{",'''    pub fn selected_display_witness_current(&self)->Option<String>{
        let CaptureScope::FullScreen{display}=&self.cfg.scope else{return None};
        let expected=self.native_display_signature.as_ref()?;
        let actual=self.b.capture.owner_selected_display_witness(*display)?;
        if *display==2147483647&&self.geometry_key.as_ref().is_some_and(|g|
                g.desktop_layout.is_none()||self.b.capture.owner_desktop_frame_layout(*display)!=g.desktop_layout){return None}
        (expected==&actual).then_some(actual)
    }
    pub fn request_native_detail(&mut self,from_seq:u32,rect:[u32;4])->Result<(),String>{''')
    s=once(s,"        if self.handoff_wire_supported() {capabilities.push(crate::handoff_wire::KIND.into());}",'''        self.native_display_signature=match &self.cfg.scope{
            CaptureScope::FullScreen{display} if self.cfg.platform.as_deref()==Some("linux")
                &&self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32)
                &&self.b.capture.owner_geometry_supported()=>
                self.b.capture.owner_selected_display_witness(*display).filter(|s|s.len()==64
                    &&s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b))),
            _=>None,
        };
        if self.native_display_signature.is_some(){capabilities.push("kouwen.display-witness.v1".into());}
        if self.handoff_wire_supported() {capabilities.push(crate::handoff_wire::KIND.into());}''')
    s=once(s,'''                    source_kind:g.source_kind,source_size:g.source_size,frame_size:g.frame_size,region:g.region,clock_ref:g.clock_ref.clone()};''','''                    source_kind:g.source_kind,source_size:g.source_size,frame_size:g.frame_size,region:g.region,clock_ref:g.clock_ref.clone(),
                    target_signature:self.native_display_signature.clone(),
                    desktop_layout:self.b.capture.owner_desktop_frame_layout(display)};
                if display==2147483647&&key.desktop_layout.is_none(){return Err("actual desktop layout unavailable after frame".into())}
                if self.geometry_key.as_ref().is_some_and(|old|old.desktop_layout!=key.desktop_layout
                        ||key.desktop_layout.is_some()&&old.region!=key.region){
                    self.frames.clear();self.native_detail_main_geometry_seq=None;
                    if let Some(e)=self.native_effects.as_mut(){e.frame_lost();}
                }''')
    s=once(s,'''                    ||old.display!=key.display||old.clock_ref!=key.clock_ref){''','''                    ||old.display!=key.display||old.clock_ref!=key.clock_ref||old.target_signature!=key.target_signature||old.desktop_layout!=key.desktop_layout){''')
    s=once(s,'''                let scope=match &self.cfg.scope{''','''                let mut scope=match &self.cfg.scope{''')
    s=once(s,'''                let scope_ref=crate::owner::sha256_hex(scope.to_string().as_bytes());
                let session=self.session.as_deref().ok_or("frame owner unavailable")?;
                let source_ref=crate::owner::sha256_hex(format!("{}:{}:{}",session,display,g.source_kind).as_bytes());''','''                let signature=self.native_display_signature.as_ref().filter(|_|g.source_kind=="x11_sync"&&matches!(&self.cfg.scope,CaptureScope::FullScreen{..}));
                if let Some(sig)=signature{scope["target_signature"]=json!(sig);}
                let scope_ref=crate::owner::sha256_hex(scope.to_string().as_bytes());
                let session=self.session.as_deref().ok_or("frame owner unavailable")?;
                let source_material=if let Some(sig)=signature{format!("{}:{}:{}:{}",session,display,g.source_kind,sig)}
                    else{format!("{}:{}:{}",session,display,g.source_kind)};
                let source_ref=crate::owner::sha256_hex(source_material.as_bytes());''')
    s=once(s,'''                    "native_captured":captured});
                if g.source_kind=="portal_cached" {''','''                    "native_captured":captured});
                if let Some(sig)=signature{side["target_signature"]=json!(sig);}
                if g.source_kind=="portal_cached" {''')
    return s

def main(s):
    return once(s,"fn main() {",'''fn main() {
    #[cfg(target_os="linux")]
    if std::env::args().skip(1).eq(["--list-owner-displays".to_owned()]){
        match freefall_linux::x11::owner_display_choices(){
            Ok(displays)=>println!("{}",serde_json::json!({"v":1,"source":"x11","displays":displays})),
            Err(why)=>{eprintln!("{why}");std::process::exit(1)}
        }
        return;
    }''')

def geometry_test(s):
    s=once(s," fn owner_geometry_supported(&self)->bool{true}",''' fn owner_geometry_supported(&self)->bool{true}
 fn owner_selected_display_witness(&self,display:u32)->Option<String>{
     (self.kind=="x11_sync"&&display==1).then(||"f".repeat(64))
 }''')
    return once(s,''' assert_eq!(g["captured_mono_ns"],100);assert_eq!(g["native_captured"],m["captured"]);''',
        ''' assert_eq!(g["captured_mono_ns"],100);assert_eq!(g["native_captured"],m["captured"]);
 assert_eq!(g["target_signature"],"f".repeat(64));
 assert_eq!(g["source_ref"],owner::sha256_hex(format!("geometry:1:x11_sync:{}","f".repeat(64)).as_bytes()));''')

def prepare_x11_display_witness(stage):
    stage=Path(stage).resolve()
    changes={"clients/core/src/backend.rs":backend,"clients/core/src/session.rs":core,
             "clients/linux/src/x11.rs":x11,"clients/linux/src/main.rs":main,
             "clients/core/tests/kouwen_frame_geometry.rs":geometry_test}
    output={stage/p:fn((stage/p).read_text()) for p,fn in changes.items()}
    for p,s in output.items():p.write_text(s)
