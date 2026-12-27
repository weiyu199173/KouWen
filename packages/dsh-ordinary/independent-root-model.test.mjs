import assert from 'node:assert/strict'
import test from 'node:test'
import {createIndependentRootModel,ROOT_SYSTEM} from './independent-root-model.mjs'
const payload=()=>({text:'虚构当前用户消息',history:[],task:null})
function fixture({chunks,prepareHook}={}){
  const owner={},ac=new AbortController(),input={requestId:'a'.repeat(24),payload:payload()}
  let permitted=true,current=true,route={provider:'configured',model:'actual-choice',reasoningEffort:'high'},calls=[],prepare=[]
  const defaults={currentSelection:()=>({...route})}
  const llm={async prepareCall(selection,signal){
    assert.equal(signal.aborted,false);prepare.push(selection)
    await prepareHook?.(()=>{route={...route,model:'new-choice'}})
    return {config:{...selection,maxTokens:4096},async *stream(options){
      calls.push(options)
      if(chunks){yield*chunks(()=>{current=false});return}
      yield {type:'block-start',index:0,blockType:'reasoning'}
      yield {type:'reasoning-delta',index:0,text:'not forwarded'}
      yield {type:'block-end',index:0,block:{type:'reasoning',text:'not forwarded'}}
      yield {type:'text-delta',index:1,text:'{"kind":"reply","message":"虚构回答"}'}
      yield {type:'finish',reason:{kind:'stop'}}
    }}
  }}
  const ctx={get:n=>({llm,agentDefaultModel:defaults})[n]}
  const adapter=createIndependentRootModel(ctx,{owner,verifyCurrentInput:r=>permitted&&r===input,current:r=>current&&r===input})
  assert.ok(adapter)
  return {owner,input,adapter,ac,calls,prepare,allow:v=>permitted=v,current:v=>current=v}
}
test('one selected original model call, no session, no tool, provider defaults unchanged',async()=>{
  const f=fixture()
  const r=await f.adapter.run(f.owner,f.input,f.ac.signal)
  assert.deepEqual(r,{kind:'root-model-text',status:'completed',text:'{"kind":"reply","message":"虚构回答"}'})
  assert.deepEqual(f.prepare,[{provider:'configured',model:'actual-choice',reasoningEffort:'high'}])
  const q=f.calls[0];assert.equal(q.provider,'configured');assert.equal(q.model,'actual-choice');assert.equal(q.reasoningEffort,'high');assert.equal(q.maxTokens,4096)
  assert.equal(q.sessionId,undefined);assert.equal(q.agent,undefined);assert.equal(q.system,ROOT_SYSTEM);assert.deepEqual(q.tools,[])
  assert.deepEqual(JSON.parse(q.messages[0].content[0].text),f.input.payload)
  assert.equal(await f.adapter.run(f.owner,f.input,f.ac.signal).then(x=>x.status),'not_admitted')
  assert.equal(f.calls.length,1)
})
test('no owner/authorization or extra payload fields means no provider metadata or stream',async()=>{
  const f=fixture()
  assert.equal((await f.adapter.run({},f.input,f.ac.signal)).status,'not_admitted')
  f.allow(false);assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'not_admitted')
  f.allow(true);f.input.payload.notes=['not requested'];assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'not_admitted')
  assert.equal(f.prepare.length,0);assert.equal(f.calls.length,0)
})
test('route change after prepare never dispatches or retries',async()=>{
  const f=fixture({prepareHook:change=>change()})
  assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'unknown')
  assert.equal(f.calls.length,0)
  assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'not_admitted')
  assert.equal(f.prepare.length,1)
})
test('stale input during stream, tool output, missing or non-stop terminal never reaches Host',async()=>{
  for(const [index,chunks] of [
    async function*(retire){yield {type:'text-delta',index:0,text:'old'};retire();yield {type:'finish',reason:{kind:'stop'}}},
    async function*(){yield {type:'block-start',index:0,blockType:'tool-call'};yield {type:'finish',reason:{kind:'stop'}}},
    async function*(){yield {type:'text-delta',index:0,text:'partial'}},
    async function*(){yield {type:'text-delta',index:0,text:'partial'};yield {type:'finish',reason:{kind:'max-tokens'}}}
  ].entries()){
    const f=fixture({chunks});assert.deepEqual(await f.adapter.run(f.owner,f.input,f.ac.signal),{kind:'root-model-text',status:index===3?'provider_output_cap':'unknown'})
    assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'not_admitted');assert.equal(f.calls.length,1)
  }
})

