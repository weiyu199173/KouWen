//! One inherited App control pipe. The actual platform owner remains the
//! existing GuiOwner/Worker, with the original HMAC and OS mode checks.
//! No second listener/model/input driver or environment token mutation.
use freefall_client_core::app_wire::{self,Control,Start,UiEvent};
use std::{io::{BufRead,Write},sync::{Arc,atomic::{AtomicBool,Ordering},mpsc::TryRecvError},time::Duration};

pub trait PipeWorker {
    fn send(&self,control:Control)->Result<(),String>;
    fn event(&self)->Option<UiEvent>;
    fn finished(&self)->bool;
    fn stop(&self);
}
fn final_event(event:&UiEvent)->bool{matches!(event,UiEvent::Stopped|UiEvent::Error{..})}
pub fn run_control<R,W,F,P>(mut input:R,mut output:W,create:F)->Result<(),String>
where R:BufRead+Send+'static,W:Write,F:FnOnce(Start,Arc<AtomicBool>)->Result<P,String>,P:PipeWorker{
    // A malformed/incorrect first message never creates a native owner.
    let selection=match app_wire::read_control(&mut input).map_err(|_|"invalid initial native control")?{
        Some(Control::Open{selection})=>selection,
        _=>return Err("expected the App's initial open selection".into()),
    };
    if selection.direct_review.is_some(){return Err("typed direct receiver/OS review unavailable on this native platform".into())}
    let stop=Arc::new(AtomicBool::new(false));
    let incoming=app_wire::spawn_reader(input,stop.clone()).map_err(|_|"native control reader unavailable")?;
    if stop.load(Ordering::Acquire){return Ok(())}
    let worker=create(selection,stop.clone())?;
    let mut failure:Option<String>=None;let mut output_alive=true;let mut ready=false;
    loop{
        if stop.load(Ordering::Acquire){worker.stop();}
        if !stop.load(Ordering::Acquire){
            for _ in 0..16 {
                if stop.load(Ordering::Acquire){worker.stop();break}
                match incoming.try_recv() {
                    Ok(c@(Control::Input{..}|Control::Consent{..}))=>{
                        if let Err(e)=worker.send(c){failure=Some(e);stop.store(true,Ordering::Release);worker.stop();break}
                    }
                    // Opening a second selection is never routed into the
                    // existing owner or used to create another worker.
                    Ok(_)=>{failure=Some("duplicate native open refused".into());stop.store(true,Ordering::Release);worker.stop();break}
                    Err(TryRecvError::Disconnected)=>{stop.store(true,Ordering::Release);worker.stop();break}
                    Err(TryRecvError::Empty)=>break,
                }
            }
        }
        // A real finished JoinHandle means no further worker events can be
        // produced. Drain its already-enqueued final receipts without racing
        // a late Ready, Frame, action or Guide after the user's Stop.
        let finished=worker.finished();
        while let Some(event)=worker.event(){
            if stop.load(Ordering::Acquire)&&!final_event(&event){continue}
            if matches!(&event,UiEvent::Ready{..}){ready=true}
            if !ready&&matches!(&event,UiEvent::Error{..})&&failure.is_none(){failure=Some("native owner failed before readiness".into())}
            if output_alive&&app_wire::write_event(&mut output,&event).is_err(){
                output_alive=false;stop.store(true,Ordering::Release);worker.stop();failure=Some("native event output closed".into());
            }
        }
        if finished{break}
        std::thread::sleep(Duration::from_millis(10));
    }
    // Exit is the actual process lifecycle receipt, never a synthesized
    // release event. The original Worker alone reports its native Stop.
    match failure{Some(e)=>Err(e),None=>Ok(())}
}

