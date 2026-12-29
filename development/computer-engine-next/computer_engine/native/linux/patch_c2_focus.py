"""Narrow reviewed C2 selected-X11-display keyboard focus witness."""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("C2 focus patch anchor "+a[:100])
    return s.replace(a,b,1)

def app_wire(s):
    s=once(s,'#[serde(default)]pub target_signature:Option<String>}','#[serde(default)]pub target_signature:Option<String>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="c2_focus_true")]pub c2_focus:Option<bool>}')
    s=once(s,'fn target_signature(s:&str)->bool{','''fn c2_focus_true<'de,D:serde::Deserializer<'de>>(de:D)->Result<Option<bool>,D::Error>{
    if bool::deserialize(de)?{Ok(Some(true))}else{Err(serde::de::Error::custom("C2 focus requires exact true or absence"))}
}
fn target_signature(s:&str)->bool{''')
    s=once(s,'&&self.target_signature.as_deref().is_none_or(target_signature))}', '''&&self.target_signature.as_deref().is_none_or(target_signature))
   &&(self.c2_focus.is_none()||self.c2_focus==Some(true)&&self.screen=="selected-display"&&self.input=="selected-display"&&self.target_signature.as_deref().is_some_and(target_signature))}''')
    return s

def protocol(s):
    s=once(s,'#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]\npub struct WireCommand {','''/// Local reviewed C2 focus observation. The authenticated original frame
/// and matching native recheck are both required. This is not permission.
#[derive(Serialize,Deserialize,Debug,Clone,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub struct NativeC2Focus{
    pub v:u8,pub frame_seq:u32,pub capture_epoch:u64,pub layout_revision:u64,
    pub target_signature:String,pub clock_ref:String,pub observed_mono_ns:u64,
    pub token:String,pub editable:bool,pub navigation:bool,pub rect:[i32;4],
}
impl NativeC2Focus{
    pub fn valid(&self)->bool{
        let digest=|s:&str|s.len()==64&&s.bytes().all(|b|matches!(b,b'0'..=b'9'|b'a'..=b'f'));
        self.v==1&&self.frame_seq>0&&self.capture_epoch>0&&self.layout_revision>0
            &&self.observed_mono_ns>0&&self.observed_mono_ns<(1u64<<63)&&self.editable
            &&digest(&self.target_signature)&&digest(&self.token)
            &&self.clock_ref.strip_prefix("linux-monotonic:").is_some_and(digest)
            &&self.rect[2]>0&&self.rect[3]>0
    }
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub struct WireCommand {''')
    return once(s,'pub kouwen_detail:Option<NativeDetailRequest>,','''pub kouwen_detail:Option<NativeDetailRequest>,
    #[serde(default,skip_serializing_if="Option::is_none")]
    pub kouwen_focus:Option<NativeC2Focus>,''')

def backend(s):
    return once(s,'pub trait Input {','''/// Positive local C2 field witness, with no raw XID/PID/name/AX object/text.
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct OwnerFocusSample{
    pub token:String,pub rect:[i32;4],pub navigation:bool,pub observed_mono_ns:u64,
}
pub trait Input {
    fn enable_owner_c2_focus(&mut self,_secret:&str)->bool{false}
    fn owner_c2_focus_supported(&self)->bool{false}
    fn owner_c2_focus_marker(&self,_bounds:[f64;4],_click:[i32;2])->Option<String>{None}
    fn owner_c2_focus(&mut self,_bounds:[f64;4],_click:[i32;2])->Option<OwnerFocusSample>{None}
    fn owner_c2_arm_focus(&mut self,_bounds:[f64;4],_click:[i32;2],_expected:&crate::protocol::NativeC2Focus)->bool{false}''')

def linux_lib(s):
    return once(s,'pub mod monitor;','''pub mod monitor;
#[cfg(target_os="linux")]
mod c2_focus_probe;''')

