"""Distinct, actual positive C3 document typing/newline evidence.

The existing C2 short field/navigation wire/profile is unchanged. C3 generic
document proof requires a true focused nonsecure editable MULTI_LINE document
text field and exact selected-screen native frame. No arbitrary Enter submit
or embedded controls, and no accessibility text/name/value is exported.
"""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("C3 document anchor "+a[:105])
    return s.replace(a,b,1)

def protocol(s):
    s=once(s,'''#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub struct WireCommand {''','''/// Distinct actual native document field/one newline eligibility. Not a
/// model label and never a generic submission exception.
#[derive(Serialize,Deserialize,Debug,Clone,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub struct NativeC3DocumentFocus{
    pub v:u8,pub frame_seq:u32,pub capture_epoch:u64,pub layout_revision:u64,
    pub target_signature:String,pub clock_ref:String,pub observed_mono_ns:u64,
    pub token:String,pub rect:[i32;4],pub kind:String,pub multiline:bool,
}
impl NativeC3DocumentFocus{
    pub fn valid(&self)->bool{
        let digest=|s:&str|s.len()==64&&s.bytes().all(|b|matches!(b,b'0'..=b'9'|b'a'..=b'f'));
        self.v==1&&self.frame_seq>0&&self.capture_epoch>0&&self.layout_revision>0
            &&self.observed_mono_ns>0&&self.observed_mono_ns<(1u64<<63)
            &&self.kind=="document_editable"&&self.multiline
            &&digest(&self.target_signature)&&digest(&self.token)
            &&self.clock_ref.strip_prefix("linux-monotonic:").is_some_and(digest)
            &&self.rect[2]>0&&self.rect[3]>0
    }
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub struct WireCommand {''')
    return once(s,'''    pub kouwen_focus:Option<NativeC2Focus>,''','''    pub kouwen_focus:Option<NativeC2Focus>,
    #[serde(default,skip_serializing_if="Option::is_none")]
    pub kouwen_document_focus:Option<NativeC3DocumentFocus>,''')

def backend(s):
    s=once(s,'''/// Positive checked native C3 pointer receipt.''','''/// Both views of the same local focus probe; the document view is distinct
/// and may be available without an old ordinary C2 role. No text is sampled.
pub struct OwnerC3FieldSample{
    pub ordinary:Option<OwnerFocusSample>,pub document:Option<OwnerFocusSample>,
}
/// Positive checked native C3 pointer receipt.''')
    return once(s,'''    fn owner_c2_focus_supported(&self)->bool{false}''','''    fn owner_c2_focus_supported(&self)->bool{false}
    fn owner_c3_document_supported(&self)->bool{false}
    fn owner_c3_field_sample(&mut self,bounds:[f64;4],click:[i32;2])->OwnerC3FieldSample{
        OwnerC3FieldSample{ordinary:self.owner_c2_focus(bounds,click),document:None}
    }
    fn owner_c3_arm_document(&mut self,_bounds:[f64;4],_click:[i32;2],_e:&crate::protocol::NativeC3DocumentFocus)->bool{false}''')

