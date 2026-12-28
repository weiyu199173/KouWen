"""Local nonsecret Wayland timing report from the original capture owner.
Diagnostic only: no strict frame identity, no authority, no action or screenshot.
Run after geometry, Portal diagnostics, command clock and target/pacing patches.
"""
from pathlib import Path
def once(s,a,b):
    if s.count(a)!=1:raise ValueError("portal acceptance report anchor "+a[:100])
    return s.replace(a,b,1)

def core_backend(s):
    return once(s,"    pub secure_same_uid:bool,pub family:&'static str,pub time_namespace_match:Option<bool>,",
'''    pub secure_same_uid:bool,pub family:&'static str,pub time_namespace_match:Option<bool>,
    // Exact code-artifact fingerprint at initial producer observation only.
    // Not a signed package review or current producer authorization.
    #[serde(serialize_with="serialize_portal_artifact")]
    pub artifact_sha256:Option<[u8;32]>,''').replace(
'''#[derive(Clone,Copy,Debug,PartialEq,Eq,serde::Serialize)]
pub struct PortalBufferDiagnostic''',
'''fn serialize_portal_artifact<S:serde::Serializer>(v:&Option<[u8;32]>,s:S)->Result<S::Ok,S::Error>{
    match v{
        Some(a)=>s.serialize_some(&a.iter().map(|b|format!("{b:02x}")).collect::<String>()),
        None=>s.serialize_none(),
    }
}
#[derive(Clone,Copy,Debug,PartialEq,Eq,serde::Serialize)]
pub struct PortalBufferDiagnostic''',1)

def core_session(s):
    s=once(s,"    owner_visual_mutation:bool,","    owner_visual_mutation:bool,\n    portal_probe:crate::portal_probe::PortalProbe,")
    s=once(s,"background_actions: 0,owner_visual_mutation:false,","background_actions: 0,owner_visual_mutation:false,portal_probe:Default::default(),")
    s=once(s,'''        self.b.capture.retire_detail();
        result
    }
    /// Capture and send one frame''','''        self.b.capture.retire_detail();
        if !matches!(&result,Ok(true)){self.portal_probe.retire();}
        result
    }
    /// Local diagnostic snapshot only. It carries no media or grant.
    pub fn take_portal_diagnostic(&mut self)->Option<Value>{
        if self.stopped {self.portal_probe.retire();}
        self.portal_probe.take()
    }
    pub fn enable_portal_diagnostic_report(&mut self){
        if self.owner_verified&&!self.stopped{self.portal_probe.enable();}
    }
    /// Capture and send one frame''')
    s=once(s,'''                self.send(ev::FRAME_META,&data)?;
            }else{self.send(ev::FRAME_META,&meta)?;}
        }else{self.send(ev::FRAME_META,&meta)?;}''',
'''                self.send(ev::FRAME_META,&data)?;
                if self.portal_probe.enabled()&&g.source_kind=="portal_cached" {
                    self.portal_probe.observe(crate::portal_probe::PortalObservation{
                        frame_seq:seq,display,capture_epoch:self.capture_epoch,layout_revision:self.geometry_revision,
                        scope_kind:if private{"private"}else{"screen"},scope_ref,clock_ref:g.clock_ref,
                        source_size:g.source_size,frame_size:size,buffer_seq:g.buffer_seq,
                        buffer_observed_ns:g.buffer_observed_ns,diagnostic:g.portal_diagnostic});
                }else{self.portal_probe.retire();}
            }else{self.portal_probe.retire();self.send(ev::FRAME_META,&meta)?;}
        }else{self.portal_probe.retire();self.send(ev::FRAME_META,&meta)?;}''')
    s=once(s,'''            if self.owner_verified{
                if let Some(expected)=self.native_command_clock_ref.as_ref(){
                    let stamp=self.b.capture.owner_command_clock().filter(|c|c.valid()&&&c.clock_ref==expected);
                    // A duplicate command id in one unsent results batch is
                    // ambiguous, so never retain its stamp as proof.
                    self.finished_command_clocks.entry(result.cmd_id.clone())
                        .and_modify(|v|*v=None).or_insert(stamp);
                }
            }
            self.finished.push(result);''','''            if self.owner_verified{
                let stamp=self.native_command_clock_ref.as_ref().and_then(|expected|
                    self.b.capture.owner_command_clock().filter(|c|c.valid()&&&c.clock_ref==expected));
                if self.portal_probe.active(){
                    if self.finished_command_clocks.contains_key(&result.cmd_id){
                        self.portal_probe.ambiguous_ack(&result.cmd_id);
                    }else if self.cfg.mode==Mode::Drive&&match lines::parse(&c.line){
                        Ok(Line::Click{..}|Line::Double{..}|Line::Drag{..}|Line::Press{..}|Line::Type{..})=>true,
                        Ok(Line::Scroll{dx,dy,..})=>dx!=0||dy!=0,_=>false
                    }{
                        // Only inspect the *already approved and run* native
                        // command and actual source frame, never initiate it.
                        self.portal_probe.note_ack(&c.cmd_id,c.frame_seq.or(c.seq),result.ok,stamp.clone());
                    }
                }
                if self.native_command_clock_ref.is_some(){
                    // A duplicate command id in one unsent results batch is
                    // ambiguous, so never retain its stamp as proof.
                    self.finished_command_clocks.entry(result.cmd_id.clone())
                        .and_modify(|v|*v=None).or_insert(stamp);
                }
            }
            self.finished.push(result);''')
    return s

