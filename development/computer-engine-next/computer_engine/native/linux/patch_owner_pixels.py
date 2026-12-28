"""Prepared-only original Linux owner's fixed light JPEG and local detail seam."""
from pathlib import Path
def once(s,a,b):
    if s.count(a)!=1:raise ValueError(f"owner pixels anchor: {a[:120]}")
    return s.replace(a,b,1)
def patch_backend(s):
    s=once(s,"pub trait Capture {","""/// A detail crop of the next SAME authorized source capture, requested in
/// the latest actual main-frame pixels. No external UI/model can issue this.
pub const MAX_DETAIL_WIDTH:u32=1920;
pub const MAX_DETAIL_BYTES:usize=2*1024*1024;
const MAX_RAW_DETAIL_AREA:u64=1920*1080;
#[derive(Debug,Clone,Copy,PartialEq)]
pub struct CaptureDetailRequest{
    pub from_seq:u32,pub expected_region:[f64;4],pub frame_size:[u32;2],pub rect:[u32;4],
}
impl CaptureDetailRequest{
    pub fn valid(&self)->bool{
        let [x,y,w,h]=self.rect;let [fw,fh]=self.frame_size;
        self.from_seq>0 && fw>0 && fh>0 && w>0 && h>0
            && x.checked_add(w).is_some_and(|n|n<=fw)
            && y.checked_add(h).is_some_and(|n|n<=fh)
            && self.expected_region.into_iter().all(f64::is_finite)
            && self.expected_region[2]>0. && self.expected_region[3]>0.
    }
    pub fn raw_rect(&self,src:[u32;2])->Option<[u32;4]>{
        if !self.valid()||src[0]==0||src[1]==0{return None}
        let [x,y,w,h]=self.rect;let [ew,eh]=self.frame_size;
        let x0=u64::from(x)*u64::from(src[0])/u64::from(ew);
        let y0=u64::from(y)*u64::from(src[1])/u64::from(eh);
        let x1=(u64::from(x.checked_add(w)?)*u64::from(src[0])).div_ceil(u64::from(ew));
        let y1=(u64::from(y.checked_add(h)?)*u64::from(src[1])).div_ceil(u64::from(eh));
        if x1>u64::from(src[0])||y1>u64::from(src[1])||x1<=x0||y1<=y0{return None}
        let area=(x1-x0)*(y1-y0);let total=u64::from(src[0])*u64::from(src[1]);
        if area>MAX_RAW_DETAIL_AREA||area>total/2{return None}
        Some([x0 as u32,y0 as u32,(x1-x0) as u32,(y1-y0) as u32])
    }
}
/// Local only, independent of the full frame mapping or input coordinates.
/// No Debug of private JPEG bytes.
pub struct CaptureDetailImage{
    pub request:CaptureDetailRequest,pub source_size:[u32;2],pub raw_rect:[u32;4],
    pub size:[u32;2],pub jpeg:Vec<u8>,
}
impl CaptureDetailImage{
    pub fn valid_for(&self,r:CaptureDetailRequest)->bool{
        let [_,_,w,h]=self.raw_rect;
        if self.request!=r||r.raw_rect(self.source_size)!=Some(self.raw_rect)||w==0||h==0{return false}
        let factor=w.div_ceil(MAX_DETAIL_WIDTH);
        self.size==[w/factor,h/factor] && self.size[0]>0&&self.size[1]>0
          && self.jpeg.starts_with(&[0xff,0xd8])&&self.jpeg.len()<=MAX_DETAIL_BYTES
    }
}
pub trait Capture {
    /// Legacy backends do not arm or expose an additional local observation.
    fn arm_detail(&mut self,_r:CaptureDetailRequest)->bool{false}
    fn take_detail(&mut self)->Option<CaptureDetailImage>{None}
    fn retire_detail(&mut self){}""")
    return s
