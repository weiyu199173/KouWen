// Real official public alpha.1 CommandRuntime/Cordis, isolated synthetic
// sessions and real original local SQLite. No official app/peer/device/model.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync,realpathSync,mkdtempSync,rmSync,lstatSync} from 'node:fs'
import {pathToFileURL,fileURLToPath} from 'node:url'
import {dirname,isAbsolute,join,resolve} from 'node:path'
import {tmpdir} from 'node:os'
import {execFileSync} from 'node:child_process'
import * as plugin from '../index.mjs'
const base=process.argv[2]
assert.ok([3,4].includes(process.argv.length));assert.ok(isAbsolute(base)&&realpathSync(base)===base)
const here=dirname(fileURLToPath(import.meta.url)),repo=resolve(here,'../../..')
const pins=JSON.parse(readFileSync(process.argv[3]??join(here,'official-alpha1-lock.json'),'utf8'))
const version=pins['@deepseek-ai/dsh-commands']?.version
assert.ok(['0.4.0-alpha.1','0.4.0-alpha.2','0.4.0-rc.1'].includes(version))
if(version==='0.4.0-alpha.2'||version==='0.4.0-rc.1'){
  const lock=JSON.parse(readFileSync(join(here,version==='0.4.0-rc.1'?'official-rc1-artifact-lock.json':'official-alpha2-artifact-lock.json'),'utf8'))
  assert.equal(Object.keys(pins).length,Object.keys(lock.commandRuntimePackages).length)
  for(const [n,p] of Object.entries(lock.commandRuntimePackages)){assert.equal(pins[n]?.version,p.version);assert.equal(pins[n]?.sha256,p.sha256)}
}
for(const [pkg,pin] of Object.entries(pins)){
  const root=join(base,pkg),manifest=JSON.parse(readFileSync(join(root,'package.json'),'utf8'))
  assert.equal(manifest.name,pkg);assert.equal(manifest.version,pin.version)
  const entry=join(root,manifest.main??'lib/index.js')
  assert.equal(realpathSync(entry),entry)
  assert.equal(createHash('sha256').update(readFileSync(entry)).digest('hex'),pin.sha256)
}
const {Context}=await import(pathToFileURL(join(base,'@deepseek-ai','cordis','lib','index.js')).href)
const {CommandRuntime}=await import(pathToFileURL(join(base,'@deepseek-ai','dsh-commands','lib','index.js')).href)
const dir=mkdtempSync(join(tmpdir(),'kw-official-memory-')),profile=join(dir,'state.sqlite3')
const originalKeys={DSH_KOUWEN_MEMORY_PROFILE:process.env.DSH_KOUWEN_MEMORY_PROFILE,DSH_KOUWEN_MEMORY_REPO:process.env.DSH_KOUWEN_MEMORY_REPO,DSH_KOUWEN_MEMORY_IDENTITY:process.env.DSH_KOUWEN_MEMORY_IDENTITY}
const commands=[],grants=new WeakMap()
const runPython=code=>execFileSync('/usr/bin/python3',['-B','-E','-s','-c',code,profile],{
 cwd:repo,env:{PATH:'/usr/bin:/bin',LANG:'C.UTF-8'},encoding:'utf8'})
