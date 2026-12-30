"""Explicit reviewed C3 native pointer capability, original X11 owner only.

Preserve C2 review/wire/grammar and the shared C2 short editable-field proof.
C3 actual pointer policy is typed and bounded; no shell, clipboard, arbitrary
hold, or presentation claim. All physical events use the original plan and
Held/release tracking, with actual checked native input.
"""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("C3 pointer anchor "+a[:100])
    return s.replace(a,b,1)

def app_wire(s):
    s=once(s,'''/// A private parent's exact, already reviewed direct receiver/range.''','''/// Explicit distinct reviewed C3 physical input profile; old C2 grants do
/// not silently broaden. Unknown/null profiles are not authorization.
#[derive(Debug,Copy,Clone,PartialEq,Eq,Serialize,Deserialize)]
pub enum ReviewedActionProfile{
    #[serde(rename="c3-goal-v1")]
    C3GoalV1,
}
fn c3_profile<'de,D:serde::Deserializer<'de>>(de:D)->Result<Option<ReviewedActionProfile>,D::Error>{
    ReviewedActionProfile::deserialize(de).map(Some)
}
/// A private parent's exact, already reviewed direct receiver/range.''')
    s=once(s,'''pub c2_focus:Option<bool>}''','''pub c2_focus:Option<bool>,#[serde(default,skip_serializing_if="Option::is_none",deserialize_with="c3_profile")]pub action_profile:Option<ReviewedActionProfile>}''')
    return once(s,'''&&self.target_signature.as_deref().is_some_and(target_signature))}
 pub fn matches_mode''','''&&self.target_signature.as_deref().is_some_and(target_signature))
   &&(self.action_profile.is_none()||self.action_profile==Some(ReviewedActionProfile::C3GoalV1)
       &&self.c2_focus.is_none()&&self.screen=="selected-display"&&self.input=="selected-display"
       &&self.target_signature.as_deref().is_some_and(target_signature))}
 pub fn matches_mode''')

def backend(s):
    s=once(s,'''pub trait Input {
    fn enable_owner_c2_focus''','''/// Positive checked native C3 pointer receipt. Counts describe only the
/// original physical event submission, never app delivery or visible effect.
#[derive(Debug,Clone,Copy,PartialEq,Eq,serde::Serialize)]
#[serde(rename_all="snake_case")]
pub enum OwnerC3PointerKind{Move,Click,Double,Drag,Scroll}
#[derive(Debug,Clone,Copy,PartialEq,Eq,serde::Serialize)]
pub struct OwnerC3PointerReceipt{
    pub v:u8,pub kind:OwnerC3PointerKind,pub motion_count:u8,pub button_pairs:u8,
    pub wheel_pairs:u8,pub pointer_reached:bool,pub release_known:bool,
}
impl OwnerC3PointerReceipt{
    pub fn matches_line(&self,line:&crate::lines::Line)->bool{
        use crate::lines::{Button,Line};
        use OwnerC3PointerKind as K;
        let expected=match line{
            Line::Move{..}=>(K::Move,1,0,0),
            Line::Click{count:1,..}=>(K::Click,1,1,0),
            Line::Click{button:Button::Left,count:2,..}|Line::Double{..}=>(K::Double,1,2,0),
            Line::Drag{x1,y1,x2,y2} if (x1,y1)!=(x2,y2)=>(K::Drag,2,1,0),
            Line::Scroll{dx,dy,..} if c3_scroll_allowed(*dx,*dy)=>
                (K::Scroll,1,0,((dx.unsigned_abs()+dy.unsigned_abs())/120) as u8),
            _=>return false
        };
        self.v==1&&self.pointer_reached&&self.release_known&&
            (self.kind,self.motion_count,self.button_pairs,self.wheel_pairs)==expected
    }
}
pub fn c3_scroll_allowed(dx:i64,dy:i64)->bool{
    let total=dx.unsigned_abs().saturating_add(dy.unsigned_abs());
    dx%120==0&&dy%120==0&&total>0&&total<=480
}
pub fn c3_pointer_allowed(line:&crate::lines::Line)->bool{
    use crate::lines::{Button,Line};
    match line{
        Line::Move{..}|Line::Double{..}=>true,
        Line::Click{button,count,..}=>*count==1||(*count==2&&*button==Button::Left),
        Line::Drag{x1,y1,x2,y2}=>(x1,y1)!=(x2,y2),
        Line::Scroll{dx,dy,..}=>c3_scroll_allowed(*dx,*dy),
        _=>false,
    }
}
pub trait Input {
    fn enable_owner_c3_pointer(&mut self)->bool{false}
    fn owner_c3_pointer_supported(&self)->bool{false}
    fn take_owner_c3_pointer_receipt(&mut self)->Option<OwnerC3PointerReceipt>{None}
    fn enable_owner_c2_focus''')
    return s

