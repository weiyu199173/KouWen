"""Strict Linux-owner release receipts, applied only in an isolated native stage.

Existing NACK/Stop is preserved; only the trusted local owner may use the
checked handoff API. The receipt proves backend release, not action effect.
"""
from pathlib import Path

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"release receipt expected exactly one anchor: {old[:120]}")
    return s.replace(old, new, 1)

def patch_backend(s):
    return once(s, "    /// Keys and buttons the agent holds down now", """    /// True only for a backend wired to retain uncertain cleanup for this owner.
    fn release_receipt_supported(&self) -> bool { false }
    /// Backend is incapable of native key/button holds (AX-only).
    fn native_input_never_held(&self) -> bool { false }
    /// Sticky uncertainty; a later empty Held set is not a successful cleanup.
    fn release_is_unknown(&self) -> bool { false }
    /// Keys and buttons the agent holds down now""")

def patch_session(s):
    s=once(s,"pub struct Client<T: Transport> {",'''/// Native clock and frame floor identify the actual release boundary. A
/// Released receipt is not the visual/effect readback of any action.
#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize)]
#[serde(rename_all="snake_case")]
pub enum NativeReleaseStatus { Released, Unknown, NotRequired }
#[derive(Debug, Clone, PartialEq, serde::Serialize)]
pub struct NativeReleaseReceipt {
    pub session: String,
    pub handoff_seq: u64,
    pub handoff_id: String,
    pub status: NativeReleaseStatus,
    pub at: f64,
    pub frame_floor: u32,
    pub cancelled_cmd_ids: Vec<String>,
    pub released: Vec<String>,
}
struct HandoffPause {
    seq: u64,
    id: String,
    frame_floor: u32,
    proved: bool,
}
pub struct Client<T: Transport> {
    release_unknown: bool,
    last_handoff_seq: u64,
    handoff_pause: Option<HandoffPause>,''')
    s=once(s,"            stopped: false,","""            stopped: false,
            release_unknown: false,
            last_handoff_seq: 0,
            handoff_pause: None,""")
    s=once(s,"""    pub fn release_input(&mut self) -> Vec<String> {
        self.release(true)
    }

    fn release(&mut self, back: bool) -> Vec<String> {
        if self.cfg.mode.posts_nothing() {
            return Vec::new();
        }
        let res = if back {
            self.b.input.let_go()
        } else {
            self.b.input.release_all()
        };
        match res {
            Ok(names) => names,
            Err(e) => {
                self.log.push(format!("release failed: {e}"));
                Vec::new()
            }
        }
    }""","""    pub fn release_input(&mut self) -> Vec<String> {
        self.release_result(true).unwrap_or_default()
    }

    /// A backend may discard local Held even when the OS rejects a release.
    /// Do not reconstruct success from an empty list or from a later retry.
    pub fn release_is_unknown(&self) -> bool {
        self.release_unknown || self.b.input.release_is_unknown()
    }
    fn input_blocked(&self) -> bool {
        self.release_is_unknown() || self.handoff_pause.is_some()
    }
    fn release_result(&mut self, back: bool) -> Result<Vec<String>, String> {
        if self.cfg.mode.posts_nothing() {
            return Ok(Vec::new());
        }
        let res = if back { self.b.input.let_go() } else { self.b.input.release_all() };
        match res {
            Ok(names) => {
                if self.b.input.release_is_unknown() || !self.b.input.held().is_empty() {
                    self.release_unknown = true;
                }
                Ok(names)
            }
            Err(e) => {
                self.release_unknown = true;
                self.log.push(format!("release failed: {e}"));
                Err("input_release_unknown".into())
            }
        }
    }""")
    s=once(s,"""            let released = self.release(false);
            return Ok(json!({ "via": "hid-events", "released": released }));""","""            let released = self.release_result(false)?;
            if self.release_is_unknown() { return Err("input_release_unknown".into()); }
            return Ok(json!({ "via": "hid-events", "released": released }));""")
    s=once(s,"""        if self.stopped {
            return Err("bad_command: stopped by the user".into());
        }
        // Legacy drawings""","""        if self.stopped {
            return Err("bad_command: stopped by the user".into());
        }
        if self.release_is_unknown() { return Err("input_release_unknown".into()); }
        if self.handoff_pause.is_some() { return Err("input_handoff_pending".into()); }
        // Legacy drawings""")
    s=once(s,"""                && !self.stopped
            {
                let now = Instant::now();""","""                && !self.stopped && !self.input_blocked()
            {
                let now = Instant::now();""")
    s=once(s,"if self.owner_verified&&!self.stopped&&self.cfg.mode!=Mode::DryRun&&env.session==self.session {",
             "if self.owner_verified&&!self.stopped&&!self.input_blocked()&&self.cfg.mode!=Mode::DryRun&&env.session==self.session {")
    s=once(s,"if !self.stopped&&self.owner_verified&&let Some(pending)=self.gui_confirmations.as_mut(){",
             "if !self.stopped&&!self.input_blocked()&&self.owner_verified&&let Some(pending)=self.gui_confirmations.as_mut(){")
    s=once(s,"let approved = self.cfg.confirm == ConfirmPolicy::Approve && !self.stopped;",
             "let approved = self.cfg.confirm == ConfirmPolicy::Approve && !self.stopped && !self.input_blocked();")
    s=once(s,'if self.stopped||!self.owner_verified{return Err("owner stopped or unverified".into())}',
             'if self.stopped||self.input_blocked()||!self.owner_verified{return Err("owner stopped or unverified".into())}')
    s=once(s,"""    fn interrupt_pending(&mut self, scope: NackScope) -> Result<(), String> {
        let released = self.release_input();""","""    /// Trusted LOCAL owner only: the Host must already have frozen the
    /// original task and validated task/revision/authorization. No wire JSON
    /// may call this merely by asserting a task ID.
    pub fn interrupt_owner_actions_checked(&mut self, seq:u64, id:&str) -> Result<NativeReleaseReceipt,String> {
        self.poll_user()?;
        if self.stopped || !self.owner_verified || self.session.is_none()
            || !self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32)
            || seq<=self.last_handoff_seq || self.handoff_pause.is_some()
            || id.len()!=64 || !id.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)) {
            return Err("native handoff unavailable".into());
        }
        self.last_handoff_seq=seq;
        self.handoff_pause=Some(HandoffPause{seq,id:id.to_owned(),frame_floor:self.seq,proved:false});
        let (status,released,cmd_ids,at)=self.interrupt_pending_result(NackScope::UserInput)?;
        let p=self.handoff_pause.as_mut().expect("same owner lane");
        p.proved=status!=NativeReleaseStatus::Unknown;
        Ok(NativeReleaseReceipt{
            session:self.session.clone().expect("verified owner"),handoff_seq:seq,handoff_id:id.to_owned(),
            status,at,frame_floor:p.frame_floor,cancelled_cmd_ids:cmd_ids,released,
        })
    }

    /// Trusted LOCAL continuation only, after independent effect/target,
    /// authorization and exact FrameIdentity validation by the original
    /// Host. The existing captured frame is reused, never recaptured here.
    pub fn resume_owner_actions_checked(&mut self, seq:u64, id:&str, frame_seq:u32) -> Result<(),String> {
        if self.poll_user()?!=Decision::Ignore || self.stopped || !self.owner_verified
            || self.release_is_unknown() || self.frames_held.is_some() {
            return Err("native handoff unavailable".into());
        }
        let Some(p)=self.handoff_pause.as_ref() else {return Err("native handoff unavailable".into());};
        if !p.proved || p.seq!=seq || p.id!=id || frame_seq<=p.frame_floor
            || !self.frames.iter().any(|(s,_)|*s==frame_seq) {
            return Err("native handoff frame not retained or release not proved".into());
        }
        self.handoff_pause=None;
        Ok(())
    }
    fn interrupt_pending(&mut self, scope: NackScope) -> Result<(), String> {
        self.interrupt_pending_result(scope).map(|_|())
    }
    fn interrupt_pending_result(&mut self, scope:NackScope) -> Result<(NativeReleaseStatus,Vec<String>,Vec<String>,f64),String> {
        let result=self.release_result(true);
        let status=if result.is_err() || self.release_is_unknown() {NativeReleaseStatus::Unknown}
            else if self.cfg.mode.posts_nothing() || self.b.input.native_input_never_held() {NativeReleaseStatus::NotRequired}
            else if self.b.input.release_receipt_supported(){NativeReleaseStatus::Released}
            else {NativeReleaseStatus::Unknown};
        let released=result.unwrap_or_default();""")
    s=once(s,"""        let nack = InputNack {
            scope,
            cmd_ids,
            released,
        };
        self.send(ev::INPUT_NACK, &nack)?;
        self.send_results()
    }""","""        let nack = InputNack {
            scope,
            cmd_ids:cmd_ids.clone(),
            released:released.clone(),
        };
        self.send(ev::INPUT_NACK, &nack)?;
        self.send_results()?;
        Ok((status,released,cmd_ids,at))
    }""")
    return s

