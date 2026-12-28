"""Original native same-stream inspect request/results, no input or new capture.
Apply only to the isolated pinned upstream. Optional capability/field; legacy
inspect remains the original no-op/crop. Direct first verbs stay unchanged.
"""
from pathlib import Path
def one(s,a,b):
    if s.count(a)!=1:raise ValueError("native inspect anchor "+a[:100])
    return s.replace(a,b,1)
def protocol(s):
    s=one(s,'''#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub struct WireCommand {''','''/// Trusted original direct Brain's nonacting ROI request. Parsed native
/// pixels, exact owner generation/task and actual source frame mapping.
#[derive(Serialize,Deserialize,Debug,Clone,PartialEq)]
#[serde(deny_unknown_fields)]
pub struct NativeDetailRequest{
    pub v:u8,pub owner_generation:u64,pub native_task_id:u64,pub execution_revision:u64,
    pub from_seq:u32,pub capture_epoch:u64,pub layout_revision:u64,pub target_signature:String,
    pub clock_ref:String,pub source_size:[u32;2],pub frame_size:[u32;2],
    pub region:[f64;4],pub rect:[u32;4],
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub struct WireCommand {''')
    return one(s,'''    pub activate: Option<bool>,
}

#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub struct Commands {''','''    pub activate: Option<bool>,
    #[serde(default,skip_serializing_if="Option::is_none")]
    pub kouwen_detail:Option<NativeDetailRequest>,
}

#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub struct Commands {''')
def backend(s):
    return one(s,"pub trait Capture {","pub trait Capture {\n    fn owner_raw_detail_supported(&self)->bool{false}")
def x11(s):
    return one(s,'''    fn owner_geometry_supported(&self)->bool{''','''    fn owner_raw_detail_supported(&self)->bool{
        self.owner_encoding.is_some()&&self.target.is_none()&&self.owner_topology.is_some()
            &&self.owner_display_choices.is_some()
    }
    fn owner_geometry_supported(&self)->bool{''')