def patch_session(s):
    s=once(s,"pub struct Client<T: Transport> {","""/// This ROI is an actual same-source local observation, not a Frame or a
/// second screen stream. Never map a native click using ROI coordinates.
pub struct NativeDetailObservation{
    pub frame_seq:u32,pub captured_at:f64,pub main_size:[u32;2],
    pub capture_region:[f64;4],pub detail:crate::backend::CaptureDetailImage,
    scope:CaptureScope,hide_password_managers:bool,
}
pub struct Client<T: Transport> {
    native_detail_request:Option<(crate::backend::CaptureDetailRequest,CaptureScope,bool)>,
    native_detail:Option<NativeDetailObservation>,""")
    s=once(s,"            stopped: false,","""            stopped: false,
            native_detail_request:None,
            native_detail:None,""")
    s=once(s,"""    /// Capture and send one frame if the scope allows it, then the target's
    /// element table (Private mode). Returns whether a frame was sent.
    pub fn capture_once(&mut self) -> Result<bool, String> {""","""    /// Actual owner local read-only detail request. Current scope/target and
    /// image recipient authorization belong to the trusted owner caller,
    /// never to a model/UI field. Main frame geometry is not changed.
    pub fn request_native_detail(&mut self,from_seq:u32,rect:[u32;4])->Result<(),String>{
        self.poll_user()?;
        if self.stopped||!self.owner_verified||self.session.is_none()
            || !self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32)
            || self.native_frame_seq()!=Some(from_seq)||self.guard.tripped().is_some()
            || self.native_detail_request.is_some()||self.native_detail.is_some(){
            return Err("local detail observation unavailable".into())
        }
        let (_,m)=self.frames.back().ok_or("no actual frame mapping")?;
        let r=crate::backend::CaptureDetailRequest{from_seq,expected_region:m.region,frame_size:m.frame,rect};
        if !r.valid()||!self.b.capture.arm_detail(r){return Err("local detail request unavailable".into())}
        self.native_detail_request=Some((r,self.cfg.scope.clone(),self.cfg.hide_password_managers));
        Ok(())
    }
    pub fn take_native_detail(&mut self,frame_seq:u32)->Option<NativeDetailObservation>{
        if self.poll_user().is_err()||self.stopped||!self.owner_verified||self.guard.tripped().is_some()
            || self.native_frame_seq()!=Some(frame_seq)
            || self.native_detail.as_ref().is_some_and(|d|d.scope!=self.cfg.scope||d.hide_password_managers!=self.cfg.hide_password_managers)
            || self.local_stop.as_ref().is_some_and(|f|f()){
            self.retire_native_detail();return None
        }
        if self.native_detail.as_ref().is_some_and(|d|d.frame_seq==frame_seq){self.native_detail.take()}else{None}
    }
    fn retire_native_detail(&mut self){
        self.native_detail_request=None;self.native_detail=None;self.b.capture.retire_detail();
    }
    /// Capture once on the existing owner. Detail is retired at next capture
    /// or any skipped/failed capture; it is never a backlog or raw cache.
    pub fn capture_once(&mut self) -> Result<bool,String>{
        self.native_detail=None;
        let result=self.capture_once_inner();
        self.native_detail_request=None;
        self.b.capture.retire_detail();
        result
    }
    /// Capture and send one frame if the scope allows it, then the target's
    /// element table (Private mode). Returns whether a frame was sent.
    fn capture_once_inner(&mut self) -> Result<bool, String> {""")
    s=once(s,"""        let captured = self.now();
        let frame = self.b.capture.grab(display, &plan)?;""","""        let request=self.native_detail_request.take().filter(|(r,scope,hide)|
            *scope==self.cfg.scope && *hide==self.cfg.hide_password_managers
            && r.expected_region==plan.region && self.native_frame_seq()==Some(r.from_seq));
        if request.is_none(){self.b.capture.retire_detail();}
        let captured = self.now();
        let frame = self.b.capture.grab(display, &plan)?;
        let detail=self.b.capture.take_detail().filter(|d|request.as_ref().is_some_and(|(r,_,_)|d.valid_for(*r)));""")
    s=once(s,"""        self.flush_native_draw_events()?;
        Ok(true)
    }

    fn send_table""","""        self.flush_native_draw_events()?;
        if let Some(detail)=detail{
            self.native_detail=Some(NativeDetailObservation{frame_seq:seq,captured_at:captured,
                main_size:size,capture_region:plan.region,detail,scope:self.cfg.scope.clone(),hide_password_managers:self.cfg.hide_password_managers});
        }
        Ok(true)
    }

    fn send_table""")
    s=once(s,"""                    self.queue.clear();
                    self.wake = None;
                    self.release_input();""","""                    self.retire_native_detail();
                    self.queue.clear();
                    self.wake = None;
                    self.release_input();""")
    s=once(s,"""        let result=self.release_result(true);
        let status=if result.is_err()""","""        self.retire_native_detail();
        let result=self.release_result(true);
        let status=if result.is_err()""")
    return s
def patch_lib(s):
    s=once(s,"pub mod pixels;","pub mod pixels;\npub mod owner_pixels;")
    s=once(s,"""pub fn real_backends(mode: Mode, private: Option<&str>) -> Result<Real, String> {
    #[cfg(target_os = "linux")]
    {
        linux::build(mode, private)
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = (mode, private);""","""pub fn real_backends(mode: Mode, private: Option<&str>) -> Result<Real, String> {
    real_backends_profile(mode,private,None)
}
pub(crate) fn real_owner_backends(mode:Mode,private:Option<&str>,profile:owner_pixels::OwnerFrameProfile)->Result<Real,String>{
    real_backends_profile(mode,private,Some(profile))
}
fn real_backends_profile(mode:Mode,private:Option<&str>,profile:Option<owner_pixels::OwnerFrameProfile>)->Result<Real,String>{
    #[cfg(target_os = "linux")]
    {
        linux::build(mode, private,profile)
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = (mode, private,profile);""")
    s=once(s,"    pub fn build(mode: Mode, private: Option<&str>) -> Result<Real, String> {",
        "    pub fn build(mode: Mode, private: Option<&str>,profile:Option<owner_pixels::OwnerFrameProfile>) -> Result<Real, String> {")
    s=once(s,"                let capture = x11::X11Capture::new(x, target)?;","""                let capture = x11::X11Capture::new(x, target)?.with_owner_profile(profile);""")
    s=once(s,"                let capture = portal_dbus::PortalCapture::new(session.clone(), frames, target)?;","""                let capture = portal_dbus::PortalCapture::new(session.clone(), frames, target)?.with_owner_profile(profile);""")
    return s