test('close immediately aborts in-flight original preparation and never dispatches afterward',async()=>{
  let release,entered
  const atPrepare=new Promise(r=>entered=r),held=new Promise(r=>release=r)
  const f=fixture({prepareHook:async()=>{entered();await held}})
  const inFlight=f.adapter.run(f.owner,f.input,f.ac.signal)
  await atPrepare;f.adapter.close();release()
  assert.equal((await inFlight).status,'unknown');assert.equal(f.calls.length,0)
})

test('root provider declares work capability and preserves a contextual work proposal without a second model or tools',async()=>{
  // This is the original model contract with synthetic completions, not
  // a claim that a real model has already semantically classified these.
  const examples=[
    {text:'解释为什么月亮有不同形状',reply:{kind:'reply',message:'虚构常识解释'}},
    {text:'那明天的情况呢？',history:[{role:'user',text:'请了解虚构地点星湾的情况'}],
     reply:{kind:'delegate',goal:'根据公开最新资料查证虚构地点星湾明天的相关情况'}},
    {text:'请在本次获准工作区完成虚构构建并核对结果',reply:{kind:'delegate',goal:'在本次获准工作区完成虚构构建并核对真实结果'}},
    {text:'上一件工作不用继续了，给我解释什么是质数',reply:{kind:'reply',message:'虚构普通知识答复'}}
  ];
  for(const e of examples){
    const f=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:JSON.stringify(e.reply)};yield {type:'finish',reason:{kind:'stop'}}}})
    f.input.payload.text=e.text;f.input.payload.history=e.history??[];
    const result=await f.adapter.run(f.owner,f.input,f.ac.signal)
    assert.deepEqual(JSON.parse(result.text),e.reply);
    const q=f.calls[0];
    assert.match(q.system,/real separate work capability/);
    assert.match(q.system,/current, changing or externally held facts/);
    assert.match(q.system,/self-contained goal/);
    assert.match(q.system,/Do not delegate those unnecessarily/);
    assert.match(q.system,/does NOT mean KouWen cannot seek fresh information/);
    assert.match(q.system,/separate actual authorization/);
    assert.deepEqual(JSON.parse(q.messages[0].content[0].text),f.input.payload);
    assert.equal(q.sessionId,undefined);assert.deepEqual(q.tools,[]);assert.equal(f.calls.length,1);
  }
});

test('actual prepared context chooses complete recent dialogue pairs, no configured output override',async()=>{
 const {fitRootContext}=await import('./independent-root-model.mjs')
 const p={text:'fictional actual user input',task:{goal:'selected work',state:'active'},history:Array.from({length:14},(_,i)=>({role:i%2?'assistant':'user',text:'fictional '+i+' '+('a'.repeat(1500))}))}
 const payload=JSON.stringify(p),system='fictional original system'
 // Shape fixture uses an explicit estimator; production uses the real
 // official ctx.tokenMeter. Provider configuration remains untouched.
 const meter={estimateMessage:m=>m.content[0].text.length/4}
 const config=Object.freeze({maxTokens:4096,provider:'fictional',model:'fictional'})
 const original={context:{contextWindow:3000},config}
 const fit=fitRootContext(payload,system,original,meter)
 assert.ok(fit);const q=JSON.parse(fit.payload)
 assert.equal(q.text,p.text);assert.deepEqual(q.task,p.task);assert.equal(q.historyOmitted,true)
 assert.ok(q.history.length<p.history.length&&q.history.length%2===0)
 assert.deepEqual(q.history,p.history.slice(-q.history.length));assert.equal(config.maxTokens,4096)
 assert.equal(fitRootContext(payload,system,{...original,context:{contextWindow:1000000}},meter).payload,payload)
 assert.equal(fitRootContext(payload,system,original,null).payload,payload)
 assert.equal(fitRootContext(payload,system,{...original,context:{contextWindow:1}},meter),null)
})


