import test from 'node:test'
import assert from 'node:assert/strict'
import {createSpeechReceipts} from '../ordinary-speech.mjs'
const g=(epoch,ordinal)=>({epoch,ordinal,nonce:String(ordinal).repeat(64),requestId:'b'.repeat(24)})
const goal='c'.repeat(64),ref=x=>({...x,goalHash:goal})
test('current complete speech exact once, two sequential receipts, old/replay rejected',()=>{
  const r=createSpeechReceipts(),a=g(1,1),b=g(1,2),c=g(2,1)
  assert.equal(r.begin(a),true)
  assert.equal(r.claim(ref(a),goal),null)
  assert.equal(r.finish(a,goal,()=>true),true)
  assert.equal(r.claim(ref(a),'d'.repeat(64)),false)
  assert.equal(r.claim(ref(a),goal),true)
  assert.equal(r.claim(ref(a),goal),false)
  assert.equal(r.begin(a),false)
  assert.equal(r.begin(b),true)
  assert.equal(r.finish(b,goal,()=>true),true)
  assert.equal(r.begin(c),true)
  assert.equal(r.claim(ref(b),goal),false)
  assert.equal(r.finish(c,goal,()=>true),true)
  assert.equal(r.claim(ref(c),goal),true)
  assert.equal(r.begin(b),false)
})
test('retired in-flight actual grant invalidates late result; next distinct grant allowed',()=>{
  const r=createSpeechReceipts(),a=g(1,1),b=g(1,2)
  assert.equal(r.begin(a),true)
  r.invalidate()
  assert.equal(r.finish(a,goal,()=>true),false)
  assert.equal(r.claim(ref(a),goal),false)
  assert.equal(r.begin(a),false)
  assert.equal(r.begin(b),true)
  assert.equal(r.finish(b,goal,()=>false),false)
  assert.equal(r.claim(ref(b),goal),false)
})

test('previous provider instance cannot authorize an already returned speech receipt after replacement',()=>{
  const r=createSpeechReceipts(),a=g(1,1);let connected=true
  assert.equal(r.begin(a),true)
  assert.equal(r.finish(a,goal,()=>connected),true)
  connected=false
  assert.equal(r.claim(ref(a),goal),false)
  connected=true
  assert.equal(r.claim(ref(a),goal),false)
})
