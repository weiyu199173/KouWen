// Minimal shipped CommandRuntime/Cordis fixture (no dev-only AgentLoop
// testkit needed). The actual command/scoped plugin runs; the two Session
// event logs are explicit substitutes, distinct from the full Agent test.
import assert from 'node:assert/strict'
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
import {readFileSync,realpathSync,mkdtempSync,lstatSync,rmSync} from 'node:fs'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {join,resolve,dirname,isAbsolute} from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {tmpdir} from 'node:os'
import {execFileSync} from 'node:child_process'
const base=process.argv[2],here=dirname(fileURLToPath(import.meta.url)),repo=resolve(here,'../../..')
assert.ok([3,4].includes(process.argv.length)&&isAbsolute(base)&&realpathSync(base)===base)
const pins=JSON.parse(readFileSync(process.argv[3]??join(here,'official-alpha1-lock.json'),'utf8'))
const version=pins['@deepseek-ai/dsh-commands']?.version
assert.ok(['0.4.0-alpha.1','0.4.0-alpha.2','0.4.0-rc.1'].includes(version))
const expected=version==='0.4.0-alpha.2'||version==='0.4.0-rc.1'?JSON.parse(readFileSync(join(here,version==='0.4.0-rc.1'?'official-rc1-artifact-lock.json':'official-alpha2-artifact-lock.json'),'utf8')).commandRuntimePackages:
  JSON.parse(readFileSync(join(here,'official-alpha1-lock.json'),'utf8'))
assert.equal(Object.keys(pins).length,Object.keys(expected).length)
for(const [n,p] of Object.entries(expected)){
  assert.equal(pins[n]?.version,p.version);assert.equal(pins[n]?.sha256,p.sha256)
  const root=join(base,n),manifest=JSON.parse(readFileSync(join(root,'package.json'),'utf8')),entry=join(root,manifest.main)
  assert.equal(manifest.name,n);assert.equal(manifest.version,p.version);assert.equal(realpathSync(entry),entry)
  assert.equal(createHash('sha256').update(readFileSync(entry)).digest('hex'),p.sha256)
}
const dir=mkdtempSync(join(tmpdir(),'kw-shipped-normal-memory-')),profile=join(dir,'state.sqlite3'),env={PATH:'/usr/bin:/bin',LANG:'C.UTF-8'}
execFileSync('/usr/bin/python3',['-B','-E','-s','-c','from desktop.assistant import Assistant;import sys;Assistant(sys.argv[1])',profile],{cwd:repo,env})
// Public shipped code, fictional profile, no provider/network or unrelated
// child process. Permit only the exact original local SQLite helper.
const require=createRequire(import.meta.url),cp=require('node:child_process'),net=require('node:net'),tls=require('node:tls'),dns=require('node:dns'),udp=require('node:dgram')
let calls=0,blocked=0
const deny=()=>{blocked++;throw Error('fixture external denied')}
const spawn=cp.spawn,py=['-B','-E','-s','-m','desktop.assistant.official_memory']
cp.spawn=function(f,a,o){
  if(f!=='/usr/bin/python3'||JSON.stringify(a)!==JSON.stringify(py)||o?.cwd!==repo||JSON.stringify(o.env)!==JSON.stringify(env)||
    JSON.stringify(o.stdio)!==JSON.stringify(['pipe','pipe','ignore']))return deny()
  calls++;return spawn.call(this,f,a,o)
}
for(const k of ['spawnSync','exec','execSync','execFile','execFileSync','fork'])cp[k]=deny
net.Socket.prototype.connect=deny;net.connect=deny;net.createConnection=deny;net.Server.prototype.listen=deny;tls.connect=deny;udp.createSocket=deny;globalThis.fetch=deny
for(const target of [dns,dns.promises])for(const k of Object.keys(target))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof target[k]==='function')target[k]=deny
syncBuiltinESMExports()
const {Context}=await import(pathToFileURL(join(base,'@deepseek-ai/cordis/lib/index.js')))
const {createScope}=await import(pathToFileURL(join(base,'@deepseek-ai/dsh-scope/lib/index.js')))
const {CommandRuntime}=await import(pathToFileURL(join(base,'@deepseek-ai/dsh-commands/lib/index.js')))
const memory=await import('../index.mjs')
const owner={},secret='1'.repeat(64),ctx=new Context(),agents=new Map(),tickets=new WeakMap()
const st=lstatSync(profile,{bigint:true}),selected=memory.selectedMemoryConfig({DSH_KOUWEN_MEMORY_REPO:repo,DSH_KOUWEN_MEMORY_PROFILE:profile,
  DSH_KOUWEN_MEMORY_IDENTITY:String(st.dev)+':'+String(st.ino)})