test('actual official failure code maps to fixed no-content status; single full JSON fence is canonicalized',async()=>{
 for(const [code,status] of [['RATE_LIMIT','provider_rate_limit'],['AUTH','provider_auth'],['ACCOUNT_QUOTA','provider_quota'],['TRANSPORT','provider_transport'],['INVALID_CONFIG','provider_configuration']]){
   const f=fixture({chunks:async function*(){yield {type:'finish',reason:{kind:'error',failure:{code,message:'fictional private value not propagated'}}}}})
   assert.deepEqual(await f.adapter.run(f.owner,f.input,f.ac.signal),{kind:'root-model-text',status})
   assert.equal(f.calls.length,1)
 }
 const x=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:'```json\n{"kind":"web_lookup","query":"fictional public topic"}\n```'};yield {type:'finish',reason:{kind:'stop'}}}})
 x.input.payload.capabilities={publicWeb:true,visual:false}
 assert.deepEqual(JSON.parse((await x.adapter.run(x.owner,x.input,x.ac.signal)).text),{kind:'web_lookup',query:'fictional public topic'})
 const y=fixture({prepareHook:()=>{throw Object.assign(Error('fictional config body'),{code:'NO_ADAPTER'})}})
 assert.deepEqual(await y.adapter.run(y.owner,y.input,y.ac.signal),{kind:'root-model-text',status:'provider_configuration'})
 assert.equal(y.calls.length,0)
})

test('historical unknown distinguishes fresh independent desktop candidate from blocked physical release',async()=>{
 for(const state of ['recoverable','blocked']){
   const p=state==='recoverable'?{kind:'visual',goal:'fictional distinct desktop operation'}:
     {kind:'clarify',message:'fictional prior release must be established'};
   const f=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:JSON.stringify(p)};yield {type:'finish',reason:{kind:'stop'}}}})
   f.input.payload.task={goal:'fictional old desktop operation',state:'unknown'}
   f.input.payload.capabilities={publicWeb:true,visual:state==='recoverable'}
   f.input.payload.visualState=state
   const r=await f.adapter.run(f.owner,f.input,f.ac.signal);
   assert.deepEqual(JSON.parse(r.text),p);assert.equal(f.calls.length,1);assert.deepEqual(f.calls[0].tools,[])
   assert.match(f.calls[0].system,state==='recoverable'?/physical input\/permission was released.*fresh native scope is a candidate/:/blocked, not absent/)
   assert.match(f.calls[0].system,/do not.*(?:reroute|repeat)/i)
 }
 const malformed=fixture();malformed.input.payload.capabilities={publicWeb:false,visual:true};malformed.input.payload.visualState='blocked'
 assert.equal((await malformed.adapter.run(malformed.owner,malformed.input,malformed.ac.signal)).status,'not_admitted')
 assert.equal(malformed.calls.length,0);
})

test('a settled not-admitted desktop task is not presented to the actual root cognition as completed',async()=>{
 const f=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:'{"kind":"reply","message":"fictional no operation was sent"}'};yield {type:'finish',reason:{kind:'stop'}}}})
 f.input.payload.task={goal:'fictional desktop target',state:'not_admitted'}
 const r=await f.adapter.run(f.owner,f.input,f.ac.signal)
 assert.equal(r.status,'completed')
 assert.equal(JSON.parse(f.calls[0].messages[0].content[0].text).task.state,'not_admitted')
 assert.match(f.calls[0].system,/not_admitted.*requested computer action was not executed/)
})