def focus_probe(s):
    s=once(s,'''fn navigation_location(toolbar:bool,unsafe_container:bool)->bool{toolbar&&!unsafe_container}''','''/// Positive metadata only. Standard AT-SPI editable TEXT/EDITBAR/ENTRY,
/// PARAGRAPH or DOCUMENT_TEXT, actual focus, true multi-line state, and
/// EditableText interface. Doc role can be the field itself or an ancestor.
/// Reject web/email/form/dialog/password/terminal/combo/container modes.
fn document_field(role:u32,states:&[u32],interfaces:&[String])->bool{
    matches!(role,61|73|77|79|94)&&visible(states)
        &&[7,8,12,17,24].iter().all(|b|has_state(states,*b))&&!has_state(states,26)
        &&interfaces.iter().any(|i|i=="org.a11y.atspi.EditableText")
}
fn document_unsafe_container(role:u32)->bool{matches!(role,2|11|16|19|40|60|87|92|93|95|96)}
fn document_location(document_text:bool,unsafe_container:bool)->bool{document_text&&!unsafe_container}
fn document_attrs(attrs:&HashMap<String,String>)->bool{
    attrs.get("text-input-type").is_none_or(|s|matches!(s.as_str(),"text"|"multiline"))
        &&attrs.get("xml-roles").is_none_or(|s|!s.split_ascii_whitespace().any(|v|
            matches!(v,"form"|"searchbox"|"combobox"|"spinbutton"|"button"|"password")))
}
pub(crate) struct FieldViews{
    pub ordinary:Option<OwnerFocusSample>,pub document:Option<OwnerFocusSample>,
}
fn navigation_location(toolbar:bool,unsafe_container:bool)->bool{toolbar&&!unsafe_container}''')
    s=once(s,'''salt:&str,window_token:&str)->Option<OwnerFocusSample>{''','''salt:&str,window_token:&str,allow_document:bool)->Option<FieldViews>{''')
    s=once(s,'''let mut toolbar=false;let mut unsafe_container=false;''','''let mut toolbar=false;let mut unsafe_container=false;
        let mut document_text=false;let mut unsafe_document=false;''')
    s=once(s,'''            toolbar|=role==63;unsafe_container|=submission_container(role);
            if matches!(role,61|77|79)&&has_state(&states,12){
                let ifaces:Vec<String>=self.item(end,&node,A,"GetInterfaces",&())?;
                if !editable(role,&states,&ifaces){return None}''','''            toolbar|=role==63;unsafe_container|=submission_container(role);
            document_text|=role==94;unsafe_document|=document_unsafe_container(role);
            if (matches!(role,61|77|79)||(allow_document&&matches!(role,73|94)))&&has_state(&states,12){
                let ifaces:Vec<String>=self.item(end,&node,A,"GetInterfaces",&())?;
                let ordinary=editable(role,&states,&ifaces);
                let doc_possible=allow_document&&document_field(role,&states,&ifaces);
                if !ordinary&&!doc_possible{return None}''')
    s=once(s,'''                candidate=Some((freefall_client_core::owner::sha256_hex(&bytes),rect,nav));''','''                candidate=Some((freefall_client_core::owner::sha256_hex(&bytes),rect,nav,ordinary,doc_possible&&document_attrs(&attrs)));''')
    s=once(s,'''        let (token,rect,navigation)=candidate?;
        stage.0="verified_metadata";
        let observed_mono_ns=crate::owner_clock::monotonic_ns()?;
        Some(OwnerFocusSample{token,rect,navigation:navigation&&navigation_location(toolbar,unsafe_container),observed_mono_ns})''','''        let (token,rect,navigation,ordinary,doc_possible)=candidate?;
        stage.0="verified_metadata";
        let observed_mono_ns=crate::owner_clock::monotonic_ns()?;
        let sample=OwnerFocusSample{token,rect,navigation:navigation&&navigation_location(toolbar,unsafe_container),observed_mono_ns};
        let document=(doc_possible&&document_location(document_text,unsafe_document)&&!navigation)
            .then(||{let mut s=sample.clone();s.navigation=false;s});
        let ordinary=ordinary.then_some(sample);
        if ordinary.is_none()&&document.is_none(){return None}
        Some(FieldViews{ordinary,document})''')
    return once(s,''' #[test]fn field_and_click_must_fit_exact_display_no_overflow(){''',''' #[test]fn document_multiline_positive_and_unsafe_containers_never_certify_newline(){
  let i=vec!["org.a11y.atspi.EditableText".into()];let s=states(&[7,8,12,17,24,25,30]);
  for role in [61,73,77,79,94]{assert!(document_field(role,&s,&i))}
  for role in [2,11,16,19,40,60,87,92,93,95,96]{assert!(!document_field(role,&s,&i));assert!(document_unsafe_container(role))}
  assert!(!document_field(94,&states(&[7,8,12,24,25,30]),&i));
  assert!(!document_field(94,&states(&[7,8,12,17,24,25,26,30]),&i));
  assert!(!document_field(94,&s,&[]));
  assert!(document_location(true,false));assert!(!document_location(false,false));assert!(!document_location(true,true));
  let mut a=HashMap::new();assert!(document_attrs(&a));
  for bad in ["url","search","password","email"]{a.insert("text-input-type".into(),bad.into());assert!(!document_attrs(&a))}
  a.clear();a.insert("xml-roles".into(),"searchbox".into());assert!(!document_attrs(&a));
 }
 #[test]fn field_and_click_must_fit_exact_display_no_overflow(){''')

