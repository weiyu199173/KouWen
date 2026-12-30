"""C3 explicit presentation-only actual X11 mark on original owner scope."""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("C3 mark anchor "+a[:105])
    return s.replace(a,b,1)

def core(s):
    s=once(s,'''pub trait NativeEffects {
    fn drawing_available''','''/// Actual checked mapped X11 display mark (not physical input or semantic
/// effect). Engine awaits original owner ACK; no fake generic draw result.
#[derive(Debug,Clone,Copy,PartialEq,Eq,serde::Serialize)]
pub struct C3MarkReceipt{
    pub v:u8,pub kind:&'static str,pub mapped:bool,pub input_passthrough:bool,pub frame_seq:u32,pub ttl_ms:u32,
    #[serde(skip)] pub geometry:Option<[i32;4]>,
}
fn c3_circle_line(line:&str)->Option<([i64;2],i64)>{
    let mut w=line.split_whitespace();
    if w.next()!=Some("circle"){return None}
    let number=|s:&str|s.bytes().all(|b|b.is_ascii_digit()).then_some(s)?.parse::<i64>().ok();
    let x=number(w.next()?)?;let y=number(w.next()?)?;let r=number(w.next()?)?;
    if w.next().is_some()||!(4..=256).contains(&r){return None}Some(([x,y],r))
}
pub trait NativeEffects {
    fn c3_mark_available(&self)->bool{false}
    fn c3_circle(&mut self,_seq:u32,_center:[i64;2],_radius:i64)->Result<C3MarkReceipt,String>{Err("native C3 mark unavailable".into())}
    fn presentation_tick(&mut self){}
    fn drawing_available''')
    s=once(s,'''    native_draw_capable: bool,''','''    native_draw_capable: bool,
    native_c3_mark_capable:bool,''')
    s=once(s,'''            native_draw_capable: false,''','''            native_draw_capable: false,native_c3_mark_capable:false,''')
    s=once(s,'''    pub fn set_native_draw_capability(&mut self,effects:&dyn NativeEffects){self.native_draw_capable=self.cfg.owner_token.as_ref().is_some_and(|t|!t.trim().is_empty())&&self.cfg.mode!=Mode::DryRun&&effects.drawing_available();}''','''    pub fn set_native_draw_capability(&mut self,effects:&dyn NativeEffects){
        let scoped=self.cfg.owner_token.as_ref().is_some_and(|t|!t.trim().is_empty())&&self.cfg.mode!=Mode::DryRun;
        self.native_draw_capable=scoped&&effects.drawing_available();
        self.native_c3_mark_capable=scoped&&self.cfg.c3_goal&&effects.c3_mark_available();
    }''')
    s=once(s,'''            if self.b.input.owner_c3_pointer_failure_supported(){
                capabilities.push("kouwen.c3.pointer-failure.v1".into());
            }''','''            if self.b.input.owner_c3_pointer_failure_supported(){
                capabilities.push("kouwen.c3.pointer-failure.v1".into());
            }
            if self.native_c3_mark_capable{capabilities.push("kouwen.c3.mark.v1".into());}''')
    s=once(s,'''    pub fn pump(&mut self, timeout: Duration) -> Result<Option<BrainEvent>, String> {
        let left''','''    pub fn pump(&mut self, timeout: Duration) -> Result<Option<BrainEvent>, String> {
        if let Some(e)=self.native_effects.as_mut(){e.presentation_tick();}
        let left''')
    s=once(s,'''        if self.handoff_pause.is_some() { return Err("input_handoff_pending".into()); }
        // Legacy drawings''','''        if self.handoff_pause.is_some() { return Err("input_handoff_pending".into()); }
        if self.cfg.c3_goal&&c.line.split_whitespace().next()==Some("circle"){
            return self.run_c3_circle(c);
        }
        // Legacy drawings''')
    s=once(s,'''    fn run(&mut self, c: &WireCommand) -> Result<Value, String> {''','''    fn run_c3_circle(&mut self,c:&WireCommand)->Result<Value,String>{
        let (center,radius)=c3_circle_line(&c.line).ok_or("C3 mark needs exact circle X Y R")?;
        let err=||"actual reviewed C3 mark unavailable".to_string();
        if !self.owner_verified||!self.c3_pointer_capable()||!self.native_c3_mark_capable||self.stopped
           ||self.input_blocked()||self.guard.tripped().is_some()||self.frames_held.is_some()
           ||c.mode!=Some(self.cfg.mode)||c.confirmed.is_some()||c.activate.is_some()||c.target.is_some()
           ||c.element.is_some()||c.kouwen_focus.is_some()||c.kouwen_document_focus.is_some()
           ||c.kouwen_detail.is_some()||self.handoff_active_tasks.len()!=1
           ||self.native_detail_main_geometry_seq.is_none()||self.native_detail_main_geometry_seq!=self.native_frame_seq()
           ||self.selected_display_witness_current()!=self.native_display_signature{return Err(err())}
        let seq=c.frame_seq.filter(|seq|c.seq==Some(*seq)).ok_or_else(err)?;
        let m=self.frames.iter().find(|(s,_)|*s==seq).map(|(_,m)|*m).ok_or_else(err)?;
        let (_,latest)=self.frames.back().ok_or_else(err)?;
        if m!=*latest||self.b.capture.display_bounds(self.cfg.scope.display())!=Some(m.region)
          ||!self.geometry_key.as_ref().is_some_and(|g|g.scope==self.cfg.scope&&g.hide==self.cfg.hide_password_managers){
            return Err(err())
        }
        let [x,y]=center;
        if x.checked_sub(radius).is_none_or(|v|v<0)||y.checked_sub(radius).is_none_or(|v|v<0)
            ||x.checked_add(radius).is_none_or(|v|v>=i64::from(m.frame[0]))
            ||y.checked_add(radius).is_none_or(|v|v>=i64::from(m.frame[1])){return Err(err())}
        if self.cfg.hide_password_managers{
            let (gx,gy)=m.to_global(x,y)?;
            let rx=radius as f64*m.region[2]/f64::from(m.frame[0]);let ry=radius as f64*m.region[3]/f64::from(m.frame[1]);
            let left=(gx-rx).floor();let top=(gy-ry).floor();let right=(gx+rx).ceil();let bottom=(gy+ry).ceil();
            if privacy::hidden_rects(&self.b.capture.password_manager_windows_for(None),m.region).iter()
                .any(|r|left<r[0]+r[2]&&r[0]<right&&top<r[1]+r[3]&&r[1]<bottom){return Err(err())}
        }
        if self.poll_user()?!=Decision::Ignore||self.stopped||self.input_blocked(){return Err(err())}
        let receipt=self.native_effects.as_mut().filter(|e|e.c3_mark_available()).ok_or_else(err)?.c3_circle(seq,center,radius)?;
        if receipt.v!=1||receipt.kind!="circle"||!receipt.mapped||!receipt.input_passthrough
            ||receipt.frame_seq!=seq||receipt.ttl_ms!=10000{
            if let Some(e)=self.native_effects.as_mut(){e.clear();}
            return Err(err())
        }
        // Only actual visual mark changed the display. It is not a physical
        // action, and no pointer/button/keyboard event is posted.
        self.mark_owner_visual_mutation();
        let mut result=json!({"kouwen_c3_mark":receipt});
        if std::env::var_os("KOUWEN_CORE_METRICS").as_deref()==Some(std::ffi::OsStr::new("1")){
            if let Some([gx,gy,w,h])=receipt.geometry{
                result["kouwen_c3_geometry"]=json!({"v":1,"frame_seq":seq,"frame":m.frame,
                    "points":[[x,y,2*i64::from(gx)+i64::from(w),2*i64::from(gy)+i64::from(h)]],"mark_box":[w,h]});
            }
        }
        Ok(result)
    }
    fn run(&mut self, c: &WireCommand) -> Result<Value, String> {''')
    # Releasing physical input does not cancel the user's board. Escape,
    # explicit clear, stop, loss of the frame and revocation still clear.
    return s

