"""Actual positively settled native C3 pointer failure, never success.

A failed checked XTest cookie/unknown release, missing backend or generic
error cannot establish this receipt. Only positively checked intended event
counts plus actual release/sync and physical input idle may be reported.
"""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("C3 failure anchor "+a[:105])
    return s.replace(a,b,1)

def backend(s):
    s=once(s,'''impl OwnerC3PointerReceipt{''','''/// Exact ACK-false original pointer evidence. Counts are checked intended
/// operations, not proof an application reacted. A rollback pair is never
/// counted as a completed intended button pair.
#[derive(Debug,Clone,Copy,PartialEq,Eq,serde::Serialize)]
pub struct OwnerC3PointerFailure{
    pub v:u8,pub kind:OwnerC3PointerKind,pub motion_count:u8,pub button_down_count:u8,
    pub button_pairs:u8,pub wheel_pairs:u8,pub rollback_released:bool,pub release_known:bool,pub settled:bool,
}
impl OwnerC3PointerFailure{
    pub fn matches_line(&self,line:&crate::lines::Line)->bool{
        use crate::lines::{Button,Line};use OwnerC3PointerKind as K;
        let (kind,motions,buttons,wheels)=match line{
            Line::Move{..}=>(K::Move,1,0,0),
            Line::Click{count:1,..}=>(K::Click,1,1,0),
            Line::Click{button:Button::Left,count:2,..}|Line::Double{..}=>(K::Double,1,2,0),
            Line::Drag{x1,y1,x2,y2} if (x1,y1)!=(x2,y2)=>(K::Drag,2,1,0),
            Line::Scroll{dx,dy,..} if c3_scroll_allowed(*dx,*dy)=>
                (K::Scroll,1,0,((dx.unsigned_abs()+dy.unsigned_abs())/120) as u8),
            _=>return false
        };
        self.v==1&&self.release_known&&self.settled&&self.kind==kind&&self.motion_count<=motions
            &&self.button_down_count<=buttons&&self.button_pairs<=self.button_down_count&&self.wheel_pairs<=wheels
            &&self.button_down_count-self.button_pairs==u8::from(self.rollback_released)
            &&(self.motion_count>0||(self.button_down_count==0&&self.wheel_pairs==0))
            &&(kind!=K::Drag||self.button_pairs==0||self.motion_count==2)
    }
}
impl OwnerC3PointerReceipt{''')
    return once(s,'''    fn take_owner_c3_pointer_receipt(&mut self)->Option<OwnerC3PointerReceipt>{None}''','''    fn take_owner_c3_pointer_receipt(&mut self)->Option<OwnerC3PointerReceipt>{None}
    fn owner_c3_pointer_failure_supported(&self)->bool{false}
    fn take_owner_c3_pointer_failure(&mut self)->Option<OwnerC3PointerFailure>{None}''')

def core(s):
    s=once(s,'''            capabilities.push("kouwen.c3.pointer.v1".into());
        }''','''            capabilities.push("kouwen.c3.pointer.v1".into());
            if self.b.input.owner_c3_pointer_failure_supported(){
                capabilities.push("kouwen.c3.pointer-failure.v1".into());
            }
        }''')
    s=once(s,'''    fn execute(&mut self, c: &WireCommand) -> CommandResult {
        let outcome = self.run(c);''','''    fn execute(&mut self, c: &WireCommand) -> CommandResult {
        // Never attribute a stale native failure to a later early refusal.
        if self.cfg.c3_goal{let _=self.b.input.take_owner_c3_pointer_failure();}
        let outcome=self.run(c);
        let failure=if self.cfg.c3_goal&&self.owner_verified&&self.c3_pointer_capable()
            &&self.b.input.owner_c3_pointer_failure_supported(){
            let f=self.b.input.take_owner_c3_pointer_failure();
            if outcome.is_err()&&!self.release_is_unknown()&&self.b.input.held().is_empty(){
                // The sidecar is only actual native checked original post
                // evidence, never manufactured from a generic Err message.
                lines::parse(&c.line).ok().and_then(|line|f.filter(|r|r.matches_line(&line)))
            }else{None}
        }else{None};''')
    return once(s,'''                error: Some(error),
                observed: None,
            },
        }
    }

    fn run(&mut self''','''                error: Some(error),
                observed: failure.map(|f|json!({"kouwen_c3_pointer_failure":f})),
            },
        }
    }

    fn run(&mut self''')