def patch_linux_input(s):
    s=once(s,"/// Let go of everything in "+chr(96)+"held"+chr(96)+" with "+chr(96)+"events_for"+chr(96),"""/// A failed PlannedEvent can have expanded into multiple native operations.
pub fn drive_post_tracked(
    held:&mut Held, events:&[PlannedEvent], unknown:&mut bool,
    send:impl FnMut(&PlannedEvent)->Result<(),String>,
)->Result<&'static str,String>{
    if *unknown {return Err("input_release_unknown".into())}
    let result=drive_post(held,events,send);
    if result.is_err(){*unknown=true;}
    result
}

/// Let go of everything in `held` with `events_for`""")
    s=once(s,"impl Input for ElementsOnly {","""impl Input for ElementsOnly {
    fn release_receipt_supported(&self)->bool{true}
    fn native_input_never_held(&self)->bool{true}""")
    return s+'''
#[cfg(test)]
mod kouwen_release_tracking_tests {
    use super::*;
    #[test]
    fn failed_expanded_event_and_empty_bookkeeping_never_reopen_input(){
        let mut held=Held::default();
        let mut unknown=false;
        let events=vec![PlannedEvent::KeyDown{key:"shift".into()},PlannedEvent::Unicode{text:"x".into()}];
        let mut sent=0;
        let r=drive_post_tracked(&mut held,&events,&mut unknown,|e|{
            sent+=1;
            if matches!(e,PlannedEvent::Unicode{..}|PlannedEvent::KeyUp{..}){Err("fixture OS rejected operation".into())}else{Ok(())}
        });
        assert!(r.is_err());assert!(unknown);assert!(held.is_empty());assert_eq!(sent,3);
        assert!(release_with(&mut held,Held::let_go_events,|_|Ok(())).unwrap().is_empty());
        let previous=sent;
        assert!(drive_post_tracked(&mut held,&events,&mut unknown,|_|{sent+=1;Ok(())}).is_err());
        assert_eq!(sent,previous);assert!(unknown);
    }
}
'''

