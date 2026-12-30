"""Distinct C3 v2 reviewed single-display UI navigation, no generic shortcut."""
from pathlib import Path
def once(s,a,b):
    if s.count(a)!=1:raise ValueError("C3 key nav anchor "+a[:150])
    return s.replace(a,b,1)

def protocol(s):
    s=once(s,'''#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub struct WireCommand {''','''/// Observation of actual native focus on the selected single display.
/// Does NOT prove editable text, credentials, submission or user authority.
#[derive(Serialize,Deserialize,Debug,Clone,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub struct NativeC3KeyNav{
    pub v:u8,pub frame_seq:u32,pub capture_epoch:u64,pub layout_revision:u64,
    pub target_signature:String,pub clock_ref:String,pub observed_mono_ns:u64,
    pub token:String,pub global_only:bool,
}
impl NativeC3KeyNav{
    pub fn valid(&self)->bool{
        let digest=|s:&str|s.len()==64&&s.bytes().all(|b|matches!(b,b'0'..=b'9'|b'a'..=b'f'));
        self.v==1&&self.frame_seq>0&&self.capture_epoch>0&&self.layout_revision>0
            &&self.observed_mono_ns>0&&self.observed_mono_ns<(1u64<<63)
            &&digest(&self.target_signature)&&digest(&self.token)
            &&self.clock_ref.strip_prefix("linux-monotonic:").is_some_and(digest)
    }
}
fn present_key_nav<'de,D:serde::Deserializer<'de>>(de:D)->Result<Option<NativeC3KeyNav>,D::Error>{
    NativeC3KeyNav::deserialize(de).map(Some)
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub struct WireCommand {''')
    return once(s,'''    pub kouwen_document_focus:Option<NativeC3DocumentFocus>,''','''    pub kouwen_document_focus:Option<NativeC3DocumentFocus>,
    #[serde(default,skip_serializing_if="Option::is_none",deserialize_with="present_key_nav")]
    pub kouwen_key_nav:Option<NativeC3KeyNav>,''')

def app_wire(s):
    s=once(s,'''    C3GoalV1,
}''','''    C3GoalV1,
    #[serde(rename="c3-goal-v2-nav")]
    C3GoalV2Nav,
}''')
    return once(s,'''self.action_profile==Some(ReviewedActionProfile::C3GoalV1)''','''matches!(self.action_profile,Some(ReviewedActionProfile::C3GoalV1|ReviewedActionProfile::C3GoalV2Nav))''')

def backend(s):
    return once(s,'''pub trait Input {
    fn enable_owner_c3_pointer''','''#[derive(Debug,Clone,PartialEq,Eq)]
pub struct OwnerC3KeyNavSample{pub token:String,pub global_only:bool,pub observed_mono_ns:u64}
#[derive(Debug,Clone,PartialEq,Eq,serde::Serialize)]
pub struct OwnerC3KeyNavReceipt{pub v:u8,pub keys:Vec<String>,pub key_pairs:u8,pub release_known:bool}
#[derive(Debug,Clone,PartialEq,Eq,serde::Serialize)]
pub struct OwnerC3WindowTypeReceipt{pub v:u8,pub char_count:u16,pub release_known:bool}
pub fn c3_window_text_allowed(text:&str)->bool{
    !text.trim().is_empty()&&text.chars().count()<=128&&text.len()<=512&&text.chars().all(|c|!c.is_control()&&!matches!(c,'\\u{2028}'|'\\u{2029}'))
}
impl OwnerC3WindowTypeReceipt{
    pub fn matches_line(&self,line:&crate::lines::Line)->bool{
        matches!(line,crate::lines::Line::Type{text} if c3_window_text_allowed(text)&&self.v==1&&self.release_known&&self.char_count as usize==text.chars().count())
    }
}
/// Complete original reviewed press syntax. The existing Line parser
/// resolves key aliases; reject anything it might have ignored as trailing
/// tokens, commas or interior whitespace. Never expand the reviewed set.
pub fn c3_scope_press_line(raw:&str,keys:&[String])->bool{
    if raw.trim()!=raw{return false}
    let Some(rest)=raw.strip_prefix("press ")else{return false};
    let words:Vec<_>=rest.split('+').collect();
    if words.len()!=keys.len()||words.is_empty()||words.len()>2
        ||words.iter().any(|w|{let s=w.trim_matches(' ');s.is_empty()
            ||s.chars().any(|c|c.is_whitespace()||c.is_control()||c==',')}){return false}
    matches!(crate::lines::parse(raw),Ok(crate::lines::Line::Press{keys:actual}) if actual.as_slice()==keys)
}
pub fn c3_nav_keys_allowed(keys:&[String])->bool{
    match keys{
        [k]=>matches!(k.as_str(),"escape"|"tab"|"home"|"end"|"pageup"|"pagedown"|"left"|"right"|"up"|"down"|"cmd"),
        [a,b]=>matches!((a.as_str(),b.as_str()),("shift","tab")|("option","tab")|("control","l")),
        _=>false,
    }
}
impl OwnerC3KeyNavReceipt{
    pub fn matches_line(&self,line:&crate::lines::Line)->bool{
        matches!(line,crate::lines::Line::Press{keys} if (c3_nav_keys_allowed(keys)||keys.as_slice()==["return"])&&self.keys==*keys
            &&self.v==1&&self.key_pairs as usize==keys.len()&&self.release_known)
    }
}
pub trait Input {
    fn enable_owner_c3_key_nav(&mut self,_secret:&str)->bool{false}
    fn owner_c3_key_nav_supported(&self,_bounds:[f64;4])->bool{false}
    fn owner_c3_key_nav_sample(&self,_bounds:[f64;4])->Option<OwnerC3KeyNavSample>{None}
    fn owner_c3_arm_key_nav(&mut self,_bounds:[f64;4],_e:&crate::protocol::NativeC3KeyNav)->bool{false}
    fn take_owner_c3_key_nav_receipt(&mut self)->Option<OwnerC3KeyNavReceipt>{None}
    fn owner_c3_window_keyboard_supported(&self,_bounds:[f64;4])->bool{false}
    fn owner_c3_arm_scope_keyboard(&mut self,_bounds:[f64;4])->bool{false}
    fn take_owner_c3_window_type_receipt(&mut self)->Option<OwnerC3WindowTypeReceipt>{None}
    fn enable_owner_c3_pointer''')
