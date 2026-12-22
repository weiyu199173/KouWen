'use strict';

// The lease/proposal handles stay in this page's memory. UI events do not
// confer OS focus or task permissions; only an opt-in built-in list uses this.
function createOrderPreviewPublisher(key, ready, seenSeq = () => 0, onStop) {
  const button=document.getElementById('order-preview-share');
  if(!button || !key) return null;
  const status=document.getElementById('order-preview-share-status');
  const planOut=document.getElementById('order-plan-fixture');
  const draftButton=document.getElementById('order-draft-source');
  const draftStatus=document.getElementById('order-draft-source-status');
  let draftAvailable=false, stageAttempt=null, copiedRevision=0;
  function draftNote(text){if(draftStatus)draftStatus.textContent=text;}
  function drawDraft(){
    if(!draftButton)return;
    draftButton.hidden=!draftAvailable;
    const guide=document.getElementById('order-draft-source-guide');
    if(guide)guide.hidden=!draftAvailable;
    draftButton.disabled=!source||Boolean(stageAttempt)||source.revision===copiedRevision;
    draftButton.textContent=source?'留作历史草稿：'+source.candidateId:'留作历史草稿（需先核对）';
  }
  async function stageDraft(e){
    if(!e.isTrusted||!draftAvailable||stageAttempt||!lease||!ready())return;
    const chosen=source, owner=lease;
    if(!chosen||chosen.revision===copiedRevision||!chosen.current())return;
    const attempt=stageAttempt={};
    drawDraft();draftNote('正在核对本轮编号，尚未确认复制。');
    const signal=AbortSignal.timeout(700), ends=performance.now()+700;
    try{
      const ack=await post({kind:'draft_stage',lease:owner,revision:chosen.revision,
        candidateId:chosen.candidateId,seenSeq:seenSeq()},{signal});
      if(stageAttempt!==attempt||source!==chosen||lease!==owner||!ready()||!chosen.current())return;
      if(!signal.aborted&&performance.now()<ends&&ack?.revision===chosen.revision&&ack?.candidateId===chosen.candidateId){
        copiedRevision=chosen.revision;
        draftNote('仅保留虚构编号 '+chosen.candidateId+' 作为 12 秒内可领取的历史草稿；未发送、未授权。');
      }else draftNote('未核实复制；不会自动重试。');
    }catch{
      if(stageAttempt===attempt)draftNote('未核实复制；不会自动重试。');
    }finally{
      if(stageAttempt===attempt){stageAttempt=null;drawDraft();}
    }
  }
  if(draftButton){
    let pressed=null;
    draftButton.addEventListener('pointerdown',e=>{
      if(e.isTrusted&&e.isPrimary!==false&&e.button===0)pressed={source,pointer:e.pointerId};
    });
    draftButton.addEventListener('pointercancel',e=>{
      if(e.isTrusted&&!pressed?.key&&pressed?.pointer===e.pointerId)pressed=null;
    });
    draftButton.addEventListener('keydown',e=>{
      if(!e.isTrusted||e.isComposing||!['Enter',' ','Spacebar'].includes(e.key))return;
      if(e.repeat){e.preventDefault();return;}
      pressed={source,key:e.key};
    });
    draftButton.addEventListener('keyup',e=>{
      if(e.isTrusted&&e.key==='Enter'&&pressed?.key==='Enter'&&pressed.used)pressed=null;
    });
    draftButton.onclick=e=>{
      if(!e.isTrusted)return;
      const pointer=Boolean(e.pointerType)||e.detail>0, previous=pressed;
      if(pointer&&previous?.key)return;
      if(!pointer&&previous&&!previous.key){pressed=null;return;}
      if(previous?.key!=='Enter')pressed=null;
      if(previous?.used||previous&&previous.source!==source||
         pointer&&(!previous||Number.isInteger(e.pointerId)&&e.pointerId!==previous.pointer))return;
      if(previous)previous.used=true;
      void stageDraft(e);
    };
  }
  if(draftButton)window.addEventListener('keydown',e=>{
    if(!e.isTrusted||e.repeat||e.ctrlKey||e.altKey||e.metaKey||!e.shiftKey||e.code!=='Enter'
       ||!source||!source.current()||!draftAvailable)return;
    e.preventDefault();void stageDraft(e);
  });
  let plan=null, planAfter=-Infinity, planTimer=null;
  let planReadStarted=-Infinity, displayedRevision=0, dismissed=null, source=null;
  const dismissLabels={
    pending:'本页已撤下规划，等待宿主确认取消。未执行。',
    confirmed:'宿主已确认取消规划。未执行。',
    uncertain:'本页已撤下规划，宿主取消未获确认。未执行。'
  };
  const planLabels={
    recheck_indicator:'核对当前只读指向',
    present_readonly_summary:'显示未确认的只读摘要'
  };
  function showPlan(message){
    if(!planOut)return;
    planOut.hidden=!message;
    if(planOut.textContent!==message)planOut.textContent=message;
  }
  function forgetPlan(){
    clearTimeout(planTimer);
    plan=null;planAfter=performance.now();showPlan('');
  }
  function clearSource(){
    source=null;stageAttempt=null;drawDraft();forgetPlan();
  }
  function matchesSource(value){
    if(source!==null&&!source.current())clearSource();
    return source!==null&&value?.revision===source.revision&&value.candidateId===source.candidateId;
  }
  function observePlan(value,started){
    if(!Number.isFinite(started)||started<=planReadStarted)return;
    planReadStarted=started;
    if(!lease||!ready()||started<=planAfter||value?.scope!==scope||
       !matchesSource(value)||
       !Number.isSafeInteger(value.remainingMs)||value.remainingMs<1||value.remainingMs>1200||
       started+value.remainingMs<=performance.now()){
      if(started>planAfter)forgetPlan();
      return;
    }
    if(value.revision<displayedRevision)return;
    displayedRevision=value.revision;
    clearTimeout(planTimer);
    if(dismissed?.scope===scope&&value.revision<=dismissed.revision){
      // A newer GET can still observe the old state before Esc reaches Host.
      // A successful read does not undo the explicit local withdrawal.
      plan=null;
      if(value.revision===dismissed.revision){
        if(value.status==='cancelled')dismissed.result='confirmed';
        showPlan(dismissLabels[dismissed.result]);
      }
      planTimer=setTimeout(forgetPlan,Math.max(0,started+value.remainingMs-performance.now()));
      return;
    }
    plan={...value, expires:started+value.remainingMs};
    planTimer=setTimeout(forgetPlan,Math.max(0,plan.expires-performance.now()));
    if(plan.status==='complete'&&Array.isArray(plan.steps)&&plan.steps.length===2&&
       plan.steps[0]==='recheck_indicator'&&plan.steps[1]==='present_readonly_summary')
      showPlan('本机替身计划（只读，未执行）：'+plan.steps.map(k=>planLabels[k]).join('；')+'。Esc 撤下。');
    else if(plan.status==='waiting')
      showPlan('等待本机规划替身的完整结果。Esc 可撤下，未执行。');
    else if(plan.status==='cancelled'||plan.status==='unavailable')
      showPlan('规划未显示，未执行。请重新指向再开始。');
    else if(plan.ready===true)
      showPlan('可按 Shift+P 请求本机替身的只读规划预览，不执行。');
    else showPlan('');
  }
  if(planOut)window.addEventListener('keydown', e=>{
    const active=plan, owner=lease;
    if(!e.isTrusted||e.repeat||e.ctrlKey||e.altKey||e.metaKey||!active||!owner||performance.now()>=active.expires||!ready())return;
    if(!matchesSource(active)){clearSource();return;}
    const kind=e.shiftKey&&e.code==='KeyP'&&active.ready===true?'plan_start':
      !e.shiftKey&&e.code==='Escape'&&(active.status==='waiting'||active.status==='complete')?'plan_cancel':null;
    if(!kind)return;
    e.preventDefault();
    planAfter=performance.now();
    if(kind==='plan_cancel'){
      const entry=dismissed={scope,revision:active.revision,result:'pending'};
      plan=null;
      showPlan(dismissLabels.pending);
      const finish=result=>{
        if(dismissed!==entry||entry.result==='confirmed')return;
        entry.result=result;
        if(lease===owner&&scope===entry.scope&&displayedRevision===entry.revision&&
           performance.now()<active.expires&&ready()&&!planOut.hidden)
          showPlan(dismissLabels[result]);
      };
      post({kind,lease:owner,revision:active.revision},{signal:AbortSignal.timeout(900)})
        .then(()=>finish('confirmed'),()=>finish('uncertain'));
      return;
    }
    plan={...active,ready:false,status:'waiting'};
    showPlan('等待本机规划替身的完整结果。Esc 可撤下，未执行。');
    post({kind,lease:owner,revision:active.revision},{signal:AbortSignal.timeout(900)}).catch(()=>{
      if(lease===owner&&plan?.revision===active.revision)showPlan('未取得规划，未执行。');
    });
  });
  const note=text=>{if(status)status.textContent=text;};
  const common={'Content-Type':'application/json','X-Xukong-Key':key};
  const token=value=>typeof value==='string'&&/^[A-Za-z0-9_-]{43}$/.test(value);
  const ttl=value=>Number.isSafeInteger(value)&&value>0&&value<=30000;
  let lease=null, scope=null, linkedAt=Infinity, attempt=null, seq=0, dirty=false, timer=null;
  let lastObservedScope=null, lastReadStarted=-Infinity, manualStop=null;
  function draw(){
    button.setAttribute('aria-pressed',String(Boolean(lease)));
    button.textContent=lease?'停止同步到桌宠':attempt?'正在连接桌宠…':'同步只读候选到桌宠';
  }
  async function post(body,opts){
    const r=await fetch('/api/order-preview',{method:'POST',headers:common,body:JSON.stringify(body),...opts});
    if(!r.ok||((body.kind==='commit'||body.kind==='close')&&r.status!==200))
      throw Object.assign(Error('preview unavailable'),{status:r.status});
    return r.json();
  }
  function close(old,signal,discardDraft=false){
    return post({kind:'close',lease:old,...(discardDraft?{discardDraft:true}:{})},{keepalive:true,signal});
  }
  function closeSilently(old,discardDraft=false){
    close(old,undefined,discardDraft).catch(()=>{}); // Host expiry still bounds visibility if delivery fails.
  }
  function detach(){
    const old=lease;
    manualStop=null;
    lease=scope=attempt=null;linkedAt=Infinity;dirty=false;
    clearSource();
    clearTimeout(timer);draw();
    return old;
  }
  function disable(closeOwner=true,discardDraft=false){
    const old=detach();
    if(old)note(closeOwner?'本页不再同步，未确认本机是否已结束。':'本机试指同步已结束。');
    if(old&&closeOwner)closeSilently(old,discardDraft);
  }
  function stopHere(){
    const old=detach();
    onStop?.();
    if(!old){
      note('本页连接请求已撤下，未确认本机是否已结束。');
      return;
    }
    const stop=manualStop={};
    note('本页候选已撤下，正在确认停止同步。');
    const finish=ok=>{
      // No retry or late labels after a new opt-in, blur, or page close.
      if(manualStop!==stop || !ready())return;
      manualStop=null;
      note(ok?'本机已确认停止同步。':'本页候选已撤下，未确认本机是否已结束。');
    };
    const deadline=performance.now()+1000, signal=AbortSignal.timeout(1000);
    close(old,signal,true).then(receipt=>
      finish(!signal.aborted&&performance.now()<deadline&&receipt!==null&&
        typeof receipt==='object'&&!Array.isArray(receipt)&&Object.keys(receipt).length===0),()=>finish(false));
  }
  function keepFor(ms){
    clearTimeout(timer);
    timer=setTimeout(disable,ms);
  }
  button.onclick=async e=>{
    if(!e.isTrusted)return;
    if(lease||attempt)return stopHere();
    if(!ready()){note('请在当前观察页恢复本机连接后开启。');return;}
    manualStop=null;
    const own=attempt={started:performance.now()};
    draw();
    try{
      const proof=await post({kind:'open'},{signal:AbortSignal.timeout(1000)});
      if(!token(proof.lease)||!ttl(proof.leaseMs)||!Number.isSafeInteger(proof.scope)||proof.scope<=0)throw Error('bad lease');
      if(attempt!==own||!ready()){closeSilently(proof.lease);return;}
      if(lastReadStarted>own.started&&lastObservedScope!==proof.scope){
        closeSilently(proof.lease);
        note('本次同步未能保持，请重新开启。');
        return;
      }
      lease=proof.lease;scope=proof.scope;linkedAt=performance.now();seq=0;
      // Only a confirmed different owner can discard the withdrawal watermark.
      displayedRevision=0;
      if(dismissed?.scope!==scope)dismissed=null;
      keepFor(proof.leaseMs);
      note('同步已开启，仅显示内置订单候选号。');
    }catch(_){
      if(attempt===own)note('同步未建立，请核对本机连接或其他观察页。');
    }
    finally{if(attempt===own){attempt=null;draw();}}
  };
  function invalidate(){
    clearSource();
    if(!lease||!dirty)return;
    const owner=lease, revision=++seq;
    dirty=false;
    post({kind:'clear',lease:owner,seq:revision},{keepalive:true}).catch(()=>{
      // An older failed clear must not discard a newer click or owner.
      // No further publication on an uncertain clear in an idle generation.
      if(lease===owner&&seq===revision&&!dirty)disable();
    });
  }
  async function prepare(sample,signal){
    const owner=lease;
    if(!owner || !ready())return null;
    const revision=++seq, seen=seenSeq();
    clearSource();
    dirty=true;
    try{
      const data=await post({kind:'prepare',lease:owner,seq:revision,seenSeq:seen,sample},{signal});
      if(lease!==owner || seq!==revision || !ready())throw Error('old preview');
      if(!ttl(data.leaseMs))throw Error('bad lease');
      keepFor(data.leaseMs);
      if(data.proposal!==null&&!token(data.proposal))throw Error('bad proposal');
      let acceptedRevision=null;
      return {data,commit:async()=>{
        if(!data.proposal||lease!==owner||seq!==revision||!ready())return false;
        try{
          const ack=await post({kind:'commit',lease:owner,seq:revision,seenSeq:seen,proposal:data.proposal},
              {signal:AbortSignal.timeout(750)});
          if(lease!==owner||seq!==revision||!ready()||ack===null||typeof ack!=='object'||
             Object.keys(ack).length!==1||!Number.isSafeInteger(ack.revision)||ack.revision<1)return false;
          acceptedRevision=ack.revision;
          return true;
        }catch(err){
          if(err.status!==409&&lease===owner&&seq===revision)disable();
          return false;
        }
      },confirmSource(candidateId,current){
        // This follows the page's post-commit geometry/hit recheck, not just
        // Host acceptance. A late acknowledgement never chooses a source.
        if(acceptedRevision===null||lease!==owner||seq!==revision||!ready()||!current())return false;
        source={revision:acceptedRevision,candidateId,current};
        drawDraft();
        return true;
      }};
    }catch(err){
      // Disable only our still-current correlation. Existing P path may be
      // used on a later fresh input, not retried automatically here.
      // A superseded offer is not a revoked lease. Scope polling still observes Stop.
      if(err.status!==409&&lease===owner&&seq===revision)disable();
      throw err;
    }
  }
  draw();
  function observeScope(current,started){
    // The existing timeline poll may have begun before this page opened
    // the lease. Only a later read can confirm that the owner changed.
    if(!Number.isFinite(started)||started<=lastReadStarted)return false;
    lastReadStarted=started;
    lastObservedScope=current;
    if(!lease||started<=linkedAt||current===scope)return false;
    disable(false);
    return true;
  }
  function enableDraft(available){
    draftAvailable=available===true;
    drawDraft();
  }
  return {invalidate,disable,prepare,observeScope,observePlan,enableDraft};
}
