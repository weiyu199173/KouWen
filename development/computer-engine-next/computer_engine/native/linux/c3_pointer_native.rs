//! Checked bounded pointer gestures for the exact reviewed C3 goal profile.
//! Uses original planned events, actual X11 query/checked XTest and original
//! Held/release tracking; this is a local input backend helper, not a planner.
use freefall_client_core::{backend::{OwnerC3PointerKind as Kind,OwnerC3PointerReceipt as Receipt},
    lines::Button,plan::{Held,PlannedEvent as Event}};
use crate::{input,keysyms};
type Point=(i16,i16);

#[derive(Debug,PartialEq)]
enum Gesture {
    Move(Point),
    Click(Point,Button,u8),
    Drag(Point,Point),
    Scroll(Point,Vec<Event>),
}
fn point(x:f64,y:f64)->Option<Point>{
    (x.is_finite()&&y.is_finite()&&x.floor()>=i16::MIN as f64&&x.floor()<=i16::MAX as f64
      &&y.floor()>=i16::MIN as f64&&y.floor()<=i16::MAX as f64)
     .then_some((x.floor() as i16,y.floor() as i16))
}
fn classify(events:&[Event])->Option<Gesture>{
    use Event::*;
    match events{
        [MouseMove{x,y}]=>Some(Gesture::Move(point(*x,*y)?)),
        [MouseMove{x,y},MouseDown{button:a},MouseUp{button:b}] if a==b =>
            Some(Gesture::Click(point(*x,*y)?,*a,1)),
        [MouseMove{x,y},MouseDown{button:a},MouseUp{button:b},MouseDown{button:c},MouseUp{button:d}]
            if [a,b,c,d].into_iter().all(|v|*v==Button::Left) =>
            Some(Gesture::Click(point(*x,*y)?,Button::Left,2)),
        [MouseMove{x,y},MouseDown{button:a},MouseMove{x:u,y:v},MouseUp{button:b}]
            if *a==Button::Left&&*b==Button::Left => {
            let first=point(*x,*y)?;let last=point(*u,*v)?;
            (first!=last).then_some(Gesture::Drag(first,last))
        },
        [MouseMove{x,y},Scroll{dx,dy}]=>{
            // Original plan transforms each 120 frame pixels into three
            // signed native lines; preserve its actual vertical-then-
            // horizontal ordering and original exact wheel conversion.
            let total=dx.unsigned_abs().saturating_add(dy.unsigned_abs());
            if dx%3!=0||dy%3!=0||total==0||total>12{return None}
            let mut steps=vec![];
            for (button,count) in keysyms::scroll_buttons(*dx,*dy){
                let event=match button{
                    4=>Scroll{dx:0,dy:3},5=>Scroll{dx:0,dy:-3},
                    6=>Scroll{dx:3,dy:0},7=>Scroll{dx:-3,dy:0},_=>return None,
                };
                if count==0||steps.len()+count as usize>4{return None}
                steps.extend(std::iter::repeat_n(event,count as usize));
            }
            (steps.len() as u64==total/3).then_some(Gesture::Scroll(point(*x,*y)?,steps))
        },
        _=>None,
    }
}

/// The ORIGINAL native input connection is the production implementation.
/// The opaque root-child witness is local only; never reported to the model.
pub(crate) trait Probe{
    fn idle(&mut self)->bool; // actual physical no keys/buttons
    fn hit(&mut self,p:Point)->Result<u32,String>; // exact actual point/current root child, known own rejected
    fn button_at(&mut self,p:Point,b:Button)->bool; // exactly intended held button, no user keys
    fn send_checked(&mut self,e:&Event)->Result<(),String>;
    fn sync(&mut self)->Result<(),String>;
}
fn post(p:&mut impl Probe,h:&mut Held,unknown:&mut bool,e:&[Event])->Result<(),String>{
    input::drive_post_tracked(h,e,unknown,|e|p.send_checked(e)).map(|_|())
}
fn finish(p:&mut impl Probe,h:&mut Held,unknown:&mut bool)->Result<(),String>{
    if let Err(e)=p.sync(){*unknown=true;return Err(e)}
    if *unknown||!h.is_empty(){return Err("C3 native release not established".into())} Ok(())
}
fn unchanged_target(p:&mut impl Probe,point:Point,original:u32)->Result<(),String>{
    if p.hit(point)?!=original{return Err("C3 actual pointer target changed; no later press posted".into())}
    if !p.idle(){return Err("C3 physical input held; no later press posted".into())}
    Ok(())
}
fn receipt(kind:Kind,motion_count:u8,button_pairs:u8,wheel_pairs:u8)->Receipt{
    Receipt{v:1,kind,motion_count,button_pairs,wheel_pairs,pointer_reached:true,release_known:true}
}