def patch_portal(s):
    s=once(s,"    private: bool,\n    held: Held,\n}","    private: bool,\n    held: Held,\n    release_unknown: bool,\n}")
    s=once(s,"            held: Held::default(),","            held: Held::default(),\n            release_unknown:false,")
    s=once(s,"""        input::release_with(&mut self.held, events_for, |event| send_event(session, private, event))""",
             """        let result=input::release_with(&mut self.held, events_for, |event| send_event(session, private, event));
        if result.is_err(){self.release_unknown=true;}
        result""")
    s=once(s,"""        input::drive_post(&mut self.held, events, |event| send_event(session, private, event))""",
             """        input::drive_post_tracked(&mut self.held, events, &mut self.release_unknown, |event| send_event(session, private, event))""")
    s=once(s,"    fn held(&self) -> Vec<String> {", """    fn release_receipt_supported(&self)->bool{true}
    fn release_is_unknown(&self)->bool{self.release_unknown}
    fn held(&self) -> Vec<String> {""")
    return s

def patch_x11(s):
    s=once(s,"pub struct XTestInput {\n    x: X11,\n    held: Held,\n}","pub struct XTestInput {\n    x: X11,\n    held: Held,\n    release_unknown:bool,\n}")
    s=once(s,"            held: Held::default(),","            held: Held::default(),\n            release_unknown:false,")
    s=once(s,"""        let released = input::release_with(&mut self.held, events_for, |event| send_event(x, event));
        let _ = x.conn.sync();
        released""","""        let released = input::release_with(&mut self.held, events_for, |event| send_event(x, event, true));
        let sync=x.conn.sync().map_err(e);
        let result=released.and_then(|names|sync.map(|()|names));
        if result.is_err(){self.release_unknown=true;}
        result""")
    s=once(s,"""fn fake(x: &X11, kind: u8, detail: u8, px: i16, py: i16) -> Result<(), String> {
    x.conn.xtest_fake_input(kind, detail, 0, x.root, px, py, 0).map_err(e)?;
    Ok(())
}""","""fn fake(x: &X11, kind:u8,detail:u8,px:i16,py:i16,checked:bool)->Result<(),String>{
    let cookie=x.conn.xtest_fake_input(kind,detail,0,x.root,px,py,0).map_err(e)?;
    // Release requires the X server's checked result, not just a queued XTest
    // request. Key/button up in ordinary commands is checked too: otherwise
    // Held can forget a release that the X server actually refused.
    if checked || matches!(kind,xproto::KEY_RELEASE_EVENT|xproto::BUTTON_RELEASE_EVENT) { cookie.check().map_err(e)?; }
    Ok(())
}""")
    s=once(s,"fn key(x: &X11, keysym: u32, press: bool) -> Result<(), String> {","fn key(x: &X11, keysym: u32, press: bool, checked:bool) -> Result<(), String> {")
    for old in ("fake(x, xproto::KEY_PRESS_EVENT, s, 0, 0)?","fake(x, kind, code, 0, 0)?",
                "fake(x, xproto::KEY_RELEASE_EVENT, s, 0, 0)?","fake(x, xproto::MOTION_NOTIFY_EVENT, 0, px.floor() as i16, py.floor() as i16)?",
                "fake(x, kind, keysyms::x_button(button), 0, 0)?","fake(x, xproto::BUTTON_PRESS_EVENT, x_button, 0, 0)?",
                "fake(x, xproto::BUTTON_RELEASE_EVENT, x_button, 0, 0)?"):
        s=once(s,old,old[:-2]+", checked)?")
    old="fake(x, kind, spare, 0, 0)?"
    if s.count(old)!=2:raise ValueError("XTest dynamic-key anchors")
    s=s.replace(old,"fake(x, kind, spare, 0, 0, checked)?")
    s=once(s,"fn send_event(x: &X11, event: &PlannedEvent) -> Result<(), String> {","fn send_event(x: &X11, event: &PlannedEvent, checked:bool) -> Result<(), String> {")
    s=once(s,"key(x, keysym, press)?,","key(x, keysym, press, checked)?,")
    s=once(s,"""        let via = input::drive_post(&mut self.held, events, |event| send_event(x, event))?;
        x.conn.sync().map_err(e)?;
        Ok(via)""","""        let via=input::drive_post_tracked(&mut self.held, events, &mut self.release_unknown, |event| send_event(x,event,false))?;
        if let Err(err)=x.conn.sync().map_err(e){self.release_unknown=true;return Err(err);}
        Ok(via)""")
    s=once(s,"    fn held(&self) -> Vec<String> {", """    fn release_receipt_supported(&self)->bool{true}
    fn release_is_unknown(&self)->bool{self.release_unknown}
    fn held(&self) -> Vec<String> {""")
    return s

