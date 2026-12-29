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
const modeSet=new Set(['standby','listening','waiting','thinking','acting','complete','stopping','stopped','failed','uncertain','approving','verifying','clarifying']);
/* Reserved for a future real owned task registry, not present in this Host.
 * Never call this over history cards, all official app sessions, or fake jobs. */
export function aggregateActiveMotion(currentOwnedModes){
  if(!Array.isArray(currentOwnedModes)||currentOwnedModes.some(m=>!modeSet.has(m)))return 'uncertain';
  // One terminal must not produce a whole-ball completion/sleep while a
  // distinct admitted root is still actually working or its state is unknown.
  return ['acting','thinking','waiting','stopping','listening','approving','verifying','clarifying','uncertain'].find(m=>currentOwnedModes.includes(m))||null;
}
export function createOrbMotionProjection(briefing){
  if(!briefing||typeof briefing.textFact!=='function'||typeof briefing.plainCompleted!=='function')
    throw Error('Original briefing proof required');
  let seen=false, mode='uncertain',semantic=null,transition=0,completion=0,high=null,lastLocal=null,stop=null;
  let completedKeys=new Set();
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
      v?.available===true&&v.active===true&&int(v.captureRevision)&&v.stage==='instruction'&&!c&&
      ['speech','waiting_tail','previewing','transcribing','waiting_host'].includes(v.ordinaryStage);
    const local=id24(s.taskId)?s.taskId:null;
    const ordinaryQuiet=s.officialOrdinaryInput?.connected===true&&!c&&((v?.stage==='instruction'&&v.active===true&&v.ordinaryStage==='listening')||(v?.stage==='off'&&v.active===false));
    const idleQuiet=ordinaryQuiet&&!local&&!s.localReplyId&&!s.externalActive&&!s.externalBusy&&s.localReplyDraining!==true&&s.receiptCurrent===false&&!s.independentDesktopPermission?.operation_active&&!s.independentDesktopPermission?.stop_pending&&['idle','done'].includes(p);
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
    if(rootReply){const status=s.independentRootReply.status;return emit(status==='clarify'?'clarifying':status==='blocked'?'failed':'complete','root:'+rootReply.taskId,status==='reply');}
    const rootWork=briefing.rootWorkFact?.(s);
    if(rootWork){const w=s.independentRootWork,k='root-work:'+w.taskId;if(w.status==='running'){const stage=w.stage;return emit(stage==='confirm'||stage==='awaiting_user'?'approving':stage==='verifying'||stage==='verify'?'verifying':stage==='acting'||stage==='executing'?'acting':'thinking',k)}if(w.status==='completed')return emit('complete',k,true);if(w.status==='withdrawn')return emit('stopped',k);if(w.status==='needs_user_verification')return emit('clarifying',k);return emit(w.status==='unknown'?'uncertain':'failed',k);}

    if(f?.status==='reply'){
      // P7 official voice requires same natural terminal, known normal mic
      // release and count identity. A future continuous profile must have
      // its own real terminal proof; don't relax this single-shot helper.
      if(briefing.plainOfficialVoice(s)&&!briefing.plainCompleted(s))return emit(idleQuiet?'standby':'uncertain',key);
      if(!briefing.plainContentText(s)||!briefing.plainRealReplyText(s,f)||f.events.at(-1)?.stage!=='reply')
        return emit(idleQuiet?'standby':'uncertain',key);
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
    const foreground=briefing.foregroundFirstAnswer?.(s);
    if(foreground)return emit('complete','first:'+foreground,true);
    if(c?.localDiagnostic?.directFinalPublished===true&&c?.requested===true&&c?.naturalAcceptedTurns===0&&c?.listening===true)
      return emit('waiting'); // sealed local audio waiting to be admitted, NOT a task or another utterance
    if(p==='idle'&&s.taskId===null&&s.receiptCurrent===false&&!s.localReplyId&&
       !s.externalActive&&!s.externalBusy&&s.localReplyDraining!==true&&
       (!c||c.awake===false)&&(ordinaryQuiet||!['starting','instruction','decoding'].includes(v?.stage)))
      return emit('standby');
    return emit('uncertain');
  };
  return Object.freeze({update});
}