def owner(s):
    s=once(s,'''  let c3_goal=review.is_some_and(|r|r.action_profile==Some(
      freefall_client_core::app_wire::ReviewedActionProfile::C3GoalV1));
  cfg.c3_goal=c3_goal;''','''  let c3_goal=review.is_some_and(|r|matches!(r.action_profile,Some(
      freefall_client_core::app_wire::ReviewedActionProfile::C3GoalV1|freefall_client_core::app_wire::ReviewedActionProfile::C3GoalV2Nav)));
  cfg.c3_goal=c3_goal;
  cfg.c3_key_nav=review.is_some_and(|r|r.action_profile==Some(
      freefall_client_core::app_wire::ReviewedActionProfile::C3GoalV2Nav));''')
    s=once(s,'''  cfg.c2_focus=cfg.c3_goal||review.is_some_and(|r|r.c2_focus==Some(true));''','''  cfg.c2_focus=!cfg.c3_key_nav&&(cfg.c3_goal||review.is_some_and(|r|r.c2_focus==Some(true)));''')
    return once(s,'''  let mut client=Client::new(cfg,t,real.backends);''','''  if cfg.c3_key_nav{
    let secret=cfg.owner_token.as_deref().ok_or("C3 navigation owner unavailable")?;
    let _=real.backends.input.enable_owner_c3_key_nav(secret);
  }
  let mut client=Client::new(cfg,t,real.backends);''')

