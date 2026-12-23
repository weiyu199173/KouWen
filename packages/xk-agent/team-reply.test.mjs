import test from 'node:test'
import assert from 'node:assert/strict'
import {publishTeamReply} from './team-reply.mjs'
const result={answer:'fictional answer',projection:{source:'deepseek_team',status:'team-complete'}}
test('cleanup settles before complete reply reaches private pipe',async()=>{
  const order=[]
  await publishTeamReply(result,'fictional-key',async()=>{await Promise.resolve();order.push('clear')},frame=>order.push(frame.kind))
  assert.deepEqual(order,['clear','suggestion'])
})
test('cleanup failure cannot publish a complete reply',async()=>{
  const output=[]
  await assert.rejects(publishTeamReply(result,'fictional-key',async()=>{throw Error('cleanup failed')},frame=>output.push(frame)))
  assert.deepEqual(output,[])
})
test('wrong source, incomplete tree and credential reflection remain failures even after cleanup',async()=>{
  for(const value of [{...result,projection:{...result.projection,source:'dsh_local_fixture'}},{...result,projection:{...result.projection,status:'incomplete'}},
      {...result,answer:'fictional-key'}]){
    const output=[]
    await publishTeamReply(value,'fictional-key',async()=>{},f=>output.push(f))
    assert.deepEqual(output,[{kind:'team_failure'}])
  }
})