/// One exact original semantic gesture. All sub-events are the existing
/// native plan (or exact original wheel subdivision), never a new action
/// proposal. Any failed checked event with uncertain release uses the
/// existing sticky-unknown tracker; a target miss before button down does
/// not fake a click or wheel post. Release/rollback always runs if held.
pub(crate) fn execute(p:&mut impl Probe,events:&[Event],h:&mut Held,unknown:&mut bool)->Result<Receipt,String>{
    let gesture=classify(events).ok_or("C3 pointer gesture outside reviewed scope")?;
    if *unknown||!h.is_empty()||!p.idle(){return Err("C3 physical input held; pointer action not posted".into())}
    let result=(||{
        let start=match &gesture{Gesture::Move(a)|Gesture::Click(a,..)|Gesture::Drag(a,_)|Gesture::Scroll(a,_)=>*a};
        post(p,h,unknown,&events[..1])?;
        let original=p.hit(start)?;
        let proof=match gesture {
            Gesture::Move(_)=>receipt(Kind::Move,1,0,0),
            Gesture::Click(_,button,n)=>{
                for i in 0..usize::from(n){
                    unchanged_target(p,start,original)?;
                    let pos=1+i*2;
                    // The original native tracker records the successful
                    // checked down before any further query. If a user
                    // moves/changes held input during the pair, rollback and
                    // release instead of clicking a different surface.
                    post(p,h,unknown,&events[pos..pos+1])?;
                    if !p.button_at(start,button){
                        return Err("C3 actual click target or held button changed".into())
                    }
                    post(p,h,unknown,&events[pos+1..pos+2])?;
                }
                receipt(if n==1{Kind::Click}else{Kind::Double},1,n,0)
            },
            Gesture::Drag(_,last)=>{
                unchanged_target(p,start,original)?;
                post(p,h,unknown,&events[1..2])?;
                if !p.button_at(start,Button::Left){return Err("C3 drag source or held button changed".into())}
                post(p,h,unknown,&events[2..3])?;
                // Cross-app drop at a visibly chosen destination is allowed;
                // endpoint must be reached, current and not known own UI.
                p.hit(last)?;
                if !p.button_at(last,Button::Left){return Err("C3 drag destination or held button changed".into())}
                post(p,h,unknown,&events[3..4])?;
                receipt(Kind::Drag,2,1,0)
            },
            Gesture::Scroll(_,steps)=>{
                // Same original scroll conversion, subdivided into at most
                // four checked physical pairs, no model retry or new target.
                // If the actual target changes, later pairs are not posted.
                for e in &steps {
                    unchanged_target(p,start,original)?;
                    post(p,h,unknown,std::slice::from_ref(e))?;
                }
                receipt(Kind::Scroll,1,0,steps.len() as u8)
            },
        };
        finish(p,h,unknown)?;Ok(proof)
    })();
    if result.is_err()&&!h.is_empty(){
        let released=input::release_with(h,Held::let_go_events,|e|p.send_checked(e));
        let synced=p.sync();
        if released.is_err()||synced.is_err(){*unknown=true}
    }
    result
}