def x11(s):
    s=once(s,'''    armed:Option<(C2Window,[f64;4],[i32;2])>,
}''','''    armed:Option<(C2Window,[f64;4],[i32;2])>,
    armed_document:Option<(String,[i32;4])>,
}''')
    s=once(s,'''fn c2_sample(&self,bounds:[f64;4],click:[i32;2])->Option<(C2Window,freefall_client_core::backend::OwnerFocusSample)>''','''fn c2_sample(&self,bounds:[f64;4],click:[i32;2])->Option<(C2Window,crate::c2_focus_probe::FieldViews)>''')
    s=once(s,'''click,bounds,w.rect,w.frame_rect,&c.secret,&marker)?;''','''click,bounds,w.rect,w.frame_rect,&c.secret,&marker,self.c3_reviewed)?;''')
    s=once(s,'''if let Some(c)=self.c2.as_mut(){c.armed=None;}
        let x = &self.x;''','''if let Some(c)=self.c2.as_mut(){c.armed=None;c.armed_document=None;}
        let x = &self.x;''')
    s=once(s,'''self.c2=Some(C2Focus{probe,secret:secret.to_owned(),armed:None});''','''self.c2=Some(C2Focus{probe,secret:secret.to_owned(),armed:None,armed_document:None});''')
    s=once(s,'''        self.c2_sample(bounds,click).map(|(_,s)|s)
    }
    fn owner_c2_arm_focus''','''        self.c2_sample(bounds,click).and_then(|(_,s)|s.ordinary)
    }
    fn owner_c3_document_supported(&self)->bool{self.c3_reviewed&&self.c2.is_some()}
    fn owner_c3_field_sample(&mut self,bounds:[f64;4],click:[i32;2])->freefall_client_core::backend::OwnerC3FieldSample{
        let Some((_,views))=self.c2_sample(bounds,click)else{
            return freefall_client_core::backend::OwnerC3FieldSample{ordinary:None,document:None}
        };
        freefall_client_core::backend::OwnerC3FieldSample{ordinary:views.ordinary,document:views.document}
    }
    fn owner_c3_arm_document(&mut self,bounds:[f64;4],click:[i32;2],e:&freefall_client_core::protocol::NativeC3DocumentFocus)->bool{
        if let Some(c)=self.c2.as_mut(){c.armed=None;c.armed_document=None;}
        if !self.c3_reviewed||!e.valid(){return false}
        let Some((w,s))=self.c2_sample(bounds,click)else{return false};
        let Some(d)=s.document else{return false};
        if d.token!=e.token||d.rect!=e.rect||d.observed_mono_ns<e.observed_mono_ns{return false}
        let c=self.c2.as_mut().unwrap();c.armed=Some((w,bounds,click));c.armed_document=Some((d.token,d.rect));true
    }
    fn owner_c2_arm_focus''')
    s=once(s,'''        if let Some(c)=self.c2.as_mut(){c.armed=None;}
        let Some((w,s))=self.c2_sample(bounds,click)else{return false};
        if !e.valid()||s.token''','''        if let Some(c)=self.c2.as_mut(){c.armed=None;c.armed_document=None;}
        let Some((w,views))=self.c2_sample(bounds,click)else{return false};
        let Some(s)=views.ordinary else{return false};
        if !e.valid()||s.token''')
    s=once(s,'''        let armed=self.c2.as_mut().and_then(|c|c.armed.take());
        let focus=if keys&&self.c2.is_some(){''','''        let armed=self.c2.as_mut().and_then(|c|c.armed.take());
        let armed_document=self.c2.as_mut().and_then(|c|c.armed_document.take());
        let focus=if keys&&self.c2.is_some(){''')
    return once(s,'''            if self.c2_window(b,p).as_ref()!=Some(&w)||!self.held.names().is_empty()||!c2_input_idle(&self.x){return Err("C2 actual focus or physical input changed".into())}
            Some(w.focus)''','''            if self.c2_window(b,p).as_ref()!=Some(&w)||!self.held.names().is_empty()||!c2_input_idle(&self.x){return Err("C2 actual focus or physical input changed".into())}
            // Immediately re-observe positive document metadata on the
            // original XTest connection. Same native window alone is not
            // proof that Return is still an editor newline.
            if let Some((token,rect))=armed_document{
                let Some((actual,views))=self.c2_sample(b,p)else{return Err("C3 document focus changed".into())};
                if actual!=w||!views.document.is_some_and(|s|s.token==token&&s.rect==rect)
                    ||!c2_input_idle(&self.x){return Err("C3 document focus changed".into())}
            }
            Some(w.focus)''')

