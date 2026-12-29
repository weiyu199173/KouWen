"""Reviewed C2 actual client.state and checked single XTest wheel delivery.

Legacy and C1 paths never emit these new periodic reports or use this narrow
checked wheel branch. Only the existing selected-display native owner runs
input; no fake held=[], app names, extra model calls, or replay.
"""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("C2 state anchor "+a[:100])
    return s.replace(a,b,1)

def backend(s):
    return once(s,'''    fn owner_c2_focus_supported(&self)->bool{false}''','''    fn owner_c2_focus_supported(&self)->bool{false}
    /// Actual selected-display pointer when the reviewed native C2 owner can
    /// query it. A backend without positive evidence never invents a point.
    fn owner_c2_pointer(&self,_bounds:[f64;4])->Option<crate::protocol::Point>{None}
    /// One actual checked wheel pair, consumed only for its original result.
    fn take_owner_c2_scroll_checked(&mut self)->bool{false}''')

def client(s):
    s=once(s,'    c2_task:Option<u64>,','''    c2_task:Option<u64>,
    c2_state_probe_at:Option<Instant>,''')
    s=once(s,'c2_task:None,c2_focus_receipts:','c2_task:None,c2_state_probe_at:None,c2_focus_receipts:')
    s=once(s,'    fn c2_focus_capable(&self)->bool{','''    /// Reviewed original X11 owner state, never a synthetic empty report.
    /// The existing protocol's held field means keys/buttons held by the
    /// native agent; user physical input is independently checked at post.
    /// The native owner calls this only after the real recipient Gate.
    pub fn report_owner_c2_state(&mut self,force:bool)->Result<bool,String>{
        if !self.cfg.c2_focus||!self.owner_verified||self.stopped||self.input_blocked()
            ||self.cfg.mode!=Mode::Drive||!self.cfg.drive_consent
            ||self.cfg.platform.as_deref()!=Some("linux")
            ||self.native_display_signature.is_none()||self.native_command_clock_ref.is_none()
            ||self.b.input.release_is_unknown()||!self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32){
            return Ok(false)
        }
        let CaptureScope::FullScreen{display}=&self.cfg.scope else{return Ok(false)};
        let now=Instant::now();
        if !force&&self.c2_state_probe_at.is_some_and(|t|now.duration_since(t)<Duration::from_millis(500)){
            return Ok(false)
        }
        self.c2_state_probe_at=Some(now);
        let Some(bounds)=self.b.capture.display_bounds(*display)else{return Ok(false)};
        let Some(point)=self.b.input.owner_c2_pointer(bounds)else{return Ok(false)};
        if !point.x.is_finite()||!point.y.is_finite()||bounds.iter().any(|v|!v.is_finite())
            ||bounds[2]<=0.||bounds[3]<=0.||point.x<bounds[0]||point.y<bounds[1]
            ||point.x>=bounds[0]+bounds[2]||point.y>=bounds[1]+bounds[3]{return Ok(false)}
        let held=self.b.input.held();
        if self.b.input.release_is_unknown(){return Ok(false)}
        self.send_state(held,point,None)?;
        Ok(true)
    }
    fn c2_focus_capable(&self)->bool{''')
    s=once(s,'''        let results = std::mem::take(&mut self.finished);
        let mut clocks=std::mem::take(&mut self.finished_command_clocks);''','''        // Original run_queue has completed the actual native post and
        // recorded its monotonic completion bound. Publish corresponding
        // positive held/pointer state BEFORE the original ACK on this same
        // authenticated socket. No fabricated state if native query failed.
        self.report_owner_c2_state(true)?;
        let results = std::mem::take(&mut self.finished);
        let mut clocks=std::mem::take(&mut self.finished_command_clocks);''')
    s=once(s,'''        let via = self.post(&c.cmd_id, &events, target)?;
        if self.cfg.c2_focus{''','''        let via = self.post(&c.cmd_id, &events, target)?;
        let checked_c2_scroll=self.cfg.c2_focus&&matches!(&line,Line::Scroll{..})
            &&self.b.input.take_owner_c2_scroll_checked();
        if self.cfg.c2_focus{''')
    s=once(s,'''        Ok(json!({ "via": via }))
    }

    fn post(''','''        let mut result=json!({"via":via});
        if checked_c2_scroll{
            result["kouwen_c2_scroll"]=json!({"motion_checked":true,"pointer_reached":true,
                "target_child_present":true,"wheel_pair_checked":true});
        }
        Ok(result)
    }

    fn post(''')
    return s