def common_capture(s):
    s=once(s,"use freefall_client_core::backend::{Capture, Frame, Input};",
        "use freefall_client_core::backend::{Capture, Frame, Input,CaptureDetailRequest,CaptureDetailImage};")
    s=once(s,"        let canvas = canvas.fit_width(pixels::frame_width());","""        let canvas=match self.owner_encoding.as_mut(){
            Some(p)=>p.fit(canvas,plan.region),
            None=>canvas.fit_width(pixels::frame_width()),
        };""")
    s=once(s,"    fn grab(&mut self,","""    fn arm_detail(&mut self,r:CaptureDetailRequest)->bool{
        self.owner_encoding.as_mut().is_some_and(|p|p.arm(r))
    }
    fn take_detail(&mut self)->Option<CaptureDetailImage>{self.owner_encoding.as_mut().and_then(|p|p.take())}
    fn retire_detail(&mut self){if let Some(p)=self.owner_encoding.as_mut(){p.retire();}}
    fn grab(&mut self,""")
    return s
def patch_x11(s):
    s=common_capture(s)
    s=once(s,"    private_ok: bool,\n}","    private_ok: bool,\n    owner_encoding:Option<crate::owner_pixels::OwnerEncoding>,\n}")
    s=once(s,"            private_ok,\n        })","            private_ok,\n            owner_encoding:None,\n        })")
    s=once(s,"    fn owned(&self) -> Vec<Owned> {","""    pub(crate) fn with_owner_profile(mut self,profile:Option<crate::owner_pixels::OwnerFrameProfile>)->Self{
        self.owner_encoding=profile.map(crate::owner_pixels::OwnerEncoding::new);self
    }
    fn owned(&self) -> Vec<Owned> {""")
    return s
def patch_portal(s):
    s=common_capture(s)
    s=once(s,"    pending: Option<Result<RawFrame, String>>,\n}","    pending: Option<Result<RawFrame, String>>,\n    owner_encoding:Option<crate::owner_pixels::OwnerEncoding>,\n}")
    s=once(s,"            pending: None,\n        })","            pending: None,\n            owner_encoding:None,\n        })")
    s=once(s,"    fn frame_size(&self) -> [u32; 2] {","""    pub(crate) fn with_owner_profile(mut self,profile:Option<crate::owner_pixels::OwnerFrameProfile>)->Self{
        self.owner_encoding=profile.map(crate::owner_pixels::OwnerEncoding::new);self
    }
    fn frame_size(&self) -> [u32; 2] {""")
    return s
def patch_owner(s):
    s=once(s,"Real,CLIENT_NAME,real_backends,require_monitor","Real,CLIENT_NAME,real_owner_backends,require_monitor")
    s=once(s,"    let real=real_backends(mode,private)?;","""    let real=real_owner_backends(mode,private,crate::owner_pixels::OwnerFrameProfile::Light)?;""")
    s=once(s," pub fn take_frame_receipt(&mut self)->Option<FrameReceipt>{self.pending_frame.take()}",""" pub fn take_frame_receipt(&mut self)->Option<FrameReceipt>{self.pending_frame.take()}
 // Trusted local owner only; no new external wire/UI/model input operation.
 pub fn request_local_detail(&mut self,from_seq:u32,rect:[u32;4])->Result<(),String>{self.client.request_native_detail(from_seq,rect)}
 pub fn take_local_detail(&mut self,frame_seq:u32)->Option<freefall_client_core::session::NativeDetailObservation>{self.client.take_native_detail(frame_seq)}""")
    return s
def prepare_owner_pixels(stage):
    stage=Path(stage).resolve()
    if "handoff_wire" not in (stage/"clients/core/src/session.rs").read_text():raise ValueError("not prepared Linux owner")
    edits={"clients/core/src/backend.rs":patch_backend,"clients/core/src/session.rs":patch_session,
        "clients/linux/src/lib.rs":patch_lib,"clients/linux/src/x11.rs":patch_x11,
        "clients/linux/src/portal_dbus.rs":patch_portal,"clients/linux/src/owner_runtime.rs":patch_owner}
    new={stage/p:f((stage/p).read_text()) for p,f in edits.items()}
    target=stage/"clients/linux/src/owner_pixels.rs";test=stage/"clients/core/tests/kouwen_owner_detail.rs"
    if target.exists() or test.exists():raise FileExistsError(target)
    for p,s in new.items():p.write_text(s)
    base=Path(__file__).resolve().parent
    target.write_text((base/"owner_pixels.rs").read_text())
    test.write_text((base/"test_owner_detail.rs").read_text())
