// Actual locked official LlmRuntime + original private root carrier.
// Python creates the owned socket and physically checks this child group.
// No external service, actual profile, Agent, Session or provider credentials.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join,basename} from 'node:path'
import {readFileSync,writeFileSync,realpathSync,existsSync,unlinkSync} from 'node:fs'
import {createHash,createHmac} from 'node:crypto'
const [fixture,root]=process.argv.slice(2),secret=process.env.FICTIONAL_ROOT_TEST_SECRET
assert.ok(root&&realpathSync(root)===root&&fixture&&realpathSync(fixture)===fixture&&/^[a-f0-9]{64}$/.test(secret))
const req=createRequire(join(fixture,'package.json'))
const lock=JSON.parse(readFileSync(join(fixture,'package-lock.json'),'utf8'))
assert.equal(Object.keys(lock.packages).length-1,12)
for(const [path,p] of Object.entries(lock.packages))if(path){
  assert.ok(p.integrity?.startsWith('sha512-')&&p.resolved?.startsWith('https://registry.npmjs.org/'))
  assert.equal(JSON.parse(readFileSync(join(fixture,path,'package.json'),'utf8')).version,p.version)
}
const sha=path=>createHash('sha256').update(readFileSync(join(fixture,'node_modules',path))).digest('hex')
assert.equal(sha('@deepseek-ai/dsh-llm/lib/index.js'),'b23434626938745477f239bec0910eacf9fc935853a08340fd0f5ba4014a9614')
assert.equal(sha('@deepseek-ai/cordis/lib/index.js'),'5941791d9e44c93c53f8a41c69401cf9fe34298dbec47cf0e4144df944f99853')
const deny=()=>{throw Error('fixture external operations denied')}
const net=req('node:net'),dns=req('node:dns'),tls=req('node:tls'),dgram=req('node:dgram'),cp=req('node:child_process')
const realConnect=net.Socket.prototype.connect
net.Socket.prototype.connect=function(...args){
  if(args.length!==1||args[0]?.path!==join(root,'root-model.sock')){
    // Node's own createConnection passes normalized argument tuple.
    const a=args[0]
    if(!Array.isArray(a)||a[0]?.path!==join(root,'root-model.sock'))return deny()
  }
  return realConnect.apply(this,args)
}
net.Server.prototype.listen=deny;tls.connect=deny;dgram.createSocket=deny
for(const d of [dns,dns.promises])for(const k of Object.keys(d))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof d[k]==='function')d[k]=deny
for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])cp[k]=deny
globalThis.fetch=deny;syncBuiltinESMExports()
const load=async n=>import(pathToFileURL(req.resolve(n)))
const {Context}=await load('@deepseek-ai/cordis')
const {default:LlmRuntime,LlmAdapter}=await load('@deepseek-ai/dsh-llm')
const {startIndependentRootModelCarrier}=await import('./root-model-carrier.mjs')
const ctx=new Context()
await ctx.plugin(LlmRuntime)
ctx.provide('agentDefaultModel',{currentSelection:()=>({provider:'fictional',model:'fictional-model',reasoningEffort:'high'})})
class FixtureAdapter extends LlmAdapter{
  async resolveModel(provider,model){return {provider,id:model,name:model,defaultMaxTokens:4096,reasoning:{efforts:[{id:'high',name:'High'}],defaultEffort:'high'}}}
  async *stream(r){
    assert.equal(r.sessionId,undefined);assert.deepEqual(r.tools,[]);assert.equal(r.maxTokens,4096)
    const data=JSON.parse(r.messages[0].content[0].text)
    // Private visual control IDs/hashes are authenticated in the carrier
    // grant and intentionally never reach the actual original model input.
    assert.equal(data.visualControl,undefined);assert.equal(data.rootRequestId,undefined)
    if(data.text.startsWith('fictional visual control')){
      assert.equal(data.task?.state,'active');assert.equal(data.task?.goal,'fictional visual objective')
      assert.equal(data.capabilities?.visual,true)
    }else assert.equal(data.task,null)
    if(data.text==='fictional hold') {
      writeFileSync(join(root,'fixture-model-entered'),'',{flag:'wx',mode:0o600})
      await new Promise(resolve=>r.signal.addEventListener('abort',resolve,{once:true}))
      writeFileSync(join(root,'fixture-model-aborted'),'',{flag:'wx',mode:0o600})
      return
    }
    const t=JSON.stringify(data.text==='fictional visual initial'?{kind:'visual',goal:'fictional visual objective'}:
      data.text==='fictional visual control tries new'?{kind:'visual',goal:'fictional unauthorized replacement'}:
      data.text==='fictional visual control question'?{kind:'reply',message:'fictional ordinary question answered'}:
      {kind:'reply',message:data.text==='fictional second'?'虚构第二次答复':'虚构第一次答复'})
    yield {type:'block-start',index:0,blockType:'text'}
    yield {type:'text-delta',index:0,text:t}
    yield {type:'block-end',index:0,block:{type:'text',text:t}}
    yield {type:'finish',reason:{kind:'stop'}}
  }
}
ctx.llm.registerAdapter(['fictional'],new FixtureAdapter())
const carrier=startIndependentRootModelCarrier(ctx,{root,secret,ownerCurrent:()=>true})
assert.ok(carrier)
assert.equal(ctx.get('agents'),undefined);assert.equal(ctx.get('sessions'),undefined)
const proof=createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-ready-v1',basename(root)])).digest('hex')
writeFileSync(join(root,'ordinary-ready.json'),JSON.stringify({kind:'ordinary-ready',proof}),{flag:'wx',mode:0o600})
setInterval(()=>{
  carrier.poll()
  // Software fixture: test claims only, no physical frame or provider call.
  const path=join(root,'fixture-visual-claim.json')
  if(existsSync(path)){
    try{
      const x=JSON.parse(readFileSync(path,'utf8'));unlinkSync(path)
      const prior=carrier.claimDesktopVisual(x.prior),replacement=carrier.claimDesktopVisual(x.replacement)
      writeFileSync(join(root,'fixture-visual-claim-result.json'),JSON.stringify({prior:!!prior,replacement:!!replacement}),{flag:'wx',mode:0o600})
      prior?.finish(false,false);replacement?.finish(false,false)
    }catch{}
  }
},30)
