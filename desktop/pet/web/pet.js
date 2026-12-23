/* Projection and input only. This view never captures a screen, microphone or OS input. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const phases = {
    idle:['待命','叫我时，我就在这里。'], listening:['在听','正在接收语音。'],
    thinking:['思考中','正在理解这件事。'], awaiting_approval:['等你授权','请核对本次操作的目标与范围。'],
    acting:['执行中','已进入执行阶段。'], stopping:['停止中，等待回执','还没有收到停止回执。'],
    paused:['停止状态未确认','没有可核验的停止回执。'], done:['已完成','已收到执行结果。'],
    error:['未完成','没有确认成功。']
  };
  const aliases = {listen:'listening',think:'thinking',awaiting:'awaiting_approval',waiting:'awaiting_approval',running:'acting',stopped:'paused',complete:'done',failed:'error'};
  let phaseLabel=phases.idle[0];
  let phase='idle', detail=phases.idle[1], taskId=null, decisionSent=false, target=null, reminderKey=null, reminderRef=null, snoozeAttempt=null, voiceActive=false, voiceDraft=null;
  let localReplyId=null, localReplyDraining=false, hermesDraining=false;
  let dshTask=null, composerDsh=null, composerDshBound=false, composerVoice=null, composerDraftDsh=null, dshStopPress=null;
  // Dedicated local one-shot speech-root mode only. A taken draft ID
  // survives manual edits in this SAME composer, never another page or panel.
  let localVoiceGoal=null,localVoiceProof=null,localGuide='',localRehearsal=false,localDraftSeen=null;
  const localStages=Object.freeze({
    waiting_mic:'请点小球展开快捷按钮，再亲自点麦克风。短说「点击按钮」，不要一次念完整目标。',
    mic_starting:'正在打开本机麦克风，请等待。',listening:'请短说「点击按钮」，说完保持安静，不必再点麦克风。',
    closing_mic:'正在关麦，请等待本机核实释放。',recognizing:'已结束录音，正在本机识别文字。',
    voice_failed:'未能生成可确认的草稿。请查看麦克风状态和录音条件；本次不会自动重开或发送。',
    draft_ready:'听写草稿已就绪。请点「填入听写」，再核对文字。',
    draft_taken:'已领取草稿。可点「按本次固定目标修正草稿」，核对后亲自点发送（仅本机）。',
    goal_confirmed:'本机目标已建立，尚未发图。请打开详情核对看屏委托。',
    scope_review:'请核对专属测试窗和本次范围；未得到同意不会发送。',
    model_wait:'等待本次视觉回执；可以停止。',step_review:'请核对所示目标，仅允许本人确认的这一步。',
    final_review:'请核对新画面，只有你另行确认目标达成才算完成。',
    verification_unknown:'本次结果未核实。不要重复发送或操作。',verified:'本轮目标已经你另行核实。'});
  function drawLocalGuide(s) {
    const el=$('local-voice-guide');if(!el)return;
    const g=s.localVoiceGuide;
    localRehearsal=localVoiceGoal!==null&&g?.rehearsal===true;
    localGuide=localVoiceGoal!==null&&Object.hasOwn(localStages,g?.stage)&&
      Number.isSafeInteger(g.remainingSeconds)&&g.remainingSeconds>=0&&g.remainingSeconds<=180?
      (localRehearsal?'本机预演 · 无Key/模型/操作':'本次专属测试')+' · 剩余 '+g.remainingSeconds+' 秒。'+
      (localRehearsal&&g.stage==='goal_confirmed'?'本机目标已建立；预演结束，未授权视觉或输入。':localStages[g.stage]):
      '';
    if(localGuide&&g.stage==='voice_failed'){
      if(g.captureOpened===false)localGuide+=' 未确认打开录音。';
      else if(g.timedArmed===false){localGuide+=' 未取得采样时钟。';if(Number.isSafeInteger(g.sourceRate)&&g.sourceRate>=16000&&g.sourceRate<=96000)localGuide+=' 本次请求 '+g.sourceRate+' Hz。';}
      else if(g.timedArmed===true)localGuide+=' 已取得采样时钟，但没有完整可核对的草稿。';
      const why={device_open_failed:'未能打开本机录音。',driver_unavailable:'本机录音组件不可用。',
        timed_arm_rejected:'采样时钟核验拒绝。',timed_frame_rejected:'采样帧核验拒绝。',
        no_onset:'原起声窗口内未达到语音判定。',utterance_limit:'整句超过本次听写限制。',
        deadline:'原听写截止前未完成。',asr_empty:'识别没有有效文字。',asr_failed:'本机识别失败。',
        release_unknown:'无法确认麦克风释放。',draft_refused:'本机草稿交接被拒绝。'};
      if(Object.hasOwn(why,g.quality?.result))localGuide+=' '+why[g.quality.result];
      if(g.quality?.signal==='above_gate_without_pause')localGuide+=' 录音能量持续高于原判断，未积累足够尾部静音；原因未定。';
    }
    el.hidden=!localGuide;if(el.textContent!==localGuide)put('local-voice-guide',localGuide);
  }
  const dshWitness=value=>value&&typeof value.taskId==='string'&&/^[a-f0-9]{32}$/.test(value.taskId)&&
    Number.isSafeInteger(value.revision)&&value.revision>0?Object.freeze({taskId:value.taskId,revision:value.revision}):null;
  const sameDsh=(a,b)=>Boolean(a&&b&&a.taskId===b.taskId&&a.revision===b.revision);
  let acceptedDsh=null, readyDsh=null, nativeDshTextOnly=false, nativeDshFixture=false, nativeDshTeam=false;
  let nativeTextFact=null, nativeTextSummary=null, pendingTextBrief=null, nativeTextHigh=0;
  const sameTextTurn=(a,b)=>sameDsh(a,b)&&Number.isSafeInteger(a.turn)&&a.turn===b.turn;
  function localTextSummary(text){
    // A current-window label, never task history, a model-generated title,
    // a new network request or storage. Conceal recognizably sensitive text
    // rather than putting possible credentials/links into a floating notice.
    const goal=text.replace(/^DSH\s+(?:新任务\s+|改口\s+)?/iu,'').trim();
    if(!goal||/[\x00-\x1f\x7f]|(?:密码|口令|密钥|令牌|验证码|私钥|凭据|password|secret|bearer|api[ _-]?key|token|https?:|@|\b(?:sk|pk|ghp|gho|xox[baprs])-|[A-Za-z0-9_-]{16,}|\d{8,})/iu.test(goal))
      return '';
    const chars=Array.from(goal.replace(/\s+/gu,' '));
    return chars.slice(0,20).join('')+(chars.length>20?'…':'');
  }
  function revealTextBrief(){
    const pending=pendingTextBrief;
    if(!pending)return;
    if(performance.now()>=pending.expires||composerRevision!==pending.revision||
       composerLife!==pending.life||document.hidden||composing||textAttempt||$('message').value||
       $('panel').hidden||petView!=='keyboard'||!nativeDshTextOnly||
       nativeTextHigh>pending.owner.turn){
      pendingTextBrief=null;return;
    }
    if(!sameTextTurn(pending.owner,nativeTextFact))return;
    pendingTextBrief=null;
    nativeTextSummary={...pending.owner,summary:pending.summary};
    listSignature='';
    // Only this unchanged, acknowledged short-input view closes. Do not
    // focus the orb, open a panel, or turn text into permission/operation.
    shortcuts=false;panel(false,false);
  }
  const receivedText='本机助手已确认接收。执行结果以状态回执为准。';
  const readyText='本机已收到；请打开详情，核对看屏委托。尚未授权或执行。';
  const textOnlyNotice='DSH 前缀才发送文字和当前 DSH 对话给 DeepSeek，可能计费及留存。不看屏、不录音、不操作电脑。';
  const fixtureNotice='本机虚构 DSH 回环，只发测试文字；未接真实模型或计费、不执行电脑操作。';
  const textOnlyReceipt='本机已收到 DSH 文字；仅等待文字建议，不会操作电脑。';
  const fixtureReceipt='本机已收到测试文字；等待本机回环答复，不是真实模型。';
  const teamNotice='DSH 官方 Team 本机虚构演练；仅测试内部任务与子会话，不连真实模型、不开屏麦或系统输入。';
  const teamReceipt='本机已收到团队测试委托；等待实际官方 DSH 本机事件，不是真实模型或系统操作。';
  const teamCloudNotice='团队仅文字：本机已明确确认同一目标与 DeepSeek 费用；仅一次发送，最多20模型流/每次512输出 token，非金额上限。无设备权限。';
  const teamCloudReceipt='本机已收到本轮授权团队文字委托；等待实际 SDK 状态，不表示远端收件。';
  function textOnlyMode(enabled,receiver,teamMode){
    const fixture=enabled&&receiver==='local_fixture',team=enabled&&['local_fixture','deepseek'].includes(receiver)&&teamMode===true;
    if(enabled===nativeDshTextOnly&&fixture===nativeDshFixture&&team===nativeDshTeam)return;
    nativeDshTextOnly=enabled;nativeDshFixture=fixture;nativeDshTeam=team;
    const note=team?(fixture?teamNotice:teamCloudNotice):fixture?fixtureNotice:textOnlyNotice;
    $('message').setAttribute('placeholder',enabled?(team?(fixture?'DSH 本机团队虚构演练':'DSH 本轮已授权团队目标'):fixture?'DSH 本机虚构测试文字':'DSH 文字（发送至 DeepSeek）'):'想让我帮你做什么？');
    $('message').setAttribute('title',enabled?note:'');
    const field=$('composer-status');
    if(enabled&&(!field.textContent||[textOnlyNotice,fixtureNotice,teamNotice,teamCloudNotice].includes(field.textContent)))put('composer-status',note);
    else if(!enabled&&[textOnlyNotice,fixtureNotice,teamNotice,teamCloudNotice].includes(field.textContent))put('composer-status','');
  }
  function showAcceptedDsh(){
    const field=$('composer-status');
    if(!field||!acceptedDsh)return;
    if(nativeDshTextOnly&&sameDsh(acceptedDsh,dshTask)&&[receivedText,readyText].includes(field.textContent))
      field.textContent=nativeDshTeam?(nativeDshFixture?teamReceipt:teamCloudReceipt):nativeDshFixture?fixtureReceipt:textOnlyReceipt;
    else if(!nativeDshTextOnly&&sameDsh(acceptedDsh,readyDsh)&&field.textContent===receivedText)field.textContent=readyText;
    else if(!sameDsh(acceptedDsh,readyDsh)&&field.textContent===readyText)field.textContent=receivedText;
  }
  let draftTransfer=null, retiredDraftId=null, draftOfferRevision=0, draftPress=null;
  // A Stop press retires approval for that review in this page, not in Host.
  let approvalStopId=null;
  let reviewView={}, reviewPointer=null, reviewKey=null;
  let textAttempt=null, composerRevision=0, composing=false, imeEnter=false, approvalFocus=null;
  let reviewContext={}, reviewHint=false;
  const rejectedText='本次文字未接收，已保留输入。';
  const mockTo='本机模拟服务', mockID=/^[a-f0-9]{24}$/;
  const reviewID=/^[a-f0-9]{24}$/;
  const mockDeclined='已取消，文字未交给模拟服务。';
  const mockCancelled='已取消等待，迟到答复将被丢弃；服务可能已收到文字。';
  let mock={enabled:false,busy:false,proposal:null,active:null,reply:false,terminal:null};
  let mockAttempt=null, mockRevision='';
  function put(id,value) {if ($(id).textContent!==value) $(id).textContent=value}
  function short(s, n) {return typeof s==='string' ? s.slice(0,n) : ''}
  let noticeOwner=null;
  // The real document exposes the split controls. Older embedders without
  // those controls keep their read-only/presentation contract.
  const split=!!document.querySelector?.('#pet-shortcuts');
  let petView='detail', shortcuts=false, stopVisible=false;
  let appearanceReturn='detail';
  const briefModel=split?window.XukongTaskBriefing?.create({ttl:8000,manualAdmission:true}):null;
  let listSignature='', queuedBriefs=0, shownTask=null, observationSequence=0;
  const briefNodes=new Map();
  let briefFrame=null;
  let detailCardKey=null, detailEvidence=null, teamDetailSignature='';
  let persistedHistory=null,historySelected=null;
  const teamRootNames={'awaiting-receipt':'待本机收件','received':'已收本机请求','working':'主智能体工作中',
    reviewing:'主智能体汇总中','settled':'本机演练已汇总','unconfirmed':'整树结果未核实','withdrawn-locally':'本机已撤回'};
  const childStates={created:'官方子会话已创建；尚不证明工作',working:'模型步骤进行中',
    settled:'子运行已返回，非电脑操作回执',failed:'子运行未正常结束'};
  const teamTaskStates={pending:'待办',in_progress:'已领办 · 进行中',completed:'官方账本登记完成（非外部效果核验）',deleted:'已移除'};
  const teamAgent=id=>id===null?'暂无领办':id==='lead'?'主智能体':'子智能体 '+id.slice(6);
  const teamTask=id=>'子任务 '+id.slice(5);
  function paintTeamDetail(team,card){
    const panel=$('team-detail');
    if(!panel)return;
    const signature=team?JSON.stringify([team,card?.childId||null,card?.teamTaskId||null,card?.teamTaskRevision||null]):'';
    if(!team){
      panel.hidden=true;
      if(teamDetailSignature){$('team-child-list').replaceChildren();$('team-task-list').replaceChildren();
        put('team-root-state','');put('team-event-scope','');$('team-event-scope').hidden=true;}
      teamDetailSignature='';return;
    }
    panel.hidden=false;if(teamDetailSignature===signature)return;teamDetailSignature=signature;
    put('team-root-state',(team.source==='dsh_local_fixture'?'仅本机虚构收件器 · ':'本轮 DeepSeek 文字 · ')+
      (team.source==='deepseek_team'&&team.rootState==='settled'?'团队文字已汇总':teamRootNames[team.rootState])+
      (team.observedOnly?'；下列是先前观察，不能证明仍工作或已停止。':'；官方任务/子会话状态不是电脑操作回执。'));
    let focused='';
    if(card?.childId&&team.children.some(c=>c.id===card.childId))focused='本条简报：'+teamAgent(card.childId);
    if(card?.teamTaskId){
      const row=team.teamTasks.find(t=>t.teamTaskId===card.teamTaskId);
      if(row)focused='本条简报：'+teamTask(row.teamTaskId)+' / 所见修订 '+card.teamTaskRevision+
        '；当前账本修订 '+row.teamTaskRevision+'。';
    }
    $('team-event-scope').hidden=!focused;put('team-event-scope',focused);
    const row=text=>{const el=document.createElement('p');el.textContent=text;return el;};
    const childRows=team.children.map(c=>row(teamAgent(c.id)+' · '+childStates[c.state]+
      (c.taskIds.length?'；当前任务：'+c.taskIds.map(teamTask).join('、'):'；当前未见领办任务')));
    $('team-child-list').replaceChildren(...(childRows.length?childRows:[row('尚未观察到实际子会话')]));
    const taskRows=team.teamTasks.map(t=>row(teamTask(t.teamTaskId)+' / 修订 '+t.teamTaskRevision+' · '+teamTaskStates[t.status]+
      '；归属：'+teamAgent(t.ownerId)+'；依赖：'+(t.blockedBy.length?t.blockedBy.map(teamTask).join('、'):'无已登记依赖')+
      (t.status==='pending'?(t.ready?'；依赖已满足':'；依赖未满足'):'')));
    $('team-task-list').replaceChildren(...(taskRows.length?taskRows:[row('尚未观察到真实 Team 账本任务')]));
  }
  function paintBoundDetail(){
    if(!split)return;
    const card=detailCardKey&&briefModel?.select(detailCardKey), proof=detailEvidence;
    let owner='current', text='';
    if(detailCardKey){
      owner='stale';
      text=card?briefTitle(card)+'：'+card.summary+'。当前没有可核对的完整任务记录。':
        '本机记录当前不可核对，不会显示另一项任务的正文。';
      if(card?.current&&proof){
        if(card.kind==='dsh'&&sameDsh(card,proof.dsh)){
          owner=proof.dshText&&(!nativeDshTextOnly||sameTextTurn(card,proof.textTurn))&&
            (!card.team||card.eventSeq<=2||proof.team||card.status==='team-host-failed')?'current':'dsh-summary';
          if(owner==='dsh-summary')text=briefTitle(card)+'：'+card.summary+'。下方只显示本次委托核对；对应完整对话当前不可核对。';
        }else if(card.kind==='local'&&card.taskId===proof.local)owner='current';
      }
    }
    const leftReview=$('panel').dataset.detailOwner!=='stale'&&owner==='stale'&&!$('panel').hidden;
    $('panel').dataset.detailOwner=owner;
    if(leftReview)window.XukongTaskReview?.leaveDshPreview?.();
    $('task-bound-summary').hidden=owner==='current';
    put('task-bound-summary',owner==='current'?'':text);
    paintTeamDetail(owner==='current'&&proof?.team&&(!card||card.team&&sameTextTurn(card,proof.team))?proof.team:null,card);
  }
  function observeDetailEvidence(s){
    if(!split)return;
    const dsh=dshWitness(s.dshTask);
    const textTurn=window.XukongTaskBriefing?.textFact(s);
    const dshText=s.dshTextOnly===true?!!textTurn:
      !!dsh&&s.replySource==='dsh_text_reply'&&s.phase==='done'&&s.receiptCurrent===false;
    const local=typeof s.taskId==='string'?s.taskId:
      s.receiptCurrent===true&&typeof s.receipt?.taskId==='string'?s.receipt.taskId:null;
    const team=window.XukongTaskBriefing?.teamFact(s);
    detailEvidence={dsh,dshText,local,textTurn,team};
    paintBoundDetail();
  }
  function syncShortcuts(){
    if(!split)return;
    $('pet-keyboard').hidden=!shortcuts;
    $('pet-keyboard').setAttribute('aria-expanded',String(petView==='keyboard'&&!$('panel').hidden));
    $('voice').hidden=!shortcuts&&!voiceActive&&!dockVoice;
    $('pet-tasks').hidden=!shortcuts&&!queuedBriefs&&!stopVisible;
    $('stop').hidden=!stopVisible;
    put('pet-task-count',queuedBriefs?('任务 '+queuedBriefs):'任务');
    if($('summon').setAttribute)$('summon').setAttribute('aria-expanded',String(shortcuts||!$('panel').hidden));
    $('voice-card').hidden=(!$('panel').hidden&&(petView==='detail'||Boolean(localGuide)))||(!$('voice-card-text').textContent);
  }
  function paintVoiceCard(){
    if(!split)return;
    const voiceText=$('voice-status').hidden?'':$('voice-status').textContent;
    put('voice-card-text',[localGuide,voiceText||$('notice').textContent].filter(Boolean).join(' '));
    syncShortcuts();
  }
  function showMode(mode,focus=true){
    if(!split){panel(true,focus);return;}
    if(mode==='settings'&&['awaiting_approval','stopping'].includes(phase)){mode='detail';}
    detailCardKey=null;paintBoundDetail();
    const old=petView;
    if(old!==mode){
      if(old==='keyboard')localVoiceProof=null;
      invalidateDraftTransfer();invalidateReviewHint();invalidateReviewPress();invalidateMonitorPress();
      if(old==='detail'&&mode!=='settings'&&!$('panel').hidden)window.XukongTaskReview?.leaveDshPreview?.();
    }
    if(mode!=='settings'&&!$('appearance-settings').hidden)setAppearanceOpen(false,false);
    petView=mode;$('panel').dataset.petView=mode;
    $('task-list-view').hidden=mode!=='tasks';
    if(mode==='tasks'){
      historySelected=null;
      $('task-history-detail').hidden=true;
      $('task-history-detail').textContent='';
    }
    if(mode==='settings'){
      appearanceReturn=old==='settings'?'detail':old;
      setAppearanceOpen(true,focus);
    }
    shortcuts=true;
    panel(true,false);
    paintBriefs();
    if(focus&&mode==='keyboard')$('message').focus();
    else if(focus&&mode==='detail')focusReadout();
    else if(focus&&mode==='tasks')$('task-list-title').focus?.({preventScroll:true});
    else if(focus&&mode==='settings')$('appearance-title').focus({preventScroll:true});
    if(mode!=='keyboard')$('panel-scroll').scrollTop=0;
  }
  const briefTitle=c=>c.title+(c.current&&sameTextTurn(c,nativeTextSummary)&&nativeTextSummary.summary?
    ' · '+nativeTextSummary.summary:'')+' · 本窗 '+c.ordinal+(c.revision===null?'':' / 修订 '+c.revision);
  const sameHistoryRecord=(a,b)=>a?.kind==='dsh'&&a.taskId===b.taskId&&a.revision===b.revision&&a.turn===b.turn;
  function paintHistoryDetail(){
    if(!historySelected)return;
    const row=persistedHistory?.records.find(r=>r.key===historySelected);
    if(!row){historySelected=null;$('task-history-detail').hidden=true;put('task-history-detail','');return;}
    $('task-history-detail').hidden=false;
    put('task-history-detail',window.XukongTaskBriefing.historyDetail(row));
  }
  function inspectHistory(key){
    if(!persistedHistory?.records.some(r=>r.key===key))return;
    showMode('tasks');historySelected=key;paintHistoryDetail();
  }
  function inspectCard(key){
    const card=briefModel?.select(key);
    if(!card)return;
    if(card.current){showMode('detail',false);detailCardKey=card.key;paintBoundDetail();focusReadout();return;}
    const persisted=persistedHistory?.records.find(r=>sameHistoryRecord(card,r));
    if(persisted){inspectHistory(persisted.key);return;}
    showMode('tasks');
    $('task-history-detail').hidden=false;
    put('task-history-detail',briefTitle(card)+'：'+card.summary+'。这是本窗口先前观察到的状态；当前没有可核对的完整记录，不会打开继任任务。');
  }
  // Physical layout in the same vertical column. Fixed observations park
  // in a lower region; transient cards start at the nearest clear origin
  // above that region and follow one continuous route. No independent
  // temporary slots. Metrics match the responsive original shell CSS.
  const briefMetrics=()=>innerHeight<=350?
    {h:33,gap:6,step:39,distance:117,max:195}:
    {h:50,gap:8,step:58,distance:174,max:290};
  const reducedBriefMotion=()=>document.body.dataset.appearanceReduce==='true'||
    matchMedia('(prefers-reduced-motion: reduce)').matches;
  function paintBriefs(frameOnly=false){
    if(!briefModel)return;
    const parent=$('task-briefs'),now=performance.now();
    const hold=document.hidden||!$('panel').hidden||parent.matches(':hover, :focus-within');
    const m=briefMetrics(),reduced=reducedBriefMotion();
    let v=briefModel.view(now,{hold}),structural=false;
    const planned=new Map();
    function reconcile(cards){
      const live=new Set(cards.map(c=>c.key));
      for(const [key,row] of briefNodes){
        if(!live.has(key)){parent.removeChild(row.item);briefNodes.delete(key);structural=true;}
      }
      for(const c of cards){
        let row=briefNodes.get(c.key);
        if(!row){
          // A row only becomes visible after a real local geometry admission.
          // The state module does not age items still waiting at the origin.
          const birth=planned.get(c.key);
          if(birth===undefined)continue;
          const key=c.key,item=document.createElement('article');
          item.className='pet-brief';item.dataset.briefKey=key;item.dataset.fixed=String(c.fixed);
          const main=document.createElement('button');main.type='button';main.className='pet-brief-main';
          const title=document.createElement('strong');title.className='pet-brief-title';
          const summary=document.createElement('span');summary.className='pet-brief-summary';
          main.append(title,summary);
          main.onclick=e=>{if(e.isTrusted)inspectCard(key)};
          const close=document.createElement('button');close.type='button';close.className='pet-brief-x';
          close.textContent='×';close.setAttribute('aria-label','关闭简报，不取消任务');
          close.onclick=e=>{if(e.isTrusted){briefModel.dismiss(key,performance.now());paintBriefs()}};
          item.append(main,close);parent.append(item);
          row={item,title,summary,rise:birth,origin:birth,progress:c.progress,fixed:c.fixed};
          briefNodes.set(key,row);structural=true;
        }
        if(row.fixed!==c.fixed){
          // The same node is now a real fixed observation. Preserve its
          // actual position and restore legibility; it becomes an obstacle
          // rather than jumping back through another card to the origin.
          if(c.fixed)row.item.dataset.settling='true';
          row.fixed=c.fixed;row.item.dataset.fixed=String(c.fixed);
          row.progress=c.progress;structural=true;
        }
        const label=briefTitle(c);
        if(row.title.textContent!==label){row.title.textContent=label;structural=true;}
        if(row.summary.textContent!==c.summary){row.summary.textContent=c.summary;structural=true;}
      }
      // Front to back on the single track. A faster front can only increase
      // separation. If a real temporary-to-fixed result becomes stationary,
      // the following cards never pass through it. No catch-up jump after
      // reduced motion/hold; integrate only the newly elapsed progress.
      const ordered=cards.map(c=>({c,row:briefNodes.get(c.key)})).filter(x=>x.row)
        .sort((a,b)=>b.row.rise-a.row.rise);
      let front=Infinity;
      for(const {c,row} of ordered){
        const delta=c.fixed||reduced?0:Math.max(0,c.progress-row.progress);
        if(!c.fixed){
          const ceiling=Math.min(m.max,row.origin+m.distance,front-m.step);
          row.rise=Math.max(row.rise,Math.min(row.rise+delta*m.distance,ceiling));
        }
        row.progress=c.progress;front=row.rise;
        const move=(-row.rise).toFixed(2)+'px',alpha=(c.fixed?1:1-.96*c.progress).toFixed(3);
        if(row.item.style.getPropertyValue('--brief-y')!==move)row.item.style.setProperty('--brief-y',move);
        if(row.item.style.getPropertyValue('--brief-opacity')!==alpha)row.item.style.setProperty('--brief-opacity',alpha);
      }
    }
    function birthPosition(card){
      const rows=[...briefNodes.values()];
      const disjoint=y=>rows.every(r=>Math.abs(r.rise-y)>=m.step-.00001);
      if(card.fixed){
        // Fill the genuine lower vacant parking position, never a hole in
        // the moving stream. A fixed card cannot cut in front of a flyer.
        const lowestFlow=Math.min(Infinity,...rows.filter(r=>!r.fixed).map(r=>r.rise));
        for(const y of [0,m.step,2*m.step]){
          if(y+m.step<=lowestFlow+.00001&&disjoint(y))return y;
        }
        return null;
      }
      // When only transients exist, all are born at exactly zero; a parked
      // fixed region reserves the lower space and changes only NEW births.
      const origin=Math.max(0,...rows.filter(r=>r.fixed).map(r=>r.rise+m.step));
      if(!reduced&&origin+m.distance>m.max+.00001)return null;
      if(reduced){
        // Accessibility mode is intentionally stationary ordered positions
        // rather than moving cards stacked at one common point.
        for(const y of [origin,origin+m.step,origin+2*m.step]){
          if(y<=m.max&&disjoint(y))return y;
        }
        return null;
      }
      const tail=Math.min(Infinity,...rows.filter(r=>!r.fixed).map(r=>r.rise));
      return tail>=origin+m.step-.00001&&disjoint(origin)?origin:null;
    }
    reconcile(v.visible);
    // No fourth node, including departure. The model verifies the exact next
    // ticket again. A later card is not held for a whole preceding lifetime:
    // as soon as the actual moving geometry clears the birthplace it enters.
    while(!hold&&v.next&&v.visible.length<3){
      const birth=birthPosition(v.next);
      if(birth===null)break;
      const key=v.next.key;
      planned.set(key,birth);
      if(!briefModel.admit(key,now)){planned.delete(key);break;}
      v=briefModel.view(now,{hold});reconcile(v.visible);
    }
    const hidden=!$('panel').hidden||v.visible.length===0;
    structural=structural||queuedBriefs!==v.queued||parent.hidden!==hidden;
    queuedBriefs=v.queued;
    if(parent.hidden!==hidden)parent.hidden=hidden;
    const stableCards=cards=>cards.map(({remainingMs,progress,rate,...c})=>c);
    const historyRows=(persistedHistory?.records||[]).filter(r=>!v.records.some(c=>c.current&&sameHistoryRecord(c,r)));
    const currentRows=v.records.filter(c=>!historyRows.some(r=>sameHistoryRecord(c,r))&&
      (!persistedHistory||c.kind!=='dsh'||c.current));
    const listSig=JSON.stringify([stableCards(currentRows),historyRows,persistedHistory?.scope]);
    if(listSig!==listSignature){
      listSignature=listSig;structural=true;
      const rows=currentRows.map(c=>{
        const row=document.createElement('button');row.type='button';
        row.textContent=(c.team?'DSH 本机团队委托 · ':'')+briefTitle(c)+' · '+c.summary+(c.current?'（当前）':'（本窗先前状态）');
        row.onclick=e=>{if(e.isTrusted)inspectCard(c.key)};return row;
      });
      for(const r of historyRows){
        const row=document.createElement('button');row.type='button';
        row.textContent=window.XukongTaskBriefing.historyTitle(r)+' · '+window.XukongTaskBriefing.historyStatus(r)+'（本机历史）';
        row.onclick=e=>{if(e.isTrusted)inspectHistory(r.key)};rows.push(row);
      }
      $('observed-task-list').replaceChildren(...rows);
    }
    if(!frameOnly||structural){
      put('task-list-hint',persistedHistory?
        '本机历史 '+historyRows.length+' 项；本窗 '+currentRows.length+' 项，'+queuedBriefs+' 条待显示。'+
          (persistedHistory.hasMore?'尚有更早本机记录未显示。':'')+'历史不会自动续办。':
        v.records.length?'本窗已观察 '+v.records.length+' 项，'+queuedBriefs+' 条待显示；本机历史暂不可核对。':
        '当前还没有可核对的任务；本机历史暂不可核对。');
      paintHistoryDetail();
      $('task-list-current').hidden=!shownTask;
      paintBoundDetail();syncShortcuts();
    }
    const animate=!hidden&&!document.hidden&&v.visible.some(c=>!c.fixed);
    if(animate&&briefFrame===null)
      briefFrame=requestAnimationFrame(()=>{briefFrame=null;paintBriefs(true)});
    else if(!animate&&briefFrame!==null){cancelAnimationFrame(briefFrame);briefFrame=null;}
  }
  function hostObservation(snapshot){
    if(!briefModel)return;
    const nextHistory=window.XukongTaskBriefing.historyFact(snapshot.dshTaskHistory);
    if(historySelected&&persistedHistory?.scope!==nextHistory?.scope){historySelected=null;$('task-history-detail').hidden=true;put('task-history-detail','');}
    persistedHistory=nextHistory;
    shownTask=Boolean(snapshot.dshTask||snapshot.taskId||
      (snapshot.receiptCurrent===true&&snapshot.receipt?.taskId));
    const fact=window.XukongTaskBriefing.textFact(snapshot);
    nativeTextFact=fact&&fact.turn>=nativeTextHigh?fact:null;
    if(nativeTextFact)nativeTextHigh=nativeTextFact.turn;
    // A real Host read racing publication may intentionally return an
    // empty refresh fact for this exact identity. Keep the private label
    // out of view, but let the *same turn* restore it on the next good read.
    const refreshingSame=snapshot.replyRefreshPending===true&&
      sameDsh(nativeTextSummary,dshWitness(snapshot.dshTask));
    if(nativeTextSummary&&!sameTextTurn(nativeTextSummary,nativeTextFact)&&!refreshingSame){
      nativeTextSummary=null;listSignature='';
    }
    briefModel.ingest(snapshot,{scope:'this-window',sequence:++observationSequence},performance.now());
    revealTextBrief();
    paintBriefs();
  }
  function forgetObservation(){
    localVoiceProof=localVoiceGoal=null;localGuide='';localDraftSeen=null;localRehearsal=false;
    if($('local-voice-guide')){$('local-voice-guide').hidden=true;put('local-voice-guide','');}
    if(briefModel)briefModel.reset();
    shownTask=false;
    detailEvidence=null;
    nativeTextFact=nativeTextSummary=pendingTextBrief=null;
    persistedHistory=historySelected=null;
    if(split){$('task-history-detail').hidden=true;put('task-history-detail','');paintBriefs();}
  }
  if(split){
    $('pet-keyboard').onclick=e=>{if(e.isTrusted){
      if(petView==='keyboard'&&!$('panel').hidden)panel(false,true);
      else showMode('keyboard');
    }};
    $('pet-tasks').onclick=e=>{if(e.isTrusted){
      if(petView==='tasks'&&!$('panel').hidden)panel(false,true);
      else showMode('tasks');
    }};
    $('keyboard-close').onclick=e=>{if(e.isTrusted)panel(false,true)};
    function showCurrent(){
      const row=briefModel?.view(performance.now()).records.find(c=>c.current);
      if(row)inspectCard(row.key);else showMode('detail');
    }
    $('keyboard-detail').onclick=e=>{if(e.isTrusted)showCurrent()};
    $('task-list-current').onclick=e=>{if(e.isTrusted&&shownTask)showCurrent()};
    if(briefModel){
      document.addEventListener('visibilitychange',()=>paintBriefs());
      // These update hold at the actual boundary, even while a frame is
      // suspended. A held card is never restarted/replaced.
      for(const event of ['pointerenter','pointerleave','focusin','focusout'])
        $('task-briefs').addEventListener(event,()=>paintBriefs());
    }
  }
  function notice(s, owner=null) {noticeOwner=owner;put('notice',s);if(split)paintVoiceCard()}
  function readOnlyQuery(s,p,id) {
    if (id!==null||s.receiptCurrent!==false||!short(s.detail,4000).trim()) return null;
    if (s.replySource==='visual_progress'&&(p==='done'||p==='error'))
      return {label:'看屏任务进度（本机只读）',chip:'看屏进度'};
    if (s.replySource==='local_result_query'&&(p==='done'||p==='error'))
      return {label:'上次结果查询（只读）',chip:'上次结果'};
    if (s.replySource==='monitor_status'&&(p==='done'||p==='error'))
      return {label:'监看调度（只读）',chip:'监看状态'};
    if (s.replySource==='calculator_queue'&&p==='done')
      return {label:'计算队列（只读）',chip:'计算队列'};
    if (s.replySource==='observation_summary'&&p==='done')
      return {label:'观察简报（只读）',chip:'观察简报'};
    return null;
  }
  let showScopeBrief=false,renderingDshSnapshot=false;
  function refreshScopeBrief(){
    // Do not replace other receipts, prompts, history lookups or model text.
    // The private brief is additive UI, never a new Host receipt or authority.
    if(renderingDshSnapshot)return;
    const brief=showScopeBrief&&window.XukongTaskReview?.scopeBrief?.(dshTask);
    put('detail',brief?detail+'\n看屏简报：'+brief:detail);
  }
  function stopProjection(s,p,id) {
    if(p==='stopping')return {label:'停止中，等待回执',chip:'停止中'};
    const r=s.receipt;
    const valid=s.receiptCurrent===true&&r&&typeof r.taskId==='string'&&Boolean(r.taskId)&&(id===null||id===r.taskId);
    if(p==='paused'){
      if(valid&&r.status==='not-started')return {label:'已取消，未开始',chip:'已取消',fallback:'任务未执行。'};
      if(valid&&r.status==='stopped'&&r.stopConfirmed===true)
        return {label:'已停止',chip:'已停止',fallback:'已收到执行器的停止回执。'};
      return {label:'停止状态未确认',chip:'未确认停止',fallback:'没有可核验的停止回执。',ignoreDetail:true};
    }
    if(valid&&r.stopRequested===true){
      if(p==='done'&&r.status==='verified')return {label:'已完成，停止未赶上',chip:'已完成，未停',fallback:'任务已完成，未被停止。'};
      if(p==='error')return {label:'未能确认停止',chip:'未确认停止'};
    }
    return null;
  }
  function mockProjection(s,p,id) {
    const enabled=s.externalAvailable===true;
    const approval=s.externalApproval, active=s.externalActive;
    const requestOk=r=>r&&typeof r.requestId==='string'&&mockID.test(r.requestId);
    const proposal=enabled&&p==='awaiting_approval'&&id===null&&!active&&requestOk(approval)&&
       approval.destination===mockTo&&typeof approval.text==='string'&&approval.text.trim()&&
       Array.from(approval.text).length<=1000?approval:null;
    const pending=enabled&&p==='thinking'&&id===null&&!approval&&requestOk(active)?active:null;
    const busy=enabled&&s.externalBusy===true;
    const reply=enabled&&p==='done'&&id===null&&!approval&&!active&&s.replySource==='mock_external';
    const terminal=enabled&&p==='paused'&&id===null&&!s.receipt&&!approval&&!active?
      s.detail===mockDeclined?'已取消，未发送':s.detail===mockCancelled?'已取消模拟等待':null:null;
    const revision=JSON.stringify([enabled,busy,proposal?.requestId,pending?.requestId,p,id]);
    if(revision!==mockRevision){mockRevision=revision;mockAttempt=null}
    return {enabled,busy,proposal,active:pending,reply,terminal};
  }
  function mockElements() {
    const {enabled,busy,proposal,active,reply}=mock;
    $('external-tools').hidden=!enabled;
    $('message').readOnly=Boolean(proposal||active);
    $('send').disabled=Boolean(proposal||active||textAttempt||mockAttempt?.kind==='external_request');
    $('external-approval').hidden=!proposal;
    $('external-active').hidden=!active;
    $('external-busy').hidden=!busy;
    $('reply-source').hidden=!reply;
    $('external-preview').hidden=Boolean(proposal||active);
    $('external-preview').disabled=!enabled||busy||Boolean(mockAttempt)||Boolean(textAttempt)||
       ['awaiting_approval','acting','stopping','thinking'].includes(phase);
    $('external-confirm').disabled=$('external-decline').disabled=!proposal||Boolean(mockAttempt);
    $('external-cancel').hidden=!active;
    $('external-cancel').disabled=!active||Boolean(mockAttempt);
    put('external-payload',proposal?proposal.text:'');
  }
  let composerLife=0;
  function invalidateDraftTransfer() {
    composerLife++;
    if(draftTransfer)draftTransfer.valid=false;
    if(draftPress)draftPress.used=true;
  }
  function updateDraft(next) {
    if(voiceDraft?.id!==next?.id||voiceDraft?.text!==next?.text)++draftOfferRevision;
    voiceDraft=next;
  }
  function drawDraft() {
    const fix=$('local-voice-fix-goal');
    if(fix)fix.hidden=!(localVoiceGoal&&localVoiceProof&&localVoiceProof.goal===localVoiceGoal&&
                         performance.now()<localVoiceProof.until&&!$('panel').hidden&&petView==='keyboard');
    $('voice-draft').hidden=!voiceDraft;
    put('voice-draft-text',voiceDraft?'听写：'+short(voiceDraft.text,2000):'');
    $('use-voice-draft').disabled=!voiceDraft||Boolean(draftTransfer)||Boolean(textAttempt);
  }
  let taskChip='虚空叩问', dockVoice=null, dockMuteRevision=null;
  function drawDockVoice() {
    const show=$('panel').hidden, info=show&&['idle','done','listening'].includes(phase)&&dockVoice;
    const pending=info&&dockMuteRevision!==null&&info.revision<=dockMuteRevision;
    put('small-label',pending?'关麦待确认':(info?.chip||taskChip));
    const step=pending?'关麦待确认':info?.chip;
    const shortcut=info?.canMute&&!pending?'，聚焦浮球时可按 Esc 关麦':'';
    const help=step?(step+'，打开快捷控制'+shortcut):phaseLabel+'，'+(split?'展开或收起快捷控制':(show?'打开':'收起')+'对话');
    $('summon').setAttribute('aria-label','虚空叩问：'+help);
  }
  function dockVoiceProjection(s) {
    const v=s.voice, revision=v?.captureRevision;
    if(v?.available!==true||!Number.isSafeInteger(revision)||revision<=0)return null;
    if(dockMuteRevision!==null&&revision>dockMuteRevision)dockMuteRevision=null;
    if(s.localVoiceRoot===true){
      if(v.stage==='dictation_starting'&&v.active===true)return {chip:'开麦中',revision,canMute:true};
      if(v.stage==='dictation'&&v.active===true)return {chip:'请说一句',revision,canMute:true};
      if(v.stage==='dictation_finishing')return {chip:'关麦中',revision};
      if(v.stage==='dictation_decoding')return {chip:'本机识别中',revision,canMute:true};
      if(v.stage==='dictation_release_unknown')return {chip:'关麦待核实',revision};
      if(s.voiceDraft?.id)return {chip:'听写待核对',revision};
    }
    if(v.active===false&&v.stage==='releasing')return {chip:'关麦中',revision};
    if(v.active===true&&v.stage==='release_unknown')return {chip:'关麦待核实',revision};
    if(v.active!==true)return null;
    const chip=v.stage==='instruction'?(v.prompt==='speak'?'请说指令':v.prompt==='possible'?'可能已唤醒':null):
      v.stage==='decoding'?'识别中':v.stage==='wake'?(s.voiceDraft?.id?'听写待核对':'待唤醒'):null;
    return chip?{chip,revision,canMute:true}:null;
  }
  function panel(show,focus=false) {
    if($('panel').hidden===show){
      invalidateDraftTransfer();invalidateReviewHint();invalidateReviewPress();invalidateMonitorPress();
    }
    if(!show){approvalFocus=null;localVoiceProof=null;}
    if(!show&&!$('appearance-settings').hidden)setAppearanceOpen(false,false);
    $('panel').hidden=!show;
    if(!show)window.XukongTaskReview?.leaveDshPreview?.();
    $('summon').setAttribute('aria-expanded',String(show));
    drawDockVoice();
    if(split){if(!show){petView='detail';detailCardKey=null;paintBoundDetail();$('panel').dataset.petView='detail';$('task-list-view').hidden=true;}paintBriefs();paintVoiceCard();}
    if(!focus)return;
    if(!show) $('summon').focus();
    else if(phase==='awaiting_approval'||phase==='stopping')focusReadout();
    else if(!split||petView==='keyboard')$('message').focus();else focusReadout();
  }
  function focusReadout() {
    if(!$('panel').hidden){
      if(split&&!$('task-bound-summary').hidden)$('task-bound-summary').focus();
      else $('phase-line').focus();
    }
  }
  function focusLocalApproval() {
    const pending=approvalFocus;
    if(!pending)return;
    if(performance.now()>=pending.expires){approvalFocus=null;return}
    if(!pending.reviewTaskId||phase!=='awaiting_approval'||taskId!==pending.reviewTaskId||
       document.hidden||!document.hasFocus()||document.activeElement!==$('message')||composing||
       composerRevision!==pending.revision||$('panel').hidden)return;
    approvalFocus=null;
    if(split&&petView==='keyboard')showMode('detail',false);
    focusReadout();
  }
  function place() {
    const show=phase==='acting'&&target!==null&&target.x>=0&&target.y>=0&&target.x<innerWidth&&target.y<innerHeight;
    document.body.dataset.positioned=String(show); $('agent-pointer').hidden=!show;
    if(show) $('agent-pointer').style.transform='translate('+target.x+'px,'+target.y+'px)';
  }
  const positiveInteger=n=>Number.isSafeInteger(n)&&n>0;
  function snoozeStatus(text, compact='+5 分'){
    put('reminder-snooze-status',text);
    put('snooze-reminder-short',compact);
  }
  function drawReminder(value, snoozeAvailable) {
    const row=typeof value==='object'&&value!==null?value:null;
    const text=short(row?row.text:value,2000).trim();
    const id=text&&positiveInteger(row?.id)?row.id:null;
    const at=id!==null&&positiveInteger(row?.at)?row.at:null;
    const key=id!==null&&at!==null?JSON.stringify([id,at]):JSON.stringify([id,text]);
    if(key!==reminderKey){
      reminderKey=key; snoozeAttempt=null;
      snoozeStatus('');
      $('reminder-copy').scrollTop=0;
    }
    reminderRef=id!==null&&at!==null?{id,at,key}:null;
    $('dismiss').disabled=Boolean(row&&!reminderRef);
    put('reminder-text',text);
    $('reminder').hidden=!text;
    $('snooze-reminder').hidden=snoozeAvailable!==true||!reminderRef;
    $('snooze-reminder').setAttribute('aria-disabled',String(Boolean(snoozeAttempt)));
    return Boolean(text);
  }
  function notify(text) {return typeof text==='string'&&drawReminder(text,false)}
  function snooze(e){
    if(!e.isTrusted||!reminderRef||snoozeAttempt||$('reminder').hidden||$('snooze-reminder').hidden)return;
    const ref=reminderRef, attempt=snoozeAttempt={key:ref.key};
    $('snooze-reminder').setAttribute('aria-disabled','true');
    snoozeStatus('正在确认，提醒会保留到状态更新。','确认中');
    const settled=(outcome,result)=>{
      if(snoozeAttempt!==attempt||reminderRef?.key!==ref.key)return;
      if(outcome==='accepted'&&result?.id===ref.id&&result?.previousAt===ref.at)
        snoozeStatus('本机已确认稍后 5 分钟，等待列表更新。','已确认');
      else if(outcome==='rejected')
        snoozeStatus('这条提醒已变化或不可稍后，请以当前列表为准。','请查看');
      else
        snoozeStatus('未能确认是否稍后，请查看当前状态；不会自动重试。','未确认');
      // Only the next authoritative snapshot can replace this displayed row.
    };
    if(!command('snooze_due_reminder',{reminderId:ref.id,displayedAt:ref.at},settled))
      snoozeStatus('本机服务未连接，提醒未隐藏。','未连接');
  }
  function buttons() {
    const request=phase==='awaiting_approval'&&Boolean(taskId); $('approval').hidden=!request;
    $('deny').disabled=!request||decisionSent;
    $('approve').disabled=$('deny').disabled||taskId===approvalStopId;
    $('stop').hidden=Boolean(mock.proposal||mock.active);
    $('stop').disabled=$('stop').hidden||
      !(window.XukongTaskReview?.hasVisionOffer?.()||(taskId===null&&dshTask)||(phase==='thinking'?Boolean(localReplyId):['listening','awaiting_approval','acting'].includes(phase)));
    const waiting=phase==='stopping';
    const title=hermesDraining?'本页已撤回，等待网关回复':localReplyDraining?'等待本机模型结束':waiting?'等待停止回执':localReplyId?'撤回文字回复':'停止任务';
    put('stop-wide',title);
    put('stop-tight',localReplyDraining?'等待':waiting?'等回执':localReplyId?'撤回':'停止');
    $('stop').setAttribute('aria-label',title);
    if(split){
      // The existing Stop gate includes a bound paused delegation whose
      // revocation may not yet have been proven. Do not hide its recovery
      // control merely because a paused state has been projected.
      stopVisible=!$('stop').hidden&&(!$('stop').disabled||waiting);
      syncShortcuts();
    }
    mockElements();
  }
  let micChoice=null, micPending=null, micConfigured=null, micUnavailableHint='', showMicUnavailable=false;
  const monitorButton=$('stop-monitor');
  let monitorOffer=null, monitorPressed=null, usedMonitorOffer=null;
  function invalidateMonitorPress(){
    // Retire the gesture, not the separately read-only monitor scope. Keep
    // a canceled key marker so its delayed click isn't treated as accessibility activation.
    if(monitorPressed)monitorPressed.canceled=true;
  }
  function drawMonitorStop(s,p,id){
    if(!monitorButton)return;
    const candidate=s.monitorStopOffer?.offerId;
    const next=p==='done'&&id===null&&s.receiptCurrent===false&&s.replySource==='monitor_status'&&
      typeof candidate==='string'&&/^[a-f0-9]{32}$/.test(candidate)&&candidate!==usedMonitorOffer?candidate:null;
    if(next!==monitorOffer)invalidateMonitorPress();
    monitorOffer=next;
    monitorButton.hidden=monitorButton.disabled=!monitorOffer;
  }
  function canStopMonitor(){
    return monitorOffer&&!monitorButton.disabled&&!$('panel').hidden&&!document.hidden&&document.hasFocus();
  }
  if(monitorButton){
    monitorButton.addEventListener('pointerdown',e=>{
      if(e.isTrusted&&e.isPrimary!==false&&e.button===0&&canStopMonitor())
        monitorPressed={offer:monitorOffer,pointer:e.pointerId};
    });
    monitorButton.addEventListener('pointercancel',e=>{
      if(e.isTrusted&&monitorPressed?.pointer===e.pointerId)monitorPressed=null;
    });
    monitorButton.addEventListener('keydown',e=>{
      if(!e.isTrusted||e.isComposing||!['Enter',' '].includes(e.key))return;
      if(e.repeat){e.preventDefault();return;}
      if(canStopMonitor())monitorPressed={offer:monitorOffer,key:e.key};
    });
    monitorButton.onclick=e=>{
      if(!e.isTrusted||!canStopMonitor())return;
      const pressed=monitorPressed,pointer=Boolean(e.pointerType)||e.detail>0;
      monitorPressed=null;
      if(pressed&&(pressed.canceled||pressed.offer!==monitorOffer))return;
      if(pointer&&(!pressed||pressed.key||Number.isInteger(e.pointerId)&&pressed.pointer!==e.pointerId))return;
      const offerId=usedMonitorOffer=monitorOffer, detailAtClick=detail;
      monitorOffer=null; monitorButton.hidden=monitorButton.disabled=true;
      const settled=outcome=>{
        if(usedMonitorOffer!==offerId||monitorOffer||phase!=='done'||detail!==detailAtClick)return;
        if(outcome!=='accepted')notice('停止请求未确认。请重新查看监看状态，不会自动重试。');
      };
      if(command('stop_monitor',{offerId},settled))notice('正在提交这项监看的停止请求。');
    };
  }
  function render(s) {
    if(!s||typeof s!=='object')return false;
    const nextLocalGoal=s.localVoiceRoot===true&&typeof s.localVoiceGoal==='string'&&s.localVoiceGoal.length>0&&s.localVoiceGoal.length<=320?s.localVoiceGoal:null;
    if(!nextLocalGoal||nextLocalGoal!==localVoiceGoal||s.dshTask!=null||s.voice?.releaseUnknown===true) localVoiceProof=null;
    localVoiceGoal=nextLocalGoal;
    drawLocalGuide(s);
    if(!localVoiceGoal)localDraftSeen=null;
    observeDetailEvidence(s);
    dockVoice=dockVoiceProjection(s);
    if(Object.hasOwn(s,'reminder'))drawReminder(s.reminder,s.reminderSnoozeAvailable);
    if(s.phase==='error'&&!Object.hasOwn(s,'voice')){
      micChoice=null; micConfigured=null; micUnavailableHint=''; showMicUnavailable=false; $('voice').disabled=true;
      put('voice-wide','麦克风状态未确认');
      put('voice-tight','待核实');
      $('voice').setAttribute('aria-label','麦克风状态未确认');
      $('voice').setAttribute('aria-pressed','mixed');
      put('voice-status','');
      $('voice-feedback').hidden=$('voice-status').hidden=true;
    }
    if(Object.hasOwn(s,'voice')){
      const active=s.voice?.active===true;
      if(active!==voiceActive)invalidateDraftTransfer();
      voiceActive=active;
      const hint=short(s.voice?.hint,180), stage=s.voice?.stage, revision=s.voice?.captureRevision;
      const confirmedInactive=s.voice?.active===false&&Number.isSafeInteger(revision)&&revision>0;
      const confirmedClosed=confirmedInactive&&stage==='off'&&hint==='麦克风已关闭。';
      const confirmedExpired=confirmedInactive&&stage==='expired';
      const unavailable=s.voice?.available===false&&s.voice?.active===false&&stage==='off';
      if(!unavailable)showMicUnavailable=false;
      micUnavailableHint=unavailable?(hint||'本机麦克风未配置，未开启。'):'';
      const showVoiceHint=showMicUnavailable||(s.voice?.available===true&&Boolean(hint)&&
        (confirmedClosed||confirmedExpired||['starting','wake','instruction','decoding','releasing','release_unknown','error'].includes(stage)||
         localVoiceGoal!==null&&(['dictation_starting','dictation','dictation_finishing','dictation_decoding','dictation_release_unknown'].includes(stage)||s.localVoiceStarted===true)));
      // The provisional text is never copied to the composer or the draft card.
      const partial=active&&stage==='instruction'&&micPending?.enabled!==false&&
        typeof s.voice?.partial==='string'?s.voice.partial:'';
      // Read 37 code points' worth of UTF-16 from the end, not an older prefix.
      // Any split surrogate at the start lies outside the 36 displayed points.
      const tail=Array.from(partial.slice(-74));
      put('voice-status',partial?'临时转写（未发送）　'+
        (tail.length>36?'…':'')+tail.slice(-36).join(''):(unavailable?(showMicUnavailable?micUnavailableHint:''):hint));
      $('voice-feedback').hidden=$('voice-status').hidden=!showVoiceHint;
      if(showVoiceHint&&confirmedClosed&&$('notice').textContent==='已请求关闭麦克风。')
        notice('');
      const explicitDictation=localVoiceGoal!==null;
      const live=active&&(['wake','instruction','decoding'].includes(stage)||explicitDictation&&stage==='dictation');
      const unknown=['release_unknown','dictation_release_unknown'].includes(stage);
      const blocked=unknown||stage==='releasing'||explicitDictation&&stage==='dictation_finishing';
      const spent=explicitDictation&&s.localVoiceStarted===true&&confirmedInactive;
      const [wide,tight,label]=unavailable?['麦克风未配置','未配置','麦克风未配置']:
        unknown?['麦克风关闭未确认','待核实','麦克风关闭未确认']:
        blocked?['正在关闭麦克风','关麦中','正在关闭麦克风']:
        spent?['本次已关麦，请核对听写','麦已关','本次听写结束']:
        explicitDictation&&stage==='dictation_decoding'?['本机识别中 · 可取消','识别中','取消本次识别']:
        live?['麦克风已开 · 静音','麦已开','语音静音']:
        active?['正在开启麦克风 · 取消','开麦中','取消开启本机语音']:
        ['开启本机语音','开麦','开启本机语音'];
      put('voice-wide',wide);
      put('voice-tight',tight);
      micConfigured=s.voice?.available===true?true:unavailable?false:null;
      const direction=spent?null:confirmedExpired||['off','error'].includes(stage)?true:
        ['starting','wake','instruction','decoding'].includes(stage)||explicitDictation&&['dictation_starting','dictation','dictation_decoding'].includes(stage)?false:null;
      micChoice=micConfigured&&Number.isSafeInteger(revision)&&revision>=0&&direction!==null?
        {enabled:direction,captureRevision:revision}:null;
      $('voice').disabled=blocked||(micConfigured&&!micChoice);
      $('voice').setAttribute('aria-label',label);
      $('voice').setAttribute('aria-pressed',blocked?'mixed':String(voiceActive));
    }
    if(Object.hasOwn(s,'voiceDraft')){
      const d=s.voiceDraft;
      if(draftTransfer&&d&&(d.id!==draftTransfer.id||d.text!==draftTransfer.text))invalidateDraftTransfer();
      updateDraft(d&&typeof d.id==='string'&&d.id!==retiredDraftId&&typeof d.text==='string'?d:null);
      drawDraft();
      // Only the dedicated one-shot local test, and only its first actual
      // released draft: reveal the existing short editor, without taking
      // focus, taking the draft, submitting it or approving any scope.
      if(split&&localVoiceGoal!==null&&voiceDraft&&s.voice?.active===false&&s.voice?.stage==='off'&&
         voiceDraft.id!==localDraftSeen){
        localDraftSeen=voiceDraft.id;
        if($('panel').hidden&&$('message').value==='')showMode('keyboard',false);
      }
    }
    if(s.phase==='error'&&!Object.hasOwn(s,'voiceDraft'))invalidateDraftTransfer();
    if(!Object.hasOwn(s,'phase'))return false;
    const p=typeof s.phase==='string' && Object.hasOwn(aliases,s.phase)?aliases[s.phase]:s.phase;
    if(typeof p!=='string'||!Object.hasOwn(phases,p))return false;
    window.XukongTaskReview?.draw(s.taskReview);
    window.XukongTaskReview?.drawVision?.(s.visionReview,command);
    const id=typeof s.taskId==='string'||Number.isSafeInteger(s.taskId)?s.taskId:null;
    // Missing or invalid authority never reuses the last displayed revision.
    dshTask=dshWitness(s.dshTask);
    textOnlyMode(s.dshTextOnly===true,s.dshTextReceiver,s.dshTeamMode);
    readyDsh=!nativeDshTextOnly&&s.dshTask?.paused===false&&s.dshPreview?.status==='ready'&&sameDsh(dshTask,s.dshPreview)?dshTask:null;
    showAcceptedDsh();
    renderingDshSnapshot=true;
    try{window.XukongTaskReview?.drawDshPreview?.(!nativeDshTextOnly&&s.dshTask?.paused===false?dshTask:null,
      nativeDshTextOnly?null:s.dshPreview,command)}
    finally{renderingDshSnapshot=false}
    mock=mockProjection(s,p,id);
    localReplyId=p==='thinking'&&id===null&&typeof s.localReplyId==='string'&&reviewID.test(s.localReplyId)?
      s.localReplyId:null;
    localReplyDraining=p==='stopping'&&id===null&&s.localReplyDraining===true;
    hermesDraining=localReplyDraining&&s.hermesEnabled===true&&s.taskReview?.hermes==='withdrawn';
    const replyWithdrawn=p==='done'&&id===null&&s.replySource==='local_chat_cancelled'&&s.receiptCurrent!==true;
    const hermesTerminal=s.hermesEnabled===true&&p==='done'&&id===null&&s.receiptCurrent!==true;
    const hermesTextReply=hermesTerminal&&s.replySource==='hermes_text_reply'&&Boolean(short(s.detail,4000).trim());
    const hermesWithdrawn=hermesTerminal&&s.replySource==='hermes_reply_withdrawn';
    // An enabled relay is configuration, not a gateway health/model check.
    // Use only current accepted text evidence. Rendering must not poll or send.
    const hermesNotice=$('hermes-notice'), hermesWire=$('hermes-wire-evidence');
    if(hermesNotice)hermesNotice.hidden=s.hermesEnabled!==true;
    if(hermesWire){
      const evidence=s.hermesEnabled!==true?'':
        hermesTextReply&&s.receiptCurrent===false?'本条已收到网关文字答复；实际模型与工具执行仍未核实。 ':
          '已启用 Hermes 转发；本页尚无可核对的网关答复，实际模型未核实。 ';
      if(hermesWire.textContent!==evidence)hermesWire.textContent=evidence;
    }
    // A committed text reply has its own glass bubble, not a task or audio receipt.
    const clarification=p==='done'&&id===null&&s.replySource==='local_clarification'&&
      s.receiptCurrent!==true&&Boolean(short(s.detail,4000).trim());
    const localRejection=p==='done'&&id===null&&s.replySource==='local_validation_rejection'&&
      s.receiptCurrent!==true&&Boolean(short(s.detail,4000).trim());
    const localReply=p==='done'&&id===null&&(s.replySource==='local_chat'||s.replySource==='dsh_text_reply')&&
      s.receiptCurrent!==true&&Boolean(short(s.detail,4000).trim());
    const observationResume=p==='done'&&id===null&&s.receiptCurrent===false&&
      s.replySource==='observation_resume'&&Boolean(short(s.detail,4000).trim());
    const projected=observationResume?{label:'观察续办（只读）',chip:'观察续办'}:
      mock.terminal?{label:mock.terminal,chip:'已取消'}:
      mock.reply?{label:'已收到模拟答复',chip:'模拟答复'}:
      clarification?{label:'需要补充',chip:'待补充'}:
      localRejection?{label:'未执行'}:
      hermesDraining?{label:'本页已撤回，服务端状态未知',chip:'已撤回'}:
      localReplyDraining?{label:'文字回复已撤回，等待模型',chip:'已撤回'}:
      replyWithdrawn?{label:'文字回复已撤回',chip:'已撤回'}:
      hermesWithdrawn?{label:'已撤回本地显示',chip:'已撤回'}:
      hermesTextReply?{label:'Hermes 文本答复（非操作回执）',chip:'Hermes 答复'}:
      localReply?{label:'文字回复'}:stopProjection(s,p,id);
    const readOnly=readOnlyQuery(s,p,id);
    drawMonitorStop(s,p,id);
    const label=readOnly?.label||(projected?projected.label:phases[p][0]);
    const d=(projected?.ignoreDetail?'':short(s.detail,4000).trim())||projected?.fallback||phases[p][1];
    const taskChanged=phase!==p||taskId!==id;
    const focused=document.hasFocus()?document.activeElement:null;
    const focusWasInside=$('panel').contains(focused);
    const changed=taskChanged||detail!==d||phaseLabel!==label;
    if(taskChanged){decisionSent=false;invalidateReviewHint()}
    if(taskChanged||(p==='awaiting_approval'&&detail!==d))invalidateReviewPress();
    if(changed)notice('');
    phase=p;phaseLabel=label;taskId=id;detail=d;
    showScopeBrief=!nativeDshTextOnly&&!!dshTask&&s.dshTask.paused===false&&id===null&&s.receiptCurrent===false&&
      (p==='idle'||p==='done'&&s.replySource==='dsh_text_reply');
    document.body.dataset.phase=(observationResume||readOnly)?"idle":p; put("phase-name",label);refreshScopeBrief();
    const proof=s.receipt;
    const verified=p==='done'&&s.receiptCurrent===true&&proof?.status==='verified'&&
      typeof proof.taskId==='string'&&(id===null||proof.taskId===id);
    $('detail').dataset.verifiedResult=String(verified);
    $('phase-line').dataset.verified=String(verified);
    $('detail').dataset.assistantReply=String(localReply||hermesTextReply||(p==='idle'&&d.length>0));
    if(['awaiting_approval','stopping'].includes(p)&&!$('appearance-settings').hidden)
      setAppearanceOpen(false,false);
    $('appearance-open').hidden=['awaiting_approval','stopping'].includes(p);
    taskChip=p==='idle'?'虚空叩问':(readOnly?.chip||projected?.chip||label);
    target=Number.isFinite(s.x)&&Number.isFinite(s.y)?{x:s.x,y:s.y}:null;place();buttons();
    if(split){
      put('keyboard-receipt',p==='idle'?'':short(label+'：'+d,130));
      $('keyboard-detail').hidden=localRehearsal||p==='idle'&&!dshTask;
      // Only the original exact text-submission focus proof can move the
      // user's keyboard editor to local approval detail. A background
      // task never steals focus or exposes a successor's private approval.
      panel(!$('panel').hidden);
      paintVoiceCard();
    }else if(changed&&p==='awaiting_approval')panel(true);else panel(!$('panel').hidden);
    // Only our own unchanged, acknowledged composer submission may take
    // focus from the composer. A focused Stop can hand off to the status
    // when it is disabled; a background stop must not interrupt editing.
    if(taskChanged&&focusWasInside&&((p==='stopping'&&focused===$('stop'))||
       (p==='awaiting_approval'&&id===null&&focused!==$('message'))))focusReadout();
    focusLocalApproval();
    return true;
  }
  function command(kind,extra={},hostAck=null) {
    const ev=new CustomEvent('xukong-command',{detail:Object.freeze({kind,...extra}),cancelable:true});
    // Couple the one-shot acknowledgement to this exact event, never to a
    // separately broadcast id. The callback is not part of the POST payload.
    if(hostAck)Object.defineProperty(ev,'hostAck',{value:hostAck});
    if(window.dispatchEvent(ev)){notice('桌面服务未接入；本次请求未执行。');return false}
    return true;
  }
  function mockCommand(kind,id) {
    if(!mock.enabled||mockAttempt)return false;
    let extra, hint;
    if(kind==='external_request'){
      if($('external-preview').disabled||$('external-preview').hidden)return false;
      const text=$('message').value.trim();
      if(!text||Array.from(text).length>1000){notice('请先输入本次文字，最多 1000 字。');return false}
      extra={text};hint='正在准备预览；文字尚未交给模拟服务。';
    }else{
      const current=kind==='external_cancel'?mock.active:mock.proposal;
      if(!current||id!==current.requestId)return false;
      extra={requestId:id};
      hint=kind==='external_confirm'?'正在提交模拟请求。':'正在提交取消请求。';
    }
    mockAttempt={kind,id};
    mockElements();
    if(!command(kind,extra)){mockAttempt=null;mockElements();return false}
    notice(hint); return true;
  }
  function noteRequest(message, payload) {
    if(mockAttempt&&payload?.kind===mockAttempt.kind&&payload?.requestId===mockAttempt.id){
      mockAttempt=null;mockElements();
    }
    notice(short(message,160));
  }
  $('external-preview').onclick=e=>{if(e.isTrusted)mockCommand('external_request')};
  $('external-confirm').onclick=e=>{if(e.isTrusted)mockCommand('external_confirm',mock.proposal?.requestId)};
  $('external-decline').onclick=e=>{if(e.isTrusted)mockCommand('external_decline',mock.proposal?.requestId)};
  $('external-cancel').onclick=e=>{if(e.isTrusted)mockCommand('external_cancel',mock.active?.requestId)};
  $('summon').onclick=e=>{
    if(!split){panel($('panel').hidden,true);return;}
    if(!e?.isTrusted)return;
    if(!$('panel').hidden){panel(false);shortcuts=false;}
    else shortcuts=!shortcuts;
    syncShortcuts();
  };
  $('close-panel').onclick=()=>panel(false,true);
  $('snooze-reminder').onclick=snooze;
  $('snooze-reminder').addEventListener('keydown',e=>{
    if(e.repeat&&(e.key==='Enter'||e.key===' '))e.preventDefault();
  });
  $('dismiss').onclick=e=>{
    if(!e.isTrusted||$('reminder').hidden||$('dismiss').disabled)return;
    const ref=reminderRef;
    if(ref){
      if(command('ack_reminder',{reminderId:ref.id,displayedAt:ref.at}))notice('已请求关闭提醒。');
      return;
    }
    drawReminder(null,false);
  };
  function updateComposerButtons() {mockElements();drawDraft()}
  function composerStatus(text, specific=false) {reviewHint=specific;put('composer-status',text)}
  function invalidateReviewHint() {
    reviewContext={};
    if(reviewHint)composerStatus(rejectedText);
  }
  if($('local-voice-fix-goal'))$('local-voice-fix-goal').onclick=e=>{
    if(!e.isTrusted||document.hidden||!document.hasFocus()||$('panel').hidden||petView!=='keyboard'||
       !localVoiceProof||localVoiceProof.goal!==localVoiceGoal||performance.now()>=localVoiceProof.until)return;
    // User explicitly edits; preserve the fact this field began as an
    // actual taken draft. Do not change recognition history or submit.
    $('message').value=localVoiceGoal;composerEdited();composerStatus('已按本次固定目标修正草稿；请本人核对后发送。');
    $('message').focus();
  };
  $('composer').onsubmit=e=>{
    e.preventDefault();
    const input=$('message'), raw=input.value, text=raw.trim();
    if(composing||imeEnter){composerStatus('请先确认输入法候选字，再点发送。本次文字没有提交。');return;}
    if(!text||textAttempt||input.readOnly||mockAttempt?.kind==='external_request')return;
    if(localVoiceGoal!==null){
      if(!e.isTrusted||document.hidden||!document.hasFocus()||$('panel').hidden||petView!=='keyboard'||
         !localVoiceProof||localVoiceProof.goal!==localVoiceGoal||performance.now()>=localVoiceProof.until){
        composerStatus('请亲自开启本机听写并领取本次声音草稿；当前没有可确认的本窗稿件。');return;
      }
      if(text!==localVoiceGoal&&text!=='DSH '+localVoiceGoal){
        composerStatus('请核对并亲自修正为本次固定目标：'+localVoiceGoal);return;
      }
    }
    acceptedDsh=null;
    invalidateDraftTransfer();
    // Only the user's explicit correction or their exact, confirmed bound
    // listening draft can name a revision. Never repurpose a stale composer
    // for a newly displayed delegation; the Host independently validates it.
    const voiceProof=composerVoice&&composerVoice.text===raw?composerVoice:null;
    const explicit=text.match(/^DSH\s+改口\s+(.+)$/isu);
    const boundVoice=voiceProof?.dshTask;
    const witness=boundVoice||composerDraftDsh||composerDsh;
    let kind='text', payload={text};
    if(localVoiceGoal!==null){
      payload.voiceDraftId=localVoiceProof.id;
      localVoiceProof=null; // unknown/rejected delivery never reuses this local proof
    }else if(boundVoice||composerDraftDsh||explicit){
      if(!witness||!sameDsh(witness,dshTask)){
        composerStatus('这条委托已变化，未发送改口。请核对当前任务后重新编辑。');return;
      }
      kind='dsh_revise';payload={...witness,text:boundVoice?voiceProof.text:(explicit?explicit[1].trim():text)};
      if(boundVoice)payload.voiceDraftId=voiceProof.id;
    }else if(voiceProof?.dshVoiceSource&&/^DSH\s+/iu.test(text))payload.voiceDraftId=voiceProof.id;
    const approvalAtSubmit=e.isTrusted&&!document.hidden&&document.hasFocus()&&!$('panel').hidden&&
      phase==='awaiting_approval'&&!decisionSent&&typeof taskId==='string'&&reviewID.test(taskId)?taskId:null;
    pendingTextBrief=null;
    const attempt=textAttempt={raw,revision:composerRevision,approvalAtSubmit,reviewContext,
      life:composerLife,localGoal:localVoiceGoal,nativeBrief:split&&nativeDshTextOnly&&kind==='text'&&/^DSH\s+/iu.test(text)&&
        e.isTrusted&&petView==='keyboard'&&!$('panel').hidden};
    approvalFocus=e.isTrusted&&!document.hidden&&document.hasFocus()&&document.activeElement===input&&!taskId&&
      !['awaiting_approval','acting','stopping','thinking'].includes(phase)?
      {attempt,revision:composerRevision,reviewTaskId:null,expires:performance.now()+3500}:null;
    updateComposerButtons();
    const settled=(outcome,receipt)=>{
      if(textAttempt!==attempt)return;
      textAttempt=null;
      updateComposerButtons();
      if(outcome!=='accepted'&&approvalFocus?.attempt===attempt)approvalFocus=null;
      if(outcome==='accepted'){
        if(composerRevision===attempt.revision&&input.value===attempt.raw){
          input.value='';
          composerVoice=composerDsh=composerDraftDsh=null;
          composerDshBound=false;
          composerRevision++;
          if(approvalFocus?.attempt===attempt){
            const id=receipt?.reviewTaskId;
            // Only this text command's own task ID is authority to hand off
            // focus. The first review seen in a poll may be from another panel.
            if(typeof id==='string'&&reviewID.test(id)){
              approvalFocus.reviewTaskId=id;approvalFocus.revision=composerRevision;
              focusLocalApproval();
            }else approvalFocus=null;
          }
          acceptedDsh=dshWitness(receipt?.dshDisplay);
          composerStatus(localVoiceGoal!==null&&acceptedDsh?(localRehearsal?'本机预演目标已建立；无Key、无发图或操作。':'本人核对的本机目标已建立；尚未发图，请核对本次范围。'):receipt?.dshDisplay==='not_connected'?'已收到文字，但本机未连接 DSH 模型。没有发送给模型。':receivedText);
          showAcceptedDsh();
          // Exact acknowledged local-only QA submission: bring the existing
          // review into view, no new approval or command and no focus steal.
          if(attempt.localGoal!==null&&attempt.localGoal===localVoiceGoal&&acceptedDsh&&
             composerLife===attempt.life&&!$('panel').hidden&&petView==='keyboard'&&
             !document.hidden&&document.hasFocus()&&!localRehearsal){
            showMode('detail',false);
          }
          if(attempt.nativeBrief&&acceptedDsh&&Number.isSafeInteger(receipt?.dshTextTurn)&&receipt.dshTextTurn>0){
            pendingTextBrief={owner:{...acceptedDsh,turn:receipt.dshTextTurn},life:attempt.life,
              revision:composerRevision,summary:localTextSummary(attempt.raw),expires:performance.now()+4000};
            revealTextBrief();
          }
        }else{
          if(approvalFocus?.attempt===attempt)approvalFocus=null;
          composerStatus('先前提交的文字已确认接收，保留当前编辑。');
        }
      }else if(outcome==='rejected'){
        const taskStillPending=attempt.approvalAtSubmit&&receipt?.blockedByReviewTaskId===attempt.approvalAtSubmit&&
          reviewContext===attempt.reviewContext&&phase==='awaiting_approval'&&taskId===attempt.approvalAtSubmit&&
          !decisionSent&&!document.hidden&&document.hasFocus()&&!$('panel').hidden&&
          composerRevision===attempt.revision&&input.value===attempt.raw;
        composerStatus(attempt.localGoal!==null?'本次听写目标确认未获接受，未继续。请查看本次测试状态，不重复发送。':taskStillPending?'先撤回当前待确认任务，再发送已保留的文字。':rejectedText,Boolean(taskStillPending));
      }else if(outcome==='timeout'){
        composerStatus('确认超时，可能已送达。请先查看状态，不要重复发送。');
      }else{
        composerStatus('未能确认是否送达。可能已送达，请先查看状态，不要重复发送。');
      }
    };
    if(command(kind,payload,settled)){
      composerStatus('等待本机确认，文字暂时保留。');
    }else{
      textAttempt=null;approvalFocus=null;updateComposerButtons();
      composerStatus('未连接本机服务，文字未提交。');
    }
  };
  const micButton=$('voice');
  let micGesture=null;
  const micRevision=()=>micChoice?micChoice.captureRevision+':'+micChoice.enabled:String(micConfigured);
  micButton.addEventListener('pointerdown',e=>{
    if(e.isTrusted&&e.button===0&&e.isPrimary!==false&&!micButton.disabled)
      micGesture={pointerId:e.pointerId,revision:micRevision()};
  });
  micButton.addEventListener('pointercancel',e=>{
    if(e.isTrusted&&!micGesture?.key&&micGesture?.pointerId===e.pointerId)micGesture=null;
  });
  micButton.addEventListener('keydown',e=>{
    if(!e.isTrusted||e.isComposing||!['Enter',' ','Spacebar'].includes(e.key))return;
    if(e.repeat){
      e.preventDefault();
      micGesture={key:e.key,spent:true}; // even if a repeat generates a trusted click
    }else if(!micButton.disabled)micGesture={key:e.key,revision:micRevision()};
  });
  micButton.addEventListener('keyup',e=>{
    if(e.isTrusted&&e.key==='Enter'&&micGesture?.key==='Enter')micGesture=null;
    // Space's native click follows keyup and still uses the original revision.
  });
  micButton.addEventListener('blur',()=>{if(micGesture)micGesture={...micGesture,spent:true};});
  micButton.onclick=e=>{
    if(!e.isTrusted)return;
    const pointer=e.detail>0||Boolean(e.pointerType), gesture=micGesture;
    if(pointer&&gesture?.key)return;
    if(!pointer&&gesture&&!gesture.key){micGesture=null;return;}
    if(gesture?.key==='Enter')micGesture={...gesture,spent:true};
    else micGesture=null;
    // An untracked trusted pointer activation may request the current mute,
    // but can never open capture. No stale tracked press may be repurposed.
    if((pointer&&!gesture&&micChoice?.enabled!==false)||gesture?.spent||
       (gesture&&gesture.revision!==micRevision())||
       (pointer&&gesture&&Number.isSafeInteger(e.pointerId)&&e.pointerId!==gesture.pointerId))return;
    if(micButton.disabled)return;
    if(micConfigured===false){
      showMicUnavailable=true;
      $('voice-feedback').hidden=$('voice-status').hidden=false;
      put('voice-status',micUnavailableHint);if(split)paintVoiceCard();
      return;
    }
    // With no known configuration there is no revision to bind to. The
    // legacy request checks configuration only; it cannot change capture.
    if(micConfigured!==true){
      if(command('voice'))notice('正在查看本机语音配置。');
      return;
    }
    requestVoiceCapture();
  };
  function requestVoiceCapture() {
    if(!micChoice||micButton.disabled)return;
    const before=micPending, previousMute=dockMuteRevision;
    // If the Host already shows the newer capture, a fresh explicit mute
    // cannot be held hostage by a delayed acknowledgment of the old open.
    if(before&&!(before.enabled&&!micChoice.enabled&&micChoice.captureRevision>before.captureRevision))return;
    invalidateDraftTransfer();
    const press=micPending=Object.freeze({...micChoice});
    if(!press.enabled) {
      dockMuteRevision=press.captureRevision;
      put('voice-status','正在请求关麦。');
      drawDockVoice();
    }
    const settle=outcome=>{
      if(micPending!==press)return;
      micPending=null;
      if(outcome!=='accepted'){micChoice=null; $('voice').disabled=true;}
      if(outcome==='rejected')notice('麦克风状态已变化；未执行旧请求。正在刷新状态，不会自动重试。');
      else if(outcome!=='accepted')notice('暂未确认本次操作；正在刷新状态，不会自动重试。');
    };
    if(!command('voice_capture',press,settle)){
      micPending=before; dockMuteRevision=previousMute; drawDockVoice();
    }else notice(press.enabled?'已申请打开本机麦克风。':'已请求关闭麦克风。');
  }
  function composerEdited() {
    if(acceptedDsh&&$('composer-status').textContent===readyText)composerStatus('');
    acceptedDsh=null;
    composerRevision++;approvalFocus=null;invalidateDraftTransfer();invalidateReviewHint();
    composerVoice=null;
    if(!composerInput.value){composerDsh=composerDraftDsh=null;composerDshBound=false;}
    else if(!composerDshBound){composerDsh=dshTask;composerDshBound=true;}
  }
  const composerInput=$('message');
  // Chromium emits beforeinput(insertLineBreak) for Enter even when
  // this single-line input never changes. Only actual input or IME edits
  // advance the composer revision; preserve the existing voice-take guard.
  composerInput.addEventListener('beforeinput',invalidateDraftTransfer);
  composerInput.addEventListener('input',composerEdited);
  composerInput.addEventListener('compositionstart',()=>{composing=true;imeEnter=false;composerEdited()});
  composerInput.addEventListener('compositionend',()=>{composing=false;composerEdited()});
  composerInput.addEventListener('pointerdown',()=>{approvalFocus=null});
  composerInput.addEventListener('keydown',e=>{
    if(e.key==='Enter'||e.keyCode===229)imeEnter=e.repeat||e.isComposing||composing||e.keyCode===229;
    else approvalFocus=null; // includes a deliberate caret move with unchanged text
  });
  composerInput.addEventListener('keyup',e=>{
    if(e.key==='Enter'||e.keyCode===229)imeEnter=false;
  });
  composerInput.addEventListener('blur',()=>{composing=false;imeEnter=false;approvalFocus=null});
  function endFocusLease(){
    localVoiceProof=null;
    invalidateMonitorPress();
    approvalFocus=null;invalidateDraftTransfer();invalidateReviewHint();invalidateReviewPress();
    window.dispatchEvent(new Event('xukong-pet-focus-lost'));
  }
  window.addEventListener('blur',()=>{endFocusLease();if(split&&$('panel').hidden){shortcuts=false;syncShortcuts();}});
  window.addEventListener('pagehide',endFocusLease);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)endFocusLease()});
  const draftButton=$('use-voice-draft');
  draftButton.addEventListener('pointerdown',e=>{
    if(e.isTrusted&&e.button===0&&e.isPrimary!==false&&!draftButton.disabled)
      draftPress={revision:draftOfferRevision,pointerId:e.pointerId};
  });
  draftButton.addEventListener('pointercancel',e=>{
    if(e.isTrusted&&!draftPress?.key&&draftPress?.pointerId===e.pointerId)draftPress=null;
  });
  draftButton.addEventListener('keydown',e=>{
    if(!e.isTrusted||e.isComposing||!['Enter',' ','Spacebar'].includes(e.key))return;
    if(e.repeat){
      if(draftPress?.key!==e.key)draftPress={key:e.key,used:true};
      return;
    }
    if(!draftButton.disabled)draftPress={revision:draftOfferRevision,key:e.key,used:false};
  });
  draftButton.addEventListener('keyup',e=>{
    // Enter activates on press and may repeat. Space can emit its click
    // after keyup, even when its gesture was invalidated in the meantime.
    // Keep that used Space until the click consumes it or a new press arms.
    if(e.isTrusted&&e.key==='Enter'&&draftPress?.key==='Enter'&&draftPress.used)draftPress=null;
  });
  draftButton.onclick=e=>{
    if(!e.isTrusted)return;
    const press=draftPress, used=press?.used, pointer=Boolean(e.pointerType)||e.detail>0;
    // A pointer click cannot spend a pending keyboard gesture, nor can a
    // keyboard/direct click stand in for the release of a new pointer press.
    if(pointer&&press?.key)return;
    if(!pointer&&press&&!press.key){draftPress=null;return;}
    if(press?.key==='Enter')press.used=true;
    else draftPress=null;
    if(!voiceDraft||draftTransfer||textAttempt||$('panel').hidden||document.hidden)return;
    if(used||(press&&press.revision!==draftOfferRevision)||
       (pointer&&(!press||
          (Number.isInteger(e.pointerId)&&Number.isInteger(press.pointerId)&&e.pointerId!==press.pointerId)))){
      notice('这次操作没有领取听写。请核对当前草稿后重新点「填入听写」。');
      return;
    }
    // A trusted direct (e.g. assistive) activation with no preceding
    // pointer/key press is an explicit activation of the currently shown card.
    const input=$('message');
    if(input.readOnly||input.value!==''){notice('请先处理当前输入，再填入听写。');return}
    const d=voiceDraft;
    if(!d.id||!d.text.trim()||d.text.length>2000||/[\r\n]/.test(d.text)){
      notice('这条听写不能原样放入输入框，未填入。');return;
    }
    const waitingNotice={};
    const attempt=draftTransfer={id:d.id,text:d.text,dshTask:dshWitness(d.dshTask),dshVoiceSource:d.dshVoiceSource===true,localVoiceGoal,valid:true};
    drawDraft();
    const settled=outcome=>{
      if(draftTransfer!==attempt)return;
      draftTransfer=null;
      if(outcome==='accepted'||outcome==='rejected'){
        retiredDraftId=attempt.id;
        if(voiceDraft?.id===attempt.id)updateDraft(null);
      }
      drawDraft();
      // A null voiceDraft snapshot may be our own already-accepted consumption.
      // A newer draft, user edit (even typed then erased), blur or panel
      // change invalidates the attempt permanently.
      const canFill=attempt.valid&&!$('panel').hidden&&!document.hidden&&document.hasFocus()&&!input.readOnly&&input.value===''&&
         !(voiceDraft&&(voiceDraft.id!==attempt.id||voiceDraft.text!==attempt.text));
      if(!canFill||outcome!=='accepted'){
        // Only settle this transfer's own waiting notice. Loss of the right to
        // fill the box does not mean the server reply was lost or never arrived.
        if(noticeOwner===waitingNotice)
          notice(outcome==='rejected'?'本机拒绝了这次领取，没有填入输入框。请查看当前草稿。':
            outcome==='timeout'?'确认领取超时，未能确认是否领取；没有填入输入框。':
            outcome==='accepted'?'本机已确认领取，但这条听写没有填入输入框。':
            '未能确认是否领取这条听写；没有填入输入框。');
        return;
      }
      input.value=attempt.text;
      composerVoice={id:attempt.id,text:attempt.text,dshTask:attempt.dshTask,dshVoiceSource:attempt.dshVoiceSource};
      composerDraftDsh=attempt.dshTask;
      composerDsh=attempt.dshTask||dshTask;composerDshBound=true;
      composerRevision++;
      if(split)showMode('keyboard',false);
      if(attempt.localVoiceGoal!==null&&attempt.localVoiceGoal===localVoiceGoal)
        localVoiceProof={id:attempt.id,goal:localVoiceGoal,until:performance.now()+90000};
      input.focus();
      if(localVoiceProof){composerStatus('请亲自核对或修正为：'+localVoiceGoal);drawDraft();}
      if(noticeOwner===waitingNotice)notice(attempt.dshTask?'已填入本次 DSH 改口听写；核对后手动发送才会修订。':'已填入待核对听写，请核对后手动发送。');
    };
    if(command('take_voice_draft',{draftId:d.id},settled)){
      if(draftTransfer===attempt)notice('正在确认这条听写，尚未填入。',waitingNotice);
    }else{
      draftTransfer=null;drawDraft();
    }
  };
  $('stop').addEventListener('pointerdown',e=>{
    if(e.isTrusted&&e.button===0&&e.isPrimary!==false)dshStopPress=dshTask;
  });
  $('stop').addEventListener('pointercancel',()=>{dshStopPress=null});
  $('stop').addEventListener('keydown',e=>{
    if(e.isTrusted&&!e.repeat&&['Enter',' ','Spacebar'].includes(e.key))dshStopPress=dshTask;
  });
  function stop(){
    const pressed=dshStopPress;dshStopPress=null;
    if(pressed&&!sameDsh(pressed,dshTask)){
      notice('当前委托已变化，没有停止新的任务。请重新核对。');return;
    }
    if($('stop').disabled)return;
    if(taskId===null&&dshTask){
      const owner=dshTask;
      const card=briefModel?.view(performance.now()).records.find(c=>c.current&&c.kind==='dsh'&&sameDsh(c,owner));
      if(command('dsh_stop',owner,outcome=>{
        // Host only accepts this exact id/revision after durable revoke. A
        // late accepted reply can label that original card, never a successor.
        // On disconnect/replaced page/reset the old card key is gone.
        if(outcome==='accepted'&&card&&briefModel.confirmDshRevoked(card.key,owner,performance.now()))paintBriefs();
        if(!sameDsh(owner,dshTask))return;
        notice(outcome==='accepted'?'已申请停止本次 DSH 委托，已投递结果仍需核实。':'停止回执未确认，请查看当前委托状态。');
      }))notice('正在提交本次委托停止请求。');
      return;
    }
    if(taskId===null&&!localReplyId&&window.XukongTaskReview?.withdrawVision?.())return;
    if(localReplyId){
      const owner=localReplyId;
      const settled=outcome=>{
        if(localReplyId!==owner)return; // a late acknowledgment must not affect another reply
        notice(outcome==='accepted'?'已申请撤回，等待状态更新。':'未确认是否撤回，请查看当前文字回复状态。');
      };
      if(command('stop',{localReplyId:owner},settled))notice('正在请求撤回文字回复。');
      return;
    }
    if(phase==='awaiting_approval'){
      invalidateReviewHint();invalidateReviewPress();
      if(taskId!==null){
        approvalStopId=taskId;
        if(document.activeElement===$('approve'))focusReadout();
        buttons();
      }
    }
    if(command('stop',taskId===null?{}:{taskId}))notice('正在提交停止请求。');
  }
  $('stop').onclick=stop;
  function invalidateReviewPress(){reviewView={}}
  const reviewAvailable=kind=>phase==='awaiting_approval'&&Boolean(taskId)&&!decisionSent&&
    !$(kind).disabled&&!$('panel').hidden&&!document.hidden&&document.hasFocus();
  const reviewKeys=e=>e.key==='Enter'||e.key===' ';
  for (const kind of ['approve','deny']){
    const button=$(kind);
    button.addEventListener('pointerdown',e=>{
      if(!e.isTrusted||e.isPrimary===false||e.button!==0)return;
      reviewPointer=reviewAvailable(kind)?{kind,view:reviewView,task:taskId,id:e.pointerId}:null;
    });
    button.addEventListener('pointercancel',e=>{
      if(e.isTrusted&&reviewPointer?.id===e.pointerId)reviewPointer=null;
    });
    button.addEventListener('keydown',e=>{
      if(!e.isTrusted||!reviewKeys(e)||e.isComposing)return;
      if(e.repeat){e.preventDefault();return}
      if(document.activeElement===button&&reviewAvailable(kind))
        reviewKey={kind,view:reviewView,task:taskId,key:e.key,used:false};
    });
    button.onclick=e=>{
      if(!e?.isTrusted||!(e.detail===0||e.detail>0))return;
      const pointer=e.detail>0||Boolean(e.pointerType)||(Number.isSafeInteger(e.pointerId)&&e.pointerId>=0);
      const press=pointer?reviewPointer:reviewKey;
      if(pointer)reviewPointer=null;
      else if(press?.key===' ')reviewKey=null;
      const same=press&&press.kind===kind&&press.view===reviewView&&press.task===taskId&&!press.used&&
        (!pointer||e.pointerId===undefined||e.pointerId===press.id);
      if(!pointer&&press)press.used=true;
      if(!reviewAvailable(kind))return;
      // Trusted accessibility clicks can arrive without keydown. When a
      // Space press exists, keyup precedes click, so consume that original
      // review (even if ended) before permitting a standalone activation.
      if(!same&&(pointer||press)){
        notice('待确认的操作已变化，请重新核对后选择。');
        return;
      }
      const reviewed=press?.task??taskId;
      if(document.activeElement===button)focusReadout();
      invalidateReviewHint();
      decisionSent=true; buttons();
      if(!command(kind,{taskId:reviewed})){decisionSent=false;buttons()}
      else if(phase==='awaiting_approval')notice('本次选择已提交，等待确认。');
    };
  }
  document.addEventListener('keyup',e=>{
    // Enter's browser click is on keydown, Space's browser click on keyup.
    if(e.isTrusted&&e.key==='Enter'&&reviewKey?.key==='Enter')reviewKey=null;
  });
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!e.isComposing&&!e.repeat){if(phase==='stopping'){e.preventDefault();return}if(e.isTrusted&&(mock.active||mock.proposal)){e.preventDefault();if(mock.active)mockCommand('external_cancel',mock.active.requestId);else mockCommand('external_decline',mock.proposal.requestId);return}if(!$('stop').disabled){e.preventDefault();stop()}else if(e.isTrusted&&$('panel').hidden&&
    !document.hidden&&document.hasFocus()&&document.activeElement===$('summon')&&dockVoice?.canMute&&
    micChoice?.enabled===false&&micChoice.captureRevision===dockVoice.revision){
    e.preventDefault();requestVoiceCapture()
  }else if(!$('appearance-settings').hidden){e.preventDefault();setAppearanceOpen(false,true)}else if(!$('panel').hidden){e.preventDefault();panel(false,true)}else if(split&&shortcuts){e.preventDefault();shortcuts=false;syncShortcuts()}}});
  // Window-local visuals only. No Host calls; no hidden clipboard/window access.
  const defaults=Object.freeze({translucency:85,intensity:100,reduce:false,follow:true});
  const prefKey='xukong-appearance-v1';
  const systemMotion=matchMedia('(prefers-reduced-motion: reduce)');
  const systemContrast=matchMedia('(forced-colors: active)');
  const systemTransparency=matchMedia('(prefers-reduced-transparency: reduce)');
  let oldScroll=0;
  let preferences={...defaults};
  const numberIn=(x,lo,hi,f)=>Number.isSafeInteger(x)&&x>=lo&&x<=hi?x:f;
  try {
    const s=JSON.parse(sessionStorage.getItem(prefKey));
    if(s&&typeof s==='object')preferences={
      translucency:numberIn(s.translucency,0,100,defaults.translucency),
      intensity:numberIn(s.intensity,35,145,defaults.intensity),
      reduce:s.reduce===true,follow:s.follow!==false
    };
  } catch (_) { /* prefer live visual state to unavailable storage */ }
  function applyAppearance(save=false) {
    const reduce=systemMotion.matches||preferences.reduce;
    for(const [key,value] of [['appearanceReduce',preferences.reduce],['appearanceFollow',preferences.follow],
                             ['appearanceIntensity',preferences.intensity]]){
      if(document.body.dataset[key]!==String(value))document.body.dataset[key]=String(value);
    }
    const alpha=String(.94-.87*preferences.translucency/100);
    if(document.body.style.getPropertyValue('--pearl-opacity')!==alpha)
      document.body.style.setProperty('--pearl-opacity',alpha);
    const noGlass=systemTransparency.matches||systemContrast.matches||
       !CSS.supports('backdrop-filter','blur(1px)')&&!CSS.supports('-webkit-backdrop-filter','blur(1px)');
    const cap=systemContrast.matches||!$('blackhole-canvas')||$('summon').dataset.orbReady!=='true';
    $('appearance-translucency').value=String(preferences.translucency);
    $('appearance-translucency').disabled=noGlass;
    $('appearance-translucency-value').value=preferences.translucency+'%';
    $('appearance-intensity').value=String(preferences.intensity);
    $('appearance-intensity').disabled=cap;
    $('appearance-intensity-value').value=preferences.intensity+'%';
    for(const id of ['translucency','intensity']){
      const el=$('appearance-'+id);
      const pc=(el.valueAsNumber-(+el.min))*100/((+el.max)-(+el.min));
      const fill=pc+'%';
      if(el.style.getPropertyValue('--range-fill')!==fill)el.style.setProperty('--range-fill',fill);
    }
    $('appearance-motion').checked=reduce;
    $('appearance-motion').disabled=systemMotion.matches;
    $('appearance-follow').checked=preferences.follow&&!reduce&&!cap;
    $('appearance-follow').disabled=reduce||cap;
    $('appearance-translucency-status').hidden=!noGlass;
    put('appearance-translucency-status','当前显示模式使用不透明背景。');
    $('appearance-intensity-status').hidden=!cap;
    put('appearance-intensity-status','当前浮球使用简洁图标，不显示实时光场。');
    put('appearance-motion-status',systemMotion.matches?'已遵守系统的减少动态效果。':'减少吸积盘动画和表情过渡。');
    put('appearance-follow-status',reduce?'减少动效时不跟随鼠标。':cap?'实时浮球未启用，暂不跟随。':'在助手窗口内靠近浮球时轻微转向。');
    if(save){
      try{sessionStorage.setItem(prefKey,JSON.stringify(preferences))}catch(_){ /* window stays live */ }
    }
  }
  function setAppearanceOpen(show,focus=true) {
    const settings=$('appearance-settings'), content=$('conversation-view');
    if(settings.hidden===!show)return;
    if(show&&split&&!$('panel').hidden)window.XukongTaskReview?.leaveDshPreview?.();
    invalidateDraftTransfer();
    approvalFocus=null;
    const scroll=$('panel-scroll');
    if(show)oldScroll=scroll.scrollTop;
    settings.hidden=!show;
    content.hidden=show;
    if(split){
      if(show){detailCardKey=null;paintBoundDetail();if(petView!=='settings')appearanceReturn=petView;petView='settings';}
      else if(petView==='settings')petView=appearanceReturn==='settings'?'detail':appearanceReturn;
      $('panel').dataset.petView=petView;
      $('task-list-view').hidden=petView!=='tasks';
    }
    $('appearance-open').setAttribute('aria-expanded',String(show));
    $('appearance-open').querySelector('span').textContent=show?'返回':'设置';
    scroll.scrollTop=show?0:oldScroll;
    if(show){applyAppearance();if(focus)$('appearance-title').focus({preventScroll:true});}
    else if(focus)$('appearance-open').focus({preventScroll:true});
  }
  $('appearance-open').onclick=e=>{
    if(e.isTrusted&&!$('appearance-open').hidden&&!$('panel').hidden)
      setAppearanceOpen($('appearance-settings').hidden);
  };
  $('appearance-done').onclick=e=>{if(e.isTrusted)setAppearanceOpen(false)};
  $('appearance-reset').onclick=e=>{
    if(!e.isTrusted)return;
    preferences={...defaults};applyAppearance(true);put('appearance-status','已恢复默认外观。');
  };
  for(const id of ['translucency','intensity','motion','follow']){
    const node=$('appearance-'+id);
    node.addEventListener(node.type==='range'?'input':'change',e=>{
      if(!e.isTrusted||node.disabled||$('appearance-settings').hidden)return;
      if(id==='motion')preferences.reduce=node.checked;
      else if(id==='follow')preferences.follow=node.checked;
      else preferences[id]=numberIn(node.valueAsNumber,+node.min,+node.max,defaults[id]);
      applyAppearance(true);
      if(id==='motion'||id==='follow')put('appearance-status','这次调整已立即生效。');
    });
  }
  for(const link of $('appearance-settings').querySelectorAll('[data-appearance-jump]')){
    link.onclick=e=>{
      if(!e.isTrusted)return;
      const dest=$(link.dataset.appearanceJump);
      if(!dest)return;
      dest.focus({preventScroll:true});
      dest.scrollIntoView({block:'nearest'});
    };
  }
  for(const m of [systemMotion,systemContrast,systemTransparency])m.addEventListener?.('change',()=>applyAppearance());
  new MutationObserver(()=>applyAppearance()).observe($('summon'),{attributes:true,attributeFilter:['data-orb-ready']});
  applyAppearance();
  window.addEventListener('resize',place);
  function prepareOrderNumber(candidateId) {
    if(typeof candidateId!=='string'||!/^(A-017|B-025|C-031|D-048|E-052|F-063)$/.test(candidateId))return null;
    const input=$('message'), life=composerLife, revision=composerRevision;
    const eligible=()=>!$('panel').hidden&&$('appearance-settings').hidden&&!document.hidden&&
      document.hasFocus()&&!input.readOnly&&!input.value&&!textAttempt&&!draftTransfer&&!composing&&
      !['awaiting_approval','acting','stopping','thinking'].includes(phase);
    if(!eligible())return null;
    let spent=false;
    return ()=>{
      if(spent||life!==composerLife||revision!==composerRevision||!eligible())return false;
      spent=true;
      if(split)showMode('keyboard',false);
      input.value=candidateId;
      composerEdited();
      input.focus();
      return true;
    };
  }
  window.XukongPet=Object.freeze({render,notify,noteRequest,prepareOrderNumber,refreshScopeBrief,
    observeHost:hostObservation, forgetObservation,
    open:()=>split?showMode('detail',false):panel(true),
    openTasks:()=>showMode('tasks'),openSettings:()=>showMode('settings'),
    close:()=>panel(false)});
  render({phase:'idle'});
  window.dispatchEvent(new Event('xukong-pet-ready'));
})();







