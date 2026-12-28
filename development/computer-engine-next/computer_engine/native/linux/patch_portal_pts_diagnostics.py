"""Inspect same original PipeWire 0.9.2 header/provenance without granting C.

Pinned crate source checked against Cargo.lock. This opt-in is activated
only by the existing persistent owner profile. It does not start a second
stream, translate PTS into capture time or claim Wayland input readiness.
"""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("portal diagnostic anchor "+a[:120])
    return s.replace(a,b,1)

def backend(s):
    s=once(s,"pub struct CaptureGeometry{",'''// Diagnostic only: producer PTS is presentation time, not automatically
// a conservative physical capture boundary.
#[derive(Clone,Copy,Debug,PartialEq,Eq,serde::Serialize)]
pub struct PortalHeaderDiagnostic{
    pub pts_ns:i64,pub producer_seq:u64,pub flags:u32,pub offset:u32,pub dts_offset:i64,
}
#[derive(Clone,Copy,Debug,PartialEq,Eq,serde::Serialize)]
pub struct PortalProducerDiagnostic{
    pub node_id:u32,pub node_serial:Option<u64>,pub client_id:Option<u32>,
    pub secure_same_uid:bool,pub family:&'static str,pub time_namespace_match:Option<bool>,
}
#[derive(Clone,Copy,Debug,PartialEq,Eq,serde::Serialize)]
pub struct PortalBufferDiagnostic{
    pub header:Option<PortalHeaderDiagnostic>,pub memory_kind:&'static str,
    pub format_has_modifier:bool,pub producer:Option<PortalProducerDiagnostic>,
}
pub struct CaptureGeometry{''')
    s=once(s,"    pub buffer_observed_ns:Option<u64>,pub buffer_seq:Option<u64>,pub width_cap:u32,",
        '''    pub buffer_observed_ns:Option<u64>,pub buffer_seq:Option<u64>,pub width_cap:u32,
    pub portal_diagnostic:Option<PortalBufferDiagnostic>,''')
    return once(s,'&&self.buffer_seq.is_none()&&self.buffer_observed_ns.is_none(),',
        '&&self.buffer_seq.is_none()&&self.buffer_observed_ns.is_none()&&self.portal_diagnostic.is_none(),')

def core(s):
    s=once(s,'                let side=json!({"v":1,"native_session":session,"seq":seq,"display":display,',
        '                let mut side=json!({"v":1,"native_session":session,"seq":seq,"display":display,')
    return once(s,'''                    "native_captured":captured});
                let mut data=serde_json::to_value''','''                    "native_captured":captured});
                if g.source_kind=="portal_cached" {
                    if let Some(d)=g.portal_diagnostic{side["portal_diagnostic"]=json!(d);}
                }
                let mut data=serde_json::to_value''')

def frames(s):
    s=once(s,"pub struct BufferObservation{pub seq:u64,pub observed_ns:Option<u64>}",
        '''pub struct BufferObservation{pub seq:u64,pub observed_ns:Option<u64>,
    pub portal_diagnostic:Option<freefall_client_core::backend::PortalBufferDiagnostic>}''')
    s=once(s,'''    pub fn put(&self, frame: RawFrame) {
        let observed_ns=crate::owner_clock::monotonic_ns();
        let drawn''','''    pub fn put(&self, frame: RawFrame) {
        self.put_observed(frame,crate::owner_clock::monotonic_ns(),None);
    }
    /// Same actual dequeued buffer and metadata, stored under one mutex.
    /// observed_ns is reader arrival, not capture time.
    pub fn put_observed(&self,frame:RawFrame,observed_ns:Option<u64>,
        portal_diagnostic:Option<freefall_client_core::backend::PortalBufferDiagnostic>){
        let drawn''')
    s=once(s,"BufferObservation{seq:s.buffer_seq,observed_ns}",
        "BufferObservation{seq:s.buffer_seq,observed_ns,portal_diagnostic}")
    return s+'''
#[cfg(test)]
mod portal_header_storage_tests{
    use super::*;
    use freefall_client_core::backend::{PortalBufferDiagnostic,PortalHeaderDiagnostic};
    #[test]
    fn same_cached_raw_has_same_portal_pts_not_fake_new_origin(){
       let slot=FrameSlot::new();
       let f=RawFrame{width:2,height:2,stride:8,format:PixelFormat::BGRX,data:vec![7;16]};
       let d=PortalBufferDiagnostic{header:Some(PortalHeaderDiagnostic{pts_ns:900,
           producer_seq:0,flags:0,offset:0,dts_offset:0}),memory_kind:"memfd",format_has_modifier:false,producer:None};
       slot.put_observed(f.clone(),Some(1000),Some(d));
       let (_,a)=slot.wait_frame_observed(Duration::ZERO).unwrap();
       let (_,b)=slot.wait_frame_observed(Duration::ZERO).unwrap();
       assert_eq!(a,b);assert_eq!(a.unwrap().portal_diagnostic,Some(d));
       slot.clear_frame();slot.put_observed(f,Some(1100),None);
       let (_,c)=slot.wait_frame_observed(Duration::ZERO).unwrap();
       assert_eq!(c.unwrap().portal_diagnostic,None);assert_eq!(c.unwrap().seq,2);
    }
}
'''