def owner(s):
    s=once(s,'''  if !no_screen{client.enable_gui_confirmations();}''','''  if !no_screen{client.enable_gui_confirmations();}
  // Real Gate already accepted this exact selected recipient/input range.
  client.report_owner_c2_state(true)?;''')
    s=once(s,'''  let event=if self.client.stopped(){None}else{self.client.pump(wait)?};
  self.client.poll_user()?;''','''  let event=if self.client.stopped(){None}else{self.client.pump(wait)?};
  self.client.poll_user()?;
  // Also while idle; rate limited by the original Client, not a duplicate
  // capture or synthetic key/attention event.
  self.client.report_owner_c2_state(false)?;''')
    return s

def x11(s):
    s=once(s,'''    c2:Option<C2Focus>,
    held: Held,''','''    c2:Option<C2Focus>,
    c2_reviewed:bool,
    c2_scroll_checked:bool,
    held: Held,''')
    s=once(s,'''            c2:None,
            held: Held::default(),''','''            c2:None,c2_reviewed:false,c2_scroll_checked:false,
            held: Held::default(),''')
    s=once(s,'''        if secret.len()<32||self.c2.is_some(){return false}
        let Some(probe)=crate::c2_focus_probe::FocusProbe::connect()else{return false};''','''        if secret.len()<32||self.c2_reviewed{return false}
        // Even if the metadata-only AT-SPI service is unavailable, this is
        // still the exact reviewed C2 pointer lane (never legacy/C1).
        self.c2_reviewed=true;
        let Some(probe)=crate::c2_focus_probe::FocusProbe::connect()else{return false};''')
    s=once(s,'''    fn owner_c2_focus_supported(&self)->bool{self.c2.is_some()}''','''    fn owner_c2_focus_supported(&self)->bool{self.c2.is_some()}
    fn owner_c2_pointer(&self,bounds:[f64;4])->Option<freefall_client_core::protocol::Point>{
        if !self.c2_reviewed||self.release_unknown{return None}
        let p=self.x.conn.query_pointer(self.x.root).ok()?.reply().ok()?;
        let x=f64::from(p.root_x);let y=f64::from(p.root_y);
        (p.same_screen&&p.root==self.x.root&&bounds.iter().all(|v|v.is_finite())
            &&bounds[2]>0.&&bounds[3]>0.&&x>=bounds[0]&&x<bounds[0]+bounds[2]
            &&y>=bounds[1]&&y<bounds[1]+bounds[3])
            .then_some(freefall_client_core::protocol::Point{x,y})
    }
    fn take_owner_c2_scroll_checked(&mut self)->bool{std::mem::take(&mut self.c2_scroll_checked)}''')
    s=once(s,'''fn c2_input_idle(x:&X11)->bool{''','''// One original retained-frame mouse move followed by one actual wheel
// pair. X11 cursor coordinates are signed 16-bit in XTest; do not silently
// cast an out-of-range coordinate into a different client/window.
fn c2_wheel_target(events:&[PlannedEvent])->Option<(i16,i16)>{
    let [PlannedEvent::MouseMove{x,y},PlannedEvent::Scroll{dx,dy}]=events else{return None};
    if *dx!=0||*dy==0||!x.is_finite()||!y.is_finite()
        ||x.floor()<i16::MIN as f64||x.floor()>i16::MAX as f64
        ||y.floor()<i16::MIN as f64||y.floor()>i16::MAX as f64{return None}
    let buttons=keysyms::scroll_buttons(*dx,*dy);
    matches!(buttons.as_slice(),[(4|5,1)]).then_some((x.floor() as i16,y.floor() as i16))
}
fn c2_pointer_reached(x:&X11,point:(i16,i16))->Result<(),&'static str>{
    const UNAVAILABLE:&str="C2 actual pointer target unavailable; wheel not posted";
    let q=x.conn.query_pointer(x.root).ok().and_then(|c|c.reply().ok()).ok_or(UNAVAILABLE)?;
    if !q.same_screen||q.root!=x.root||(q.root_x,q.root_y)!=point||q.child==x11rb::NONE{return Err(UNAVAILABLE)}
    // No app names, window titles, or broad window enumeration. Walk only the
    // actual pointer child path and reject a *known* own native/parent GUI
    // surface (e.g. an orb/bubble input shape intercepting the wheel).
    // Missing WM pid is unknown, never reported as proven external.
    let mut child=q.child;
    let native=std::process::id();let parent=unsafe{libc::getppid()} as u32;
    for _ in 0..24{
        if x.prop32(child,x.atoms.wm_pid,AtomEnum::CARDINAL,1).iter().any(|pid|*pid!=0&&(*pid==native||*pid==parent)){
            return Err("C2 own surface at actual pointer; wheel not posted")
        }
        let p=x.conn.query_pointer(child).ok().and_then(|c|c.reply().ok()).ok_or(UNAVAILABLE)?;
        if !p.same_screen||p.root!=x.root||(p.root_x,p.root_y)!=point{return Err(UNAVAILABLE)}
        if p.child==x11rb::NONE{return Ok(())}
        if p.child==child||p.child==x.root{return Err(UNAVAILABLE)}
        child=p.child;
    }
    Err(UNAVAILABLE)
}
fn c2_input_idle(x:&X11)->bool{''')
    s=once(s,'''        if mode != Mode::Drive {
            return input::ElementsOnly.post(events, mode, target);
        }
        if self.user_holds_modifier()? {''','''        self.c2_scroll_checked=false;
        if mode != Mode::Drive {
            return input::ElementsOnly.post(events, mode, target);
        }
        if self.user_holds_modifier()? {''')
    s=once(s,'''        let x = &self.x;
        let via=input::drive_post_tracked(&mut self.held, events, &mut self.release_unknown, |event| send_event_checked_focus(x,event,false,focus))?;''','''        let x = &self.x;
        if self.c2_reviewed&&events.iter().any(|e|matches!(e,PlannedEvent::Scroll{..})){
            let point=c2_wheel_target(events).ok_or("C2 requires one exact mapped vertical wheel pair")?;
            if !self.held.names().is_empty()||!c2_input_idle(x){
                return Err("C2 physical input held; wheel not posted".into())
            }
            // Preserve original native event tracker. Complete and check the
            // one already planned motion, then read actual pointer target.
            // If it missed, no wheel is sent, and we do not fabricate a
            // wheel ACK or a sticky unknown release when no press happened.
            input::drive_post_tracked(&mut self.held,&events[..1],&mut self.release_unknown,
                |event|send_event_checked_focus(x,event,true,None))?;
            c2_pointer_reached(x,point).map_err(str::to_string)?;
            if !c2_input_idle(x){return Err("C2 physical input held; wheel not posted".into())}
            // The same one original planned wheel, all XTest cookies checked.
            let via=input::drive_post_tracked(&mut self.held,&events[1..],&mut self.release_unknown,
                |event|send_event_checked_focus(x,event,true,None))?;
            if let Err(err)=x.conn.sync().map_err(e){self.release_unknown=true;return Err(err)}
            self.c2_scroll_checked=true;
            return Ok(via)
        }
        let via=input::drive_post_tracked(&mut self.held, events, &mut self.release_unknown, |event| send_event_checked_focus(x,event,false,focus))?;''')
    return s+'''
#[cfg(test)]
mod c2_wheel_tests{
 use super::*;
 #[test]fn only_one_native_mapped_vertical_pair_and_safe_coordinate(){
    let m=PlannedEvent::MouseMove{x:108.9,y:220.2};
    let down=PlannedEvent::Scroll{dx:0,dy:-3};
    let up=PlannedEvent::Scroll{dx:0,dy:3};
    assert_eq!(c2_wheel_target(&[m.clone(),down.clone()]),Some((108,220)));
    assert_eq!(c2_wheel_target(&[m.clone(),up]),Some((108,220)));
    assert!(c2_wheel_target(&[down.clone()]).is_none());
    for e in [PlannedEvent::Scroll{dx:1,dy:3},PlannedEvent::Scroll{dx:0,dy:6},
              PlannedEvent::Scroll{dx:0,dy:0}]{
        assert!(c2_wheel_target(&[m.clone(),e]).is_none());
    }
    assert!(c2_wheel_target(&[PlannedEvent::MouseMove{x:1.0e10,y:0.},down.clone()]).is_none());
    assert!(c2_wheel_target(&[PlannedEvent::MouseMove{x:f64::NAN,y:0.},down]).is_none());
 }
}
'''

def prepare_c2_state(stage):
    stage=Path(stage).resolve()
    changes={"clients/core/src/backend.rs":backend,"clients/core/src/session.rs":client,
             "clients/linux/src/owner_runtime.rs":owner,"clients/linux/src/x11.rs":x11}
    output={stage/p:fn((stage/p).read_text()) for p,fn in changes.items()}
    for p,s in output.items():p.write_text(s)
    source=Path(__file__).resolve().parent/"test_c2_state.rs"
    (stage/"clients/core/tests/kouwen_c2_state.rs").write_text(source.read_text())
