import test from 'node:test'
import assert from 'node:assert/strict'
import {EventEmitter} from 'node:events'
import {revisionChannel,revisionReadyProof,applyRevisionFixture} from '../revision-official-plugin.mjs'
import {apply} from '../index.mjs'

class OwnedLocalPipe extends EventEmitter {
  destroyed=false;written=[]
  write(b){this.written.push(b);return true}
}
test('no real or default call enters the isolated two-final plugin',()=>{
  const forbidden=new Proxy({}, {get(){throw Error('unexpected service access')}})
  assert.equal(applyRevisionFixture(forbidden,{fixtureOrigin:'https://api.deepseek.com'}),false)
  assert.equal(applyRevisionFixture(forbidden,{fixtureOrigin:'http://127.0.0.1:1234',route:()=>true}),false)
})
test('private bounded channel handles fragments and rejects any fourth envelope',async()=>{
  const socket=new OwnedLocalPipe(),abort=new AbortController(),ch=revisionChannel(socket,abort)
  socket.emit('data',Buffer.from('{"kind":"fi'))
  socket.emit('data',Buffer.from('rst"}\n{"kind":"onset"}\n{"kind":"second"}\n'))
  assert.deepEqual(await ch.read(),{kind:'first'})
  assert.deepEqual(await ch.read(),{kind:'onset'})
  assert.deepEqual(await ch.read(),{kind:'second'})
  assert.equal(ch.send({kind:'reply'}),true)
  assert.equal(socket.written[0].toString(),'{"kind":"reply"}\n')
  socket.emit('data',Buffer.from('{"kind":"second"}\n'))
  assert.equal(abort.signal.aborted,true)
  assert.equal(ch.send({kind:'reply'}),false)
  await assert.rejects(ch.read())
})
test('control HMAC is exact batch/task/revision/request/nonce, not a generic ready',()=>{
  const secret='a'.repeat(64),batch='b'.repeat(32),g={taskId:'c'.repeat(32),revision:1,requestId:'d'.repeat(24),nonce:'e'.repeat(64)}
  const proof=revisionReadyProof(secret,batch,g)
  assert.match(proof,/^[a-f0-9]{64}$/)
  for(const changed of [{...g,revision:2},{...g,requestId:'f'.repeat(24)},{...g,nonce:'f'.repeat(64)}])
    assert.notEqual(revisionReadyProof(secret,batch,changed),proof)
  assert.notEqual(revisionReadyProof(secret,'e'.repeat(32),g),proof)
})

test('explicit dual flag cannot activate a real paired Desktop or old P7 route',()=>{
 const fields={DSH_KOUWEN_REVISION_FIXTURE:'1',DSH_KOUWEN_PAIR_ID:'a'.repeat(32),DSH_KOUWEN_PAIR_SECRET:'b'.repeat(64),XDG_RUNTIME_DIR:'/tmp/fixture',XDG_DATA_HOME:'/tmp/fixture',DSH_KOUWEN_VOICE_PREVIEW:'1'}
 const old=Object.fromEntries(Object.keys(fields).map(k=>[k,process.env[k]]))
 try {
  Object.assign(process.env,fields)
  apply(new Proxy({}, {get(){throw Error('old or real service accessed')}}),{})
 } finally {for(const [k,v] of Object.entries(old)){if(v===undefined)delete process.env[k];else process.env[k]=v}}
})
