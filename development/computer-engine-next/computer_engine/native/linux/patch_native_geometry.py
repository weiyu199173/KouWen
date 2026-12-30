"""Actual prepared Linux original frame geometry and CLOCK_MONOTONIC sidecar."""
from pathlib import Path
def once(s,a,b):
    if s.count(a)!=1:raise ValueError(f"native geometry anchor: {a[:130]}")
    return s.replace(a,b,1)
def patch_backend(s):
    return once(s,"pub trait Capture {","""/// Exact geometry of the main JPEG's same source canvas. A cached Portal
/// buffer's producer arrival is diagnostic, never a synthetic capture time.
pub struct CaptureGeometry{
    pub source_size:[u32;2],pub frame_size:[u32;2],pub region:[f64;4],
    pub source_kind:&'static str,pub clock_ref:Option<String>,pub captured_mono_ns:Option<u64>,
    pub buffer_observed_ns:Option<u64>,pub buffer_seq:Option<u64>,pub width_cap:u32,
}
impl CaptureGeometry{
    pub fn valid(&self,region:[f64;4],size:[u32;2])->bool{
        if self.region!=region||self.frame_size!=size||self.source_size.contains(&0)
            || size.contains(&0)||self.width_cap==0||self.region.into_iter().any(|v|!v.is_finite())
            || self.region[2]<=0.||self.region[3]<=0. {return false}
        let f=self.source_size[0].div_ceil(self.width_cap);
        let [sw,sh]=self.source_size.map(u64::from);
        let dw=sw.min(u64::from(self.width_cap));
        let dh=((sh*dw+sw/2)/sw).max(1);
        // Exact new owner or pinned old integer-factor encoder dimensions;
        // both require the actual JPEG dimensions and the same region.
        if size!=[self.source_size[0]/f,self.source_size[1]/f]&&size!=[dw as u32,dh as u32]{return false}
        match self.source_kind{
            "x11_sync"=>self.captured_mono_ns.is_some()&&self.clock_ref.is_some()&&self.buffer_seq.is_none()&&self.buffer_observed_ns.is_none(),
            "portal_cached"=>self.captured_mono_ns.is_none(),
            _=>false,
        }
    }
}
pub trait Capture {
    fn owner_geometry_supported(&self)->bool{false}
    fn take_owner_geometry(&mut self)->Option<CaptureGeometry>{None}""")
def patch_core(s):
    s=once(s,"pub struct Client<T: Transport> {","""#[derive(Clone,PartialEq)]
struct NativeGeometryKey{
    display:u32,scope:CaptureScope,hide:bool,source_kind:&'static str,
    source_size:[u32;2],frame_size:[u32;2],region:[f64;4],clock_ref:Option<String>,
}
pub struct Client<T: Transport> {
    geometry_key:Option<NativeGeometryKey>,
    geometry_revision:u64,
    capture_epoch:u64,""")
    s=once(s,"            stopped: false,","""            stopped: false,
            geometry_key:None,geometry_revision:0,capture_epoch:0,""")
    s=once(s,"        let mut capabilities = vec![CAPABILITIES[0].to_string()];","""        let mut capabilities = vec![CAPABILITIES[0].to_string()];
        if self.b.capture.owner_geometry_supported()&&self.cfg.platform.as_deref()==Some("linux")
            &&self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32){capabilities.push("kouwen.frame.v1".into());}""")
    s=once(s,"""        let frame = self.b.capture.grab(display, &plan)?;
        let detail=""","""        let frame = self.b.capture.grab(display, &plan)?;
        let geometry=self.b.capture.take_owner_geometry();
        let detail=""")
    s=once(s,"""        if self.frames_held.take().is_some() {
            // The clear goes out before the frame""","""        let recovered=self.frames_held.take().is_some();
        if recovered {
            // The clear goes out before the frame""")
    s=once(s,"        self.send(ev::FRAME_META, &meta)?;","""        if let Some(g)=geometry.filter(|g|g.valid(plan.region,size)) {
            if self.owner_verified&&self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32){
                let key=NativeGeometryKey{display,scope:self.cfg.scope.clone(),hide:self.cfg.hide_password_managers,
                    source_kind:g.source_kind,source_size:g.source_size,frame_size:g.frame_size,region:g.region,clock_ref:g.clock_ref.clone()};
                if self.geometry_key.as_ref()!=Some(&key){
                    self.geometry_revision=self.geometry_revision.checked_add(1).ok_or("layout revision exhausted")?;
                }
                if recovered||self.geometry_key.as_ref().is_none_or(|old|
                    old.scope!=key.scope||old.hide!=key.hide||old.source_kind!=key.source_kind
                    ||old.display!=key.display||old.clock_ref!=key.clock_ref){
                    self.capture_epoch=self.capture_epoch.checked_add(1).ok_or("capture epoch exhausted")?;
                }
                self.geometry_key=Some(key);
                let scope=match &self.cfg.scope{
                    CaptureScope::FullScreen{display}=>json!({"kind":"screen","display":display,"hide":self.cfg.hide_password_managers}),
                    CaptureScope::Private{display,binding,name}=>json!({"kind":"private","display":display,
                        "pid":binding.pid,"process_start":binding.start_time,"name":name,"hide":self.cfg.hide_password_managers}),
                };
                let scope_ref=crate::owner::sha256_hex(scope.to_string().as_bytes());
                let session=self.session.as_deref().ok_or("frame owner unavailable")?;
                let source_ref=crate::owner::sha256_hex(format!("{}:{}:{}",session,display,g.source_kind).as_bytes());
                let side=json!({"v":1,"native_session":session,"seq":seq,"display":display,
                    "scope_kind":scope["kind"],"scope_ref":scope_ref,"source_ref":source_ref,
                    "source_kind":g.source_kind,"clock_ref":g.clock_ref,"capture_epoch":self.capture_epoch,
                    "layout_revision":self.geometry_revision,"source_size":g.source_size,"frame_size":size,
                    "region":g.region,"width_cap":g.width_cap,"captured_mono_ns":g.captured_mono_ns,
                    "buffer_observed_ns":g.buffer_observed_ns,"buffer_seq":g.buffer_seq,
                    "native_captured":captured});
                let mut data=serde_json::to_value(&meta).map_err(|_|"frame geometry metadata")?;
                data["kouwen_geometry"]=side;
                self.send(ev::FRAME_META,&data)?;
            }else{self.send(ev::FRAME_META,&meta)?;}
        }else{self.send(ev::FRAME_META,&meta)?;}""")
    return s
