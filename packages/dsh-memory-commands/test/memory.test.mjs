import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdtempSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join,dirname,resolve} from 'node:path'
import {fileURLToPath} from 'node:url'
import {execFileSync} from 'node:child_process'
import {createAccess,makeHandler} from '../index.mjs'

const repo=resolve(dirname(fileURLToPath(import.meta.url)),'../../..')
const runPython=(code,file)=>execFileSync('/usr/bin/python3',['-B','-E','-s','-c',code,file],{
  cwd:repo,env:{PATH:'/usr/bin:/bin',LANG:'C.UTF-8'},encoding:'utf8'
})
test('same real original profile from two synthetic official sessions, exact per-session CAS',async()=>{
  const dir=mkdtempSync(join(tmpdir(),'kw-memory-fixture-')),profile=join(dir,'state.sqlite3')
  try{
    runPython('from desktop.assistant import Assistant;import sys;Assistant(sys.argv[1])',profile)
    const a=createAccess({profile,repo});assert.ok(a)
    let handler=makeHandler(a,()=>true)
    const first={session:{header:{meta:{}}}},second={session:{header:{meta:{}}}}
    const invoke=(agent,rawInput)=>handler({agent,rawInput,attachments:[],signal:new AbortController().signal})
    const saved=await invoke(first,'记住：虚构木星偏好暖铜')
    assert.equal(saved.kind,'success');assert.ok(saved.text.includes('第1条'));assert.ok(!saved.text.includes('虚构木星'))
    const found=await invoke(second,'查找：木星')
    assert.equal(found.kind,'success');assert.ok(found.text.includes('编号 1'));assert.ok(!found.text.includes('暖铜'))
    assert.equal((await invoke(first,'忘记第1条')).kind,'error') // foreign view
    assert.equal((await invoke({session:second.session},'忘记第1条')).kind,'error') // changed Agent, same Session
    const show=await invoke(second,'查找并显示：木星')
    assert.equal(show.kind,'success');assert.ok(show.text.includes('虚构木星偏好暖铜'));assert.ok(show.text.includes('历史'))
    const corrected=await invoke(second,'把第1条记忆改成：虚构木星偏好暖金')
    assert.equal(corrected.kind,'success');assert.ok(!corrected.text.includes('暖金'))
    assert.equal((await invoke(second,'忘记第1条')).kind,'error') // one observed view consumed
    await a.close()
    const reopened=createAccess({profile,repo});assert.ok(reopened)
    handler=makeHandler(reopened,()=>true)
    assert.equal((await invoke(first,'查找并显示：暖铜')).kind,'success')
    const again=await invoke(first,'查找并显示：暖金')
    assert.ok(again.text.includes('虚构木星偏好暖金'))
    assert.equal((await invoke(first,'忘记第1条')).kind,'success')
    const after=await invoke(second,'查找并显示：暖金')
    assert.ok(after.text.includes('没有找到'));assert.ok(!after.text.includes('虚构木星'))
    assert.equal(runPython('from desktop.assistant import Assistant;import sys;print(Assistant(sys.argv[1]).handle("查看记忆")["text"])',profile).trim(),'没有你让我记住的事。')
    await reopened.close()
  }finally{rmSync(dir,{recursive:true,force:true})}
})
test('unknown or wrong profile does not become a new archive; no attachments/subagent, no blind replay',async()=>{
  const dir=mkdtempSync(join(tmpdir(),'kw-memory-fixture-')),profile=join(dir,'state.sqlite3')
  try{
    assert.throws(()=>createAccess({profile,repo}))
    let calls=0
    const session={header:{meta:{}}}
    const handler=makeHandler({async run(){calls++;return {status:'unknown'}}},()=>true)
    const invoke=(rawInput,attachments=[],agent={session})=>handler({agent,rawInput,attachments,signal:new AbortController().signal})
    assert.equal((await invoke('记住：虚构甲',[{}])).kind,'error')
    assert.equal((await invoke('记住：虚构甲',[],{session:{header:{meta:{parentSession:'synthetic'}}}})).kind,'error')
    assert.equal(calls,0)
    assert.equal((await invoke('记住：虚构甲')).kind,'error');assert.equal(calls,1)
    assert.equal((await invoke('未知')).kind,'error');assert.equal(calls,1)
  }finally{rmSync(dir,{recursive:true,force:true})}
})

test('original local Node helper searches beyond 64 notes and returns only the complete explicitly selected long fact',async()=>{
  const dir=mkdtempSync(join(tmpdir(),'kw-memory-large-fixture-')),profile=join(dir,'state.sqlite3')
  try{
    runPython('from desktop.assistant import Assistant;import sys;a=Assistant(sys.argv[1]);assert all(a.handle("记住：虚构共用主题"+str(i))["kind"]=="memory" for i in range(75))',profile)
    const access=createAccess({profile,repo});assert.ok(access)
    const handler=makeHandler(access,()=>true,undefined,{normal:true})
    const agent={session:{header:{meta:{}}}}
    const invoke=rawInput=>handler({agent,rawInput,attachments:[],signal:new AbortController().signal})
    const fact='虚构唯一长条目：'+'这段资料应该完整保留。'.repeat(500)+'实际尾字'
    assert.ok(fact.length>400);assert.ok(Buffer.byteLength(fact)>8192)
    assert.equal((await invoke('记住：'+fact)).kind,'success')
    const broad=await invoke('查找并显示：虚构共用主题')
    assert.equal(broad.kind,'success');assert.ok(broad.text.includes('75'));assert.ok(!broad.text.includes('虚构共用主题1'))
    const selected=await invoke('查找并显示：虚构唯一长条目')
    assert.equal(selected.kind,'success');assert.ok(selected.text.includes(fact))
    const gone=await invoke('忘记第76条')
    assert.equal(gone.kind,'success');assert.ok((await invoke('查找并显示：虚构唯一长条目')).text.includes('没有找到'))
    await access.close()
  }finally{rmSync(dir,{recursive:true,force:true})}
})
