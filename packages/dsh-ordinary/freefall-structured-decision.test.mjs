import assert from 'node:assert/strict'
import {Readable} from 'node:stream'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import test from 'node:test'
import {startScopedFreefallProvider} from './freefall-official-stream.mjs'

test('actual original structured model via scoped SSE: voice, target, step, risk and malformed risk response', {skip:!process.env.KOUWEN_FREEFALL_SOURCE}, async()=>{
let opened=0,authorized=0,external=0,seen=[],owner={},current=true
const endpoint='https://api.deepseek.com/chat/completions'
const auth={routeKind:()=> 'api-key',candidates:()=>[{kind:'api-key',endpoint,reference:'fixture',configured:async()=>true}],async authorize(request,signal){assert.equal(request.destination.url,endpoint);assert.equal(signal.aborted,false);authorized++;return {kind:'api-key',endpoint,reference:'fixture',headers:{authorization:'Bearer fictional-secret'}}}}
const credentials={describe(){},resolve(){throw Error('never export actual key')}};const ctx={get:n=>({deepseekAuth:auth,credentials})[n]}
const h=await startScopedFreefallProvider(ctx,{owner,current:o=>o===owner&&current,openUpstream:async(raw,headers,signal,live)=>{
 assert.equal(headers.authorization,'Bearer fictional-secret');assert.equal(live(),true)
 const p=JSON.parse(raw);assert.equal(p.model,'deepseek-flash');assert.equal(p.stream,true);assert.equal(p.thinking.type,'disabled');assert.equal(p.temperature,.2);assert.equal(p.max_tokens,800);
 const part=p.messages.at(-1).content,images=Array.isArray(part)?part.filter(x=>x.type==='image_url'):[],s=Array.isArray(part)?part.find(x=>x.type==='text').text:part
 const request=JSON.parse(s);assert.ok(Array.isArray(request.questions));const q=request.questions.map(x=>x.name)
 let answers=request.questions.map(x=>x.type==='predicate'?{name:x.name,type:x.type,probability:.82}:x.type==='choice'?{name:x.name,type:x.type,choice:x.options[1],probabilities:Object.fromEntries(x.options.map((v,i)=>[v,i===1?.85:.15]))}:{name:x.name,type:x.type,score:request.text.includes('fixture high')?4:0.4})
 if(request.text.includes('fixture malformed'))answers=[{name:'invalid',type:'score',score:99}]
 const line=(content,reason=null)=>'data: '+JSON.stringify({choices:[{delta:{content},finish_reason:reason}]})+'\n\n'
 const result=JSON.stringify({answers});opened++;seen.push({questions:q,images:images.length})
 const midpoint=Math.floor(result.length/2),stream=Readable.from((async function*(){yield Buffer.from(line(result.slice(0,midpoint)));await new Promise(r=>setTimeout(r,5));yield Buffer.from(line(result.slice(midpoint),'stop')+'data: [DONE]\n\n')})())
 return {status:200,stream,current:()=>live()&&!signal.aborted,close(){stream.destroy()}}
}})
assert.ok(h)
const child=spawn(process.env.KOUWEN_FREEFALL_PYTHON||'python3',['-B',...(process.env.KOUWEN_FREEFALL_DEPS?['-S']:[]),'-c',`
import asyncio,json,os,sys,io
from PIL import Image
from freefall.config import Config
from freefall.decide import get_decider
from freefall.decide.base import addressed_to_agent,target,step_done,risk,MalformedDecision
from freefall.decide.structured import StructuredDecider
from freefall.safety.gate import SafetyGate
from freefall.commands import parse_line
from freefall.types import Frame
from freefall.providers._http import aclose_all
from freefall.audio.voice import VoicePipeline
async def main():
    args=json.load(sys.stdin);os.environ['KOUWEN_SYNTH_FAST_DECIDER_LOCAL_TOKEN']=args['bearer']
    spec='structured:deepseek:deepseek-flash'
    cfg=Config(provider='deepseek:deepseek-flash',decider=spec,base_urls={'deepseek':args['url']},key_envs={'deepseek':['KOUWEN_SYNTH_FAST_DECIDER_LOCAL_TOKEN']})
    decider=get_decider(cfg.decider,cfg)
    assert type(decider) is StructuredDecider and decider.name==spec
    img=io.BytesIO();Image.new('RGB',(8,8),(20,40,70)).save(img,'JPEG')
    frame=Frame(img.getvalue(),8,8,1)
    result=await decider.decide([addressed_to_agent(),target(['first','second']),step_done(),risk()],text='fictional training scene',images=[frame])
    assert (result[0].probability,result[1].choice,result[2].probability,result[3].score)==(.82,'second',.82,.4)
    assert all(x.backend==spec for x in result)
    # Actual upstream voice pipeline's native addressed/complete check.
    voice=VoicePipeline(stt=None,decider=decider)
    p,elapsed=await voice._addressed('fictional complete request to inspect sample',partial=True)
    assert p==.82 and elapsed>0
    # Actual upstream physical-risk classifier uses same model Decider.
    gate=SafetyGate(decider)
    cmd=parse_line('click 3 4',width=8,height=8)
    score,_,backend=await gate.risk(cmd,frame,'fixture high')
    assert score==1 and backend==spec, (score,backend)
    score,_,backend=await gate.risk(cmd,frame,'fixture malformed')
    assert score is None and 'malformed reply' in backend, (score,backend)
    await aclose_all()
    print('structured_original_decisions_voice_risk_malformed_ok',flush=True)
asyncio.run(main())
`],{env:{PATH:process.env.PATH,PYTHONPATH:[process.env.KOUWEN_FREEFALL_DEPS,process.env.KOUWEN_FREEFALL_SOURCE+'/src'].filter(Boolean).join(':')},stdio:['pipe','pipe','pipe']})
let output='',errors='';child.stdout.on('data',x=>output+=x);child.stderr.on('data',x=>errors+=x)
child.stdin.end(JSON.stringify({bearer:h.bearer,url:h.url}))
try {const [code]=await once(child,'exit');assert.equal(code,0,errors);assert.match(output,/structured_original_decisions_voice_risk_malformed_ok/);assert.equal(opened,4);assert.equal(authorized,4);assert.equal(external,0);assert.deepEqual(seen,[{questions:['addressed_to_agent','target','step_done','risk'],images:1},{questions:['addressed_to_agent','intent_complete'],images:0},{questions:['risk'],images:1},{questions:['risk'],images:1}])}
finally{current=false;h.close();if(child.exitCode===null)child.kill()}
})