def x11(s):
    s=once(s,'''    c3_pointer_receipt:Option<freefall_client_core::backend::OwnerC3PointerReceipt>,''','''    c3_pointer_receipt:Option<freefall_client_core::backend::OwnerC3PointerReceipt>,
    c3_pointer_failure:Option<freefall_client_core::backend::OwnerC3PointerFailure>,''')
    s=once(s,'''c3_reviewed:false,c3_pointer_receipt:None,''','''c3_reviewed:false,c3_pointer_receipt:None,c3_pointer_failure:None,''')
    s=once(s,'''    fn owner_c3_pointer_supported(&self)->bool{self.c3_reviewed}''','''    fn owner_c3_pointer_supported(&self)->bool{self.c3_reviewed}
    fn owner_c3_pointer_failure_supported(&self)->bool{self.c3_reviewed}
    fn take_owner_c3_pointer_failure(&mut self)->Option<freefall_client_core::backend::OwnerC3PointerFailure>{
        self.c3_pointer_failure.take()
    }''')
    s=once(s,'''        self.c2_scroll_checked=false;self.c3_pointer_receipt=None;''','''        self.c2_scroll_checked=false;self.c3_pointer_receipt=None;self.c3_pointer_failure=None;''')
    return once(s,'''            let proof=crate::c3_pointer_native::execute(&mut probe,events,&mut self.held,&mut self.release_unknown)?;
            self.c3_pointer_receipt=Some(proof);return Ok("hid-events")''','''            match crate::c3_pointer_native::execute(&mut probe,events,&mut self.held,&mut self.release_unknown){
                Ok(proof)=>{self.c3_pointer_receipt=Some(proof);return Ok("hid-events")}
                Err(f)=>{self.c3_pointer_failure=f.proof;return Err(f.error)}
            }''')

