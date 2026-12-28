"""Correlated actual Linux native command upper-bound in one clock domain.

Keep the original CommandResults and native owner. Only actual commands
whose native execution returned get a stamp; drained/cancelled or missing
clock reads carry null, never invented execution. No handoff schema changes.
"""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("native command clock anchor "+a[:120])
    return s.replace(a,b,1)
def backend(s):
    s=once(s,"pub trait Capture {",'''/// Actual native completion clock, not a command success/effect receipt.
#[derive(Clone,Debug,PartialEq,Eq,serde::Serialize)]
pub struct NativeCommandClock{
    pub clock_ref:String,pub mono_ns:u64,
}
impl NativeCommandClock{
    pub fn valid(&self)->bool{
        self.mono_ns>0&&self.mono_ns<(1u64<<63)&&self.clock_ref.strip_prefix("linux-monotonic:")
            .is_some_and(|s|s.len()==64&&s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)))
    }
}
pub trait Capture {
    /// Original owning backend's *local* CLOCK_MONOTONIC; never a cached
    /// capture PTS or a transport arrival. None is genuinely unavailable.
    fn owner_command_clock(&self)->Option<NativeCommandClock>{None}''')
    return s

def core(s):
    s=once(s,"    finished: Vec<CommandResult>,",'''    finished: Vec<CommandResult>,
    native_command_clock_ref:Option<String>,
    finished_command_clocks:std::collections::HashMap<String,Option<crate::backend::NativeCommandClock>>,''')
    s=once(s,"            finished: Vec::new(),",'''            finished: Vec::new(),
            native_command_clock_ref:None,finished_command_clocks:std::collections::HashMap::new(),''')
    s=once(s,'''        if self.handoff_wire_supported() {capabilities.push(crate::handoff_wire::KIND.into());}''','''        self.native_command_clock_ref=if self.cfg.platform.as_deref()==Some("linux")
            &&self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32)
            &&self.b.capture.owner_geometry_supported(){
            self.b.capture.owner_command_clock().filter(|c|c.valid()).map(|c|c.clock_ref)
        }else{None};
        if self.native_command_clock_ref.is_some(){capabilities.push("kouwen.command-clock.v1".into());}
        if self.handoff_wire_supported() {capabilities.push(crate::handoff_wire::KIND.into());}''')
    s=once(s,'''            let result = self.execute(&c);
            self.finished.push(result);''','''            let result = self.execute(&c);
            // After the original native run returned: this is a conservative
            // completion upper bound. Do not stamp a queued-but-never-run
            // action, and never use a received frame or receipt arrival time.
            if self.owner_verified{
                if let Some(expected)=self.native_command_clock_ref.as_ref(){
                    let stamp=self.b.capture.owner_command_clock().filter(|c|c.valid()&&&c.clock_ref==expected);
                    // A duplicate command id in one unsent results batch is
                    // ambiguous, so never retain its stamp as proof.
                    self.finished_command_clocks.entry(result.cmd_id.clone())
                        .and_modify(|v|*v=None).or_insert(stamp);
                }
            }
            self.finished.push(result);''')
    s=once(s,'''        let results = std::mem::take(&mut self.finished);
        self.results.extend(results.iter().cloned());
        self.send(ev::COMMAND_RESULTS, &CommandResults { results })''','''        let results = std::mem::take(&mut self.finished);
        let mut clocks=std::mem::take(&mut self.finished_command_clocks);
        self.results.extend(results.iter().cloned());
        if self.native_command_clock_ref.is_some()&&self.owner_verified{
            let mut data=serde_json::to_value(CommandResults{results}).map_err(|_|"native command results")?;
            let items=data.get_mut("results").and_then(Value::as_array_mut).ok_or("native command results")?;
            for item in items{
                let id=item.get("cmd_id").and_then(Value::as_str).ok_or("native command result id")?.to_owned();
                // The checked release path may have drained this id without
                // execution; null explicitly means no actual completion
                // sample, not a made-up timestamp. Legacy wire untouched.
                item["kouwen_command_clock"]=json!(clocks.remove(&id).flatten());
            }
            self.send(ev::COMMAND_RESULTS,&data)
        }else{self.send(ev::COMMAND_RESULTS, &CommandResults { results })}''')
    return s

def encoding(s):
    return once(s,"    pub fn take_geometry(&mut self)->Option<CaptureGeometry>{self.geometry.take()}",
        '''    pub fn take_geometry(&mut self)->Option<CaptureGeometry>{self.geometry.take()}
    pub fn command_clock(&self)->Option<freefall_client_core::backend::NativeCommandClock>{
        let c=freefall_client_core::backend::NativeCommandClock{clock_ref:self.clock_ref.clone()?,
            mono_ns:crate::owner_clock::monotonic_ns()?};
        c.valid().then_some(c)
    }''')

def x11(s):
    return once(s,'''    fn take_owner_geometry(&mut self)->Option<freefall_client_core::backend::CaptureGeometry>{''',
        '''    fn owner_command_clock(&self)->Option<freefall_client_core::backend::NativeCommandClock>{
        self.owner_encoding.as_ref().and_then(|p|p.command_clock())
    }
    fn take_owner_geometry(&mut self)->Option<freefall_client_core::backend::CaptureGeometry>{''')

def portal(s):
    return once(s,'''    fn take_owner_geometry(&mut self)->Option<freefall_client_core::backend::CaptureGeometry>{''',
        '''    fn owner_command_clock(&self)->Option<freefall_client_core::backend::NativeCommandClock>{
        self.owner_encoding.as_ref().and_then(|p|p.command_clock())
    }
    fn take_owner_geometry(&mut self)->Option<freefall_client_core::backend::CaptureGeometry>{''')

def prepare_native_command_clock(stage):
    stage=Path(stage).resolve()
    changes={"clients/core/src/backend.rs":backend,"clients/core/src/session.rs":core,
             "clients/linux/src/owner_pixels.rs":encoding,"clients/linux/src/x11.rs":x11,
             "clients/linux/src/portal_dbus.rs":portal}
    output={stage/p:fn((stage/p).read_text()) for p,fn in changes.items()}
    target=stage/"clients/core/tests/kouwen_native_command_clock.rs"
    if target.exists():raise FileExistsError(target)
    for p,s in output.items():p.write_text(s)
    target.write_text((Path(__file__).resolve().parent/"test_native_command_clock.rs").read_text())