def pixels(s):
    return once(s,'''            buffer_observed_ns:buffer.as_ref().and_then(|b|b.observed_ns),
            buffer_seq:buffer.map(|b|b.seq),width_cap:self.profile.cap()});''',
        '''            buffer_observed_ns:buffer.as_ref().and_then(|b|b.observed_ns),
            buffer_seq:buffer.map(|b|b.seq),width_cap:self.profile.cap(),
            portal_diagnostic:buffer.and_then(|b|b.portal_diagnostic)});''')

def lib(s):
    s=once(s,'''                    target.is_some(),
                )?;
                let session = std::rc::Rc::new(session);''','''                    target.is_some(),
                    profile.is_some(),
                )?;
                let session = std::rc::Rc::new(session);''')
    s=once(s,'''        private: bool,
    ) -> Result<Box<dyn portal_dbus::FrameSource>, String> {
        Ok(Box::new(pw::PipeWireFrames::start(fd, stream, private)?))''',
        '''        private: bool,
        diagnostics:bool,
    ) -> Result<Box<dyn portal_dbus::FrameSource>, String> {
        Ok(Box::new(pw::PipeWireFrames::start_diagnostics(fd, stream, private,diagnostics)?))''')
    return once(s,'''        _private: bool,
    ) -> Result<Box<dyn portal_dbus::FrameSource>, String> {
        Err("this build has no PipeWire support''','''        _private: bool,
        _diagnostics:bool,
    ) -> Result<Box<dyn portal_dbus::FrameSource>, String> {
        Err("this build has no PipeWire support''')

