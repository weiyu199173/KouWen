import assert from 'node:assert/strict'
import test from 'node:test'
import {Readable} from 'node:stream'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {checkedFreefallDeepSeekPayload,startScopedFreefallProvider} from './freefall-official-stream.mjs'

const jpeg=Buffer.from([255,216,255,217]).toString('base64')
const payload=()=>({model:'deepseek-flash',messages:[{role:'system',content:'fictional original task prompt'},{role:'user',content:[{type:'image_url',image_url:{url:'data:image/jpeg;base64,'+jpeg}},{type:'text',text:'fictional current input'}]}],stream:true,max_tokens:800,temperature:.2,stream_options:{include_usage:true},thinking:{type:'disabled'}})
const b=x=>Buffer.from(JSON.stringify(x))
function fixture(){
 let resolves=0,active=true,external=0,retired=false,opened=0
 const endpoint='https://api.deepseek.com/chat/completions',owner={},cred={describe(){},resolve(){throw Error('no exported key')}}
 const auth={routeKind:()=> 'api-key',candidates:()=>[{kind:'api-key',endpoint,reference:'fixture-reference',configured:async()=>true}],
   async authorize(request,signal){resolves++;assert.equal(request.destination.url,endpoint);assert.equal(signal.aborted,false);return {kind:'api-key',endpoint,reference:'fixture-reference',headers:{authorization:'Bearer fictional-provider-secret'}}}}
 const ctx={get:name=>({deepseekAuth:auth,credentials:cred})[name]}
 let released;const hold=new Promise(r=>released=r)
 const first='data: '+JSON.stringify({choices:[{delta:{content:'say fictional part one\n'}}]})+'\n\n'
 const last='data: '+JSON.stringify({choices:[{delta:{content:'done\n'},finish_reason:'stop'}],usage:{prompt_tokens:12,completion_tokens:4}})+'\n\ndata: [DONE]\n\n'
 async function openUpstream(raw,headers,signal,current){
  opened++;assert.equal(headers.authorization,'Bearer fictional-provider-secret');assert.equal(current(),true)
  assert.equal(JSON.parse(raw).model,'deepseek-flash');assert.equal(JSON.parse(raw).stream,true)
  signal.addEventListener('abort',()=>{retired=true;released()},{once:true})
  const stream=Readable.from((async function*(){yield Buffer.from(first);await hold;if(!signal.aborted)yield Buffer.from(last)})())
  return {status:200,stream,current:()=>!signal.aborted&&current(),close(){stream.destroy()}}
 }
 return {ctx,owner,current:o=>o===owner&&active,openUpstream,release:released,retire:()=>{active=false},counts:()=>({resolves,opened,external,retired}),first,last}
}

test('exact upstream payload and canonical inline JPEG, no other provider/tools/file URL',()=>{
 const p=payload();assert.equal(checkedFreefallDeepSeekPayload(b(p)),JSON.stringify(p))
 for(const q of [{...p,model:'another-provider'},{...p,tools:[]},{...p,stream:false},{...p,thinking:{type:'enabled'}},
   {...p,messages:[{role:'user',content:[{type:'image_url',image_url:{url:'https://example.invalid/secret'}}]}]}])
  assert.equal(checkedFreefallDeepSeekPayload(b(q)),null)
})
test('actual local HTTP streams first original text before last token, authenticates owner, cancels on task retirement',async()=>{
 const f=fixture();const h=await startScopedFreefallProvider(f.ctx,f);assert.ok(h);assert.equal(f.counts().resolves,0)
 const u=h.url+'/chat/completions',headers={'content-type':'application/json',authorization:'Bearer '+h.bearer}
 try{
  assert.equal((await fetch(h.url+'/',{method:'HEAD'})).status,204)
  assert.equal((await fetch(u,{method:'POST',headers:{...headers,authorization:'Bearer '+'a'.repeat(64)},body:JSON.stringify(payload())})).status,401)
  assert.equal((await fetch(u,{method:'POST',headers,body:JSON.stringify({...payload(),model:'other'})})).status,400)
  assert.deepEqual(f.counts(),{resolves:0,opened:0,external:0,retired:false})
  const res=await fetch(u,{method:'POST',headers,body:JSON.stringify(payload())})
  assert.equal(res.status,200)
  const reader=res.body.getReader(),first=await reader.read()
  assert.equal(Buffer.from(first.value).toString(),f.first);assert.equal(first.done,false)
  f.release()
  const second=await reader.read();assert.equal(Buffer.from(second.value).toString(),f.last)
  assert.equal((await reader.read()).done,true)
  assert.equal(f.counts().opened,1);assert.equal(f.counts().external,0)
 }finally{h.close()}
 const g=fixture(),j=await startScopedFreefallProvider(g.ctx,g);assert.ok(j)
 try{
  const r=await fetch(j.url+'/chat/completions',{method:'POST',headers:{...headers,authorization:'Bearer '+j.bearer},body:JSON.stringify(payload())})
  const reader=r.body.getReader();assert.equal(Buffer.from((await reader.read()).value).toString(),g.first)
  g.retire()
  await assert.rejects(reader.read())
  assert.equal(g.counts().retired,true);assert.equal(g.counts().opened,1)
 }finally{j.close()}
})

test('actual original pinned Freefall Python DeepSeekProvider consumes the private SSE incrementally',{skip:!process.env.KOUWEN_FREEFALL_SOURCE},async()=>{
 const f=fixture(),h=await startScopedFreefallProvider(f.ctx,f);assert.ok(h)
 const child=spawn('python3',['-B',...(process.env.KOUWEN_FREEFALL_DEPS?['-S']:[]),'-c',`
import asyncio,json,sys
from freefall.providers.deepseek import DeepSeekProvider
from freefall.types import Message
from freefall.providers._http import aclose_all
async def main():
 args=json.load(sys.stdin)
 p=DeepSeekProvider("deepseek-flash",args["bearer"],args["url"])
 assert p.coordinate_space == "norm1000"
 chunks=[]
 async for text in p.stream([Message("system","fictional original prompt"),Message("user","fictional input")]):
  chunks.append(text)
  print("first" if len(chunks)==1 else "second",flush=True)
 assert chunks==["say fictional part one\\n","done\\n"]
 assert p.timing.output_tokens==4 and p.timing.input_tokens==12
 await aclose_all()
 print("official_original_done",flush=True)
asyncio.run(main())
`],{env:{PATH:process.env.PATH,PYTHONPATH:[process.env.KOUWEN_FREEFALL_DEPS,process.env.KOUWEN_FREEFALL_SOURCE+'/src'].filter(Boolean).join(':')},stdio:['pipe','pipe','pipe']})
 let output='',errors=''
 child.stdout.on('data',x=>{output+=x;if(output.includes('first'))f.release()})
 child.stderr.on('data',x=>{errors+=x})
 child.stdin.end(JSON.stringify({bearer:h.bearer,url:h.url}))
 try{const [code]=await once(child,'exit');assert.equal(code,0,errors);assert.match(output,/first\s+second\s+official_original_done/);assert.equal(f.counts().opened,1);assert.equal(f.counts().external,0)}
 finally{h.close();if(child.exitCode===null)child.kill()}
})