def core(s):
    s=once(s,'''    c2_focus_receipts:VecDeque<crate::protocol::NativeC2Focus>,''','''    c2_focus_receipts:VecDeque<crate::protocol::NativeC2Focus>,
    c3_document_receipts:VecDeque<crate::protocol::NativeC3DocumentFocus>,''')
    s=once(s,'''c2_focus_receipts:VecDeque::new(),''','''c2_focus_receipts:VecDeque::new(),c3_document_receipts:VecDeque::new(),''')
    s=once(s,'''        if self.c2_focus_capable(){capabilities.push("kouwen.c2.focus.v1".into());}''','''        if self.c2_focus_capable(){capabilities.push("kouwen.c2.focus.v1".into());}
        if self.c3_document_capable(){capabilities.push("kouwen.c3.document.v1".into());}''')
    s=once(s,'''    fn c2_retire_focus(&mut self){self.c2_click=None;self.c2_task=None;self.c2_focus_receipts.clear();}''','''    fn c3_document_capable(&self)->bool{
        self.c3_pointer_capable()&&self.b.input.owner_c3_document_supported()
    }
    fn c2_retire_focus(&mut self){
        self.c2_click=None;self.c2_task=None;self.c2_focus_receipts.clear();self.c3_document_receipts.clear();
    }
    fn c3_arm_document(&mut self,c:&WireCommand,line:&Line)->Result<(),String>{
        let err=||"C3 actual retained multiline document focus unavailable; no key input posted".to_string();
        if !self.owner_verified||!self.c3_document_capable()||self.stopped||self.input_blocked()
            ||self.guard.tripped().is_some()||self.frames_held.is_some()||c.confirmed.is_some()||c.kouwen_focus.is_some()
            ||self.c2_task.is_none_or(|t|self.handoff_active_tasks.as_slice()!=[t]){return Err(err())}
        let r=c.kouwen_document_focus.as_ref().filter(|r|r.valid()).ok_or_else(err)?;
        if c.frame_seq!=Some(r.frame_seq)||c.seq!=Some(r.frame_seq)
            ||!self.c3_document_receipts.iter().any(|old|old==r)||!self.frames.iter().any(|(seq,_)|*seq==r.frame_seq)
            ||r.capture_epoch!=self.capture_epoch||r.layout_revision!=self.geometry_revision
            ||self.native_display_signature.as_ref()!=Some(&r.target_signature)
            ||self.native_command_clock_ref.as_ref()!=Some(&r.clock_ref)
            ||self.selected_display_witness_current().as_ref()!=Some(&r.target_signature){return Err(err())}
        let now=self.b.capture.owner_command_clock().filter(|n|n.valid()&&n.clock_ref==r.clock_ref).ok_or_else(err)?.mono_ns;
        if now.checked_sub(r.observed_mono_ns).is_none_or(|age|age>3_000_000_000){return Err(err())}
        match line{
            Line::Type{text} if !text.is_empty()&&text.chars().count()<=128&&text.len()<=512
                &&!text.chars().any(|ch|ch.is_control()||ch=='\\u{2028}'||ch=='\\u{2029}')=>{},
            Line::Press{keys} if keys.len()==1&&submit_key(&keys[0])==Some("return")=>{},
            _=>return Err(err())
        }
        let p=self.c2_click.ok_or_else(err)?;
        let bounds=self.b.capture.display_bounds(self.cfg.scope.display()).ok_or_else(err)?;
        if self.poll_user()?!=Decision::Ignore{return Err(err())}
        if !self.b.input.owner_c3_arm_document(bounds,p,r)||self.poll_user()?!=Decision::Ignore
            ||self.stopped||self.input_blocked()||self.guard.tripped().is_some(){return Err(err())}
        self.c3_document_receipts.clear();self.c2_focus_receipts.clear(); // one key post per exact frame
        Ok(())
    }''')
    s=once(s,'''        self.c2_focus_receipts.clear(); // one key post per exact observation''','''        self.c2_focus_receipts.clear(); self.c3_document_receipts.clear(); // one key post per exact observation''')
    s=once(s,'''        let c2_before=if self.c2_focus_capable()&&self.owner_verified{''','''        let c2_before=if (self.c2_focus_capable()||self.c3_document_capable())&&self.owner_verified{''')
    s=once(s,'''                        if let Some(f)=self.b.input.owner_c2_focus(bounds,p){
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
                        }''','''                        let ordinary_cap=self.c2_focus_capable();let doc_cap=self.c3_document_capable();
                        let views=if doc_cap{self.b.input.owner_c3_field_sample(bounds,p)}
                            else{crate::backend::OwnerC3FieldSample{ordinary:self.b.input.owner_c2_focus(bounds,p),document:None}};
                        if self.b.input.owner_c2_focus_marker(bounds,p).as_ref()==Some(before){
                            if let Some(f)=views.ordinary.filter(|f|ordinary_cap&&f.observed_mono_ns.checked_sub(sampled).is_some_and(|age|age<=350_000_000)){
                                let proof=crate::protocol::NativeC2Focus{v:1,frame_seq:seq,capture_epoch:self.capture_epoch,
                                    layout_revision:self.geometry_revision,target_signature:sig.clone(),clock_ref:clock.clone(),
                                    observed_mono_ns:f.observed_mono_ns,token:f.token,editable:true,navigation:f.navigation,rect:f.rect};
                                if proof.valid(){
                                    data["kouwen_focus"]=json!(&proof);self.c2_focus_receipts.push_back(proof);
                                    while self.c2_focus_receipts.len()>KEEP_FRAMES{self.c2_focus_receipts.pop_front();}
                                }
                            }
                            if let Some(f)=views.document.filter(|f|doc_cap&&!f.navigation&&f.observed_mono_ns.checked_sub(sampled).is_some_and(|age|age<=350_000_000)){
                                let proof=crate::protocol::NativeC3DocumentFocus{v:1,frame_seq:seq,capture_epoch:self.capture_epoch,
                                    layout_revision:self.geometry_revision,target_signature:sig.clone(),clock_ref:clock.clone(),
                                    observed_mono_ns:f.observed_mono_ns,token:f.token,rect:f.rect,kind:"document_editable".into(),multiline:true};
                                if proof.valid(){
                                    data["kouwen_document_focus"]=json!(&proof);self.c3_document_receipts.push_back(proof);
                                    while self.c3_document_receipts.len()>KEEP_FRAMES{self.c3_document_receipts.pop_front();}
                                }
                            }
                        }''')
    s=once(s,'''        if c.kouwen_focus.is_some()&&!c2_key{return Err("C2 focus binding not applicable".into())}''','''        if c.kouwen_focus.is_some()&&!c2_key{return Err("C2 focus binding not applicable".into())}
        if c.kouwen_document_focus.is_some()&&(!self.cfg.c3_goal||!c2_key||c.kouwen_focus.is_some()){
            return Err("C3 document focus binding not applicable".into())
        }''')
    s=once(s,'''        if c2_key{self.c2_arm_key(c,&line)?;}''','''        if c2_key{
            if c.kouwen_document_focus.is_some(){self.c3_arm_document(c,&line)?;}
            else{self.c2_arm_key(c,&line)?;}
        }''')
    return once(s,'''                Line::Press{..}=>self.c2_retire_focus(),''','''                // Only actual positive document newline can retain the
                // original click anchor. Every later key still needs a new
                // same focused native field receipt; navigation Return retires.
                Line::Press{..} if self.cfg.c3_goal&&c.kouwen_document_focus.is_some()=>{},
                Line::Press{..}=>self.c2_retire_focus(),''')

def prepare_c3_document(stage:Path):
    for rel,fn in (("protocol/src/lib.rs",protocol),("core/src/backend.rs",backend),("core/src/session.rs",core),
                   ("linux/src/c2_focus_probe.rs",focus_probe),("linux/src/x11.rs",x11)):
        p=stage/"clients"/rel;p.write_text(fn(p.read_text()))
    (stage/"clients/core/tests/kouwen_c3_document.rs").write_text(Path(__file__).with_name("test_c3_document.rs").read_text())