#[cfg(windows)]mod native{
    use super::*;
    use crate::gui_owner::{StopSignal,windows_owner::{Worker,Control as NativeControl}};
    impl PipeWorker for Worker{
        fn send(&self,control:Control)->Result<(),String>{
            let c=match control{Control::Input{event}=>NativeControl::Input{event},Control::Consent{id,accepted}=>NativeControl::Consent{id,accepted},_=>return Err("invalid existing owner control".into())};
            if self.stop.requested(){return Err("native owner stopped".into())}
            self.input.try_send(c).map_err(|_|"native owner ingress unavailable".into())
        }
        fn event(&self)->Option<UiEvent>{self.output.try_recv().ok()}
        fn finished(&self)->bool{Worker::finished(self)}
        fn stop(&self){self.stop.request()}
    }
    pub fn inherited_stdio()->Result<(),String>{
        use windows::Win32::System::Console::{GetStdHandle,STD_INPUT_HANDLE,STD_OUTPUT_HANDLE};
        use windows::Win32::Storage::FileSystem::{GetFileType,FILE_TYPE_PIPE};
        // Require actual inherited pipe handles. There is no public bind or
        // path to connect to; owner proof remains the original token supplied
        // only to this child by the App. A redirected file/console is refused.
        let src=unsafe{GetStdHandle(STD_INPUT_HANDLE)}.map_err(|_|"native owner input unavailable")?;
        let dst=unsafe{GetStdHandle(STD_OUTPUT_HANDLE)}.map_err(|_|"native owner output unavailable")?;
        if unsafe{GetFileType(src)}!=FILE_TYPE_PIPE||unsafe{GetFileType(dst)}!=FILE_TYPE_PIPE{return Err("private inherited native pipes required".into())}
        let reader=std::io::BufReader::new(std::io::stdin());let output=std::io::BufWriter::new(std::io::stdout());
        run_control(reader,output,|s,stop|Worker::start_with_stop(s,StopSignal::from_atomic(stop)))
    }
}
#[cfg(windows)]pub use native::inherited_stdio;