test('parallel aliases are explicit current context, not guessed task identities or blanket Stop',async()=>{
 const f=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:'{"kind":"continue_parallel","target":"p2","goal":"fictional targeted follow-up"}'};yield {type:'finish',reason:{kind:'stop'}}}})
 f.input.payload.parallelTasks=[{target:'p1',goal:'fictional A',state:'active'},{target:'p2',goal:'fictional B',state:'completed'}]
 const r=await f.adapter.run(f.owner,f.input,f.ac.signal)
 assert.equal(r.status,'completed');assert.deepEqual(JSON.parse(r.text),{kind:'continue_parallel',target:'p2',goal:'fictional targeted follow-up'})
 assert.match(f.calls[0].system,/when several active tasks/i);assert.match(f.calls[0].system,/clarify which/i)
 assert.deepEqual(JSON.parse(f.calls[0].messages[0].content[0].text).parallelTasks,f.input.payload.parallelTasks)
 for(const tasks of [[{target:'p1',goal:'fictional A',state:'active'},{target:'p1',goal:'fictional B',state:'active'}],
   [{target:'invented-session',goal:'fictional',state:'active'}],[{target:'p1',goal:'fictional',state:'successful'}]]){
  const bad=fixture();bad.input.payload.parallelTasks=tasks
  assert.equal((await bad.adapter.run(bad.owner,bad.input,bad.ac.signal)).status,'not_admitted');assert.equal(bad.prepare.length,0)
 }
})

test('historical exact no-submit candidate permits an explicit new same-goal proposal, never a replay',async()=>{
 const p={kind:'visual',goal:'fictional same requested operation'}
 const f=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:JSON.stringify(p)};yield {type:'finish',reason:{kind:'stop'}}}})
 f.input.payload.text='fictional same requested operation';f.input.payload.task={goal:p.goal,state:'unknown'}
 f.input.payload.capabilities={publicWeb:true,visual:true};f.input.payload.visualState='recoverable_no_submit'
 const r=await f.adapter.run(f.owner,f.input,f.ac.signal)
 assert.deepEqual(JSON.parse(r.text),p);assert.deepEqual(f.calls[0].tools,[])
 assert.match(f.calls[0].system,/exact durable zero keyboard\/mouse submissions/)
 assert.match(f.calls[0].system,/explicitly asking to perform the same goal again/)
 assert.match(f.calls[0].system,/Never automatically retry/)
})

test('a genuinely missing user choice gets a concise complete clarification prompt, never output truncation',async()=>{
 const p={kind:'clarify',message:'你计划旅行几天？'}
 const f=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:JSON.stringify(p)};yield {type:'finish',reason:{kind:'stop'}}}})
 f.input.payload.text='虚构的旅行安排'
 const r=await f.adapter.run(f.owner,f.input,f.ac.signal)
 assert.deepEqual(JSON.parse(r.text),p)
 assert.match(f.calls[0].system,/one focused, natural and self-contained short question/)
 assert.match(f.calls[0].system,/Do not shorten by dropping a necessary question or choice/)
})

test('one complete malformed cognitive response can be repaired in the same authorized route before any work proposal exists',async()=>{
 let call=0
 const raw='fictional malformed output never re-disclosed'
 const f=fixture({chunks:async function*(){const response=call++===0?raw:'{"kind":"visual","goal":"fictional requested operation"}';yield {type:'text-delta',index:0,text:response};yield {type:'finish',reason:{kind:'stop'}}}})
 f.input.payload.capabilities={visual:true,publicWeb:false}
 const r=await f.adapter.run(f.owner,f.input,f.ac.signal)
 assert.deepEqual(r,{kind:'root-model-text',status:'completed',text:'{"kind":"visual","goal":"fictional requested operation"}'})
 assert.equal(f.calls.length,2);assert.equal(f.prepare.length,2);assert.deepEqual(f.prepare[0],f.prepare[1])
 for(const q of f.calls){assert.equal(q.sessionId,undefined);assert.deepEqual(q.tools,[]);assert.deepEqual(JSON.parse(q.messages[0].content[0].text),f.input.payload);assert.ok(!q.system.includes(raw))}
 assert.match(f.calls[1].system,/no work was dispatched/i)
 assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'not_admitted')
})