def core(s):
    # Mapping metadata only: bounded extra selected-C3 geometry retention
    # for the one actual in-flight owner-approved 3 s physical source.
    # The original legacy frame/history caps and all age/lease gates remain.
    s=once(s,'''        while self.frames.len() > KEEP_FRAMES {''','''        while self.frames.len() > if self.cfg.c3_goal && self.cfg.c3_key_nav {48} else {KEEP_FRAMES} {''')
    s=once(s,'''    pub c3_goal:bool,''','''    pub c3_goal:bool,
    pub c3_key_nav:bool,''')
    s=once(s,'''            c2_focus:false,c3_goal:false,''','''            c2_focus:false,c3_goal:false,c3_key_nav:false,''')
    s=once(s,'''    c3_document_receipts:VecDeque<crate::protocol::NativeC3DocumentFocus>,''','''    c3_document_receipts:VecDeque<crate::protocol::NativeC3DocumentFocus>,
    c3_key_nav_receipts:VecDeque<crate::protocol::NativeC3KeyNav>,
    c3_scope_keyboard_frames:VecDeque<(u32,u64,u64,String,String,u64)>,
    c3_physical_frames:VecDeque<(u32,u64,u64,String,String,u64)>,''')
    s=once(s,'''c3_document_receipts:VecDeque::new(),''','''c3_document_receipts:VecDeque::new(),c3_key_nav_receipts:VecDeque::new(),c3_scope_keyboard_frames:VecDeque::new(),c3_physical_frames:VecDeque::new(),''')
    s=once(s,'''            capabilities.push("kouwen.c3.pointer.v1".into());''','''            capabilities.push("kouwen.c3.pointer.v1".into());
            if self.c3_key_nav_capable(){capabilities.push("kouwen.c3.keyboard-nav.v1".into());}
            if self.c3_window_keyboard_capable(){capabilities.push("kouwen.c3.desktop-keyboard.v1".into());}''')
    # State publication was previously unintentionally coupled to the AX
    # focus profile. C3 scope keyboard explicitly turns that profile off,
    # but still needs real authenticated native held/pointer observations.
    s=once(s,'''        if !self.cfg.c2_focus||!self.owner_verified||self.stopped||self.input_blocked()''',
        '''        if !(self.cfg.c2_focus||self.cfg.c3_goal&&self.cfg.c3_key_nav&&self.b.input.owner_c3_pointer_supported())
            ||!self.owner_verified||self.stopped||self.input_blocked()''')
    s=once(s,'''        self.cfg.c3_goal&&self.cfg.c2_focus&&self.cfg.mode==Mode::Drive&&self.cfg.drive_consent''','''        self.cfg.c3_goal&&(self.cfg.c2_focus||self.cfg.c3_key_nav)&&self.cfg.mode==Mode::Drive&&self.cfg.drive_consent''')
    s=once(s,'''    fn c3_document_capable(&self)->bool{''','''    fn c3_key_nav_capable(&self)->bool{
        self.c3_window_keyboard_capable()||(self.cfg.c3_key_nav&&self.c3_pointer_capable()&&self.b.capture.displays().len()==1
            &&self.b.capture.display_bounds(self.cfg.scope.display()).is_some_and(|b|self.b.input.owner_c3_key_nav_supported(b)))
    }
    fn c3_window_keyboard_capable(&self)->bool{
        self.cfg.c3_key_nav&&self.c3_pointer_capable()
            &&self.b.capture.display_bounds(self.cfg.scope.display()).is_some_and(|b|self.b.input.owner_c3_window_keyboard_supported(b))
    }
    fn c3_physical_source_current(&self,c:&WireCommand)->bool{
        let Some(seq)=c.frame_seq.filter(|seq|c.seq==Some(*seq))else{return false};
        let Some(r)=self.c3_physical_frames.iter().find(|r|r.0==seq)else{return false};
        let Some(now)=self.b.capture.owner_command_clock().filter(|n|n.valid()&&n.clock_ref==r.4)else{return false};
        let Some((_,mapping))=self.frames.iter().find(|(s,_)|*s==seq)else{return false};
        self.owner_verified&&self.cfg.c3_goal&&self.cfg.c3_key_nav
            &&r.1==self.capture_epoch&&r.2==self.geometry_revision
            &&self.native_display_signature.as_ref()==Some(&r.3)&&self.native_command_clock_ref.as_ref()==Some(&r.4)
            &&self.selected_display_witness_current().as_ref()==Some(&r.3)
            &&now.mono_ns.checked_sub(r.5).is_some_and(|age|age<=3_000_000_000)
            &&self.frames.back().is_some_and(|(_,m)|m==mapping)
            &&self.b.capture.display_bounds(self.cfg.scope.display())==Some(mapping.region)
    }
    fn c3_arm_scope_keyboard(&mut self,c:&WireCommand,line:&Line)->Result<(),String>{
        let err=||"C3 actual reviewed desktop keyboard scope unavailable; no key input posted".to_string();
        if !self.owner_verified||!self.c3_window_keyboard_capable()||self.stopped||self.input_blocked()
            ||self.guard.tripped().is_some()||self.frames_held.is_some()||c.confirmed.is_some()
            ||c.target.is_some()||c.element.is_some()||c.kouwen_focus.is_some()||c.kouwen_document_focus.is_some()||c.kouwen_key_nav.is_some()
            ||self.handoff_active_tasks.len()!=1{return Err(err())}
        let seq=c.frame_seq.filter(|seq|c.seq==Some(*seq)).ok_or_else(err)?;
        let r=self.c3_scope_keyboard_frames.iter().find(|r|r.0==seq).cloned().ok_or_else(err)?;
        if r.1!=self.capture_epoch||r.2!=self.geometry_revision
            ||self.native_display_signature.as_ref()!=Some(&r.3)||self.native_command_clock_ref.as_ref()!=Some(&r.4)
            ||self.selected_display_witness_current().as_ref()!=Some(&r.3){return Err(err())}
        let bounds=self.b.capture.display_bounds(self.cfg.scope.display()).ok_or_else(err)?;
        let mapping=self.frames.iter().find(|(s,_)|*s==seq).map(|(_,m)|*m).ok_or_else(err)?;
        if mapping.region!=bounds||self.frames.back().is_none_or(|(_,m)|*m!=mapping){return Err(err())}
        let now=self.b.capture.owner_command_clock().filter(|n|n.valid()&&n.clock_ref==r.4).ok_or_else(err)?.mono_ns;
        if now.checked_sub(r.5).is_none_or(|age|age>3_000_000_000){return Err(err())}
        match line{
            Line::Press{keys} if (crate::backend::c3_nav_keys_allowed(keys)||keys.as_slice()==["return"])
                &&crate::backend::c3_scope_press_line(&c.line,keys)=>(),
            Line::Type{text} if crate::backend::c3_window_text_allowed(text)=>(),
            _=>return Err(err()),
        }
        if self.poll_user()?!=Decision::Ignore||!self.b.input.owner_c3_arm_scope_keyboard(bounds)
            ||self.poll_user()?!=Decision::Ignore||self.stopped||self.input_blocked()||self.guard.tripped().is_some(){return Err(err())}
        self.c3_scope_keyboard_frames.clear(); // one physical command per actual signed observation
        Ok(())
    }
    fn c3_arm_key_nav(&mut self,c:&WireCommand,line:&Line)->Result<(),String>{
        let err=||"C3 actual reviewed navigation focus unavailable; no key input posted".to_string();
        if !self.owner_verified||!self.c3_key_nav_capable()||self.stopped||self.input_blocked()
            ||self.guard.tripped().is_some()||self.frames_held.is_some()||c.confirmed.is_some()
            ||c.target.is_some()||c.element.is_some()||c.kouwen_focus.is_some()||c.kouwen_document_focus.is_some()
            ||self.handoff_active_tasks.len()!=1{return Err(err())}
        let r=c.kouwen_key_nav.as_ref().filter(|r|r.valid()).ok_or_else(err)?;
        if c.frame_seq!=Some(r.frame_seq)||c.seq!=Some(r.frame_seq)
            ||!self.c3_key_nav_receipts.iter().any(|old|old==r)
            ||r.capture_epoch!=self.capture_epoch||r.layout_revision!=self.geometry_revision
            ||self.native_display_signature.as_ref()!=Some(&r.target_signature)
            ||self.native_command_clock_ref.as_ref()!=Some(&r.clock_ref)
            ||self.selected_display_witness_current().as_ref()!=Some(&r.target_signature){return Err(err())}
        let bounds=self.b.capture.display_bounds(self.cfg.scope.display()).ok_or_else(err)?;
        let mapping=self.frames.iter().find(|(seq,_)|*seq==r.frame_seq).map(|(_,m)|*m).ok_or_else(err)?;
        if mapping.region!=bounds||self.frames.back().is_none_or(|(_,m)|*m!=mapping){return Err(err())}
        let now=self.b.capture.owner_command_clock().filter(|n|n.valid()&&n.clock_ref==r.clock_ref).ok_or_else(err)?.mono_ns;
        if now.checked_sub(r.observed_mono_ns).is_none_or(|age|age>3_000_000_000){return Err(err())}
        match line {
            Line::Press{keys} if (crate::backend::c3_nav_keys_allowed(keys)||self.c3_window_keyboard_capable()&&keys.as_slice()==["return"])
                &&c.line==format!("press {}",keys.join("+"))&&(!r.global_only||keys.as_slice()==["cmd"]) => (),
            Line::Type{text} if self.c3_window_keyboard_capable()&&!r.global_only&&crate::backend::c3_window_text_allowed(text) => (),
            _=>return Err(err()),
        }
        if self.poll_user()?!=Decision::Ignore{return Err(err())}
        if !self.b.input.owner_c3_arm_key_nav(bounds,r)||self.poll_user()?!=Decision::Ignore
            ||self.stopped||self.input_blocked()||self.guard.tripped().is_some(){return Err(err())}
        self.c3_key_nav_receipts.clear(); // one navigation action per exact witnessed frame
        Ok(())
    }
    fn c3_document_capable(&self)->bool{''')
    s=once(s,'''        let c2_before=if (self.c2_focus_capable()||self.c3_document_capable())&&self.owner_verified{''','''        let nav_before=if self.c3_key_nav_capable()&&!self.c3_window_keyboard_capable()&&self.owner_verified&&plan.hide.is_empty(){
            self.b.input.owner_c3_key_nav_sample(bounds)
        }else{None};
        let c2_before=if (self.c2_focus_capable()||self.c3_document_capable())&&self.owner_verified{''')
    s=once(s,'''                data["kouwen_geometry"]=side;''','''                data["kouwen_geometry"]=side;
                if self.cfg.c3_key_nav&&self.c3_pointer_capable()&&self.owner_verified&&g.source_kind=="x11_sync"{
                    if let (Some(sig),Some(clock),Some(captured))=(signature,g.clock_ref.as_ref(),g.captured_mono_ns){
                        self.c3_physical_frames.push_back((seq,self.capture_epoch,self.geometry_revision,sig.clone(),clock.clone(),captured));
                        while self.c3_physical_frames.len()>48{self.c3_physical_frames.pop_front();}
                    }
                }
                if self.c3_window_keyboard_capable()&&self.owner_verified&&plan.hide.is_empty()&&g.source_kind=="x11_sync"{
                    if let (Some(sig),Some(clock),Some(captured))=(signature,g.clock_ref.as_ref(),g.captured_mono_ns){
                        self.c3_scope_keyboard_frames.push_back((seq,self.capture_epoch,self.geometry_revision,sig.clone(),clock.clone(),captured));
                        while self.c3_scope_keyboard_frames.len()>48{self.c3_scope_keyboard_frames.pop_front();}
                    }
                }
                if let (Some(before),Some(sig),Some(clock),Some(sampled))=(nav_before.as_ref(),signature,g.clock_ref.as_ref(),g.captured_mono_ns){
                    if g.source_kind=="x11_sync"&&self.c3_key_nav_capable(){
                        if let Some(after)=self.b.input.owner_c3_key_nav_sample(bounds).filter(|a|a.token==before.token
                            &&a.global_only==before.global_only&&a.observed_mono_ns.checked_sub(sampled).is_some_and(|age|age<=350_000_000)){
                            let proof=crate::protocol::NativeC3KeyNav{v:1,frame_seq:seq,capture_epoch:self.capture_epoch,
                                layout_revision:self.geometry_revision,target_signature:sig.clone(),clock_ref:clock.clone(),
                                observed_mono_ns:after.observed_mono_ns,token:after.token,global_only:after.global_only};
                            if proof.valid(){data["kouwen_key_nav"]=json!(&proof);self.c3_key_nav_receipts.push_back(proof);
                                while self.c3_key_nav_receipts.len()>KEEP_FRAMES{self.c3_key_nav_receipts.pop_front();}}
                        }
                    }
                }''')
    s=once(s,'''            ||!crate::backend::c3_pointer_allowed(&line)||c.seq.is_none()||c.seq!=c.frame_seq||c.element.is_some()''','''            ||!crate::backend::c3_pointer_allowed(&line)||c.seq.is_none()||c.seq!=c.frame_seq||c.element.is_some()
            ||self.cfg.c3_key_nav&&!self.c3_physical_source_current(c)''')
    s=once(s,'''        let seq=c.frame_seq.filter(|seq|c.seq==Some(*seq)).ok_or_else(err)?;
        let m=self.frames.iter().find(|(s,_)|*s==seq).map(|(_,m)|*m).ok_or_else(err)?;
        let (_,latest)=self.frames.back().ok_or_else(err)?;''','''        if self.cfg.c3_key_nav&&!self.c3_physical_source_current(c){return Err(err())}
        let seq=c.frame_seq.filter(|seq|c.seq==Some(*seq)).ok_or_else(err)?;
        let m=self.frames.iter().find(|(s,_)|*s==seq).map(|(_,m)|*m).ok_or_else(err)?;
        let (_,latest)=self.frames.back().ok_or_else(err)?;''')
    s=once(s,'''        let c2_key=self.cfg.c2_focus&&matches!(&line,Line::Type{..}|Line::Press{..});''','''        let c3_window_type=self.c3_window_keyboard_capable()&&matches!(&line,Line::Type{text} if crate::backend::c3_window_text_allowed(text));
        let c3_window_return=self.c3_window_keyboard_capable()&&matches!(&line,Line::Press{keys} if keys.as_slice()==["return"]);
        let c3_key_nav=self.cfg.c3_key_nav&&(c3_window_type||c3_window_return||matches!(&line,Line::Press{keys} if crate::backend::c3_nav_keys_allowed(keys)));
        let c2_key=self.cfg.c2_focus&&!c3_key_nav&&matches!(&line,Line::Type{..}|Line::Press{..});
        if c.kouwen_key_nav.is_some()&&!c3_key_nav{return Err("C3 navigation binding not applicable".into())}
        if c3_key_nav&&(c.kouwen_focus.is_some()||c.kouwen_document_focus.is_some()){return Err("C3 navigation cannot authorize text or submission".into())}''')
    s=once(s,'''        if self.cfg.c2_focus&&line.posts_input()&&!c2_key{''','''        if (self.cfg.c2_focus||self.cfg.c3_key_nav)&&line.posts_input()&&!c2_key{''')
    s=once(s,'''                if !c3_pointer&&!matches!(&line,Line::Release{..}){''','''                if !c3_pointer&&!c3_key_nav&&!matches!(&line,Line::Release{..}){''')
    s=once(s,'''        if c2_key{
            if c.kouwen_document_focus.is_some()''','''        let mut c3_scope_keyboard_armed=false;
        if c3_key_nav{
            if self.cfg.hide_password_managers&&!self.b.capture.password_manager_windows_for(None).is_empty(){
                return Err("C3 navigation unavailable with protected surfaces".into())
            }
            if self.c3_window_keyboard_capable(){
                // Only the positively armed, reviewed desktop keyboard lane
                // avoids the old unknown-bound-window => password fallback.
                // An already-known protected field is still not eligible.
                if self.secure_focus{return Err(privacy::SECURE_FIELD.into())}
                self.c3_arm_scope_keyboard(c,&line)?;
                c3_scope_keyboard_armed=true;
            }else{self.c3_arm_key_nav(c,&line)?;}
        }
        if c2_key{
            if c.kouwen_document_focus.is_some()''')
    s=once(s,'''        if !c2_key&&mapping.is_none()''','''        if !c2_key&&!c3_scope_keyboard_armed&&mapping.is_none()''')
    s=once(s,'''        if !c2_key&&c.confirmed != Some(true)''','''        if !c2_key&&!c3_scope_keyboard_armed&&c.confirmed != Some(true)''')
    s=once(s,'''        let via = self.post(&c.cmd_id, &events, target)?;''','''        let via = self.post(&c.cmd_id, &events, target)?;
        let type_receipt=if c3_window_type{
            Some(self.b.input.take_owner_c3_window_type_receipt().filter(|r|r.matches_line(&line))
                .ok_or("C3 actual checked window typing receipt unavailable after original post")?)
        }else{None};
        let nav_receipt=if c3_key_nav&&!c3_window_type{
            Some(self.b.input.take_owner_c3_key_nav_receipt().filter(|r|r.matches_line(&line))
                .ok_or("C3 actual checked navigation receipt unavailable after original post")?)
        }else{None};''')
    s=once(s,'''        if let Some(r)=c3_receipt{result["kouwen_c3_pointer"]=json!(r);}''','''        if let Some(r)=c3_receipt{result["kouwen_c3_pointer"]=json!(r);}
        if let Some(r)=nav_receipt{result["kouwen_c3_key_nav"]=json!(r);}
        if let Some(r)=type_receipt{result["kouwen_c3_window_type"]=json!(r);}''')
    # A mark/no-input path must not consume arbitrary nav sidecars.
    s=once(s,'''        if self.cfg.c3_goal&&c.line.split_whitespace().next()==Some("circle"){
            return self.run_c3_circle(c);''','''        if self.cfg.c3_goal&&c.line.split_whitespace().next()==Some("circle"){
            if c.kouwen_key_nav.is_some(){return Err("C3 navigation binding not applicable".into())}
            return self.run_c3_circle(c);''')
    # On actual task/freeze changes, discard old source receipts rather than
    # extending lifetime; new actual captured frames can reestablish proof.
    s=once(s,'''                        self.c2_retire_focus();''','''                        self.c2_retire_focus();self.c3_key_nav_receipts.clear();self.c3_scope_keyboard_frames.clear();''')
    s=once(s,'''        self.c2_retire_focus();
''','''        self.c2_retire_focus();self.c3_key_nav_receipts.clear();self.c3_scope_keyboard_frames.clear();
''')
    return s