def owner(s):
    s=once(s,'''  cfg.c2_focus=review.is_some_and(|r|r.c2_focus==Some(true));''','''  let c3_goal=review.is_some_and(|r|r.action_profile==Some(
      freefall_client_core::app_wire::ReviewedActionProfile::C3GoalV1));
  cfg.c3_goal=c3_goal;
  // Reuse the exact existing scoped native field/held proof mechanism
  // internally for C3 short keys. The reviewed wire profile remains distinct.
  cfg.c2_focus=cfg.c3_goal||review.is_some_and(|r|r.c2_focus==Some(true));''')
    s=once(s,'''  let mut client=Client::new(cfg,t,real.backends);''','''  if cfg.c3_goal&&!real.backends.input.enable_owner_c3_pointer(){
    return Err("actual C3 checked pointer backend unavailable".into())
  }
  let mut client=Client::new(cfg,t,real.backends);''')
    # No optional presentation/open adapter can be reached by legacy ink
    # events in the first pointer-only C3 reviewed profile.
    s=once(s,'  let effects=if no_screen{None}else{effects};','  let effects=if no_screen||c3_goal{None}else{effects};')
    return once(s,'if !native_effects_allowed||no_screen{return None}','if !native_effects_allowed||no_screen||c3_goal{return None}')

