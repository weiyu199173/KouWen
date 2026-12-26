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
  let phase='idle', detail=phases.idle[1], taskId=null, decisionSent=false, target=null, reminderKey=null, reminderRef=null, snoozeAttempt=null, dismissAttempt=null, voiceActive=false, voiceDraft=null;
  let localReplyId=null, localReplyDraining=false, hermesDraining=false;
  let continuousCue='',continuousStandby=false,localRecognition=false,naturalRecognition=false,localCaption='';
  // The explicit ordinary cloud preview is not KWS standby. Its own
  // source proof must really be bound after the original quiet gate.
  const directOrdinaryMark=row=>Boolean(row&&(Object.hasOwn(row,'directOrdinaryAudio')||Object.hasOwn(row,'directOrdinaryAudioFixture')));
  const directOrdinaryMode=row=>Boolean(row&&row.mode==='chat'&&row.evidence==='ordered_pcm'&&
    row.kwsReady===false&&row.controlAuthorized===false&&
    (row.scope==='native_dsh'&&row.directOrdinaryAudio===true&&!Object.hasOwn(row,'directOrdinaryAudioFixture')||
     row.scope==='native_dsh_fixture'&&row.directOrdinaryAudioFixture===true&&!Object.hasOwn(row,'directOrdinaryAudio')));
  const directOrdinaryReady=row=>directOrdinaryMode(row)&&row.requested===true&&row.sourceOpened===true&&
    row.awake===true&&row.listening===true&&row.localDiagnostic?.ordinaryCaptureBound===true&&
    row.localDiagnostic.gatePending===false&&row.localDiagnostic.retireReason==null&&
    Number.isSafeInteger(row.remainingSeconds)&&row.remainingSeconds>0&&row.remainingSeconds<=(row.localDiagnostic.directProfile==='long'?60:30);
  function localRecognitionStage(row,voiceTeam=false,voiceScope=false){
    if(directOrdinaryMark(row)){
      if(!directOrdinaryMode(row))return null;
      if(row.status==='starting')return {chip:'正在开麦',guide:'正在打开本次直开麦克风。'};
      if(row.sourceOpened===true&&row.listening!==true){
        // Source stop is not a complete task. Only the original Host's
        // exact accepted/reply counts may label an actual answer.
        if(row.naturalAcceptedTurns===1&&row.naturalReplies===1)
          return {chip:'本次已答复',guide:'本次文字答复已收到，语音已结束。'};
        if(row.ordinaryTaskCaptureRelease==='known'&&row.naturalAcceptedTurns===1&&
           row.naturalReplies===0&&row.naturalFailures===0&&row.status==='delegated_text')
          return {chip:'麦已关·任务处理中',guide:'本次完整语段已交原DSH，麦克风已确认释放；Stop撤回本次文字任务。'};
        if(row.ordinaryTaskCaptureRelease==='pending'&&row.naturalAcceptedTurns===1&&row.status==='delegated_text')
          return {chip:'关麦待核实',guide:'正在确认麦克风释放，尚未发送本次DSH请求。'};
        if(row.naturalAcceptedTurns===0&&row.localFinals===0){
          const d=row.localDiagnostic;
          if(d?.directLaneRetireKind==='incomplete_after_prefix'&&d.incompleteReason==='too_long')
            return {chip:'本句过长·未提交',guide:'本次语段超过试验上限，未提交完整委托。'};
          if(['new_onset_after_prefix','new_onset_after_final'].includes(d?.directLaneRetireKind))
            return {chip:'语音分段·未提交',guide:'旧语段在本次识别完成前被新起声替换，未提交完整委托。'};
          if(d?.retireReason==='expired')return {chip:'时间已到·未提交',guide:'本次试验收音期限已到，未提交完整委托。'};
          if(['capture_failed','frame_stall'].includes(d?.retireReason))
            return {chip:'采音中断·未提交',guide:'本次未能继续核实收音，未提交完整委托。'};
          return {chip:'本次未完成',guide:'本次语音已结束，未提交完整委托；具体原因未核实。'};
        }
        return {chip:'本次语音已结束',guide:'委托结果以原任务详情为准，语音结束不表示任务完成。'};
      }
      if(row.sourceOpened===true&&row.awake!==true)return {chip:'本次已停止',guide:'不再提交新语段。'};
      if(row.sourceOpened===true){
        if(!directOrdinaryReady(row))return {chip:'麦已开·待就绪',guide:'请保持安静，等待声源就绪。'};
        if(row.status==='delegated_text')return {chip:'任务进行中',guide:'本次完整语句已绑定原DSH。'};
        if(row.status==='reply')return {chip:'本次已答复',guide:'本次直开仅允许一项文字委托。'};
        if(row.localDiagnostic.directProfile==='long'&&row.localDiagnostic.directFinalPublished===true)
          return {chip:'语音已收·处理中',guide:'已收本次完整语段，等待云端识别与原委托；麦克风仍开启，后续声音不形成语段、不上传，关麦可撤回。'};
        if(row.transcriptKind==='partial'&&typeof row.transcript==='string')return {chip:'临时转写',guide:'临时文字，尚未提交委托。'};
        if(row.status==='incomplete')return {chip:'本句未完成',guide:'未提交文字委托。'};
        if(row.status==='batch_exhausted')return {chip:'本批额度已到',guide:'不再提交新语段。'};
        return {chip:'正在聆听',guide:row.localDiagnostic.directProfile==='long'?'现在可以说一句自然语段，说完停顿约1.5秒。':'现在可以说一句话，说完停顿约1秒。'};
      }
      return {chip:'未开麦',guide:'请本人开启本次已确认的直开听写。'};
    }
    if(['native_dsh_team_fixture','native_dsh_scope_request_fixture'].includes(row?.scope)){
      const allowed=row.scope==='native_dsh_team_fixture'?voiceTeam:voiceScope;
      const exhausted=row.scope==='native_dsh_team_fixture'?row.teamBatchExhausted:row.scopeRequestBatchExhausted;
      if(!allowed||row.mode!=='chat'||row.evidence!=='ordered_pcm')return null;
      if(row.sourceOpened===true&&row.listening!==true)return {chip:'本次已结束',guide:'本机语音测试已结束。'};
      if(row.status==='starting')return {chip:'正在开麦',guide:'正在准备本机语音测试源。'};
      if(row.sourceOpened===true&&row.listening===true){
        if(!row.awake)return exhausted===true?{chip:'本批额度已到',guide:'保留本机待命，不再发送 DSH。'}:{chip:'本机待命',guide:'等待本地唤醒。'};
        return row.status==='delegated_text'?{chip:'任务进行中',guide:'同一 DSH 委托正在处理；仍可改口。'}:
          row.status==='batch_exhausted'?{chip:'本批额度已到',guide:'新语句未提交。'}:{chip:'正在聆听',guide:'可接续本机自然语句。'};
      }
      return null;
    }
    if(!['local_recognition','native_dsh','native_dsh_fixture'].includes(row?.scope)||row.mode!=='chat'||row.evidence!=='ordered_pcm')return null;
    const d=row.localDiagnostic, count=n=>Number.isSafeInteger(n)&&n>=0&&n<100000;
    if(!d||!['validFrames','voicedFrames','quietFrames','decodeStarted','decodeAccepted','segments','maxConsecutiveQuiet','onsets','incompleteCount'].every(k=>count(d[k]))||
       typeof d.gatePending!=='boolean')return null;
    const rejected={short:'本句太短',too_long:'本句过长',empty:'未识别到文字',invalid_text:'文字结果未通过核验',decode_failed:'本机识别失败',no_wake:'未核实唤醒'};
    let chip='未开麦', guide='本机连续识别：请本人开麦一次。';
    if(row.sourceOpened===true&&row.listening!==true){
      const endings={capture_failed:'本机录音或读取未通过核验。',frame_stall:'没有继续收到有效音帧。',release_unknown:'麦克风释放未核实。',decoder_backlog:'本机识别积压，已停止。',callback_rejected:'本机语段归属未通过核验。',callback_failed:'本机语段处理失败。',expired:'本次测试时间已到。',withdrawn:'本次已关闭。'};
      chip='本次已结束';guide=(endings[d.retireReason]||'本机识别测试已结束。')+(row.localFinals>0?'':' 未取得完整语句。');
    }else if(row.status==='starting'){
      chip='正在开麦';guide='正在打开本机麦克风。';
    }else if(row.sourceOpened===true&&row.awake!==true){
      chip=d.gatePending?'待命·等安静':'本机待命';guide=row.kwsReady?'待命：请说本地唤醒词。':'等待本机注意力。';
    }else if(row.sourceOpened===true){
      if(row.status==='batch_exhausted'){chip='本批额度已到';guide='本次仍保留本机待命，不再发送 DSH。';}
      else if(d.validFrames===0){chip='麦已开·等音帧';guide='麦克风已打开，等待有效音帧。';}
      else if(d.gatePending){chip='麦已开·等安静';guide='麦克风已打开，请先保持约1秒安静，等待可说话。';}
      else if(row.status==='local_text'){chip='识别完成';guide='本机识别完成，可继续说下一句。';}
      else if(row.status==='delegated_text'||row.status==='proposal'){chip='任务进行中';guide='同一 DSH 委托正在处理；仍可改口。';}
      else if(d.decodeActive===true&&row.status!=='incomplete'){chip='本机识别中';guide='已收到完整片段，正在本机识别。';}
      else if(row.status==='incomplete'){chip='本句未完成';guide=(rejected[d.incompleteReason]||'本句未完成')+'；可继续说。';}
      else if(d.readerStage==='speech'||d.readerStage==='waiting_tail'){chip='正在聆听';guide='已收到有声片段，等待说完及短暂停顿。';}
      else{chip='正在聆听';guide='现在可以说话。说完停顿约1秒。';}
    }else if(['withdrawn','source_retired','expired','unconfirmed','owner_changed'].includes(row.status)){
      chip='本次未完成';guide='本机麦克风未确认打开或本次已撤回。';
    }
    // Content-free aggregates remain in the diagnostic snapshot/exit receipt;
    // ordinary speech bubbles never display them.
    return {chip,guide};
  }
  function continuousProjection(row,voiceTeam=false,voiceScope=false){
    if(directOrdinaryMark(row)){
      if(!directOrdinaryMode(row))return '';
      const state=localRecognitionStage(row);
      return (row.scope==='native_dsh'?'本次普通云端直开':'本机虚构直开演练')+' · 仅本次批准的音频与文字，无电脑操作 · '+state.guide;
    }
    if(row?.scope==='native_dsh_team_fixture'&&(!voiceTeam||row.mode!=='chat'||row.evidence!=='ordered_pcm'))return '';
    if(row?.scope==='native_dsh_scope_request_fixture'&&(!voiceScope||row.mode!=='chat'||row.evidence!=='ordered_pcm'))return '';
    if(!['local_fixture','local_recognition','native_dsh','native_dsh_fixture','native_dsh_team_fixture','native_dsh_scope_request_fixture'].includes(row?.scope)||!['chat','control'].includes(row.mode)||
       !Number.isSafeInteger(row.remainingSeconds)||row.remainingSeconds<0||row.remainingSeconds>180)return '';
    const cues={waiting_mic:'尚未授权开启待命',starting:'正在准备本机麦克风',standby:'本机待命，说「你好，叩问」或「叩问，帮我」，也可点球接续',
      listening:'已唤醒，可接续自然语句',speech_onset:'新起声，先阻断旧委托',speech_paused:'旧委托已暂停，等待完整语句',local_text:'本机识别已完成，仍可接续下一句',
      delegated_text:'本机已绑定文字模型轮次，未执行电脑操作',proposal:'收到DSH语音意图候选，未执行或授权',reply:'收到DSH语音文字答复，未执行电脑操作',clarify:'意图或范围不足，未继续',
      batch_exhausted:'本次 DSH 语音额度已到，未提交新语句',incomplete:'本句不完整，旧委托不自动恢复',pause_unconfirmed:'旧委托暂停未核实，未继续',
      stopped:'已提交本机停止，旧已送达内容仍需核对',stop_unconfirmed:'未确认停止，已阻断新动作',
      withdrawn:'本次语音操控已关闭并撤回本次权限',source_retired:'本次声源已退役',owner_changed:'本机归属已变，待命结束',
      expired:'本次待命期限已到',unconfirmed:'待命或任务未核实'};
    if(!Object.hasOwn(cues,row.status))return '';
    const local=row.scope==='local_recognition'&&row.mode==='chat'&&row.evidence==='ordered_pcm';
    const localCues={speech_onset:'听取本机语句，等待完整结束',speech_paused:'正在等待完整本地语句',
      incomplete:'本句未完成或无有效文字，仍可继续说',withdrawn:'本次本地识别已停止，未发模型'};
    const guide=row.status==='standby'&&row.kwsReady===false?'未配置唤醒模型；点球一次备用注意力':
      (local&&Object.hasOwn(localCues,row.status)?localCues[row.status]:cues[row.status]);
    const state=local?localRecognitionStage(row):null;
    return (local?'本地连续语音识别/待命验证':row.scope==='native_dsh'?'原生 DSH 语音委托':['native_dsh_fixture','native_dsh_team_fixture','native_dsh_scope_request_fixture'].includes(row.scope)?'原生 DSH 本机回环':row.mode==='chat'?'本机语音对话演练':'本机语音操控演练')+
      (row.scope==='native_dsh'?' · 仅已授权的文字与公开信息工具，无电脑操作 · ':' · 不启真实模型或操作 · ')+(state?state.guide:guide)+(row.remainingSeconds?'（'+row.remainingSeconds+'秒）':'');
  }
  let dshTask=null, composerDsh=null, composerDshBound=false, composerVoice=null, composerDraftDsh=null, dshStopPress=null;
  const dshWitness=value=>value&&typeof value.taskId==='string'&&/^[a-f0-9]{32}$/.test(value.taskId)&&
    Number.isSafeInteger(value.revision)&&value.revision>0?Object.freeze({taskId:value.taskId,revision:value.revision}):null;
  const sameDsh=(a,b)=>Boolean(a&&b&&a.taskId===b.taskId&&a.revision===b.revision);
  let acceptedDsh=null, readyDsh=null, nativeDshTextOnly=false, nativeDshFixture=false, nativeDshTeam=false, nativeDshVoiceTeam=false;
  let nativeTextFact=null, nativeTextSummary=null, pendingTextBrief=null, nativeTextHigh=0;
  let officialTaskNavigation=null,parallelNavigation=[],taskNavigationAttempt=null,taskNavigationFailure=null,clarificationReading=null;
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
  const voiceTeamNotice='本机虚构语音回环；仅文字与获准官方内部任务/子会话，不连真实模型、无屏幕或电脑操作。';
  function textOnlyMode(enabled,receiver,teamMode,voiceTeam=false){
    const fixture=enabled&&receiver==='local_fixture',team=enabled&&['local_fixture','deepseek'].includes(receiver)&&teamMode===true;
    voiceTeam=voiceTeam&&team&&fixture;
    $('message').setAttribute('placeholder',plainRealMode&&enabled&&receiver==='deepseek'&&!team?
      pairedTextPrompt():
      enabled?(voiceTeam?'DSH 本机语音虚构演练':team?(fixture?'DSH 本机团队虚构演练':'DSH 本轮已授权团队目标'):fixture?'DSH 本机虚构测试文字':'DSH 文字（发送至 DeepSeek）'):'想让我帮你做什么？');
    const note=officialOrdinaryInput!==null&&plainRealMode?(independentRootMode?'叩问先理解你的话，再按需安排工作。':'普通聊天与联网使用官方 DSH 已配置能力。'):officialTextPreview!==null&&plainRealMode?
      '本轮仅可直接提交一条文字给已登录的官方 DSH，最多1024输出 token（不是费用硬上限）；不录音、不看屏、不操作电脑。':
      voiceTeam?voiceTeamNotice:team?(fixture?teamNotice:teamCloudNotice):fixture?fixtureNotice:textOnlyNotice;
    $('message').setAttribute('title',enabled?note:'');
    $('message').setAttribute('maxlength',String(officialTextPreview!==null?1992:2000));
    if(enabled===nativeDshTextOnly&&fixture===nativeDshFixture&&team===nativeDshTeam&&voiceTeam===nativeDshVoiceTeam)return;
    nativeDshTextOnly=enabled;nativeDshFixture=fixture;nativeDshTeam=team;nativeDshVoiceTeam=voiceTeam;
    const field=$('composer-status');
    if(enabled&&(!field.textContent||[textOnlyNotice,fixtureNotice,teamNotice,teamCloudNotice,voiceTeamNotice].includes(field.textContent)))put('composer-status',note);
    else if(!enabled&&[textOnlyNotice,fixtureNotice,teamNotice,teamCloudNotice,voiceTeamNotice].includes(field.textContent))put('composer-status','');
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
  let desktopPermission=null,ownWorkStatus='',independentRootMode=false,plainRealMode=false, plainVoiceMode=false, plainTerminalReply=false, plainTextView=null, officialTextPreview=null, officialOrdinaryInput=null, ordinaryUnknown=null, hostObservationCurrent=false;
  let jointPreview=null, officialVoiceGate=null, officialMicOpening=null, officialMicUnconfirmed=null, officialMicHint='';
  // Ordinary microphone transitions use the already present orb label.
  // Never reserve an additional glass card for a successful close/readiness.
  let ordinaryMicClosedUntil=0, ordinaryPriorMicStage=null;
  let jointMemory=null, memoryAttempt=null;
  const memorySpent=new Set();
  const memoryRanks={waiting_owner:0,ready_remember:1,remembering:2,ready_find:3,finding:4,complete:5,unknown:6,closed:7};
  const memoryLabels={waiting_owner:'等待记忆入口',ready_remember:'记住一条新事实',remembering:'正在记住',ready_find:'已记住，可查找',
    finding:'正在查找',complete:'已找回这条新记忆',unknown:'记忆状态待核对',closed:'本轮记忆已结束'};
  const memoryAvailable=()=>jointPreview?.phase==='text'&&jointMemory?.available===true&&!memoryAttempt&&
    ['ready_remember','ready_find'].includes(jointMemory.state)&&!memorySpent.has(jointMemory.state);
  const memoryBusy=()=>memoryAttempt!==null||['remembering','finding'].includes(jointMemory?.state)||
    jointMemory?.available===true&&memorySpent.has(jointMemory.state);
  function checkedMemoryFact(s){
    const m=s.officialJointMemory;
    if(!jointPreview||!m||typeof m!=='object'||Object.keys(m).length!==2||
      !Object.hasOwn(memoryRanks,m.state)||typeof m.available!=='boolean'||
      m.available!==['ready_remember','ready_find'].includes(m.state))return null;
    return m;
  }
  const jointVoiceWait={waiting_text:'先完成本轮文字',waiting_voice:'语音准备中',closed:'本轮语音已结束'};
  const captureReasonText={expired:'语音许可已结束',withdrawn:'语音已撤回',unavailable:'语音暂不可用',
    released:'本句已收',releasing:'正在关麦',in_use:'麦克风使用中',unknown:'语音可用性待确认'};
  function jointFact(s){
    const j=s.officialJointPreview;
    return window.XukongTaskBriefing?.plainRealText?.(s)===true&&j&&typeof j==='object'&&
      ['text','voice','closed'].includes(j.phase)&&['waiting_text','waiting_voice','ready','active','closed'].includes(j.voiceState)&&
      typeof j.textAvailable==='boolean'&&typeof j.voiceAvailable==='boolean'?j:null;
  }
  function inputHint(){
    if(officialOrdinaryInput!==null&&!officialOrdinaryInput.connected)return '连接待确认';
    if(!(plainVoiceMode||jointPreview))return '';
    if(jointMemory&&jointPreview?.phase==='text'){
      const label=jointMemory.state==='waiting_owner'&&jointPreview.textAvailable===true?null:memoryLabels[jointMemory.state];
      if(memoryAttempt)return memoryAttempt.state==='ready_remember'?'正在记住':'正在查找';
      if(jointMemory.available&&memorySpent.has(jointMemory.state))return '记忆状态待核对';
      if(label&&jointMemory.state!=='complete')return label;
      if(label&&jointMemory.state==='complete'&&!shortcuts)return label;
    }
    if(officialMicOpening)return '正在开麦';
    if(officialMicHint)return officialMicHint;
    if(!shortcuts)return '';
    if(jointPreview?.reason==='expired')return '本轮许可已结束';
    if(officialVoiceGate==='ready'&&micChoice?.enabled===true)return '点麦后自然说一句';
    if(jointPreview&&jointVoiceWait[jointPreview.voiceState]&&jointPreview.voiceState!=='closed')return jointVoiceWait[jointPreview.voiceState];
    return captureReasonText[officialVoiceGate]||jointVoiceWait[jointPreview?.voiceState]||'';
  }
  // Purely local presentation for this authenticated native page. In
  // P7 a one-text Host's allowance only goes from unused to unavailable;
  // neither a transport reconnect nor an older poll constitutes a new
  // paired launch. A new page/Host has a fresh instance of these variables.
  let pairedTextDisposition=null;
  const pairedTextUnavailable=()=>officialTextPreview===false||pairedTextDisposition!==null;
  const ordinarySendBlocked=()=>officialOrdinaryInput!==null&&(!officialOrdinaryInput.available||
    ordinaryUnknown!==null&&ordinaryUnknown===$('message').value.trim());
  function pairedTextPrompt(){
    if(officialOrdinaryInput!==null)return '输入内容';
    if(memoryAvailable())return jointMemory.state==='ready_remember'?'记住：一条新事实':'查找：刚才的事实';
    if(pairedTextDisposition==='unconfirmed')return '提交状态待核对';
    if(pairedTextDisposition==='accepted')return '本轮试验已使用';
    return pairedTextUnavailable()?'本轮不可再提交':'输入内容';
  }
  function paintPairedTextAvailability(){
    if(officialTextPreview===null&&pairedTextDisposition===null&&officialOrdinaryInput===null)return;
    if(plainRealMode)$('message').setAttribute('placeholder',pairedTextPrompt());
    const label=memoryAvailable()?(jointMemory.state==='ready_remember'?'保存新事实':'查找本次新事实'):
      pairedTextDisposition==='unconfirmed'?'提交状态待核对，请不要重复发送':
      pairedTextUnavailable()?'本轮不可再提交':'发送指令';
    $('send').setAttribute('aria-label',label);
    $('send').setAttribute('title',officialOrdinaryInput!==null?'发送继续当前会话；Ctrl+Enter 新会话':label);
  }
  let appearanceReturn='detail';
  const briefModel=split?window.XukongTaskBriefing?.create({ttl:8000,manualAdmission:true}):null;
  let listSignature='', queuedBriefs=0, shownTask=null, observationSequence=0;
  const briefNodes=new Map();
  let briefFrame=null;
  let detailCardKey=null, detailEvidence=null, teamDetailSignature='';
  let sdkDetailSeen=null,sdkDetailStopVeto=null,sdkDetailIdentity='',sdkDetailSignature='';
  let persistedHistory=null,historySelected=null,historyPage=null,historyRequest=null,historyNote='';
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
    // A voice root with no actual child/task is a plain DSH text turn,
    // not a team detail with invented empty agent/task rows.
    if(team?.source==='dsh_voice_team_fixture'&&!team.children.length&&!team.teamTasks.length)team=null;
    const signature=team?JSON.stringify([team,card?.childId||null,card?.teamTaskId||null,card?.teamTaskRevision||null]):'';
    if(!team){
      panel.hidden=true;
      if(teamDetailSignature){$('team-child-list').replaceChildren();$('team-task-list').replaceChildren();
        put('team-root-state','');put('team-event-scope','');$('team-event-scope').hidden=true;}
      teamDetailSignature='';return;
    }
    panel.hidden=false;if(teamDetailSignature===signature)return;teamDetailSignature=signature;
    put('team-root-state',(team.source==='deepseek_team'?'本轮 DeepSeek 文字 · ':'仅本机虚构收件器 · ')+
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
  // Reuse the exact current Host observation, itself fed by the one
  // official SDK input's matched durable inbox receipt. Host sequence
  // is local display order, NOT the native Session's raw event number.
  const sdkObservedNames=Object.freeze({
    accepted:['本机已接纳委托','叩问本机记录任务；尚不是 SDK 收件。'],
    handoff:['本机已交接','已写入原 DSH 私有管道；不是模型服务收件。'],
    sdk_received:['官方 SDK 已收件','同一输入的官方会话队列事件；不是远端收件。'],
    model_step:['官方 SDK 开始模型步骤','已见实际 SDK 步骤；不证明外部请求已送达。'],
    text_formed:['官方 SDK 形成公开文字','等待叩问核对完整回执。'],
    reply:['本机核对答复已返回','真实本轮文字结果；不证明外部操作。'],
    failed:['本轮未取得完整答复','已知本机未得到完整结果；不自动重试。']
  });
  function sdkProgressDetail(s,f){
    const receiver=s?.dshTextReceiver;
    if(!f?.events||!['deepseek','local_fixture'].includes(receiver)||f.turn<nativeTextHigh||sameDsh(f,sdkDetailStopVeto))return null;
    // Ignore a late or contradictory snapshot of the same local turn.
    // Missing evidence disappears; do not cache old progress as live.
    if(sdkDetailSeen){
      if(f.turn<sdkDetailSeen.turn||f.turn===sdkDetailSeen.turn&&
         (!sameTextTurn(f,sdkDetailSeen)||receiver!==sdkDetailSeen.receiver||
          f.events.length<sdkDetailSeen.events.length||sdkDetailSeen.events.some((e,i)=>f.events[i]?.stage!==e.stage)))return null;
    }
    const fact={taskId:f.taskId,revision:f.revision,turn:f.turn,status:f.status,receiver,
      events:f.events.map(e=>({sequence:e.sequence,stage:e.stage}))};
    sdkDetailSeen=fact;
    return fact;
  }
  function paintSdkProgress(proof){
    const panel=$('dsh-sdk-observation');
    if(!panel)return;
    const identity=proof?JSON.stringify([proof.taskId,proof.revision,proof.turn,proof.receiver]):'';
    if(sdkDetailIdentity!==identity){panel.open=false;sdkDetailIdentity=identity;}
    const signature=proof?JSON.stringify([identity,proof.status,proof.events]):'';
    panel.hidden=!proof;
    if(signature===sdkDetailSignature)return;
    sdkDetailSignature=signature;
    const rows=$('dsh-sdk-observation-events');
    if(!proof){
      put('dsh-sdk-observation-title','DSH 实际进度');put('dsh-sdk-observation-scope','');
      put('dsh-sdk-observation-limit','');rows.replaceChildren();return;
    }
    const names=proof.events.map(e=>e.stage);
    const last=sdkObservedNames[names.at(-1)][0];
    put('dsh-sdk-observation-title','DSH 实际进度 · '+last);
    put('dsh-sdk-observation-scope',(proof.receiver==='local_fixture'?'本机虚构回环 · ':'已配置的官方 DSH SDK 入口 · ')+
      '本机任务修订 '+proof.revision+'，本机轮次 '+proof.turn+'。以下为实际已观察阶段（非 SDK 原始事件编号）。');
    rows.replaceChildren(...proof.events.map(e=>{
      const row=document.createElement('li'),[label,detail]=sdkObservedNames[e.stage];
      row.textContent=label+'：'+detail;return row;
    }));
    const absent=[];
    if(!names.includes('sdk_received'))absent.push('官方 SDK 收件');
    if(!names.includes('model_step'))absent.push('模型步骤');
    if(!names.includes('text_formed'))absent.push('公开文字');
    put('dsh-sdk-observation-limit',(absent.length?'当前未观察到：'+absent.join('、')+'。':'')+
      '未观察不代表该事件在远端未发生；模型尝试、验证回执以另列可信计数为准。实际子智能体仅在原团队详情中显示。');
  }
  function naturalBudgetDetail(s,f){
    const n=window.XukongTaskBriefing?.naturalTextFact?.(s,f),v=s?.continuousVoice,b=s?.dshNaturalBudget;
    const liveCapture=v?.listening===true&&Number.isSafeInteger(v.remainingSeconds)&&v.remainingSeconds>0;
    const d=v?.localDiagnostic, mic=s?.voice;
    // A positively released *long direct* source can still own exactly its
    // already accepted DSH text task. Don't present that as microphone
    // listening or broaden old/unknown voice scopes. Original exact usage
    // proof below still binds the same current task and ordinal.
    const releasedDirect=n&&!n.fixture&&directOrdinaryMode(v)&&v.directOrdinaryAudio===true&&v.ordinaryTaskCaptureRelease==='known'&&
      v.naturalAcceptedTurns===1&&['delegated_text','reply'].includes(v.status)&&v.listening===false&&v.awake===false&&v.remainingSeconds===0&&
      d?.directProfile==='long'&&d.retireReason==='complete_released'&&d.directLaneRetireKind==='normal_release'&&
      d.directFinalPublished===true&&d.directFinalTaken===true&&d.ordinaryCaptureBound===false&&
      mic?.available===true&&mic.active===false&&mic.stage==='off'&&positiveInteger(mic.captureRevision);
    if(!n||v.requested!==true||v.sourceOpened!==true||!(liveCapture||releasedDirect)||n.turn<nativeTextHigh||sameDsh(n,sdkDetailStopVeto))return null;
    const unknown={...f,config:'本次模型配置与请求额度暂不可核对。',counts:'未核对不等于零次请求。'};
    const fields=['taskId','revision','turn','model','maxOutputTokens','reasoning','service','maxTurns','boundTurns','acceptedTurns',
      'maxMessages','maxSearch','messagesAttempted','messagesValidated','searchAttempted','searchValidated'];
    const bounded=(x,max)=>Number.isSafeInteger(x)&&x>=0&&x<=max;
    if(!b||!sameTextTurn(b,n)||Object.keys(b).length!==fields.length||
       !fields.every(k=>Object.hasOwn(b,k))||b.service!==(n.fixture?'fixture':'real')||
       b.model!=='deepseek-flash'||b.maxOutputTokens!==1024||b.reasoning!=='off'||
       !bounded(b.maxTurns,3)||b.maxTurns<1||!bounded(b.boundTurns,b.maxTurns)||b.boundTurns<1||
       !bounded(b.acceptedTurns,b.maxTurns)||b.acceptedTurns<b.boundTurns||v.naturalAcceptedTurns!==b.acceptedTurns||
       b.maxMessages!==2*b.maxTurns||![0,b.maxTurns].includes(b.maxSearch)||
       !bounded(b.messagesAttempted,Math.min(b.maxMessages,2*b.boundTurns))||
       !bounded(b.messagesValidated,b.messagesAttempted)||!bounded(b.searchAttempted,Math.min(b.maxSearch,b.boundTurns))||
       !bounded(b.searchValidated,b.searchAttempted))return unknown;
    return {...f,config:(n.fixture?'本机虚构回环配置（不接真实模型或计费）：':'本次获准配置：')+
      b.model+' · 每次最多 '+b.maxOutputTokens+' 输出 token · 深度思考关闭',
      counts:'本批累计（非该任务单独耗费）：已接纳完整委托 '+b.acceptedTurns+'/'+b.maxTurns+'；'+
      '已绑定模型轮次 '+b.boundTurns+'/'+b.maxTurns+'；模型请求尝试 '+b.messagesAttempted+'/'+b.maxMessages+
      '，本机已验证回执 '+b.messagesValidated+'；'+(b.maxSearch?'公开搜索尝试 '+b.searchAttempted+'/'+b.maxSearch+
      '，本机已验证回执 '+b.searchValidated:'未获准公开搜索')+'。尝试可能未送达；回执不代表任务完成、外部效果或实际费用。'};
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
            (!proof.scopeFixture||!['text-reply','text-scope-observe','text-scope-operate'].includes(card.status)||
              card.status===(proof.scopeNeed?'text-scope-'+proof.scopeNeed:'text-reply'))&&
            (!card.team||card.teamSource===proof.teamSource&&(card.eventSeq<=2||proof.team||card.status==='team-host-failed'))?'current':'dsh-summary';
          if(owner==='dsh-summary')text=briefTitle(card)+'：'+card.summary+'。下方只显示本次委托核对；对应完整对话当前不可核对。';
        }else if(card.kind==='local'&&card.taskId===proof.local)owner='current';
      }
    }
    const leftReview=$('panel').dataset.detailOwner!=='stale'&&owner==='stale'&&!$('panel').hidden;
    $('panel').dataset.detailOwner=owner;
    if(leftReview)window.XukongTaskReview?.leaveDshPreview?.();
    $('task-bound-summary').hidden=owner==='current';
    put('task-bound-summary',owner==='current'?'':text);
    paintTeamDetail(owner==='current'&&proof?.team&&(!card||card.team&&card.teamSource===proof.team.source&&sameTextTurn(card,proof.team))?proof.team:null,card);
    paintSdkProgress(!plainRealMode&&owner==='current'&&petView==='detail'&&!$('panel').hidden&&proof?.sdkObservation&&!sameDsh(proof.sdkObservation,sdkDetailStopVeto)&&
      (!card||sameTextTurn(card,proof.sdkObservation))?proof.sdkObservation:null);
    const meter=$('natural-budget-detail');
    if(meter){
      const budget=owner==='current'&&petView==='detail'&&!$('panel').hidden&&proof?.budget&&!sameDsh(proof.budget,sdkDetailStopVeto)&&
        (!card||sameTextTurn(card,proof.budget))?proof.budget:null;
      meter.hidden=!budget;
      put('natural-budget-config',budget?budget.config:'');
      put('natural-budget-counts',budget?budget.counts:'');
    }
  }
  function observeDetailEvidence(s){
    if(!split)return;
    const dsh=dshWitness(s.dshTask);
    const textTurn=window.XukongTaskBriefing?.textFact(s);
    const team=window.XukongTaskBriefing?.teamFact(s);
    const unconfirmedVoiceReply=Object.hasOwn(s,'dshNaturalTeamFixture')&&textTurn?.status==='reply'&&!team;
    const scopeFixture=Object.hasOwn(s,'dshNaturalScopeRequestFixture');
    const scopeRequest=scopeFixture?window.XukongTaskBriefing?.scopeRequestFact?.(s):null;
    const dshText=s.dshTextOnly===true?!!textTurn&&!unconfirmedVoiceReply&&(!scopeFixture||!!scopeRequest):
      !!dsh&&s.replySource==='dsh_text_reply'&&s.phase==='done'&&s.receiptCurrent===false;
    const local=typeof s.taskId==='string'?s.taskId:
      s.receiptCurrent===true&&typeof s.receipt?.taskId==='string'?s.receipt.taskId:null;
    const budget=dshText?naturalBudgetDetail(s,textTurn):null;
    const sdkObservation=dshText?sdkProgressDetail(s,textTurn):null;
    detailEvidence={dsh,dshText,local,textTurn,team,budget,sdkObservation,scopeFixture,scopeNeed:scopeRequest?.need,teamSource:window.XukongTaskBriefing?.expectedTeamSource?.(s)};
    paintBoundDetail();
  }
  function syncShortcuts(){
    if(!split)return;
    $('pet-keyboard').hidden=!shortcuts||localRecognition||naturalRecognition&&!plainVoiceMode;
    const keyboardBlocked=plainVoiceMode||plainRealMode&&pairedTextUnavailable()&&!memoryAvailable();
    const keyboardLabel=keyboardBlocked?(plainVoiceMode?(jointPreview?'本轮文字已用':'本轮仅语音'):pairedTextPrompt()):'键盘输入';
    $('pet-keyboard').disabled=keyboardBlocked;
    $('pet-keyboard').setAttribute('aria-disabled',String(keyboardBlocked));
    $('pet-keyboard').setAttribute('aria-label',keyboardLabel);
    $('pet-keyboard').setAttribute('title',keyboardLabel);
    $('pet-keyboard').setAttribute('aria-expanded',String(petView==='keyboard'&&!$('panel').hidden));
    if(officialOrdinaryInput!==null&&!officialOrdinaryInput.voiceAvailable){
      micChoice=null;$('voice').disabled=true;paintMicGlyph('unavailable','普通语音尚未接入');
    }
    const micSafety=voiceActive||dockVoice?.canMute===true||['关麦中','关麦待核实'].includes(dockVoice?.chip);
    $('voice').hidden=plainRealMode?!shortcuts&&!micSafety:!shortcuts&&!voiceActive&&!dockVoice;
    const quickbar=$('pet-quickbar');
    if(quickbar)quickbar.dataset.open=String(plainRealMode&&(!$('pet-keyboard').hidden||!$('voice').hidden));
    // The original official workbench remains the task home, but its
    // shortcut is removed from the ball. Legacy fixture task controls
    // retain their own behavior; safety Stop remains independent.
    $('pet-tasks').hidden=localRecognition||plainRealMode||!shortcuts&&!queuedBriefs&&!stopVisible;
    $('stop').hidden=!stopVisible;
    const tasks=$('pet-tasks');
    tasks.setAttribute('aria-label','任务面板');tasks.setAttribute('title','任务面板');
    put('pet-task-count',plainRealMode?'':(queuedBriefs?('任务 '+queuedBriefs):'任务'));
    if($('summon').setAttribute)$('summon').setAttribute('aria-expanded',String(shortcuts||!$('panel').hidden));
    $('voice-card').hidden=(!$('panel').hidden&&petView==='detail')||(!$('voice-card-text').textContent);
  }
  function paintVoiceCard(){
    if(!split)return;
    const voiceText=$('voice-status').hidden?'':$('voice-status').textContent;
    const muted=dockVoice&&dockMuteRevision!==null&&dockVoice.revision<=dockMuteRevision||micPending?.enabled===false;
    const caption=localRecognition||naturalRecognition?muted?'':localCaption:null;
    const enlarged=Boolean(caption&&dockVoice?.caption===true);
    const card=$('voice-card');
    if(card.dataset.localCaption!==String(enlarged))card.dataset.localCaption=String(enlarged);
    put('voice-card-text',caption!==null?caption:[continuousCue,voiceText||$('notice').textContent].filter(Boolean).join(' '));
    syncShortcuts();
  }
  function showMode(mode,focus=true){
    if(!split){panel(true,focus);return;}
    if(plainRealMode&&(mode==='tasks'||mode==='detail')){
      if(!$('panel').hidden&&(petView==='tasks'||petView==='detail'))panel(false,false);
      return;
    }
    if(mode==='keyboard'&&(plainVoiceMode||plainRealMode&&pairedTextUnavailable()&&!memoryAvailable()))return;
    if(mode==='settings'&&['awaiting_approval','stopping'].includes(phase)){mode='detail';}
    detailCardKey=null;paintBoundDetail();
    const old=petView;
    // Opening the text-only editor dismisses only a previous optional
    // "mic not configured" hint. A fresh mic click still shows it, and
    // no real active / closing / unknown microphone warning is hidden.
    if(plainRealMode&&mode==='keyboard'&&micConfigured===false&&showMicUnavailable&&
       $('voice-status').textContent===micUnavailableHint){
      showMicUnavailable=false;put('voice-status','');$('voice-feedback').hidden=$('voice-status').hidden=true;
    }
    if(old!==mode){
      if(old==='tasks')clearHistoryPage();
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
  const briefGoal=c=>c.current&&sameTextTurn(c,nativeTextSummary)?nativeTextSummary.summary:'';
  const briefTitle=c=>c.title+(briefGoal(c)?' · '+briefGoal(c):'')+' · 本窗 '+c.ordinal+(c.revision===null?'':' / 修订 '+c.revision);
  const bubbleTitle=c=>c.status.startsWith('natural-')?
    c.title+(briefGoal(c)?'：'+briefGoal(c):''):briefTitle(c);
  function bubbleSummary(c){
    if(c?.current&&c.ordinaryDshCompletion&&taskNavigationFailure?.key===c.key&&
      sameTextTurn(taskNavigationFailure.witness,c))
      return c.summary+' · 未确认打开，请重试';
    if(c.parallelTask===true||c.kind==='conversation'||c.kind==='root-work'||c.visualOutcome===true||c.ordinaryDshCompletion===true)return c.summary;
    if(c.plainText){
      if(c.status==='text-reply')return c.current&&sameTextTurn(c,plainTextView)?
        plainTextView.preview||'答复已完成。':'答复已完成。';
      if(c.status==='text-failed')return '这次没有取得完整答复，可能已发送。';
      if(c.status==='paused'||c.status==='revoked')return '已结束本次等待，已发送的请求可能仍在处理。';
      const waiting=c.current&&sameTextTurn(c,plainTextView)&&plainTextView.status==='waiting'&&!sameDsh(c,sdkDetailStopVeto);
      if(c.status==='text-preparing')return waiting&&plainTextView.preparing?'正在准备答复…':'已开始准备答复。';
      if(c.status==='text-wait')return waiting&&!plainTextView.preparing?'正在处理你的问题…':'已收到你的问题。';
      return '正在处理你的问题…';
    }
    // These few literal characters are ephemeral current detail text. They
    // do not become a persistent or old brief record, task history, or a
    // claim of an externally verified outcome.
    const preview=briefGoal(c)&&nativeTextSummary?.natural===true?nativeTextSummary.preview:'';
    if(preview&&c.status==='natural-text')return preview;
    if(preview&&c.status==='natural-search')return (c.title.startsWith('本机测试')?'本机虚构整理，结论待核对：':'整理，结论待核对：')+preview;
    return c.summary;
  }
  const sameHistoryRecord=(a,b)=>a?.kind==='dsh'&&a.taskId===b.taskId&&a.revision===b.revision&&a.turn===b.turn&&
    (a.teamSource??null)===(b.kind==='team'?b.teamSource||(b.receiver==='local_fixture'?'dsh_local_fixture':'deepseek_team'):null);
  const shownHistory=()=>historyPage||persistedHistory;
  const historyPaneOpen=()=>split&&petView==='tasks'&&!$('panel').hidden&&!document.hidden;
  function clearHistoryPage(note=''){
    const changed=historyPage!==null||historyRequest!==null||historySelected!==null||historyNote!==note;
    historyPage=historyRequest=historySelected=null;historyNote=note;
    if(changed&&split){
      listSignature='';$('task-history-detail').hidden=true;put('task-history-detail','');
    }
  }
  function olderHistory(){
    const current=shownHistory(),button=$('task-history-more');
    if(!historyPaneOpen()||!document.hasFocus()||historyRequest||!current?.cursor||!current.hasMore||
       current.scope!==persistedHistory?.scope||!current.records.length||!button||button.disabled)return;
    const request=historyRequest={scope:current.scope,cursor:current.cursor,anchor:current.records.at(-1).ordinal};
    historySelected=null;historyNote='正在核对更早本机记录。';$('task-history-detail').hidden=true;put('task-history-detail','');paintBriefs();
    const finish=(outcome,result)=>{
      if(historyRequest!==request)return true;
      if(!historyPaneOpen()||!document.hasFocus()||persistedHistory?.scope!==request.scope){
        clearHistoryPage();paintBriefs();return true;
      }
      const page=outcome==='accepted'?window.XukongTaskBriefing.historyFact(result):null;
      const valid=!!(page&&page.scope===request.scope&&page.records.length&&page.records[0].ordinal<request.anchor&&
                    (!page.hasMore||page.cursor));
      if(!valid){
        // No kept stale page or stale selected detail on any failed read.
        persistedHistory=null;
        clearHistoryPage('更早记录暂不可核对；请核对最近记录后重新选择。');
      }else{
        historyRequest=null;historyPage=page;historySelected=null;historyNote='';
        listSignature='';
      }
      paintBriefs();
      if(button.hidden&&document.activeElement===button)$('task-list-title').focus?.({preventScroll:true});
      return valid;
    };
    if(!command('dsh_history_page',{scope:request.scope,cursor:request.cursor},finish))finish('unknown',null);
  }
  function paintHistoryDetail(){
    if(!historySelected)return;
    const row=shownHistory()?.records.find(r=>r.key===historySelected);
    if(!row){historySelected=null;$('task-history-detail').hidden=true;put('task-history-detail','');return;}
    $('task-history-detail').hidden=false;
    put('task-history-detail',window.XukongTaskBriefing.historyDetail(row));
  }
  function inspectHistory(key){
    if(!shownHistory()?.records.some(r=>r.key===key))return;
    showMode('tasks');historySelected=key;paintHistoryDetail();
  }
  function inspectCard(key){
    const card=briefModel?.select(key);
    if(!card)return;
    if(card.plainText&&plainRealMode)return;
    if(card.current){showMode('detail',false);detailCardKey=card.key;paintBoundDetail();focusReadout();return;}
    const persisted=shownHistory()?.records.find(r=>sameHistoryRecord(card,r));
    if(persisted){inspectHistory(persisted.key);return;}
    const latest=persistedHistory?.records.find(r=>sameHistoryRecord(card,r));
    if(latest){clearHistoryPage();inspectHistory(latest.key);return;}
    showMode('tasks');
    $('task-history-detail').hidden=false;
    put('task-history-detail',briefTitle(card)+'：'+card.summary+'。这是本窗口先前观察到的状态；当前没有可核对的完整记录，不会打开继任任务。');
  }
  // Physical layout in the same vertical column. Fixed observations park
  // in a lower region; transient cards start at the nearest clear origin
  // above that region and follow one continuous route. No independent
  // temporary slots. Metrics match the responsive original shell CSS.
  const briefMetrics=()=>{
    const m=innerHeight<=350?
      {h:33,gap:6,step:39,distance:117,max:195,
        rail:Math.min(228,Math.max(132,innerHeight-68)),cap:innerHeight<=253?36:56}:
      {h:50,gap:8,step:58,distance:174,max:290,
        rail:Math.min(340,innerHeight-112),cap:innerHeight>=446?106:innerHeight>=380?84:62};
    const track=$('task-briefs'),n=Number(track.dataset.kwPinnedHeight);
    if(plainRealMode&&track.dataset.kwPinnedRail==='true'&&Number.isSafeInteger(n)&&n>=0&&n<=340){
      m.rail=n;
      // If a constrained rail changes after a drag, fit the same current
      // cards in their original order. Cap the actual card as well as its
      // measured extent; don't let a tall answer pass through the orb.
      m.cap=Math.min(m.cap,Math.max(1,Math.floor((n-2*m.gap)/3)));
      m.pinned=true;
    }
    return m;
  };
  // Measure only the current bounded display string. The inert probe is
  // outside #task-briefs (the native hit-shape query), never a fourth
  // visible card, and is removed synchronously. No history or receipt.
  let nextBriefMeasure=null;
  const cReadable=c=>c.plainText===true&&c.ordinaryReadable===true&&!c.ordinaryDshCompletion&&
    (c.fixed===true||c.kind==='conversation'||c.kind==='root-work'&&
      ['root-work-completed','root-work-empty','root-work-not_admitted','root-work-unknown','root-work-withdrawn'].includes(c.status));
  function clarificationReadingFact(s){
    const r=s?.independentClarificationSpeech,p=s?.independentRootReply;
    return s?.independentRoot===true&&r&&Object.keys(r).length===2&&/^[0-9a-f]{24}$/.test(r.id)&&
      ['preparing','pcm_submitted','system_started','stopping'].includes(r.stage)&&p?.status==='clarify'&&p.id===r.id&&
      window.XukongTaskBriefing?.rootReplyFact?.(s)?Object.freeze({id:r.id,stage:r.stage}):null;
  }
  const navForCard=c=>c?.parallelTask===true?
    parallelNavigation.find(n=>n.available===true&&sameTextTurn(c,n)):officialTaskNavigation;
  const canOpenOfficialTask=c=>Boolean(c?.ordinaryDshCompletion&&c.current&&hostObservationCurrent&&
    navForCard(c)?.available===true&&sameTextTurn(c,navForCard(c)));
  function openOfficialTask(key,e){
    // A title is presentation only. Use the original task/turn receipt and
    // let the actual independently authenticated native Host validate it.
    if(!e.isTrusted||document.hidden||!document.hasFocus()||taskNavigationAttempt)return;
    const card=briefModel?.view(performance.now()).visible.find(c=>c.key===key);
    if(!canOpenOfficialTask(card))return;
    const witness=navForCard(card),attempt=taskNavigationAttempt={key,witness};
    if(taskNavigationFailure?.key===key){taskNavigationFailure=null;paintBriefs();}
    const settled=outcome=>{
      if(taskNavigationAttempt!==attempt)return;
      taskNavigationAttempt=null;
      const original=briefModel?.view(performance.now()).visible.find(c=>
        c.key===key&&c.ordinaryDshCompletion&&sameTextTurn(c,witness));
      if(!original)return; // locally X'd, forgotten or replaced: never touch another card
      if(outcome==='accepted'){
        // A successful original Host command is an exact authenticated
        // official-client selection receipt, not a generic focus attempt.
        briefModel.dismiss(key,performance.now());
      }else if(original.current){
        taskNavigationFailure={key,witness};
        notice('未确认打开官方会话，请稍后再试。');
      }
      paintBriefs();
    };
    if(!command('official_task_open',{taskId:witness.taskId,revision:witness.revision,turn:witness.turn},settled))
      settled('unknown');
  }
  function briefMain(card,key,title,summary){
    const navigate=canOpenOfficialTask(card), main=document.createElement(!card.plainText||navigate?'button':'div');
    if(!card.plainText||navigate){
      main.type='button';
      main.onclick=e=>{if(navigate)openOfficialTask(key,e);else if(e.isTrusted)inspectCard(key)};
      if(navigate)main.setAttribute('aria-label','打开官方 DSH 会话：'+card.navigationTitle);
    }
    main.className='pet-brief-main';main.append(title,summary);
    return main;
  }
  function plainBriefHeight(card,summary,m){
    if(!card.plainText)return m.h;
    const stamp=innerWidth+':'+innerHeight+(m.pinned?':'+m.cap+':'+m.rail:'');
    if(nextBriefMeasure?.key===card.key&&nextBriefMeasure.summary===summary&&nextBriefMeasure.stamp===stamp)
      return nextBriefMeasure.h;
    const probe=document.createElement('article'),main=document.createElement('div'),body=document.createElement('span');
    probe.className='pet-brief';probe.dataset.contentOnly='true';probe.dataset.readableResult=String(cReadable(card));probe.dataset.fixed=String(card.fixed);probe.setAttribute('aria-hidden','true');
    probe.style.setProperty('visibility','hidden');probe.style.setProperty('pointer-events','none');
    if(m.pinned){probe.style.setProperty('max-height',m.cap+'px','important');probe.style.setProperty('min-height',Math.min(m.cap,40)+'px','important');}
    main.className='pet-brief-main';body.className='pet-brief-summary';body.textContent=summary;
    main.append(body);probe.append(main);document.body.append(probe);
    let h=m.cap;
    try{
      const actual=probe.getBoundingClientRect?.().height;
      if(Number.isFinite(actual)&&actual>0&&actual<=m.cap+.5)h=Math.ceil(actual);
    }finally{document.body.removeChild(probe);}
    nextBriefMeasure={key:card.key,summary,stamp,h};
    return h;
  }
  const reducedBriefMotion=()=>document.body.dataset.appearanceReduce==='true'||
    matchMedia('(prefers-reduced-motion: reduce)').matches;
  function paintBriefs(frameOnly=false){
    if(!briefModel)return;
    const parent=$('task-briefs'),now=performance.now();
    const m=briefMetrics(),reduced=reducedBriefMotion();
    const hold=document.hidden||!$('panel').hidden||parent.matches(':hover, :focus-within')||
      Boolean(m.pinned&&parent.dataset.kwPinnedEmpty==='true');
    if(m.pinned&&parent.style.getPropertyValue('--kw-brief-cap')!==m.cap+'px')parent.style.setProperty('--kw-brief-cap',m.cap+'px');
    let v=briefModel.view(now,{hold}),structural=false;
    const variable=plainRealMode||v.visible.some(c=>c.plainText)||v.next?.plainText===true||
      v.blockedFixed?.plainText===true;
    if(parent.dataset.variableCards!==String(variable))parent.dataset.variableCards=String(variable);
    const planned=new Map(), stamp=innerWidth+':'+innerHeight+(m.pinned?':'+m.cap+':'+m.rail:'');
    const tall=c=>variable?plainBriefHeight(c,bubbleSummary(c),m):m.h;
    const topLimit=h=>variable?m.rail-h:m.max;
    const extent=r=>(variable?r.h:m.h)+m.gap;
    const travel=(y,h)=>variable?Math.max(0,Math.min(m.distance,topLimit(h)-y)):m.distance;
    // Refit only when content/viewport changes (not per frame). Existing
    // fixed cards stay at their position unless an actual size change
    // would otherwise create overlap or clip a card at the rail edge.
    function fitRows(){
      if(!variable)return;
      const rows=[...briefNodes.values()].sort((a,b)=>a.rise-b.rise);
      let floor=0;
      for(const r of rows){r.rise=Math.max(r.rise,floor);floor=r.rise+extent(r);}
      let front=m.rail+m.gap;
      for(const r of rows.slice().reverse()){
        const limit=front-extent(r);
        if(r.rise>limit){r.rise=Math.max(0,limit);r.origin=Math.min(r.origin,r.rise);}
        front=r.rise;
      }
    }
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
          item.dataset.contentOnly=String(c.plainText===true);
          item.dataset.officialNavigation=String(canOpenOfficialTask(c));
          const title=document.createElement('strong');title.className='pet-brief-title';
          const summary=document.createElement('span');summary.className='pet-brief-summary';
          const main=briefMain(c,key,title,summary);
          const close=document.createElement('button');close.type='button';close.className='pet-brief-x';
          close.textContent='×';close.setAttribute('aria-label',c.kind==='conversation'&&c.status==='root-clarify'?'关闭追问（若正在朗读则停止）':'关闭简报，不取消任务');
          close.onclick=e=>{if(e.isTrusted){
            e.stopPropagation?.();
            const actual=briefModel?.view(performance.now()).visible.find(x=>x.key===key);
            if(actual?.kind==='conversation'&&actual.status==='root-clarify'&&clarificationReading?.id===actual.taskId)
              command('independent_clarification_stop',{id:actual.taskId});
            briefModel.dismiss(key,performance.now());paintBriefs()
          }};
          item.append(main,close);parent.append(item);
          row={item,title,summary,rise:birth,origin:birth,progress:c.progress,fixed:c.fixed,h:tall(c),stamp};
          briefNodes.set(key,row);structural=true;
        }
        const contentOnly=String(c.plainText===true),navigate=String(canOpenOfficialTask(c));
        if(row.item.dataset.contentOnly!==contentOnly||row.item.dataset.officialNavigation!==navigate){
          // A real action receipt can replace its original scope summary in
          // the same slot. Keep the article and the exact X; retire the old
          // details button when the current content-only result is shown.
          const main=briefMain(c,c.key,row.title,row.summary);
          const close=row.item.children[1];row.item.replaceChildren(main,close);
          row.item.dataset.contentOnly=contentOnly;row.item.dataset.officialNavigation=navigate;row.h=tall(c);structural=true;
        }
        if(row.fixed!==c.fixed){
          // The same node is now a real fixed observation. Preserve its
          // actual position and restore legibility; it becomes an obstacle
          // rather than jumping back through another card to the origin.
          if(c.fixed)row.item.dataset.settling='true';
          row.fixed=c.fixed;row.item.dataset.fixed=String(c.fixed);
          row.progress=c.progress;structural=true;
        }
        const readable=String(cReadable(c));
        if(row.item.dataset.readableResult!==readable){
          row.item.dataset.readableResult=readable;
          if(readable==='true'){
            const main=row.item.children[0];
            main.setAttribute('tabindex','0');main.setAttribute('aria-label','答复内容，可滚动阅读');
          }
          row.h=tall(c);structural=true;
        }
        if(navigate==='true'){
          const main=row.item.children[0],label='打开官方 DSH 会话：'+c.navigationTitle;
          if(main.getAttribute('aria-label')!==label)main.setAttribute('aria-label',label);
        }
        const label=c.plainText?'':bubbleTitle(c),summary=bubbleSummary(c);
        if(row.title.textContent!==label){row.title.textContent=label;structural=true;}
        if(row.summary.textContent!==summary||row.stamp!==stamp){
          row.summary.textContent=summary;row.h=tall(c);row.stamp=stamp;structural=true;
        }
      }
      if(structural)fitRows();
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
          const distance=travel(row.origin,row.h);
          const ceiling=Math.min(topLimit(row.h),row.origin+distance,front-extent(row));
          row.rise=Math.max(row.rise,Math.min(row.rise+delta*distance,ceiling));
        }
        row.progress=c.progress;front=row.rise;
        const move=(-row.rise).toFixed(2)+'px',fade=c.ordinaryReadable?Math.max(0,(c.progress-.65)/.35):c.progress,
          alpha=(c.fixed?1:1-.96*fade).toFixed(3);
        if(row.item.style.getPropertyValue('--brief-y')!==move)row.item.style.setProperty('--brief-y',move);
        if(row.item.style.getPropertyValue('--brief-opacity')!==alpha)row.item.style.setProperty('--brief-opacity',alpha);
      }
    }
    function birthPosition(card){
      const rows=[...briefNodes.values()], h=tall(card);
      const step=h+m.gap;
      const disjoint=y=>y<=topLimit(h)+.00001&&rows.every(r=>
        y+step<=r.rise+.00001||y>=r.rise+extent(r)-.00001);
      const parking=variable?[0,...rows.map(r=>r.rise+extent(r))].sort((a,b)=>a-b):[0,m.step,2*m.step];
      if(card.fixed){
        // Fill the genuine lower vacant parking position, never a hole in
        // the moving stream. A fixed card cannot cut in front of a flyer.
        const lowestFlow=Math.min(Infinity,...rows.filter(r=>!r.fixed).map(r=>r.rise));
        for(const y of parking){
          if(y+step<=lowestFlow+.00001&&disjoint(y))return y;
        }
        return null;
      }
      // When only transients exist, all are born at exactly zero; a parked
      // fixed region reserves the lower space and changes only NEW births.
      const origin=Math.max(0,...rows.filter(r=>r.fixed).map(r=>r.rise+extent(r)));
      if(!reduced&&(variable?travel(origin,h)<m.gap:origin+m.distance>m.max+.00001))return null;
      if(reduced){
        // Accessibility mode is intentionally stationary ordered positions
        // rather than moving cards stacked at one common point.
        for(const y of variable?[origin,...parking.filter(y=>y>=origin)]:[origin,origin+m.step,origin+2*m.step]){
          if(disjoint(y))return y;
        }
        return null;
      }
      const tail=Math.min(Infinity,...rows.filter(r=>!r.fixed).map(r=>r.rise));
      return tail>=origin+step-.00001&&disjoint(origin)?origin:null;
    }
    reconcile(v.visible);
    // No fourth node, including departure. The model verifies the exact next
    // ticket again. A later card is not held for a whole preceding lifetime:
    // as soon as the actual moving geometry clears the birthplace it enters.
    while(!hold&&v.next&&v.visible.length<3){
      let candidate=v.next,birth=birthPosition(candidate),blocked=false;
      if(birth===null&&!candidate.fixed&&v.blockedFixed&&!reduced){
        // Only a permanently obstructed full trajectory, not an ordinary
        // transient collision: the existing fixed cards do not disappear or
        // move, so waiting cannot make this birthplace traversable. An
        // actual vacant lower fixed position may show the already-observed
        // later fixed event of this exact turn. Earlier milestones stay in
        // the queue at their original lifetime, never silently evicted.
        const origin=Math.max(0,...[...briefNodes.values()].filter(r=>r.fixed).map(r=>r.rise+extent(r)));
        if(variable?travel(origin,tall(candidate))<m.gap:origin+m.distance>m.max+.00001){
          const parking=birthPosition(v.blockedFixed);
          if(parking!==null){candidate=v.blockedFixed;birth=parking;blocked=true;}
        }
      }
      if(birth===null)break;
      const key=candidate.key;
      planned.set(key,birth);
      const admitted=blocked?briefModel.admitBlockedFixed(key,now):briefModel.admit(key,now);
      if(!admitted){planned.delete(key);break;}
      v=briefModel.view(now,{hold});reconcile(v.visible);
    }
    if(!v.next)nextBriefMeasure=null;
    const hidden=!$('panel').hidden||v.visible.length===0;
    structural=structural||queuedBriefs!==v.queued||parent.hidden!==hidden;
    queuedBriefs=v.queued;
    if(parent.hidden!==hidden)parent.hidden=hidden;
    const stableCards=cards=>cards.map(({remainingMs,progress,rate,...c})=>c);
    const history=shownHistory();
    const historyRows=(history?.records||[]).filter(r=>!v.records.some(c=>c.current&&sameHistoryRecord(c,r)));
    const currentRows=v.records.filter(c=>!historyRows.some(r=>sameHistoryRecord(c,r))&&
      (!persistedHistory||c.kind!=='dsh'||c.current));
    const listSig=JSON.stringify([stableCards(currentRows),historyRows,history?.scope]);
    if(listSig!==listSignature){
      listSignature=listSig;structural=true;
      const rows=currentRows.map(c=>{
        const row=document.createElement('button');row.type='button';
        row.textContent=(c.team&&c.teamSource!=='dsh_voice_team_fixture'?'DSH 本机团队委托 · ':'')+briefTitle(c)+' · '+c.summary+(c.current?'（当前）':'（本窗先前状态）');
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
      put('task-list-hint',(history?
        (historyPage?'本机历史（更早一页） ':'本机历史（最近） ')+historyRows.length+' 项；本窗 '+currentRows.length+' 项，'+queuedBriefs+' 条待显示。'+
          (history.hasMore?'尚有更早本机记录未显示。':'')+'历史不会自动续办。':
        v.records.length?'本窗已观察 '+v.records.length+' 项，'+queuedBriefs+' 条待显示；本机历史暂不可核对。':
        '当前还没有可核对的任务；本机历史暂不可核对。')+(historyNote?' '+historyNote:''));
      const pages=$('task-history-pages'),more=$('task-history-more'),recent=$('task-history-recent');
      if(pages&&more&&recent){
        more.hidden=!history?.cursor;more.disabled=Boolean(historyRequest);
        recent.hidden=!historyPage&&!historyRequest;
        pages.hidden=more.hidden&&recent.hidden;
      }
      paintHistoryDetail();
      $('task-list-current').hidden=!shownTask;
      paintBoundDetail();syncShortcuts();
    }
    const animate=!hidden&&!document.hidden&&v.visible.some(c=>!c.fixed);
    if(animate&&briefFrame===null)
      briefFrame=requestAnimationFrame(()=>{briefFrame=null;paintBriefs(true)});
    else if(!animate&&briefFrame!==null){cancelAnimationFrame(briefFrame);briefFrame=null;}
  }
  // Only an explicitly served Three experiment can import this local
  // display reducer. Normal WebP loads no new module, and the renderer
  // receives three fixed fields, never the task, transcript or authority.
  const orbMotionEnabled=document.documentElement?.dataset?.orbPreview==='three'&&
    document.documentElement.dataset.orbMotionDemo!=='true';
  let orbMotion=null,orbMotionSnapshot=null,orbMotionSeeded=false,orbMotionStop=null,orbMotionLocalStop=null;
  function publishOrbMotion(){
    if(!orbMotionEnabled)return;
    if(document.documentElement.dataset.orbPreview!=='three'){orbMotionSnapshot=null;return;}
    const s=orbMotionSnapshot;
    const mute=micPending?.enabled===false||dockMuteRevision!==null&&Number.isSafeInteger(s?.voice?.captureRevision)&&
      s.voice.captureRevision<=dockMuteRevision;
    // For native local Stop, until a new actual observation the old
    // action is no longer displayed as definitely active. No stop proof.
    const localVeto=orbMotionLocalStop!==null&&s?.taskId===orbMotionLocalStop;
    let f={mode:'uncertain',transition:0,completion:0};
    // No connection/loading before the first real Host observation
    // must not seed the reducer and turn old reopened history into a
    // live completion pulse. Afterwards retain the monotone high-water.
    if(orbMotion&&(s||orbMotionSeeded))try{
      f=orbMotion.update(s,{connected:s!==null&&!localVeto,
        attention:s?continuousAttention(s).attention:'',micMuted:Boolean(mute),stop:orbMotionStop});
      if(s)orbMotionSeeded=true;
    }catch{}
    const data=document.body.dataset;
    for(const [k,v] of Object.entries({orbMotion:f.mode,orbMotionTransition:String(f.transition),orbMotionCompletion:String(f.completion)}))
      if(data[k]!==v)data[k]=v;
  }
  if(orbMotionEnabled){
    // The original authenticated Host poll may resolve before this
    // offline import. Retain only its one current in-process observation;
    // a concurrent disconnect clears it before initialization.
    import('/orb-motion-contract.mjs').then(m=>{
      orbMotion=m.createOrbMotionProjection(window.XukongTaskBriefing);
      publishOrbMotion();
    }).catch(()=>publishOrbMotion());
  }
  function hostObservation(snapshot){
    if(!briefModel)return;
    nextBriefMeasure=null;hostObservationCurrent=true;
    const nextHistory=window.XukongTaskBriefing.historyFact(snapshot.dshTaskHistory);
    if(persistedHistory?.scope!==nextHistory?.scope||!nextHistory)
      clearHistoryPage(!persistedHistory&&!historyPage&&!historyRequest?historyNote:'');
    persistedHistory=nextHistory;
    shownTask=Boolean(snapshot.dshTask||snapshot.taskId||
      (snapshot.receiptCurrent===true&&snapshot.receipt?.taskId));
    const fact=window.XukongTaskBriefing.textFact(snapshot);
    nativeTextFact=fact&&fact.turn>=nativeTextHigh?fact:null;
    if(nativeTextFact)nativeTextHigh=nativeTextFact.turn;
    const nav=window.XukongTaskBriefing.officialTaskNavigationFact(snapshot,nativeTextFact);
    // A pending Host navigation intentionally makes availability false.
    // Keep the exact one local attempt through that poll; only its ACK
    // can dismiss its original card. A failed/stale result stays visible.
    officialTaskNavigation=nav;
    clarificationReading=clarificationReadingFact(snapshot);
    parallelNavigation=snapshot.independentRoot===true&&Array.isArray(snapshot.independentParallelTasks)?
      snapshot.independentParallelTasks.filter(n=>n&&Object.keys(n).length===6&&n.status==='completed'&&n.available===true&&typeof n.title==='string'&&window.XukongTaskBriefing.safeNaturalNoticeText(n.title)):[];
    const plainContent=window.XukongTaskBriefing?.plainContentText?.(snapshot)===true;
    const plainWaitingVeto=plainContent&&nativeTextFact?.status==='waiting'&&sameDsh(nativeTextFact,sdkDetailStopVeto);
    if(plainContent&&nativeTextFact?.events&&!plainWaitingVeto){
      plainTextView={taskId:nativeTextFact.taskId,revision:nativeTextFact.revision,turn:nativeTextFact.turn,
        status:nativeTextFact.status,preparing:window.XukongTaskBriefing.plainPreparation(nativeTextFact)!==null,
        preview:window.XukongTaskBriefing.plainRealResultPreview(snapshot,nativeTextFact)};
    }else plainTextView=null;
    // A real Host read racing publication may intentionally return an
    // empty refresh fact for this exact identity. Keep the private label
    // out of view, but let the *same turn* restore it on the next good read.
    const refreshingSame=snapshot.replyRefreshPending===true&&
      sameDsh(nativeTextSummary,dshWitness(snapshot.dshTask));
    if(nativeTextSummary&&!sameTextTurn(nativeTextSummary,nativeTextFact)&&!refreshingSame){
      nativeTextSummary=null;listSignature='';
    }
    const natural=window.XukongTaskBriefing?.plainRealText?.(snapshot)?null:
      window.XukongTaskBriefing?.naturalTextFact?.(snapshot,nativeTextFact);
    if(natural){
      const label=window.XukongTaskBriefing.safeNaturalNoticeText(natural.summary)?localTextSummary(natural.summary):'';
      const preview=label?window.XukongTaskBriefing.naturalResultPreview(snapshot,nativeTextFact):'';
      if(label&&(!sameTextTurn(natural,nativeTextSummary)||nativeTextSummary.summary!==label||nativeTextSummary.preview!==preview)){
        nativeTextSummary={taskId:natural.taskId,revision:natural.revision,turn:natural.turn,summary:label,natural:true,preview};
        listSignature='';
      }else if(!label&&nativeTextSummary?.natural===true){nativeTextSummary=null;listSignature='';}
    }else if(nativeTextSummary?.natural===true){nativeTextSummary=null;listSignature='';}
    // A locally requested Stop invalidates ensuing nonterminal notices
    // for this exact original revision, even while its receipt is unknown.
    // This is only the presentation copy, not a stop/operation proof.
    briefModel.ingest(plainWaitingVeto?{...snapshot,replyRefreshPending:true}:snapshot,
      {scope:'this-window',sequence:++observationSequence},performance.now());
    revealTextBrief();
    paintBriefs();
    if(orbMotionEnabled){
      orbMotionSnapshot=snapshot;
      // Actual new Host state governs native Stop; stale same acting
      // row cannot overwrite the immediate local display veto.
      if(orbMotionLocalStop!==null&&(snapshot.taskId!==orbMotionLocalStop||snapshot.phase!=='acting'))
        orbMotionLocalStop=null;
      publishOrbMotion();
    }
    // Render precedes trusted Host observation. Refresh the compact stage
    // with this now checked fact, not a prior task's model-step label.
    drawDockVoice();
  }
  function forgetObservation(){
    hostObservationCurrent=false;
    officialTaskNavigation=taskNavigationAttempt=taskNavigationFailure=clarificationReading=null;parallelNavigation=[];
    if(officialOrdinaryInput)officialOrdinaryInput={available:false,connected:false,voiceAvailable:false};
    if(orbMotionEnabled){orbMotionSnapshot=null;publishOrbMotion();}
    sdkDetailSeen=sdkDetailStopVeto=null;paintSdkProgress(null);
    continuousCue='';continuousStandby=false;localRecognition=false;naturalRecognition=false;localCaption='';
    dockVoice=null;jointPreview=null;ordinaryMicClosedUntil=0;ordinaryPriorMicStage=null;
    if(jointMemory)jointMemory={state:jointMemory.state,available:false};
    officialVoiceGate='unknown';officialMicOpening=null;officialMicHint='';
    if(plainVoiceMode){micChoice=null;$('voice').disabled=true;paintMicGlyph('unknown','语音可用性待确认');}
    drawDockVoice();
    if(split){$('voice-card').dataset.localCaption='false';put('voice-card-text','');$('voice-card').hidden=true;}
    if(briefModel)briefModel.reset();
    shownTask=false;
    detailEvidence=null;
    nativeTextFact=nativeTextSummary=pendingTextBrief=null;plainTextView=null;plainVoiceMode=false;plainTerminalReply=false;
    persistedHistory=null;clearHistoryPage();
    if(split){$('task-history-detail').hidden=true;put('task-history-detail','');paintBriefs();}
  }
  if(split){
    $('pet-keyboard').onclick=e=>{if(e.isTrusted&&!$('pet-keyboard').disabled){
      if(petView==='keyboard'&&!$('panel').hidden)panel(false,true);
      else showMode('keyboard');
    }};
    $('pet-tasks').onclick=e=>{if(e.isTrusted){
      if(plainRealMode)return;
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
    const more=$('task-history-more'),recent=$('task-history-recent');
    if(more)more.onclick=e=>{if(e.isTrusted)olderHistory()};
    if(recent)recent.onclick=e=>{if(e.isTrusted&&historyPaneOpen()){
      clearHistoryPage();paintBriefs();$('task-list-title').focus?.({preventScroll:true});
    }};
    document.addEventListener('visibilitychange',()=>{if(document.hidden){clearHistoryPage();paintBriefs();}});
    window.addEventListener('pagehide',()=>{clearHistoryPage();paintBriefs();});
    window.addEventListener('xukong-pet-focus-lost',()=>{clearHistoryPage();paintBriefs();});
    if(briefModel){
      document.addEventListener('visibilitychange',()=>paintBriefs());
      window.addEventListener('xukong-native-brief-reflow',()=>paintBriefs());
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
    $('message').readOnly=Boolean(proposal||active||plainVoiceMode);
    $('send').disabled=Boolean(proposal||active||plainVoiceMode||textAttempt||memoryAttempt||mockAttempt?.kind==='external_request'||
      pairedTextUnavailable()&&!memoryAvailable()||ordinarySendBlocked()||plainRealMode&&!$('message').value.trim());
    paintPairedTextAvailability();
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
    $('voice-draft').hidden=!voiceDraft;
    put('voice-draft-text',voiceDraft?'听写：'+short(voiceDraft.text,2000):'');
    $('use-voice-draft').disabled=!voiceDraft||Boolean(draftTransfer)||Boolean(textAttempt);
  }
  // Local attention is a portrait/caption fact, not a task phase or a grant.
  // Two projections of the same continuous Host owner must agree. A merely
  // configured/starting/closing source, stale or contradictory view is dark.
  function continuousAttention(s){
    const v=s.voice,r=s.continuousVoice,d=r?.localDiagnostic;
    const o=s.officialOrdinaryInput;
    if(s.dshTextOnly===true&&s.dshTextReceiver==='deepseek'&&r==null&&o?.connected===true&&o.voiceAvailable===true&&
       v?.available===true&&v.active===true&&v.stage==='instruction'&&Number.isSafeInteger(v.captureRevision)&&v.captureRevision>0)
      return {attention:'listening',caption:false};
    const ownedScope=r?.scope==='local_recognition'?s.dshTextOnly!==true:
      r?.scope==='native_dsh'?s.dshTextOnly===true&&s.dshTextReceiver==='deepseek':
      r?.scope==='native_dsh_fixture'?s.dshTextOnly===true&&s.dshTextReceiver==='local_fixture':false;
    if(!ownedScope||r.mode!=='chat'||r.evidence!=='ordered_pcm'||r.controlAuthorized!==false||
       r.requested!==true||r.sourceOpened!==true||r.listening!==true||
       !Number.isSafeInteger(r.remainingSeconds)||r.remainingSeconds<=0||r.remainingSeconds>180||
       v?.available!==true||v.active!==true||!Number.isSafeInteger(v.captureRevision)||v.captureRevision<=0||
       !d||typeof d.gatePending!=='boolean'||!Number.isSafeInteger(d.validFrames)||d.validFrames<0||
       d.retireReason!=null||s.receiptCurrent===true||s.replyRefreshPending===true)
      return {attention:'',caption:false};
    if(directOrdinaryMark(r)&&!directOrdinaryReady(r))return {attention:'',caption:false};
    if(directOrdinaryMode(r)&&d.directProfile==='long'&&d.directFinalPublished===true)
      return {attention:'',caption:['speech_onset','speech_paused','delegated_text','reply','clarify'].includes(r.status)};
    if(r.awake===false&&v.stage==='wake'&&['standby','stopped'].includes(r.status))
      return {attention:'standby',caption:false};
    if(r.awake!==true||v.stage!=='instruction'||d.gatePending||d.validFrames===0)
      return {attention:'',caption:false};
    const listening=['listening','speech_onset','speech_paused','incomplete','local_text'].includes(r.status);
    return {attention:listening?'listening':'',
      caption:listening||['delegated_text','proposal','reply','clarify','batch_exhausted'].includes(r.status)};
  }
  let taskChip='虚空叩问', dockVoice=null, dockMuteRevision=null;
  function drawDockVoice() {
    const currentOrdinaryMic=independentRootMode&&dockVoice?.ordinary===true;
    const show=$('panel').hidden, info=show&&(currentOrdinaryMic||naturalRecognition||['idle','done','listening'].includes(phase))&&dockVoice;
    const pending=info&&dockMuteRevision!==null&&info.revision<=dockMuteRevision;
    const eligible=(currentOrdinaryMic||['idle','done','listening'].includes(phase))&&taskId===null;
    const muted=dockVoice&&dockMuteRevision!==null&&dockVoice.revision<=dockMuteRevision||micPending?.enabled===false;
    const attention=eligible&&!muted?dockVoice?.attention||'':'';
    // Avoid restarting the original animation on every Host poll.
    if(document.body.dataset.voiceAttention!==attention)document.body.dataset.voiceAttention=attention;
    const official=plainRealMode&&(plainVoiceMode||jointPreview!==null||officialTextPreview!==null||officialOrdinaryInput!==null);
    const phaseStep={thinking:nativeTextFact?.events?.at(-1)?.stage==='model_step'?'思考中':'等待答复',acting:'执行中',awaiting_approval:'等你授权',stopping:'停止中',paused:'停止待核实',error:'未完成'}[phase];
    const actualVoiceStep=attention?dockVoice?.chip:info?.chip;
    const idleLabel=phase==='idle'&&taskId===null&&!dshTask?
      jointPreview?.reason==='expired'?'本轮许可已结束':
      jointPreview?.phase==='closed'?'本轮已结束':
      plainVoiceMode&&['expired','withdrawn','unavailable','unknown'].includes(officialVoiceGate)?
        captureReasonText[officialVoiceGate]:'待命':
      officialOrdinaryInput?.available===true&&officialOrdinaryInput.connected===true&&phase==='done'&&plainTerminalReply?'待命':'';
    const closeStep=officialOrdinaryInput!==null&&ordinaryMicClosedUntil>performance.now()&&
      !plainTerminalReply&&['idle','done'].includes(phase)&&taskId===null?'麦已关闭':'';
    const compactStep=official&&!hostObservationCurrent?'连接待确认':
      pending?'关麦待确认':officialMicOpening?'正在开麦':
      ownWorkStatus||(desktopPermission?.stop_pending?'电脑授权释放待核实':null)||(currentOrdinaryMic&&['error','done','idle'].includes(phase)?actualVoiceStep:null)||phaseStep||closeStep||((!plainTerminalReply||officialOrdinaryInput!==null&&attention==='listening')&&!['未开麦','本次已答复','本机待命','本次语音已结束'].includes(actualVoiceStep)?actualVoiceStep:null)||inputHint()||idleLabel;
    const step=official?compactStep:(pending?'关麦待确认':plainTerminalReply?'':actualVoiceStep);
    document.body.dataset.plainVoiceStatus=String(official&&Boolean(step)&&
      !['未开麦','本次已答复','本机待命','本次语音已结束'].includes(step));
    put('small-label',attention==='listening'&&step==='正在聆听'&&!dockVoice?.direct?'我在·正在聆听':(step||taskChip));
    const shortcut=info?.canMute&&!pending?'，聚焦浮球时可按 Esc 关麦':'';
    const help=step?(step+'，打开快捷控制'+shortcut):phaseLabel+'，'+(split?'展开或收起快捷控制':(show?'打开':'收起')+'对话');
    $('summon').setAttribute('aria-label','虚空叩问：'+help);
  }
  function dockVoiceProjection(s) {
    const v=s.voice, revision=v?.captureRevision;
    if(v?.available!==true||!Number.isSafeInteger(revision)||revision<=0)return null;
    if(dockMuteRevision!==null&&revision>dockMuteRevision)dockMuteRevision=null;
    if(v.active===false&&v.stage==='releasing')return {chip:'关麦中',revision};
    if(v.active===true&&v.stage==='release_unknown')return {chip:'关麦待核实',revision};
    if(s.officialOrdinaryInput?.connected===true&&s.officialOrdinaryInput.voiceAvailable===true&&
       s.dshTextOnly===true&&s.dshTextReceiver==='deepseek'&&v.active===true&&['starting','instruction'].includes(v.stage))
      {
      const states={calibrating:'正在准备麦克风',listening:'正在聆听',speech:'正在听你说',previewing:'临时转写中',waiting_tail:'正在听你说',transcribing:'正在识别',waiting_host:'正在提交',waiting_visual:'已听到，正在等待接收',self_output:'准备或正在朗读（暂缓识别）',self_output_tail:'正在恢复聆听',asr_unconfirmed:'语音未识别，请再说一次',host_unaccepted:'这句话未能接收，请再说一次',too_long:'这段语音过长，未提交',short:'语音太短，未提交',source_failed:'麦克风连接异常'};
      const chip=states[v.ordinaryStage]||(v.stage==='instruction'?'正在聆听':'正在开麦');
      return {chip,revision,canMute:true,direct:true,ordinary:true,...continuousAttention(s)};
    }
    if(directOrdinaryMark(s.continuousVoice)&&(!directOrdinaryMode(s.continuousVoice)||s.dshTextOnly!==true||
        s.dshTextReceiver!==(s.continuousVoice.scope==='native_dsh'?'deepseek':'local_fixture')))return null;
    const local=localRecognitionStage(s.continuousVoice,window.XukongTaskBriefing?.expectedTeamSource?.(s)==='dsh_voice_team_fixture',window.XukongTaskBriefing?.expectedScopeRequestSource?.(s)===true);
    if(local)return {chip:local.chip,revision,canMute:v.active===true,direct:directOrdinaryMode(s.continuousVoice),...continuousAttention(s)};
    if(v.active!==true)return null;
    const chip=v.stage==='instruction'?(v.prompt==='speak'?'请说指令':v.prompt==='possible'?'可能已唤醒':null):
      v.stage==='decoding'?'识别中':v.stage==='wake'?(s.voiceDraft?.id?'听写待核对':'待唤醒'):null;
    return chip?{chip,revision,canMute:true}:null;
  }
  function panel(show,focus=false) {
    if($('panel').hidden===show){
      invalidateDraftTransfer();invalidateReviewHint();invalidateReviewPress();invalidateMonitorPress();
    }
    if(!show){approvalFocus=null;if(split&&(petView==='tasks'||historyPage||historyRequest))clearHistoryPage();}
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
  function reminderButtons() {
    // A row may have only one in-flight local action. An unknown response
    // never grants an automatic repeat of the same action. Preserve the
    // original ability to explicitly choose the other action once settled.
    $('dismiss').setAttribute('aria-disabled',String(Boolean($('dismiss').disabled||dismissAttempt||snoozeAttempt?.pending)));
    $('snooze-reminder').setAttribute('aria-disabled',String(Boolean(snoozeAttempt||dismissAttempt?.pending)));
  }
  function drawReminder(value, snoozeAvailable) {
    const row=typeof value==='object'&&value!==null?value:null;
    const text=short(row?row.text:value,2000).trim();
    const id=text&&positiveInteger(row?.id)?row.id:null;
    const at=id!==null&&positiveInteger(row?.at)?row.at:null;
    const key=id!==null&&at!==null?JSON.stringify([id,at]):JSON.stringify([id,text]);
    if(key!==reminderKey){
      reminderKey=key; snoozeAttempt=dismissAttempt=null;
      snoozeStatus('');
      $('reminder-copy').scrollTop=0;
    }
    reminderRef=id!==null&&at!==null?{id,at,key}:null;
    $('dismiss').disabled=Boolean(row&&!reminderRef);
    put('reminder-text',text);
    $('reminder').hidden=!text;
    $('snooze-reminder').hidden=snoozeAvailable!==true||!reminderRef;
    reminderButtons();
    return Boolean(text);
  }
  function notify(text) {return typeof text==='string'&&drawReminder(text,false)}
  function snooze(e){
    if(!e.isTrusted||!reminderRef||snoozeAttempt||dismissAttempt?.pending||$('reminder').hidden||$('snooze-reminder').hidden)return;
    const ref=reminderRef, attempt=snoozeAttempt={key:ref.key,pending:true};
    reminderButtons();
    snoozeStatus('正在确认，提醒会保留到状态更新。','确认中');
    const settled=(outcome,result)=>{
      if(snoozeAttempt!==attempt||reminderRef?.key!==ref.key)return;
      attempt.pending=false;reminderButtons();
      if(outcome==='accepted'&&result?.id===ref.id&&result?.previousAt===ref.at)
        snoozeStatus('本机已确认稍后 5 分钟，等待列表更新。','已确认');
      else if(outcome==='rejected')
        snoozeStatus('这条提醒已变化或不可稍后，请以当前列表为准。','请查看');
      else
        snoozeStatus('未能确认是否稍后，请查看当前状态；不会自动重试。','未确认');
      // Only the next authoritative snapshot can replace this displayed row.
    };
    if(!command('snooze_due_reminder',{reminderId:ref.id,displayedAt:ref.at},settled)){
      attempt.pending=false;reminderButtons();
      snoozeStatus('本机服务未连接，提醒未隐藏。','未连接');
    }
  }
  function dismissReminder(e){
    if(!e.isTrusted||$('reminder').hidden||$('dismiss').disabled||dismissAttempt||snoozeAttempt?.pending)return;
    const ref=reminderRef;
    if(!ref){drawReminder(null,false);return;} // unbound local notice, not a reminder mutation
    const attempt=dismissAttempt={key:ref.key,pending:true};
    reminderButtons();snoozeStatus('正在确认关闭提醒。');
    const settled=outcome=>{
      if(dismissAttempt!==attempt||reminderRef?.key!==ref.key)return;
      attempt.pending=false;
      if(outcome==='accepted')snoozeStatus('本机已确认关闭提醒，等待列表更新。');
      else if(outcome==='rejected'){
        dismissAttempt=null; // confirmed refusal, only a new user action may retry
        snoozeStatus('这条提醒已变化或未能关闭，请核对当前列表。');
      }else snoozeStatus('未能确认是否关闭提醒；不会自动重试。');
      reminderButtons();
      // Do not hide or acknowledge the next row from a late reply.
      // Only the authoritative Host snapshot can replace this occurrence.
    };
    if(!command('ack_reminder',{reminderId:ref.id,displayedAt:ref.at},settled)){
      dismissAttempt=null;reminderButtons();
      snoozeStatus('本机服务未连接，提醒未隐藏。');
    }
  }
  function desktopStopPreferred(){
    const activeTask=Boolean(localReplyId)||Boolean((dshTask||taskId!==null)&&
      ['thinking','acting','awaiting_approval','listening','stopping'].includes(phase));
    return Boolean(desktopPermission&&(desktopPermission.operation_active||desktopPermission.stop_pending||
      (desktopPermission.permission_active||desktopPermission.product_consent_active===true)&&!activeTask));
  }
  function buttons() {
    const request=phase==='awaiting_approval'&&Boolean(taskId); $('approval').hidden=!request;
    $('deny').disabled=!request||decisionSent;
    $('approve').disabled=$('deny').disabled||taskId===approvalStopId;
    $('stop').hidden=Boolean(mock.proposal||mock.active||plainTerminalReply&&!memoryBusy()&&!desktopPermission?.permission_active&&!desktopPermission?.stop_pending&&desktopPermission?.product_consent_active!==true);
    $('stop').disabled=$('stop').hidden||
      !(desktopPermission?.permission_active||desktopPermission?.stop_pending||desktopPermission?.product_consent_active===true||window.XukongTaskReview?.hasVisionOffer?.()||(taskId===null&&dshTask)||(phase==='thinking'?Boolean(localReplyId):['listening','awaiting_approval','acting'].includes(phase)));
    const waiting=phase==='stopping';
    const desktopStop=desktopStopPreferred();
    const retainedDsh=(desktopPermission?.permission_active||desktopPermission?.product_consent_active===true)&&!desktopStop&&taskId===null&&Boolean(dshTask);
    const title=desktopStop?(desktopPermission.stop_pending?'等待电脑操作授权释放':desktopPermission.operation_active?'停止电脑操作并释放授权':desktopPermission.permission_active?'释放电脑操作授权':'撤销电脑操作许可'):
      retainedDsh?'停止当前 DSH 任务':hermesDraining?'本页已撤回，等待网关回复':localReplyDraining?'等待本机模型结束':waiting?'等待停止回执':localReplyId?'撤回文字回复':'停止任务';
    put('stop-wide',title);
    put('stop-tight',desktopStop?(desktopPermission.stop_pending?'等回执':'停止'):localReplyDraining?'等待':waiting?'等回执':localReplyId?'撤回':'停止');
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
  let micGlyph={state:'unknown',title:'麦克风状态未确认',label:'麦克风状态未确认',pressed:'mixed'};
  let nativeMicClick=false,nativeMicSerial=0,nativeMicRequest=null;
  // ACK is presentation only; the actual own-window native click gate
  // and original Host revision control opening. No fallback HTTP open.
  window.__kwNativeMicAck=(serial,revision,accepted)=>{
    const r=nativeMicRequest;
    if(!r||r.serial!==serial||r.revision!==revision||typeof accepted!=='boolean')return;
    nativeMicRequest=null;r.settle(accepted?'accepted':'rejected');
  };
  function paintMicGlyph(state,title,label=title,pressed='mixed') {
    // Pure appearance and accessible status, never an admission witness.
    // Preserve original action labels in proven states, but do not tell
    // assistive technology that an unproven/pending microphone is on/off.
    if(state==='unknown')label=title;
    if(state==='unknown'||state==='pending')pressed='mixed';
    const button=$('voice');
    button.dataset.micState=state;
    button.setAttribute('title',title);
    button.setAttribute('aria-label',label);
    button.setAttribute('aria-pressed',pressed);
    micGlyph={state,title,label,pressed};
  }
  function render(s) {
    if(!s||typeof s!=='object')return false;
    // Rendering before the next authenticated observation may veto old
    // navigation, never enable it. The ordinary poll of the same actual
    // receipt does not unnecessarily recreate the button or lose focus.
    if(officialTaskNavigation){
      const nav=window.XukongTaskBriefing?.officialTaskNavigationFact?.(s);
      if(!nav||!nav.available||!sameTextTurn(nav,officialTaskNavigation)){
        officialTaskNavigation=null;
      }
    }
    // A non-observe render may invalidate an old child navigation title,
    // never enable one or let a newer task borrow its original session.
    if(clarificationReading&&clarificationReadingFact(s)?.id!==clarificationReading.id)clarificationReading=null;
    parallelNavigation=parallelNavigation.filter(n=>s.independentRoot===true&&Array.isArray(s.independentParallelTasks)&&
      s.independentParallelTasks.some(row=>row?.status==='completed'&&row.available===true&&sameTextTurn(row,n)));
    syncOfficialAppearance(s.officialAppearance);
    jointPreview=jointFact(s);
    const incomingMemory=checkedMemoryFact(s);
    if(incomingMemory&&(!jointMemory||memoryRanks[incomingMemory.state]>=memoryRanks[jointMemory.state]))jointMemory=incomingMemory;
    if(!incomingMemory&&jointMemory)jointMemory={state:jointMemory.state,available:false};
    const officialVoice=window.XukongTaskBriefing?.plainOfficialVoice?.(s)===true;
    officialVoiceGate=officialVoice?(s.voice?.captureOpenAllowed===true&&s.voice.captureOpenReason==='ready'?'ready':
      s.voice?.captureOpenAllowed===false&&Object.hasOwn(captureReasonText,s.voice.captureOpenReason)?s.voice.captureOpenReason:'unknown'):null;
    if(officialMicOpening&&(!officialVoice||Number.isSafeInteger(s.voice?.captureRevision)&&
        s.voice.captureRevision>officialMicOpening.captureRevision||officialVoiceGate!=='ready')){
      officialMicOpening=null;officialMicHint='';
    }
    if(officialMicUnconfirmed!==null&&officialVoice&&
      (Number.isSafeInteger(s.voice?.captureRevision)&&s.voice.captureRevision>officialMicUnconfirmed||officialVoiceGate!=='ready')){
      officialMicUnconfirmed=null;officialMicHint='';
    }
    if(officialMicUnconfirmed!==null&&officialVoice)officialMicHint='开麦状态待确认';
    else if(!officialVoice)officialMicHint='';
    const voiceTeam=window.XukongTaskBriefing?.expectedTeamSource?.(s)==='dsh_voice_team_fixture';
    const voiceScope=window.XukongTaskBriefing?.expectedScopeRequestSource?.(s)===true;
    const scopeFixture=Object.hasOwn(s,'dshNaturalScopeRequestFixture');
    continuousCue=continuousProjection(s.continuousVoice,voiceTeam,voiceScope);
    continuousStandby=Boolean(continuousCue&&s.continuousVoice?.listening===true&&s.continuousVoice?.awake===false&&s.continuousVoice?.directLocalListen!==true&&!directOrdinaryMark(s.continuousVoice));
    localRecognition=Boolean(continuousCue&&s.continuousVoice?.scope==='local_recognition'&&s.continuousVoice?.mode==='chat');
    naturalRecognition=Boolean(continuousCue&&['native_dsh','native_dsh_fixture','native_dsh_team_fixture','native_dsh_scope_request_fixture'].includes(s.continuousVoice?.scope)&&s.continuousVoice?.mode==='chat');
    localCaption=(localRecognition&&s.continuousVoice?.status==='local_text'||naturalRecognition&&s.continuousVoice?.awake===true)&&s.continuousVoice?.listening===true&&
      typeof s.continuousVoice?.transcript==='string'?short(s.continuousVoice.transcript,320):'';
    if(directOrdinaryMark(s.continuousVoice)&&(!directOrdinaryReady(s.continuousVoice)||
        !['partial','final'].includes(s.continuousVoice.transcriptKind)||!continuousAttention(s).caption))localCaption='';
    observeDetailEvidence(s);
    dockVoice=dockVoiceProjection(s);
    if(Object.hasOwn(s,'reminder'))drawReminder(s.reminder,s.reminderSnoozeAvailable);
    if(s.phase==='error'&&!Object.hasOwn(s,'voice')){
      micChoice=null; micConfigured=null; micUnavailableHint=''; showMicUnavailable=false; $('voice').disabled=true;
      put('voice-wide','麦克风状态未确认');
      put('voice-tight','待核实');
      paintMicGlyph('unknown','麦克风状态未确认');
      put('voice-status','');
      $('voice-feedback').hidden=$('voice-status').hidden=true;
    }
    if(Object.hasOwn(s,'voice')){
      const wasActive=voiceActive;
      nativeMicClick=s.voice?.nativeClickToAuthorize===true;
      const active=s.voice?.active===true;
      if(active!==voiceActive)invalidateDraftTransfer();
      voiceActive=active;
      const hint=short(s.voice?.hint,180), stage=s.voice?.stage, revision=s.voice?.captureRevision;
      const confirmedInactive=s.voice?.active===false&&Number.isSafeInteger(revision)&&revision>0;
      const confirmedClosed=confirmedInactive&&stage==='off'&&hint==='麦克风已关闭。';
      const confirmedExpired=confirmedInactive&&stage==='expired';
      const ordinaryVoice=s.dshTextOnly===true&&s.dshTextReceiver==='deepseek'&&
        s.officialOrdinaryInput?.connected===true&&s.officialOrdinaryInput.voiceAvailable===true;
      if(ordinaryVoice&&confirmedClosed&&(wasActive||ordinaryPriorMicStage==='releasing'))
        ordinaryMicClosedUntil=performance.now()+2500;
      else if(!ordinaryVoice||active)ordinaryMicClosedUntil=0;
      ordinaryPriorMicStage=ordinaryVoice?stage:null;
      // Routine listening/closing already has a small, real status and
      // mic glyph. A second independent card can cover a fixed result.
      // Keep real errors, unknown release, and explicit unavailable hints.
      const routineOrdinary=ordinaryVoice&&!['error','release_unknown','dictation_release_unknown','expired'].includes(stage);
      const unavailable=s.voice?.available===false&&s.voice?.active===false&&stage==='off';
      if(!unavailable)showMicUnavailable=false;
      micUnavailableHint=unavailable?(hint||'本机麦克风未配置，未开启。'):'';
      const showVoiceHint=showMicUnavailable||(!routineOrdinary&&s.voice?.available===true&&Boolean(hint)&&
        (confirmedClosed||confirmedExpired||['starting','wake','instruction','decoding','releasing','release_unknown','error'].includes(stage)));
      // The provisional text is never copied to the composer or the draft card.
      const partial=active&&stage==='instruction'&&micPending?.enabled!==false&&
        typeof s.voice?.partial==='string'?s.voice.partial:'';
      // Read 37 code points' worth of UTF-16 from the end, not an older prefix.
      // Any split surrogate at the start lies outside the 36 displayed points.
      const tail=Array.from(partial.slice(-74));
      put('voice-status',partial?'临时转写（未提交任务）　'+
        (tail.length>36?'…':'')+tail.slice(-36).join(''):(unavailable?(showMicUnavailable?micUnavailableHint:''):hint));
      $('voice-feedback').hidden=$('voice-status').hidden=!showVoiceHint;
      if(confirmedClosed&&$('notice').textContent==='已请求关闭麦克风。')
        notice('');
      const live=active&&['wake','instruction','decoding'].includes(stage);
      const unknown=['release_unknown','dictation_release_unknown'].includes(stage);
      const blocked=unknown||stage==='releasing';
      const [wide,tight,label]=unavailable?['麦克风未配置','未配置','麦克风未配置']:
        unknown?['麦克风关闭未确认','待核实','麦克风关闭未确认']:
        blocked?['正在关闭麦克风','关麦中','正在关闭麦克风']:
        live?['麦克风已开 · 静音','麦已开','语音静音']:
        active?['正在开启麦克风 · 取消','开麦中','取消开启本机语音']:
        ['开启本机语音','开麦','开启本机语音'];
      put('voice-wide',wide);
      put('voice-tight',tight);
      micConfigured=s.voice?.available===true?true:unavailable?false:null;
      const direction=confirmedExpired||['off','error'].includes(stage)?true:
        ['starting','wake','instruction','decoding'].includes(stage)?false:null;
      const actualOpen=direction===true&&(officialVoice||jointPreview!==null);
      const jointBlocked=jointPreview!==null&&jointPreview.phase!=='voice'&&direction!==false;
      const openBlocked=actualOpen&&(officialVoiceGate!=='ready'||Boolean(officialMicOpening)||officialMicUnconfirmed!==null||
        jointPreview!==null&&jointPreview.voiceAvailable!==true);
      micChoice=micConfigured&&Number.isSafeInteger(revision)&&revision>=0&&direction!==null&&
        !openBlocked&&!jointBlocked?{enabled:direction,captureRevision:revision}:null;
      $('voice').disabled=blocked||openBlocked||jointBlocked||(micConfigured&&!micChoice);
      const sessionEnded=(localRecognition||naturalRecognition)&&s.continuousVoice?.requested===true&&!s.continuousVoice?.listening&&confirmedInactive&&stage==='off';
      if(sessionEnded){
        micChoice=null;$('voice').disabled=true;
        put('voice-wide','本次本地识别已关闭');put('voice-tight','已关闭');
      }
      const knownRevision=Number.isSafeInteger(revision)&&revision>=0;
      const opening=knownRevision&&micPending?.enabled===true&&revision<=micPending.captureRevision;
      const closing=knownRevision&&dockMuteRevision!==null&&revision<=dockMuteRevision;
      const glyph=unavailable?'unavailable':unknown?'unknown':
        opening||closing||stage==='releasing'||stage==='starting'&&micConfigured===true?'pending':
        live&&micConfigured===true&&knownRevision&&revision>0?'on':
        s.voice?.active===false&&micConfigured===true&&knownRevision&&['off','expired','error'].includes(stage)?'off':'unknown';
      const visualTitle=sessionEnded?'本次本地识别已关闭':glyph==='unknown'&&!unknown?'麦克风状态未确认':
        glyph==='pending'&&closing?'关麦待确认':glyph==='pending'&&opening?'正在申请开启麦克风':wide;
      const closedTitle=jointBlocked?(jointVoiceWait[jointPreview.voiceState]||'本轮语音不可用'):
        openBlocked?(officialMicOpening?'正在开麦':officialMicUnconfirmed!==null?'开麦状态待确认':captureReasonText[officialVoiceGate]||'语音暂不可用'):null;
      if(closedTitle)paintMicGlyph(officialMicOpening?'pending':'off',closedTitle,closedTitle,'false');
      else {
        // The one existing icon exposes its full scope before activation,
        // without a separate modal or a second consent button.
        const scope=nativeMicClick&&glyph==='off'&&micChoice?.enabled===true&&typeof s.voice.scopeHint==='string'?
          short(s.voice.scopeHint,240):null;
        paintMicGlyph(glyph,scope?visualTitle+'：'+scope:visualTitle,
          scope?label+'。'+scope:glyph==='pending'&&(opening||closing)?visualTitle:label,blocked?'mixed':String(voiceActive));
      }
    }
    if(officialOrdinaryInput!==null&&!officialOrdinaryInput.voiceAvailable){
      micChoice=null;$('voice').disabled=true;paintMicGlyph('unavailable','普通语音尚未接入');
    }
    if((jointPreview||officialVoice)&&!Object.hasOwn(s,'voice')){
      micChoice=null;$('voice').disabled=true;paintMicGlyph('unknown','语音可用性待确认');
    }
    if(Object.hasOwn(s,'voiceDraft')){
      const d=s.voiceDraft;
      if(draftTransfer&&d&&(d.id!==draftTransfer.id||d.text!==draftTransfer.text))invalidateDraftTransfer();
      updateDraft(d&&typeof d.id==='string'&&d.id!==retiredDraftId&&typeof d.text==='string'?d:null);
      drawDraft();
    }
    if(s.phase==='error'&&!Object.hasOwn(s,'voiceDraft'))invalidateDraftTransfer();
    if(!Object.hasOwn(s,'phase')){dockVoice=null;drawDockVoice();return false;}
    const p=typeof s.phase==='string' && Object.hasOwn(aliases,s.phase)?aliases[s.phase]:s.phase;
    if(typeof p!=='string'||!Object.hasOwn(phases,p)){dockVoice=null;drawDockVoice();return false;}
    plainVoiceMode=window.XukongTaskBriefing?.plainOfficialVoice?.(s)===true;
    plainRealMode=window.XukongTaskBriefing?.plainRealText?.(s)===true;
    independentRootMode=s.independentRoot===true;
    const dp=s.independentDesktopPermission;
    desktopPermission=independentRootMode&&dp&&typeof dp==='object'&&
      (Object.keys(dp).length===3||Object.keys(dp).length===4&&typeof dp.product_consent_active==='boolean')&&
      ['permission_active','operation_active','stop_pending'].every(k=>typeof dp[k]==='boolean')&&
      Object.keys(dp).every(k=>['permission_active','operation_active','stop_pending','product_consent_active'].includes(k))?dp:null;
    const own=window.XukongTaskBriefing?.rootWorkFact?.(s);
    ownWorkStatus=own&&s.independentRootWork?.status==='running'?own.summary:'';

    plainTerminalReply=window.XukongTaskBriefing?.plainCompleted?.(s)===true;
    const ordinary=s.officialOrdinaryInput;
    officialOrdinaryInput=plainRealMode&&ordinary&&typeof ordinary==='object'&&
      Object.keys(ordinary).length===3&&['available','connected','voiceAvailable'].every(k=>typeof ordinary[k]==='boolean')?ordinary:null;
    const preview=s.officialTextPreview;
    // This fact exposes only the explicit native launch's remaining
    // one-text allowance, not service readiness or an automatic action.
    const previewFact=plainRealMode&&s.officialReplyVisualReplay!==true&&preview!==null&&typeof preview==='object'&&
      Object.keys(preview).length===1&&Object.hasOwn(preview,'available')&&typeof preview.available==='boolean'?preview.available:null;
    if(previewFact===false&&pairedTextDisposition===null)pairedTextDisposition='unavailable';
    officialTextPreview=plainRealMode&&officialTextPreview===false?false:previewFact;
    document.body.dataset.plainRealText=String(plainRealMode);
    document.body.dataset.officialReplyVisualReplay=String(s.officialReplyVisualReplay===true&&plainRealMode);
    if(plainRealMode&&!$('panel').hidden&&(petView==='tasks'||petView==='detail'))panel(false,false);
    window.XukongTaskReview?.draw(plainRealMode?null:s.taskReview);
    window.XukongTaskReview?.drawVision?.(s.visionReview,command);
    const id=typeof s.taskId==='string'||Number.isSafeInteger(s.taskId)?s.taskId:null;
    // Missing or invalid authority never reuses the last displayed revision.
    dshTask=dshWitness(s.dshTask);
    textOnlyMode(s.dshTextOnly===true||scopeFixture,s.dshTextReceiver,s.dshTeamMode,voiceTeam);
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
    const unconfirmedVoiceTeamReply=Object.hasOwn(s,'dshNaturalTeamFixture')&&s.replySource==='dsh_text_reply'&&
      !window.XukongTaskBriefing?.teamFact(s);
    const scopeRequest=voiceScope?window.XukongTaskBriefing?.scopeRequestFact?.(s):null;
    const unconfirmedScopeReply=scopeFixture&&s.replySource==='dsh_text_reply'&&!scopeRequest;
    const localReply=!unconfirmedVoiceTeamReply&&!unconfirmedScopeReply&&p==='done' &&id===null&&(s.replySource==='local_chat'||s.replySource==='dsh_text_reply')&&
      s.receiptCurrent!==true&&Boolean(short(s.detail,4000).trim());
    const observationResume=p==='done'&&id===null&&s.receiptCurrent===false&&
      s.replySource==='observation_resume'&&Boolean(short(s.detail,4000).trim());
    const projected=unconfirmedVoiceTeamReply||unconfirmedScopeReply?{label:'本机结果未核实',ignoreDetail:true,fallback:'未取得同一轮有效 DSH 回执，请先核对。'}:
      observationResume?{label:'观察续办（只读）',chip:'观察续办'}:
      mock.terminal?{label:mock.terminal,chip:'已取消'}:
      mock.reply?{label:'已收到模拟答复',chip:'模拟答复'}:
      clarification?{label:'需要补充',chip:'待补充'}:
      localRejection?{label:'未执行'}:
      hermesDraining?{label:'本页已撤回，服务端状态未知',chip:'已撤回'}:
      localReplyDraining?{label:'文字回复已撤回，等待模型',chip:'已撤回'}:
      replyWithdrawn?{label:'文字回复已撤回',chip:'已撤回'}:
      hermesWithdrawn?{label:'已撤回本地显示',chip:'已撤回'}:
      hermesTextReply?{label:'Hermes 文本答复（非操作回执）',chip:'Hermes 答复'}:
      localReply?{label:scopeRequest?.need?'范围待核对 · 尚未获准':'文字回复'}:stopProjection(s,p,id);
    const readOnly=readOnlyQuery(s,p,id);
    drawMonitorStop(s,p,id);
    const label=readOnly?.label||(projected?projected.label:phases[p][0]);
    const plainReply=plainRealMode?window.XukongTaskBriefing.plainRealReplyText(s):'';
    const d=(projected?.ignoreDetail?'':plainReply||short(s.detail,4000).trim())||projected?.fallback||phases[p][1];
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
    taskChip=s.officialReplyVisualReplay===true&&plainRealMode?'本轮结果预览':p==='idle'||plainRealMode?'虚空叩问':(readOnly?.chip||projected?.chip||label);
    target=Number.isFinite(s.x)&&Number.isFinite(s.y)?{x:s.x,y:s.y}:null;place();buttons();
    if(split){
      put('keyboard-receipt',plainRealMode?(p==='thinking'?'正在处理你的问题…':p==='done'?'答复已完成。':p==='error'?'这次没有取得完整答复。':''):
        p==='idle'?'':short(label+'：'+d,130));
      $('keyboard-detail').hidden=plainRealMode||(p==='idle'&&!dshTask);
      $('keyboard-close').hidden=plainRealMode;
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
    else {
      if(continuousStandby&&micChoice?.enabled===false)
        command('voice_attention',{captureRevision:micChoice.captureRevision});
      shortcuts=!shortcuts;
    }
    syncShortcuts();drawDockVoice();
  };
  $('close-panel').onclick=()=>panel(false,true);
  $('snooze-reminder').onclick=snooze;
  $('snooze-reminder').addEventListener('keydown',e=>{
    if(e.repeat&&(e.key==='Enter'||e.key===' '))e.preventDefault();
  });
  $('dismiss').onclick=dismissReminder;
  $('dismiss').addEventListener('keydown',e=>{
    if(e.repeat&&(e.key==='Enter'||e.key===' '))e.preventDefault();
  });
  function updateComposerButtons() {mockElements();drawDraft()}
  function composerStatus(text, specific=false) {
    reviewHint=specific;put('composer-status',text);
    if(plainRealMode&&text&&(specific||/^(?:请先|先撤回|未|本次文字未接收|确认超时|已收到文字，但)/u.test(text)))
      notice(text);
  }
  function invalidateReviewHint() {
    reviewContext={};
    if(reviewHint)composerStatus(rejectedText);
  }
  $('message').addEventListener('keydown',e=>{
    if(officialOrdinaryInput!==null&&e.isTrusted&&!e.repeat&&!e.isComposing&&!composing&&
       e.key==='Enter'&&(e.ctrlKey||e.metaKey)){
      e.preventDefault();$('composer').onsubmit(e)
    }
  });
  $('composer').onsubmit=e=>{
    e.preventDefault();
    const input=$('message'), raw=input.value, text=raw.trim();
    if(composing||imeEnter){composerStatus('请先确认输入法候选字，再点发送。本次文字没有提交。');return;}
    if(!text||textAttempt||input.readOnly||mockAttempt?.kind==='external_request')return;
    if(memoryAvailable()){
      if(!e.isTrusted||document.hidden||!document.hasFocus()||$('panel').hidden||petView!=='keyboard')return;
      const state=jointMemory.state;
      const p=state==='ready_remember'?/^(?:请|帮我)?记住([：:\s]*)(.*)$/u:/^(?:(?:请|帮我)?查找(?:并显示)?[：:]\s*[^\s].*|(?:请)?你还记得.+?吗[？?]?)$/u;
      const matched=p.exec(text), explicit=state==='ready_remember'&&matched&&/[：:]/u.test(matched[1]);
      const body=state==='ready_remember'&&matched?(explicit?matched[2]:matched[2].replace(/[。！？!?]+$/u,'')).trim():'';
      const ambiguous=state==='ready_remember'&&matched&&(!/[\p{L}\p{N}\p{S}]/u.test(body)||
        !explicit&&(/[？?]/u.test(matched[2])||['了','吗','么','了吗','了么','了没','了没有','了没有呢','没','没有','什么','了什么'].includes(body)));
      if(!matched||ambiguous){composerStatus(state==='ready_remember'?'请输入：记住：新事实':'请输入：查找：刚才的事实');return;}
      const attempt=memoryAttempt=Object.freeze({state,raw,revision:composerRevision});
      updateComposerButtons();buttons();drawDockVoice();
      if(!command('joint_memory',{text},outcome=>{
        if(memoryAttempt!==attempt)return;
        memoryAttempt=null;if(outcome!=='rejected')memorySpent.add(state);
        if(outcome==='accepted'&&composerRevision===attempt.revision&&input.value===attempt.raw){
          input.value='';composerRevision++;
        }
        composerStatus(outcome==='accepted'?'等待本机实际记忆回执':outcome==='rejected'?'本次未接收，输入已保留':'提交状态待核对，勿重复');
        updateComposerButtons();buttons();drawDockVoice();
      })){memoryAttempt=null;updateComposerButtons();buttons();drawDockVoice();}
      return;
    }
    if(pairedTextUnavailable()||ordinarySendBlocked())return;
    acceptedDsh=null;
    invalidateDraftTransfer();
    // Only the user's explicit correction or their exact, confirmed bound
    // listening draft can name a revision. Never repurpose a stale composer
    // for a newly displayed delegation; the Host independently validates it.
    const voiceProof=composerVoice&&composerVoice.text===raw?composerVoice:null;
    const explicit=officialTextPreview===true||officialOrdinaryInput!==null?null:text.match(/^DSH\s+改口\s+(.+)$/isu);
    const boundVoice=voiceProof?.dshTask;
    const witness=boundVoice||composerDraftDsh||composerDsh;
    let kind='text', payload={text};
    if(officialOrdinaryInput!==null&&e.isTrusted&&e.key==='Enter'&&(e.ctrlKey||e.metaKey))payload.newSession=true;
    if(boundVoice||composerDraftDsh||explicit){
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
      pairedText:plainRealMode&&officialTextPreview===true&&kind==='text',ordinary:plainRealMode&&officialOrdinaryInput!==null&&kind==='text',
      life:composerLife,closeOrdinary:split&&plainRealMode&&officialOrdinaryInput!==null&&kind==='text'&&
        e.isTrusted&&!document.hidden&&document.hasFocus()&&petView==='keyboard'&&!$('panel').hidden,
      nativeBrief:split&&nativeDshTextOnly&&kind==='text'&&
        (officialOrdinaryInput!==null||officialTextPreview===true||/^DSH\s+/iu.test(text))&&
        e.isTrusted&&petView==='keyboard'&&!$('panel').hidden};
    approvalFocus=e.isTrusted&&!document.hidden&&document.hasFocus()&&document.activeElement===input&&!taskId&&
      !['awaiting_approval','acting','stopping','thinking'].includes(phase)?
      {attempt,revision:composerRevision,reviewTaskId:null,expires:performance.now()+3500}:null;
    updateComposerButtons();
    const settled=(outcome,receipt)=>{
      if(textAttempt!==attempt)return;
      // Only the corresponding local POST acknowledgement. Retain a
      // draft on uncertain delivery; do not infer an accepted model call
      // or reopen this one-shot composer while waiting for another poll.
      if(attempt.pairedText&&outcome!=='rejected')
        pairedTextDisposition=outcome==='accepted'?'accepted':'unconfirmed';
      if(attempt.ordinary&&['unknown','timeout'].includes(outcome))ordinaryUnknown=attempt.raw.trim();
      textAttempt=null;
      updateComposerButtons();
      if(outcome!=='accepted'&&approvalFocus?.attempt===attempt)approvalFocus=null;
      if(outcome==='accepted'){
        if(attempt.closeOrdinary&&receipt?.dshDisplay==='not_connected'){
          // The receiver explicitly reports no delivery, not a successful
          // handoff. Preserve the draft; normal manual retry remains possible.
          if(approvalFocus?.attempt===attempt)approvalFocus=null;
          composerStatus('已收到文字，但本机未连接 DSH 模型。没有发送给模型。');return;
        }
        if(composerRevision===attempt.revision&&input.value===attempt.raw&&
           (!attempt.closeOrdinary||composerLife===attempt.life)){
          const closeOrdinary=attempt.closeOrdinary&&composerLife===attempt.life&&
            petView==='keyboard'&&!$('panel').hidden&&!document.hidden&&!composing;
          input.value='';
          if(plainRealMode)mockElements();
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
          composerStatus(receipt?.dshDisplay==='not_connected'?'已收到文字，但本机未连接 DSH 模型。没有发送给模型。':receivedText);
          showAcceptedDsh();
          if(closeOrdinary){
            // Root acknowledgement is enough to close this exact original
            // editor; it need not create a DSH session. No newly opened
            // editor or changed draft is closed by the old acknowledgement.
            shortcuts=false;panel(false,false);
          }else if(attempt.nativeBrief&&acceptedDsh&&Number.isSafeInteger(receipt?.dshTextTurn)&&receipt.dshTextTurn>0){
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
        composerStatus(taskStillPending?'先撤回当前待确认任务，再发送已保留的文字。':rejectedText,Boolean(taskStillPending));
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
    requestVoiceCapture(e,gesture);
  };
  function requestVoiceCapture(event=null,gesture=null) {
    if(!micChoice||micButton.disabled)return;
    const before=micPending, previousMute=dockMuteRevision;
    // If the Host already shows the newer capture, a fresh explicit mute
    // cannot be held hostage by a delayed acknowledgment of the old open.
    if(before&&!(before.enabled&&!micChoice.enabled&&micChoice.captureRevision>before.captureRevision))return;
    invalidateDraftTransfer();
    const press=micPending=Object.freeze({...micChoice});
    const oldGlyph=micGlyph;
    paintMicGlyph('pending',press.enabled?'正在申请开启麦克风':'关麦待确认');
    const officialOpen=press.enabled&&plainVoiceMode;
    if(officialOpen){officialMicOpening=press;officialMicHint='';$('voice').disabled=true;drawDockVoice();}
    if(!press.enabled) {
      dockMuteRevision=press.captureRevision;
      put('voice-status','正在请求关麦。');
      drawDockVoice();publishOrbMotion();
    }
    const settle=outcome=>{
      if(micPending!==press)return;
      micPending=null;
      if(outcome!=='accepted'){
        micChoice=null; $('voice').disabled=true;paintMicGlyph('unknown','麦克风状态未确认');
        if(officialOpen){officialMicOpening=null;if(outcome!=='rejected')officialMicUnconfirmed=press.captureRevision;officialMicHint=outcome==='rejected'?'开麦未获准':'开麦状态待确认';drawDockVoice();}
      }
      if(outcome==='rejected')notice('麦克风状态已变化；未执行旧请求。正在刷新状态，不会自动重试。');
      else if(outcome!=='accepted')notice('暂未确认本次操作；正在刷新状态，不会自动重试。');
    };
    let submitted=false;
    if(press.enabled&&nativeMicClick){
      // Actual native window: only the trusted mic button activation from
      // the existing gesture path can request the private native callback.
      // A web/HTTP client cannot assert this authority or open the device.
      const bridge=window.webkit?.messageHandlers?.xukongVoiceClick;
      const pointer=event?.detail>0||Boolean(event?.pointerType);
      if(event?.isTrusted&&gesture&&((pointer&&!gesture.key&&Number.isFinite(event.clientX)&&Number.isFinite(event.clientY))||
          (!pointer&&gesture.key))&&typeof bridge?.postMessage==='function'){
        const serial=++nativeMicSerial,rev=press.captureRevision;
        const req=nativeMicRequest={serial,revision:rev,settle};
        try{
          bridge.postMessage(JSON.stringify([serial,rev,pointer?'pointer':'key',
            pointer?event.clientX:null,pointer?event.clientY:null]));
          submitted=true;
          setTimeout(()=>{if(nativeMicRequest===req){nativeMicRequest=null;settle('unknown')}},3000);
        }catch{if(nativeMicRequest===req)nativeMicRequest=null;}
      }
    }else submitted=command('voice_capture',press,settle); // Closing is always available.
    if(!submitted){
      micPending=before; dockMuteRevision=previousMute;
      if(officialOpen){officialMicOpening=null;officialMicHint='未连接，未开麦';$('voice').disabled=true;}
      drawDockVoice();publishOrbMotion();
      if(!officialOpen)paintMicGlyph(oldGlyph.state,oldGlyph.title,oldGlyph.label,oldGlyph.pressed);
      else paintMicGlyph('unknown','语音状态待确认');
    }else if(officialOrdinaryInput===null)notice(press.enabled?'已申请打开本机麦克风。':'已请求关闭麦克风。');
  }
  function composerEdited() {
    if(acceptedDsh&&$('composer-status').textContent===readyText)composerStatus('');
    acceptedDsh=null;
    composerRevision++;approvalFocus=null;invalidateDraftTransfer();invalidateReviewHint();
    composerVoice=null;
    if(!composerInput.value){composerDsh=composerDraftDsh=null;composerDshBound=false;}
    else if(!composerDshBound){composerDsh=dshTask;composerDshBound=true;}
    if(plainRealMode)mockElements();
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
    const attempt=draftTransfer={id:d.id,text:d.text,dshTask:dshWitness(d.dshTask),dshVoiceSource:d.dshVoiceSource===true,valid:true};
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
      input.focus();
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
    if(desktopStopPreferred()){
      const productOnly=desktopPermission?.product_consent_active===true&&!desktopPermission.permission_active&&!desktopPermission.operation_active&&!desktopPermission.stop_pending;
      command('independent_desktop_stop',{},outcome=>notice(productOnly?
        (outcome==='accepted'?'已申请撤销电脑操作许可。':'电脑操作许可撤销待核实。'):
        (outcome==='accepted'?'已申请释放电脑操作授权，等待实际回执。':'电脑操作授权释放待核实。')));return;
    }
    if(taskId===null&&dshTask){
      const owner=dshTask;
      const card=briefModel?.view(performance.now()).records.find(c=>c.current&&c.kind==='dsh'&&sameDsh(c,owner));
      if(command('dsh_stop',owner,outcome=>{
        if(orbMotionEnabled&&(sameDsh(owner,orbMotionStop)||sameDsh(owner,dshTask))){
          orbMotionStop={...owner,status:outcome==='accepted'?'local_revoked':'unknown'};
          publishOrbMotion();
        }
        // Host only accepts this exact id/revision after durable revoke. A
        // late accepted reply can label that original card, never a successor.
        // On disconnect/replaced page/reset the old card key is gone.
        if(outcome==='accepted'&&card&&briefModel.confirmDshRevoked(card.key,owner,performance.now()))paintBriefs();
        if(!sameDsh(owner,dshTask))return;
        notice(outcome==='accepted'?'已申请停止本次 DSH 委托，已投递结果仍需核实。':'停止回执未确认，请查看当前委托状态。');
      })){
        // Local display veto only. While this exact Stop awaits durable
        // confirmation, never present a late pre-Stop SDK stage as live.
        // The original Stop control/uncertain outcome is unchanged.
        sdkDetailStopVeto=owner;paintSdkProgress(null);paintBoundDetail();
        if(plainRealMode)paintBriefs();
        if(orbMotionEnabled){
          if(!sameDsh(owner,orbMotionStop))orbMotionStop={...owner,status:'requested'};
          publishOrbMotion();
        }
        notice('正在提交本次委托停止请求。');
      }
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
    if(command('stop',taskId===null?{}:{taskId})){
      if(orbMotionEnabled&&taskId!==null){orbMotionLocalStop=taskId;publishOrbMotion();}
      notice('正在提交停止请求。');
    }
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
  let preferences={...defaults},officialAppearanceActive=false;
  const numberIn=(x,lo,hi,f)=>Number.isSafeInteger(x)&&x>=lo&&x<=hi?x:f;
  try {
    const s=JSON.parse(sessionStorage.getItem(prefKey));
    if(s&&typeof s==='object')preferences={
      translucency:numberIn(s.translucency,0,100,defaults.translucency),
      intensity:numberIn(s.intensity,35,145,defaults.intensity),
      reduce:s.reduce===true,follow:s.follow!==false
    };
  } catch (_) { /* prefer live visual state to unavailable storage */ }
  function syncOfficialAppearance(value) {
    // Only visual values received from the paired Host's exact local cache.
    // No permission, capture, task or control state is affected.
    const keys=['translucency','intensity','reduce','follow'];
    const valid=value&&typeof value==='object'&&!Array.isArray(value)&&Object.keys(value).length===4&&
      keys.every(k=>Object.hasOwn(value,k))&&Number.isSafeInteger(value.translucency)&&value.translucency>=0&&value.translucency<=100&&
      Number.isSafeInteger(value.intensity)&&value.intensity>=35&&value.intensity<=145&&
      typeof value.reduce==='boolean'&&typeof value.follow==='boolean';
    const hadOfficial=officialAppearanceActive;
    officialAppearanceActive=Boolean(valid);
    if(valid){
      const changed=keys.some(k=>preferences[k]!==value[k]);
      if(changed)preferences=Object.fromEntries(keys.map(k=>[k,value[k]]));
      if(changed||!hadOfficial){applyAppearance();put('appearance-status','外观偏好由官方叩问设置管理。');}
    }else if(hadOfficial){applyAppearance();put('appearance-status','官方外观未同步，保留当前外观。');}
  }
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
    const plate=$('reference-canvas');
    const referenceReady=plate&&!plate.hidden&&Boolean($('summon').dataset.referencePose);
    const cap=systemContrast.matches||!(referenceReady||$('summon').dataset.orbReady==='true');
    $('appearance-translucency').value=String(preferences.translucency);
    $('appearance-translucency').disabled=noGlass||officialAppearanceActive;
    $('appearance-translucency-value').value=preferences.translucency+'%';
    $('appearance-intensity').value=String(preferences.intensity);
    $('appearance-intensity').disabled=cap||officialAppearanceActive;
    $('appearance-intensity-value').value=preferences.intensity+'%';
    for(const id of ['translucency','intensity']){
      const el=$('appearance-'+id);
      const pc=(el.valueAsNumber-(+el.min))*100/((+el.max)-(+el.min));
      const fill=pc+'%';
      if(el.style.getPropertyValue('--range-fill')!==fill)el.style.setProperty('--range-fill',fill);
    }
    $('appearance-motion').checked=reduce;
    $('appearance-motion').disabled=systemMotion.matches||officialAppearanceActive;
    $('appearance-follow').checked=preferences.follow&&!reduce&&!cap;
    $('appearance-follow').disabled=reduce||cap||officialAppearanceActive;
    $('appearance-reset').disabled=officialAppearanceActive;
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
      if(show){if(petView==='tasks')clearHistoryPage();detailCardKey=null;paintBoundDetail();if(petView!=='settings')appearanceReturn=petView;petView='settings';}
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
    if(e.isTrusted&&!$('appearance-open').hidden&&!$('panel').hidden){
      const show=$('appearance-settings').hidden;
      setAppearanceOpen(show);
      if(!show&&plainRealMode&&petView==='detail')panel(false,true);
    }
  };
  $('appearance-done').onclick=e=>{if(e.isTrusted){setAppearanceOpen(false);if(plainRealMode&&petView==='detail')panel(false,true);}};
  $('appearance-reset').onclick=e=>{
    if(!e.isTrusted||officialAppearanceActive)return;
    preferences={...defaults};applyAppearance(true);put('appearance-status','已恢复默认外观。');
  };
  for(const id of ['translucency','intensity','motion','follow']){
    const node=$('appearance-'+id);
    node.addEventListener(node.type==='range'?'input':'change',e=>{
      if(!e.isTrusted||node.disabled||officialAppearanceActive||$('appearance-settings').hidden)return;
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
  new MutationObserver(()=>applyAppearance()).observe($('summon'),{attributes:true,attributeFilter:['data-orb-ready','data-reference-pose']});
  applyAppearance();
  window.addEventListener('resize',()=>{place();paintBriefs();});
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