def pipewire(s):
    s=once(s,"use crate::portal_dbus::FrameSource;",
        '''use crate::portal_dbus::FrameSource;
use freefall_client_core::backend::{PortalBufferDiagnostic,PortalHeaderDiagnostic,PortalProducerDiagnostic};
use std::ptr::NonNull;

// pipewire-rs 0.9.2 Buffer has private fields and no find_meta (added
// later). Use its public raw dequeue/queue pair with the same RAII lifetime
// and repr(transparent) Data conversion as that exact crate's Buffer.
// Never transmute the library's private Buffer layout or dequeue twice.
struct DiagnosticBuffer<'a>{
    stream:&'a pw::stream::Stream,
    raw:NonNull<pw::sys::pw_buffer>,
}
impl<'a> DiagnosticBuffer<'a>{
    fn dequeue(stream:&'a pw::stream::Stream)->Option<Self>{
        // SAFETY: exactly one dequeue, returned to the same stream in Drop.
        let raw=NonNull::new(unsafe{stream.dequeue_raw_buffer()})?;
        Some(Self{stream,raw})
    }
    fn header(&self)->Option<PortalHeaderDiagnostic>{
        // SAFETY: the raw buffer and all SPA metadata remain owned by this
        // dequeued buffer until Drop. Validate null/count/type/size before
        // reading the one Header; no reference or pointer escapes.
        let spa=unsafe{self.raw.as_ref().buffer.as_ref()}?;
        if spa.metas.is_null()||spa.n_metas==0||spa.n_metas>64{return None}
        let metas=unsafe{std::slice::from_raw_parts(spa.metas,spa.n_metas as usize)};
        let mut result=None;
        for m in metas.iter().filter(|m|m.type_==spa::sys::SPA_META_Header){
            if result.is_some()||m.data.is_null()||(m.size as usize)<std::mem::size_of::<spa::sys::spa_meta_header>(){return None}
            let h=unsafe{std::ptr::read_unaligned(m.data.cast::<spa::sys::spa_meta_header>())};
            result=Some(PortalHeaderDiagnostic{pts_ns:h.pts,producer_seq:h.seq,flags:h.flags,offset:h.offset,dts_offset:h.dts_offset});
        }
        result
    }
    fn datas_mut(&mut self)->&mut [spa::buffer::Data]{
        // The same public Data repr(transparent) conversion employed by
        // pinned crate Buffer::datas_mut, limited to the same live dequeue.
        let Some(spa)=(unsafe{self.raw.as_ref().buffer.as_mut()})else{return &mut []};
        if spa.n_datas==0||spa.datas.is_null(){return &mut []}
        unsafe{std::slice::from_raw_parts_mut(spa.datas.cast::<spa::buffer::Data>(),spa.n_datas as usize)}
    }
}
impl Drop for DiagnosticBuffer<'_>{
    fn drop(&mut self){unsafe{self.stream.queue_raw_buffer(self.raw.as_ptr())}}
}
enum CaptureBuffer<'a>{Legacy(pw::buffer::Buffer<'a>),Diagnostic(DiagnosticBuffer<'a>)}
impl<'a> CaptureBuffer<'a>{
    fn dequeue(stream:&'a pw::stream::Stream,diagnostics:bool)->Option<Self>{
        if diagnostics{DiagnosticBuffer::dequeue(stream).map(Self::Diagnostic)}
        else{stream.dequeue_buffer().map(Self::Legacy)}
    }
    fn header(&self)->Option<PortalHeaderDiagnostic>{
        match self{Self::Legacy(_)=>None,Self::Diagnostic(b)=>b.header()}
    }
    fn datas_mut(&mut self)->&mut [spa::buffer::Data]{
        match self{Self::Legacy(b)=>b.datas_mut(),Self::Diagnostic(b)=>b.datas_mut()}
    }
}
fn store_buffer(slot:&FrameSlot,frame:RawFrame,at:Option<u64>,d:Option<PortalBufferDiagnostic>){
    if d.is_some(){slot.put_observed(frame,at,d)}else{slot.put(frame)}
}
fn header_pod()->Option<Vec<u8>>{
    let obj=spa::pod::Object{
        type_:spa::utils::SpaTypes::ObjectParamMeta.as_raw(),
        id:spa::param::ParamType::Meta.as_raw(),
        properties:vec![
            spa::pod::Property{key:spa::sys::SPA_PARAM_META_type,flags:spa::pod::PropertyFlags::empty(),
                value:spa::pod::Value::Id(spa::utils::Id(spa::sys::SPA_META_Header))},
            spa::pod::Property{key:spa::sys::SPA_PARAM_META_size,flags:spa::pod::PropertyFlags::empty(),
                value:spa::pod::Value::Int(std::mem::size_of::<spa::sys::spa_meta_header>() as i32)},
        ]};
    spa::pod::serialize::PodSerializer::serialize(std::io::Cursor::new(Vec::new()),&spa::pod::Value::Object(obj))
        .ok().map(|(c,_)|c.into_inner())
}''')
    s=once(s,"fn negotiate_buffers(stream: &pw::stream::Stream, dmabuf: bool) {",
        "fn negotiate_buffers(stream: &pw::stream::Stream, dmabuf: bool, diagnostics:bool) {")
    s=once(s,'''        if let Some(pod) = Pod::from_bytes(&bytes) {
            let _ = stream.update_params(&mut [pod]);
        }''','''        if let Some(pod) = Pod::from_bytes(&bytes) {
            // Header is optional. A compositor which cannot supply it keeps
            // the original readable-buffer negotiation/capture behavior.
            if diagnostics {
                if let Some(h)=header_pod(){
                    if let Some(meta)=Pod::from_bytes(&h){
                        if stream.update_params(&mut [pod,meta]).is_ok(){return}
                    }
                }
            }
            let _ = stream.update_params(&mut [pod]);
        }''')
    s=once(s,'''    pub fn start(fd: zbus::zvariant::OwnedFd, portal_stream: &Stream, private: bool) -> Result<PipeWireFrames, String> {
        let portal_stream = portal_stream.clone();''',
        '''    pub fn start(fd: zbus::zvariant::OwnedFd, portal_stream: &Stream, private: bool) -> Result<PipeWireFrames, String> {
        Self::start_diagnostics(fd,portal_stream,private,false)
    }
    pub fn start_diagnostics(fd:zbus::zvariant::OwnedFd,portal_stream:&Stream,private:bool,diagnostics:bool)->Result<PipeWireFrames,String>{
        let portal_stream = portal_stream.clone();''')
    s=once(s,'''                let link = match remote_nodes(&mainloop, &core) {
                    Ok(Some(remote)) => link_target(&portal_stream, &remote),
                    Ok(None) => return,
                    Err(e) => Err(format!("pipewire: {e}")),
                };
                let link = match link {
                    Ok(l) => l,
                    Err(e) => {
                        let _ = ready_tx.send(Err(e));
                        return;
                    }
                };''','''                let remote=match remote_nodes(&mainloop,&core,diagnostics){
                    Ok(Some(remote))=>remote,
                    Ok(None)=>return,
                    Err(e)=>{let _=ready_tx.send(Err(format!("pipewire: {e}")));return;}
                };
                let link=match link_target(&portal_stream,&remote.nodes){
                    Ok(l)=>l,Err(e)=>{let _=ready_tx.send(Err(e));return;}
                };
                // Same original portal target link and existing registry
                // roundtrip. Do not inspect unrelated process metadata.
                let producer=if diagnostics{remote.producer(link)}else{None};''')
    s=once(s,"                        negotiate_buffers(stream, n.modifier.is_some());",
        "                        negotiate_buffers(stream, n.modifier.is_some(),diagnostics);")
    s=once(s,'''                        let Some(mut buffer) = stream.dequeue_buffer() else {
                            return;
                        };''','''                        let Some(mut buffer)=CaptureBuffer::dequeue(stream,diagnostics)else{return;};
                        let observed_ns=if diagnostics{crate::owner_clock::monotonic_ns()}else{None};
                        let header=buffer.header();''')
    s=once(s,'''                        let (offset, size, stride, corrupted) = {''','''                        let diag=diagnostics.then(||PortalBufferDiagnostic{header,
                            memory_kind:match d.type_(){spa::buffer::DataType::MemFd=>"memfd",
                                spa::buffer::DataType::MemPtr=>"memptr",spa::buffer::DataType::DmaBuf=>"dmabuf",_=>"other"},
                            format_has_modifier:n.modifier.is_some(),producer});
                        let (offset, size, stride, corrupted) = {''')
    s=once(s,"                                Ok(frame) => proc_slot.put(frame),",
        "                                Ok(frame) => store_buffer(&proc_slot,frame,observed_ns,diag),")
    s=once(s,'''                            Ok(data) => proc_slot.put(RawFrame {
                                width: w,
                                height: h,
                                stride,
                                format,
                                data,
                            }),''','''                            Ok(data) => store_buffer(&proc_slot,RawFrame {
                                width: w,
                                height: h,
                                stride,
                                format,
                                data,
                            },observed_ns,diag),''')
    s=once(s,'''/// The nodes the portal's PipeWire remote lists, after one core roundtrip.
''','''// Even the protocol-added secure client pid/uid and actual /proc exe/clock
// comparison are only diagnostics here. The selected portal link still does
// not prove the compositor build or whether its PTS is capture vs prediction.
#[derive(Default)]
struct RemoteCatalog{
    nodes:Vec<RemoteNode>,
    node_clients:Vec<(RemoteNode,Option<u32>)>,
    clients:Vec<(u32,Option<u32>,Option<u32>)>,
}
impl RemoteCatalog{
    fn producer(&self,link:Link)->Option<PortalProducerDiagnostic>{
        let mut matches=self.node_clients.iter().filter(|(n,_)|match link{
            Link::Serial(s)=>n.serial==Some(s),Link::Node(id)=>n.id==id,
        });
        let (node,client)=*matches.next()?;
        if matches.next().is_some(){return None}
        let mut d=PortalProducerDiagnostic{node_id:node.id,node_serial:node.serial,client_id:client,
            secure_same_uid:false,family:"unknown",time_namespace_match:None};
        if let Some(cid)=client{
            let mut rows=self.clients.iter().filter(|(id,_,_)|*id==cid);
            if let Some((_,Some(pid),Some(uid)))=rows.next().copied(){
                if rows.next().is_none()&&pid>0&&uid==unsafe{libc::geteuid()}{
                    d.secure_same_uid=true;
                    let proc=std::path::PathBuf::from(format!("/proc/{pid}"));
                    d.family=match std::fs::read_link(proc.join("exe")).ok().as_deref().and_then(|p|p.file_name()).and_then(|p|p.to_str()){
                        Some("gnome-shell")=>"gnome-shell",Some("kwin_wayland")=>"kwin-wayland",
                        Some(_)=>"other",None=>"unknown",
                    };
                    d.time_namespace_match=std::fs::read_link(proc.join("ns/time")).ok().zip(
                        std::fs::read_link("/proc/self/ns/time").ok()).map(|(a,b)|a==b);
                }
            }
        }
        Some(d)
    }
}
/// The nodes the portal's PipeWire remote lists, after one core roundtrip.
''')
    s=once(s,'''    core: &pw::core::CoreRc,
) -> Result<Option<Vec<RemoteNode>>, pw::Error> {
    let registry = core.get_registry_rc()?;
    let nodes = Rc::new(RefCell::new(Vec::new()));''',
        '''    core: &pw::core::CoreRc,
    diagnostics:bool,
) -> Result<Option<RemoteCatalog>, pw::Error> {
    let registry = core.get_registry_rc()?;
    let nodes = Rc::new(RefCell::new(RemoteCatalog::default()));''')
    s=once(s,'''                let serial = g.props.and_then(|p| p.get(OBJECT_SERIAL)).and_then(|s| s.parse().ok());
                seen.borrow_mut().push(RemoteNode { id: g.id, serial });
            }''','''                let serial=g.props.and_then(|p|p.get(OBJECT_SERIAL)).and_then(|s|s.parse().ok());
                let n=RemoteNode{id:g.id,serial};
                let mut catalog=seen.borrow_mut();
                catalog.nodes.push(n);
                if diagnostics{
                    let client=g.props.and_then(|p|p.get("client.id")).and_then(|s|s.parse().ok());
                    catalog.node_clients.push((n,client));
                }
            }else if diagnostics&&g.type_==pw::types::ObjectType::Client{
                // Only protocol security properties, never app-supplied
                // application.process.id/binary or desktop env as identity.
                let pid=g.props.and_then(|p|p.get("pipewire.sec.pid")).and_then(|s|s.parse().ok());
                let uid=g.props.and_then(|p|p.get("pipewire.sec.uid")).and_then(|s|s.parse().ok());
                seen.borrow_mut().clients.push((g.id,pid,uid));
            }''')
    return s+'''
#[cfg(test)]
mod portal_header_negotiation_tests{
    use super::*;
    #[test]
    fn original_header_param_is_optional_and_exact_type(){
        let bytes=header_pod().unwrap();
        let (_,v)=spa::pod::deserialize::PodDeserializer::deserialize_from::<spa::pod::Value>(&bytes).unwrap();
        let spa::pod::Value::Object(o)=v else{panic!("meta object")};
        assert_eq!(o.id,spa::param::ParamType::Meta.as_raw());
        assert_eq!(o.type_,spa::utils::SpaTypes::ObjectParamMeta.as_raw());
        assert_eq!(o.properties.len(),2);
        assert!(o.properties.iter().all(|p|p.flags.is_empty()));
        assert!(o.properties.iter().any(|p|p.key==spa::sys::SPA_PARAM_META_type
            &&p.value==spa::pod::Value::Id(spa::utils::Id(spa::sys::SPA_META_Header))));
    }
    #[test]
    fn only_exact_selected_link_can_have_diagnostic_no_untrusted_pid_fallback(){
        let n=RemoteNode{id:9,serial:Some(17)};
        let c=RemoteCatalog{nodes:vec![n],node_clients:vec![(n,Some(2))],clients:vec![(2,None,None)]};
        assert!(c.producer(Link::Node(10)).is_none());
        let p=c.producer(Link::Serial(17)).unwrap();
        assert_eq!(p.node_id,9);assert!(!p.secure_same_uid);assert_eq!(p.family,"unknown");
        assert_eq!(p.time_namespace_match,None);
    }
}
'''