def core(s):
    s=one(s,"pub struct NativeDetailObservation{",'''struct PendingWireDetail{
    id:String,request:crate::protocol::NativeDetailRequest,deadline:Instant,
}
pub struct NativeDetailObservation{''')
    s=one(s,"    native_detail_request:Option<(crate::backend::CaptureDetailRequest,CaptureScope,bool)>,",
        "    native_detail_request:Option<(crate::backend::CaptureDetailRequest,CaptureScope,bool)>,\n    native_wire_detail:Option<PendingWireDetail>,\n    native_detail_generation:Option<u64>,\n    native_detail_main_geometry_seq:Option<u32>,")
    s=one(s,"            native_detail:None,", "            native_detail:None,native_wire_detail:None,native_detail_generation:None,native_detail_main_geometry_seq:None,")
    s=one(s,'''        if self.handoff_wire_supported() {capabilities.push(crate::handoff_wire::KIND.into());}''',
'''        self.native_detail_generation=None;
        if self.detail_capable(){capabilities.push("kouwen.native-detail.v1".into());}
        if self.handoff_wire_supported() {capabilities.push(crate::handoff_wire::KIND.into());}''')
    s=one(s,'''            self.owner_verified = true;
            return Ok(c);''','''            self.owner_verified = true;
            if self.detail_capable(){
                self.native_detail_generation=c.kouwen_direct_receiver.as_ref().filter(|r|r.valid()).map(|r|r.owner_generation);
            }
            return Ok(c);''')
    s=one(s,'''    fn retire_native_detail(&mut self){
        self.native_detail_request=None;self.native_detail=None;self.b.capture.retire_detail();
    }''','''    fn retire_native_detail(&mut self){
        self.native_wire_detail=None;self.native_detail_request=None;self.native_detail=None;self.b.capture.retire_detail();
    }
    fn detail_capable(&self)->bool{
        self.cfg.platform.as_deref()==Some("linux")&&self.cfg.mode==Mode::Drive
            &&self.native_display_signature.is_some()&&self.native_command_clock_ref.is_some()
            &&self.b.capture.owner_raw_detail_supported()
    }
    fn detail_current(&self,r:&crate::protocol::NativeDetailRequest)->bool{
        self.owner_verified&&!self.stopped&&!self.input_blocked()&&!self.release_is_unknown()
            &&self.handoff_pause.is_none()&&self.cfg.drive_consent&&self.detail_capable()
            &&r.v==1&&r.owner_generation>0&&self.native_detail_generation==Some(r.owner_generation)
            &&r.native_task_id>0&&r.execution_revision>0
            &&self.handoff_active_tasks.as_slice()==[r.native_task_id]
            &&self.handoff_last_active==Some(r.native_task_id)
            &&self.native_display_signature.as_ref()==Some(&r.target_signature)
            &&self.native_command_clock_ref.as_ref()==Some(&r.clock_ref)
            &&self.native_detail_main_geometry_seq.is_some()
            &&self.native_detail_main_geometry_seq==self.native_frame_seq()
            &&self.capture_epoch==r.capture_epoch&&self.geometry_revision==r.layout_revision
            &&self.geometry_key.as_ref().is_some_and(|g|g.source_kind=="x11_sync"&&g.source_size==r.source_size
                &&g.frame_size==r.frame_size&&g.region==r.region&&g.scope==self.cfg.scope
                &&g.hide==self.cfg.hide_password_managers&&g.target_signature.as_ref()==Some(&r.target_signature)
                &&g.clock_ref.as_ref()==Some(&r.clock_ref))
            &&self.guard.tripped().is_none()
    }
    fn wire_detail_result(&mut self,c:&WireCommand,r:&crate::protocol::NativeDetailRequest)->Option<CommandResult>{
        let refused=|at|CommandResult{cmd_id:c.cmd_id.clone(),ok:false,at,error:Some("native_detail_unavailable".into()),observed:None};
        let [x,y,w,h]=r.rect;
        if c.mode!=Some(Mode::Drive)||c.seq!=Some(r.from_seq)||c.frame_seq!=Some(r.from_seq)
            ||c.line!=format!("inspect {x} {y} {w} {h}")||!self.detail_current(r)
            ||self.local_stop.as_ref().is_some_and(|f|f()){
            self.retire_native_detail();return Some(refused(self.now()))
        }
        if let Some(p)=self.native_wire_detail.as_ref(){
            if p.id!=c.cmd_id||p.request!=*r||Instant::now()>=p.deadline{
                self.retire_native_detail();return Some(refused(self.now()))
            }
            let Some(seq)=self.native_frame_seq()else{self.retire_native_detail();return Some(refused(self.now()))};
            if seq==r.from_seq{return None}
            if r.from_seq.checked_add(1)!=Some(seq){self.retire_native_detail();return Some(refused(self.now()))}
            let detail=self.take_native_detail(seq);
            self.native_wire_detail=None;
            let Some(d)=detail else{return Some(refused(self.now()))};
            if !self.detail_current(r)||self.selected_display_witness_current().as_ref()!=Some(&r.target_signature)
                ||d.frame_seq!=seq||d.main_size!=r.frame_size||d.capture_region!=r.region
                ||d.detail.source_size!=r.source_size||d.detail.request.rect!=r.rect
                ||!d.detail.valid_for(d.detail.request){
                self.retire_native_detail();return Some(refused(self.now()))
            }
            // Same native JPEG and raw crop from the one original next frame.
            // Local authenticated WS only; UI result never carries observed JPEG.
            let observed=json!({"via":"native-detail","v":1,"request":r,"main_seq":seq,
                "source_size":d.detail.source_size,"raw_rect":d.detail.raw_rect,
                "size":d.detail.size,"jpeg":detail_base64(&d.detail.jpeg)});
            return Some(CommandResult{cmd_id:c.cmd_id.clone(),ok:true,at:self.now(),error:None,observed:Some(observed)})
        }
        // Arm the exact current X11 scope. No new grab here; the existing
        // capture loop will use the pending request on the next scheduled frame.
        if self.native_frame_seq()!=Some(r.from_seq)||self.selected_display_witness_current().as_ref()!=Some(&r.target_signature)
            ||self.request_native_detail(r.from_seq,r.rect).is_err(){
            self.retire_native_detail();return Some(refused(self.now()))
        }
        if !self.detail_current(r)||!self.queue.front().is_some_and(|q|q.cmd_id==c.cmd_id){
            self.retire_native_detail();return Some(refused(self.now()))
        }
        self.native_wire_detail=Some(PendingWireDetail{id:c.cmd_id.clone(),request:r.clone(),
            deadline:Instant::now()+Duration::from_millis(1000)});
        None
    }''')
    s=one(s,'''        self.native_detail=None;
        let result=self.capture_once_inner();''','''        self.native_detail=None;self.native_detail_main_geometry_seq=None;
        let result=self.capture_once_inner();''')
    s=one(s,'''                data["kouwen_geometry"]=side;
                self.send(ev::FRAME_META,&data)?;''','''                data["kouwen_geometry"]=side;
                self.send(ev::FRAME_META,&data)?;
                // Only the just-sent, authenticated strict X11 sidecar can
                // attest the main frame associated with this native ROI.
                if g.source_kind=="x11_sync"&&self.native_display_signature.is_some()
                    &&matches!(&self.cfg.scope,CaptureScope::FullScreen{..}){
                    self.native_detail_main_geometry_seq=Some(seq);
                }''')
    # The native capture wrapper runs this after the original Main FrameMeta
    # and actual ROI are already complete. It only resolves the pending
    # detail, never drains or acts subsequent command queue items.
    s=one(s,'''        if !matches!(&result,Ok(true)){self.portal_probe.retire();}
        result
    }
    /// Local diagnostic snapshot only.''','''        if !matches!(&result,Ok(true)){self.portal_probe.retire();}
        if let Ok(sent)=&result{
            self.finish_wire_detail_after_capture(*sent)?;
        }
        result
    }
    fn finish_wire_detail_after_capture(&mut self,sent:bool)->Result<(),String>{
        if self.native_wire_detail.is_none(){return Ok(())}
        let Some(c)=self.queue.front().cloned()else{self.retire_native_detail();return Ok(())};
        let Some(r)=c.kouwen_detail.as_ref()else{self.retire_native_detail();return Ok(())};
        let completed=if sent{self.wire_detail_result(&c,r)}else{
            self.retire_native_detail();
            Some(CommandResult{cmd_id:c.cmd_id.clone(),ok:false,at:self.now(),
                error:Some("native_detail_unavailable".into()),observed:None})
        };
        if let Some(result)=completed{
            if self.queue.front().is_some_and(|q|q.cmd_id==c.cmd_id){
                self.finished.push(result);self.queue.pop_front();self.send_results()?;
            }
        }
        Ok(())
    }
    /// Local diagnostic snapshot only.''')
    s=one(s,'''            if let Ok(Line::Wait { ms }) = lines::parse(&c.line)''',
'''            if let Some(r)=c.kouwen_detail.as_ref(){
                let Some(result)=self.wire_detail_result(&c,r)else{break};
                // A local Stop/interrupt may have consumed the original
                // queue while request/take polled real OS user input.
                if !self.queue.front().is_some_and(|q|q.cmd_id==c.cmd_id){break}
                self.finished.push(result);self.queue.pop_front();
                break; // flush this detail; never act a later queue item in this iteration
            }
            if let Ok(Line::Wait { ms }) = lines::parse(&c.line)''')
    s=one(s,"        self.results.extend(results.iter().cloned());",
'''        self.results.extend(results.iter().cloned().map(|mut r|{
            if r.observed.as_ref().and_then(|v|v.get("via")).and_then(Value::as_str)==Some("native-detail"){
                r.observed=None; // original private parent projection does not need JPEG bytes
            }
            r
        }));''')
    # Small RFC 4648 encoder, no new dependency or arbitrary media carrier.
    s+='''\nfn detail_base64(bytes:&[u8])->String{
    const A:&[u8;64]=b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out=String::with_capacity(bytes.len().div_ceil(3)*4);
    for c in bytes.chunks(3){
        let x=c[0];let y=c.get(1).copied().unwrap_or(0);let z=c.get(2).copied().unwrap_or(0);
        out.push(A[(x>>2)as usize]as char);
        out.push(A[(((x&3)<<4)|(y>>4))as usize]as char);
        out.push(if c.len()>1{A[(((y&15)<<2)|(z>>6))as usize]as char}else{'='});
        out.push(if c.len()>2{A[(z&63)as usize]as char}else{'='});
    }
    out
}
#[cfg(test)]mod detail_base64_tests{
 use super::*;
 #[test]fn rfc4648_padding_and_bytes(){
   assert_eq!(detail_base64(b""),"");assert_eq!(detail_base64(b"f"),"Zg==");
   assert_eq!(detail_base64(b"fo"),"Zm8=");assert_eq!(detail_base64(b"foo"),"Zm9v");
   assert_eq!(detail_base64(&[255,216,255]),"/9j/");
 }
}
'''
    return s