#[cfg(test)]mod tests{
    use super::*;use std::io::{self,Cursor,Read};use std::sync::{Mutex,mpsc,atomic::AtomicUsize};use std::time::Instant;
    fn open()->&'static str{r#"{"kind":"open","selection":{"brain_url":"ws://127.0.0.1:12345/v1/session","mode":"guide","display":null,"private":null,"drive_selected":false}}"#}
    struct Feed{rx:mpsc::Receiver<Vec<u8>>,current:Cursor<Vec<u8>>}
    impl Read for Feed{fn read(&mut self,b:&mut[u8])->io::Result<usize>{loop{let n=self.current.read(b)?;if n>0{return Ok(n)}match self.rx.recv(){Ok(v)=>self.current=Cursor::new(v),Err(_)=>return Ok(0)}}}}
    #[derive(Clone,Default)]struct Sink(Arc<Mutex<Vec<u8>>>);
    impl Write for Sink{fn write(&mut self,b:&[u8])->io::Result<usize>{self.0.lock().unwrap().extend(b);Ok(b.len())}fn flush(&mut self)->io::Result<()>{Ok(())}}
    struct Fake{stop:Arc<AtomicBool>,ready:AtomicBool,finished:AtomicBool,calls:Arc<AtomicUsize>}
    impl PipeWorker for Fake{
      fn send(&self,c:Control)->Result<(),String>{assert!(!self.stop.load(Ordering::Acquire));assert!(matches!(c,Control::Input{..}|Control::Consent{..}));self.calls.fetch_add(1,Ordering::SeqCst);Ok(())}
      fn event(&self)->Option<UiEvent>{if !self.ready.swap(true,Ordering::SeqCst){return Some(UiEvent::Ready{session:"fake".into()})}if self.stop.load(Ordering::Acquire)&&!self.finished.swap(true,Ordering::SeqCst){return Some(UiEvent::Stopped)}None}
      fn finished(&self)->bool{self.finished.load(Ordering::Acquire)}
      fn stop(&self){self.stop.store(true,Ordering::Release)}
    }
    fn wait(check:impl Fn()->bool){let due=Instant::now()+Duration::from_secs(2);while !check()&&Instant::now()<due{std::thread::sleep(Duration::from_millis(5))}assert!(check())}
    #[test]fn invalid_first_never_constructs_owner(){
     let calls=AtomicUsize::new(0);let result=run_control(Cursor::new(b"{\"kind\":\"input\",\"event\":{\"type\":\"text\",\"text\":\"x\"}}\n"),Sink::default(),|_,_|->Result<Fake,String>{calls.fetch_add(1,Ordering::SeqCst);panic!("must never open")});assert!(result.is_err());assert_eq!(calls.load(Ordering::SeqCst),0);
    }
    #[test]fn one_open_and_eof_stop_no_second_transport(){
      let(tx,rx)=mpsc::channel();let sink=Sink::default();let view=sink.clone();let calls=Arc::new(AtomicUsize::new(0));let n=calls.clone();
      let worker=std::thread::spawn(move||run_control(io::BufReader::new(Feed{rx,current:Cursor::new(vec![])}),sink,|_,stop|Ok(Fake{stop,ready:AtomicBool::new(false),finished:AtomicBool::new(false),calls:n})));
      tx.send(format!("{}\n",open()).into_bytes()).unwrap();wait(||String::from_utf8_lossy(&view.0.lock().unwrap()).contains("ready"));
      tx.send(b"{\"kind\":\"input\",\"event\":{\"type\":\"text\",\"text\":\"fixture\"}}\n".to_vec()).unwrap();wait(||calls.load(Ordering::SeqCst)==1);
      drop(tx);assert!(worker.join().unwrap().is_ok());let output=String::from_utf8_lossy(&view.0.lock().unwrap()).into_owned();assert!(output.contains("stopped"));assert_eq!(calls.load(Ordering::SeqCst),1);
    }
    #[test]fn invalid_message_and_explicit_stop_discard_late_input(){
      for invalid in [b"{\"kind\":\"computer.commands\"}\n".as_slice(),b"{\"kind\":\"stop\"}\n".as_slice()] {
        let(tx,rx)=mpsc::channel();let sink=Sink::default();let view=sink.clone();let calls=Arc::new(AtomicUsize::new(0));let n=calls.clone();
        let worker=std::thread::spawn(move||run_control(io::BufReader::new(Feed{rx,current:Cursor::new(vec![])}),sink,|_,stop|Ok(Fake{stop,ready:AtomicBool::new(false),finished:AtomicBool::new(false),calls:n})));
        tx.send(format!("{}\n",open()).into_bytes()).unwrap();wait(||String::from_utf8_lossy(&view.0.lock().unwrap()).contains("ready"));
        let mut packet=invalid.to_vec();packet.extend_from_slice(b"{\"kind\":\"input\",\"event\":{\"type\":\"text\",\"text\":\"late\"}}\n");tx.send(packet).unwrap();
        assert!(worker.join().unwrap().is_ok());assert_eq!(calls.load(Ordering::SeqCst),0);
        assert!(String::from_utf8_lossy(&view.0.lock().unwrap()).contains("stopped"));drop(tx);
      }
    }
    #[test]fn duplicate_open_stops_existing_owner_and_is_refused(){
      let(tx,rx)=mpsc::channel();let sink=Sink::default();let view=sink.clone();let calls=Arc::new(AtomicUsize::new(0));let n=calls.clone();
      let worker=std::thread::spawn(move||run_control(io::BufReader::new(Feed{rx,current:Cursor::new(vec![])}),sink,|_,stop|Ok(Fake{stop,ready:AtomicBool::new(false),finished:AtomicBool::new(false),calls:n})));
      tx.send(format!("{}\n",open()).into_bytes()).unwrap();wait(||String::from_utf8_lossy(&view.0.lock().unwrap()).contains("ready"));
      tx.send(format!("{}\n",open()).into_bytes()).unwrap();let result=worker.join().unwrap();assert!(result.unwrap_err().contains("duplicate"));assert_eq!(calls.load(Ordering::SeqCst),0);drop(tx);
    }
}
