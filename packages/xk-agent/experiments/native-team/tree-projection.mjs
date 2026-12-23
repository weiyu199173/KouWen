/** Isolated read-only bridge from pinned DSH SDK events to the pet's
 * future task/brief/detail lane. One root prompt, two direct spawn children,
 * two Team tasks. No child resumption, permission, scheduler or model.
 * Never forward Session ids, prompts, raw errors/tool data/text/CoT. */
const str=v=>typeof v==='string'&&v.length>0&&v.length<=256
const n=v=>Number.isSafeInteger(v)&&v>=0
const positive=v=>n(v)&&v>0
const own=v=>v&&typeof v.taskId==='string'&&/^[a-f0-9]{32}$/.test(v.taskId)&&positive(v.revision)&&positive(v.turn)
const same=(a,b)=>own(a)&&own(b)&&a.taskId===b.taskId&&a.revision===b.revision&&a.turn===b.turn
const teamId=v=>typeof v==='string'&&/^task-[1-9][0-9]{0,5}$/.test(v)
const statuses=new Set(['pending','in_progress','completed','deleted'])
const maxEvents=48
const notes=Object.freeze({
  root_received:['主智能体已收到本机请求','官方 DSH 已记录本次本机队列收件；不代表服务端接收。',false],
  root_step:['主智能体开始本轮模型步骤','正在准备本机虚构文字协作，不代表远端收到。',false],
  child_created:['子智能体已创建','官方子 Session 已建立；尚不证明开始模型步骤。',false],
  child_working:['子智能体正在工作','官方子 Session 已开始模型步骤；非电脑操作。',false],
  child_settled:['子智能体运行已结束','官方子运行已返回，主智能体仍需核对；非电脑操作回执。',false],
  child_failed:['子智能体运行未正常结束','官方子运行报告非成功；相关任务结果尚未核实。',true],
  task_pending:['任务已登记','官方 Team 账本登记待办。依赖未满足时不能领办。',false],
  task_update:['任务安排已更新','官方 Team 账本更新归属或依赖。',false],
  task_working:['任务已由智能体领办','官方 Team 账本报告进行中；未核实外部效果。',false],
  task_completed:['任务已登记完成','智能体在官方 Team 账本标记完成，待主智能体核对；非电脑操作回执。',true],
  task_deleted:['任务已从 Team 移除','官方账本已记录删除状态；不代表已完成。',true],
  root_review:['主智能体开始汇总','两个子运行和账本均已返回，等待父级最终结果与整树停止。',false],
  root_complete:['主智能体已汇总本次演练','本机虚构团队答复、账本与整树等待均已核对；不代表真实模型或电脑操作。',true],
  root_incomplete:['团队演练结果未完整核实','没有完整成功依据，不要把未完任务标为完成。',true],
  root_withdrawn:['本机已撤回团队委托','已阻断旧结果和通知；先前已送达的内容及外部结果仍需核对。',true]
})
function labelFor(row){return row.ordinal===0?'主智能体':'子智能体 '+row.ordinal}
/** owner is assigned by the current trusted local Host (synthetic in QA),
 * rootSessionId and messageId remain private. Bind the true SDK prompt receipt
 * before interpreting the first selected inbox event. */
