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
export function createTreeProjection({rootSessionId:root,owner,source="dsh_local_fixture"}){
  if(!str(root)||!own(owner)||!['dsh_local_fixture','deepseek_team'].includes(source))throw Error('invalid exact root scope')
  const scope=Object.freeze({taskId:owner.taskId,revision:owner.revision,turn:owner.turn})
  const nodes=new Map([[root,{ordinal:0,key:'lead',state:'awaiting-receipt',last:-1}]])
  const tasks=new Map(), briefEvents=[]
  let receipt=null,received=false,live=true,overall='observing',reviewing=false
  let rootTextSeq=-1,rootTerminalSeq=-1,lastChildSettlement=0,rootTerminalObserved=0,rootTextObserved=-1
  let incomplete=false
  const rootRow=nodes.get(root)
  function emit(stage,subject={}){
    if(briefEvents.length>=maxEvents){incomplete=true;return false}
    const [title,summary,fixed]=notes[stage]
    const label=subject.childId?labelFor([...nodes.values()].find(r=>r.key===subject.childId)):
      subject.teamTaskId?'子任务 '+subject.teamTaskId.slice(5):''
    briefEvents.push(Object.freeze({sequence:briefEvents.length+1,stage,...subject,
      title:label?title+' · '+label:title,summary:source==='deepseek_team'?summary.replaceAll('本机虚构','本轮').replaceAll('演练','团队请求'):summary,fixed}))
    return true
  }
  function bindReceipt(messageId){
    if(!live||receipt!==null||!str(messageId))return false
    receipt=messageId;return true
  }
  const allFinished=()=> (source==='dsh_local_fixture'?nodes.size===3&&tasks.size===2:nodes.size>=2&&tasks.size>=1)&&
    [...nodes.values()].every(r=>r.ordinal===0||r.state==='settled')&&
    [...tasks.values()].every(t=>t.status==='completed')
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
    if(meaningful||source==="deepseek_team"){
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
      row.last=e.seq
      // Require an actual public root text block, not just an assistant tool
      // call. If child settlement became visible between step/start and
      // this public text, that real text is itself review evidence. Never
      // synthesize root review from wait/idle or a static terminal row.
      if(Array.isArray(e.data?.message?.content)&&e.data.message.content.some(b=>b?.type==='text'&&typeof b.text==='string'&&b.text.trim())){
        rootTextSeq=e.seq;rootTextObserved=briefEvents.length
        if(allFinished()&&!reviewing){reviewing=true;row.state='reviewing';emit('root_review')}
      }
      return true
    }
    if(p.sessionId===root&&e.type==='turn/end'){
      row.last=e.seq;rootTerminalSeq=e.data?.reason?.kind==='completed'?e.seq:-1
      rootTerminalObserved=briefEvents.length
      return true
    }
    return false
  }
  function snapshot(){
    return {schema:1,source,...scope,status:overall,
      root:{id:'lead',title:'主智能体',state:rootRow.state},
      children:[...nodes.values()].filter(r=>r.ordinal).map(r=>({id:r.key,title:labelFor(r),state:r.state,
        taskIds:[...tasks.values()].filter(t=>t.ownerId===r.key).map(t=>t.teamTaskId)})),
      teamTasks:[...tasks.values()].map(t=>({...t,blockedBy:[...t.blockedBy],ready:t.status==='pending'&&
        t.blockedBy.every(id=>tasks.get(id)?.status==='completed')})),
      events:briefEvents.map(e=>({...e})),projectionIncomplete:incomplete}
  }
  function finish(proof){
    if(!live||!received||!same(scope,proof?.owner)||proof.rootSessionId!==root||!reviewing||
       proof.treeWait!==true||proof.rootReply!==true||!allFinished()||incomplete||
       rootTextSeq<0||rootTerminalSeq<=rootTextSeq||rootTextObserved<lastChildSettlement||rootTerminalObserved<lastChildSettlement)return false
    if(!emit('root_complete'))return false
    rootRow.state='settled';overall=source==='dsh_local_fixture'?'fixture-complete':'team-complete';live=false;return true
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

/** Presentation-side validator/mapper for one CURRENT authenticated Host
 * read, expectedOwner supplied independently by the local Host. Returns
 * facts matching the original common-flow projectFacts shape. Callers
 * still apply its deduplication, queue and 3-card geometry. One parent row,
 * real child/task detail; no extra task record per notification.
 * The isolated fixture source is the only recognized source here. */
export function toBriefingView(s,expectedOwner){
  if(!s||s.schema!==1||s.source!=='dsh_local_fixture'||!same(s,expectedOwner)||
    !['observing','fixture-complete','incomplete','withdrawn-locally'].includes(s.status)||
    s.projectionIncomplete!==false||!Array.isArray(s.children)||s.children.length>2||
    !Array.isArray(s.teamTasks)||s.teamTasks.length>2||!Array.isArray(s.events)||s.events.length>maxEvents)return null
  const owner={taskId:s.taskId,revision:s.revision,turn:s.turn}
  const children=new Map(),tasks=new Map()
  for(const c of s.children){
    if(!c||!/^child-[12]$/.test(c.id)||children.has(c.id)||
      !['created','working','settled','failed'].includes(c.state))return null
    children.set(c.id,{id:c.id,title:'子智能体 '+c.id.slice(6),state:c.state})
  }
  for(const t of s.teamTasks){
    if(!t||!teamId(t.teamTaskId)||tasks.has(t.teamTaskId)||!positive(t.teamTaskRevision)||
      !statuses.has(t.status)||!Array.isArray(t.blockedBy)||t.blockedBy.length>2||
      new Set(t.blockedBy).size!==t.blockedBy.length||t.blockedBy.some(x=>!teamId(x)||x===t.teamTaskId)||
      (t.ownerId!=='lead'&&t.ownerId!==null&&!children.has(t.ownerId))||
      (t.status==='completed'||t.status==='in_progress')&&t.ownerId===null)return null
    tasks.set(t.teamTaskId,{teamTaskId:t.teamTaskId,teamTaskRevision:t.teamTaskRevision,status:t.status,
      ownerId:t.ownerId,blockedBy:[...t.blockedBy],title:'子任务 '+t.teamTaskId.slice(5)})
  }
  const walk=(id,seen=new Set())=>tasks.has(id)&&!seen.has(id)&&
    tasks.get(id).blockedBy.every(dep=>walk(dep,new Set([...seen,id])))
  if([...tasks.keys()].some(id=>!walk(id)))return null
  for(const t of tasks.values())t.ready=t.status==='pending'&&t.blockedBy.every(id=>tasks.get(id).status==='completed')
  for(const c of children.values())c.taskIds=[...tasks.values()].filter(t=>t.ownerId===c.id).map(t=>t.teamTaskId)
  const stagesByTask=new Map(),stagesByChild=new Map(),facts=[]
  let terminal=null,rootStarted=false,rootReview=false
  for(const [i,e] of s.events.entries()){
    if(!e||e.sequence!==i+1||!Object.hasOwn(notes,e.stage)||terminal!==null)return null
    const [caption,summary,fixed]=notes[e.stage]
    if(e.fixed!==fixed)return null
    let label='',subject={}
    if(e.stage.startsWith('child_')){
      const c=children.get(e.childId),prior=stagesByChild.get(e.childId)
      if(!c||e.teamTaskId!==undefined||e.teamTaskRevision!==undefined||
        (e.stage==='child_created'?prior!==undefined:e.stage==='child_working'?prior!=='child_created':
         !['child_created','child_working'].includes(prior)))return null
      stagesByChild.set(e.childId,e.stage);label=c.title;subject={childId:e.childId}
    }else if(e.stage.startsWith('task_')){
      const t=tasks.get(e.teamTaskId),prior=stagesByTask.get(e.teamTaskId)??0
      if(!t||e.childId!==undefined||!positive(e.teamTaskRevision)||e.teamTaskRevision<=prior||
        e.teamTaskRevision>t.teamTaskRevision||prior===0&&(e.stage!=='task_pending'||e.teamTaskRevision!==1))return null
      stagesByTask.set(e.teamTaskId,e.teamTaskRevision);label=t.title
      subject={teamTaskId:e.teamTaskId,teamTaskRevision:e.teamTaskRevision}
    }else{
      if(e.childId!==undefined||e.teamTaskId!==undefined||e.teamTaskRevision!==undefined)return null
      if(e.stage==='root_received'&&i!==0||i===0&&!['root_received','root_withdrawn'].includes(e.stage))return null
      if(e.stage==='root_step'){if(rootStarted)return null;rootStarted=true}
      if(e.stage==='root_review'){if(rootReview)return null;rootReview=true}
      if(['root_complete','root_incomplete','root_withdrawn'].includes(e.stage))terminal=e.stage
    }
    // Reconstruct caption from approved generic labels and enums, not
    // serialized title/summary or any extra field.
    facts.push({kind:'dsh',...owner,eventSeq:e.sequence,status:'team-'+e.stage,
      title:label?caption+' · '+label:caption,summary,fixed,...subject})
  }
  if(s.status==='observing'?terminal!==null:terminal!=={'fixture-complete':'root_complete',
      incomplete:'root_incomplete','withdrawn-locally':'root_withdrawn'}[s.status])return null
  if(s.status==='fixture-complete'&&(children.size!==2||tasks.size!==2||
    [...children.values()].some(c=>c.state!=='settled')||[...tasks.values()].some(t=>t.status!=='completed')))return null
  const observedOnly=s.status==='withdrawn-locally'||s.status==='incomplete'
  return {facts,taskRow:{...owner,title:'本机 DSH 团队演练',status:s.status,children:children.size,teamTasks:tasks.size,
    detailAvailable:true},detail:{...owner,observedOnly,
      children:[...children.values()],teamTasks:[...tasks.values()]}}
}
