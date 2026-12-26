// Reuse the original exact public alpha.2 fixture graph. This is an actual
// LlmRuntime configure/stream test when installed, not a real API test.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {readFileSync,realpathSync} from 'node:fs'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'
import {createIndependentRootModel} from './independent-root-model.mjs'
const [fixture]=process.argv.slice(2)
assert.ok(fixture&&realpathSync(fixture)===fixture)
const req=createRequire(join(fixture,'package.json'))
const sha=path=>createHash('sha256').update(readFileSync(join(fixture,'node_modules',path))).digest('hex')
assert.equal(sha('@deepseek-ai/dsh-llm/lib/index.js'),'b23434626938745477f239bec0910eacf9fc935853a08340fd0f5ba4014a9614')
const lock=JSON.parse(readFileSync(join(fixture,'package-lock.json'),'utf8'))
assert.equal(Object.keys(lock.packages).length-1,12)
for(const [path,p] of Object.entries(lock.packages))if(path){
  assert.ok(p.integrity?.startsWith('sha512-')&&p.resolved?.startsWith('https://registry.npmjs.org/'))
  assert.equal(JSON.parse(readFileSync(join(fixture,path,'package.json'),'utf8')).version,p.version)
}
let external=0
const deny=()=>{external++;throw Error('isolated fixture denies external operations')}
const net=req('node:net'),dns=req('node:dns'),tls=req('node:tls'),dgram=req('node:dgram'),cp=req('node:child_process')
net.Socket.prototype.connect=deny;net.createConnection=deny;net.connect=deny;net.Server.prototype.listen=deny;tls.connect=deny;dgram.createSocket=deny
for(const k of Object.keys(dns))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns[k]==='function')dns[k]=deny
for(const k of Object.keys(dns.promises))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns.promises[k]==='function')dns.promises[k]=deny
for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])cp[k]=deny
globalThis.fetch=deny;syncBuiltinESMExports()
const load=async n=>import(pathToFileURL(req.resolve(n)))
const {Context}=await load('@deepseek-ai/cordis')
const {default:LlmRuntime,LlmAdapter}=await load('@deepseek-ai/dsh-llm')
const ctx=new Context(),owner={},selected={provider:'fictional',model:'configured',reasoningEffort:'high'}
let input,observed=[],resolutions=0,efforts=['off','low','high','max']
let adapter
try{
 await ctx.plugin(LlmRuntime)
 ctx.provide('agentDefaultModel',{currentSelection:()=>({...selected})})
 class Fictional extends LlmAdapter{
   async resolveModel(provider,model){resolutions++;return {provider,id:model,name:model,defaultMaxTokens:4096,reasoning:{efforts:efforts.map(id=>({id,name:id})),defaultEffort:'high'}}}
   async *stream(req){
     observed.push(req.reasoningEffort)
     assert.equal(req.provider,selected.provider);assert.equal(req.model,selected.model);assert.equal(req.maxTokens,4096)
     assert.deepEqual(req.tools,[]);assert.equal(req.sessionId,undefined)
     yield {type:'text-delta',index:0,text:'{"kind":"reply","message":"fictional reply"}'}
     yield {type:'finish',reason:{kind:'stop'}}
   }
 }
 ctx.llm.registerAdapter(['fictional'],new Fictional())
 adapter=createIndependentRootModel(ctx,{owner,verifyCurrentInput:r=>r===input,current:r=>r===input})
 const run=async n=>{input={requestId:n.toString(16).padStart(24,'0'),payload:{text:'fictional prompt',history:[],task:null}};assert.equal((await adapter.run(owner,input,new AbortController().signal)).status,'completed')}
 await run(1);efforts=['high','low'];await run(2);efforts=['high'];await run(3)
 assert.deepEqual(observed,['off','low','high']);assert.equal(resolutions,3)
 assert.equal(selected.reasoningEffort,'high');assert.equal(ctx.get('agents'),undefined);assert.equal(ctx.get('sessions'),undefined);assert.equal(external,0)
 console.log(JSON.stringify({actualOfficialAlpha2Runtime:true,oneResolvePerCall:true,selectedProviderModelUnchanged:true,rootPerCallEffort:observed,originalDshEffort:selected.reasoningEffort,external}))
}finally{adapter?.close();await ctx.fiber.dispose()}