def pw(s):
    s=once(s,'''secure_same_uid:false,family:"unknown",time_namespace_match:None};''',
        '''secure_same_uid:false,family:"unknown",time_namespace_match:None,artifact_sha256:None};''')
    s=once(s,'''                    d.time_namespace_match=std::fs::read_link(proc.join("ns/time")).ok().zip(
                        std::fs::read_link("/proc/self/ns/time").ok()).map(|(a,b)|a==b);''',
'''                    d.time_namespace_match=std::fs::read_link(proc.join("ns/time")).ok().zip(
                        std::fs::read_link("/proc/self/ns/time").ok()).map(|(a,b)|a==b);
                    // Expensive ELF fingerprint is an explicit local
                    // diagnostic only. Normal provenance/PTS stays intact.
                    if std::env::var("KOUWEN_LOCAL_PORTAL_REPORT_V1").ok().as_deref()==Some("1"){
                        d.artifact_sha256=crate::portal_build::artifact_sha256(&proc,d.family);
                    }''')
    return s

def prepare_portal_acceptance_report(stage):
    stage=Path(stage).resolve()
    core=stage/"clients/core/src";linux=stage/"clients/linux/src";here=Path(__file__).resolve().parent
    # Shared core typechecks without a PipeWire link; no devices on tests.
    for path,fun in (
      (core/"backend.rs",core_backend),(core/"session.rs",core_session),
      (core/"lib.rs",lambda s:once(s,"pub mod handoff_wire;","pub mod handoff_wire;\npub mod portal_probe;")),
      (core/"app_wire.rs",lambda s:once(s,"FirstProvider{data:FirstProviderFromBrain},Error",
            "FirstProvider{data:FirstProviderFromBrain},PortalDiagnostic{data:Value},Error")),
      (linux/"pw.rs",pw),
      (linux/"lib.rs",lambda s:once(s,"pub mod owner_clock;\npub mod portal;",
          "pub mod owner_clock;\n#[cfg(target_os=\"linux\")]\nmod portal_build;\npub mod portal;")),
      (linux/"owner_runtime.rs",lambda s:once(s,
        " pub fn take_frame_receipt(&mut self)->Option<FrameReceipt>{self.pending_frame.take()}",
        " pub fn take_frame_receipt(&mut self)->Option<FrameReceipt>{self.pending_frame.take()}\n pub fn take_portal_diagnostic(&mut self)->Option<Value>{self.client.take_portal_diagnostic()}")),
      (linux/"owner_runtime.rs",lambda s:once(s,
        "  if !no_screen{client.enable_gui_confirmations();}",
        "  if !no_screen{client.enable_gui_confirmations();}\n"
        "  // Optional acceptance report after the actual reviewed Gate.\n"
        "  // Existing frame metadata/geometry/producer evidence never depends on it.\n"
        "  if !no_screen&&review.is_some()&&std::env::var(\"KOUWEN_LOCAL_PORTAL_REPORT_V1\").as_deref()==Ok(\"1\"){client.enable_portal_diagnostic_report();}")),
      (linux/"owner_pipe.rs",lambda s:once(s,"  let update=owner.tick()?;",
        "  let update=owner.tick()?;\n  if let Some(data)=owner.take_portal_diagnostic(){emit(&events,&stop,UiEvent::PortalDiagnostic{data});}")),
    ):
        path.write_text(fun(path.read_text()))
    for dest,name in ((core/"portal_probe.rs","portal_probe.rs"),(linux/"portal_build.rs","portal_build.rs"),
                      (stage/"clients/core/tests/kouwen_portal_acceptance_report.rs","test_portal_acceptance_report.rs")):
        if dest.exists():raise ValueError("portal acceptance file exists")
        dest.write_text((here/name).read_text())
