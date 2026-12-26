import test from 'node:test'
import assert from 'node:assert/strict'
import {EventEmitter} from 'node:events'
import {ownSocketLifetime} from '../owner-memory-socket.mjs'
class Socket extends EventEmitter{
  destroys=0
  destroy(){this.destroys++}
}
test('physical close and carrier error retire the exact in-flight local authorization',()=>{
  for(const event of ['close','error']){
    const s=new Socket(),parent=new AbortController(),deadline=new AbortController()
    const l=ownSocketLifetime(s,parent.signal,deadline.signal)
    assert.equal(l.signal.aborted,false)
    s.emit(event,Error('virtual peer loss'))
    assert.equal(l.signal.aborted,true);assert.equal(s.destroys,1)
    l.retire()
    assert.equal(s.listenerCount('close'),0);assert.equal(s.listenerCount('error'),0)
  }
})
test('known completion and old retired socket do not revoke another exchange',()=>{
  const old=new Socket(),next=new Socket(),p=new AbortController(),d=new AbortController()
  const a=ownSocketLifetime(old,p.signal,d.signal),b=ownSocketLifetime(next,p.signal,d.signal)
  a.retire();old.emit('close');assert.equal(a.signal.aborted,false);assert.equal(b.signal.aborted,false)
  p.abort();assert.equal(b.signal.aborted,true);assert.equal(next.destroys,1);assert.equal(old.destroys,0)
  b.retire()
})
