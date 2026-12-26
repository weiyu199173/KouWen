// Actual original model-carrier + private Unix provider lease. Every model
// and official credential response is fictional; no outside network.
import {writeFileSync} from 'node:fs'
import {join,basename} from 'node:path'
import {createHmac} from 'node:crypto'
import {Readable} from 'node:stream'
import {startIndependentRootModelCarrier} from './root-model-carrier.mjs'
import {startFreefallProviderCarrier} from './freefall-provider-carrier.mjs'
import {startScopedFreefallProvider} from './freefall-official-stream.mjs'
if(process.argv.length!==3)throw Error('fixture only')
const root=process.argv[2],secret='a'.repeat(64),endpoint='https://api.deepseek.com/chat/completions'
const mac=x=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(x)).digest('hex')
const defs={currentSelection:()=>({provider:'fixture',model:'fixture-model',reasoningEffort:'off'})}
const llm={async prepareCall(choice){return {config:choice,async *stream(){
 yield {type:'text-delta',index:0,text:'{"kind":"visual","goal":"fictional original desktop task"}'}
 yield {type:'finish',reason:{kind:'stop'}}
}}}}
const credentials={describe(){},resolve(){throw Error('no key outside fixture')}}
const auth={routeKind:()=> 'api-key',candidates:()=>[{kind:'api-key',endpoint,reference:'fake-reference',configured:async()=>true}],
 async authorize(){return {kind:'api-key',endpoint,reference:'fake-reference',headers:{authorization:'Bearer fictional-provider-secret'}}}}
const ctx={get:n=>({agentDefaultModel:defs,llm,credentials,deepseekAuth:auth})[n]}
writeFileSync(join(root,'ordinary-ready.json'),JSON.stringify({kind:'ordinary-ready',proof:mac(['kouwen-ordinary-ready-v1',basename(root)])}),{mode:0o600,flag:'wx'})
const m=startIndependentRootModelCarrier(ctx,{root,secret,ownerCurrent:()=>true})
if(!m)throw Error('fixture model unavailable')
const c=startFreefallProviderCarrier(ctx,{root,secret,ownerCurrent:()=>true,claimSession:r=>m.claimFreefallDesktopSession(r),
 makeProvider:(ctx,opts)=>startScopedFreefallProvider(ctx,{...opts,openUpstream:async(body,headers,signal,current)=>{
  if(headers.authorization!=='Bearer fictional-provider-secret'||signal.aborted||!current()||JSON.parse(body).model!=='deepseek-flash')throw Error('invalid fixture route')
  const stream=Readable.from([Buffer.from('data: {"choices":[{"delta":{"content":"say fictional test\\n"}}]}\n\n'),Buffer.from('data: {"choices":[{"delta":{"content":"done\\n"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')])
  return {status:200,stream,current:()=>!signal.aborted&&current(),close(){stream.destroy()}}
 }})})
if(!c)throw Error('fixture carrier unavailable')
const timer=setInterval(()=>{m.poll();c.poll()},20)
function stop(){clearInterval(timer);c.close();m.close();process.exit(0)}
process.on('SIGTERM',stop);process.on('SIGINT',stop)
