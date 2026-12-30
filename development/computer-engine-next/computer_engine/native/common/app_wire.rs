//! Private inherited App pipe. Only typed owner UI events, not a second brain transport.
use serde::{Deserialize,Serialize};
use serde_json::Value;
use crate::protocol::{FirstRequest,FirstReply,FirstProviderFromBrain,FirstProviderToBrain,DirectRecipient,Mode};
use std::{io::{self,BufRead,Read,Write},sync::{Arc,atomic::{AtomicBool,Ordering},mpsc::{self,Receiver}}};
pub const MAX_CONTROL:usize=1024*1024;
#[derive(Debug,Deserialize)]
#[serde(tag="type",rename_all="snake_case",deny_unknown_fields)]
pub enum UiInput{
 Text{text:String}, SpeechStart{id:String}, SpeechEnd{id:String},
 Transcript{id:String,revision:u64,text:String,#[serde(rename="final")]final_:bool,correction_of:Option<String>},
 Cancel{id:Option<String>,scope:CancelScope}, Confirmation{id:String,approved:bool},
 FirstDecision{request:FirstRequest}, FirstProvider{data:FirstProviderToBrain}, CaptureHint{generation:u64,ordinal:u64,active:bool},
 ClearDrawings, DismissDrawing{id:String}, PauseDrawings{paused:bool}, ScrollDrawing{id:String,delta:i32},
}
/// One local scheduler hint for the already-authorized native screen stream.
/// No speech/model command, capture source, frame upload or input authority.
#[derive(Default)]
pub struct CaptureBurst{last:Option<(u64,u64)>,until:Option<std::time::Instant>}
impl CaptureBurst{
 pub fn update(&mut self,generation:u64,ordinal:u64,active:bool,now:std::time::Instant)->bool{
  let key=(generation,ordinal);
  if generation==0||ordinal==0{return false}
  if active && self.last.is_none_or(|old|key>old){
   self.last=Some(key);self.until=Some(now+std::time::Duration::from_secs(12));true
  }else if !active && self.last.is_none_or(|old|key>=old){self.last=Some(key);self.until=None;true}
  else{false}
 }
 pub fn active(&self,now:std::time::Instant)->bool{self.until.is_some_and(|end|now<end)}
}
#[derive(Debug,Deserialize)]#[serde(rename_all="snake_case")]
pub enum CancelScope{Speech,Playback,Task}
/// A private parent's exact, already reviewed direct receiver/range.
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]#[serde(deny_unknown_fields)]
pub struct DirectReview{pub receiver:DirectRecipient,pub scope_revision:u64,pub screen:String,pub input:String,#[serde(default)]pub target_signature:Option<String>}
fn target_signature(s:&str)->bool{s.len()==64&&s.bytes().all(|b|matches!(b,b'0'..=b'9'|b'a'..=b'f'))}
impl DirectReview{
 pub fn valid(&self)->bool{self.receiver.valid()&&self.scope_revision>0&&self.scope_revision<(1u64<<63)
   &&(self.screen=="none"&&self.input=="none"&&self.target_signature.is_none()
      ||self.screen=="selected-display"&&matches!(self.input.as_str(),"none"|"selected-display")
        &&self.target_signature.as_deref().is_none_or(target_signature))}
 pub fn matches_mode(&self,mode:Mode,private:Option<&str>)->bool{
  self.valid()&&private.is_none()&&match (self.screen.as_str(),self.input.as_str()){("none","none")=>mode==Mode::DryRun,("selected-display","none")=>mode==Mode::Guide,("selected-display","selected-display")=>mode==Mode::Drive,_=>false}
 }
}
/// Actual selected native target and actual authenticated child disclosure.
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]#[serde(deny_unknown_fields)]
pub struct DirectConsentEvidence{pub review:DirectReview,pub session:String,pub display:Option<u32>,pub source:String,pub target_signature:Option<String>}
impl DirectConsentEvidence{
 pub fn valid(&self)->bool{self.review.valid()&&!self.session.is_empty()&&self.session.len()<=128
  &&!self.session.chars().any(char::is_control)&&match self.review.screen.as_str(){
  "none"=>self.display.is_none()&&self.source=="none"&&self.target_signature.is_none(),
  "selected-display"=>self.display.is_some_and(|d|d>0)&&match self.source.as_str(){
    "x11"=>self.target_signature.as_deref().is_some_and(target_signature)&&self.target_signature==self.review.target_signature,
    "wayland"=>self.target_signature.is_none()&&self.review.target_signature.is_none(),_=>false},_=>false}}
}
#[derive(Debug,Serialize)]#[serde(tag="type",rename_all="snake_case")]
pub enum UiEvent{ConsentRequest{id:u64,question:String},DirectConsentRequest{id:u64,evidence:DirectConsentEvidence},ConfirmationRequest{id:String,summary:String,countdown_s:f64},Ready{session:String},Frame{sent:bool,#[serde(skip_serializing_if="Option::is_none")]frame_seq:Option<u32>},GuideTarget{x:f64,y:f64,frame_seq:u32,label:Option<String>},Notice{message:String},Task{data:Value},Say{text:String},Label{label:String},Result{data:Value},FirstDecision{data:FirstReply},FirstProvider{data:FirstProviderFromBrain},Error{message:String},Stopped}
#[derive(Debug,Deserialize)]#[serde(deny_unknown_fields)]
pub struct Start{pub brain_url:String,pub mode:String,pub display:Option<u32>,pub private:Option<String>,pub drive_selected:bool,#[serde(default)]pub direct_review:Option<DirectReview>}
#[derive(Debug,Deserialize)]#[serde(tag="kind",rename_all="snake_case",deny_unknown_fields)]
pub enum Control{Open{selection:Start},Input{event:UiInput},Consent{id:u64,accepted:bool},DirectConsent{id:u64,accepted:bool,evidence:DirectConsentEvidence},Stop,Close}
pub fn read_control<R:BufRead>(reader:&mut R)->io::Result<Option<Control>>{
 let mut raw=Vec::new();let n=(&mut *reader).take((MAX_CONTROL+2)as u64).read_until(b'\n',&mut raw)?;
 if n==0{return Ok(None)}
 if raw.len()>MAX_CONTROL+1||raw.last()!=Some(&b'\n'){return Err(io::Error::new(io::ErrorKind::InvalidData,"invalid native control frame"))}
 let control:Control=serde_json::from_slice(&raw).map_err(|_|io::Error::new(io::ErrorKind::InvalidData,"invalid typed native control"))?;
 if let Control::Input{event:UiInput::FirstDecision{request}}=&control{
  if !request.valid(){return Err(io::Error::new(io::ErrorKind::InvalidData,"invalid first owner control"))}
 }
 if let Control::Input{event:UiInput::FirstProvider{data}}=&control{
  if !data.valid(){return Err(io::Error::new(io::ErrorKind::InvalidData,"invalid paired first provider control"))}
 }
 if let Control::Input{event:UiInput::CaptureHint{generation,ordinal,..}}=&control{
  if *generation==0||*ordinal==0{return Err(io::Error::new(io::ErrorKind::InvalidData,"invalid capture hint"))}
 }
 if let Control::Open{selection}=&control{if selection.direct_review.as_ref().is_some_and(|d|!d.valid()){return Err(io::Error::new(io::ErrorKind::InvalidData,"invalid direct review"))}}
 if let Control::DirectConsent{id,evidence,..}=&control{if *id==0||!evidence.valid(){return Err(io::Error::new(io::ErrorKind::InvalidData,"invalid direct consent receipt"))}}
 Ok(Some(control))
}
pub fn write_event<W:Write>(writer:&mut W,event:&UiEvent)->io::Result<()>{
 if let UiEvent::FirstDecision{data}=event{if !data.valid(){return Err(io::Error::new(io::ErrorKind::InvalidData,"invalid first owner receipt"))}}
 if let UiEvent::FirstProvider{data}=event{if !data.valid(){return Err(io::Error::new(io::ErrorKind::InvalidData,"invalid paired first provider request"))}}
 if let UiEvent::DirectConsentRequest{id,evidence}=event{if *id==0||!evidence.valid(){return Err(io::Error::new(io::ErrorKind::InvalidData,"invalid direct consent evidence"))}}
 let raw=serde_json::to_vec(event).map_err(io::Error::other)?;
 if raw.len()>MAX_CONTROL{return Err(io::Error::new(io::ErrorKind::InvalidData,"native event too large"))}
 writer.write_all(&raw)?;writer.write_all(b"\n")?;writer.flush()
}
/// Only inherited App pipe. Reader never acts on desktop. Stop/Close/EOF are
/// local atomic wake signals, bypass queued input. A malformed/full control
/// channel retires; no queued event is replayed.
pub fn spawn_reader<R:BufRead+Send+'static>(mut reader:R,stop:Arc<AtomicBool>)->io::Result<Receiver<Control>>{
 let(tx,rx)=mpsc::sync_channel(128);
 std::thread::Builder::new().name("kouwen-app-pipe".into()).spawn(move||{
  loop{
   if stop.load(Ordering::Acquire){break}
   match read_control(&mut reader){
    Ok(Some(Control::Stop|Control::Close))|Ok(None)|Err(_)=>break,
    Ok(Some(value))=>if tx.try_send(value).is_err(){break},
   }
  }
  stop.store(true,Ordering::Release);
 })?;
 Ok(rx)
}
#[cfg(test)]mod tests{
 use super::*;use std::{io::Cursor,time::Duration};
 #[test]fn exact_windows_compatible_envelope_and_no_arbitrary_commands(){
  let mut x=Cursor::new(br#"{"kind":"input","event":{"type":"transcript","id":"u","revision":1,"text":"hi","final":true,"correction_of":"8"}}"#.iter().copied().chain([b'\n']).collect::<Vec<_>>());
  assert!(matches!(read_control(&mut x).unwrap(),Some(Control::Input{event:UiInput::Transcript{correction_of:Some(ref id),..}}) if id=="8"));
  let mut bad=Cursor::new(b"{\"kind\":\"computer.commands\"}\n");assert!(read_control(&mut bad).is_err());
  let mut partial=Cursor::new(b"{\"kind\":\"stop\"}");assert!(read_control(&mut partial).is_err());
 }
 #[test]fn stop_signal_discards_following_input_and_eof_is_stop(){
  let stop=Arc::new(AtomicBool::new(false));let rx=spawn_reader(Cursor::new(b"{\"kind\":\"input\",\"event\":{\"type\":\"text\",\"text\":\"one\"}}\n{\"kind\":\"stop\"}\n{\"kind\":\"input\",\"event\":{\"type\":\"text\",\"text\":\"late\"}}\n"),stop.clone()).unwrap();
  assert!(matches!(rx.recv_timeout(Duration::from_secs(1)),Ok(Control::Input{..})));assert!(rx.recv_timeout(Duration::from_secs(1)).is_err());assert!(stop.load(Ordering::Acquire));
  let end=Arc::new(AtomicBool::new(false));let empty=spawn_reader(Cursor::new(Vec::<u8>::new()),end.clone()).unwrap();assert!(empty.recv_timeout(Duration::from_secs(1)).is_err());assert!(end.load(Ordering::Acquire));
 }
 #[test]fn burst_is_finite_and_old_completion_cannot_retire_new_speech(){
  let mut b=CaptureBurst::default();let now=std::time::Instant::now();
  assert!(!b.active(now));assert!(b.update(1,1,true,now));assert!(b.active(now));
  assert!(!b.update(1,1,true,now+Duration::from_secs(1)));assert!(b.update(1,2,true,now));
  assert!(!b.update(1,1,false,now));assert!(b.active(now));assert!(b.update(1,2,false,now));
  assert!(!b.active(now));assert!(!b.update(1,2,true,now));assert!(b.update(2,1,true,now));
  assert!(!b.active(now+Duration::from_secs(12)));assert!(!b.update(1,100,true,now));
  assert!(b.update(2,2,false,now));assert!(!b.update(2,2,true,now));
 }
 #[test]fn real_event_shape_is_framed(){let mut b=Vec::new();write_event(&mut b,&UiEvent::Ready{session:"s1".into()}).unwrap();assert_eq!(b,b"{\"type\":\"ready\",\"session\":\"s1\"}\n");}
}


