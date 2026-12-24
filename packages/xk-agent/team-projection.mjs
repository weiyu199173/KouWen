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
  const voice=source==='dsh_voice_team_fixture'
  if(!str(root)||!own(owner)||!['dsh_local_fixture','deepseek_team','dsh_voice_team_fixture'].includes(source))throw Error('invalid exact root scope')
  const scope=Object.freeze({taskId:owner.taskId,revision:owner.revision,turn:owner.turn})
  const nodes=new Map([[root,{ordinal:0,key:'lead',state:'awaiting-receipt',last:-1}]])
  const tasks=new Map(), briefEvents=[]
  let receipt=null,received=false,live=true,overall='observing',reviewing=false,directTextReady=false
  let rootTextSeq=-1,rootTerminalSeq=-1,lastChildSettlement=0,rootTerminalObserved=0,rootTextObserved=-1,voiceTerminalSealed=false
  let incomplete=false
  const rootRow=nodes.get(root)
  const rejectVoice=()=>{if(voice)incomplete=true;return false}
  const emptyVoiceTree=()=>voice&&nodes.size===1&&tasks.size===0
  function emit(stage,subject={}){
    if(briefEvents.length>=maxEvents){incomplete=true;return false}
    let [title,summary,fixed]=notes[stage]
    if(emptyVoiceTree()&&stage==='root_complete'){
      title='本机文字答复已返回';summary='本机虚构模型直接答复；未创建子智能体或账本任务，非真实模型或电脑操作。'
    }else if(voice&&stage==='root_review')summary='实际子会话与账本已返回，等待父级最终结果与整树结束。'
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
  const allFinished=()=> (voice?(emptyVoiceTree()||nodes.size===2&&tasks.size===1):
    source==='dsh_local_fixture'?nodes.size===3&&tasks.size===2:nodes.size>=2&&tasks.size>=1)&&
    [...nodes.values()].every(r=>r.ordinal===0||r.state==='settled')&&
    [...tasks.values()].every(t=>t.status==='completed'&&(!voice||t.ownerId==='child-1'))
  function updateTask(row,e){
    if(voice&&(reviewing||directTextReady))return rejectVoice()
    const d=e.data,t=d?.task
    if(d?.version!==2||d.teamId!==root||!t||!teamId(t.id)||!positive(t.revision)||!statuses.has(t.status)||
      !Array.isArray(t.blockedBy)||t.blockedBy.length>2||new Set(t.blockedBy).size!==t.blockedBy.length||
      t.blockedBy.some(x=>!teamId(x)||!tasks.has(x)||x===t.id)||
      (t.ownerId!==undefined&&!nodes.has(t.ownerId))||
      (t.status==='in_progress'||t.status==='completed')&&!nodes.has(t.ownerId))return rejectVoice()
    const old=tasks.get(t.id)
    if(old?t.revision!==old.teamTaskRevision+1:t.revision!==1||tasks.size>=(voice?1:2)||t.status!=='pending')return rejectVoice()
    if(voice){
      if(['in_progress','completed'].includes(t.status)&&nodes.get(t.ownerId)?.ordinal!==1)return rejectVoice()
      if(old){
        const transitions={pending:['pending','in_progress','deleted'],in_progress:['in_progress','completed','deleted'],
          completed:['completed'],deleted:[]}
        if(!transitions[old.status].includes(t.status))return rejectVoice()
      }
    }
    const walk=(id,seen=new Set())=>{
      if(id===t.id||seen.has(id))return false
      return (tasks.get(id)?.blockedBy??[]).every(dep=>walk(dep,new Set([...seen,id])))
    }
    if(!t.blockedBy.every(dep=>walk(dep)))return rejectVoice()
    const ownerId=t.ownerId===undefined?null:nodes.get(t.ownerId).key
    const next={teamTaskId:t.id,teamTaskRevision:t.revision,status:t.status,ownerId,
      blockedBy:[...t.blockedBy],title:'子任务 '+t.id.slice(5)}
    tasks.set(t.id,next);row.last=e.seq
    const changed=!old||old.status!==next.status
    const meaningful=changed||old.ownerId!==ownerId||JSON.stringify(old.blockedBy)!==JSON.stringify(next.blockedBy)
    if(meaningful||source==="deepseek_team"||voice){
      const stage=changed?{pending:'task_pending',in_progress:'task_working',completed:'task_completed',deleted:'task_deleted'}[t.status]:'task_update'
      emit(stage,{teamTaskId:t.id,teamTaskRevision:t.revision})
      if(voice)lastChildSettlement=briefEvents.length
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
      if(p.parentSessionId!==root||nodes.has(p.childSessionId))return false
      if(!str(p.childSessionId)||nodes.size>=(voice?2:3)||voice&&(reviewing||directTextReady))return rejectVoice()
      const ordinal=nodes.size,key='child-'+ordinal
      nodes.set(p.childSessionId,{ordinal,key,state:'created',last:-1})
      emit('child_created',{childId:key});return true
    }
    if(msg.method==='subagent.finished'){
      const row=nodes.get(p.childSessionId)
      if(p.parentSessionId!==root)return false
      if(p.agentId!==p.childSessionId||p.provider!=='spawn'||!row||row.ordinal===0||!['ok','error'].includes(p.status))return rejectVoice()
      if(['settled','failed'].includes(row.state)){
        if(voice&&(row.state==='settled')!==(p.status==='ok'))return rejectVoice()
        return false
      }
      if(voice&&(reviewing||directTextReady||p.status==='ok'&&row.state!=='working'))return rejectVoice()
      row.state=p.status==='ok'?'settled':'failed'
      emit(row.state==='settled'?'child_settled':'child_failed',{childId:row.key})
      lastChildSettlement=briefEvents.length
      return true
    }
    if(msg.method!=='session.event')return false
    const row=nodes.get(p.sessionId),e=p.event
    if(!row||!e||!n(e.seq)||e.seq<=row.last||!str(e.type))return false
    if(voice&&p.sessionId===root){
      // The per-root SDK may finish an interim step while a child is still
      // active. But after final public text + its completed root terminal,
      // later related durable work is contradictory, never another finish.
      if(voiceTerminalSealed&&['team/task','step/start','assistant/message','turn/end'].includes(e.type)){
        row.last=e.seq;return rejectVoice()
      }
      if(e.type==='assistant/message'&&e.data?.interrupted===true){
        row.last=e.seq;return rejectVoice()
      }
    }
    if(p.sessionId===root&&e.type==='team/task')return updateTask(row,e)
    if(e.type==='step/start'){
      if(voice&&(reviewing||directTextReady||row.ordinal&&['settled','failed'].includes(row.state))){
        row.last=e.seq;return rejectVoice()
      }
      if(row.ordinal&&row.state==='created'){
        row.last=e.seq;row.state='working';emit('child_working',{childId:row.key});return true
      }
      if(row.ordinal===0){
        row.last=e.seq
        if(row.state==='received'){row.state='working';emit('root_step')}
        if(!voice&&allFinished()&&!reviewing){reviewing=true;row.state='reviewing';emit('root_review')}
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
      const blocks=e.data?.message?.content
      const text=Array.isArray(blocks)&&blocks.some(b=>b?.type==='text'&&typeof b.text==='string'&&b.text.trim())
      const pureText=text&&blocks.every(b=>b?.type==='text'&&typeof b.text==='string')
      if(voice&&(directTextReady||reviewing)&&!pureText)return rejectVoice()
      if(text&&(!voice||pureText)){
        rootTextSeq=e.seq;rootTextObserved=briefEvents.length
        if(voice){
          if(row.state==='received')return rejectVoice() // no real model step
          // Zero entities is a DIRECT result, not a Team review. Only the
          // actual final public message can establish it, not root idle/step.
          if(emptyVoiceTree())directTextReady=true
          else if(allFinished()&&!reviewing){reviewing=true;row.state='reviewing';emit('root_review')}
        }else if(allFinished()&&!reviewing){reviewing=true;row.state='reviewing';emit('root_review')}
      }
      return true
    }
    if(p.sessionId===root&&e.type==='turn/end'){
      row.last=e.seq;rootTerminalSeq=e.data?.reason?.kind==='completed'?e.seq:-1
      if(voice){
        if(rootTerminalSeq<0)return rejectVoice()
        // Only this completed event *after* actual final direct/review text
        // is the final root terminal of the selected natural fixture.
        if((directTextReady||reviewing)&&rootTerminalSeq>rootTextSeq)voiceTerminalSealed=true
      }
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
    if(!live||!received||!same(scope,proof?.owner)||proof.rootSessionId!==root||(voice&&emptyVoiceTree()?!directTextReady||reviewing:!reviewing)||
       proof.treeWait!==true||proof.rootReply!==true||!allFinished()||incomplete||voice&&!voiceTerminalSealed||
       rootTextSeq<0||rootTerminalSeq<=rootTextSeq||rootTextObserved<lastChildSettlement||rootTerminalObserved<lastChildSettlement)return false
    if(!emit('root_complete'))return false
    rootRow.state='settled';overall=source==='deepseek_team'?'team-complete':'fixture-complete';live=false;return true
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
export function toBriefingView(s,expectedOwner,expectedSource='dsh_local_fixture'){
  const voice=expectedSource==='dsh_voice_team_fixture'
  if(!['dsh_local_fixture','dsh_voice_team_fixture'].includes(expectedSource)||
    !s||s.schema!==1||s.source!==expectedSource||!same(s,expectedOwner)||
    !['observing','fixture-complete','incomplete','withdrawn-locally'].includes(s.status)||
    s.projectionIncomplete!==false||!Array.isArray(s.children)||s.children.length>(voice?1:2)||
    !Array.isArray(s.teamTasks)||s.teamTasks.length>(voice?1:2)||!Array.isArray(s.events)||s.events.length>maxEvents)return null
  const owner={taskId:s.taskId,revision:s.revision,turn:s.turn}
  const children=new Map(),tasks=new Map()
  for(const c of s.children){
    if(!c||!/^child-[12]$/.test(c.id)||voice&&c.id!=='child-1'||children.has(c.id)||
      !['created','working','settled','failed'].includes(c.state))return null
    children.set(c.id,{id:c.id,title:'子智能体 '+c.id.slice(6),state:c.state})
  }
  for(const t of s.teamTasks){
    if(!t||!teamId(t.teamTaskId)||tasks.has(t.teamTaskId)||!positive(t.teamTaskRevision)||
      !statuses.has(t.status)||!Array.isArray(t.blockedBy)||t.blockedBy.length>2||
      new Set(t.blockedBy).size!==t.blockedBy.length||t.blockedBy.some(x=>!teamId(x)||x===t.teamTaskId)||
      (t.ownerId!=='lead'&&t.ownerId!==null&&!children.has(t.ownerId))||
      (t.status==='completed'||t.status==='in_progress')&&(t.ownerId===null||voice&&t.ownerId!=='child-1'))return null
    tasks.set(t.teamTaskId,{teamTaskId:t.teamTaskId,teamTaskRevision:t.teamTaskRevision,status:t.status,
      ownerId:t.ownerId,blockedBy:[...t.blockedBy],title:'子任务 '+t.teamTaskId.slice(5)})
  }
  const walk=(id,seen=new Set())=>tasks.has(id)&&!seen.has(id)&&
    tasks.get(id).blockedBy.every(dep=>walk(dep,new Set([...seen,id])))
  if([...tasks.keys()].some(id=>!walk(id)))return null
  for(const t of tasks.values())t.ready=t.status==='pending'&&t.blockedBy.every(id=>tasks.get(id).status==='completed')
  for(const c of children.values())c.taskIds=[...tasks.values()].filter(t=>t.ownerId===c.id).map(t=>t.teamTaskId)
  if(voice&&(s.children.some(c=>!Array.isArray(c.taskIds)||JSON.stringify(c.taskIds)!==JSON.stringify(children.get(c.id).taskIds))||
      s.teamTasks.some(t=>t.ready!==tasks.get(t.teamTaskId).ready)))return null
  const stagesByTask=new Map(),taskStates=new Map(),stagesByChild=new Map(),facts=[]
  let terminal=null,rootStarted=false,rootReview=false
  for(const [i,e] of s.events.entries()){
    if(!e||e.sequence!==i+1||!Object.hasOwn(notes,e.stage)||terminal!==null)return null
    let [caption,summary,fixed]=notes[e.stage]
    if(voice&&e.stage==='root_complete'&&!children.size&&!tasks.size){
      caption='本机文字答复已返回';summary='本机虚构模型直接答复；未创建子智能体或账本任务，非真实模型或电脑操作。'
    }else if(voice&&e.stage==='root_review')summary='实际子会话与账本已返回，等待父级最终结果与整树结束。'
    if(e.fixed!==fixed||voice&&rootReview&&(e.stage.startsWith('child_')||e.stage.startsWith('task_')))return null
    let label='',subject={}
    if(e.stage.startsWith('child_')){
      const c=children.get(e.childId),prior=stagesByChild.get(e.childId)
      if(!c||e.teamTaskId!==undefined||e.teamTaskRevision!==undefined||
        (e.stage==='child_created'?prior!==undefined:e.stage==='child_working'?prior!=='child_created':
         !['child_created','child_working'].includes(prior))||voice&&e.stage==='child_settled'&&prior!=='child_working')return null
      stagesByChild.set(e.childId,e.stage);label=c.title;subject={childId:e.childId}
    }else if(e.stage.startsWith('task_')){
      const t=tasks.get(e.teamTaskId),prior=stagesByTask.get(e.teamTaskId)??0
      if(!t||e.childId!==undefined||!positive(e.teamTaskRevision)||e.teamTaskRevision<=prior||
        e.teamTaskRevision>t.teamTaskRevision||prior===0&&(e.stage!=='task_pending'||e.teamTaskRevision!==1))return null
      if(voice){
        const old=taskStates.get(e.teamTaskId)
        if(e.teamTaskRevision!==prior+1||old==='deleted'||
          e.stage==='task_pending'&&prior!==0||e.stage==='task_working'&&old!=='pending'||
          e.stage==='task_completed'&&old!=='in_progress'||
          e.stage==='task_deleted'&&!['pending','in_progress'].includes(old)||
          e.stage==='task_update'&&!old)return null
        const next={task_pending:'pending',task_working:'in_progress',task_completed:'completed',task_deleted:'deleted'}[e.stage]||old
        taskStates.set(e.teamTaskId,next)
      }
      stagesByTask.set(e.teamTaskId,e.teamTaskRevision);label=t.title
      subject={teamTaskId:e.teamTaskId,teamTaskRevision:e.teamTaskRevision}
    }else{
      if(e.childId!==undefined||e.teamTaskId!==undefined||e.teamTaskRevision!==undefined)return null
      if(e.stage==='root_received'&&i!==0||i===0&&!['root_received','root_withdrawn'].includes(e.stage))return null
      if(e.stage==='root_step'){if(rootStarted)return null;rootStarted=true}
      if(e.stage==='root_review'){
        if(rootReview||voice&&(!rootStarted||children.size!==1||tasks.size!==1||
          [...stagesByChild.values()][0]!=='child_settled'||[...taskStates.values()][0]!=='completed'))return null
        rootReview=true
      }
      if(['root_complete','root_incomplete','root_withdrawn'].includes(e.stage))terminal=e.stage
    }
    // Reconstruct caption from approved generic labels and enums, not
    // serialized title/summary or any extra field.
    facts.push({kind:'dsh',...owner,eventSeq:e.sequence,status:'team-'+e.stage,
      title:label?caption+' · '+label:caption,summary,fixed,...subject})
  }
  if(s.status==='observing'?terminal!==null:terminal!=={'fixture-complete':'root_complete',
      incomplete:'root_incomplete','withdrawn-locally':'root_withdrawn'}[s.status])return null
  if(voice){
    const childState={child_created:'created',child_working:'working',child_settled:'settled',child_failed:'failed'}
    if([...children.values()].some(c=>childState[stagesByChild.get(c.id)]!==c.state)||
       [...tasks.values()].some(t=>taskStates.get(t.teamTaskId)!==t.status||stagesByTask.get(t.teamTaskId)!==t.teamTaskRevision))return null
    const expectedRoot=s.status==='fixture-complete'?'settled':s.status==='incomplete'?'unconfirmed':
      s.status==='withdrawn-locally'?'withdrawn-locally':rootReview?'reviewing':rootStarted?'working':s.events.length?'received':'awaiting-receipt'
    if(s.root?.id!=='lead'||s.root.state!==expectedRoot)return null
    if(s.status==='fixture-complete'&&(!rootStarted||!(children.size===0&&tasks.size===0&&!rootReview||
        children.size===1&&tasks.size===1&&rootReview)))return null
  }
  if(s.status==='fixture-complete'&&((!voice&&(children.size!==2||tasks.size!==2))||
    [...children.values()].some(c=>c.state!=='settled')||[...tasks.values()].some(t=>t.status!=='completed')))return null
  const observedOnly=s.status==='withdrawn-locally'||s.status==='incomplete'
  return {facts,taskRow:{...owner,title:'本机 DSH 团队演练',status:s.status,children:children.size,teamTasks:tasks.size,
    detailAvailable:true},detail:{...owner,observedOnly,
      children:[...children.values()],teamTasks:[...tasks.values()]}}
}
