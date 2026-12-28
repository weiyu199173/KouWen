"""Actual user-selected X11 target hash before and after original Client startup."""
from pathlib import Path
def sig_owner(s):
 s=s.replace('display:Option<u32>,source:&str,recipients:&[String])->Result<DirectConsentEvidence,String>{','display:Option<u32>,source:&str,target_signature:Option<String>,recipients:&[String])->Result<DirectConsentEvidence,String>{',1)
 s=s.replace('session:created.session.clone(),display,source:source.into()};','session:created.session.clone(),display,source:source.into(),target_signature};',1)
 s=s.replace('''let invalid_target=if no_screen{selected_display.is_some()}else{
            match crate::display::detect(&|k|std::env::var(k).ok()){
                DisplayServer::X11=>selected_display.is_none(),DisplayServer::Wayland=>selected_display.is_some(),_=>true}''','''let invalid_target=if no_screen{selected_display.is_some()||r.target_signature.is_some()}else{
            match crate::display::detect(&|k|std::env::var(k).ok()){
                DisplayServer::X11=>selected_display.is_none()||r.target_signature.is_none(),
                DisplayServer::Wayland=>selected_display.is_some()||r.target_signature.is_some(),_=>true}''',1)
 s=s.replace('''if no_screen{Some((None,"none"))}else{''','''if no_screen{Some((None,"none",None))}else{''',1)
 s=s.replace('''      let source=match source{
        DisplayServer::X11 if selected_display==Some(*display)&&real.backends.capture.owner_geometry_supported()=>"x11",
        DisplayServer::Wayland if selected_display.is_none()=>"wayland",
        _=>return Err("direct actual native target unavailable".into()),
      };
      Some((Some(*display),source))''','''      let (source,signature)=match source{
        DisplayServer::X11 if selected_display==Some(*display)&&real.backends.capture.owner_geometry_supported()=>{
          // This is the live actual selected monitor's frozen topology
          // witness, NOT the originally requested enumeration number.
          let actual=real.backends.capture.owner_selected_display_witness(*display).ok_or("X11 selected target witness unavailable")?;
          if r.target_signature.as_ref()!=Some(&actual){return Err("X11 selected target changed after user picker".into())}
          ("x11",Some(actual))
        },
        DisplayServer::Wayland if selected_display.is_none()&&r.target_signature.is_none()=>("wayland",None),
        _=>return Err("direct actual native target unavailable".into()),
      };
      Some((Some(*display),source,signature))''',1)
 s=s.replace('''let Some((display,source))=reviewed_target''','''let Some((display,source,signature))=reviewed_target''',1)
 s=s.replace('  if let Some(r)=review{\n    let Some((display,source,signature))=reviewed_target else{return Err("actual direct selected target unavailable".into())};','  if let Some(r)=review{\n    let Some((display,source,signature))=reviewed_target else{return Err("actual direct selected target unavailable".into())};\n    if source=="x11"&&client.selected_display_witness_current().as_ref()!=signature.as_ref(){\n      let _=client.stop_owner();return Err("X11 selected target changed during authenticated owner startup".into())\n    }',1)
 s=s.replace('verified_direct_evidence(r,&created,display,source,&recipients)','verified_direct_evidence(r,&created,display,source,signature,&recipients)',1)
 s=s.replace('''"screen":"selected-display","input":"selected-display"})).unwrap();''','''"screen":"selected-display","input":"selected-display","target_signature":"a".repeat(64)})).unwrap();''',1)
 s=s.replace('''Some(2),"x11",&recipients''','''Some(2),"x11",Some("a".repeat(64)),&recipients''')
 s=s.replace('''Some(0),"x11",&recipients''','''Some(0),"x11",Some("a".repeat(64)),&recipients''')
 s=s.replace('''Some(2),"x11",&["Other".into()]''','''Some(2),"x11",Some("a".repeat(64)),&["Other".into()]''')
 s=s.replace('''  assert!(verified_direct_evidence(&r,&c,Some(0),"x11",Some("a".repeat(64)),&recipients).is_err());''','''  assert!(verified_direct_evidence(&r,&c,Some(0),"x11",Some("a".repeat(64)),&recipients).is_err());
  assert!(verified_direct_evidence(&r,&c,Some(2),"x11",Some("b".repeat(64)),&recipients).is_err());''',1)
 return s

def prepare_direct_target_signature(stage):
 stage=Path(stage).resolve()
 owner=stage/"clients/linux/src/owner_runtime.rs"
 source=sig_owner(owner.read_text())
 if "selected_display_witness_current().as_ref()!=signature.as_ref()" not in source:
  raise ValueError("exact selected-display review anchors missing")
 owner.write_text(source)