def geometry_test(s):
    s=once(s,"buffer_seq:portal.then_some(7),width_cap:1280});",'''buffer_seq:portal.then_some(7),width_cap:1280,
      portal_diagnostic:portal.then_some(freefall_client_core::backend::PortalBufferDiagnostic{
        header:Some(freefall_client_core::backend::PortalHeaderDiagnostic{pts_ns:70,producer_seq:0,flags:0,offset:0,dts_offset:0}),
        memory_kind:"memfd",format_has_modifier:false,producer:None})});''')
    return once(s,''' assert!(a["captured_mono_ns"].is_null());assert!(b["captured_mono_ns"].is_null());''',
        ''' assert_eq!(a["portal_diagnostic"],b["portal_diagnostic"]);
 assert_eq!(a["portal_diagnostic"]["header"]["pts_ns"],70);
 assert!(a["captured_mono_ns"].is_null());assert!(b["captured_mono_ns"].is_null());''')

def prepare_portal_pts_diagnostics(stage):
    stage=Path(stage).resolve()
    changes={"clients/core/src/backend.rs":backend,"clients/core/src/session.rs":core,
             "clients/linux/src/frames.rs":frames,"clients/linux/src/owner_pixels.rs":pixels,
             "clients/linux/src/lib.rs":lib,"clients/linux/src/pw.rs":pipewire,
             "clients/core/tests/kouwen_frame_geometry.rs":geometry_test}
    output={stage/p:fn((stage/p).read_text()) for p,fn in changes.items()}
    for p,s in output.items():p.write_text(s)