def patch_pixels(s):
    s=once(s,"use freefall_client_core::backend::{CaptureDetailRequest,CaptureDetailImage,MAX_DETAIL_WIDTH,MAX_DETAIL_BYTES};",
        "use freefall_client_core::backend::{CaptureGeometry,CaptureDetailRequest,CaptureDetailImage,MAX_DETAIL_WIDTH,MAX_DETAIL_BYTES};")
    s=once(s,"    ready:Option<CaptureDetailImage>,","""    ready:Option<CaptureDetailImage>,
    geometry:Option<CaptureGeometry>,
    clock_ref:Option<String>,""")
    s=once(s,"Self{profile,pending:None,ready:None}","Self{profile,pending:None,ready:None,geometry:None,clock_ref:crate::owner_clock::clock_ref()}")
    s=once(s,"    pub fn take(&mut self)->Option<CaptureDetailImage>{self.ready.take()}","""    pub fn take(&mut self)->Option<CaptureDetailImage>{self.ready.take()}
    pub fn take_geometry(&mut self)->Option<CaptureGeometry>{self.geometry.take()}""")
    s=once(s,"        fit_owner_width(canvas,self.profile.cap())\n    }","""        fit_owner_width(canvas,self.profile.cap())
    }
    pub fn fit_native(&mut self,canvas:Canvas,region:[f64;4],source_kind:&'static str,
        captured_mono_ns:Option<u64>,buffer:Option<crate::frames::BufferObservation>)->Canvas{
        let source_size=[canvas.width,canvas.height];
        let main=self.fit(canvas,region);
        self.geometry=Some(CaptureGeometry{source_size,frame_size:[main.width,main.height],region,
            source_kind,clock_ref:self.clock_ref.clone(),
            captured_mono_ns:captured_mono_ns.filter(|_|self.clock_ref.is_some()),
            buffer_observed_ns:buffer.as_ref().and_then(|b|b.observed_ns),
            buffer_seq:buffer.map(|b|b.seq),width_cap:self.profile.cap()});
        main
    }""")
    return s+'''
#[cfg(test)]
mod native_geometry_tests {
    use super::*;
    #[test]
    fn actual_raw_geometry_survives_original_light_encoder(){
        let mut p=OwnerEncoding::new(OwnerFrameProfile::Light);
        let source=[1920,1080];let region=[12.,34.,1920.,1080.];
        let stamp=crate::owner_clock::monotonic_ns();
        let main=p.fit_native(Canvas::black(source[0],source[1]),region,"x11_sync",stamp,None);
        let g=p.take_geometry().unwrap();
        assert_eq!(g.source_size,source);assert_eq!(g.frame_size,[1280,720]);assert_eq!(g.region,region);
        assert_eq!([main.width,main.height],g.frame_size);
        if crate::owner_clock::clock_ref().is_some(){assert!(g.valid(region,g.frame_size));}
        assert!(p.take_geometry().is_none());
    }
}
'''
def patch_frames(s):
    s=once(s,"#[derive(Default)]\nstruct State {","""/// Producer buffer observation, not compositor presentation timestamp.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct BufferObservation{pub seq:u64,pub observed_ns:Option<u64>}
#[derive(Default)]
struct State {""")
    s=once(s,"    frame: Option<RawFrame>,","    frame: Option<RawFrame>,\n    observation:Option<BufferObservation>,\n    buffer_seq:u64,")
    s=once(s,"    pub fn put(&self, frame: RawFrame) {\n        let drawn","""    pub fn put(&self, frame: RawFrame) {
        let observed_ns=crate::owner_clock::monotonic_ns();
        let drawn""")
    s=once(s,"                s.frame = None;\n                s.skipped = Some(Skip::Undrawn);","                s.frame = None;\n                s.observation=None;\n                s.skipped = Some(Skip::Undrawn);")
    s=once(s,"            s.frame = Some(frame);\n            s.skipped = None;","""            s.buffer_seq=s.buffer_seq.saturating_add(1);
            s.observation=Some(BufferObservation{seq:s.buffer_seq,observed_ns});
            s.frame = Some(frame);
            s.skipped = None;""")
    # Both clear_frame and fail must retire the observation with its actual raw pixels.
    old="            s.frame = None;"
    # There are two remaining non-undrawn sites after the exact edit above.
    s=once(s,"""    pub fn clear_frame(&self) {
        if let Ok(mut s) = self.state.lock() {
            s.frame = None;
        }
    }""","""    pub fn clear_frame(&self) {
        if let Ok(mut s) = self.state.lock() {
            s.frame = None;s.observation=None;
        }
    }""")
    s=once(s,"""            s.frame = None;
            if s.error.is_none() {""","""            s.frame = None;s.observation=None;
            if s.error.is_none() {""")
    s=once(s,"""    pub fn wait_frame(&self, timeout: Duration) -> Result<RawFrame, String> {
        let deadline""","""    pub fn wait_frame(&self, timeout: Duration) -> Result<RawFrame, String> {
        self.wait_frame_observed(timeout).map(|(f,_)|f)
    }
    pub fn wait_frame_observed(&self,timeout:Duration)->Result<(RawFrame,Option<BufferObservation>),String>{
        let deadline""")
    s=once(s,"                return Ok(frame.clone());","                return Ok((frame.clone(),s.observation));")
    return s+'''
#[cfg(test)]
mod native_buffer_clock_tests {
    use super::*;
    #[test]
    fn cached_pipewire_buffer_observation_is_never_restamped_by_reader(){
        let slot=FrameSlot::new();
        let f=RawFrame{width:2,height:2,stride:8,format:PixelFormat::BGRX,data:vec![1;16]};
        slot.put(f.clone());let (_,a)=slot.wait_frame_observed(Duration::ZERO).unwrap();
        let (_,b)=slot.wait_frame_observed(Duration::ZERO).unwrap();
        assert_eq!(a,b);assert_eq!(a.unwrap().seq,1);
        slot.clear_frame();slot.put(f);let (_,c)=slot.wait_frame_observed(Duration::ZERO).unwrap();
        assert_eq!(c.unwrap().seq,2);
    }
}
'''
def patch_x11(s):
    s=once(s,"        let (mut canvas, owner) = self.grab_canvas(display, plan)?;","""        let capture_start=if self.owner_encoding.is_some(){crate::owner_clock::monotonic_ns()}else{None};
        let (mut canvas, owner) = self.grab_canvas(display, plan)?;""")
    s=once(s,"            Some(p)=>p.fit(canvas,plan.region),","            Some(p)=>p.fit_native(canvas,plan.region,\"x11_sync\",capture_start,None),")
    s=once(s,"    fn arm_detail(&mut self,r:CaptureDetailRequest)->bool{","""    fn owner_geometry_supported(&self)->bool{self.owner_encoding.is_some()}
    fn take_owner_geometry(&mut self)->Option<freefall_client_core::backend::CaptureGeometry>{
        self.owner_encoding.as_mut().and_then(|p|p.take_geometry())
    }
    fn arm_detail(&mut self,r:CaptureDetailRequest)->bool{""")
    return s
