import assert from 'node:assert/strict'
import test from 'node:test'
import {createIndependentRootWeb,publicSourceURL} from './independent-root-web.mjs'
function fixture({ready=true,result={content:'虚构结果',sources:[{url:'https://example.org/a',title:'虚构来源',snippet:'来源内容'}],truncated:false}}={}){
 const owner={},route={provider:'deepseek-official',model:'selected',reasoningEffort:'high'},q={requestId:'1'.repeat(24),query:'fictional fresh public information'}
 let chosen=route,current=true,calls=[]
 const web={listProviders:()=>({search:[{id:'configured'}]}),searchReady:async r=>{assert.equal(r,route.provider);return ready},
  search:async(r,signal)=>{calls.push([r,signal]);return typeof result==='function'?result(signal):result}}
 const ctx={get:n=>n==='web'?web:{currentSelection:()=>chosen}}
 // actual provider view has stable object identity
 const defaults={currentSelection:()=>chosen};ctx.get=n=>n==='web'?web:defaults
 const a=createIndependentRootWeb(ctx,{owner,verifyCurrentQuery:x=>x===q,current:()=>current})
 return {a,owner,route,q,calls,stop:()=>current=false}
}
test('official normalized sources and actual route, no fallback or duplicate',async()=>{
 const f=fixture(),signal=new AbortController().signal
 assert.equal(f.a.available(),true)
 const r=await f.a.run(f.owner,f.q,f.route,signal)
 assert.equal(r.status,'completed');assert.deepEqual(r.sources,[{url:'https://example.org/a',title:'虚构来源',snippet:'来源内容'}])
 assert.deepEqual(f.calls[0][0],{query:f.q.query,maxResults:10,llmProvider:'deepseek-official'})
 assert.equal((await f.a.run(f.owner,f.q,f.route,signal)).status,'not_admitted');assert.equal(f.calls.length,1)
})
test('no sources or private URLs never claim verified answer; missing credential and revoked input do not dispatch',async()=>{
 const f=fixture({result:{content:'unsubstantiated',sources:[{url:'http://localhost/private'},{url:'https://example.org/?token=secret'}],truncated:false}})
 assert.equal(publicSourceURL('https://www.example.org/a'),true);assert.equal(publicSourceURL('file:///private'),false)
 assert.deepEqual(await f.a.run(f.owner,f.q,f.route,new AbortController().signal),{kind:'root-web-result',status:'empty'})
 const g=fixture({ready:false});assert.equal((await g.a.run(g.owner,g.q,g.route,new AbortController().signal)).status,'not_admitted');assert.equal(g.calls.length,0)
 const h=fixture();h.stop();assert.equal((await h.a.run(h.owner,h.q,h.route,new AbortController().signal)).status,'not_admitted');assert.equal(h.calls.length,0)
})
test('late or failed real attempt is unknown, never re-dispatched',async()=>{
 let f
 f=fixture({result:()=>{f.stop();return {sources:[{url:'https://example.org'}],truncated:false}}})
 const r=await f.a.run(f.owner,f.q,f.route,new AbortController().signal);assert.equal(r.status,'unknown')
 assert.equal((await f.a.run(f.owner,f.q,f.route,new AbortController().signal)).status,'not_admitted');assert.equal(f.calls.length,1)
 const g=fixture({result:()=>{throw Error('synthetic provider error')}});assert.equal((await g.a.run(g.owner,g.q,g.route,new AbortController().signal)).status,'unknown');assert.equal(g.calls.length,1)
})