def patch_linux_owner(s):
    return once(s," pub fn interrupt(&mut self)->Result<(),String>{self.client.interrupt_owner_actions()}",""" pub fn interrupt(&mut self)->Result<(),String>{self.client.interrupt_owner_actions()}
 // These are local owner-lane methods, not publicly accepted JSON operations.
 pub fn handoff_release(&mut self,seq:u64,id:&str)->Result<freefall_client_core::session::NativeReleaseReceipt,String>{
  self.client.interrupt_owner_actions_checked(seq,id)
 }
 pub fn handoff_resume(&mut self,seq:u64,id:&str,verified_frame_seq:u32)->Result<(),String>{
  self.client.resume_owner_actions_checked(seq,id,verified_frame_seq)
 }""")

def prepare_release_receipt(stage):
    stage=Path(stage).resolve()
    if not (stage/"clients/core/src/session.rs").is_file():raise ValueError("not staged owner")
    # Original source path has no common authenticated owner hook. Refuse it.
    if "interrupt_owner_actions" not in (stage/"clients/core/src/session.rs").read_text():
        raise ValueError("first apply the common owner patch in a separate stage")
    changes={
        "clients/core/src/backend.rs":patch_backend,
        "clients/core/src/session.rs":patch_session,
        "clients/linux/src/input.rs":patch_linux_input,
        "clients/linux/src/portal_dbus.rs":patch_portal,
        "clients/linux/src/x11.rs":patch_x11,
        "clients/linux/src/owner_runtime.rs":patch_linux_owner,
    }
    new={stage/p:fn((stage/p).read_text()) for p,fn in changes.items()}
    test=stage/"clients/core/tests/kouwen_release_receipt.rs"
    if test.exists():raise FileExistsError(test)
    for p,s in new.items():p.write_text(s)
    test.write_text(Path(__file__).with_name("test_release_receipt.rs").read_text())
