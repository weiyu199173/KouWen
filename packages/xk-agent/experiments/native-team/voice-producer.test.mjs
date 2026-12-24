/** Isolated repro for the optional voice Team producer. Real locked DSH SDK
 * and official tools; synthetic model at owned 127 only. No Host/UI, live
 * provider, microphone, user source, filesystem tool or OS action.
 */
import test from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { once } from 'node:events'
import { mkdtemp,rm } from 'node:fs/promises'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { prepareTeamSession,runTeamRoot } from '../../team-session.mjs'
import { toBriefingView } from '../../team-projection.mjs'
const source='dsh_voice_team_fixture'
const tools=['subagent','team_task_create','team_task_get','team_task_list','team_task_update']
const text=value=>({type:'text',text:value})
function reply(res,blocks,serial){
  const events=[{type:'message_start',message:{id:'msg_voice_producer_'+serial,model:'deepseek-flash',usage:{input_tokens:3,output_tokens:0}}}]
  blocks.forEach((b,index)=>{
    events.push({type:'content_block_start',index,content_block:b.type==='tool_use'?{...b,input:{}}:{type:'text',text:''}},
      {type:'content_block_delta',index,delta:b.type==='tool_use'?{type:'input_json_delta',partial_json:JSON.stringify(b.input)}:{type:'text_delta',text:b.text}},
      {type:'content_block_stop',index})
  })
  events.push({type:'message_delta',delta:{stop_reason:blocks.some(b=>b.type==='tool_use')?'tool_use':'end_turn'},usage:{output_tokens:1}},{type:'message_stop'})
  res.writeHead(200,{'content-type':'text/event-stream'})
  for(const e of events)res.write('event: '+e.type+'\ndata: '+JSON.stringify(e)+'\n\n')
  res.end()
}
async function exercise(mode,goal){
  const home=await mkdtemp(join(tmpdir(),'kw-voice-team-producer-'))
  const owner={taskId:'a'.repeat(32),revision:1,turn:1},steps=new Map(),events=[],views=[],errors=[]
  let total=0,session,root,goalWitness=false
  const server=createServer(async(req,res)=>{
    try{
      assert.equal(req.method,'POST');assert.equal(req.url,'/v1/messages')
      assert.equal(req.headers['x-api-key'],'offline-fixture')
      assert.ok(++total<=10)
      assert.ok(total<=(await session.admissionEvidence()).streams)
      const chunks=[];let size=0
      for await(const chunk of req){size+=chunk.length;assert.ok(size<262144);chunks.push(chunk)}
      const body=JSON.parse(Buffer.concat(chunks).toString('utf8'))
      assert.equal(body.model,'deepseek-flash');assert.equal(body.max_tokens,512);assert.equal(body.thinking?.type,'disabled')
      assert.deepEqual(body.tools.map(t=>t.name).sort(),tools)
      assert.ok(body.messages.every(m=>Array.isArray(m.content)&&m.content.every(c=>!['image','document'].includes(c.type))))
      const sid=req.headers['x-deepseek-harness-session-id'];assert.equal(typeof sid,'string')
      const n=(steps.get(sid)||0)+1;steps.set(sid,n)
      const raw=JSON.stringify(body.messages)
      const use=(name,input)=>({type:'tool_use',id:'toolu_voice_producer_'+total,name,input})
      // The synthetic MODEL chooses by fixture scenario, never the Host,
      // goal grammar, business topic or actual LLM judgment.
      if(sid===root){
        if(n===1)goalWitness=raw.includes('用户目标\\n'+goal)
        if(mode==='direct'){
          assert.equal(n,1);return reply(res,[text('合成本机直接文字答复')],total)
        }
        if(n===1)return reply(res,[use('team_task_create',{subject:'合成本机核对',description:'内部文字核对',write_scopes:[]})],total)
        if(n===2)return reply(res,[use('subagent',{name:'reviewer',description:'合成内部审阅',prompt:'VOICE_PRODUCER_CHILD 仅本机内部文字核对。'})],total)
        if(raw.includes('VOICE_PRODUCER_CHILD_DONE'))return reply(res,[text('VOICE_PRODUCER_ROOT_REVIEW_COMPLETE')],total)
        return reply(res,[text('内部子任务仍在等待，未完成')],total)
      }
      assert.equal(mode,'team');assert.ok(raw.includes('VOICE_PRODUCER_CHILD'))
      if(n===1)return reply(res,[use('team_task_update',{task_id:'task-1',expected_revision:1,action:'claim'})],total)
      if(n===2)return reply(res,[use('team_task_update',{task_id:'task-1',expected_revision:2,action:'complete'})],total)
      if(n===3)return reply(res,[text('VOICE_PRODUCER_CHILD_DONE')],total)
      throw Error('Unexpected child step')
    }catch(e){
      errors.push(String(e?.message??'fixture refused'))
      if(!res.headersSent)res.writeHead(409,{'content-type':'application/json'})
      res.end(JSON.stringify({error:{message:'fixture refused'}}))
    }
  })
  try{
    server.listen(0,'127.0.0.1');await once(server,'listening')
    const port=server.address().port
    // Non-fake key is rejected *before* a harness launches, no validation
    // request or fallback. The real production Team source is unchanged.
    await assert.rejects(prepareTeamSession({home,owner,source,fixturePort:port,apiKey:'not-the-fixture-key',
      consent:'fictional',streamBudget:10}),/Invalid authorized Team source/)
    session=await prepareTeamSession({home,owner,source,fixturePort:port,apiKey:'offline-fixture',consent:'fictional',streamBudget:10})
    root=session.root.id
    const result=await runTeamRoot(session,{goal,signal:new AbortController().signal,
      onEvent:e=>events.push(e),onSnapshot:s=>views.push(s)})
    assert.deepEqual(errors,[])
    assert.equal(goalWitness,true)
    assert.equal(result.rootTreeWait,true)
    assert.equal(result.admission.streams,total)
    assert.equal(result.admission.deniedStreams,0)
    assert.equal(result.projection.source,source)
    assert.equal(result.projection.status,'fixture-complete')
    assert.equal(result.projection.projectionIncomplete,false)
    assert.equal(result.projection.events.at(-1).stage,'root_complete')
    assert.equal(toBriefingView(result.projection,owner),null) // never legacy local source
    const mapped=toBriefingView(result.projection,owner,source);assert.ok(mapped)
    if(mode==='direct'){
      assert.equal(total,1);assert.equal(steps.size,1)
      assert.equal(result.answer,'合成本机直接文字答复')
      assert.deepEqual(result.projection.children,[]);assert.deepEqual(result.projection.teamTasks,[])
      assert.deepEqual(result.projection.events.map(e=>e.stage),['root_received','root_step','root_complete'])
      assert.equal(result.admission.childStarts,0);assert.equal(result.admission.taskCreates,0)
      assert.doesNotMatch(mapped.facts.at(-1).title,/汇总|子任务|子智能体/)
    }else{
      assert.ok(total>1&&total<=10);assert.equal(steps.size,2)
      assert.equal(result.answer,'VOICE_PRODUCER_ROOT_REVIEW_COMPLETE')
      assert.equal(result.admission.childStarts,1);assert.equal(result.admission.childSettled,1);assert.equal(result.admission.taskCreates,1)
      const ids=events.filter(e=>e.method==='subagent.started'&&e.params.parentSessionId===root).map(e=>e.params.childSessionId)
      assert.equal(ids.length,1);assert.ok(steps.has(ids[0]))
      const actual=events.filter(e=>e.method==='session.event'&&e.params.sessionId===root&&e.params.event.type==='team/task').map(e=>e.params.event.data.task)
      assert.deepEqual(actual.map(t=>[t.revision,t.status]),[[1,'pending'],[2,'in_progress'],[3,'completed']])
      assert.equal(actual[1].ownerId,ids[0]);assert.equal(actual[2].ownerId,ids[0])
      assert.deepEqual(result.projection.children.map(c=>[c.id,c.state]),[['child-1','settled']])
      assert.deepEqual(result.projection.teamTasks.map(t=>[t.teamTaskId,t.status,t.ownerId]),[['task-1','completed','child-1']])
      assert.ok(result.projection.events.find(e=>e.stage==='root_review'))
      assert.ok(result.projection.events.find(e=>e.stage==='child_settled').sequence<result.projection.events.find(e=>e.stage==='root_review').sequence)
      assert.ok(result.projection.events.find(e=>e.stage==='task_completed').sequence<result.projection.events.find(e=>e.stage==='root_review').sequence)
    }
    assert.ok(views.every(v=>toBriefingView(v,owner,source)))
    return {requests:total,children:result.admission.childStarts,tasks:result.admission.taskCreates,terminal:result.projection.status}
  }finally{
    if(session)await session.close()
    server.closeAllConnections();await new Promise(resolve=>server.close(resolve))
    await rm(home,{recursive:true,force:true})
  }
}
test('the same optional Team SDK can directly answer one complete natural goal without fake review or child', {timeout:35000},async()=>{
  const r=await exercise('direct','请用简单文字解释日照与树荫的关系')
  console.log(JSON.stringify(r))
})
test('a synthetic model can instead choose actual official child and ledger tools, then settle root', {timeout:35000},async()=>{
  const r=await exercise('team','帮我组织一份虚构读书计划的两条思路')
  console.log(JSON.stringify(r))
})