test('strict shape normalization and at most one correction, no raw diagnostics or forbidden authority repair',async()=>{
 const cases=[
  ['{"kind":"visual","goal":"fictional goal","message":"surplus"}','proposal_fields',2],
  ['{"kind":"desktop","goal":"fictional goal"}','proposal_kind',2],
  [String.raw`{"kind":"visual","goal":"first","go\u0061l":"second"}`,'proposal_duplicate_fields',2],
  ['{"kind":"visual","goal":null}','proposal_value',2],
  ['{"kind":"visual","goal":"fictional goal","credential":"fictional secret"}','proposal_fields',1],
  ['{"kind":"execute","tool":"fictional tool"}','proposal_kind',1],
  ['{"kind":"continue","goal":"fictional prior"}','proposal_task_context',1],
  ['{"kind":"continue_parallel","target":"p9","goal":"fictional"}','proposal_target',1],
 ]
 for(const [raw,status,calls] of cases){
  const f=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:raw};yield {type:'finish',reason:{kind:'stop'}}}})
  f.input.payload.capabilities={visual:true,publicWeb:false}
  const outcome=await f.adapter.run(f.owner,f.input,f.ac.signal)
  assert.deepEqual(outcome,{kind:'root-model-text',status});assert.equal(f.calls.length,calls,raw);assert.equal(f.prepare.length,calls)
  if(calls===2)assert.ok(!f.calls[1].system.includes(raw))
 }
 const denied=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:'{"kind":"visual","goal":"fictional unauthorized"}'};yield {type:'finish',reason:{kind:'stop'}}}})
 assert.equal((await denied.adapter.run(denied.owner,denied.input,denied.ac.signal)).status,'proposal_visual_unavailable')
 assert.equal(denied.calls.length,1)
})
test('a route change or current owner retirement cannot turn a malformed response into another request',async()=>{
 let prepares=0
 const f=fixture({prepareHook:change=>{if(++prepares===2)change()},chunks:async function*(){yield {type:'text-delta',index:0,text:'fictional malformed'};yield {type:'finish',reason:{kind:'stop'}}}})
 assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'unknown');assert.equal(f.prepare.length,2);assert.equal(f.calls.length,1)
 const x=fixture({chunks:async function*(retire){yield {type:'text-delta',index:0,text:'fictional malformed'};yield {type:'finish',reason:{kind:'stop'}};retire()}})
 assert.equal((await x.adapter.run(x.owner,x.input,x.ac.signal)).status,'unknown');assert.equal(x.prepare.length,1);assert.equal(x.calls.length,1)
})

test('ordinary root selects the advertised fast effort through the same-generation official configure callback only',async()=>{
 const owner={},input={requestId:'b'.repeat(24),payload:payload()},ac=new AbortController()
 const chosen={provider:'fictional',model:'configured',reasoningEffort:'high'},requests=[]
 const info=Object.freeze({provider:chosen.provider,id:chosen.model,reasoning:{efforts:[{id:'off'},{id:'low'},{id:'high'}],defaultEffort:'high'}})
 const llm={async prepareCall(config,signal,configure){
   const {provider,model,...controls}=config
   const selected=configure?configure(Object.freeze(controls),info):controls
   assert.equal(signal.aborted,false)
   return {config:{provider,model,...selected,maxTokens:4096},async *stream(q){
     requests.push(q);yield {type:'text-delta',index:0,text:'{"kind":"reply","message":"fictional reply"}'};yield {type:'finish',reason:{kind:'stop'}}
   }}
 }}
 const defaults={currentSelection:()=>({...chosen})},ctx={get:k=>({llm,agentDefaultModel:defaults})[k]}
 const adapter=createIndependentRootModel(ctx,{owner,verifyCurrentInput:r=>r===input,current:r=>r===input})
 assert.equal((await adapter.run(owner,input,ac.signal)).status,'completed')
 assert.equal(requests.length,1);assert.equal(requests[0].reasoningEffort,'off')
 assert.equal(requests[0].provider,chosen.provider);assert.equal(requests[0].model,chosen.model);assert.equal(requests[0].maxTokens,4096)
 assert.deepEqual(requests[0].tools,[]);assert.equal(chosen.reasoningEffort,'high')
})

