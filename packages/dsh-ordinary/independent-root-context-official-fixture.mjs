// Actual published alpha.2 LlmRuntime and original token-meter estimate
// export; no Session, fake quota, hidden call, external provider or user data.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {createIndependentRootModel} from './independent-root-model.mjs'
const [fixture,estimatePath]=process.argv.slice(2),req=createRequire(join(fixture,'package.json'))
const sha=p=>createHash('sha256').update(readFileSync(p)).digest('hex')
assert.equal(sha(estimatePath),'96aa2a125ad194286a6aa7935a9a0508752c3e8f0efbd35b13573bbaa0d72c8d')
assert.equal(sha(join(fixture,'node_modules/@deepseek-ai/dsh-llm/lib/index.js')),'b23434626938745477f239bec0910eacf9fc935853a08340fd0f5ba4014a9614')
let external=0
const deny=()=>{external++;throw Error('fixture external denied')}
const net=req('node:net'),tls=req('node:tls'),dns=req('node:dns')
net.Socket.prototype.connect=deny;net.createConnection=deny;tls.connect=deny;globalThis.fetch=deny
for(const d of [dns,dns.promises])for(const k of Object.keys(d))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof d[k]==='function')d[k]=deny
syncBuiltinESMExports()
const load=async n=>import(pathToFileURL(req.resolve(n)))
const {Context}=await load('@deepseek-ai/cordis'),{default:LlmRuntime,LlmAdapter}=await load('@deepseek-ai/dsh-llm')
const {estimateMessage}=await import(pathToFileURL(estimatePath))
const ctx=new Context();await ctx.plugin(LlmRuntime)
let model='fictional-small',streams=[]
ctx.provide('agentDefaultModel',{currentSelection:()=>({provider:'fictional',model,reasoningEffort:'high'})})
// Same actual pure estimate exported by the official service. No session
// projections or unrelated official session created for the independent root.
ctx.provide('tokenMeter',{estimateMessage})
class Adapter extends LlmAdapter{
 async resolveModel(p,m){return {provider:p,id:m,name:m,defaultMaxTokens:4096,context:{contextWindow:m==='fictional-small'?6000:200000},reasoning:{efforts:[{id:'high',name:'High'}],defaultEffort:'high'}}}
 async *stream(r){assert.equal(r.provider,'fictional');assert.equal(r.reasoningEffort,'high');assert.equal(r.sessionId,undefined);assert.deepEqual(r.tools,[])
  streams.push({model:r.model,payload:JSON.parse(r.messages[0].content[0].text),system:r.system,maxTokens:r.maxTokens})
  const t=JSON.stringify({kind:'reply',message:'Fictional original context answer'})
  yield {type:'block-start',index:0,blockType:'text'};yield {type:'text-delta',index:0,text:t};yield {type:'block-end',index:0,block:{type:'text',text:t}};yield {type:'finish',reason:{kind:'stop'}}
 }
}
ctx.llm.registerAdapter(['fictional'],new Adapter())
const actualHistory=Array.from({length:40},(_,i)=>({role:i%2?'assistant':'user',text:'fictional turn '+i+' '+('text '.repeat(500))+'尾'}))
const p={text:'fictional current request',history:actualHistory,task:{goal:'selected work',state:'active'}}
const owner={},root=createIndependentRootModel(ctx,{owner,verifyCurrentInput:()=>true,current:()=>true})
const run=(id)=>root.run(owner,{requestId:id.repeat(24),payload:p},new AbortController().signal)
assert.equal((await run('1')).status,'completed')
const small=streams[0].payload;assert.equal(small.historyOmitted,true);assert.ok(small.history.length>0&&small.history.length<actualHistory.length&&small.history.length%2===0)
assert.deepEqual(small.history,actualHistory.slice(-small.history.length));assert.equal(small.text,p.text);assert.deepEqual(small.task,p.task)
model='fictional-large';assert.equal((await run('2')).status,'completed')
assert.deepEqual(streams[1].payload.history,actualHistory);assert.equal(streams[1].payload.historyOmitted,undefined);assert.equal(streams[1].maxTokens,4096)
assert.equal(actualHistory.length,40);assert.equal(external,0);assert.equal(ctx.get('agents'),undefined)
root.close();await ctx.dispose?.()
console.log(JSON.stringify({actualOfficialLlmRuntime:true,actualOfficialTokenMeterEstimate:true,smallActualContextRows:small.history.length,largeActualContextRows:streams[1].payload.history.length,actualConfiguredLargeMaxTokens:streams[1].maxTokens,originalRowsRetained:actualHistory.length,external,noAgentOrSession:true}))