def schema(s):
    import json
    d=json.loads(s);props=d["$defs"]["WireCommand"]["properties"]
    fields=("v","owner_generation","native_task_id","execution_revision","from_seq","capture_epoch","layout_revision","target_signature","clock_ref","source_size","frame_size","region","rect")
    a={k:{"type":"integer","minimum":1} for k in fields[:9]}
    a["v"]={"const":1};a["target_signature"]={"type":"string"};a["clock_ref"]={"type":"string"}
    for k,n,typ in (("source_size",2,"integer"),("frame_size",2,"integer"),("region",4,"number"),("rect",4,"integer")):
        a[k]={"type":"array","minItems":n,"maxItems":n,"items":{"type":typ}}
    props["kouwen_detail"]={"type":"object","additionalProperties":False,"required":list(fields),"properties":a}
    return json.dumps(d,ensure_ascii=False,indent=2)+"\n"
def prepare_native_inspect(stage):
    stage=Path(stage)
    for name,fun in (("clients/protocol/src/lib.rs",protocol),("clients/core/src/backend.rs",backend),
                     ("clients/core/src/session.rs",core),("clients/linux/src/x11.rs",x11),
                     ("protocol/freefall-protocol.v1.json",schema)):
        p=stage/name;p.write_text(fun(p.read_text()))
    test=stage/"clients/core/tests/kouwen_native_inspect.rs"
    if test.exists():raise ValueError("native inspect fixture already exists")
    test.write_text((Path(__file__).resolve().parent/"test_native_inspect.rs").read_text())