#[cfg(test)]
mod tests{
    use super::*;
    fn mv(x:f64,y:f64)->Event{Event::MouseMove{x,y}}
    fn down(b:Button)->Event{Event::MouseDown{button:b}}
    fn up(b:Button)->Event{Event::MouseUp{button:b}}
    #[derive(Default)]
    struct Fake{sent:Vec<Event>,pos:Option<Point>,button:Option<Button>,fail_at:Option<usize>,changed_hit_after:Option<usize>,miss_last:bool,unknown_release:bool}
    impl Probe for Fake{
        fn idle(&mut self)->bool{self.button.is_none()}
        fn hit(&mut self,p:Point)->Result<u32,String>{
            if self.pos!=Some(p)||(self.miss_last&&p==(200,210)){return Err("miss".into())}
            Ok(if self.changed_hit_after.is_some_and(|n|self.sent.len()>=n){2}else{1})
        }
        fn button_at(&mut self,p:Point,b:Button)->bool{self.pos==Some(p)&&self.button==Some(b)}
        fn send_checked(&mut self,e:&Event)->Result<(),String>{
            self.sent.push(e.clone());let n=self.sent.len();
            if self.fail_at==Some(n)||(self.unknown_release&&matches!(e,Event::MouseUp{..})){return Err("synthetic refused".into())}
            match e{Event::MouseMove{x,y}=>self.pos=point(*x,*y),Event::MouseDown{button}=>self.button=Some(*button),
                Event::MouseUp{..}=>self.button=None,_=>{}}
            Ok(())
        }
        fn sync(&mut self)->Result<(),String>{Ok(())}
    }
    #[test] fn exact_supported_actions_and_bounds(){
        let p=mv(10.,20.);let l=Button::Left;let r=Button::Right;let m=Button::Middle;
        assert_eq!(classify(&[p.clone()]),Some(Gesture::Move((10,20))));
        for b in [l,r,m]{assert_eq!(classify(&[p.clone(),down(b),up(b)]),Some(Gesture::Click((10,20),b,1)))}
        assert_eq!(classify(&[p.clone(),down(l),up(l),down(l),up(l)]),Some(Gesture::Click((10,20),l,2)));
        assert!(classify(&[p.clone(),down(r),up(r),down(r),up(r)]).is_none());
        assert!(classify(&[p.clone(),down(l),p.clone(),up(l)]).is_none());
        assert!(classify(&[mv(1.0e10,0.)]).is_none());
        assert!(classify(&[mv(f64::NAN,0.)]).is_none());
        assert!(classify(&[p.clone(),Event::Scroll{dx:3,dy:-9}]).is_some());
        for (dx,dy) in [(0,0),(3,12),(1,3),(0,i64::MIN)]{assert!(classify(&[p.clone(),Event::Scroll{dx,dy}]).is_none())}
    }
    #[test] fn one_original_double_and_xy_wheel_checked_pair_by_pair(){
        let mut h=Held::default();let mut uncertain=false;let p0=mv(10.,20.);let l=Button::Left;
        let events=[p0.clone(),down(l),up(l),down(l),up(l)];
        let mut p=Fake::default();
        let a=execute(&mut p,&events,&mut h,&mut uncertain).unwrap();
        assert_eq!(a.kind,Kind::Double);assert_eq!(a.button_pairs,2);assert_eq!(p.sent,events);assert!(h.is_empty());assert!(!uncertain);
        p.sent.clear();
        let a=execute(&mut p,&[p0.clone(),Event::Scroll{dx:3,dy:-9}],&mut h,&mut uncertain).unwrap();
        assert_eq!(a.wheel_pairs,4);
        assert_eq!(p.sent,vec![p0,Event::Scroll{dx:0,dy:-3},Event::Scroll{dx:0,dy:-3},Event::Scroll{dx:0,dy:-3},Event::Scroll{dx:3,dy:0}]);
    }
    #[test] fn partial_target_change_never_posts_later_pair(){
        let mut h=Held::default();let mut uncertain=false;
        let mut p=Fake{changed_hit_after:Some(2),..Default::default()};
        assert!(execute(&mut p,&[mv(10.,20.),Event::Scroll{dx:0,dy:12}],&mut h,&mut uncertain).is_err());
        assert_eq!(p.sent,vec![mv(10.,20.),Event::Scroll{dx:0,dy:3}]);assert!(h.is_empty());assert!(!uncertain);
    }
    #[test] fn drag_miss_rolls_back_and_always_releases_original_button(){
        let mut h=Held::default();let mut uncertain=false;let l=Button::Left;
        let events=[mv(10.,20.),down(l),mv(200.,210.),up(l)];
        let mut p=Fake{miss_last:true,..Default::default()};
        assert!(execute(&mut p,&events,&mut h,&mut uncertain).is_err());
        assert_eq!(p.sent,vec![mv(10.,20.),down(l),mv(200.,210.),mv(10.,20.),up(l)]);
        assert!(h.is_empty());assert!(p.button.is_none());assert!(!uncertain);
        let mut p=Fake{miss_last:true,unknown_release:true,..Default::default()};
        assert!(execute(&mut p,&events,&mut h,&mut uncertain).is_err());assert!(uncertain);
        assert!(execute(&mut p,&[mv(10.,20.)],&mut h,&mut uncertain).is_err());
    }
}
