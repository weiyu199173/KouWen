/* Content-free, read-only briefing projection for one trusted local pet page.
 * No DOM, storage, transport, task command, permission, or model side effect.
 * Only ingest an ordered, successful /api/state read from the existing Host.
 */
(function(root){
  'use strict';
  const ID32=/^[a-f0-9]{32}$/, ID24=/^[a-f0-9]{24}$/;
  const isId=(v,re)=>typeof v==='string'&&re.test(v);
  const isRevision=v=>Number.isSafeInteger(v)&&v>0;
  const known=(table,value)=>typeof value==='string'&&Object.hasOwn(table,value);
  const operations=Object.freeze({calculator:'本机计算任务',editor_draft:'本机草稿任务',owned_x11_draft:'自有测试窗草稿'});
  const activeLocal=Object.freeze({
    awaiting_approval:['等待核对；尚未启动本机操作（可能仅供预览）。',true],
    acting:['正在执行；最终结果尚未核实。',false],
    stopping:['已请求停止；仍需核实停止结果。',false]
  });
  const preview=Object.freeze({
    ready:['本机委托可核对；尚未授权读屏或输入。',false],
    offered:['本机核对请求已准备；尚未授权。',false],
    starting:['正在连接本机委托；尚未核实结果。',false],
    awaiting_permissions:['等待核对权限；尚未授权读屏、发送或输入。',true],
    scoped:['本次范围已核对；是否读取、发送或操作仍需核实。',false],
    previewed:['只读预览已返回；不是电脑操作回执。',true],
    expired:['本机核对已过期；原授权不得复用。',true],
    cancelled:['本机预览已取消；已发出的内容或输入结果仍需核实。',true],
    unavailable:['未取得本机预览；结果未经核实。',true]
  });
  const finalLocal=Object.freeze({
    verified:['本机操作已独立核实；不代表保存或外发。',true],
    stopped:['已核实本机停止；此前可能已有操作。',true],
    'not-started':['本机操作未启动。',true],
    unavailable:['未获得本机操作结果。',true],
    unknown:['本机操作结果未知；请先核对，不要重试。',true]
  });
  const make=(kind,taskId,revision,status,title,[summary,fixed])=>({
    kind,taskId,revision,status,title,summary,fixed
  });
  function verifiedReceipt(r) {
    return r.status==='verified'&&(
      r.taskKind==='calculator'&&r.evidence==='native-calculator-display'||
      r.taskKind==='editor_draft'&&(r.evidence==='native-editor-readback'||
        r.app==='X11OwnedDraft'&&r.evidence==='owned-x11-pixel-readback'));
  }
  // Ordered observed milestones, never a progress percentage or a task tree.
  const textStages=Object.freeze({
    accepted:['text-accepted','DSH 本机已接收',['本机已接收文字委托；尚不证明已发送。',false]],
    handoff:['text-handoff','DSH 本机已交接',['本机已写入 DSH 私有管道；不是远端收件证明。',false]],
    sdk_received:['text-enqueued','DSH 已接收本机请求',['官方 DSH 已记录本次队列收件；不表示模型服务已收到。',false]],
    model_step:['text-wait','DSH 模型步骤已开始',['SDK 开始本轮模型步骤，等待文字答复；不表示远端已收到。',false]],
    text_formed:['text-formed','DSH 已形成文字答复',['SDK 已形成公开文字，等待本机核对完整回执。',false]],
    reply:['text-reply','DSH 文字答复已返回',['文字答复已返回；不是工具或电脑操作回执。',true]],
    failed:['text-failed','DSH 文字未返回',['未取得完整文字答复，可能已发送；请先查看详情，不要重复发送。',true]]
  });
  const textRank=stage=>['accepted','handoff','sdk_received','model_step','text_formed','reply','failed'].indexOf(stage);
  function progressEvents(p){
    if(!Object.hasOwn(p,'events'))return undefined; // prior text-only producer
    if(!Array.isArray(p.events)||p.events.length<1||p.events.length>6)return null;
    let rank=-1;const out=[];
    for(const [i,event] of p.events.entries()){
      if(!event||Object.keys(event).length!==2||event.sequence!==i+1||!known(textStages,event.stage))return null;
      const next=textRank(event.stage);
      if(next<=rank||i===0&&next!==0||rank>=5)return null;
      rank=next;out.push({sequence:event.sequence,stage:event.stage});
    }
    const last=out.at(-1).stage;
    return (p.status==='waiting'&&rank<=4||p.status===last&&rank>=5)?out:null;
  }
  // The exact native Host records an accepted text turn; generic thinking,
  // error or ordinary chat must never update an unrelated older DSH card.
  function textFact(s) {
    const t=s?.dshTask,p=s?.dshTextTurn;
    if(s?.dshTextOnly!==true||s.replyRefreshPending===true||s.dshPreview!=null||
       s.taskId!==null||s.receiptCurrent!==false||!t||t.paused!==false||
       !isId(t.taskId,ID32)||!isRevision(t.revision)||!p||p.taskId!==t.taskId||
       p.revision!==t.revision||!isRevision(p.turn))return null;
    if((p.status==='waiting'&&s.phase==='thinking'&&s.replySource==null)||
       (p.status==='reply'&&s.phase==='done'&&s.replySource==='dsh_text_reply')||
       (p.status==='failed'&&s.phase==='error'&&s.replySource==='dsh_text_failed'))
      {
        const events=progressEvents(p);
        return events===null?null:{taskId:t.taskId,revision:t.revision,turn:p.turn,status:p.status,
          ...(events?{events}:{})};
      }
    return null;
  }
  // The model's text is never the capability request. Only a separately
  // validated current native text-turn and explicit fake Host source may
  // project its actual once-only SDK tool metadata.
  function expectedScopeRequestSource(s){
    const v=s?.continuousVoice;
    return s?.dshNaturalScopeRequestFixture===true&&s.dshTextOnly===true&&
      s.dshTextReceiver==='local_fixture'&&s.dshTeamMode!==true&&
      !Object.hasOwn(s,'dshNaturalTeamFixture')&&!Object.hasOwn(s,'dshNaturalTurn')&&
      !Object.hasOwn(s,'dshTeamTurn')&&s.dshPreview==null&&
      v?.scope==='native_dsh_scope_request_fixture'&&v.mode==='chat'&&v.evidence==='ordered_pcm'&&v.controlAuthorized===false;
  }
  function scopeRequestFact(s,f=textFact(s)){
    if(!expectedScopeRequestSource(s)||!f?.events)return null;
    if(!Object.hasOwn(s,'dshScopeRequest'))return {need:null};
    const p=s.dshScopeRequest;
    if(!p||Object.keys(p).length!==5||f.status!=='reply'||!f.events||
       p.taskId!==f.taskId||p.revision!==f.revision||p.turn!==f.turn||
       p.status!=='requested_not_authorized'||!['observe','operate'].includes(p.need))return null;
    return {need:p.need};
  }
  const visualReceipts=Object.freeze({
    submitted_unverified:'操作已提交，结果还需核对。',
    unknown:'操作或清退结果不确定，请先核对，不要重复操作。',
    not_sent:'这一步没有执行。',
    user_verified:'你已核对本轮目标。'
  });
  function visualReceiptFact(s){
    const t=s?.dshTask,p=s?.dshPreview;
    if(!s||s.replyRefreshPending===true||s.dshTextOnly===true||s.receiptCurrent!==false||
       s.taskId!==null||!t||t.paused!==false||!isId(t.taskId,ID32)||!isRevision(t.revision)||
       !p||p.taskId!==t.taskId||p.revision!==t.revision||p.status!=='scoped'||!known(visualReceipts,p.actionReceipt))return null;
    return {...make('dsh',t.taskId,t.revision,'visual-'+p.actionReceipt,'本机操作',
      [visualReceipts[p.actionReceipt],true]),plainText:true,visualOutcome:true};
  }
  function project(s) {
    if(!s||typeof s!=='object'||s.replyRefreshPending===true)return null;
    const visual=visualReceiptFact(s);if(visual)return visual;
    // A local phase (including ordinary help/chat "done") cannot complete a
    // DSH delegation. Only the task's own validated public projection counts.
    const t=s.dshTask, p=s.dshPreview;
    if(t&&isId(t.taskId,ID32)&&isRevision(t.revision)&&typeof t.paused==='boolean'){
      const card=(status,data)=>make('dsh',t.taskId,t.revision,status,'本机 DSH 委托',data);
      if(t.paused)return card('paused',['本机已暂停此委托；先前送达的内容或执行结果仍需核实。',true]);
      // Linux's explicitly enabled text-only mode intentionally has no
      // preview projection. Its same-task text reply is still a text reply,
      // never inferred from generic done, a model claim, or preview metadata.
      if(s.dshTextOnly===true){
        const f=textFact(s);
        if(!f)return null; // do not replace a text receipt with generic chat
        const fixture=s.dshTextReceiver==='local_fixture';
        const labels={
          waiting:['text-wait','DSH 等待文字答复',[fixture?'本机已接收测试文字，等待本机回环答复。':'本机已接收任务，正在等待 DSH 文字答复；不代表服务已收到。',false]],
          reply:['text-reply','DSH 文字答复已返回',[fixture?'本机虚构回环文字答复已返回；不是实际模型或电脑操作回执。':'文字答复已返回；不是工具或电脑操作回执。',true]],
          failed:['text-failed','DSH 文字未返回',['未取得完整文字答复，可能已发送；请先查看详情，不要重复发送。',true]]
        };
        const [status,title,description]=labels[f.status];
        return {...make('dsh',t.taskId,t.revision,status,title,description),turn:f.turn};
      }
      if(p&&p.taskId===t.taskId&&p.revision===t.revision&&known(preview,p.status)){
        if(p.status==='ready'&&s.replySource==='dsh_text_reply'&&s.phase==='done')
          return card('text-reply',['文字答复已返回；不是工具或电脑操作回执。',true]);
        return card(p.status,preview[p.status]);
      }
      return card('unconfirmed',['本机委托已关联；当前执行状态未核实。',false]);
    }
    if(t!==null&&t!==undefined)return null; // malformed DSH identity cannot relabel another lane.
    const v=s.taskReview;
    if(v?.schema!==1)return null;
    if(isId(s.taskId,ID24)&&known(activeLocal,v.local)&&s.phase===v.local&&known(operations,v.operation)&&v.receipt==='none')
      return make('local',s.taskId,null,v.local,operations[v.operation],activeLocal[v.local]);
    const r=s.receipt;
    // A retained readback can outlive the operation it described. Never
    // attribute an old result to the currently displayed unrelated task.
    if(s.receiptCurrent!==true||v.local!=='none'||!r||!isId(r.taskId,ID24)||
       (s.taskId!==null&&s.taskId!==r.taskId)||
       !known(finalLocal,v.receipt))return null;
    let status=v.receipt;
    if(status==='verified'&&!verifiedReceipt(r)||
       status==='stopped'&&(r.status!=='stopped'||r.stopConfirmed!==true)||
       ['not-started','unavailable'].includes(status)&&r.status!==status)status='unknown';
    const title=known(operations,r.taskKind)?(r.taskKind==='editor_draft'&&r.app==='X11OwnedDraft'?operations.owned_x11_draft:operations[r.taskKind]):'本机操作';
    return make('local',r.taskId,null,status,title,finalLocal[status]);
  }
  // Team source is explicitly the bounded local fixture, never inferred
  // from an ordinary text reply or a model's own claims. Prose is rebuilt
  // from the enum and locally assigned child / actual Team task identifiers.
  const teamNotes=Object.freeze({
    root_received:['主智能体已收到本机请求','官方 DSH 已记录本机队列收件，不代表远端收件。',false],
    root_step:['主智能体开始模型步骤','本机合成团队工作，未证明云端收件。',false],
    child_created:['子智能体已创建','官方子会话已建立，未证明开始工作。',false],
    child_working:['子智能体正在工作','官方子会话开始模型步骤，非电脑操作。',false],
    child_settled:['子智能体运行已结束','子运行已返回，主智能体仍需核对。',false],
    child_failed:['子智能体未正常结束','相关任务结果未核实。',true],
    task_pending:['子任务已登记','官方 Team 账本记录待办；依赖未满足不得领办。',false],
    task_update:['子任务安排已更新','官方账本更新归属或依赖。',false],
    task_working:['子任务已领办','官方账本报告进行中，非外部效果核验。',false],
    task_completed:['子任务已登记完成','官方账本标记完成，待父级核对；非电脑操作回执。',true],
    task_deleted:['子任务已从 Team 移除','官方账本记录删除，不代表已完成。',true],
    root_review:['主智能体开始汇总','等待父级最终答复和实际整树结束。',false],
    root_complete:['主智能体已汇总本次演练','本机虚构团队、账本、整树等待均已核对；非真实模型或电脑操作。',true],
    root_incomplete:['团队演练结果未完整核实','没有完整成功依据，不要把未完任务标为完成。',true],
    root_withdrawn:['本机已撤回团队委托','旧结果已阻断，已送达内容和外部结果仍需核实。',true]
  });
  const rootStates=new Set(['awaiting-receipt','received','working','reviewing','settled','unconfirmed','withdrawn-locally']);
  const childStates=new Set(['created','working','settled','failed']);
  const taskStates=new Set(['pending','in_progress','completed','deleted']);
  const teamTerminal=Object.freeze({'fixture-complete':['settled','root_complete'],'team-complete':['settled','root_complete'],
    incomplete:['unconfirmed','root_incomplete'],'withdrawn-locally':['withdrawn-locally','root_withdrawn']});
  const taskName=id=>'子任务 '+id.slice(5);
  const childName=id=>'子智能体 '+id.slice(6);
  const voiceTeamSource='dsh_voice_team_fixture';
  function expectedTeamSource(s){
    if(s?.dshTextOnly!==true||s.dshTeamMode!==true||!['local_fixture','deepseek'].includes(s.dshTextReceiver))return null;
    const fixture=s.dshTextReceiver==='local_fixture';
    if(Object.hasOwn(s,'dshNaturalTeamFixture'))
      return fixture&&s.dshNaturalTeamFixture===true?voiceTeamSource:null;
    return fixture?'dsh_local_fixture':'deepseek_team';
  }
  function teamFact(s){
    const source=expectedTeamSource(s);if(source===null)return null;
    const fixture=s.dshTextReceiver==='local_fixture',voice=source===voiceTeamSource,limit=voice?1:2;
    const complete=fixture?'fixture-complete':'team-complete';
    const f=textFact(s),t=s.dshTeamTurn;
    if(!f||!t||t.schema!==1||t.source!==source||t.projectionIncomplete!==false||
       t.taskId!==f.taskId||t.revision!==f.revision||t.turn!==f.turn||
       !['observing',complete,'incomplete','withdrawn-locally'].includes(t.status)||
       !t.root||t.root.id!=='lead'||!rootStates.has(t.root.state)||
       !Array.isArray(t.children)||t.children.length>limit||!Array.isArray(t.teamTasks)||t.teamTasks.length>limit||
       !Array.isArray(t.events)||!t.events.length||t.events.length>48)return null;
    if(t.status===complete?f.status!=='reply':t.status==='incomplete'?f.status!=='failed':
       t.status==='withdrawn-locally'?f.status!=='failed':!['waiting','failed'].includes(f.status))return null;
    const children=new Map(),tasks=new Map();
    for(const c of t.children){
      if(!c||!isId(c.id,voice?/^child-1$/:/^child-[12]$/)||children.has(c.id)||!childStates.has(c.state)||
        !Array.isArray(c.taskIds)||c.taskIds.length>limit)return null;
      children.set(c.id,{id:c.id,state:c.state,taskIds:[...c.taskIds]});
    }
    for(const row of t.teamTasks){
      if(!row||!isId(row.teamTaskId,/^task-[1-9][0-9]{0,5}$/)||tasks.has(row.teamTaskId)||
         !isRevision(row.teamTaskRevision)||!taskStates.has(row.status)||
         !(row.ownerId===null||row.ownerId==='lead'||children.has(row.ownerId))||
         (['in_progress','completed'].includes(row.status)&&(row.ownerId===null||voice&&row.ownerId!=='child-1'))||
         !Array.isArray(row.blockedBy)||row.blockedBy.length>limit||typeof row.ready!=='boolean')return null;
      tasks.set(row.teamTaskId,{teamTaskId:row.teamTaskId,teamTaskRevision:row.teamTaskRevision,status:row.status,
        ownerId:row.ownerId,blockedBy:[...row.blockedBy],ready:row.ready});
    }
    for(const c of children.values())if(new Set(c.taskIds).size!==c.taskIds.length||
      c.taskIds.some(id=>!tasks.has(id))||c.taskIds.join('|')!==[...tasks.values()].filter(row=>row.ownerId===c.id).map(row=>row.teamTaskId).join('|'))return null;
    const acyclic=(id,seen=new Set())=>tasks.has(id)&&!seen.has(id)&&
      tasks.get(id).blockedBy.every(dep=>acyclic(dep,new Set([...seen,id])));
    for(const row of tasks.values())if(new Set(row.blockedBy).size!==row.blockedBy.length||
      !acyclic(row.teamTaskId)||row.ready!==(row.status==='pending'&&row.blockedBy.every(id=>tasks.get(id)?.status==='completed')))return null;
    let terminal=null,rootStep=false,rootReview=false;
    const revs=new Map(),taskEvents=new Map(),childEvents=new Map(),events=[];
    const taskStage={task_pending:'pending',task_working:'in_progress',task_completed:'completed',task_deleted:'deleted'};
    const childStage={child_created:'created',child_working:'working',child_settled:'settled',child_failed:'failed'};
    for(const [i,e] of t.events.entries()){
      if(!e||e.sequence!==i+1||!known(teamNotes,e.stage)||terminal!==null||
         i===0&&e.stage!=='root_received')return null;
      const item={sequence:i+1,stage:e.stage};
      if(voice&&rootReview&&/^(child_|task_)/.test(e.stage))return null;
      if(e.stage.startsWith('child_')){
        const prior=childEvents.get(e.childId);
        if(!children.has(e.childId)||e.teamTaskId!==undefined||e.teamTaskRevision!==undefined||
          (e.stage==='child_created'?prior!==undefined:e.stage==='child_working'?prior!=='child_created':
           !['child_created','child_working'].includes(prior))||voice&&e.stage==='child_settled'&&prior!=='child_working')return null;
        item.childId=e.childId;childEvents.set(e.childId,e.stage);
      }else if(e.stage.startsWith('task_')){
        const row=tasks.get(e.teamTaskId),prior=revs.get(e.teamTaskId)||0;
        if(!row||e.childId!==undefined||!isRevision(e.teamTaskRevision)||e.teamTaskRevision<=prior||
          e.teamTaskRevision>row.teamTaskRevision||voice&&e.teamTaskRevision!==prior+1||prior===0&&(e.stage!=='task_pending'||e.teamTaskRevision!==1))return null;
        const state=taskEvents.get(e.teamTaskId);
        if(state==='deleted'||e.stage==='task_working'&&state!=='pending'||e.stage==='task_completed'&&state!=='in_progress'||
           voice&&(e.stage==='task_pending'&&state!==undefined||e.stage==='task_deleted'&&!['pending','in_progress'].includes(state)))return null;
        taskEvents.set(e.teamTaskId,taskStage[e.stage]||state);
        item.teamTaskId=e.teamTaskId;item.teamTaskRevision=e.teamTaskRevision;revs.set(e.teamTaskId,e.teamTaskRevision);
      }else{
        if(e.childId!==undefined||e.teamTaskId!==undefined||e.teamTaskRevision!==undefined||
          (e.stage==='root_received'&&i!==0)||(i===0&&e.stage!=='root_received'))return null;
        if(e.stage==='root_step'){if(rootStep)return null;rootStep=true;}
        if(e.stage==='root_review'){
          if(rootReview||!rootStep||voice&&(children.size!==1||tasks.size!==1||
             [...childEvents.values()].join('|')!=='child_settled'||[...taskEvents.values()].join('|')!=='completed'))return null;
          rootReview=true;
        }
        if(['root_complete','root_incomplete','root_withdrawn'].includes(e.stage))terminal=e.stage;
      }
      events.push(item);
    }
    if(t.status==='observing'?terminal!==null||['settled','unconfirmed','withdrawn-locally'].includes(t.root.state):
      terminal!==teamTerminal[t.status][1]||t.root.state!==teamTerminal[t.status][0])return null;
    if([...children.values()].some(c=>childStage[childEvents.get(c.id)]!==c.state)||
       [...tasks.values()].some(row=>taskEvents.get(row.teamTaskId)!==row.status||voice&&revs.get(row.teamTaskId)!==row.teamTaskRevision))return null;
    if(t.status==='observing'&&t.root.state!==(rootReview?'reviewing':rootStep?'working':'received'))return null;
    const voiceShape=children.size===0&&tasks.size===0&&!rootReview||children.size===1&&tasks.size===1&&rootReview;
    if(t.status===complete&&(!rootStep||(voice?!voiceShape:!rootReview||(fixture?(children.size!==2||tasks.size!==2):(!children.size||!tasks.size)))||
      [...children.values()].some(c=>c.state!=='settled')||[...tasks.values()].some(row=>row.status!=='completed')))return null;
    return {taskId:f.taskId,revision:f.revision,turn:f.turn,status:t.status,source,rootState:t.root.state,
      children:[...children.values()],teamTasks:[...tasks.values()],events,
      observedOnly:['incomplete','withdrawn-locally'].includes(t.status)||f.status==='failed'};
  }
  function teamFacts(snapshot,f){
    const source=expectedTeamSource(snapshot);if(source===null)return [];
    const fixture=snapshot.dshTextReceiver==='local_fixture',voice=source===voiceTeamSource;
    const prior=(f.events||[]).filter(e=>['accepted','handoff'].includes(e.stage)).map(e=>{
      const [status,title,data]=textStages[e.stage];
      return {...make('dsh',f.taskId,f.revision,status,(voice?'本机测试 · ':fixture?'团队测试 · ':'团队文字 · ')+title,data),turn:f.turn,
        eventSeq:e.stage==='accepted'?1:2,team:true,teamSource:source};
    });
    const t=teamFact(snapshot),events=t?.events||[];
    const facts=events.map(e=>{
      let [title,summary,fixed]=teamNotes[e.stage];
      if(voice){
        if(e.stage==='root_step')summary='官方 SDK 已开始本机合成模型步骤；未证明云端收件。';
        if(!t.children.length&&!t.teamTasks.length){
          if(e.stage==='root_complete'){title='DSH 文字答复已返回';summary='本机虚构回环文字答复已返回；不是实际模型或电脑操作回执。';}
          if(e.stage==='root_incomplete'){title='本机文字结果未完整核实';summary='没有完整文字成功依据，不要重复发送。';}
          if(e.stage==='root_withdrawn'){title='本机已撤回 DSH 委托';summary='旧结果已阻断，已送达内容仍需核对。';}
        }
      }else if(!fixture){
        if(e.stage==='root_step')summary='官方 SDK 开始模型步骤；不等于模型服务已收件。';
        if(e.stage==='root_complete'){title='主智能体已汇总团队文字结果';summary='官方整树返回与主智能体文字汇总已核对，非外部效果或电脑操作回执。';}
        if(e.stage==='root_incomplete'){title='团队文字结果未完整核实';summary='没有完整成功依据，不要重复发送。';}
      }
      const name=e.childId?childName(e.childId):e.teamTaskId?taskName(e.teamTaskId):'';
      return {...make('dsh',f.taskId,f.revision,'team-'+e.stage,name?title+' · '+name:title,[summary,fixed]),
        turn:f.turn,eventSeq:2+e.sequence,team:true,teamSource:source,
        ...(e.childId?{childId:e.childId}:e.teamTaskId?{teamTaskId:e.teamTaskId,teamTaskRevision:e.teamTaskRevision}:{})};
    });
    // A local transport failure may leave real earlier Team observations
    // but no valid tree terminal. Report the actual Host failure, not a
    // fabricated official root event or remote cancellation guarantee.
    if(f.status==='failed'&&(!t||t.status==='observing'))
      facts.push({...make('dsh',f.taskId,f.revision,'team-host-failed',voice?'本机 DSH 结果未核实':'本机团队结果未核实',
        [voice?'未取得完整本机 DSH 回执；先前已送达内容可能仍需核对，不要重试。':'未取得完整本机团队回执；先前已送达内容可能仍需核对，不要重试。',true]),
        turn:f.turn,eventSeq:3+events.length,team:true,teamSource:source});
    return [...prior,...facts];
  }
  function declaredNaturalSource(s) {
    return ['native_dsh','native_dsh_fixture'].includes(s?.continuousVoice?.scope);
  }
  function expectedNaturalSource(s){
    const v=s?.continuousVoice, fixture=v?.scope==='native_dsh_fixture';
    return declaredNaturalSource(s)&&s.dshTextOnly===true&&
      s.dshTextReceiver===(fixture?'local_fixture':'deepseek')&&s.dshTeamMode!==true&&s.dshPreview==null&&
      !['dshNaturalTeamFixture','dshTeamTurn','dshNaturalScopeRequestFixture','dshScopeRequest'].some(k=>Object.hasOwn(s,k))&&
      v.mode==='chat'&&v.evidence==='ordered_pcm'&&v.controlAuthorized===false;
  }
  function naturalTextFact(s,f=textFact(s)){
    const n=s?.dshNaturalTurn,actual=textFact(s);
    if(!expectedNaturalSource(s)||!f?.events||!actual?.events||f.taskId!==actual.taskId||
       f.revision!==actual.revision||f.turn!==actual.turn||f.status!==actual.status||
       !n||Object.keys(n).length!==5||
       n.taskId!==actual.taskId||n.revision!==actual.revision||n.turn!==actual.turn||typeof n.summary!=='string'||
       (actual.status==='reply'?!['text','search','unverified'].includes(n.resultKind):n.resultKind!==actual.status))return null;
    return {...actual,resultKind:n.resultKind,summary:n.summary,fixture:s.dshTextReceiver==='local_fixture'};
  }
  // A natural-language task gives one quiet "working" observation, then
  // only its genuinely observed end result. Pipeline handoff/model stages
  // still exist in the original exact text fact and history; they are not
  // user-visible work actions and must not multiply the floating notices.
  function naturalFacts(s,f){
    if(!expectedNaturalSource(s))return [];
    if(!f){
      const fact=project(s);
      return fact?.status==='paused'?[fact]:[]; // existing actual interruption
    }
    const n=naturalTextFact(s,f);
    if(!n)return [];
    const fixture=n.fixture,prefix=fixture?'本机测试 · ':'';
    const result={
      waiting:['natural-working','正在处理',['已接收完整目标，等待结果。',false]],
      text:['natural-text','文字答复已返回',[fixture?'本机虚构文字答复，查看详情。':'文字答案已返回，查看详情。',true]],
      search:['natural-search','已取得公开来源',[fixture?'实际本机虚构 Search 回执；不是互联网实际事实。':'公开来源已返回；结论仍需核对，查看详情。',true]],
      unverified:['natural-unverified','查询结论未核实',['已有来源，结论未核对；请查看详情。',true]],
      failed:['natural-failed','本次未取得答复',['未取得完整答复，可能已经发送；先核对详情。',true]]
    }[n.resultKind];
    const event=f.status==='waiting'?f.events[0]:f.events.at(-1);
    const [status,title,description]=result;
    return [{...make('dsh',f.taskId,f.revision,status,prefix+title,description),turn:f.turn,eventSeq:event.sequence}];
  }
  // Defence for the natural short goal (already abbreviated by the Host)
  // and for a literal reply excerpt. Even an obviously truncated path or
  // URI prefix must stay in full detail, not in an ambient floating notice.
  // This is intentionally a conservative local display rule, not intent
  // classification, permission, or a guarantee of all possible privacy.
  function safeNaturalNoticeText(raw){
    if(typeof raw!=='string'||!raw.trim()||
       /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/u.test(raw))
      return false;
    if(/(?:密码|口令|密钥|令牌|验证码|私钥|凭据|身份证|银行卡|password|secret|bearer|api[ _-]?key|token|https?:|file:|@|\b(?:sk|pk|ghp|gho|xox[baprs])-|[A-Za-z0-9_-]{16,}|\d{8,})/iu.test(raw))return false;
    // Full URI schemes, recognizable address prefixes, and truncated
    // address punctuation are not needed to describe the task in a bubble.
    if(/(?:\b[A-Za-z][A-Za-z0-9+.-]{0,23}:\/\/|\b(?:ftp|sftp|ssh|smb|mailto|tel|data|webdav|vscode|chrome|edge|app|rdp):|\b[A-Za-z][A-Za-z0-9+.-]{0,23}:\/{0,1}(?=…$)|\bwww(?:\.|(?=…?$)))/iu.test(raw))return false;
    if(/(?:\/(?:Users|home|tmp|etc|var|private|root|opt|Volumes|workspace|mnt|run|proc|sys|dev)(?:[\/\\]|(?=…?$))|[A-Za-z]:[\/\\]|~[\/\\]|\.\.?[\/\\]|\\\\[^\s]+|(?:^|[\s(（"'：:])\/[^\/\s，。！？)]+|\/[A-Za-z0-9._-]{1,20}…$)/iu.test(raw))return false;
    return true;
  }
  // Only literal short original model text in a current *accepted* natural
  // result; no summary model, inferred action, stored history or raw source
  // body. Recognizably private or malformed text is left in full detail.
  function naturalResultPreview(s,f=textFact(s)){
    const n=naturalTextFact(s,f);
    if(!n||n.status!=='reply'||!['text','search'].includes(n.resultKind)||
       typeof s.detail!=='string'||s.detail.length>16000)return '';
    let raw=s.detail;
    const restart='本机 DSH 对话进程已重启，未接续之前的对话。\n';
    if(raw.startsWith(restart))raw=raw.slice(restart.length);
    const host='DSH 文字建议 · ';
    if(!raw.startsWith(host))return '';
    raw=raw.slice(host.length);
    const direct='本轮仅 DSH 文字答复或计划，未取得公开查询回执，未操作电脑。\n';
    const search='DSH 模型整理（来源内容和结论仍需核对）：\n';
    if(n.resultKind==='text'){
      if(!raw.startsWith(direct))return '';
      raw=raw.slice(direct.length);
    }else{
      if(!raw.startsWith(search))return '';
      const label=n.fixture?'本机合成 Search API 来源（并非实际互联网查询）':'DeepSeek Search API 已返回本轮公开来源';
      const mark='\n'+label+'；实际查询：',end=raw.lastIndexOf(mark);
      if(end<search.length)return '';
      const sources=raw.slice(end+mark.length).split('\n').slice(1).filter(x=>x.startsWith('• '));
      if(!sources.length||sources.length>3)return '';
      const urls=new Set();
      for(const line of sources){
        const url=line.slice(line.lastIndexOf(' — ')+3);
        if(!line.includes(' — ')||!/^https?:\/\/[^\s)\]<>，。！？]+$/u.test(url)||urls.has(url))return '';
        urls.add(url);
      }
      raw=raw.slice(search.length,end);
      // The real Access has independently compared the answer's citations
      // to these actual sources. Only remove exact links from that receipt;
      // do not retain arbitrary URL/credential text as a short result.
      let unknown=false,matched=false;
      raw=raw.replace(/\[([^\]\r\n]{1,200})\]\((https?:\/\/[^\s)\]<>，。！？]+)\)/gu,
        (all,title,url)=>urls.has(url)?(matched=true,title):(unknown=true,all));
      raw=raw.replace(/https?:\/\/[^\s)\]<>，。！？]+/gu,url=>urls.has(url)?(matched=true,''):(unknown=true,url));
      if(unknown||!matched)return '';
    }
    if(!safeNaturalNoticeText(raw))return '';
    const result=raw.replace(/\s+/gu,' ').trim();
    const chars=Array.from(result);
    return chars.slice(0,28).join('')+(chars.length>28?'…':'');
  }

  // Current real ordinary text (including the paired official Desktop).
  // No extra Host marker is needed: the existing current Host already
  // declares its actual receiver, typed-only mode and contradictory modes.
  function realDirectVoice(s){
    const v=s?.continuousVoice;
    return expectedNaturalSource(s)&&s.dshTextReceiver==='deepseek'&&
      v.kwsReady===false&&v.directOrdinaryAudio===true&&!Object.hasOwn(v,'directOrdinaryAudioFixture');
  }
  function plainOfficialVoice(s){
    const w=s?.officialWorkbench;
    // The actual original companion owns this canonical-workbench fact.
    // Its one-shot real direct source has no legacy response wrapper.
    // This is presentation only; it grants no text, mic or tool access.
    return realDirectVoice(s)&&w!==null&&typeof w==='object'&&
      Object.keys(w).length===1&&typeof w.available==='boolean';
  }
  function plainRealText(s){
    return plainOfficialVoice(s)||(s?.dshTextOnly===true&&s.dshTextReceiver==='deepseek'&&
      s.dshTeamMode!==true&&s.dshPreview==null&&s.continuousVoice==null&&
      !['dshNaturalTurn','dshNaturalTeamFixture','dshTeamTurn','dshNaturalScopeRequestFixture','dshScopeRequest'].some(k=>Object.hasOwn(s,k)));
  }
  function plainContentText(s){
    // Even the previous real direct SDK lane uses literal current text
    // cards; its isolated engineering-detail view remains separate.
    return plainRealText(s)||(realDirectVoice(s)&&(!s.dshNaturalTurn||
      ['waiting','failed','text'].includes(s.dshNaturalTurn.resultKind)));
  }
  function plainCompleted(s){
    if(rootReplyFact(s))return true;
    const f=textFact(s);
    if(!plainRealText(s)||f?.status!=='reply')return false;
    if(!plainOfficialVoice(s))return true;
    const v=s.continuousVoice;
    return naturalTextFact(s,f)?.resultKind==='text'&&v.ordinaryTaskCaptureRelease==='known'&&
      v.listening===false&&v.naturalAcceptedTurns===1&&v.naturalReplies===1&&
      s.voice?.active===false&&['off','expired'].includes(s.voice?.stage);
  }
  function plainRealReplyText(s,f=textFact(s)){
    const actual=textFact(s),prefix='DSH 文字建议 · ';
    if(!plainContentText(s)||!actual?.events||!f?.events||actual.status!=='reply'||
       f.taskId!==actual.taskId||f.revision!==actual.revision||f.turn!==actual.turn||f.status!=='reply'||
       typeof s.detail!=='string'||(s.officialOrdinaryInput==null&&s.detail.length>16384)||
       realDirectVoice(s)&&naturalTextFact(s,f)?.resultKind!=='text')return '';
    const restart='本机 DSH 对话进程已重启，未接续之前的对话。\n';
    const body=s.detail.startsWith(restart)?s.detail.slice(restart.length):s.detail;
    if(!body.startsWith(prefix))return '';
    let raw=body.slice(prefix.length);
    const legacy='本轮仅 DSH 文字答复或计划，未取得公开查询回执，未操作电脑。\n';
    if(realDirectVoice(s)&&!plainOfficialVoice(s)&&raw.startsWith(legacy))raw=raw.slice(legacy.length);
    return raw.trim();
  }
  function plainRealResultPreview(s,f=textFact(s)){
    return boundedReplyPreview(plainRealReplyText(s,f),ordinaryPresentation(s));
  }
  function ordinaryPresentation(s){
    const o=s?.officialOrdinaryInput;
    return plainRealText(s)&&o&&Object.keys(o).length===3&&
      ['available','connected','voiceAvailable'].every(k=>typeof o[k]==='boolean');
  }
  function officialTaskNavigationFact(s,f=textFact(s)){
    const n=s?.officialTaskNavigation,actual=textFact(s);
    // UI-only observation: no official Session id, URL, path or authority.
    // Only the actual ordinary terminal receipt is an admissible title.
    if(!ordinaryPresentation(s)||s.replyRefreshPending===true||!actual||!f||
       actual.status!=='reply'||f.status!=='reply'||actual.taskId!==f.taskId||actual.revision!==f.revision||actual.turn!==f.turn||
       !n||typeof n!=='object'||Object.keys(n).length!==5||
       n.taskId!==f.taskId||n.revision!==f.revision||n.turn!==f.turn||typeof n.available!=='boolean'||
       typeof n.title!=='string'||n.title.trim()!==n.title||Array.from(n.title).length>160||
       /[\r\n\t]/u.test(n.title)||!safeNaturalNoticeText(n.title))return null;
    return Object.freeze({taskId:n.taskId,revision:n.revision,turn:n.turn,title:n.title,available:n.available});
  }
  function officialTaskNavigationList(s,current=officialTaskNavigationFact(s)){
    const list=s?.officialTaskNavigationList;
    const output=current?[current]:[];
    if(!ordinaryPresentation(s)||!Array.isArray(list)||list.length>32)return output;
    for(const n of list){
      if(!n||Object.keys(n).length!==5||!isId(n.taskId,ID32)||!isRevision(n.revision)||!isRevision(n.turn)||
         typeof n.available!=='boolean'||typeof n.title!=='string'||n.title.trim()!==n.title||Array.from(n.title).length>160||
         /[\r\n\t]/u.test(n.title)||!safeNaturalNoticeText(n.title))continue;
      if(!output.some(x=>x.taskId===n.taskId&&x.revision===n.revision&&x.turn===n.turn))output.push(n);
    }
    return output;
  }
  function boundedReplyPreview(raw,readable=false){
    if(!safeNaturalNoticeText(raw)){
      // A later reference or other private/unsafe suffix must not hide an
      // earlier complete safe literal answer. Never display a partial URL,
      // credential or arbitrary later fragment selected out of context.
      const boundaries=readable?[...raw.matchAll(/[。！？\r\n]|[.!?](?=\s|$)/gu)].map(m=>m.index+1):
        [raw.search(/[。！？\r\n]|[.!?](?=\s|$)/u)+1];
      let prefix='';
      for(const end of boundaries){
        if(end<=0||!safeNaturalNoticeText(raw.slice(0,end)))break;
        prefix=raw.slice(0,end);
        if(!readable||Array.from(prefix).length>=240)break;
      }
      if(!prefix)return '';
      raw=prefix;
    }
    // Literal, bounded current-window text only. Remove superficial bold
    // markup so this is a conversational bubble, not a rendered document.
    const literal=raw.replace(/\*\*([^*\r\n]{1,120})\*\*/gu,'$1');
    const body=(readable?literal.replace(/\r\n?/gu,'\n').replace(/[^\S\n]+/gu,' ')
      .replace(/ *\n */gu,'\n').replace(/\n{3,}/gu,'\n\n'):literal.replace(/\s+/gu,' ')).trim();
    const chars=Array.from(body),limit=readable?240:64;
    return chars.slice(0,limit).join('')+(chars.length>limit?'…':'');
  }
  // One user-facing preparation milestone, only from the actual accepted
  // native text-turn sequence. Starting a model step does NOT establish
  // provider delivery or any external action.
  function plainPreparation(f){
    const e=f?.events;
    return f?.status==='waiting'&&Array.isArray(e)&&
      ['accepted','handoff','sdk_received','model_step'].every((stage,i)=>e[i]?.stage===stage)?e[3]:null;
  }
  function plainRealFacts(s,f){
    if(!plainContentText(s))return [];
    if(!f?.events){
      const actual=project(s);
      return actual?.status==='paused'?[{...actual,plainText:true}]:[];
    }
    if(realDirectVoice(s)){
      const n=naturalTextFact(s,f);
      if(!n||f.status==='reply'&&n.resultKind!=='text')return [];
    }
    // Only the latest observed human milestone: don't replay earlier
    // stages on the first poll or expose pipeline/SDK diagnostic events.
    const preparing=plainPreparation(f);
    const labels={
      waiting:preparing?['text-preparing','正在准备答复',['正在准备答复…',false]]:
        ['text-wait','正在处理',['正在处理你的问题…',false]],
      reply:['text-reply','答复已完成',['答复已完成。',true]],
      failed:['text-failed','未取得答复',['这次没有取得完整答复，可能已发送。',true]]
    };
    const [status,title,description]=labels[f.status];
    const event=f.status==='waiting'?(preparing||f.events[0]):f.events.at(-1);
    if(ordinaryPresentation(s)&&f.status==='reply'){
      const nav=officialTaskNavigationFact(s,f);
      return [{...make('dsh',f.taskId,f.revision,status,title,[nav?nav.title+' · 已完成':'DSH 已完成',true]),
        turn:f.turn,eventSeq:event.sequence,plainText:true,ordinaryDshCompletion:true,...(nav?{navigationTitle:nav.title}:{})}];
    }
    return [{...make('dsh',f.taskId,f.revision,status,title,description),
      turn:f.turn,eventSeq:event.sequence,plainText:true}];
  }

  function rootWorkFact(s){
    const w=s?.independentRootWork;
    if(s?.independentRoot!==true||!w||Object.keys(w).length!==5||!isId(w.taskId,ID32)||!isRevision(w.revision)||
       !['web','visual'].includes(w.kind)||!['running','completed','empty','not_admitted','unknown','needs_user_verification','withdrawn'].includes(w.status)||
       typeof w.stage!=='string'||typeof s.detail!=='string'||s.taskId!==null||s.receiptCurrent!==false||
       w.status==='running'&&s.phase!=='thinking'||w.status!=='running'&&!['done','error','stopping'].includes(s.phase))return null;
    const body=boundedReplyPreview(s.detail,ordinaryPresentation(s)&&w.status!=='running');
    if(!body)return null;
    return {...make('root-work',w.taskId,w.revision,w.status==='running'?'root-work-'+w.stage:'root-work-'+w.status,'',[body,w.status!=='running']),plainText:true};
  }
  function rootReplyFact(s){
    const r=s?.independentRootReply;
    if(s?.independentRoot!==true||!r||Object.keys(r).length!==2||!isId(r.id,ID24)||
       !['reply','clarify','blocked'].includes(r.status)||s.phase!==(r.status==='blocked'?'error':'done')||s.taskId!==null||
       s.receiptCurrent!==false||typeof s.detail!=='string'||
       s.replySource!==(r.status==='reply'?'local_chat':r.status==='blocked'?'local_validation_rejection':'local_clarification'))return null;
    const body=boundedReplyPreview(s.detail,ordinaryPresentation(s));
    if(!body)return null;
    // Conversation request ID is display grouping only; this kind never
    // opens task details or sends stop/navigate/execute commands.
    return {...make('conversation',r.id,null,'root-'+r.status,'',[body,true]),plainText:true};
  }
  // Exact local original Host first-turn snapshots are independent of the
  // legacy single foreground DSH/native lane. A first-decision receipt never
  // establishes computer effects or a completed DSH execution.
  const firstLabels=Object.freeze({
    queued:['已接收指令','等待前一轮首决策，尚未发送模型。',false],
    queue_retired:['待发送指令未接纳','任务或授权已变化、超时或撤回。本句没有发送模型，可重新表达。',true],
    waiting:['正在理解','正在理解这次指令…',false],
    provisional:['正在答复','正在形成答复…',false],
    answer:['普通答复','答复已完成',true],
    computer_admitted:['电脑任务已接纳','本机已接纳原电脑任务，操作结果待核验。',false],
    dsh_admitted:['DSH 委托待提交','本机已接纳首决策，尚待原 DSH 提交回执。',false],
    computer_deferred:['等待当前操作核验','已保留新指令，等待原操作核验。',false],
    computer_update_unverified:['未恢复操作','旧操作结果未获核验，新指令没有执行。',true],
    computer_update_expired:['本次改口已过期','没有在本次有效期内取得核验，不会自动重试。',true],
    computer_update_stopped:['已撤回新指令','已撤回这次改口，不会再按它执行。',true],
    computer_reobserved:['已取得新画面','旧输入已释放，正在按新画面核对原指令。',false],
    computer_scheduled:['电脑任务','已交原电脑任务，操作结果待核验。',false],
    computer_running:['正在操作电脑','原电脑任务正在执行，结果仍待核验。',false],
    computer_verified:['电脑任务已核验','原任务成功结束，且已核验实际操作结果。',true],
    computer_unknown:['操作结果待核对','本轮操作已结束，但结果证据不足，请勿直接重试。',true],
    computer_stopped:['电脑操作已停止','本轮执行已中止；已发出的操作可能仍需核对。',true],
    computer_handoff:['原操作已暂停','正在改口接续；原操作的结果并未因暂停而确认。',true],
    computer_goal_queued:['目标已排队','当前目标完成后继续这个目标。',false],
    computer_goal_replacing:['正在切换目标','先释放当前输入并获取新画面，再开始新目标。',false],
    computer_interrupted:['原目标已中断','新目标已经接续；原目标没有被标记完成。',true],
    computer_goal_paused:['目标暂停 · 保留进度','任务尚未完成；保留原目标和进度，等待可继续的观察或新指令。',false],
    dsh_submitted:['DSH 委托','已提交原 DSH 任务，结果待返回。',false],
    dsh_queued:['DSH 等待执行','原任务在官方等待队列。',false],
    dsh_running:['DSH 执行中','原 DSH 回合正在运行。',false],
    dsh_completed:['DSH 回合已结束','原 DSH 回合已结束，实际外部效果需核对。',true],
    dsh_failed:['DSH 回合未正常结束','原 DSH 回合失败或未完整结束。',true],
    dsh_stopped:['DSH 已中止','原 DSH 回合中止或待发消息已取消；已发生效果仍需核对。',true],
    dsh_superseded:['DSH 原待发已替换','原待发消息已被替换，不是外部效果停止证明。',true],
    dsh_result_unknown:['DSH 回合结果待核','未能将原回合完整结果归属到本次任务。',true],
    dsh_stopping:['正在核对停止','本机已撤回，等待原 DSH 精确回执。',false],
    dsh_stop_unknown:['DSH 停止待核','本机已撤回，未确认原 DSH 停止。',true],
    dsh_unknown:['DSH 状态待核对','未确认提交结果，请核对原任务。',true],
    dsh_not_admitted:['DSH 未接纳','原 DSH 未接纳本次委托。',true],
    provider_unavailable:['模型暂不可用','本次未接通所选模型。',true],
    not_admitted:['本地状态','这条指令未被接纳。这是叩问的本地状态，不是模型回复。',true],
    blocked_visual:['画面待核对','操作目标画面或坐标未通过核对，未操作。',true],
    blocked_owner_input:['前一步待核对','当前输入状态尚未确认，本次没有投递操作。已有授权仍有效。',false],
    route_not_authorized:['范围不匹配','本次指令未获当前范围接纳。',true],
    unknown:['结果待核对','未取得可核对的完整结果，请勿自动重试。',true],
    withdrawn_unknown:['已撤回','本机已撤回；已送达内容仍需核对。',true]
  });
  // Ordinary computer operation is quiet. Every admitted C goal/revision,
  // progress, handoff, pause, Stop and result remains in truthful task/
  // conversation detail; none is another desktop card to dismiss. A blocked
  // request or real failure may need attention, but only a short notice.
  // Before a route is known, queued/waiting is not a user-visible operation.
  const cNoticeStatuses=new Set(['computer_update_unverified','computer_update_expired',
    'blocked_visual','blocked_owner_input','provider_unavailable','not_admitted',
    'route_not_authorized','unknown','withdrawn_unknown']);
  const unclassifiedNoticeStatuses=new Set(['queue_retired','blocked_visual','blocked_owner_input',
    'provider_unavailable','not_admitted','route_not_authorized','unknown','withdrawn_unknown']);
  const unclassifiedWaitingStatuses=new Set(['queued','waiting']);
  function validGoalFeedback(r){
    return !Object.hasOwn(r,"goalFeedback")||(r.route==="C"&&r.status==="computer_verified"&&typeof r.goalFeedback==="string"&&r.goalFeedback.length>0&&r.goalFeedback.length<=1024&&r.goalFeedback===r.goalFeedback.trim()&&!/[\p{C}\u2028\u2029]/u.test(r.goalFeedback));
  }
  function firstFacts(s){
    const v=s?.nativeFirstDecision;
    if(!v||typeof v!=='object'||Object.keys(v).length!==2||!isId(v.scope,ID32)||
       !Array.isArray(v.records)||v.records.length>67)return null; // 3 first receipts + bounded actual D task views, still 3 visual slots
    const out=[],seen=new Set();
    for(const r of v.records){
      if(!r||typeof r!=='object'||!isId(r.requestId,ID32)||seen.has(r.requestId)||
         typeof r.taskId!=='string'||!r.taskId||r.taskId.length>512||/[\s\u0000-\u001f]/u.test(r.taskId)||
         !isRevision(r.revision)||!Object.hasOwn(firstLabels,r.status)||
         typeof r.text!=='string'||r.text.length>16384||
         (Object.hasOwn(r,'route')&&!['A','C','D'].includes(r.route))||
         (Object.hasOwn(r,'inputText')&&(typeof r.inputText!=='string'||!r.inputText.trim()||r.inputText.length>16384))||
         !validGoalFeedback(r)||Object.keys(r).some(k=>!['taskId','revision','requestId','status','text','route','inputText','goalFeedback'].includes(k)))return null;
      if(r.status==='answer'&&(r.route!=='A'||!r.text.trim())||
         r.status==='provisional'&&(r.route!=='A'||!r.text)||
         r.status.startsWith('computer_')&&r.route!=='C'||
         r.status.startsWith('dsh_')&&r.route!=='D')return null;
      seen.add(r.requestId);
      const [title,label,fixed]=firstLabels[r.status];
      const notice=r.route==='C'?cNoticeStatuses.has(r.status):!r.route&&unclassifiedNoticeStatuses.has(r.status);
      const detailOnly=r.route==='C'&&!notice||!r.route&&unclassifiedWaitingStatuses.has(r.status);
      const body=r.status==='answer'||r.status==='provisional'||r.status==='dsh_completed'?r.text:'';
      const summary=body&&r.status!=='dsh_completed'?boundedReplyPreview(body,false)||label:label;
      // The local display id is the immutable input request, not a task
      // control ID. No action/permission or DSH Session reference is exposed.
      out.push({...make('first-input',r.requestId,null,'first-'+r.status,title,[summary,fixed&&r.status!=='answer'&&!detailOnly&&!notice]),
        firstInput:true,firstRoute:r.route||null,firstDetailOnly:detailOnly,firstNotice:notice,ordinaryReadable:r.status==='answer',
        firstQuestion:r.inputText||'',firstDetail:r.status==='dsh_completed'&&body?label+'\n'+body:r.goalFeedback||body||label,
        boundTaskId:r.taskId,boundRevision:r.revision,
        // Internal display latch only. The original Host's actual
        // admitted/receipt record may bind a v2 request-shaped preview
        // once. No control ID or permission originates in this renderer.
        firstBound:(r.route==='C'&&r.status.startsWith('computer_')||
                    r.route==='D'&&r.status.startsWith('dsh_')),
        firstTerminal:fixed});
    }
    return {scope:v.scope,facts:out};
  }
  // Read-only bounded current-session conversation from the exact Host.
  // Never reconstruct history from disappearing desktop notification cards.
  function conversationFact(s){
    const v=s?.nativeConversation;
    if(!v||typeof v!=='object'||Object.keys(v).length!==2||!isId(v.scope,ID32)||
       !Array.isArray(v.records)||v.records.length>100||
       (s.nativeFirstDecision?.scope!==undefined&&s.nativeFirstDecision.scope!==v.scope))return null;
    const records=[],seen=new Set();
    for(const r of v.records){
      if(!r||typeof r!=='object'||!isId(r.requestId,ID32)||seen.has(r.requestId)||
         typeof r.taskId!=='string'||!r.taskId||r.taskId.length>512||/[\s\u0000-\u001f]/u.test(r.taskId)||
         !isRevision(r.revision)||!['A','C','D'].includes(r.route)||!Object.hasOwn(firstLabels,r.status)||
         typeof r.text!=='string'||r.text.length>16384||
         (Object.hasOwn(r,'inputText')&&(typeof r.inputText!=='string'||r.inputText.length>16384))||
         !validGoalFeedback(r)||Object.keys(r).some(k=>!['taskId','requestId','revision','route','status','text','inputText','elapsedMs','goalFeedback'].includes(k)))return null;
      if(r.route==='A'?(r.status!=='answer'||!r.text.trim()||!r.inputText?.trim()||Object.hasOwn(r,'elapsedMs')):
         (r.text!==''||Boolean(r.inputText)||r.route==='C'&&!r.status.startsWith('computer_')||r.route==='D'&&!r.status.startsWith('dsh_')))return null;
      const timed=Object.hasOwn(r,'elapsedMs');
      if(timed&&(r.route!=='C'||!Number.isSafeInteger(r.elapsedMs)||r.elapsedMs<0||
        !['computer_verified','computer_handoff','computer_stopped','computer_unknown','computer_goal_paused','computer_interrupted'].includes(r.status)))return null;
      seen.add(r.requestId);
      records.push(Object.freeze({requestId:r.requestId,route:r.route,status:r.status,question:r.inputText||'',
        reply:r.route==='A'?r.text:r.goalFeedback||'',label:firstLabels[r.status][0],
        summary:r.route==='A'?'':firstLabels[r.status][1],...(timed?{elapsedMs:r.elapsedMs}:{})}));
    }
    return Object.freeze({scope:v.scope,records:Object.freeze(records)});
  }
  // A completed, *foreground ordinary reply*, not the global completion of
  // whichever task happens to be visible. A newer error, waiting or active
  // C/D receipt vetoes the pulse; never emit reply content to the renderer.
  function foregroundFirstAnswer(s){
    if(s?.phase!=='done'||s.receiptCurrent!==false||s.taskId!==null||s.dshTask||
       s.localReplyId||s.externalActive||s.externalBusy||s.localReplyDraining||
       s.independentDesktopPermission?.operation_active||s.independentDesktopPermission?.stop_pending||
       !['local_chat','local_clarification'].includes(s.replySource)||typeof s.detail!=='string')return null;
    const f=firstFacts(s),end=f?.facts.at(-1);
    if(!end||!end.firstTerminal||end.status!=='first-answer'||end.firstDetail!==s.detail||
       f.facts.some(r=>!r.firstTerminal))return null;
    return f.scope+':'+end.taskId;
  }
  function projectFacts(snapshot){
    const visual=visualReceiptFact(snapshot);if(visual)return [visual];
    const direct=rootReplyFact(snapshot);if(direct)return [direct];
    const own=rootWorkFact(snapshot);if(own)return [own];
    if(snapshot&&Object.hasOwn(snapshot,'dshNaturalTurn')&&!declaredNaturalSource(snapshot)){
      // A contradictory natural marker is not a legacy generic text turn.
      const actual=project(snapshot);
      return actual?.kind==='local'?[actual]:[];
    }
    if(plainContentText(snapshot))return plainRealFacts(snapshot,textFact(snapshot));
    if(declaredNaturalSource(snapshot)&&(snapshot.dshTextTurn||Object.hasOwn(snapshot,'dshNaturalTurn')||
       snapshot.dshTask&&snapshot.taskId===null&&snapshot.receiptCurrent===false))
      return naturalFacts(snapshot,textFact(snapshot));
    if(snapshot&&Object.hasOwn(snapshot,'dshNaturalTeamFixture')&&expectedTeamSource(snapshot)!==voiceTeamSource)return [];
    const f=textFact(snapshot);
    let request=null;
    if(snapshot&&Object.hasOwn(snapshot,'dshNaturalScopeRequestFixture')){
      if(!expectedScopeRequestSource(snapshot))return [];
      if(f||Object.hasOwn(snapshot,'dshScopeRequest')){
        request=scopeRequestFact(snapshot,f);
        if(!request)return [];
      }
    }
    if(snapshot?.dshTeamMode===true&&['local_fixture','deepseek'].includes(snapshot.dshTextReceiver)&&f)return teamFacts(snapshot,f);
    if(f?.events){
      const fixture=snapshot.dshTextReceiver==='local_fixture';
      return f.events.map(event=>{
        const [status,title,data]=textStages[event.stage];
        let label=fixture?'本机测试 · '+title:title;
        let desc=event.stage==='reply'&&fixture?
            ['本机虚构回环文字答复已返回；不是实际模型或电脑操作回执。',true]:data;
        if(event.stage==='reply'&&request?.need){
          const target=request.need==='observe'?'看屏':'电脑操作';
          return {...make('dsh',f.taskId,f.revision,'text-scope-'+request.need,
            '本机测试 · 请求核对'+target+'范围',
            ['尚未获准；未读屏、未执行。仅有 DSH 范围核对请求。',true]),turn:f.turn,eventSeq:event.sequence};
        }
        return {...make('dsh',f.taskId,f.revision,status,label,desc),
          turn:f.turn,eventSeq:event.sequence};
      });
    }
    const fact=project(snapshot);
    return fact?[fact]:[];
  }
  function create({ttl=8000,manualAdmission=false}={}){
    if(!Number.isFinite(ttl)||ttl<=0||typeof manualAdmission!=='boolean')throw new TypeError('invalid briefing options');
    const records=new Map(), retired=new Set(), revokedRevisions=new Set(), taskOrdinals=new Map();
    const streamHeads=new Map(), highestTurns=new Map();
    const firstKeys=new Set();let firstScope=null;
    let scope=null, highest=0, currentKey=null, currentGroup=null, lineage=null, revision=null;
    let visible=[], tick=null, held=false, generation=0, ordinal=0, warningOrdinal=0;
    function clear(){
      generation++;ordinal=0;warningOrdinal=0;records.clear();retired.clear();revokedRevisions.clear();
      taskOrdinals.clear();streamHeads.clear();highestTurns.clear();firstKeys.clear();firstScope=null;visible=[];
      currentKey=currentGroup=lineage=revision=null;scope=null;held=false;
    }
    const laneOf=f=>JSON.stringify([f.kind,f.taskId]);
    const identityOf=f=>JSON.stringify([generation,f.kind,f.taskId,f.revision]);
    const groupOf=f=>f.eventSeq===undefined?null:JSON.stringify([identityOf(f),f.turn]);
    const keyOf=f=>f.eventSeq===undefined?identityOf(f):JSON.stringify([groupOf(f),f.eventSeq]);
    const isCurrent=r=>r&&(firstKeys.has(r.key)||r.key===currentKey||currentGroup!==null&&groupOf(r)===currentGroup);
    // Detail-only records still participate in exact scope, revision,
    // terminal latching and the task list. They consume no flow slot,
    // require no dismissal and never compete with A/D or real C results.
    const active=r=>r&&!r.closed&&!r.firstDetailOnly;
    const waiting=()=>[...records.values()].filter(r=>active(r)&&!visible.includes(r.key));
    const nextWaiting=()=>{
      const q=waiting(), fixed=q.find(r=>r.fixed);
      // Normally a new fixed event follows its already observed milestones.
      // A stationary geometric blockade can require the narrow, explicit
      // display-only blockedFixed admission below; it never invents either.
      return fixed&&groupOf(fixed)!==null?
        q.find(r=>groupOf(r)===groupOf(fixed)&&r.eventSeq<fixed.eventSeq)||fixed:
        fixed||q[0];
    };
    function blockedFixedCandidate(){
      if(!manualAdmission)return null;
      const next=nextWaiting(),fixed=waiting().find(r=>r.fixed);
      // Only an already received earliest fixed event behind its OWN
      // earlier temporary, never another task/turn or a synthetic event.
      return next&&!next.fixed&&fixed&&groupOf(fixed)!==null&&
        groupOf(next)===groupOf(fixed)&&next.eventSeq<fixed.eventSeq?fixed:null;
    }
    function displayRates(){
      const out=new Map();
      const shown=visible.filter(k=>active(records.get(k)));
      for(const k of shown)if(!records.get(k).fixed)out.set(k,held&&records.get(k).status!=='first-answer'&&!records.get(k).firstNotice?0:1);
      // Pressure does not remove a card or change its elapsed progress.
      // Only the oldest displayed temporary card runs faster. The initial
      // eight-second budget remains the same; 1/2/3+ waiting cards produce
      // 2/3/4x pace, respectively. Fixed cards never enter this clock.
      const backlog=waiting().length;
      if(!held&&shown.length===3&&backlog>0&&out.size){
        const oldest=out.keys().next().value;
        out.set(oldest,1+Math.min(records.get(oldest).ordinaryReadable?1:3,backlog));
      }
      return out;
    }
    function advance(now){
      if(!Number.isFinite(now)||now<0)throw new TypeError('invalid monotonic time');
      if(tick===null){tick=now;return;}
      const elapsed=Math.max(0,now-tick);tick=Math.max(tick,now);
      // Charge the just-ended interval only to cards that were actually
      // admitted to the display, with the rate then in force. A new arrival,
      // hold or dismissal changes subsequent intervals, not past progress.
      // If a tick arrives late, queued cards are not retroactively displayed
      // or aged; their clock starts when fill admits them at this tick.
      for(const [k,rate] of displayRates()){
        const r=records.get(k);
        r.left=Math.max(0,r.left-elapsed*rate);
        if(r.left===0)r.closed=true;
      }
      // An ordinary reply or failure notice is transient, not a backlog.
      // Its lifetime continues off-rail (reader open/all safety slots full).
      for(const r of records.values())if(active(r)&&(r.status==='first-answer'||r.firstNotice)&&!visible.includes(r.key)){
        r.left=Math.max(0,r.left-elapsed);
        if(r.left===0)r.closed=true;
      }
    }
    function fill(){
      // One latest ordinary answer, not a queue of fixed task alerts.
      // Never close an independent C/D status, including Stop/approval.
      const ordinary=r=>r.firstInput===true&&r.firstRoute==='A'&&['first-waiting','first-queued','first-provisional','first-answer'].includes(r.status);
      // At most the latest genuine first-route warning competes for a slot.
      // Older warnings stay in the task list, never revived by stale polls.
      // A shared animation tick needs no extra history array allocations.
      let latest=null,warning=null;
      for(const r of records.values()){
        if(ordinary(r)&&firstKeys.has(r.key)&&(!latest||r.ordinal>latest.ordinal))latest=r;
        if(r.firstNotice&&(!warning||r.warningOrdinal>warning.warningOrdinal))warning=r;
      }
      for(const r of records.values())if(ordinary(r)&&r!==latest||r.firstNotice&&r!==warning)r.closed=true;
      visible=visible.filter(k=>active(records.get(k)));
      // A shared visual flow may temporarily have count capacity but no
      // collision-free birthplace. It alone decides actual display admission.
      // Queued records keep a full budget and do not move or fade in advance.
      if(manualAdmission)return;
      // Fixed events have first claim on a genuinely empty position. They
      // cannot force a temporary card off the display before its own exit.
      // All three fixed: no clock advances a slot, so wait for explicit X.
      while(visible.length<3){
        const r=nextWaiting();
        if(!r)break;visible.push(r.key);
      }
    }
    function ingestFirst(snapshot){
      const v=firstFacts(snapshot), scope=v?.scope??null;
      if(scope!==firstScope){
        // Keep legacy cards, but never project another profile's first
        // replies. Scope rotation also retires old fixed local details.
        for(const [key,r] of records)if(r.firstInput===true)records.delete(key);
        firstKeys.clear();firstScope=scope;
      }
      firstKeys.clear();
      if(!v)return;
      for(const fact of v.facts){
        // A read-only detail remains bound even across an unlikely request-ID
        // collision in another provider/account scope.
        const key=JSON.stringify([scope,keyOf(fact)]), r=records.get(key);
        if(r&&(r.boundTaskId!==fact.boundTaskId||r.boundRevision!==fact.boundRevision)){
          // v2 waiting/queued preview has the fresh request ID and rev1.
          // A validated admitted/actual C/D record can bind that same
          // request once to an older task's *next* execution revision.
          // No rebind from an already bound/terminal/A reply, no new card.
          const unbound=r.firstInput===true&&r.firstBound!==true&&!r.firstTerminal&&
            r.boundTaskId===r.taskId&&r.boundRevision===1&&
            ['first-waiting','first-queued'].includes(r.status);
          if(!unbound||fact.firstBound!==true||fact.boundTaskId===r.taskId||fact.boundRevision<2)continue;
        }
        if(r?.firstBound&&fact.firstBound!==true&&['first-waiting','first-queued','first-provisional'].includes(fact.status))
          continue; // late provisional state cannot unbind an actual task
        // Preserve the original input identity. A later task lifecycle
        // observation may omit the local question, but cannot substitute one.
        if(r?.firstQuestion&&fact.firstQuestion&&r.firstQuestion!==fact.firstQuestion)continue;
        if(r?.firstQuestion&&!fact.firstQuestion)fact.firstQuestion=r.firstQuestion;
        if(r?.firstTerminal){
          if(r.status!==fact.status||r.firstDetail!==fact.firstDetail)continue;
          firstKeys.add(key);continue; // never reopen a dismissed terminal
        }
        firstKeys.add(key);
        if(!r){
          records.set(key,{...fact,key,ordinal:++ordinal,closed:false,left:ttl,duration:ttl,
            ...(fact.firstNotice?{warningOrdinal:++warningOrdinal}:{})});
        }else{
          const answer=fact.status==='first-answer';
          const notice=fact.firstNotice&&(!r.firstNotice||r.status!==fact.status);
          const fresh=answer||notice;
          const closed=fresh?false:r.closed&&!fact.fixed;
          // An actual answer or newly observed failure starts its finite
          // display budget only once. Repeated polls cannot renew it.
          Object.assign(r,fact,{closed,firstBound:r.firstBound===true||fact.firstBound===true,
            ...(fresh?{left:ttl,duration:ttl}:{}),...(notice?{warningOrdinal:++warningOrdinal}:{})});
        }
      }
      for(const r of records.values())if(r.firstInput===true&&!r.firstTerminal&&!firstKeys.has(r.key))r.closed=true;
    }
    function ingest(snapshot,meta,now=performance.now()){
      if(!meta||typeof meta.scope!=='string'||!meta.scope||meta.scope.length>128||
         !Number.isSafeInteger(meta.sequence)||meta.sequence<=highest)return false;
      advance(now);
      highest=meta.sequence;
      if(scope!==meta.scope){clear();scope=meta.scope;}
      ingestFirst(snapshot);
      const facts=projectFacts(snapshot).map(f=>ordinaryPresentation(snapshot)&&f.plainText===true?
        {...f,ordinaryReadable:true}:f), fact=facts.at(-1);
      if(!fact){currentKey=currentGroup=null;fill();return true;}
      const lane=laneOf(fact);
      // Do not let a previously superseded task or lower revision reappear
      // even if a later transport response carries that old identity.
      if(retired.has(lane)||revokedRevisions.has(identityOf(fact))||
        lane===lineage&&revision!==null&&fact.revision<revision){
        currentKey=currentGroup=null;fill();return true;
      }
      const group=groupOf(fact);
      if(group!==null){
        // Cumulative exact-turn events are immutable. A late shorter prefix,
        // different event for an existing sequence or earlier turn cannot
        // resurrect progress or falsely relabel another task.
        if(fact.turn<(highestTurns.get(identityOf(fact))||0)||
           fact.eventSeq<(streamHeads.get(group)||0)||
           facts.some(item=>{
             const prior=records.get(keyOf(item));
             return prior&&['status','teamSource','childId','teamTaskId','teamTaskRevision'].some(k=>prior[k]!==item[k]);
           })){
          currentKey=currentGroup=null;fill();return true;
        }
        highestTurns.set(identityOf(fact),fact.turn);streamHeads.set(group,fact.eventSeq);
      }
      if(lineage!==null&&lineage!==lane)retired.add(lineage);
      lineage=lane;revision=fact.revision;
      const k=keyOf(fact);currentKey=k;currentGroup=group;
      if(group!==null){
        let order=taskOrdinals.get(identityOf(fact));
        if(!order){order=++ordinal;taskOrdinals.set(identityOf(fact),order);}
        for(const item of facts){
          const key=keyOf(item);
          if(!records.has(key)){
            const duration=item.ordinaryReadable?Math.max(ttl,14000):ttl;
            records.set(key,{...item,key,ordinal:order,closed:false,left:duration,duration});
          }else if(item.ordinaryDshCompletion&&item.navigationTitle){
            // A metadata read may settle after the actual reply. Keep the
            // exact fixed article and any dismissal, updating only this
            // previously observed current turn's actual safe Session title.
            const prior=records.get(key);
            if(prior.ordinaryDshCompletion){
              prior.navigationTitle=item.navigationTitle;prior.summary=item.summary;
            }
          }
        }
        if(fact.ordinaryReadable&&!fact.fixed){
          // Ordinary current progress is a single observation of this
          // exact turn, not a queue of stale milestones. Other tasks and
          // all fixed results stay untouched.
          for(const r of records.values())if(r.ordinaryReadable&&!r.fixed&&groupOf(r)===group&&r.eventSeq<fact.eventSeq)
            r.closed=true;
        }
        if(fact.plainText===true&&fact.fixed&&['text-reply','text-failed'].includes(fact.status)){
          // The same exact ordinary turn has really settled. Its own
          // superseded provisional cards no longer occupy the geometric
          // track or present "received" instead of the result. Do not
          // evict another task's notices or a fixed result.
          for(const r of records.values())if(r.plainText===true&&!r.fixed&&groupOf(r)===group&&r.eventSeq<fact.eventSeq)
            r.closed=true;
        }
        fill();return true;
      }
      let r=records.get(k);
      // A terminal local receipt and an exact paused DSH revision cannot
      // become active merely because a stale sampled state arrives late.
      if(r&&(r.kind==='local'&&Object.hasOwn(finalLocal,r.status)&&Object.hasOwn(activeLocal,fact.status)||
             r.kind==='dsh'&&(['paused','revoked'].includes(r.status)&&fact.status!==r.status||
               r.visualOutcome===true&&(!fact.visualOutcome&&!['paused','revoked'].includes(fact.status)||
                 fact.visualOutcome===true&&r.status!==fact.status)))){
        currentKey=currentGroup=null;fill();return true;
      }
      if(!r){
        const duration=fact.ordinaryReadable?Math.max(ttl,14000):ttl;
        r={...fact,key:k,ordinal:++ordinal,closed:false,left:duration,duration};
        records.set(k,r);
      }else if((fact.turn??0)<(r.turn??0)&&fact.turn!==undefined){
        currentKey=null;fill();return true; // delayed older turn on same revision
      }else if(r.status!==fact.status||r.turn!==fact.turn){
        // A changed progress message replaces the same card but does not
        // restart its animation or revive an expired/dismissed temporary
        // message. A genuinely new fixed event still deserves notification.
        // An already-open fixed card stays pinned through ordinary progress.
        const pinned=!r.closed&&r.fixed, closed=r.closed&&!fact.fixed;
        Object.assign(r,fact,{fixed:pinned||fact.fixed,closed});
      }
      fill();return true;
    }
    // The presentation layer has checked the shared birthplace. This is
    // display admission ONLY: not a task/permission/approval acknowledgement.
    function admit(key,now=performance.now()){
      if(!manualAdmission)return false;
      advance(now);fill();
      const next=nextWaiting();
      if(held||visible.length>=3||!next||next.key!==key)return false;
      visible.push(key);return true;
    }
    function admitBlockedFixed(key,now=performance.now()){
      // Original renderer alone checks the permanent fixed-region geometry
      // and a physically safe fixed parking slot. This grants display only;
      // queued earlier milestones retain their exact original observations
      // and unspent lifetimes, and can later appear as earlier stages.
      if(!manualAdmission)return false;
      advance(now);fill();
      const fixed=blockedFixedCandidate();
      if(held||visible.length>=3||!fixed||fixed.key!==key)return false;
      visible.push(key);return true;
    }
    function card(r,rates){
      if(!r)return null;
      const current=isCurrent(r);
      const historical=current||r.firstInput===true||(r.kind==='conversation'||r.kind==='root-work'&&r.fixed)||r.eventSeq!==undefined||r.visualOutcome===true||
        (r.kind==='local'&&Object.hasOwn(finalLocal,r.status)||
         r.kind==='dsh'&&['text-reply','text-failed','previewed','expired','cancelled','unavailable','paused','revoked'].includes(r.status));
      // These are observations within this page, not task ledger rows.
      // No authorization/review ticket, original text or project content is
      // retained. An old pending hint must not look like current authority.
      return Object.freeze({
        key:r.key,kind:r.kind,taskId:r.taskId,revision:r.revision,ordinal:r.ordinal,
        ...(r.turn!==undefined?{turn:r.turn}:{}),
        ...(r.eventSeq!==undefined?{eventSeq:r.eventSeq}:{}),
        ...(r.plainText===true?{plainText:true}:{}),
        ...(r.firstInput===true?{firstInput:true,firstRoute:r.firstRoute,firstQuestion:r.firstQuestion,firstDetail:r.firstDetail,boundTaskId:r.boundTaskId,boundRevision:r.boundRevision}:{}),
        ...(r.firstNotice===true?{firstNotice:true}:{}),
        ...(r.ordinaryReadable===true?{ordinaryReadable:true}:{}),
        ...(r.ordinaryDshCompletion===true?{ordinaryDshCompletion:true,...(r.navigationTitle?{navigationTitle:r.navigationTitle}:{})}:{}),
        ...(r.visualOutcome===true?{visualOutcome:true}:{}),
        ...(r.team===true?{team:true,teamSource:r.teamSource,...(r.childId?{childId:r.childId}:r.teamTaskId?
          {teamTaskId:r.teamTaskId,teamTaskRevision:r.teamTaskRevision}:{})}:{}),
        remainingMs:r.fixed?null:Math.max(0,r.left),
        progress:r.fixed?0:Math.max(0,Math.min(1,1-r.left/(r.duration||ttl))),
        rate:rates.get(r.key)||0,
        status:historical?r.status:'stale',title:historical||r.turn===undefined?r.title:'DSH 状态待核对',
        summary:r.firstInput===true?r.summary:r.kind==='root-work'&&['root-work-select_window','root-work-desktop_policy'].includes(r.status)&&!current?'旧选窗提示已结束':r.kind==='conversation'||r.kind==='root-work'||r.ordinaryDshCompletion===true?r.summary:historical?(current?(r.eventSeq!==undefined&&r.key!==currentKey?'先前阶段：'+r.summary:r.summary):'曾观察：'+r.summary):'该任务已不在本页当前状态中；需重新核对，旧授权不再作为依据。',
        fixed:r.fixed,current
      });
    }
    function view(now=performance.now(), options={}){
      advance(now);
      if(typeof options.hold==='boolean')held=options.hold;
      fill();
      const items=[...records.values()], rates=displayRates();
      // Current item first; historical cards are not available task details.
      // One task/revision observation in the list, not one fake task per
      // progress event. The original cards still have independent lifetimes
      // and keys, and may open the same exact current task's detail.
      const grouped=new Map();
      for(const r of items){
        const id=identityOf(r), key=taskOrdinals.has(id)?id:r.key;
        const prior=grouped.get(key);
        if(!prior||isCurrent(r)||!isCurrent(prior))grouped.set(key,r);
      }
      const rows=[...grouped.values()].sort((a,b)=>Number(isCurrent(b))-Number(isCurrent(a)));
      return Object.freeze({
        visible:Object.freeze(visible.map(k=>card(records.get(k),rates))),
        queued:items.filter(r=>active(r)&&!visible.includes(r.key)).length,
        next:manualAdmission?card(nextWaiting(),rates):null,
        blockedFixed:manualAdmission?card(blockedFixedCandidate(),rates):null,
        records:Object.freeze(rows.map(r=>card(r,rates)))
      });
    }
    function dismiss(key,now=performance.now()){
      advance(now);const r=records.get(key);
      const changed=active(r)===true;
      if(changed)r.closed=true;
      fill();return changed;
    }
    // Only the exact in-time successful acknowledgement of this page's own
    // dsh_stop request may call this. It is display evidence, not a new
    // permission, input receipt, or assertion that prior effects were undone.
    function confirmDshRevoked(key,owner,now=performance.now()){
      advance(now);
      const r=records.get(key);
      if(!r||r.kind!=='dsh'||!owner||r.taskId!==owner.taskId||r.revision!==owner.revision||
         r.status==='revoked')return false;
      if(groupOf(r)!==null){
        const group=groupOf(r), seq=(streamHeads.get(group)||r.eventSeq)+1;
        const event={...r,eventSeq:seq,status:'revoked',title:r.team&&r.teamSource!==voiceTeamSource?'本机已撤回团队委托':'DSH 委托已撤销',
          summary:'本机已撤销此委托；先前送达的请求或操作仍需核对。',fixed:true,closed:false,left:ttl};
        delete event.childId;delete event.teamTaskId;delete event.teamTaskRevision;
        event.key=keyOf(event);
        if(records.has(event.key))return false;
        records.set(event.key,event);revokedRevisions.add(identityOf(r));
        if(currentGroup===group)currentKey=currentGroup=null;
        fill();return true;
      }
      r.status='revoked';r.summary='本机已撤销此委托；先前送达的请求或操作仍需核对。';
      if(r.turn!==undefined)r.title='DSH 委托已撤销';
      r.fixed=true;r.closed=false;r.left=ttl;
      if(currentKey===key)currentKey=null;
      // Do not allow a stale later poll to resurrect this exact revision.
      fill();return true;
    }
    function select(key){return card(records.get(key),displayRates());}
    // Sequence high-water is intentionally retained across reset. The
    // bridge must keep its read sequence increasing, including reconnect.
    return Object.freeze({ingest,view,admit,admitBlockedFixed,dismiss,select,confirmDshRevoked,reset:clear});
  }
  // Persisted records describe real prior observations only. They never
  // enter projectFacts(), the live brief queue, or any action/Stop route.
  const historyStates=new Set(['observing','reply','failed','withdrawn']);
  const historyTextLabels={accepted:'本机接收',handoff:'本机私管交接',sdk_received:'官方SDK本机收件',
    model_step:'模型步骤开始',text_formed:'公开文字形成',reply:'曾收到完整文字回执',failed:'未取得完整文字回执'};
  const historyRootNames={received:'收件',working:'模型步骤',reviewing:'汇总',settled:'文字已汇总',
    unconfirmed:'未完整核实','withdrawn-locally':'本机撤回'};
  const historyChildNames={created:'已创建',working:'先前见工作中',settled:'子运行已返回',failed:'未正常结束'};
  const historyTaskNames={pending:'待办',in_progress:'先前见已领办',completed:'官方账本登记完成（非外部效果核验）',deleted:'已移除'};
  const keyOf=(scope,r)=>[scope,r.taskId,r.revision,r.turn].join(':');
  function historyFact(h){
    if(!h||h.schema!==1||!isId(h.scope,ID32)||typeof h.hasMore!=='boolean'||!Array.isArray(h.records)||h.records.length>20)return null;
    const cursor=Object.hasOwn(h,'cursor')?h.cursor:undefined;
    if(Object.hasOwn(h,'cursor')&&(!h.hasMore||!h.records.length||!isId(cursor,ID32)))return null;
    const records=[],seen=new Set(),ordinals=new Set();let last=Infinity;
    for(const r of h.records){
      if(!r||!isRevision(r.ordinal)||r.ordinal>=last||ordinals.has(r.ordinal)||!isId(r.taskId,ID32)||
        !isRevision(r.revision)||!isRevision(r.turn)||!['text','team'].includes(r.kind)||
        !['local_fixture','deepseek'].includes(r.receiver)||!historyStates.has(r.status)||
        !Number.isSafeInteger(r.observedAt)||r.observedAt<0||!Array.isArray(r.events)||r.events.length<1||r.events.length>6)return null;
      let rank=-1;
      for(const [i,stage] of r.events.entries()){
        const n=textRank(stage);
        if(n<0||n<=rank||i===0&&n!==0||rank>=5||r.kind==='team'&&['sdk_received','model_step','text_formed'].includes(stage))return null;
        rank=n;
      }
      const status=r.events.at(-1)==='reply'?'reply':r.events.at(-1)==='failed'?'failed':'observing';
      if(r.status==='withdrawn'?status!=='observing':status!==r.status)return null;
      const key=keyOf(h.scope,r);if(seen.has(key))return null;
      const voice=Object.hasOwn(r,'teamSource');
      if(voice&&(r.teamSource!==voiceTeamSource||r.kind!=='team'||r.receiver!=='local_fixture'))return null;
      let team=null;
      if(r.team!==null){
        if(r.kind!=='team')return null;
        // Schema adapter only, never a live Host snapshot or approval:
        // validate the actual last observed historical turn with the exact
        // existing Team schema, then expose only an explicitly historical copy.
        team=teamFact({dshTextOnly:true,dshTeamMode:true,dshTextReceiver:r.receiver,...(voice?{dshNaturalTeamFixture:true}:{}),
          taskId:null,receiptCurrent:false,dshTask:{taskId:r.taskId,revision:r.revision,paused:false},
          phase:status==='reply'?'done':status==='failed'?'error':'thinking',
          replySource:status==='reply'?'dsh_text_reply':status==='failed'?'dsh_text_failed':null,
          dshTextTurn:{taskId:r.taskId,revision:r.revision,turn:r.turn,status:status==='observing'?'waiting':status,
                       events:r.events.map((stage,i)=>({sequence:i+1,stage}))},dshTeamTurn:r.team});
        if(!team)return null;
        team={...team,observedOnly:true};
      }
      if(r.kind==='team'&&status==='reply'&&!team)return null;
      records.push({key,ordinal:r.ordinal,taskId:r.taskId,revision:r.revision,turn:r.turn,kind:r.kind,
        receiver:r.receiver,status:r.status,events:[...r.events],team,observedAt:r.observedAt,...(voice?{teamSource:voiceTeamSource}:{})});
      last=r.ordinal;seen.add(key);ordinals.add(r.ordinal);
    }
    return {scope:h.scope,records,hasMore:h.hasMore,...(cursor===undefined?{}:{cursor})};
  }
  const historicalTeam=r=>r.kind==='team'&&(r.teamSource!==voiceTeamSource||!!(r.team?.children.length||r.team?.teamTasks.length));
  function historyTitle(r){
    return (r.receiver==='local_fixture'?'本机虚构':'DSH')+(historicalTeam(r)?' 团队':' 文字')+
      '记录 '+r.ordinal+' / 修订 '+r.revision+' / 轮 '+r.turn;
  }
  function historyStatus(r){
    if(r.status==='observing')return '先前观察到进行中；当前结果未知，未自动恢复或重发。';
    if(r.status==='withdrawn')return '本机曾撤回；已送达内容仍需核对。';
    if(r.status==='failed')return '未取得完整结果；可能已发送，不要自动重试。';
    return historicalTeam(r)?'团队文字汇总曾返回；非外部效果核验。':'文字答复曾返回；非电脑操作回执。';
  }
  function historyDetail(r){
    const lines=[historyTitle(r),historyStatus(r),'先前真实本机记录；不会开启继任任务、恢复执行或发出授权。',
      '观察时间：'+new Date(r.observedAt*1000).toLocaleString(),'本机阶段：'+r.events.map(e=>historyTextLabels[e]).join(' → ')];
    if(r.team){
      lines.push((historicalTeam(r)?'官方 Team 最后所见：':'官方 DSH 最后所见：')+
        (!historicalTeam(r)&&r.team.rootState==='settled'?'文字答复已返回':historyRootNames[r.team.rootState]||'未核实'));
      for(const c of r.team.children)lines.push(childName(c.id)+'：'+historyChildNames[c.state]+
        '；任务：'+(c.taskIds.map(taskName).join('、')||'无已观察领办'));
      for(const t of r.team.teamTasks)lines.push(taskName(t.teamTaskId)+' / 修订 '+t.teamTaskRevision+'：'+historyTaskNames[t.status]+
        '；归属：'+(t.ownerId===null?'暂无领办':t.ownerId==='lead'?'主智能体':childName(t.ownerId))+
        '；依赖：'+(t.blockedBy.map(taskName).join('、')||'无已登记依赖'));
    }
    return lines.join('\n');
  }
  const api=Object.freeze({create,conversationFact,foregroundFirstAnswer,textFact,plainRealText,plainOfficialVoice,plainContentText,plainCompleted,plainRealReplyText,plainRealResultPreview,officialTaskNavigationFact,officialTaskNavigationList,rootReplyFact,rootWorkFact,plainPreparation,naturalTextFact,naturalResultPreview,safeNaturalNoticeText,teamFact,expectedTeamSource,expectedScopeRequestSource,scopeRequestFact,historyFact,historyTitle,historyStatus,historyDetail});
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.XukongTaskBriefing=api;
})(globalThis);