def patch_portal(s):
    s=once(s,"    fn wait_frame(&self, timeout: Duration) -> Result<RawFrame, String>;\n}","""    fn wait_frame(&self, timeout: Duration) -> Result<RawFrame, String>;
    fn wait_frame_observed(&self,timeout:Duration)->Result<(RawFrame,Option<crate::frames::BufferObservation>),String>{
        self.wait_frame(timeout).map(|f|(f,None))
    }
}""")
    s=once(s,"    pending: Option<Result<RawFrame, String>>,","    pending: Option<Result<(RawFrame,Option<crate::frames::BufferObservation>), String>>,")
    s=once(s,"if let Some(Ok(ref f)) = self.pending {","if let Some(Ok((ref f,_))) = self.pending {")
    s=once(s,"        let next = self.frames.wait_frame(portal::REFRESH_FRAME_TIMEOUT);\n        if let Ok(ref frame) = next {",
        "        let next = self.frames.wait_frame_observed(portal::REFRESH_FRAME_TIMEOUT);\n        if let Ok((ref frame,_)) = next {")
    s=once(s,"""        let f = match self.pending.take() {
            Some(res) => res?,
            None => self.frames.wait_frame(portal::REFRESH_FRAME_TIMEOUT)?,
        };""","""        let (f,observed) = match self.pending.take() {
            Some(res) => res?,
            None => self.frames.wait_frame_observed(portal::REFRESH_FRAME_TIMEOUT)?,
        };""")
    s=once(s,"            Some(p)=>p.fit(canvas,plan.region),","""            // This buffer may have been cached before a command. Do not
            // label producer receipt time, PTS guesses or grab time as a
            // proved physical compositor capture in the Host clock domain.
            Some(p)=>p.fit_native(canvas,plan.region,"portal_cached",None,observed),""")
    s=once(s,"    fn arm_detail(&mut self,r:CaptureDetailRequest)->bool{","""    fn owner_geometry_supported(&self)->bool{self.owner_encoding.is_some()}
    fn take_owner_geometry(&mut self)->Option<freefall_client_core::backend::CaptureGeometry>{
        self.owner_encoding.as_mut().and_then(|p|p.take_geometry())
    }
    fn arm_detail(&mut self,r:CaptureDetailRequest)->bool{""")
    return s
