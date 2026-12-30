//! One reviewed bounded native UI navigation chord. Unlike text/submission
//! this is not an editable field proof. The original XTest connection owns
//! actual keycodes, positive scope/focus, each checked post and release.
use freefall_client_core::{backend::{c3_nav_keys_allowed,OwnerC3KeyNavReceipt as Receipt},plan::{Held,PlannedEvent as Event}};
pub(crate) trait Probe {
    fn code(&mut self,key:&str)->Option<u8>; // existing physical map only
    fn focus_current(&mut self)->bool;
    fn held_exact(&mut self,codes:&[u8])->bool;
    fn send_checked(&mut self,code:u8,press:bool)->Result<(),String>;
    fn sync(&mut self)->Result<(),String>;
}
fn classify(events:&[Event])->Option<Vec<String>>{
    let n=events.len()/2;if n==0||n>2||events.len()!=2*n{return None}
    let keys:Vec<String>=events[..n].iter().map(|e|match e{Event::KeyDown{key}=>Some(key.clone()),_=>None}).collect::<Option<_>>()?;
    if !(c3_nav_keys_allowed(&keys)||keys.as_slice()==["return"])||!events[n..].iter().zip(keys.iter().rev()).all(|(e,k)|
        matches!(e,Event::KeyUp{key} if key==k)){return None}
    Some(keys)
}
pub(crate) fn execute(p:&mut impl Probe,events:&[Event],h:&mut Held,unknown:&mut bool)->Result<Receipt,String>{
    execute_inner(p,events,h,unknown,true)
}
pub(crate) fn execute_scoped(p:&mut impl Probe,events:&[Event],h:&mut Held,unknown:&mut bool)->Result<Receipt,String>{
    execute_inner(p,events,h,unknown,false)
}
fn execute_inner(p:&mut impl Probe,events:&[Event],h:&mut Held,unknown:&mut bool,check_focus:bool)->Result<Receipt,String>{
    let keys=classify(events).ok_or("C3 navigation command outside reviewed profile")?;
    if *unknown||!h.is_empty()||check_focus&&!p.focus_current()||!p.held_exact(&[]){return Err("C3 navigation focus or input unavailable".into())}
    let mut codes=vec![];
    for key in &keys{
        let c=p.code(key).ok_or("C3 reviewed navigation keycode unavailable")?;
        if codes.contains(&c){return Err("C3 navigation keycode alias collision".into())} codes.push(c);
    }
    let mut down=Vec::<usize>::new();
    let mut failed=None;
    for (k,c) in codes.iter().enumerate(){
        let expected:Vec<u8>=down.iter().map(|i|codes[*i]).collect();
        if check_focus&&!p.focus_current()||!p.held_exact(&expected){
            failed=Some("C3 navigation focus or held input changed".into());break
        }
        match p.send_checked(*c,true){
            Ok(())=>{h.apply(&events[k]);down.push(k);},
            // A failed checked X request is not silently assumed released.
            // Mark sticky uncertainty even if preceding modifiers release.
            Err(e)=>{*unknown=true;failed=Some(e);break}
        }
    }
    // No focus gate on release: the chord itself may switch windows. Try
    // every positively held code in exact reverse order even after failure.
    for k in down.into_iter().rev(){
        match p.send_checked(codes[k],false){
            Ok(())=>h.apply(&events[2*keys.len()-1-k]),
            Err(e)=>{*unknown=true;if failed.is_none(){failed=Some(e)}},
        }
    }
    if let Err(e)=p.sync(){*unknown=true;if failed.is_none(){failed=Some(e)}}
    if let Some(e)=failed{return Err(e)}
    if *unknown||!h.is_empty()||!p.held_exact(&[]){return Err("C3 navigation release not established".into())}
    Ok(Receipt{v:1,key_pairs:keys.len() as u8,keys,release_known:true})
}
/// Checked original Unicode character pair, including any implicit Shift.
/// Release all attempted keys even when a checked cookie fails. Caller marks
/// uncertainty and does not replay an already partially typed character.
pub(crate) fn checked_character_pair(code:u8,shift:Option<u8>,mut send:impl FnMut(u8,bool)->Result<(),String>)->Result<(),String>{
    let mut failed=None;
    if let Some(s)=shift{if let Err(e)=send(s,true){failed=Some(e)}}
    if failed.is_none(){
        if let Err(e)=send(code,true){failed=Some(e)}
        if let Err(e)=send(code,false){if failed.is_none(){failed=Some(e)}}
    }
    if let Some(s)=shift{if let Err(e)=send(s,false){if failed.is_none(){failed=Some(e)}}}
    failed.map_or(Ok(()),Err)
}
/// The original XTest Unicode fallback borrows an unused native keycode.
/// Keep its actual mapping lifetime only around this single checked pair,
/// then ALWAYS restore the exact unused row even after a failed post.
pub(crate) fn with_temporary_keycode(mut set:impl FnMut(bool)->Result<(),String>,post:impl FnOnce()->Result<(),String>)->Result<(),String>{
    let opened=set(true);let result=opened.and_then(|_|post());
    let restored=set(false);result.and(restored)
}
#[cfg(test)]
mod tests {
    use super::*;
    use freefall_client_core::{lines::parse,plan::plan_unmapped};
    #[derive(Default)]struct Fake{posted:Vec<(u8,bool)>,held:Vec<u8>,changed_after:Option<usize>,fail_at:Option<usize>,external:bool,synced:bool}
    impl Probe for Fake{
        fn code(&mut self,key:&str)->Option<u8>{Some(match key{"option"=>64,"tab"=>23,"cmd"=>133,"control"=>37,"l"=>46,_=>10})}
        fn focus_current(&mut self)->bool{self.changed_after.is_none_or(|t|self.posted.len()<t)}
        fn held_exact(&mut self,c:&[u8])->bool{!self.external&&self.held==c}
        fn send_checked(&mut self,c:u8,p:bool)->Result<(),String>{
            self.posted.push((c,p));if self.fail_at==Some(self.posted.len()){return Err("refused".into())}
            if p{self.held.push(c)}else{self.held.retain(|k|*k!=c)} Ok(())
        }
        fn sync(&mut self)->Result<(),String>{self.synced=true;Ok(())}
    }
    fn events(s:&str)->Vec<Event>{plan_unmapped(&parse(s).unwrap()).unwrap()}
    #[test]fn only_exact_bounded_navigation_no_submit_or_text(){
        for s in ["press option+tab","press control+l","press cmd","press tab","press escape","press home","press shift+tab","press return"]{assert!(classify(&events(s)).is_some(),"{s}")}
        for s in ["press control+a","press cmd+r","press option+f4","press control+v","press delete","press space","hold cmd","type hello","press tab+tab","press tab+option"]{assert!(classify(&events(s)).is_none(),"{s}")}
    }
    #[test]fn scoped_keyboard_never_queries_focus(){
        let mut p=Fake{changed_after:Some(0),..Default::default()};let mut h=Held::default();let mut u=false;
        let r=execute_scoped(&mut p,&events("press return"),&mut h,&mut u).unwrap();assert_eq!(r.keys,vec!["return"]);
        assert_eq!(p.posted.len(),2);assert!(h.is_empty()&&!u);
    }
    #[test]fn own_modifier_not_user_held_and_released_even_after_focus_switch(){
        let mut p=Fake{changed_after:Some(2),..Default::default()};let mut h=Held::default();let mut u=false;
        let r=execute(&mut p,&events("press option+tab"),&mut h,&mut u).unwrap();
        assert_eq!(r.keys,vec!["option","tab"]);assert_eq!(r.key_pairs,2);assert_eq!(p.posted,vec![(64,true),(23,true),(23,false),(64,false)]);
        assert!(p.held.is_empty()&&h.is_empty()&&!u&&p.synced);
    }
    #[test]fn focus_change_before_second_key_releases_first_and_never_submits(){
        let mut p=Fake{changed_after:Some(1),..Default::default()};let mut h=Held::default();let mut u=false;
        assert!(execute(&mut p,&events("press option+tab"),&mut h,&mut u).is_err());
        assert_eq!(p.posted,vec![(64,true),(64,false)]);assert!(h.is_empty()&&p.held.is_empty()&&!u&&p.synced);
    }
    #[test]fn checked_failure_releases_positive_modifiers_and_never_reports_success(){
        let mut p=Fake{fail_at:Some(2),..Default::default()};let mut h=Held::default();let mut u=false;
        assert!(execute(&mut p,&events("press option+tab"),&mut h,&mut u).is_err());
        assert_eq!(p.posted,vec![(64,true),(23,true),(64,false)]);assert!(h.is_empty()&&p.held.is_empty()&&u&&p.synced);
        let mut p=Fake{external:true,..Default::default()};let mut u=false;
        assert!(execute(&mut p,&events("press cmd"),&mut h,&mut u).is_err());assert!(p.posted.is_empty());
    }

    #[test]fn unicode_pair_always_releases_implicit_shift_even_on_checked_error(){
        let mut seen=vec![];
        let r=checked_character_pair(38,Some(50),|k,down|{
            seen.push((k,down));if k==38&&down{Err("synthetic fail".into())}else{Ok(())}
        });assert!(r.is_err());assert_eq!(seen,vec![(50,true),(38,true),(38,false),(50,false)]);
        let mut seen=vec![];
        let r=checked_character_pair(38,Some(50),|k,down|{
            seen.push((k,down));if k==50&&down{Err("synthetic fail".into())}else{Ok(())}
        });assert!(r.is_err());assert_eq!(seen,vec![(50,true),(50,false)]);
    }
    #[test]fn borrowed_unicode_keymap_restored_on_success_and_failure(){
        for fail in [false,true]{
            let mut state=vec![];
            let r=with_temporary_keycode(|on|{state.push(on);Ok(())},||if fail{Err("synthetic".into())}else{Ok(())});
            assert_eq!(state,vec![true,false]);assert_eq!(r.is_err(),fail);
        }
    }
}
