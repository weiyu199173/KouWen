/** Actual private admission hook; no SDK, model or network. */
import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdtempSync,readFileSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {apply} from './public-search-admission.mjs'

const ROOT='session-'+'a'.repeat(32)
function harness(t,searchAllowed){
  const dir=mkdtempSync(join(tmpdir(),'kw-public-admission-'))
  t.after(()=>rmSync(dir,{recursive:true,force:true}))
  const evidenceFile=join(dir,'admission.json'),handlers={}
  apply({on(name,fn,options){assert.deepEqual(options,{global:true});handlers[name]=fn}},
    {rootSessionId:ROOT,evidenceFile,searchAllowed})
  let next=0
  return {
    stream(req){return handlers['llm/stream'](req,()=>++next)},
    tool(req){return handlers['tools/pre-execute'](req,()=>++next)},
    read:()=>JSON.parse(readFileSync(evidenceFile,'utf8')),
    next:()=>next
  }
}
function req(extra={}){
  return {signal:{aborted:false},sessionId:ROOT,provider:'deepseek-official',model:'deepseek-flash',
    maxTokens:1024,reasoningEffort:'off',messages:[{content:[{type:'text',text:'合成目标'}]}],...extra}
}
function denied(h,r){
  assert.throws(()=>h.stream(r),/KOUWEN_PUBLIC_STREAM_DENIED/)
  assert.equal(h.next(),0)
  assert.deepEqual(h.read(),{streams:0,tools:0,denied:1})
}

test('no-search accepts actual rc4 omitted tool field and admits exactly one stream',t=>{
  const h=harness(t,false)
  assert.equal(h.stream(req()),1)
  assert.deepEqual(h.read(),{streams:1,tools:0,denied:0})
  assert.throws(()=>h.stream(req()),/KOUWEN_PUBLIC_STREAM_DENIED/)
  assert.deepEqual(h.read(),{streams:1,tools:0,denied:1})
})
test('no-search still accepts an own empty array; all other tool representations deny',async t=>{
  await t.test('empty',st=>{
    const h=harness(st,false)
    assert.equal(h.stream(req({tools:[]})),1)
    assert.deepEqual(h.read(),{streams:1,tools:0,denied:0})
  })
  for(const [label,value] of [
    ['own undefined',undefined],['null',null],['object',{}],['web tool',[{name:'web_search'}]],
    ['unknown tool',[{name:'read_file'}]]
  ])await t.test(label,st=>denied(harness(st,false),req({tools:value})))
  for(const inherited of [[],undefined])await t.test('inherited tools '+String(inherited),st=>{
    const r=Object.assign(Object.create({tools:inherited}),req())
    denied(harness(st,false),r)
  })
})
test('no-search rejects tool-bearing and unknown message blocks even without tools',async t=>{
  for(const block of [
    {type:'tool-call',name:'web_search',arguments:'{}'},
    {type:'tool-addition',toolName:'web_search'},
    {type:'tool-removal',toolName:'web_search'},
    {type:'image',data:'synthetic'}
  ])await t.test(block.type,st=>denied(harness(st,false),req({messages:[{content:[block]}]})))
})
test('no-search rejects tool execution even after genuine no-tool stream',async t=>{
  const h=harness(t,false)
  assert.equal(h.stream(req()),1)
  assert.deepEqual(await h.tool({agent:{session:{id:ROOT}},name:'web_search',signal:{aborted:false}}),
    {kind:'deny',reason:'KOUWEN_PUBLIC_TOOL_DENIED'})
  assert.equal(h.next(),1)
  assert.deepEqual(h.read(),{streams:1,tools:0,denied:1})
})
test('search-enabled existing array requirement and exact web tool remain unchanged',async t=>{
  await t.test('omission still denied',st=>denied(harness(st,true),req()))
  await t.test('exact one web',st=>{
    const h=harness(st,true)
    assert.equal(h.stream(req({tools:[{name:'web_search'}]})),1)
    assert.deepEqual(h.read(),{streams:1,tools:0,denied:0})
  })
  await t.test('unknown denied',st=>denied(harness(st,true),req({tools:[{name:'read_file'}]})))
})
test('no-search omission cannot bypass remaining exact current/model/budget/message gate',async t=>{
  for(const [label,extra] of [
    ['aborted',{signal:{aborted:true}}],['foreign',{sessionId:'session-'+'b'.repeat(32)}],
    ['provider',{provider:'other'}],['model',{model:'other'}],['tokens',{maxTokens:1025}],
    ['reasoning',{reasoningEffort:'high'}],['purpose',{purpose:'other'}]
  ])await t.test(label,st=>denied(harness(st,false),req(extra)))
  await t.test('nonarray messages',st=>denied(harness(st,false),req({messages:null})))
  await t.test('oversize payload',st=>denied(harness(st,false),req({messages:[{content:[{type:'text',text:'x'.repeat(66000)}]}]})))
})