def owner_runtime(s):
    s=once(s,'review:Option<&DirectReview>,evidence:&mut dyn FnMut(DirectConsentEvidence))->Result<Self,String>{\n  if stop.load(Ordering::Acquire)', '''review:Option<&DirectReview>,evidence:&mut dyn FnMut(DirectConsentEvidence))->Result<Self,String>{
  if stop.load(Ordering::Acquire)''') # anchor verification
    s=once(s,'t:T,real:Real,mut gate:Gate,','t:T,mut real:Real,mut gate:Gate,')
    return once(s,'  let mut client=Client::new(cfg,t,real.backends);','''  cfg.c2_focus=review.is_some_and(|r|r.c2_focus==Some(true));
  // Only the exact reviewed X11 Drive lane opens the bounded metadata-only
  // focus backend. Failure does not turn an ordinary field into authorization.
  if cfg.c2_focus{
    let secret=cfg.owner_token.as_deref().ok_or("C2 focus owner unavailable")?;
    let _=real.backends.input.enable_owner_c2_focus(secret);
  }
  let mut client=Client::new(cfg,t,real.backends);''')

def x11(s):
    s=once(s,'pub struct XTestInput {\n    x: X11,','''#[derive(Clone,Debug,PartialEq,Eq,serde::Serialize)]
struct C2Window{
    focus:u32,client:u32,frame:u32,pid:u32,start:u64,rect:[i32;4],frame_rect:[i32;4],
}
struct C2Focus{
    probe:crate::c2_focus_probe::FocusProbe,secret:String,
    armed:Option<(C2Window,[f64;4],[i32;2])>,
}
pub struct XTestInput {
    x: X11,
    c2:Option<C2Focus>,''')
    s=once(s,'            x,\n            held: Held::default(),','            x,\n            c2:None,\n            held: Held::default(),')
    s=once(s,'    /// A modifier is down that the agent did not press.','''    fn c2_window(&self,bounds:[f64;4],click:[i32;2])->Option<C2Window>{
        use crate::c2_focus_probe::{rect_contains,rect_inside};
        let focus=self.x.conn.get_input_focus().ok()?.reply().ok()?.focus;
        if focus<=1||focus==self.x.root{return None}
        let frame=self.x.frame_of(focus)?;
        let mut current=focus;let mut client=None;let mut reached=false;
        for _ in 0..24{
            let attrs=self.x.conn.get_window_attributes(current).ok()?.reply().ok()?;
            if attrs.map_state!=MapState::VIEWABLE||attrs.override_redirect{return None}
            if let Some(pid)=self.x.prop32(current,self.x.atoms.wm_pid,AtomEnum::CARDINAL,1).first().copied(){
                if pid==0||pid==std::process::id()||pid==unsafe{libc::getppid()} as u32{return None}
                if client.as_ref().is_some_and(|(_,old)|*old!=pid){return None}
                client=Some((current,pid));
            }
            let t=self.x.conn.query_tree(current).ok()?.reply().ok()?;
            if t.root!=self.x.root{return None}
            if t.parent==self.x.root{reached=true;break}
            if t.parent<=1||t.parent==current{return None} current=t.parent;
        }
        if !reached||current!=frame{return None}
        let (client,pid)=client?;let w=self.x.describe(client)?;
        if w.frame!=frame||w.pid!=Some(pid)||!w.viewable||w.hidden
            ||!rect_contains(w.rect,click)||!rect_inside(w.rect,bounds){return None}
        let start=ProcProbe.start_time(pid)?;let frame_rect=self.x.describe(frame)?.rect;
        (self.x.conn.get_input_focus().ok()?.reply().ok()?.focus==focus).then_some(C2Window{focus,client,frame,pid,start,rect:w.rect,frame_rect})
    }
    fn c2_sample(&self,bounds:[f64;4],click:[i32;2])->Option<(C2Window,freefall_client_core::backend::OwnerFocusSample)>{
        let c=self.c2.as_ref()?;let w=self.c2_window(bounds,click)?;
        let data=serde_json::to_vec(&(&c.secret,&w)).ok()?;
        let marker=freefall_client_core::owner::sha256_hex(&data);
        let sample=c.probe.field(TargetBinding{pid:w.pid,start_time:w.start},click,bounds,w.rect,w.frame_rect,&c.secret,&marker)?;
        (self.c2_window(bounds,click).as_ref()==Some(&w)).then_some((w,sample))
    }
    /// A modifier is down that the agent did not press.''')
    s=once(s,'    fn name(&self) -> &\'static str {\n        "xtest"\n    }','''    fn name(&self) -> &'static str { "xtest" }
    fn enable_owner_c2_focus(&mut self,secret:&str)->bool{
        if secret.len()<32||self.c2.is_some(){return false}
        let Some(probe)=crate::c2_focus_probe::FocusProbe::connect()else{return false};
        self.c2=Some(C2Focus{probe,secret:secret.to_owned(),armed:None});true
    }
    fn owner_c2_focus_supported(&self)->bool{self.c2.is_some()}
    fn owner_c2_focus_marker(&self,bounds:[f64;4],click:[i32;2])->Option<String>{
        let c=self.c2.as_ref()?;let w=self.c2_window(bounds,click)?;
        let data=serde_json::to_vec(&(&c.secret,&w)).ok()?;
        Some(freefall_client_core::owner::sha256_hex(&data))
    }
    fn owner_c2_focus(&mut self,bounds:[f64;4],click:[i32;2])->Option<freefall_client_core::backend::OwnerFocusSample>{
        self.c2_sample(bounds,click).map(|(_,s)|s)
    }
    fn owner_c2_arm_focus(&mut self,bounds:[f64;4],click:[i32;2],e:&freefall_client_core::protocol::NativeC2Focus)->bool{
        if let Some(c)=self.c2.as_mut(){c.armed=None;}
        let Some((w,s))=self.c2_sample(bounds,click)else{return false};
        if !e.valid()||s.token!=e.token||s.rect!=e.rect||s.navigation!=e.navigation||s.observed_mono_ns<e.observed_mono_ns{return false}
        self.c2.as_mut().unwrap().armed=Some((w,bounds,click));true
    }''')
    s=once(s,'    fn release_with(&mut self, events_for: fn(&Held) -> Vec<PlannedEvent>) -> Result<Vec<String>, String> {','''    fn release_with(&mut self, events_for: fn(&Held) -> Vec<PlannedEvent>) -> Result<Vec<String>, String> {
        if let Some(c)=self.c2.as_mut(){c.armed=None;}''')
    # Use exact X focus on input connection immediately before each original
    # key-down or Unicode character; release is never blocked. Arm is one-use.
    s=once(s,'fn send_event(x: &X11, event: &PlannedEvent, checked:bool) -> Result<(), String> {','''fn send_event(x: &X11, event: &PlannedEvent, checked:bool) -> Result<(), String> {
    send_event_checked_focus(x,event,checked,None)
}
fn c2_input_idle(x:&X11)->bool{
    // Query ACTUAL depressed keys (covers AltGr/nonstandard modifiers too)
    // and actual pointer button mask; Caps/Num lock state alone is not a
    // physical held modifier. Never gate cleanup releases.
    x.conn.query_keymap().ok().and_then(|c|c.reply().ok()).is_some_and(|q|q.keys.iter().all(|k|*k==0))
        &&x.conn.query_pointer(x.root).ok().and_then(|c|c.reply().ok()).is_some_and(|p|p.same_screen&&u16::from(p.mask)&0x1f00==0)
}
fn send_event_checked_focus(x:&X11,event:&PlannedEvent,checked:bool,focus:Option<u32>)->Result<(),String>{''')
    s=once(s,'            Op::Key { keysym, press } => key(x, keysym, press, checked)?,','''            Op::Key { keysym, press } => {
                if press&&focus.is_some_and(|expected|x.conn.get_input_focus().ok().and_then(|c|c.reply().ok()).map(|r|r.focus)!=Some(expected)||!c2_input_idle(x)){
                    return Err("C2 native focus changed; no later keys posted".into())
                }
                key(x, keysym, press, checked)?;
            },''')
    s=once(s,'        let x = &self.x;\n        let via=input::drive_post_tracked','''        let keys=events.iter().any(|e|matches!(e,PlannedEvent::KeyDown{..}|PlannedEvent::Unicode{..}));
        let armed=self.c2.as_mut().and_then(|c|c.armed.take());
        let focus=if keys&&self.c2.is_some(){
            let Some((w,b,p))=armed else{return Err("C2 actual focus proof unavailable".into())};
            if self.c2_window(b,p).as_ref()!=Some(&w)||!self.held.names().is_empty()||!c2_input_idle(&self.x){return Err("C2 actual focus or physical input changed".into())}
            Some(w.focus)
        }else{None};
        let x = &self.x;
        let via=input::drive_post_tracked''')
    return once(s,'|event| send_event(x,event,false))?;','|event| send_event_checked_focus(x,event,false,focus))?;')