test('fast root keeps an already low/disabled selection and never guesses unadvertised effort',async()=>{
 const {fastRootControls}=await import('./independent-root-model.mjs')
 const controls=Object.freeze({reasoningEffort:'high',maxTokens:1234,temperature:.4,stop:['fictional stop']})
 const info=efforts=>({reasoning:{efforts:efforts.map(id=>({id})),defaultEffort:'high'}})
 for(const [ids,expected] of [[['high','low'],'low'],[['high','minimal'],'minimal'],[['high','none'],'none'],[['high','off','low'],'off'],[['high','medium'],'high']]){
  assert.deepEqual(fastRootControls(controls,info(ids)),{...controls,reasoningEffort:expected})
 }
 assert.equal(fastRootControls(controls,{}),controls)
 assert.equal(fastRootControls(controls,info(['off','low'])),controls)
 const existing=Object.freeze({...controls,reasoningEffort:'low'})
 assert.equal(fastRootControls(existing,info(['off','low','high'])),existing)
 assert.equal(controls.reasoningEffort,'high')
 const noSelection=Object.freeze({maxTokens:555})
 assert.deepEqual(fastRootControls(noSelection,info(['high','off'])),{maxTokens:555,reasoningEffort:'off'})
})

test('explicit app-launch candidate and spoken reply are supported only with actual supplied root capability flags',async()=>{
 const response={kind:'visual',goal:'fictional explicit app goal',appLaunch:true}
 const make=()=>fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:JSON.stringify(response)};yield {type:'finish',reason:{kind:'stop'}}}})
 const denied=make();denied.input.payload.capabilities={visual:true,publicWeb:false}
 assert.equal((await denied.adapter.run(denied.owner,denied.input,denied.ac.signal)).status,'proposal_visual_unavailable')
 assert.equal(denied.calls.length,1)
 const allow=make();allow.input.payload.capabilities={visual:true,publicWeb:false};allow.input.payload.appLaunch=true;allow.input.payload.voiceReply=true
 assert.deepEqual(JSON.parse((await allow.adapter.run(allow.owner,allow.input,allow.ac.signal)).text),response)
 assert.match(allow.calls[0].system,/CURRENT user explicitly asks to open a normal installed desktop application/)
 assert.match(allow.calls[0].system,/actual user speech/)
})

