"""Forward the reviewed native ordered onset as a data-free direct connection hint."""
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("direct connection hint anchor "+a[:90])
    return s.replace(a,b,1)

def prepare_direct_connection_hint(stage):
    stage=Path(stage).resolve()
    client=stage/"clients/core/src/session.rs"
    s=client.read_text()
    s=once(s,"    pub fn send_kouwen_first(&mut self, event: &crate::protocol::FirstRequest) -> Result<(), String> {",
      """    pub fn send_kouwen_connection_hint(&mut self,owner_generation:u64,scope_revision:u64,
            generation:u64,ordinal:u64,active:bool)->Result<(),String>{
        self.poll_user()?;
        if !self.owner_verified||self.session.is_none()||self.stopped||
            [owner_generation,scope_revision,generation,ordinal].iter().any(|n|*n==0||*n>i64::MAX as u64){
            return Err("direct warm owner unavailable".into())
        }
        self.send("kouwen.connection.hint",&json!({"owner_generation":owner_generation,
            "scope_revision":scope_revision,"generation":generation,"ordinal":ordinal,"active":active}))
    }
    pub fn send_kouwen_first(&mut self, event: &crate::protocol::FirstRequest) -> Result<(), String> {""")
    client.write_text(s)
    owner=stage/"clients/linux/src/owner_runtime.rs"
    s=owner.read_text()
    s=once(s,"burst:freefall_client_core::app_wire::CaptureBurst,no_screen:bool}",
      "burst:freefall_client_core::app_wire::CaptureBurst,no_screen:bool,connection_review:Option<(u64,u64)>}")
    s=once(s,"burst:Default::default(),no_screen})","burst:Default::default(),no_screen,connection_review:review.map(|r|(r.receiver.owner_generation,r.scope_revision))})")
    s=once(s,"  if !self.no_screen{self.burst.update(generation,ordinal,active,Instant::now());}Ok(())",
      """  // A no-screen owner still carries the reviewed recipient; its
  // frame deadline remains disabled. Same monotonic burst key rejects old
  // hints without touching capture pacing, frames or action scheduling.
  if self.burst.update(generation,ordinal,active,Instant::now()){
   if let Some((owner,revision))=self.connection_review{
    let _=self.client.send_kouwen_connection_hint(owner,revision,generation,ordinal,active);
   }
  }
  Ok(())""")
    # The actual reviewed no-screen MemTransport fixture can see the hint
    # and still proves NO image, audio or model request reaches the socket.
    old='loop{let e=recv(&mut b);assert_ne!(e.kind,ev::FRAME_META);assert_ne!(e.kind,ev::INPUT_TEXT_APPEND);if e.kind==ev::INPUT_NACK{break}}'
    new="""let mut hints=0;loop{let e=recv(&mut b);assert_ne!(e.kind,ev::FRAME_META);assert_ne!(e.kind,ev::INPUT_TEXT_APPEND);
      if e.kind=="kouwen.connection.hint"{hints+=1;assert_eq!(e.data["owner_generation"],4);assert_eq!(e.data["scope_revision"],2);
        assert_eq!(e.data["generation"],1);assert_eq!(e.data["ordinal"],1);assert_eq!(e.data["active"],true);}
      if e.kind==ev::INPUT_NACK{break}}
    assert_eq!(hints,1);"""
    s=once(s,old,new)
    owner.write_text(s)
