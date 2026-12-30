"""Common native owner speech and explicit stop. Apply only in a separate stage."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve()
ROOT=HERE.parents[3]
PRISTINE=ROOT/'upstream'/'freefall'/'clients'/'core'
def once(s,a,b):
    if s.count(a)!=1:raise ValueError(f'expected exactly one anchor: {a[:100]}')
    return s.replace(a,b,1)
def patch_session(s):
    s=once(s,'pub struct Client<T: Transport> {',"""#[derive(Clone, Copy)]
pub enum SpeechScope { Speech, Playback, Task }
impl SpeechScope {
    fn as_str(self) -> &'static str {
        match self { Self::Speech => "speech", Self::Playback => "playback", Self::Task => "task" }
    }
}
/// Local app speech on the existing authenticated native session.
pub enum SpeechEvent<'a> {
    Start { id: &'a str }, End { id: &'a str },
    Transcript { id: &'a str, revision: u64, text: &'a str, final_: bool, correction_of: Option<&'a str> },
    Cancel { id: Option<&'a str>, scope: SpeechScope },
}
pub struct Client<T: Transport> {
    owner_verified: bool,""")
    s=once(s,'            session: None,','            session: None,\n            owner_verified: false,')
    s=once(s,'    pub fn start(&mut self, timeout: Duration) -> Result<SessionCreated, String> {','    pub fn start(&mut self, timeout: Duration) -> Result<SessionCreated, String> {\n        self.owner_verified = false;')
    s=once(s,'            self.handle(&BrainEvent::SessionCreated(c.clone()))?;\n            return Ok(c);','            self.handle(&BrainEvent::SessionCreated(c.clone()))?;\n            self.owner_verified = true;\n            return Ok(c);')
    s=once(s,'''    pub fn send_text(&mut self, text: &str) -> Result<(), String> {
        self.send(ev::INPUT_TEXT_APPEND, &json!({ "text": text }))
    }''','''    pub fn send_text(&mut self, text: &str) -> Result<(), String> {
        self.send(ev::INPUT_TEXT_APPEND, &json!({ "text": text }))
    }
    pub fn send_kouwen_speech(&mut self, event: SpeechEvent<'_>) -> Result<(), String> {
        if !self.owner_verified || self.session.is_none() || self.stopped {
            return Err("owner session unavailable".into());
        }
        let (kind, data) = match event {
            SpeechEvent::Start { id } => ("kouwen.speech.start", json!({ "id": id })),
            SpeechEvent::End { id } => ("kouwen.speech.end", json!({ "id": id })),
            SpeechEvent::Transcript { id, revision, text, final_, correction_of } => {
                let mut d = json!({ "id": id, "revision": revision, "text": text, "final": final_ });
                if let Some(target) = correction_of.filter(|_| final_) { d["correction_of"] = json!(target); }
                ("kouwen.speech.transcript", d)
            }
            SpeechEvent::Cancel { id, scope } => ("kouwen.speech.cancel", json!({ "id": id, "scope": scope.as_str() })),
        };
        self.send(kind, &data)
    }''')
    # Stage6 already performs the optional Windows effects stop after actual
    # input release. Extract that shared block in-place, not a second stop.
    a='''        };
        let released = self.release_input();
'''
    b='''        };
        self.interrupt_pending(scope)?;
        Ok(d)
    }
    /// Explicit app Stop: same local release as Esc twice, no synthetic keyboard event.
    pub fn stop_owner(&mut self) -> Result<(), String> {
        if self.stopped { return Ok(()); }
        self.stopped = true;
        self.interrupt_pending(NackScope::Escape)
    }
    /// Interrupt the current computer actions using the original nonterminal
    /// user-input interrupt. Keep the verified session and allow a new request.
    pub fn interrupt_owner_actions(&mut self) -> Result<(), String> {
        if self.stopped || !self.owner_verified { return Err("owner session unavailable".into()); }
        self.interrupt_pending(NackScope::UserInput)
    }
    fn interrupt_pending(&mut self, scope: NackScope) -> Result<(), String> {
        let released = self.release_input();
'''
    # Scope match is the preceding exact anchor, compatible with native-effects.
    s=once(s,a,b)
    s=once(s,'        self.send_results()?;\n        Ok(d)\n    }','        self.send_results()\n    }')
    return s
def patch_first_protocol_text(s):
    s=once(s,'pub mod brain;','pub mod brain;\npub mod first_wire;\npub use first_wire::{FirstRequest,FirstReply,FirstProviderFromBrain,FirstProviderToBrain};')
    s=once(s,"pub struct SessionCreated {\n    pub session: String,",'pub struct SessionCreated {\n    #[serde(default, skip_serializing_if = "Option::is_none")]\n    pub kouwen_direct_receiver: Option<DirectRecipient>,\n    #[serde(default, skip_serializing_if = "Option::is_none")]\n    pub kouwen_direct_no_screen: Option<bool>,\n    pub session: String,')
    s=once(s,"pub mod brain;",'/// Exact non-secret recipient attested by the authenticated direct owner.\n#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]\n#[serde(deny_unknown_fields)]\npub struct DirectRecipient {\n    pub provider: String,\n    pub provider_name: String,\n    pub endpoint: String,\n    pub configuration: String,\n    pub owner_generation: u64,\n}\nimpl DirectRecipient {\n    pub fn valid(&self) -> bool {\n        self.provider=="deepseek-direct" && self.provider_name=="deepseek:deepseek-flash"\n            && self.endpoint=="https://api.deepseek.com/chat/completions"\n            && self.configuration=="0af210d5c57c5ecff42fe5c5cc3bf9eb48040623351d58cda654de17479c44f3"\n            && self.owner_generation>0 && self.owner_generation<(1u64<<63)\n    }\n}\npub mod brain;')
    s=once(s,'    TaskUpdated(TaskUpdated),\n    Other(String),','    TaskUpdated(TaskUpdated),\n    FirstDecision(FirstReply),\n    FirstProvider(FirstProviderFromBrain),\n    Other(String),')
    s=once(s,'            ev::TASK_UPDATED => BrainEvent::TaskUpdated(data(&env)?),','''            ev::TASK_UPDATED => BrainEvent::TaskUpdated(data(&env)?),
            first_wire::KIND => {
                let reply: FirstReply = data(&env)?;
                if !reply.valid() { return Err("invalid first-decision receipt".into()); }
                BrainEvent::FirstDecision(reply)
            },
            first_wire::PROVIDER_KIND => {
                let reply: FirstProviderFromBrain = data(&env)?;
                if !reply.valid() { return Err("invalid paired first provider request".into()); }
                BrainEvent::FirstProvider(reply)
            },''')
    return s

def patch_first_session(s):
    s=once(s,'        self.send(kind, &data)\n    }','''        self.send(kind, &data)
    }
    /// One typed logical first-decision message on this original owner socket.
    /// This neither creates an Agent/Session nor dispatches an input command.
    pub fn send_kouwen_first(&mut self, event: &crate::protocol::FirstRequest) -> Result<(), String> {
        self.poll_user()?;
        if !self.owner_verified || self.session.is_none() || self.stopped || !event.valid() {
            return Err("first owner session unavailable".into());
        }
        self.send(crate::protocol::first_wire::KIND, event)
    }
    pub fn send_kouwen_first_provider(&mut self, event: &crate::protocol::FirstProviderToBrain) -> Result<(), String> {
        self.poll_user()?;
        if !self.owner_verified || self.session.is_none() || self.stopped || !event.valid() {
            return Err("paired first provider owner unavailable".into());
        }
        self.send(crate::protocol::first_wire::PROVIDER_KIND, event)
    }''')
    s=once(s,'            BrainEvent::TaskUpdated(_) | BrainEvent::Other(_) => {}','''            BrainEvent::FirstDecision(_) | BrainEvent::FirstProvider(_) => {
                if !self.owner_verified || self.stopped {
                    return Err("first owner receipt unavailable".into());
                }
            }
            BrainEvent::TaskUpdated(_) | BrainEvent::Other(_) => {}''')
    return s

def patch_core(core):
    core=Path(core).resolve()
    if core==PRISTINE.resolve() or core.is_relative_to(PRISTINE.resolve()):raise ValueError('Never patch pristine upstream')
    p=core/'src'/'session.rs';test=core/'tests'/'kouwen_owner_speech.rs'
    if test.exists():raise FileExistsError(test)
    protocol=core.parent/'protocol'/'src'
    target=protocol/'first_wire.rs'
    if target.exists():raise FileExistsError(target)
    lib=protocol/'lib.rs'
    # Exact opt-in additions, before any write to this isolated stage.
    new=patch_first_session(patch_session(p.read_text()))
    plib=patch_first_protocol_text(lib.read_text())
    wire=HERE.with_name('first_wire.rs').read_text()
    disclosure=core/'src'/'disclosure.rs'
    d=once(disclosure.read_text(),'            owner_proof: None,','            owner_proof: None,\n            kouwen_direct_receiver: None,\n            kouwen_direct_no_screen: None,')
    p.write_text(new);lib.write_text(plib);target.write_text(wire);test.write_text(TEST);disclosure.write_text(d)
    target.with_name("first_wire_c3_cases.json").write_bytes(HERE.with_name("first_wire_c3_cases.json").read_bytes())
    target.with_name("first_wire_c3_pause_case.json").write_bytes(HERE.with_name("first_wire_c3_pause_case.json").read_bytes())
    target.with_name("first_wire_c3_suspend_cases.json").write_bytes(HERE.with_name("first_wire_c3_suspend_cases.json").read_bytes())
    target.with_name("first_wire_c3_voice_generation_cases.json").write_bytes(HERE.with_name("first_wire_c3_voice_generation_cases.json").read_bytes())
TEST=r'''use std::{thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,fakes,owner::{self,Role},session::{SpeechEvent,SpeechScope},transport::{mem_pair,Incoming,Transport,MemTransport}};
use freefall_client_core::protocol::Mode;
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="fixture-only-token-0123456789abcdef";
fn recv(t:&mut MemTransport)->Value{match t.recv(T).unwrap().unwrap(){Incoming::Text(x)=>serde_json::from_str(&x).unwrap(),_=>panic!("not text")}}
fn reply(t:&mut MemTransport,kind:&str,data:Value){t.send_text(json!({"type":kind,"id":"evt_b","session":"s_1","ts":1.0,"data":data}).to_string()).unwrap();}
#[test]
fn same_verified_owner_events_and_local_stop(){
 let (a,mut b)=mem_pair();let (backends,_)=fakes::backends(None);
 let mut cfg=ClientConfig::new("freefall-test/kouwen");cfg.owner_token=Some(TOKEN.into());let mut c=Client::new(cfg,a,backends);
 assert!(c.send_kouwen_speech(SpeechEvent::Start{id:"early"}).is_err());
 let brain=thread::spawn(move||{
  let create=recv(&mut b);assert_eq!(create["type"],"session.create");let n=create["data"]["owner_nonce"].as_str().unwrap();
  assert_eq!(create["data"]["owner_proof"],json!(owner::proof(TOKEN,Role::App,n)));
  reply(&mut b,"session.created",json!({"session":"s_1","brain":"freefall/0.3","owner_proof":owner::proof(TOKEN,Role::Brain,n)}));
  let start=recv(&mut b);let partial=recv(&mut b);let end=recv(&mut b);let final_=recv(&mut b);let cancel=recv(&mut b);let interrupted=recv(&mut b);let continued=recv(&mut b);let stop=recv(&mut b);
  assert_eq!(start["type"],"kouwen.speech.start");assert_eq!(start["session"],"s_1");assert_eq!(start["data"],json!({"id":"u"}));
  assert_eq!(partial["data"],json!({"id":"u","revision":1,"text":"打开","final":false}));assert_eq!(end["type"],"kouwen.speech.end");
  assert_eq!(final_["data"],json!({"id":"u","revision":2,"text":"打开浏览器","final":true,"correction_of":"12"}));
  assert_eq!(cancel["data"],json!({"id":"12","scope":"task"}));assert_eq!(interrupted["type"],"computer.input.nack");assert_eq!(interrupted["data"]["scope"],"user-input");assert_eq!(continued["type"],"input.text.append");assert_eq!(continued["session"],"s_1");assert_eq!(stop["type"],"computer.input.nack");assert_eq!(stop["data"]["scope"],"escape");
  assert!(b.recv(Duration::from_millis(20)).unwrap().is_none());
 });
 c.start(T).unwrap();c.send_kouwen_speech(SpeechEvent::Start{id:"u"}).unwrap();c.send_kouwen_speech(SpeechEvent::Transcript{id:"u",revision:1,text:"打开",final_:false,correction_of:Some("12")}).unwrap();c.send_kouwen_speech(SpeechEvent::End{id:"u"}).unwrap();c.send_kouwen_speech(SpeechEvent::Transcript{id:"u",revision:2,text:"打开浏览器",final_:true,correction_of:Some("12")}).unwrap();c.send_kouwen_speech(SpeechEvent::Cancel{id:Some("12"),scope:SpeechScope::Task}).unwrap();
 c.interrupt_owner_actions().unwrap();assert!(!c.stopped());c.send_text("next command").unwrap();
 c.stop_owner().unwrap();assert!(c.stopped());assert!(!c.capture_once().unwrap());assert!(c.send_kouwen_speech(SpeechEvent::Start{id:"late"}).is_err());c.stop_owner().unwrap();brain.join().unwrap();
}
#[test]
fn unverified_owner_cannot_send_speech(){
 let (a,mut b)=mem_pair();let (backends,_)=fakes::backends(None);let mut cfg=ClientConfig::new("freefall-test/kouwen");cfg.owner_token=Some(TOKEN.into());let mut c=Client::new(cfg,a,backends);
 reply(&mut b,"session.created",json!({"session":"s_1","brain":"freefall/0.3","owner_proof":"wrong"}));assert!(c.start(T).is_err());assert_eq!(recv(&mut b)["type"],"session.create");assert!(c.send_kouwen_speech(SpeechEvent::Start{id:"forbidden"}).is_err());assert!(b.recv(Duration::from_millis(20)).unwrap().is_none());
}
#[test]
fn button_releases_native_fake_hold_and_cancels_remaining_batch(){
 let (a,mut b)=mem_pair();let (backends,h)=fakes::backends(None);
 let mut cfg=ClientConfig::new("freefall-test/kouwen");cfg.mode=Mode::Drive;cfg.drive_consent=true;
 let mut c=Client::new(cfg,a,backends);reply(&mut b,"session.created",json!({"session":"s_1","brain":"fixture"}));
 c.start(T).unwrap();recv(&mut b);assert!(c.capture_once().unwrap());while b.recv(Duration::from_millis(10)).unwrap().is_some(){}
 let cmd=|id:&str,line:&str|json!({"cmd_id":id,"line":line,"frame_seq":1,"mode":"drive"});
 reply(&mut b,"computer.commands",json!({"cmds":[cmd("a","hold shift"),cmd("b","wait 6000"),cmd("c","press a")]}));
 c.pump(T).unwrap();assert_eq!(recv(&mut b)["type"],"computer.command.results");
 c.stop_owner().unwrap();let nack=recv(&mut b);assert_eq!(nack["data"],json!({"scope":"escape","cmd_ids":["b","c"],"released":["shift"]}));
 let result=recv(&mut b);assert_eq!(result["type"],"computer.command.results");assert_eq!(result["data"]["results"][0]["ok"],false);assert_eq!(result["data"]["results"][1]["ok"],false);
 assert!(c.stopped());assert!(!c.capture_once().unwrap());assert!(h.held.borrow().is_empty());
 let posted:Vec<String>=h.posted.borrow().iter().map(|(_,e)|e.to_string()).collect();assert_eq!(posted,["key_down shift","key_up shift"]);
}
#[test]
fn disconnected_stop_still_sets_local_stop(){
 let (a,b)=mem_pair();let (backends,_)=fakes::backends(None);let mut c=Client::new(ClientConfig::new("test"),a,backends);
 drop(b);assert!(c.stop_owner().is_err());assert!(c.stopped());assert!(!c.capture_once().unwrap());
}
#[test]
fn first_wire_uses_same_verified_owner_without_input(){
 let (a,mut b)=mem_pair();let (backends,h)=fakes::backends(None);
 let mut cfg=ClientConfig::new("freefall-test/kouwen");cfg.owner_token=Some(TOKEN.into());
 let mut c=Client::new(cfg,a,backends);
 let request:freefall_client_core::protocol::FirstRequest=serde_json::from_value(json!({
   "v":1,"op":"cancel","request_id":"a".repeat(32),"nonce":"b".repeat(64),"header_hash":"c".repeat(64)
 })).unwrap();
 assert!(c.send_kouwen_first(&request).is_err());
 let brain=thread::spawn(move||{
  let create=recv(&mut b);let nonce=create["data"]["owner_nonce"].as_str().unwrap();
  reply(&mut b,"session.created",json!({"session":"s_1","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce)}));
  let first=recv(&mut b);assert_eq!(first["type"],"kouwen.first.v1");assert_eq!(first["session"],"s_1");
  assert_eq!(first["data"],json!({"v":1,"op":"cancel","request_id":"a".repeat(32),"nonce":"b".repeat(64),"header_hash":"c".repeat(64)}));
  reply(&mut b,"kouwen.first.v1",json!({"v":1,"op":"retired","request_id":"a".repeat(32),"nonce":"b".repeat(64),
      "header_hash":"c".repeat(64),"local_only":true}));
  assert_eq!(recv(&mut b)["type"],"computer.input.nack");
  assert!(b.recv(Duration::from_millis(20)).unwrap().is_none());
 });
 c.start(T).unwrap();c.send_kouwen_first(&request).unwrap();
 assert!(matches!(c.pump(T).unwrap(),Some(freefall_client_core::protocol::BrainEvent::FirstDecision(_))));
 assert!(h.posted.borrow().is_empty());
 c.stop_owner().unwrap();assert!(c.send_kouwen_first(&request).is_err());brain.join().unwrap();
}
#[test]
fn paired_first_provider_uses_same_verified_owner_without_input(){
 let(a,mut b)=mem_pair();let(backends,h)=fakes::backends(None);
 let mut cfg=ClientConfig::new("freefall-test/kouwen");cfg.owner_token=Some(TOKEN.into());
 let mut c=Client::new(cfg,a,backends);
 let data:freefall_client_core::protocol::FirstProviderToBrain=serde_json::from_value(json!({
  "v":1,"op":"delta","request_id":"a".repeat(32),"nonce":"b".repeat(64),"header_hash":"c".repeat(64),
  "seq":1,"text":"fixture"
 })).unwrap();
 assert!(c.send_kouwen_first_provider(&data).is_err());
 let brain=thread::spawn(move||{
  let create=recv(&mut b);let nonce=create["data"]["owner_nonce"].as_str().unwrap();
  reply(&mut b,"session.created",json!({"session":"s_1","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce)}));
  let event=recv(&mut b);assert_eq!(event["type"],"kouwen.first.provider.v1");assert_eq!(event["session"],"s_1");
  assert_eq!(event["data"]["op"],"delta");
  reply(&mut b,"kouwen.first.provider.v1",json!({"v":1,"op":"request","request_id":"a".repeat(32),
     "nonce":"b".repeat(64),"header_hash":"c".repeat(64),"configuration":"d".repeat(64),
     "max_tokens":512,"system":"fixture","text":"fixture"}));
  assert_eq!(recv(&mut b)["type"],"computer.input.nack");
 });
 c.start(T).unwrap();c.send_kouwen_first_provider(&data).unwrap();
 assert!(matches!(c.pump(T).unwrap(),Some(freefall_client_core::protocol::BrainEvent::FirstProvider(_))));
 assert!(h.posted.borrow().is_empty());c.stop_owner().unwrap();
 assert!(c.send_kouwen_first_provider(&data).is_err());brain.join().unwrap();
}
'''
if __name__=='__main__':patch_core(sys.argv[1])