def core(s):
    s=once(s,'    pub owner_token: Option<String>,','    pub owner_token: Option<String>,\n    pub c2_focus:bool,')
    s=once(s,'            owner_token: None,','            owner_token: None,\n            c2_focus:false,')
    s=once(s,'    native_display_signature:Option<String>,','''    native_display_signature:Option<String>,
    c2_click:Option<[i32;2]>,
    c2_task:Option<u64>,
    c2_focus_receipts:VecDeque<crate::protocol::NativeC2Focus>,''')
    s=once(s,'capture_epoch:0,native_display_signature:None,','capture_epoch:0,native_display_signature:None,c2_click:None,c2_task:None,c2_focus_receipts:VecDeque::new(),')
    s=once(s,'        if self.native_command_clock_ref.is_some(){capabilities.push("kouwen.command-clock.v1".into());}','''        if self.native_command_clock_ref.is_some(){capabilities.push("kouwen.command-clock.v1".into());}
        if self.c2_focus_capable(){capabilities.push("kouwen.c2.focus.v1".into());}''')
    s=once(s,'    /// Capture and send one frame if the scope allows it, then the target\'s','''    fn c2_focus_capable(&self)->bool{
        self.cfg.c2_focus&&self.cfg.mode==Mode::Drive&&self.cfg.drive_consent
            &&self.cfg.platform.as_deref()==Some("linux")
            &&matches!(&self.cfg.scope,CaptureScope::FullScreen{..})
            &&self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32)
            &&self.native_display_signature.is_some()&&self.native_command_clock_ref.is_some()
            &&self.b.input.owner_c2_focus_supported()
    }
    fn c2_retire_focus(&mut self){self.c2_click=None;self.c2_task=None;self.c2_focus_receipts.clear();}
    fn c2_arm_key(&mut self,c:&WireCommand,line:&Line)->Result<(),String>{
        let err=||"C2 actual retained editable focus unavailable; no key input posted".to_string();
        if !self.owner_verified||!self.c2_focus_capable()||self.stopped||self.input_blocked()
            ||self.guard.tripped().is_some()||self.frames_held.is_some()||c.confirmed.is_some()
            ||self.c2_task.is_none_or(|t|self.handoff_active_tasks.as_slice()!=[t]){return Err(err())}
        let r=c.kouwen_focus.as_ref().filter(|r|r.valid()).ok_or_else(err)?;
        if c.frame_seq!=Some(r.frame_seq)||c.seq!=Some(r.frame_seq)
            ||!self.c2_focus_receipts.iter().any(|old|old==r)
            ||!self.frames.iter().any(|(seq,_)|*seq==r.frame_seq)
            ||r.capture_epoch!=self.capture_epoch||r.layout_revision!=self.geometry_revision
            ||self.native_display_signature.as_ref()!=Some(&r.target_signature)
            ||self.native_command_clock_ref.as_ref()!=Some(&r.clock_ref)
            ||self.selected_display_witness_current().as_ref()!=Some(&r.target_signature){return Err(err())}
        let now=self.b.capture.owner_command_clock().filter(|n|n.valid()&&n.clock_ref==r.clock_ref).ok_or_else(err)?.mono_ns;
        if now.checked_sub(r.observed_mono_ns).is_none_or(|age|age>3_000_000_000){return Err(err())}
        match line{
            Line::Type{text} if !text.is_empty()&&text.chars().count()<=128&&text.len()<=512
                &&!text.chars().any(|ch|ch.is_control()||ch=='\\u{2028}'||ch=='\\u{2029}')=>{},
            Line::Press{keys} if keys.len()==1&&submit_key(&keys[0])==Some("return")&&r.navigation=>{},
            _=>return Err(err())
        }
        let p=self.c2_click.ok_or_else(err)?;
        let bounds=self.b.capture.display_bounds(self.cfg.scope.display()).ok_or_else(err)?;
        if self.poll_user()?!=Decision::Ignore{return Err(err())}
        if !self.b.input.owner_c2_arm_focus(bounds,p,r)||self.poll_user()?!=Decision::Ignore
            ||self.stopped||self.input_blocked()||self.guard.tripped().is_some(){return Err(err())}
        self.c2_focus_receipts.clear(); // one key post per exact observation
        Ok(())
    }
    /// Capture and send one frame if the scope allows it, then the target's''')
    s=once(s,'        let captured = self.now();\n        let frame = self.b.capture.grab(display, &plan)?;','''        let c2_before=if self.c2_focus_capable()&&self.owner_verified{
            self.c2_click.and_then(|p|self.b.input.owner_c2_focus_marker(bounds,p))
        }else{None};
        let captured = self.now();
        let frame = self.b.capture.grab(display, &plan)?;''')
    s=once(s,'                data["kouwen_geometry"]=side;\n                self.send(ev::FRAME_META,&data)?;','''                data["kouwen_geometry"]=side;
                // The same original captured frame is bracketed by actual
                // native X focus. No proof on an unbound/stale/failed grab.
                if let (Some(before),Some(p),Some(sig),Some(clock),Some(sampled))=(c2_before.as_ref(),self.c2_click,
                    signature,g.clock_ref.as_ref(),g.captured_mono_ns){
                    if g.source_kind=="x11_sync"&&self.b.input.owner_c2_focus_marker(bounds,p).as_ref()==Some(before){
                        if let Some(f)=self.b.input.owner_c2_focus(bounds,p){
                            if self.b.input.owner_c2_focus_marker(bounds,p).as_ref()==Some(before)
                                &&f.observed_mono_ns.checked_sub(sampled).is_some_and(|age|age<=350_000_000){
                                let proof=crate::protocol::NativeC2Focus{v:1,frame_seq:seq,capture_epoch:self.capture_epoch,
                                    layout_revision:self.geometry_revision,target_signature:sig.clone(),clock_ref:clock.clone(),
                                    observed_mono_ns:f.observed_mono_ns,token:f.token,editable:true,navigation:f.navigation,rect:f.rect};
                                if proof.valid(){
                                    data["kouwen_focus"]=json!(&proof);self.c2_focus_receipts.push_back(proof);
                                    while self.c2_focus_receipts.len()>KEEP_FRAMES{self.c2_focus_receipts.pop_front();}
                                }
                            }
                        }
                    }
                }
                self.send(ev::FRAME_META,&data)?;''')
    s=once(s,'        let line = lines::parse(&c.line).map_err(|e| format!("bad_command: {e}"))?;','''        let line = lines::parse(&c.line).map_err(|e| format!("bad_command: {e}"))?;
        let c2_key=self.cfg.c2_focus&&matches!(&line,Line::Type{..}|Line::Press{..});
        if c.kouwen_focus.is_some()&&!c2_key{return Err("C2 focus binding not applicable".into())}
        if self.cfg.c2_focus&&line.posts_input()&&!c2_key{
            // Exact bounded trial: one ordinary pointer click or one
            // nonzero vertical scroll. Original release cleanup always works.
            match &line{
                Line::Click{button,count,..} if *button==crate::lines::Button::Left&&*count==1=>{},
                Line::Scroll{dx,dy,..} if *dx==0&&*dy!=0&&dy.unsigned_abs()<=120=>{},
                Line::Release{..}=>{},
                _=>return Err("C2 action outside reviewed scope".into())
            }
            if !matches!(&line,Line::Release{..}){self.c2_retire_focus();}
        }''')
    s=once(s,'        if mapping.is_none()\n            && !frame_retained','''        if c2_key{self.c2_arm_key(c,&line)?;}
        if !c2_key&&mapping.is_none()
            && !frame_retained''')
    s=once(s,'        if c.confirmed != Some(true)\n            && (leaves_field_then_types','        if !c2_key&&c.confirmed != Some(true)\n            && (leaves_field_then_types')
    s=once(s,'        let via = self.post(&c.cmd_id, &events, target)?;','''        let via = self.post(&c.cmd_id, &events, target)?;
        if self.cfg.c2_focus{
            match &line{
                Line::Click{x,y,..}=>{
                    let (gx,gy)=mapping.ok_or("C2 click frame mapping missing")?.to_global(*x,*y)?;
                    if let [task]=self.handoff_active_tasks.as_slice(){self.c2_task=Some(*task);self.c2_click=Some([gx.floor() as i32,gy.floor() as i32]);}
                },
                Line::Press{..}=>self.c2_retire_focus(),
                _=>{}
            }
        }''')
    s=once(s,'                    } else {self.handoff_active_tasks.retain(|old|*old!=id);}','''                    } else {self.handoff_active_tasks.retain(|old|*old!=id);}
                    if self.c2_task.is_some_and(|task|self.handoff_active_tasks.as_slice()!=[task]){
                        self.c2_retire_focus();
                    }''')
    # Clear candidate on explicit native stop/interrupt; cleanup still uses
    # original release path and never relies on focus.
    s=once(s,'    fn interrupt_pending_result(&mut self, scope:NackScope, wire:Option<&crate::handoff_wire::HandoffBinding>) -> Result<(NativeReleaseStatus,Vec<String>,Vec<String>,f64),String> {','''    fn interrupt_pending_result(&mut self, scope:NackScope, wire:Option<&crate::handoff_wire::HandoffBinding>) -> Result<(NativeReleaseStatus,Vec<String>,Vec<String>,f64),String> {
        self.c2_retire_focus();''')
    return s

def prepare_c2_focus(stage):
    stage=Path(stage).resolve()
    changes={"clients/core/src/app_wire.rs":app_wire,"clients/protocol/src/lib.rs":protocol,
             "clients/core/src/backend.rs":backend,"clients/core/src/session.rs":core,
             "clients/linux/src/lib.rs":linux_lib,"clients/linux/src/owner_runtime.rs":owner_runtime,
             "clients/linux/src/x11.rs":x11}
    output={stage/p:fn((stage/p).read_text()) for p,fn in changes.items()}
    for p,s in output.items():p.write_text(s)
    source=Path(__file__).resolve().parent/"c2_focus_probe.rs"
    (stage/"clients/linux/src/c2_focus_probe.rs").write_text(source.read_text())
    (stage/"clients/core/tests/kouwen_c2_focus.rs").write_text(source.with_name("test_c2_focus.rs").read_text())
