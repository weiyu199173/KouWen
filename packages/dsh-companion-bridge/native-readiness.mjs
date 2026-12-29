// Only before any signed positive provider witness exists, retry public
// readiness. After publication a configuration change still retires this
// entire lane; no new grant/credential/media capability is created here.
export function createNativeReadiness({probe,publish,retire,delay=2000,maxAttempts=30}){
  let started=false,committed=false,closed=false,timer=null,active=null,attempts=0
  function clear(){
    if(timer!==null){clearTimeout(timer);timer=null}
    active?.abort();active=null
  }
  function stop(){if(closed)return;closed=true;clear();retire()}
  function schedule(){
    if(closed||committed||!started||timer!==null||attempts>=maxAttempts)return
    timer=setTimeout(()=>{timer=null;void run()},delay)
  }
  async function run(){
    if(closed||committed||active||!started)return
    const c=active=new AbortController();attempts++
    try{
      const value=await probe(c.signal)
      if(active!==c||c.signal.aborted||closed)return
      // Synchronous publish checks the current verified provider again.
      publish(value);committed=true
    }catch{
      if(active===c&&!closed&&!committed)schedule()
    }finally{if(active===c)active=null}
  }
  return Object.freeze({
    start(){if(!closed&&!started){started=true;void run()}},
    changed(){
      if(closed)return
      if(committed){stop();return}
      clear();attempts=0;schedule()
    },
    close:stop,
    committed:()=>committed
  })
}