def helper(s):
    s=once(s,'''OwnerC3PointerKind as Kind,OwnerC3PointerReceipt as Receipt''','''OwnerC3PointerKind as Kind,OwnerC3PointerReceipt as Receipt,OwnerC3PointerFailure as FailureEvidence''')
    s=once(s,'''/// One exact original semantic gesture.''','''#[derive(Debug)]
pub(crate) struct FailedAttempt{pub error:String,pub proof:Option<FailureEvidence>}
fn no_proof(error:&str)->FailedAttempt{FailedAttempt{error:error.into(),proof:None}}

/// One exact original semantic gesture.''')
    s=once(s,'''pub(crate) fn execute(p:&mut impl Probe,events:&[Event],h:&mut Held,unknown:&mut bool)->Result<Receipt,String>{
    let gesture=classify(events).ok_or("C3 pointer gesture outside reviewed scope")?;
    if *unknown||!h.is_empty()||!p.idle(){return Err("C3 physical input held; pointer action not posted".into())}
    let result=(||{''','''pub(crate) fn execute(p:&mut impl Probe,events:&[Event],h:&mut Held,unknown:&mut bool)->Result<Receipt,FailedAttempt>{
    let gesture=classify(events).ok_or_else(||no_proof("C3 pointer gesture outside reviewed scope"))?;
    if *unknown||!h.is_empty()||!p.idle(){return Err(no_proof("C3 physical input held; pointer action not posted"))}
    let kind=match &gesture{Gesture::Move(_)=>Kind::Move,Gesture::Click(..,1)=>Kind::Click,
        Gesture::Click(..)=>Kind::Double,Gesture::Drag(..)=>Kind::Drag,Gesture::Scroll(..)=>Kind::Scroll};
    let(mut motion_count,mut button_down_count,mut button_pairs,mut wheel_pairs)=(0u8,0u8,0u8,0u8);
    let result=(||{''')
    s=once(s,'''        post(p,h,unknown,&events[..1])?;
        let original=p.hit(start)?;''','''        post(p,h,unknown,&events[..1])?;motion_count+=1;
        let original=p.hit(start)?;''')
    s=once(s,'''                    post(p,h,unknown,&events[pos..pos+1])?;''','''                    post(p,h,unknown,&events[pos..pos+1])?;button_down_count+=1;''')
    s=once(s,'''                    post(p,h,unknown,&events[pos+1..pos+2])?;''','''                    post(p,h,unknown,&events[pos+1..pos+2])?;button_pairs+=1;''')
    s=once(s,'''                post(p,h,unknown,&events[1..2])?;''','''                post(p,h,unknown,&events[1..2])?;button_down_count+=1;''')
    s=once(s,'''                post(p,h,unknown,&events[2..3])?;''','''                post(p,h,unknown,&events[2..3])?;motion_count+=1;''')
    s=once(s,'''                post(p,h,unknown,&events[3..4])?;''','''                post(p,h,unknown,&events[3..4])?;button_pairs+=1;''')
    s=once(s,'''                    post(p,h,unknown,std::slice::from_ref(e))?;''','''                    post(p,h,unknown,std::slice::from_ref(e))?;wheel_pairs+=1;''')
    s=once(s,'''    if result.is_err()&&!h.is_empty(){
        let released=input::release_with(h,Held::let_go_events,|e|p.send_checked(e));
        let synced=p.sync();
        if released.is_err()||synced.is_err(){*unknown=true}
    }
    result''','''    let mut rollback_released=false;
    if result.is_err()&&!h.is_empty(){
        let released=input::release_with(h,Held::let_go_events,|e|p.send_checked(e));
        let synced=p.sync();
        if released.is_err()||synced.is_err(){*unknown=true}
        else{rollback_released=true;}
    }
    match result{
        Ok(proof)=>Ok(proof),
        Err(error)=>{
            // All successful checked original events are counted; no
            // failed cookie/uncertain release is converted into settled.
            if !*unknown&&p.sync().is_err(){*unknown=true;}
            let proof=(!*unknown&&h.is_empty()&&p.idle()).then_some(FailureEvidence{
                v:1,kind,motion_count,button_down_count,button_pairs,wheel_pairs,rollback_released,
                release_known:true,settled:true});
            Err(FailedAttempt{error,proof})
        }
    }''')
    s=once(s,'''        assert!(execute(&mut p,&[mv(10.,20.),Event::Scroll{dx:0,dy:12}],&mut h,&mut uncertain).is_err());
        assert_eq!(p.sent''','''        let f=execute(&mut p,&[mv(10.,20.),Event::Scroll{dx:0,dy:12}],&mut h,&mut uncertain).unwrap_err().proof.unwrap();
        assert_eq!((f.kind,f.motion_count,f.button_down_count,f.button_pairs,f.wheel_pairs,f.rollback_released),
            (Kind::Scroll,1,0,0,1,false));assert!(f.settled&&f.release_known);
        assert_eq!(p.sent''')
    s=once(s,'''        assert!(execute(&mut p,&events,&mut h,&mut uncertain).is_err());
        assert_eq!(p.sent,vec![mv(10.,20.),down(l),mv(200.,210.),mv(10.,20.),up(l)]);''','''        let f=execute(&mut p,&events,&mut h,&mut uncertain).unwrap_err().proof.unwrap();
        assert_eq!((f.kind,f.motion_count,f.button_down_count,f.button_pairs,f.wheel_pairs,f.rollback_released),
            (Kind::Drag,2,1,0,0,true));assert!(f.settled&&f.release_known);
        assert_eq!(p.sent,vec![mv(10.,20.),down(l),mv(200.,210.),mv(10.,20.),up(l)]);''')
    s=once(s,'''        assert!(execute(&mut p,&events,&mut h,&mut uncertain).is_err());assert!(uncertain);''','''        assert!(execute(&mut p,&events,&mut h,&mut uncertain).unwrap_err().proof.is_none());assert!(uncertain);''')
    return once(s,'''    #[test] fn drag_miss_rolls_back_and_always_releases_original_button(){''','''    #[test] fn checked_cookie_failure_user_chord_or_uncertainty_has_no_settled_receipt(){
        let mut h=Held::default();let mut uncertain=false;let l=Button::Left;
        let events=[mv(10.,20.),down(l),up(l)];
        let mut p=Fake{button:Some(l),..Default::default()};
        assert!(execute(&mut p,&events,&mut h,&mut uncertain).unwrap_err().proof.is_none());
        assert!(p.sent.is_empty());assert!(!uncertain);
        let mut p=Fake{fail_at:Some(2),..Default::default()};
        assert!(execute(&mut p,&events,&mut h,&mut uncertain).unwrap_err().proof.is_none());assert!(uncertain);
        let mut uncertain=false;let mut p=Fake{changed_hit_after:Some(1),..Default::default()};
        // Miss the first requested hit entirely after checked motion.
        p.miss_last=true;
        let f=execute(&mut p,&[mv(200.,210.),down(l),up(l)],&mut h,&mut uncertain).unwrap_err().proof.unwrap();
        assert_eq!((f.motion_count,f.button_down_count,f.button_pairs,f.wheel_pairs),(1,0,0,0));
        assert!(f.release_known&&f.settled&&!f.rollback_released);
    }
    #[test] fn drag_miss_rolls_back_and_always_releases_original_button(){''')

def prepare_c3_pointer_failure(stage:Path):
    for rel,fn in (("core/src/backend.rs",backend),("core/src/session.rs",core),
                   ("linux/src/x11.rs",x11),("linux/src/c3_pointer_native.rs",helper)):
        p=stage/"clients"/rel;p.write_text(fn(p.read_text()))
    (stage/"clients/core/tests/kouwen_c3_pointer_failure.rs").write_text(Path(__file__).with_name("test_c3_pointer_failure.rs").read_text())