def patch_pw(s):
    return once(s,"""    fn wait_frame(&self, timeout: Duration) -> Result<RawFrame, String> {
        self.slot.wait_frame(timeout)
    }
}""","""    fn wait_frame(&self, timeout: Duration) -> Result<RawFrame, String> {
        self.slot.wait_frame(timeout)
    }
    fn wait_frame_observed(&self,timeout:Duration)->Result<(RawFrame,Option<crate::frames::BufferObservation>),String>{
        self.slot.wait_frame_observed(timeout)
    }
}""")
def patch_lib(s):return once(s,"pub mod owner_pixels;","pub mod owner_pixels;\npub mod owner_clock;")
def patch_cargo(s):
    return once(s,"[target.'cfg(target_os = \"linux\")'.dependencies]","[target.'cfg(target_os = \"linux\")'.dependencies]\nlibc = \"=0.2.191\"")
def patch_lock(s):
    old='name = "freefall-linux"\nversion = "0.3.1"\ndependencies = ['
    at=s.index(old);end=s.index("\n]",at);block=s[at:end]
    if '"libc"' in block:raise ValueError("libc already direct dependency")
    if ' "jpeg-encoder",' not in block:raise ValueError("locked JPEG dependency missing")
    return s[:at]+block.replace(' "jpeg-encoder",',' "jpeg-encoder",\n "libc",',1)+s[end:]
def prepare_native_geometry(stage):
    stage=Path(stage).resolve()
    edits={"clients/core/src/backend.rs":patch_backend,"clients/core/src/session.rs":patch_core,
        "clients/linux/src/owner_pixels.rs":patch_pixels,"clients/linux/src/frames.rs":patch_frames,
        "clients/linux/src/x11.rs":patch_x11,"clients/linux/src/portal_dbus.rs":patch_portal,
        "clients/linux/src/pw.rs":patch_pw,"clients/linux/src/lib.rs":patch_lib,
        "clients/linux/Cargo.toml":patch_cargo,"clients/Cargo.lock":patch_lock}
    target=stage/"clients/linux/src/owner_clock.rs";test=stage/"clients/core/tests/kouwen_frame_geometry.rs"
    if target.exists() or test.exists():raise FileExistsError(target)
    new={stage/p:f((stage/p).read_text()) for p,f in edits.items()}
    for p,s in new.items():p.write_text(s)
    base=Path(__file__).resolve().parent
    target.write_text((base/"owner_clock.rs").read_text());test.write_text((base/"test_frame_geometry.rs").read_text())
