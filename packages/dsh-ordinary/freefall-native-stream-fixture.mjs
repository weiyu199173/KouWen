// Local synthetic upstream only. Actual startScopedFreefallProvider HTTP
// transport is used by the unmodified original Freefall provider/Brain.
import {Readable} from 'node:stream'
import {startScopedFreefallProvider} from './freefall-official-stream.mjs'
const owner={},endpoint='https://api.deepseek.com/chat/completions'
const credentials={describe(){},resolve(){throw Error('no real key')}}
const auth={routeKind:()=> 'api-key',candidates:()=>[{kind:'api-key',endpoint,reference:'fixture',configured:async()=>true}],
 async authorize(){return {kind:'api-key',endpoint,reference:'fixture',headers:{authorization:'Bearer fictional-provider-secret'}}}}
const ctx={get:n=>({credentials,deepseekAuth:auth})[n]}
let release;const wait=new Promise(r=>release=r);process.stdin.once('data',release);process.stdin.resume()
const h=await startScopedFreefallProvider(ctx,{owner,current:o=>o===owner,openUpstream:async(raw,headers,signal,current)=>{
 const p=JSON.parse(raw)
 if(p.model!=='deepseek-flash'||!p.messages.some(m=>Array.isArray(m.content)&&m.content.some(x=>x.type==='image_url'))||
    signal.aborted||!current()||headers.authorization!=='Bearer fictional-provider-secret')throw Error('not original protected visual planner')
 signal.addEventListener('abort',release,{once:true})
 const line=(content,finish_reason=null)=>'data: '+JSON.stringify({choices:[{delta:{content},finish_reason}]})+'\n\n'
 const stream=Readable.from((async function*(){
   yield Buffer.from(line('scroll 500 500 0 -120\n'))
   await wait
   if(!signal.aborted)yield Buffer.from(line('done "fictional finished"\n','stop')+'data: [DONE]\n\n')
 })())
 return {status:200,stream,current:()=>!signal.aborted&&current(),close(){stream.destroy()}}
}})
if(!h)throw Error('local fixture failed')
process.stdout.write(JSON.stringify({url:h.url,bearer:h.bearer})+'\n')
process.stdin.on('end',()=>{});process.on('SIGTERM',()=>{h.close();process.exit(0)})