def core(s):
    s=once(s,'''    pub c2_focus:bool,''','''    pub c2_focus:bool,
    pub c3_goal:bool,''')
    s=once(s,'''            c2_focus:false,''','''            c2_focus:false,c3_goal:false,''')
    s=once(s,'''        if self.c2_focus_capable(){capabilities.push("kouwen.c2.focus.v1".into());}''','''        if self.c2_focus_capable(){capabilities.push("kouwen.c2.focus.v1".into());}
        if self.cfg.c3_goal{
            if !self.c3_pointer_capable(){return Err("actual reviewed C3 pointer backend unavailable".into())}
            capabilities.push("kouwen.c3.pointer.v1".into());
        }''')
    s=once(s,'''        if self.native_draw_capable{capabilities.push("draw".into());}''','''        if self.native_draw_capable&&!self.cfg.c3_goal{capabilities.push("draw".into());}''')
    s=once(s,'''    fn c2_focus_capable(&self)->bool{''','''    fn c3_pointer_capable(&self)->bool{
        self.cfg.c3_goal&&self.cfg.c2_focus&&self.cfg.mode==Mode::Drive&&self.cfg.drive_consent
            &&self.cfg.platform.as_deref()==Some("linux")&&matches!(&self.cfg.scope,CaptureScope::FullScreen{..})
            &&self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32)
            &&self.native_display_signature.is_some()&&self.native_command_clock_ref.is_some()
            &&self.b.input.owner_c3_pointer_supported()&&self.b.input.release_receipt_supported()
    }
    fn c2_focus_capable(&self)->bool{''')
    s=once(s,'''        if self.native_effects.as_ref().is_some_and(|e|e.supports_draw(c)){
            if c.mode.is_some_and''','''        if self.native_effects.as_ref().is_some_and(|e|e.supports_draw(c)){
            if self.cfg.c3_goal{return Err("C3 presentation capability not in this reviewed profile".into())}
            if c.mode.is_some_and''')
    s=once(s,'''        let c2_key=self.cfg.c2_focus&&matches!(&line,Line::Type{..}|Line::Press{..});''','''        let c2_key=self.cfg.c2_focus&&matches!(&line,Line::Type{..}|Line::Press{..});
        let c3_pointer=self.cfg.c3_goal&&plan::needs_mapping(&line);
        if self.cfg.c3_goal&&matches!(&line,Line::NoInput{verb} if verb=="point"){
            return Err("C3 actual presentation capability unavailable".into())
        }
        if c3_pointer&&(!self.owner_verified||!self.c3_pointer_capable()
            ||!crate::backend::c3_pointer_allowed(&line)||c.seq.is_none()||c.seq!=c.frame_seq||c.element.is_some()
            ||self.selected_display_witness_current()!=self.native_display_signature){
            return Err("C3 actual reviewed pointer scope unavailable".into())
        }''')
    s=once(s,'''        if self.cfg.c2_focus&&line.posts_input()&&!c2_key{
            // Exact bounded trial:''','''        if self.cfg.c2_focus&&line.posts_input()&&!c2_key{
            if self.cfg.c3_goal{
                if !c3_pointer&&!matches!(&line,Line::Release{..}){
                    return Err("C3 action outside reviewed scope".into())
                }
            }else{
            // Exact bounded trial:''')
    s=once(s,'''                _=>return Err("C2 action outside reviewed scope".into())
            }
            if !matches!(&line,Line::Release{..})''','''                _=>return Err("C2 action outside reviewed scope".into())
            }
            }
            if !matches!(&line,Line::Release{..})''')
    s=once(s,'''        if self.cfg.mode == Mode::DryRun {
            let planned: Vec<String> = events.iter().map(ToString::to_string).collect();''','''        if c3_pointer{
            let current=self.b.capture.display_bounds(self.cfg.scope.display()).ok_or("C3 selected display unavailable")?;
            if mapping.is_none_or(|m|m.region!=current)||events.iter().any(|e|match e{
                plan::PlannedEvent::MouseMove{x,y}=>!x.is_finite()||!y.is_finite()
                    ||*x<current[0]||*y<current[1]||*x>=current[0]+current[2]||*y>=current[1]+current[3]
                    ||x.floor()<i16::MIN as f64||x.floor()>i16::MAX as f64
                    ||y.floor()<i16::MIN as f64||y.floor()>i16::MAX as f64,
                _=>false,
            }){return Err("C3 pointer outside current selected frame mapping".into())}
        }
        if self.cfg.mode == Mode::DryRun {
            let planned: Vec<String> = events.iter().map(ToString::to_string).collect();''')
    s=once(s,'''        let checked_c2_scroll=self.cfg.c2_focus&&matches!(&line,Line::Scroll{..})
            &&self.b.input.take_owner_c2_scroll_checked();''','''        let checked_c2_scroll=self.cfg.c2_focus&&!self.cfg.c3_goal&&matches!(&line,Line::Scroll{..})
            &&self.b.input.take_owner_c2_scroll_checked();
        let c3_receipt=if c3_pointer{
            Some(self.b.input.take_owner_c3_pointer_receipt().filter(|r|r.matches_line(&line))
                .ok_or("C3 actual checked pointer receipt unavailable after original post")?)
        }else{None};
        // Anonymous diagnostic only, from the already checked original post.
        let c3_geometry=if c3_receipt.is_some()&&std::env::var_os("KOUWEN_CORE_METRICS").as_deref()==Some(std::ffi::OsStr::new("1")){
            (||->Option<Value>{
                let m=mapping?;let seq=c.frame_seq?;
                let pixels=match &line{
                    Line::Drag{x1,y1,x2,y2}=>vec![[*x1,*y1],[*x2,*y2]],
                    _=>{let(x,y)=line.point()?;vec![[x,y]]}
                };
                let posted:Vec<_>=events.iter().filter_map(|e|match e{
                    plan::PlannedEvent::MouseMove{x,y}=>Some([2*(x.floor() as i64),2*(y.floor() as i64)]),_=>None
                }).collect();
                if posted.len()!=pixels.len(){return None}
                let points:Vec<_>=pixels.iter().zip(posted.iter()).map(|(p,g)|[p[0],p[1],g[0],g[1]]).collect();
                Some(json!({"v":1,"frame_seq":seq,"frame":m.frame,"points":points,"mark_box":[]}))
            })()
        }else{None};''')
    s=once(s,'''                Line::Click{x,y,..}=>{
                    let (gx,gy)=mapping.ok_or("C2 click frame mapping missing")''','''                // Same native positive field proof originates ONLY in a
                // single actual left click, never a right/double/drag.
                Line::Click{x,y,button:crate::lines::Button::Left,count:1}=>{
                    let (gx,gy)=mapping.ok_or("C2 click frame mapping missing")''')
    s=once(s,'''        if !matches!(
            line,
            Line::Move { .. } | Line::Release { .. } | Line::Scroll { dx: 0, dy: 0, .. }
        ) {''','''        if c3_pointer||!matches!(
            line,
            Line::Move { .. } | Line::Release { .. } | Line::Scroll { dx: 0, dy: 0, .. }
        ) {''')
    s=once(s,'''        if checked_c2_scroll{
            result["kouwen_c2_scroll"]''','''        if let Some(r)=c3_receipt{result["kouwen_c3_pointer"]=json!(r);}
        if let Some(g)=c3_geometry{result["kouwen_c3_geometry"]=g;}
        if checked_c2_scroll{
            result["kouwen_c2_scroll"]''')
    return s

def lib(s):
    return once(s,'''mod c2_focus_probe;''','''mod c2_focus_probe;
#[cfg(target_os="linux")]
mod c3_pointer_native;''')

