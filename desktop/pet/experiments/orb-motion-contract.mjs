/* Pure visual projection contract. No authority, listener or renderer.
 * Pass only successful current Host snapshots and private gates already checked
 * by the original render/command path. Neither task authority nor content
 * leaves this reducer; ids are retained only in its in-memory observation. */
const id32=v=>typeof v==='string'&&/^[a-f0-9]{32}$/.test(v);
const id24=v=>typeof v==='string'&&/^[a-f0-9]{24}$/.test(v);
const int=v=>Number.isSafeInteger(v)&&v>0;
const op=v=>['calculator','editor_draft','owned_x11_draft'].includes(v);
const pair=t=>t&&id32(t.taskId)&&int(t.revision)?t.taskId+':'+t.revision:null;
const readOnly=new Set(['visual_progress','local_result_query','monitor_status','calculator_queue','observation_summary','observation_resume']);
const modeSet=new Set(['standby','listening','waiting','thinking','acting','complete','stopping','stopped','failed','uncertain']);
/* Reserved for a future real owned task registry, not present in this Host.
 * Never call this over history cards, all official app sessions, or fake jobs. */
export function aggregateActiveMotion(currentOwnedModes){
  if(!Array.isArray(currentOwnedModes)||currentOwnedModes.some(m=>!modeSet.has(m)))return 'uncertain';
  // One terminal must not produce a whole-ball completion/sleep while a
  // distinct admitted root is still actually working or its state is unknown.
  return ['acting','thinking','waiting','stopping','listening','uncertain'].find(m=>currentOwnedModes.includes(m))||null;
}
export function createOrbMotionProjection(briefing){
  if(!briefing||typeof briefing.textFact!=='function'||typeof briefing.plainCompleted!=='function')
    throw Error('Original briefing proof required');
  let seen=false, mode='uncertain',semantic=null,transition=0,completion=0,high=null,lastLocal=null,stop=null;
  let completedKeys=new Set(),retiredVisual=new Set();
  const emit=(next,key=null,positive=false)=>{
    if(next!==mode||key!==semantic){mode=next;semantic=key;transition++;}
    if(positive&&key&&!completedKeys.has(key)){
      // Initial seed/reopened view is not a new live completion event.
      if(seen)completion++;
      completedKeys.add(key);
      if(completedKeys.size>16)completedKeys.delete(completedKeys.values().next().value);
    }
    seen=true;
    return Object.freeze({mode,transition,completion});
  };
  const update=function(s,gates={}){
    // Gate.stop is from the existing exact own Stop command path, never
    // from a raw phase or a remote/model/renderer-supplied message.
    const sg=gates.stop,k=pair(sg);
    const gateTask=pair(s?.dshTask);
    if(k&&['requested','local_revoked','unknown'].includes(sg.status)&&
       (k===gateTask||k===high?.pair))stop={pair:k,status:sg.status};
    if(gates.connected===false||!s||s.replyRefreshPending===true||s.officialReplyVisualReplay===true)
      return emit('uncertain');
    const p=s.phase,v=s.voice,c=s.continuousVoice,tr=s.taskReview,r=s.receipt;
    if(!['idle','listening','thinking','awaiting_approval','acting','stopping','paused','done','error'].includes(p))return emit('uncertain');
    // Real full-desktop work is owned by the independent RootOwner, not
    // DSH or the legacy local calculator/editor. A current Host
    // observation supplies BOTH the original exact work and native lease
    // state. Acting is the live review/action/readback animation, NOT a
    // claim that a physical input or successful result has been verified.
    const work=s.independentRootWork,dp=s.independentDesktopPermission;
    const nativeFacts=s.independentRoot===true&&dp&&Object.keys(dp).length===3&&
      ['permission_active','operation_active','stop_pending'].every(k=>typeof dp[k]==='boolean')&&
      (!dp.operation_active||dp.permission_active&&!dp.stop_pending);
    const own=briefing.rootWorkFact?.(s),wk=own&&work?.kind==='visual'?pair(work):null;
    if(wk){
      const visualKey='root-visual:'+wk;
      if(!nativeFacts)return emit('uncertain',visualKey);
      if(work.status!=='running'){
        retiredVisual.add(wk);
        if(retiredVisual.size>16)retiredVisual.delete(retiredVisual.values().next().value);
        if(dp.operation_active)return emit('uncertain',visualKey);
        if(dp.stop_pending)return emit('stopping',visualKey);
        // The current Root work may truthfully complete a read-only
        // observation. An acted task still has needs_user_verification;
        // present no positive completion or release proof for that case.
        if(work.status==='completed'&&p==='done')return emit('complete',visualKey,true);
        return emit('uncertain',visualKey);
      }
      if(retiredVisual.has(wk))return emit('uncertain',visualKey);
      if(dp.stop_pending)return emit('stopping',visualKey);
      const ds=gates.desktopStop;
      if(pair(ds)===wk&&['requested','local_revoked','unknown'].includes(ds.status))
        return emit(ds.status==='unknown'?'uncertain':'stopping',visualKey);
      if(['confirming','os_consent','desktop_policy','select_window',''].includes(work.stage))
        return emit('waiting',visualKey);
      if(!dp.operation_active)return emit('uncertain',visualKey);
      if(work.stage==='selected')return emit('waiting',visualKey);
      if(['waiting_model','waiting_after_observation'].includes(work.stage))return emit('thinking',visualKey);
      if(['reviewing','reading_back'].includes(work.stage))return emit('acting',visualKey);
      return emit('uncertain',visualKey);
    }
    // A retained permission or an unbound in-flight lane is not enough
    // to announce active computer control.
    if(s.independentRoot===true&&dp?.operation_active===true)return emit('uncertain');
    const f=briefing.textFact(s),fp=pair(f),key=f&&fp?fp+':'+f.turn:null;
    if(f&&(!f.events||!key||s.dshTextReceiver!=='deepseek'))return emit('uncertain');
    if(f&&high&&(f.turn<high.turn||f.turn===high.turn&&
      (key!==high.key||f.events.length<high.events.length||high.events.some((stage,i)=>stage!==f.events[i]?.stage))))
      return emit('uncertain');
    if(f){
      high={pair:fp,turn:f.turn,key,events:f.events.map(e=>e.stage)};
    }
    if(stop&&gateTask===stop.pair)return emit(stop.status==='unknown'?'uncertain':'stopping',stop.pair);
    if(stop&&gateTask&&gateTask!==stop.pair&&fp===gateTask)stop=null;
    const liveAttention=gates.attention==='listening'&&gates.micMuted!==true&&v?.available===true&&v.active===true&&
      int(v.captureRevision)&&v.stage==='instruction'&&c?.requested===true&&c.sourceOpened===true&&
      c.listening===true&&c.awake===true&&c.remainingSeconds>0&&c.localDiagnostic?.gatePending===false&&
      c.localDiagnostic?.retireReason==null&&c.localDiagnostic?.directFinalPublished!==true;
    const ordinaryAttention=gates.attention==='listening'&&gates.micMuted!==true&&
      s.officialOrdinaryInput?.connected===true&&s.officialOrdinaryInput.voiceAvailable===true&&
      v?.available===true&&v.active===true&&int(v.captureRevision)&&v.stage==='instruction'&&!c;
    const local=id24(s.taskId)?s.taskId:null;
    if(local&&tr?.schema===1&&tr.local===p&&op(tr.operation)&&tr.receipt==='none'&&
       ['acting','awaiting_approval','stopping'].includes(p)&&s.receiptCurrent===false){
      lastLocal=local;
      return emit(p==='acting'?'acting':p==='stopping'?'stopping':'waiting','local:'+local);
    }
    if(p==='stopping'||s.localReplyDraining===true)return emit('stopping',gateTask);
    // A trusted current onset can veto the old reply without completing it.
    if(c?.status==='pause_unconfirmed'||c?.status==='stop_unconfirmed')return emit('uncertain',gateTask);
    if(s.dshTask?.paused===true)return emit(liveAttention&&['speech_onset','speech_paused','listening'].includes(c?.status)?'listening':'uncertain',gateTask);
    if(f?.status==='waiting'){
      if(c&&c.ordinaryTaskCaptureRelease==='pending')return emit('waiting',key);
      const last=f.events.at(-1)?.stage;
      return emit(last==='model_step'?'thinking':'waiting',key);
    }
    if(p==='thinking'&&s.taskId===null&&id24(s.localReplyId))
      return emit(s.independentRoot===true?'thinking':'waiting','text:'+s.localReplyId);
    if(stop&&!gateTask&&!local&&p!=='thinking'&&p!=='acting'){
      if(stop.status==='local_revoked'&&p==='done')return emit('stopped',stop.pair);
      return emit('uncertain',stop.pair);
    }
    if(readOnly.has(s.replySource))return emit('uncertain');
    // The actual separate original memory command is M0, not a model
    // step. The old text terminal remains the prerequisite, while only
    // the Host's validated owner/receipt state projects the next action.
    const jm=s.officialJointMemory,j=s.officialJointPreview;
    if(f?.status==='reply'&&key&&j?.phase==='text'&&jm&&Object.keys(jm).length===2&&
      typeof jm.available==='boolean'&&jm.available===['ready_remember','ready_find'].includes(jm.state)){
      if(jm.state==='ready_remember')return emit('standby');
      if(['remembering','finding'].includes(jm.state))return emit('waiting','local-memory:'+key+':'+jm.state);
      if(['ready_find','complete'].includes(jm.state))return emit('complete','local-memory:'+key+':'+jm.state,true);
      if(['unknown','closed'].includes(jm.state))return emit('uncertain');
    }
    const rootReply=briefing.rootReplyFact?.(s);
    if(rootReply)return emit('complete','root:'+rootReply.taskId,true);
    if(f?.status==='reply'){
      // P7 official voice requires same natural terminal, known normal mic
      // release and count identity. A future continuous profile must have
      // its own real terminal proof; don't relax this single-shot helper.
      if(briefing.plainOfficialVoice(s)&&!briefing.plainCompleted(s))return emit('uncertain',key);
      if(!briefing.plainContentText(s)||!briefing.plainRealReplyText(s,f)||f.events.at(-1)?.stage!=='reply')
        return emit('uncertain',key);
      return emit('complete',key,true);
    }
    if(f?.status==='failed')return emit('failed',key);
    const localReceipt=s.receiptCurrent===true&&r&&id24(r.taskId)&&tr?.schema===1&&
      (s.taskId===null||s.taskId===r.taskId)&&(!lastLocal||lastLocal===r.taskId);
    if(localReceipt&&p==='done'&&r.status==='verified'&&tr.receipt==='verified'&&
      (r.taskKind==='calculator'&&r.evidence==='native-calculator-display'||
       r.taskKind==='editor_draft'&&(r.evidence==='native-editor-readback'||
         r.app==='X11OwnedDraft'&&r.evidence==='owned-x11-pixel-readback')))
      return emit('complete','local:'+r.taskId,true);
    if(localReceipt&&p==='paused'&&(r.status==='not-started'&&tr.receipt==='not-started'||
       r.status==='stopped'&&r.stopConfirmed===true&&tr.receipt==='stopped'))
      return emit('stopped','local:'+r.taskId);
    if(localReceipt&&p==='error'&&tr.receipt==='unavailable')return emit('failed','local:'+r.taskId);
    if(p==='paused'||p==='error'||gateTask||local||s.receiptCurrent===true||
       ['release_unknown','releasing','dictation_release_unknown'].includes(v?.stage))return emit('uncertain',gateTask);
    if(liveAttention||ordinaryAttention)return emit('listening');
    if(c?.localDiagnostic?.directFinalPublished===true&&c?.requested===true&&c?.naturalAcceptedTurns===0&&c?.listening===true)
      return emit('waiting'); // sealed local audio waiting to be admitted, NOT a task or another utterance
    if(p==='idle'&&s.taskId===null&&s.receiptCurrent===false&&!s.localReplyId&&
       !s.externalActive&&!s.externalBusy&&s.localReplyDraining!==true&&
       (!c||c.awake===false)&&!['starting','instruction','decoding'].includes(v?.stage))
      return emit('standby');
    return emit('uncertain');
  };
  return Object.freeze({update});
}