def lib(s):
    return once(s,"mod c3_pointer_native;","mod c3_pointer_native;\n#[cfg(target_os=\"linux\")]\nmod c3_key_nav_native;")
def x11(s):
    # Both reviewed profiles use the same real root-pointer query and owned
    # held-input tracker, with the original sticky-release veto. No AX query.
    s=once(s,'''        if !self.c2_reviewed||self.release_unknown{return None}''',
        '''        if !(self.c2_reviewed||self.c3_reviewed)||self.release_unknown{return None}''')
    s=once(s,'''        if !self.c2_reviewed||self.c3_reviewed||self.release_unknown{return false}''','''        if self.c3_reviewed||self.release_unknown{return false}''')
    s=once(s,'''    armed_document:Option<(String,[i32;4])>,''','''    armed_document:Option<(String,[i32;4])>,
    armed_ordinary:Option<(String,[i32;4],bool)>,''')
    s=once(s,'armed:None,armed_document:None','armed:None,armed_document:None,armed_ordinary:None')
    # Clear both field proof forms on any original release/rearm. Each
    # exact existing field proof remains one action, not generic focus.
    s=s.replace('c.armed=None;c.armed_document=None;', 'c.armed=None;c.armed_document=None;c.armed_ordinary=None;')
    s=once(s,'''        self.c2.as_mut().unwrap().armed=Some((w,bounds,click));true''','''        let v2=self.c3_nav_secret.is_some();
        let c=self.c2.as_mut().unwrap();c.armed=Some((w,bounds,click));
        if v2{c.armed_ordinary=Some((s.token,s.rect,s.navigation));}true''')
    s=once(s,'''        let armed_document=self.c2.as_mut().and_then(|c|c.armed_document.take());''','''        let armed_document=self.c2.as_mut().and_then(|c|c.armed_document.take());
        let armed_ordinary=self.c2.as_mut().and_then(|c|c.armed_ordinary.take());''')
    s=once(s,'''            Some(w.focus)
        }else{None};''','''            if let Some((token,rect,navigation))=armed_ordinary{
                let Some((actual,views))=self.c2_sample(b,p)else{return Err("C3 editable focus changed".into())};
                if actual!=w||!views.ordinary.is_some_and(|s|s.token==token&&s.rect==rect&&s.navigation==navigation)
                    ||!c2_input_idle(&self.x){return Err("C3 editable focus changed".into())}
            }
            Some(w.focus)
        }else{None};''')
    s=once(s,'''        let via=input::drive_post_tracked(&mut self.held, events, &mut self.release_unknown, |event| send_event_checked_focus(x,event,false,focus))?;''','''        let checked=self.c3_nav_secret.is_some()&&keys&&focus.is_some();
        let via=input::drive_post_tracked(&mut self.held, events, &mut self.release_unknown, |event| {
            if let (true,Some(focus),PlannedEvent::Unicode{text})=(checked,focus,event){
                return checked_unicode_text(x,text,Some(focus))
            }
            send_event_checked_focus(x,event,checked,focus)
        })?;''')
    s=once(s,'''fn send_event_checked_focus(x:&X11,event:&PlannedEvent,checked:bool,focus:Option<u32>)->Result<(),String>{''','''// Existing XTest keycode and exact Unicode keysym mapping, only C3 v2
// positive editable text. No clipboard, input script, or global held
// modifier. Borrow at most one unused keycode per character, restore it
// before the next character even after failure.
fn checked_unicode_text(x:&X11,text:&str,focus:Option<u32>)->Result<(),String>{
    for ch in text.chars(){
        if focus.is_some_and(|f|x.conn.get_input_focus().ok().and_then(|c|c.reply().ok()).map(|r|r.focus)!=Some(f))||!c2_input_idle(x){
            return Err("C3 actual editable focus or physical input changed".into())
        }
        let sym=keysyms::char_keysym(ch).ok_or("C3 Unicode key unavailable")?;
        let send=|code,press|fake(x,if press{xproto::KEY_PRESS_EVENT}else{xproto::KEY_RELEASE_EVENT},code,0,0,true);
        if let Some((code,shift))=x.keycodes_for(sym)?.into_iter().min_by_key(|(_,s)|*s){
            let shift=if shift{Some(x.keycodes_for(0xffe1)?.into_iter().find_map(|(c,s)|(!s&&c!=code).then_some(c))
                .ok_or("C3 Shift key unavailable")?)}else{None};
            crate::c3_key_nav_native::checked_character_pair(code,shift,send)?;
        }else{
            let (min,per,syms)=x.keyboard_map()?;let per_n=per.max(1) as usize;
            let spare=syms.chunks(per_n).enumerate().rev().find(|(_,c)|c.iter().all(|s|*s==0))
                .map(|(i,_)|min+i as u8).ok_or("C3 Unicode spare keycode unavailable")?;
            let set=|on|->Result<(),String>{
                x.conn.change_keyboard_mapping(1,spare,per,&vec![if on{sym}else{0};per_n]).map_err(e)?.check().map_err(e)?;
                x.conn.sync().map_err(e)
            };
            crate::c3_key_nav_native::with_temporary_keycode(set,||{
                if focus.is_some_and(|f|x.conn.get_input_focus().ok().and_then(|c|c.reply().ok()).map(|r|r.focus)!=Some(f))||!c2_input_idle(x){
                    return Err("C3 actual editable focus or physical input changed".into())
                }
                crate::c3_key_nav_native::checked_character_pair(spare,None,send)
            })?;
        }
    }
    x.conn.sync().map_err(e)?;
    if !c2_input_idle(x){return Err("C3 typed input physical release unconfirmed".into())}
    Ok(())
}
fn send_event_checked_focus(x:&X11,event:&PlannedEvent,checked:bool,focus:Option<u32>)->Result<(),String>{''')
    s=once(s,'''                key(x, keysym, press, checked)?;''','''                if checked&&focus.is_some(){
                    // Exact reviewed v2 Return uses an existing direct
                    // non-shift code, never a borrowed/modified map.
                    let code=x.keycodes_for(keysym)?.into_iter().find_map(|(c,s)|(!s).then_some(c)).ok_or("C3 actual Return key unavailable")?;
                    fake(x,if press{xproto::KEY_PRESS_EVENT}else{xproto::KEY_RELEASE_EVENT},code,0,0,true)?;
                }else{key(x, keysym, press, checked)?;}''')
    s=once(s,'''    c3_reviewed:bool,''','''    c3_reviewed:bool,
    c3_nav_secret:Option<String>,
    c3_nav_armed:Option<([f64;4],freefall_client_core::protocol::NativeC3KeyNav)>,
    c3_scope_armed:bool,
    c3_nav_receipt:Option<freefall_client_core::backend::OwnerC3KeyNavReceipt>,
    c3_window_type_receipt:Option<freefall_client_core::backend::OwnerC3WindowTypeReceipt>,''')
    s=once(s,'''            c3_reviewed:false,c3_pointer_receipt:None,c3_pointer_failure:None,''','''            c3_reviewed:false,c3_pointer_receipt:None,c3_pointer_failure:None,
            c3_nav_secret:None,c3_nav_armed:None,c3_scope_armed:false,c3_nav_receipt:None,c3_window_type_receipt:None,''')
    s=once(s,'''        if let Some(c)=self.c2.as_mut(){c.armed=None;c.armed_document=None;c.armed_ordinary=None;}
        let x = &self.x;''','''        if let Some(c)=self.c2.as_mut(){c.armed=None;c.armed_document=None;c.armed_ordinary=None;}
        self.c3_nav_armed=None;self.c3_scope_armed=false;
        let x = &self.x;''')
    s=once(s,'''impl Input for XTestInput {''','''// The selected one actual monitor must fill the same X root. Global
// navigation never targets another unapproved display or guesses a window.
fn nav_single_root(x:&X11,bounds:[f64;4])->bool{
    if x.conn.setup().roots.len()!=1{return false}
    x.conn.get_geometry(x.root).ok().and_then(|r|r.reply().ok()).is_some_and(|g|
        g.root==x.root&&bounds==[0.,0.,f64::from(g.width),f64::from(g.height)])
}
fn nav_sample(x:&X11,secret:&str,bounds:[f64;4])->Option<freefall_client_core::backend::OwnerC3KeyNavSample>{
    use freefall_client_core::backend::OwnerC3KeyNavSample;
    if !nav_single_root(x,bounds){return None}
    let focus=x.conn.get_input_focus().ok()?.reply().ok()?.focus;
    if focus==x11rb::NONE{return None}
    let global_only=focus==1||focus==x.root;
    let mut path=vec![];
    if !global_only{
        let mut node=focus;let mut reached=false;
        for _ in 0..24{
            let attrs=x.conn.get_window_attributes(node).ok()?.reply().ok()?;
            if attrs.map_state!=MapState::VIEWABLE{return None}
            if x.prop32(node,x.atoms.wm_state,AtomEnum::ATOM,64).contains(&x.atoms.wm_state_hidden){return None}
            let pid=x.prop32(node,x.atoms.wm_pid,AtomEnum::CARDINAL,1).first().copied();
            if pid.is_some_and(|p|p==std::process::id()||p==unsafe{libc::getppid()} as u32){return None}
            let geo=x.conn.get_geometry(node).ok()?.reply().ok()?;
            let pos=x.conn.translate_coordinates(node,x.root,0,0).ok()?.reply().ok()?;
            if geo.root!=x.root||!pos.same_screen||geo.width==0||geo.height==0{return None}
            let rect=[i32::from(pos.dst_x),i32::from(pos.dst_y),i32::from(geo.width),i32::from(geo.height)];
            // For visible focused surface, require actual overlap with the
            // approved sole X root; focus can be the shell's override popup.
            if node==focus&&(i64::from(rect[0])+i64::from(rect[2])<=0||i64::from(rect[1])+i64::from(rect[3])<=0
                ||f64::from(rect[0])>=bounds[2]||f64::from(rect[1])>=bounds[3]){return None}
            let tree=x.conn.query_tree(node).ok()?.reply().ok()?;
            if tree.root!=x.root{return None}
            let start=match pid{Some(pid)=>Some(ProcProbe.start_time(pid)?),None=>None};
            path.push((node,tree.parent,pid,start,rect));
            if tree.parent==x.root{reached=true;break}
            if tree.parent<=1||tree.parent==node{return None}node=tree.parent;
        }
        if !reached{return None}
    }
    if x.conn.get_input_focus().ok()?.reply().ok()?.focus!=focus||!nav_single_root(x,bounds){return None}
    let data=serde_json::to_vec(&(secret,x.root,focus,global_only,path)).ok()?;
    Some(OwnerC3KeyNavSample{token:freefall_client_core::owner::sha256_hex(&data),global_only,
        observed_mono_ns:crate::owner_clock::monotonic_ns()?})
}
struct KeyNavProbe<'a>{x:&'a X11,secret:&'a str,bounds:[f64;4],expected:Option<&'a freefall_client_core::protocol::NativeC3KeyNav>}
impl crate::c3_key_nav_native::Probe for KeyNavProbe<'_>{
    fn code(&mut self,key:&str)->Option<u8>{
        self.x.keycodes_for(keysyms::keysym(key).ok()?).ok()?.into_iter().find_map(|(c,shift)|(!shift).then_some(c))
    }
    fn focus_current(&mut self)->bool{
        self.expected.is_some_and(|expected|nav_sample(self.x,self.secret,self.bounds).is_some_and(|f|f.token==expected.token
            &&f.global_only==expected.global_only&&f.observed_mono_ns>=expected.observed_mono_ns))
    }
    fn held_exact(&mut self,codes:&[u8])->bool{
        self.x.conn.query_keymap().ok().and_then(|r|r.reply().ok()).is_some_and(|q|
            (0..256usize).all(|k|((q.keys[k/8]&(1<<(k%8)))!=0)==codes.contains(&(k as u8))))
            &&self.x.conn.query_pointer(self.x.root).ok().and_then(|r|r.reply().ok()).is_some_and(|q|q.same_screen&&q.root==self.x.root&&u16::from(q.mask)&0x1f00==0)
    }
    fn send_checked(&mut self,code:u8,press:bool)->Result<(),String>{
        fake(self.x,if press{xproto::KEY_PRESS_EVENT}else{xproto::KEY_RELEASE_EVENT},code,0,0,true)
    }
    fn sync(&mut self)->Result<(),String>{self.x.conn.sync().map_err(e)}
}
impl Input for XTestInput {
    fn enable_owner_c3_key_nav(&mut self,secret:&str)->bool{
        if !self.c3_reviewed||self.release_unknown||secret.len()<32||self.c3_nav_secret.is_some(){return false}
        self.c3_nav_secret=Some(secret.to_owned());true
    }
    fn owner_c3_key_nav_supported(&self,bounds:[f64;4])->bool{self.c3_reviewed&&self.c3_nav_secret.is_some()&&nav_single_root(&self.x,bounds)}
    fn owner_c3_key_nav_sample(&self,bounds:[f64;4])->Option<freefall_client_core::backend::OwnerC3KeyNavSample>{
        if self.release_unknown||!self.held.is_empty(){return None}
        nav_sample(&self.x,self.c3_nav_secret.as_deref()?,bounds)
    }
    fn owner_c3_arm_key_nav(&mut self,bounds:[f64;4],expected:&freefall_client_core::protocol::NativeC3KeyNav)->bool{
        self.c3_nav_armed=None;
        if !expected.valid()||!c2_input_idle(&self.x)||!self.owner_c3_key_nav_sample(bounds).is_some_and(|s|
            s.token==expected.token&&s.global_only==expected.global_only&&s.observed_mono_ns>=expected.observed_mono_ns){return false}
        self.c3_nav_armed=Some((bounds,expected.clone()));true
    }
    fn take_owner_c3_key_nav_receipt(&mut self)->Option<freefall_client_core::backend::OwnerC3KeyNavReceipt>{self.c3_nav_receipt.take()}
    fn owner_c3_window_keyboard_supported(&self,bounds:[f64;4])->bool{self.c3_reviewed&&self.c3_nav_secret.is_some()&&nav_single_root(&self.x,bounds)}
    fn owner_c3_arm_scope_keyboard(&mut self,bounds:[f64;4])->bool{
        self.c3_nav_armed=None;self.c3_scope_armed=false;
        if !self.owner_c3_window_keyboard_supported(bounds)||self.release_unknown||!self.held.is_empty()||!c2_input_idle(&self.x){return false}
        self.c3_scope_armed=true;true
    }
    fn take_owner_c3_window_type_receipt(&mut self)->Option<freefall_client_core::backend::OwnerC3WindowTypeReceipt>{self.c3_window_type_receipt.take()}
''')
    s=once(s,'''        self.c2_scroll_checked=false;self.c3_pointer_receipt=None;self.c3_pointer_failure=None;''','''        self.c2_scroll_checked=false;self.c3_pointer_receipt=None;self.c3_pointer_failure=None;
        self.c3_nav_receipt=None;self.c3_window_type_receipt=None;let nav=self.c3_nav_armed.take();let scope_keyboard=std::mem::take(&mut self.c3_scope_armed);''')
    s=once(s,'''        let keys=events.iter().any(|e|matches!(e,PlannedEvent::KeyDown{..}|PlannedEvent::Unicode{..}));''','''        if scope_keyboard{
            if self.release_unknown||!self.held.is_empty()||!c2_input_idle(&self.x){return Err("C3 physical keyboard unavailable".into())}
            if let [PlannedEvent::Unicode{text}]=events{
                if !freefall_client_core::backend::c3_window_text_allowed(text){return Err("C3 actual keyboard input outside reviewed profile".into())}
                // OS delivers ordinary key events; never query application
                // or X11 focus. Checked native pairs and actual held-empty
                // state are the only mechanical evidence for typing.
                if let Err(err)=checked_unicode_text(&self.x,text,None){self.release_unknown=true;return Err(err)}
                self.c3_window_type_receipt=Some(freefall_client_core::backend::OwnerC3WindowTypeReceipt{v:1,char_count:text.chars().count() as u16,release_known:true});
                return Ok("hid-events")
            }
            let mut p=KeyNavProbe{x:&self.x,secret:"",bounds:[0.;4],expected:None};
            let receipt=crate::c3_key_nav_native::execute_scoped(&mut p,events,&mut self.held,&mut self.release_unknown)?;
            self.c3_nav_receipt=Some(receipt);return Ok("hid-events")
        }
        if let Some((bounds,expected))=nav{
            let secret=self.c3_nav_secret.as_deref().ok_or("C3 navigation backend unavailable")?;
            // Owner core already checked the exact retained frame and command,
            // and this backend positively rechecks focus + each own key pair.
            let mut p=KeyNavProbe{x:&self.x,secret,bounds,expected:Some(&expected)};
            let receipt=crate::c3_key_nav_native::execute(&mut p,events,&mut self.held,&mut self.release_unknown)?;
            self.c3_nav_receipt=Some(receipt);return Ok("hid-events")
        }
        let keys=events.iter().any(|e|matches!(e,PlannedEvent::KeyDown{..}|PlannedEvent::Unicode{..}));''')
    return s
def prepare_c3_key_nav(stage:Path):
    c=stage/"clients"
    for path,fn in [(c/"protocol/src/lib.rs",protocol),(c/"core/src/app_wire.rs",app_wire),
        (c/"core/src/backend.rs",backend),(c/"core/src/session.rs",core),
        (c/"linux/src/owner_runtime.rs",owner),(c/"linux/src/lib.rs",lib),(c/"linux/src/x11.rs",x11)]:
        path.write_text(fn(path.read_text()))
    p=Path(__file__).parent
    (c/"linux/src/c3_key_nav_native.rs").write_bytes((p/"c3_key_nav_native.rs").read_bytes())
    (c/"core/tests/kouwen_c3_key_nav.rs").write_bytes((p/"test_c3_key_nav.rs").read_bytes())
    with (c/"linux/src/x11.rs").open("a") as out:
        out.write((p/"test_isolated_input.rs").read_text())
    (c/"linux/src/target_centroid.py").write_bytes((p/"target_centroid.py").read_bytes())
