import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdtempSync,rmSync,writeFileSync,readFileSync,existsSync,unlinkSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {createHash,createHmac} from 'node:crypto'
import {Readable} from 'node:stream'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {startSpeechVoiceIntent} from './freefall-speech-intent.mjs'
const sha=s=>createHash('sha256').update(s).digest('hex')
const secret='a'.repeat(64),mac=x=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(x)).digest('hex')
const write=(path,obj)=>writeFileSync(path,JSON.stringify(obj),{mode:0o600})
const read=path=>JSON.parse(readFileSync(path,'utf8'))
const wait=(fn,ms=3000)=>new Promise((resolve,reject)=>{const start=Date.now(),t=setInterval(()=>{try{const result=fn();if(result){clearInterval(t);resolve(result)}else if(Date.now()-start>ms){clearInterval(t);reject(Error('fixture timeout'))}}catch(e){clearInterval(t);reject(e)}},10)})
function req(g,goal,clean,decisionNonce='b'.repeat(64),phase='partial'){
 const r={kind:phase==='final'?'speech-voice-decision-final-request':'speech-voice-decision-request',decisionNonce,nonce:g.nonce,requestId:g.requestId,epoch:g.epoch,ordinal:g.ordinal,frames:g.frames,
    audioHash:g.audioHash,goalHash:goal,cleanedHash:clean}
 return {...r,mac:mac(['kouwen-speech-voice-decision-request-v1',...Object.values(r)])}
}
for(const phase of ['partial','final'])test(`original actual ${phase} VoicePipeline decision, current signed speech, one text-only official stream, owner revoke`,{skip:!process.env.KOUWEN_FREEFALL_SOURCE},async()=>{
 const root=mkdtempSync(join(tmpdir(),'kw-original-speech-decision-'))
 const requestPath=join(root,'speech-voice-decision-request.json'),readyPath=join(root,'speech-voice-decision-ready.json'),resultPath=join(root,'speech-voice-decision-result.json')
 const g={nonce:'c'.repeat(64),requestId:'d'.repeat(24),epoch:18,ordinal:2,frames:51,audioHash:sha('fictional actual prefix wave'),expiresAtMs:Date.now()+20000}
 const raw='Inspect the fictional application toolbar';let live=true,p={g,goalHash:sha(raw),proof:()=>live},opened=0
 const endpoint='https://api.deepseek.com/chat/completions',credentials={describe(){},resolve(){throw Error('no real credentials')}}
 const auth={routeKind:()=> 'api-key',candidates:()=>[{kind:'api-key',endpoint,reference:'fixture',configured:async()=>true}],
   async authorize(request,signal){assert.equal(request.destination.url,endpoint);assert.equal(signal.aborted,false);return {kind:'api-key',endpoint,reference:'fixture',headers:{authorization:'Bearer synthetic-only'}}}}
 const ctx={get:n=>({credentials,deepseekAuth:auth})[n]}
 const carrier=startSpeechVoiceIntent(ctx,{root,secret,ownerCurrent:()=>live,currentPreview:()=>phase==='partial'?p:null,currentFinal:()=>phase==='final'?p:null,
   openUpstream:async(rawBody,headers,signal,current)=>{
    opened++;assert.equal(headers.authorization,'Bearer synthetic-only');assert.equal(current(),true)
    const body=JSON.parse(rawBody),q=JSON.parse(body.messages[1].content)
    assert.equal(q.text,raw);assert.deepEqual(q.questions.map(x=>x.name),phase==='partial'?['addressed_to_agent','intent_complete']:['addressed_to_agent'])
    const result=JSON.stringify({answers:q.questions.map(x=>({name:x.name,type:'predicate',probability:.9}))})
    const line='data: '+JSON.stringify({choices:[{delta:{content:result},finish_reason:'stop'}]})+'\n\ndata: [DONE]\n\n'
    const stream=Readable.from([Buffer.from(line)])
    return {status:200,stream,current:()=>!signal.aborted&&current(),close(){stream.destroy()}}
   }})
 const timer=setInterval(()=>carrier.poll(),10);let child
 try{
  write(requestPath,req(g,sha('wrong actual provider raw text'),sha(raw),'b'.repeat(64),phase))
  await new Promise(r=>setTimeout(r,40));assert.equal(existsSync(readyPath),false);assert.equal(opened,0)
  unlinkSync(requestPath);const r=req(g,sha(raw),sha(raw),'e'.repeat(64),phase);write(requestPath,r)
  const ready=await wait(()=>existsSync(readyPath)&&read(readyPath))
  assert.equal(ready.proof,mac(['kouwen-speech-voice-decision-ready-v1',r.decisionNonce,ready.url,ready.bearer]))
  const bad=await fetch(ready.url+'/chat/completions',{method:'POST',headers:{authorization:'Bearer '+ready.bearer,'content-type':'application/json'},
    body:JSON.stringify({model:'deepseek-flash',messages:[{role:'system',content:'arbitrary unrelated prompt'},{role:'user',content:'arbitrary unrelated text'}],
      stream:true,max_tokens:800,temperature:.2,stream_options:{include_usage:true},thinking:{type:'disabled'}})})
  assert.equal(bad.status,400);assert.equal(opened,0)
  child=spawn(process.env.KOUWEN_FREEFALL_PYTHON||'python3',['-B',...(process.env.KOUWEN_FREEFALL_DEPS?['-S']:[]),'-c',`
import asyncio,json,sys
from freefall.audio.voice import VoicePipeline
from freefall.decide.structured import StructuredDecider
from freefall.providers.deepseek import DeepSeekProvider
from freefall.providers._http import aclose_all
async def run():
 x=json.load(sys.stdin);d=StructuredDecider(DeepSeekProvider('deepseek-flash',x['bearer'],x['url']))
 p=VoicePipeline(stt=None,decider=d)
 v,_=await p._addressed(x['raw'],partial=x['phase']=='partial')
 assert v==.9 and v>=p.act_threshold
 await aclose_all()
 print('original-voice-intent-accepted',flush=True)
asyncio.run(run())
`],{env:{PATH:process.env.PATH,PYTHONPATH:[process.env.KOUWEN_FREEFALL_DEPS,process.env.KOUWEN_FREEFALL_SOURCE+'/src'].filter(Boolean).join(':')},stdio:['pipe','pipe','pipe']})
  let out='',err='';child.stdout.on('data',b=>out+=b);child.stderr.on('data',b=>err+=b);child.stdin.end(JSON.stringify({...ready,raw,phase}))
  const [code]=await once(child,'exit');assert.equal(code,0,err);assert.match(out,/original-voice-intent-accepted/)
  const result=await wait(()=>existsSync(resultPath)&&read(resultPath))
  assert.equal(result.proof,mac(['kouwen-speech-voice-decision-result-v1',r.decisionNonce]));assert.equal(opened,1)
  live=false;await wait(()=>!existsSync(readyPath)&&!existsSync(resultPath))
 }finally{clearInterval(timer);carrier.close();if(child&&child.exitCode===null)child.kill();rmSync(root,{recursive:true,force:true})}
})