def runtime(s):
    return once(s,'''  let effects=if no_screen||c3_goal{None}else{effects};''','''  let effects=if no_screen||c3_goal{None}else{effects};
  #[cfg(target_os="linux")]
  let effects=if c3_goal&&native_effects_allowed&&reviewed_target.as_ref().is_some_and(|(_,source,_)|*source=="x11"){
      match crate::c3_x11_mark::X11Mark::connect(){
          Ok(m)=>Some(Box::new(m) as Box<dyn NativeEffects>),
          Err(_)=>{output("C3 X11 mark unavailable".into());None}
      }
  }else{effects};''')

def prepare_c3_x11_mark(stage:Path):
    for rel,fn in (("core/src/session.rs",core),("linux/src/owner_runtime.rs",runtime)):
        p=stage/"clients"/rel;p.write_text(fn(p.read_text()))
    p=stage/"clients/linux/Cargo.toml";p.write_text(once(p.read_text(),'"randr", "xinput", "xtest"','"randr", "shape", "xinput", "xtest"'))
    p=stage/"clients/linux/src/lib.rs";p.write_text(once(p.read_text(),'mod c3_pointer_native;','mod c3_pointer_native;\n#[cfg(target_os="linux")]\nmod c3_x11_mark;'))
    (stage/"clients/linux/src/c3_x11_mark.rs").write_text(Path(__file__).with_name("c3_x11_mark.rs").read_text())
    (stage/"clients/core/tests/kouwen_c3_mark.rs").write_text(Path(__file__).with_name("test_c3_mark.rs").read_text())