const fakeAgent=id=>{
  const events=[]
  return {id,session:{id,header:{meta:{}},append(type,data){events.push({type,data});return {seq:events.length-1}}},
    events}
}
async function app(authorized=true){
  const ctx=new Context()
  await ctx.plugin(CommandRuntime).await()
  if(authorized)ctx.provide('kouwenMemoryOwner',{
    selectedCurrent:s=>s.profile===profile&&s.repo===repo&&s.expectedIdentity.join(':')===process.env.DSH_KOUWEN_MEMORY_IDENTITY,
    authorizeCommand:i=>{const g=grants.get(i.signal);grants.delete(i.signal);return !!g&&g.agent===i.agent&&g.line.trim()===i.rawInput.trim()}
  })
  await ctx.plugin(plugin).await()
  return ctx
}
let ctx
try{
  runPython('from desktop.assistant import Assistant; import sys; Assistant(sys.argv[1])')
  process.env.DSH_KOUWEN_MEMORY_REPO=repo;process.env.DSH_KOUWEN_MEMORY_PROFILE=profile
  const stat=lstatSync(profile,{bigint:true});process.env.DSH_KOUWEN_MEMORY_IDENTITY=String(stat.dev)+':'+String(stat.ino)
  ctx=await app(false);assert.ok(!ctx.commands.list(fakeAgent('untrusted')).some(x=>x.name==='memory'));await ctx.fiber.dispose();ctx=null
  ctx=await app()
  const first=fakeAgent('synthetic-first'),second=fakeAgent('synthetic-second')
  const descriptor=ctx.commands.list(first).find(x=>x.name==='memory')
  assert.ok(descriptor);assert.equal(descriptor.input.attachments,undefined)
  const execute=async(agent,line)=>{
    const signal=new AbortController().signal;grants.set(signal,{agent,line:line.slice('/memory'.length)});const r=await ctx.commands.execute(agent,line,[],signal)
    assert.ok(r?.commandId);commands.push(r);return r.result
  }
  const denied=await ctx.commands.execute(first,'/memory 记住：虚构无授权',[],new AbortController().signal);assert.equal(denied.result.kind,'error')
  const a=await execute(first,'/memory 记住：虚构北极星偏好暖铜')
  assert.equal(a.kind,'success');assert.ok(a.text.includes('第1条'));assert.ok(!a.text.includes('虚构北极星'))
  const b=await execute(second,'/memory 查找：北极星')
  assert.equal(b.kind,'success');assert.ok(b.text.includes('编号 1'));assert.ok(!b.text.includes('暖铜'))
  assert.equal((await execute(first,'/memory 忘记第1条')).kind,'error')
  const c=await execute(second,'/memory 查找并显示：北极星')
  assert.equal(c.kind,'success');assert.ok(c.text.includes('虚构北极星偏好暖铜'));assert.ok(c.text.includes('历史记录'))
  assert.equal((await execute(second,'/memory 把第1条记忆改成：虚构北极星偏好暖金')).kind,'success')
  assert.equal((await execute(second,'/memory 忘记第1条')).kind,'error')
  for(const event of [...first.events,...second.events]){
    assert.ok(['command/run','command/done'].includes(event.type))
    if(event.type==='command/run')assert.ok(!Object.hasOwn(event.data,'args'))
  }
  // The native runtime really persists the explicit display text in its own
  // log event; the user-facing warning is not hypothetical.
  assert.equal(second.events.filter(e=>e.type==='command/done'&&e.data.text?.includes('虚构北极星偏好暖铜')).length,1)
  assert.equal([...first.events,...second.events].filter(e=>JSON.stringify(e).includes('虚构北极星偏好暖金')).length,0)
  await ctx.fiber.dispose();ctx=null
  // Another independent application lifetime and new Session, same one
  // already-created original SQLite file. No fixture initial value inserted.
  ctx=await app()
  const third=fakeAgent('synthetic-after-reopen')
  assert.equal((await execute(third,'/memory 查找并显示：暖铜')).kind,'success')
  assert.ok((await execute(third,'/memory 查找并显示：暖金')).text.includes('虚构北极星偏好暖金'))
  assert.equal((await execute(third,'/memory 忘记第1条')).kind,'success')
  assert.ok((await execute(third,'/memory 查找并显示：暖金')).text.includes('没有找到'))
  assert.equal(runPython('from desktop.assistant import Assistant; import sys; print(Assistant(sys.argv[1]).handle("查看记忆")["text"])').trim(),'没有你让我记住的事。')
  assert.ok(third.events.every(e=>['command/run','command/done'].includes(e.type)))
  console.log(JSON.stringify({actualOfficialCommandRuntime:true,officialCommandVersion:version,officialPackages:Object.keys(pins).length,
    executedCommands:commands.length,syntheticSessions:3,originalSqlite:true,sameProfileReopen:true,
    explicitSingleMatch:true,noAutomaticModelMessage:true,recordInputOmitted:true,explicitDisplayLogged:true,
    crossSessionCasDenied:true,corrected:true,forgotten:true,ownerCommandRequired:true,noConnectorDormant:true,actualApp:false,actualRemotePeer:false,externalModel:0,device:0}))
}finally{
  if(ctx)await ctx.fiber.dispose()
  for(const [key,value] of Object.entries(originalKeys)){if(value===undefined)delete process.env[key];else process.env[key]=value}
  rmSync(dir,{recursive:true,force:true})
}
