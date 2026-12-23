import test from 'node:test'
import assert from 'node:assert/strict'
import {createTreeProjection} from './team-projection.mjs'
const owner={taskId:'a'.repeat(32),revision:1,turn:1},root='session-a',child='session-b'
function staged({earlyText=false,source='deepseek_team'}={}){
  const p=createTreeProjection({rootSessionId:root,owner,source});p.bindReceipt('exact-inbox')
  let rs=0,cs=0
  const r=(type,data={})=>p.accept({method:'session.event',params:{sessionId:root,event:{seq:++rs,type,data}}})
  const c=(type,data={})=>p.accept({method:'session.event',params:{sessionId:child,event:{seq:++cs,type,data}}})
  const t=(revision,status,ownerId)=>r('team/task',{version:2,teamId:root,task:{id:'task-1',revision,status,blockedBy:[],...(ownerId?{ownerId}:{})}})
  assert.ok(r('agent/inbox/spliced',{inserted:[{id:'exact-inbox'}]}))
  assert.ok(r('step/start'))
  assert.ok(t(1,'pending'))
  assert.ok(p.accept({method:'subagent.started',params:{parentSessionId:root,childSessionId:child}}))
  assert.ok(c('step/start'));assert.ok(t(2,'in_progress',child))
  assert.ok(r('step/start')) // Parent step starts before the final child lifecycle edge.
  const text=()=>r('assistant/message',{message:{content:[{type:'text',text:'fictional reviewed reply'}]},interrupted:false})
  if(earlyText)assert.ok(text())
  assert.ok(t(3,'completed',child))
  assert.ok(p.accept({method:'subagent.finished',params:{parentSessionId:root,childSessionId:child,agentId:child,provider:'spawn',status:'ok'}}))
  if(!earlyText)assert.ok(text())
  assert.ok(r('turn/end',{reason:{kind:'completed'}}))
  const finished=p.finish({owner,rootSessionId:root,treeWait:true,rootReply:true})
  return {finished,state:p.snapshot()}
}
test('actual post-child public root text constitutes review evidence even when step started before settle',()=>{
  const {finished,state}=staged()
  assert.equal(finished,true)
  assert.equal(state.status,'team-complete')
  assert.deepEqual(state.events.slice(-2).map(e=>e.stage),['root_review','root_complete'])
})
test('early parent text or insufficient fixture child/task count cannot claim actual tree review',()=>{
  assert.equal(staged({earlyText:true}).finished,false)
  assert.equal(staged({source:'dsh_local_fixture'}).finished,false)
})
