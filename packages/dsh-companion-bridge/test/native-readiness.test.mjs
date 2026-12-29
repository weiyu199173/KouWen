import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createNativeReadiness} from '../native-readiness.mjs'
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms))
async function eventual(pred){for(let i=0;i<100&&!pred();i++)await pause(5);assert.ok(pred())}
test('initial missing metadata and startup refresh do not permanently retire a never-published lane',async()=>{
 let calls=0,published=[],retired=0
 const r=createNativeReadiness({delay:2,probe:async()=>{if(++calls<3)throw Error('not ready');return 'verified'},
  publish:x=>published.push(x),retire:()=>retired++})
 r.changed();r.start()
 await eventual(()=>r.committed())
 assert.deepEqual(published,['verified']);assert.equal(retired,0)
 r.changed();assert.equal(retired,1);r.changed();r.start();await pause(10);assert.equal(calls,3)
})
test('late positive probe after refresh cannot publish; explicit close retires pending lane',async()=>{
 let finish,published=[],retired=0,calls=0
 const r=createNativeReadiness({delay:2,probe:()=>++calls===1?new Promise(resolve=>{finish=resolve}):Promise.resolve('current'),
  publish:x=>published.push(x),retire:()=>retired++})
 r.start();r.changed();finish('stale')
 await eventual(()=>r.committed());assert.deepEqual(published,['current'])
 r.close();assert.equal(retired,1)
 let resolveLate
 const q=createNativeReadiness({delay:2,probe:()=>new Promise(resolve=>{resolveLate=resolve}),publish:()=>assert.fail('closed'),retire:()=>retired++})
 q.start();q.close();resolveLate('too late');await pause(10)
 assert.equal(retired,2);assert.equal(q.committed(),false)
})
test('never-ready provider is bounded and remains ungranted',async()=>{
 let calls=0,retired=0
 const r=createNativeReadiness({delay:2,maxAttempts:2,probe:async()=>{calls++;throw Error('not configured')},
  publish:()=>assert.fail('not configured'),retire:()=>retired++})
 r.start();await eventual(()=>calls===2);await pause(15);assert.equal(calls,2);assert.equal(r.committed(),false)
 r.close();assert.equal(retired,1)
})