export function createTreeProjection({rootSessionId:root,owner}){
  if(!str(root)||!own(owner))throw Error('invalid exact root scope')
  const scope=Object.freeze({taskId:owner.taskId,revision:owner.revision,turn:owner.turn})
  const nodes=new Map([[root,{ordinal:0,key:'lead',state:'awaiting-receipt',last:-1}]])
  const tasks=new Map(), briefEvents=[]
  let receipt=null,received=false,live=true,overall='observing',reviewing=false
  let rootTextSeq=-1,rootTerminalSeq=-1,lastChildSettlement=0,rootTerminalObserved=0
  let incomplete=false
  const rootRow=nodes.get(root)
  function emit(stage,subject={}){
    if(briefEvents.length>=maxEvents){incomplete=true;return false}
    const [title,summary,fixed]=notes[stage]
    const label=subject.childId?labelFor([...nodes.values()].find(r=>r.key===subject.childId)):
      subject.teamTaskId?'子任务 '+subject.teamTaskId.slice(5):''
    briefEvents.push(Object.freeze({sequence:briefEvents.length+1,stage,...subject,
      title:label?title+' · '+label:title,summary,fixed}))
    return true
  }
  function bindReceipt(messageId){
    if(!live||receipt!==null||!str(messageId))return false
    receipt=messageId;return true
  }
  const allFinished=()=>nodes.size===3&&[...nodes.values()].every(r=>r.ordinal===0||r.state==='settled')&&
    tasks.size===2&&[...tasks.values()].every(t=>t.status==='completed')
  function updateTask(row,e){
    const d=e.data,t=d?.task
    if(d?.version!==2||d.teamId!==root||!t||!teamId(t.id)||!positive(t.revision)||!statuses.has(t.status)||
      !Array.isArray(t.blockedBy)||t.blockedBy.length>2||new Set(t.blockedBy).size!==t.blockedBy.length||
      t.blockedBy.some(x=>!teamId(x)||!tasks.has(x)||x===t.id)||
      (t.ownerId!==undefined&&!nodes.has(t.ownerId))||
      (t.status==='in_progress'||t.status==='completed')&&!nodes.has(t.ownerId))return false
    const old=tasks.get(t.id)
    if(old?t.revision!==old.teamTaskRevision+1:t.revision!==1||tasks.size>=2||t.status!=='pending')return false
    const walk=(id,seen=new Set())=>{
      if(id===t.id||seen.has(id))return false
      return (tasks.get(id)?.blockedBy??[]).every(dep=>walk(dep,new Set([...seen,id])))
    }
    if(!t.blockedBy.every(dep=>walk(dep)))return false
    const ownerId=t.ownerId===undefined?null:nodes.get(t.ownerId).key
    const next={teamTaskId:t.id,teamTaskRevision:t.revision,status:t.status,ownerId,
      blockedBy:[...t.blockedBy],title:'子任务 '+t.id.slice(5)}
    tasks.set(t.id,next);row.last=e.seq
    const changed=!old||old.status!==next.status
    const meaningful=changed||old.ownerId!==ownerId||JSON.stringify(old.blockedBy)!==JSON.stringify(next.blockedBy)
    if(meaningful){
      const stage=changed?{pending:'task_pending',in_progress:'task_working',completed:'task_completed',deleted:'task_deleted'}[t.status]:'task_update'
      emit(stage,{teamTaskId:t.id,teamTaskRevision:t.revision})
    }
    return true
  }
  function accept(msg){
    if(!live||receipt===null||!msg||typeof msg!=='object')return false
    const p=msg.params
    if(!p||typeof p!=='object')return false
    if(!received){
      // Only the exact root durable enqueue record for this prompt establishes
      // the lane. Read its opaque ID only; not inserted message contents.
      const e=p.event
      if(msg.method!=='session.event'||p.sessionId!==root||e?.type!=='agent/inbox/spliced'||
        !n(e.seq)||!Array.isArray(e.data?.inserted)||!e.data.inserted.some(m=>m?.id===receipt))return false
      received=true;rootRow.last=e.seq;rootRow.state='received';emit('root_received');return true
    }
    if(msg.method==='subagent.started'){
      if(p.parentSessionId!==root||!str(p.childSessionId)||nodes.has(p.childSessionId)||nodes.size>=3)return false
      const ordinal=nodes.size,key='child-'+ordinal
      nodes.set(p.childSessionId,{ordinal,key,state:'created',last:-1})
      emit('child_created',{childId:key});return true
    }
    if(msg.method==='subagent.finished'){
      const row=nodes.get(p.childSessionId)
      if(p.parentSessionId!==root||p.agentId!==p.childSessionId||p.provider!=='spawn'||
         !row||row.ordinal===0||['settled','failed'].includes(row.state)||!['ok','error'].includes(p.status))return false
      row.state=p.status==='ok'?'settled':'failed'
      emit(row.state==='settled'?'child_settled':'child_failed',{childId:row.key})
      lastChildSettlement=briefEvents.length
      return true
    }
    if(msg.method!=='session.event')return false
    const row=nodes.get(p.sessionId),e=p.event
    if(!row||!e||!n(e.seq)||e.seq<=row.last||!str(e.type))return false
    if(p.sessionId===root&&e.type==='team/task')return updateTask(row,e)
    if(e.type==='step/start'){
      if(row.ordinal&&row.state==='created'){
        row.last=e.seq;row.state='working';emit('child_working',{childId:row.key});return true
      }
      if(row.ordinal===0){
        row.last=e.seq
        if(row.state==='received'){row.state='working';emit('root_step')}
        if(allFinished()&&!reviewing){reviewing=true;row.state='reviewing';emit('root_review')}
        return true
      }
    }
    // Read public event kind and terminal enum only. Caller provides the
    // exact verified root text evidence at finish; no assistant content.
    if(p.sessionId===root&&e.type==='assistant/message'&&e.data?.interrupted!==true){
      rootTextSeq=e.seq;row.last=e.seq;return true
    }
    if(p.sessionId===root&&e.type==='turn/end'){
      row.last=e.seq;rootTerminalSeq=e.data?.reason?.kind==='completed'?e.seq:-1
      rootTerminalObserved=briefEvents.length
      return true
    }
    return false
  }
  function snapshot(){
    return {schema:1,source:'dsh_local_fixture',...scope,status:overall,
      root:{id:'lead',title:'主智能体',state:rootRow.state},
      children:[...nodes.values()].filter(r=>r.ordinal).map(r=>({id:r.key,title:labelFor(r),state:r.state,
        taskIds:[...tasks.values()].filter(t=>t.ownerId===r.key).map(t=>t.teamTaskId)})),
      teamTasks:[...tasks.values()].map(t=>({...t,blockedBy:[...t.blockedBy],ready:t.status==='pending'&&
        t.blockedBy.every(id=>tasks.get(id)?.status==='completed')})),
      events:briefEvents.map(e=>({...e})),projectionIncomplete:incomplete}
  }
  function finish(proof){
    if(!live||!received||!same(scope,proof?.owner)||proof.rootSessionId!==root||
       proof.treeWait!==true||proof.rootReply!==true||!allFinished()||incomplete||
       rootTextSeq<0||rootTerminalSeq<=rootTextSeq||rootTerminalObserved<lastChildSettlement)return false
    if(!emit('root_complete'))return false
    rootRow.state='settled';overall='fixture-complete';live=false;return true
  }
  function fail(proof){
    if(!live||!same(scope,proof?.owner)||proof.rootSessionId!==root||proof.treeWait!==true)return false
    if(!emit('root_incomplete'))return false
    rootRow.state='unconfirmed';overall='incomplete';live=false;return true
  }
  function withdraw(owner){
    if(!live||!same(scope,owner))return false
    emit('root_withdrawn');rootRow.state='withdrawn-locally';live=false;overall='withdrawn-locally';return true
  }
  return {bindReceipt,accept,snapshot,finish,fail,withdraw}
}