#[cfg(test)]
mod c3_python_pipe_parity{
    use super::*;
    use std::io::Cursor;
    use serde_json::{json,Value};
    fn cases()->std::collections::BTreeMap<String,Value>{
        let mut data:std::collections::BTreeMap<String,Value>=serde_json::from_str(include_str!("../../protocol/src/first_wire_c3_cases.json")).unwrap();
        let suspend:std::collections::BTreeMap<String,Value>=serde_json::from_str(include_str!("../../protocol/src/first_wire_c3_suspend_cases.json")).unwrap();
        for (name,v) in suspend{assert!(data.insert(format!("suspend/{name}"),v).is_none());}
        let voice_gen:std::collections::BTreeMap<String,Value>=serde_json::from_str(include_str!("../../protocol/src/first_wire_c3_voice_generation_cases.json")).unwrap();
        for (name,v) in voice_gen{assert!(data.insert(format!("voice_gen/{name}"),v).is_none());}
        data
    }
    fn inputs()->Vec<Vec<u8>>{
        let mut values:Vec<Value>=cases().into_values().filter(|v|matches!(v["op"].as_str(),Some("reserve"|"accept"|"request"|"cancel"|"pause"))).collect();
        // Exact Python private v2 pause is an ordinary typed input; the
        // local pipe must stay open, never interpret it as global Stop.
        values.push(serde_json::from_str(include_str!("../../protocol/src/first_wire_c3_pause_case.json")).unwrap());
        values.into_iter().map(|v|{
            let mut line=serde_json::to_vec(&json!({"kind":"input","event":{"type":"first_decision","request":v}})).unwrap();
            line.push(b'\n');line
        }).collect()
    }
    #[test]fn actual_read_control_and_brain_reply_projection_keep_exact_python_v2(){
        for raw in inputs(){
            let expected:Value=serde_json::from_slice(&raw).unwrap();
            let got=read_control(&mut Cursor::new(raw)).unwrap().unwrap();
            let Control::Input{event:UiInput::FirstDecision{request}}=got else{panic!("wrong native control")};
            assert_eq!(serde_json::to_value(request).unwrap(),expected["event"]["request"]);
        }
        for (name,v) in cases(){
            if matches!(v["op"].as_str(),Some("reserve"|"accept"|"request"|"cancel"|"pause")){continue}
            let raw=json!({"type":crate::protocol::first_wire::KIND,"id":"synthetic","session":"fixture","ts":1.0,"data":v}).to_string();
            let event=crate::protocol::BrainEvent::parse(&raw).unwrap_or_else(|e|panic!("{name}: {e}"));
            let crate::protocol::BrainEvent::FirstDecision(data)=event else{panic!("wrong Brain receipt")};
            let mut out=vec![];write_event(&mut out,&UiEvent::FirstDecision{data}).unwrap();
            assert_eq!(serde_json::from_slice::<Value>(&out).unwrap(),json!({"type":"first_decision","data":v}),"{name}");
        }
    }
    #[cfg(unix)]
    #[test]fn genuine_live_app_pipe_c3_active_reserves_never_signal_stop(){
        use std::os::unix::net::UnixStream;
        use std::io::{BufReader,Write};
        use std::time::Duration;
        let (rx_stream,mut tx_stream)=UnixStream::pair().unwrap();
        let stop=Arc::new(AtomicBool::new(false));
        let rx=spawn_reader(BufReader::new(rx_stream),stop.clone()).unwrap();
        let lines=inputs();for line in &lines{tx_stream.write_all(line).unwrap()}
        for line in &lines{
            let expected:Value=serde_json::from_slice(line).unwrap();
            let Control::Input{event:UiInput::FirstDecision{request}}=rx.recv_timeout(Duration::from_secs(2)).unwrap() else{panic!("wrong live control")};
            assert_eq!(serde_json::to_value(request).unwrap(),expected["event"]["request"]);
        }
        // Writer stays open. If the real native reader rejected any C3
        // message it would have retired/raised global Stop instead.
        assert!(!stop.load(Ordering::Acquire));
        tx_stream.write_all(b"{\"kind\":\"stop\"}\n").unwrap();
        assert!(rx.recv_timeout(Duration::from_secs(2)).is_err());assert!(stop.load(Ordering::Acquire));
    }
}