let serial=0,connector
const hash=s=>createHash('sha256').update(s).digest('hex')
const fields=['nonce','taskId','revision','requestId','goalHash']
const sign=g=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-grant-v1',...fields.map(k=>g[k])])).digest('hex')
try{
  ctx.provide('agents',{get:id=>agents.get(id)})
  await ctx.plugin(CommandRuntime)
  await ctx.plugin(memory)
  async function agent(n){
    const events=[],session={id:'session-'+String(n).repeat(32),header:{meta:{}},get seq(){return events.length},snapshotEvents:b=>events.slice(b),
      append(type,data){const event={seq:events.length,type,data};events.push(event);return event}}
    const value={id:session.id,session,status:'idle',ctx:null}
    await ctx.plugin(Object.assign(inner=>{value.ctx=createScope(inner,value).ctx},{inject:['commands']}))
    agents.set(session.id,value);return value
  }
  const a=await agent(1),b=await agent(2)
  connector=memory.createNormalMemoryOwnerConnector({ctx,owner,selected,
    verifyCurrentRequest:(raw,bound)=>{const t=tickets.get(raw);if(!t||t.agent!==bound.agent||t.text!==bound.text||
      !timingSafeEqual(Buffer.from(raw.mac,'hex'),Buffer.from(sign(raw),'hex')))return null;return {...raw,sessionId:bound.session.id}},
    currentOwner:(citation,bound)=>{const t=tickets.get(bound.raw);return !!t&&t.agent===bound.agent&&t.citation===citation&&t.text===bound.text}
  })
  assert.ok(connector)
  async function one(agent,text){
    const n=++serial,g={nonce:n.toString(16).padStart(64,'0'),taskId:n.toString(16).padStart(32,'0'),revision:1,
      requestId:n.toString(16).padStart(24,'0'),goalHash:hash(text)}
    const raw=Object.freeze({...g,mac:sign(g)}),citation={};tickets.set(raw,{agent,text,citation})
    const r=await connector.run(owner,{raw,text,agent,citation},AbortSignal.timeout(5000))
    assert.equal(r.status,'completed');assert.equal(r.modelPosts,0);assert.ok(r.commandId&&r.documented);return r.text
  }
  assert.ok((await one(a,'虚构我喜欢暖铜，记住')).includes('保存'))
  assert.ok((await one(b,'你还记得我喜欢什么颜色吗？')).includes('虚构我喜欢暖铜'))
  assert.ok((await one(b,'把关于暖铜的记忆改成：虚构我喜欢暖金')).includes('更正'))
  assert.ok((await one(b,'忘记刚才那条记忆')).includes('已忘记'))
  assert.ok((await one(a,'还记得我喜欢什么颜色吗？')).includes('没有找到'))
  assert.equal(blocked,0)
  console.log(JSON.stringify({actualShippedCommandVersion:version,actualCordisScope:true,actualCommandRuntime:true,
    syntheticSessions:2,freshNormalMemoryWithoutPriorText:true,crossSessionRecall:true,correctionAndForget:true,
    originalSqliteOperations:calls,modelPosts:0,external:0,actualApp:false,actualOfficialAgentLoop:false}))
}finally{if(connector)await connector.close(owner);await ctx.fiber.dispose();rmSync(dir,{recursive:true,force:true})}