def x11(s):
    s=once(s,'''    c2_scroll_checked:bool,
    held: Held,''','''    c2_scroll_checked:bool,
    c3_reviewed:bool,
    c3_pointer_receipt:Option<freefall_client_core::backend::OwnerC3PointerReceipt>,
    held: Held,''')
    s=once(s,'''            c2:None,c2_reviewed:false,c2_scroll_checked:false,
            held: Held::default(),''','''            c2:None,c2_reviewed:false,c2_scroll_checked:false,
            c3_reviewed:false,c3_pointer_receipt:None,
            held: Held::default(),''')
    s=once(s,'''impl Input for XTestInput {''','''/// Adapter over the SAME native XTest/X11 connection. No second capture,
/// input device, window-list search, name, or application script.
struct GoalPointerProbe<'a>(&'a X11);
impl crate::c3_pointer_native::Probe for GoalPointerProbe<'_>{
    fn idle(&mut self)->bool{c2_input_idle(self.0)}
    fn hit(&mut self,point:(i16,i16))->Result<u32,String>{
        let x=self.0;
        let unavailable=||"C3 actual pointer target unavailable".to_string();
        let q=x.conn.query_pointer(x.root).ok().and_then(|c|c.reply().ok()).ok_or_else(unavailable)?;
        if !q.same_screen||q.root!=x.root||(q.root_x,q.root_y)!=point||q.child==x11rb::NONE{return Err(unavailable())}
        let root_child=q.child;
        // Reuse C2's actual known-own pointer path exclusion; retain the
        // root child identity only locally for the immediate gesture.
        c2_pointer_reached(x,point).map_err(|_|"C3 actual pointer target unavailable or known own surface".to_string())?;
        let after=x.conn.query_pointer(x.root).ok().and_then(|c|c.reply().ok()).ok_or_else(unavailable)?;
        if !after.same_screen||after.root!=x.root||(after.root_x,after.root_y)!=point||after.child!=root_child{return Err(unavailable())}
        Ok(root_child)
    }
    fn button_at(&mut self,point:(i16,i16),button:freefall_client_core::lines::Button)->bool{
        let x=self.0;
        let mask=1u16<<(7+keysyms::x_button(button));
        x.conn.query_keymap().ok().and_then(|c|c.reply().ok()).is_some_and(|q|q.keys.iter().all(|k|*k==0))
            &&x.conn.query_pointer(x.root).ok().and_then(|c|c.reply().ok()).is_some_and(|p|
                p.same_screen&&p.root==x.root&&(p.root_x,p.root_y)==point&&u16::from(p.mask)&0x1f00==mask)
    }
    fn send_checked(&mut self,event:&PlannedEvent)->Result<(),String>{
        send_event_checked_focus(self.0,event,true,None)
    }
    fn sync(&mut self)->Result<(),String>{self.0.conn.sync().map_err(e)}
}
impl Input for XTestInput {''')
    s=once(s,'''    fn owner_c2_focus_supported(&self)->bool{self.c2.is_some()}''','''    fn enable_owner_c3_pointer(&mut self)->bool{
        if !self.c2_reviewed||self.c3_reviewed||self.release_unknown{return false}
        self.c3_reviewed=true;true
    }
    fn owner_c3_pointer_supported(&self)->bool{self.c3_reviewed}
    fn take_owner_c3_pointer_receipt(&mut self)->Option<freefall_client_core::backend::OwnerC3PointerReceipt>{self.c3_pointer_receipt.take()}
    fn owner_c2_focus_supported(&self)->bool{self.c2.is_some()}''')
    s=once(s,'''        self.c2_scroll_checked=false;
        if mode != Mode::Drive''','''        self.c2_scroll_checked=false;self.c3_pointer_receipt=None;
        if mode != Mode::Drive''')
    s=once(s,'''        let x = &self.x;
        if self.c2_reviewed&&events.iter().any''','''        let x = &self.x;
        if self.c3_reviewed&&events.first().is_some_and(|e|matches!(e,PlannedEvent::MouseMove{..})){
            let mut probe=GoalPointerProbe(x);
            let proof=crate::c3_pointer_native::execute(&mut probe,events,&mut self.held,&mut self.release_unknown)?;
            self.c3_pointer_receipt=Some(proof);return Ok("hid-events")
        }
        if self.c2_reviewed&&events.iter().any''')
    return s

def prepare_c3_pointer(stage):
    stage=Path(stage).resolve()
    changes={"clients/core/src/app_wire.rs":app_wire,"clients/core/src/backend.rs":backend,
             "clients/core/src/session.rs":core,"clients/linux/src/owner_runtime.rs":owner,
             "clients/linux/src/lib.rs":lib,"clients/linux/src/x11.rs":x11}
    output={stage/p:fn((stage/p).read_text()) for p,fn in changes.items()}
    for p,s in output.items():p.write_text(s)
    base=Path(__file__).resolve().parent
    (stage/"clients/linux/src/c3_pointer_native.rs").write_text((base/"c3_pointer_native.rs").read_text())
    (stage/"clients/core/tests/kouwen_c3_pointer.rs").write_text((base/"test_c3_pointer.rs").read_text())