test('historical visual outcome is never the selected task and current ordinary question remains direct',async()=>{
 const p={kind:'reply',message:'fictional natural answer'}
 const f=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:JSON.stringify(p)};yield {type:'finish',reason:{kind:'stop'}}}})
 f.input.payload.text='fictional unrelated knowledge question'
 f.input.payload.previousVisual={goal:'fictional prior desktop action',state:'unknown'}
 f.input.payload.capabilities={visual:true,publicWeb:false};f.input.payload.observeOnlyAvailable=true
 const r=await f.adapter.run(f.owner,f.input,f.ac.signal)
 assert.deepEqual(JSON.parse(r.text),p);assert.equal(f.calls.length,1)
 assert.match(f.calls[0].system,/historical outcome, NEVER the current selected task/)
 assert.match(f.calls[0].system,/First classify the CURRENT user message/)
 assert.match(f.calls[0].system,/No click, move, key, launch, or other action is permitted/)
 assert.equal(JSON.parse(f.calls[0].messages[0].content[0].text).task,null)
})
test('unverified visual history can choose advertised low rather than off, no new model or route selection',async()=>{
 const {fastRootControls,rootProposalFormat}=await import('./independent-root-model.mjs')
 const metadata={reasoning:{efforts:['off','low','high'].map(id=>({id})),defaultEffort:'high'}}
 assert.equal(fastRootControls({reasoningEffort:'high'},metadata,true).reasoningEffort,'low')
 assert.equal(fastRootControls({reasoningEffort:'high'},metadata,false).reasoningEffort,'off')
 const q={text:'fictional actual view request',history:[],task:null,capabilities:{visual:true,publicWeb:false},observeOnlyAvailable:true}
 assert.equal(rootProposalFormat('{"kind":"visual","goal":"fictional observation","observeOnly":true}',q),null)
 assert.equal(rootProposalFormat('{"kind":"visual","goal":"fictional observation","observeOnly":true}',{...q,observeOnlyAvailable:false}).status,'proposal_visual_unavailable')
 assert.equal(rootProposalFormat('{"kind":"visual","goal":"fictional focus","existingFocusOnly":true}',q).repairable,false)
})

test('a current foreground control request can change visual direction or add independent work without opening a DSH continuation',async()=>{
 for(const p of [{kind:'visual',goal:'fictional new direction'},{kind:'independent',goal:'fictional background work'}]){
   const f=fixture({chunks:async function*(){yield {type:'text-delta',index:0,text:JSON.stringify(p)};yield {type:'finish',reason:{kind:'stop'}}}})
   f.input.payload={...payload(),task:{goal:'fictional active visual task',state:'active'},activeVisual:true,voiceReply:true,capabilities:{publicWeb:false,visual:true}}
   const r=await f.adapter.run(f.owner,f.input,f.ac.signal)
   assert.equal(r.status,'completed');assert.deepEqual(JSON.parse(r.text),p)
   assert.equal(f.calls.length,1);assert.match(f.calls[0].system,/REAL foreground computer operation/)
   assert.deepEqual(f.calls[0].tools,[])
 }
 const {rootProposalFormat}=await import('./independent-root-model.mjs')
 assert.equal(rootProposalFormat('{"kind":"revise","goal":"wrong executor"}',{task:{goal:'fictional visual',state:'active'},activeVisual:true}).status,'proposal_task_context')
})


test('ordinary current assistant guidance receives the true local Node host OS',async()=>{
 const f=fixture()
 f.input.payload.text='How do I open a browser on this computer?'
 const r=await f.adapter.run(f.owner,f.input,f.ac.signal)
 assert.equal(r.status,'completed');assert.equal(f.calls.length,1);assert.deepEqual(f.calls[0].tools,[])
 const expected={linux:'Linux',darwin:'macOS',win32:'Windows'}[process.platform]
 assert.ok(expected,'test runs on a supported host')
 assert.ok(f.calls[0].system.includes('The actual operating system of this local KouWen Host is '+expected+'.'))
 assert.match(f.calls[0].system,/unless the user explicitly asks about a different target platform/)
 assert.match(f.calls[0].system,/Do not infer the distribution, desktop environment, installed applications or permissions/)
 assert.ok(!Object.hasOwn(JSON.parse(f.calls[0].messages[0].content[0].text),'hostPlatform'))
})


test('host OS labels are exact platform facts and an unknown OS is not guessed',async()=>{
 const {rootHostPlatformContext}=await import('./independent-root-model.mjs')
 for(const [id,label] of [['linux','Linux'],['darwin','macOS'],['win32','Windows']]){
  assert.match(rootHostPlatformContext(id),new RegExp('^The actual operating system of this local KouWen Host is '+label+'\\.'))
 }
 const unknown=rootHostPlatformContext('unrecognized-host')
 assert.match(unknown,/^The local KouWen Host operating system is not identified\./)
 assert.ok(!unknown.includes('unrecognized-host'))
})
