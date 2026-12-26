(() => {
  'use strict';
  // The normal companion and the optional sealed QA observer paint the same DOM
  // with identical candidate labels, lifetime bounds, and revision ordering.
  function orderCandidateDisplay(){
    let lastRevision=0, timer;
    function hide(){
      clearTimeout(timer);
      const row=document.getElementById('order-preview');
      if(row){row.hidden=true;row.textContent='';}
    }
    function show(value,requestTime,allowRepeat=false){
      const row=document.getElementById('order-preview');
      const left=value.remainingMs-(performance.now()-requestTime);
      const cid=typeof value.candidateId==='string'?value.candidateId:'';
      const label=(value.source==='builtin_order_demo'&&value.reason==='single_demo_row'&&
        /^(A-017|B-025|C-031|D-048|E-052|F-063)$/.test(cid))?'内置订单试指':
        (value.source==='owned_qt_fixture'&&value.reason==='confirmed_owned_read'&&
        /^QA-(ATLAS|SEEDS)-0[12]$/.test(cid))?'自有测试窗口核对':null;
      if(!row||document.hidden||!label||!Number.isSafeInteger(value.revision)||value.revision<=0||
          !Number.isSafeInteger(value.remainingMs)||value.remainingMs>1200||left<=0){
        hide();return false;
      }
      if(value.revision<lastRevision||(value.revision===lastRevision&&!allowRepeat))return false;
      lastRevision=value.revision;
      clearTimeout(timer);
      row.textContent=label+' · '+cid+
        (value.source==='owned_qt_fixture'?' · 仅核对固定合成记录，未执行':' · 只命中一行，未确认');
      row.hidden=false;
      timer=setTimeout(hide,left);
      return true;
    }
    return {hide,show};
  }

  // This exact origin can only be served by the optional QA profile. Exit
  // before credentials, ordinary polls, Stop or any command handler are wired.
  if(location.protocol==='xk-qa-pet:'){
    if(location.host!=='observer'||location.pathname!=='/'||location.search||location.hash)return;
    const display=orderCandidateDisplay();
    const id=x=>document.getElementById(x);
    window.XukongPet.open();
    for(const field of ['composer','panel-controls','appearance-open','close-panel','order-preview-stop','order-draft-handoff','order-draft-note']){
      const el=id(field);
      if(el){el.inert=true;el.hidden=true;}
    }
    id('detail').textContent='只读 QA 观察 · 没有候选时，当前来源未核实。操作与停止请在自有源窗完成。';
    let gone=false,lastScope=0,retiredScope=0,visibilityEpoch=0;
    const bounded=n=>Number.isSafeInteger(n)&&n>0;
    window.addEventListener('pagehide',()=>{gone=true;display.hide();});
    document.addEventListener('visibilitychange',()=>{
      visibilityEpoch++;
      display.hide();
    });
    async function observe(){
      const started=performance.now(),epoch=visibilityEpoch;
      try{
        if(gone||document.hidden){display.hide();return;}
        const signal=AbortSignal.timeout(1000);
        const reply=await fetch('/candidate',{method:'GET',cache:'no-store',credentials:'omit',redirect:'error',signal});
        if(!reply.ok)throw Error('observer');
        const state=await reply.json();
        // Page visibility only fences this UI reply; it is not native source proof.
        if(gone||signal.aborted||document.hidden||epoch!==visibilityEpoch)throw Error('observer');
        if(!state||Object.keys(state).length!==2||!Object.hasOwn(state,'scope')||!Object.hasOwn(state,'candidate'))
          throw Error('observer');
        if(state.scope===null&&state.candidate===null){
          retiredScope=lastScope;
          display.hide();return;
        }
        if(!bounded(state.scope))throw Error('observer');
        if(state.scope<lastScope||state.scope<=retiredScope)return; // an older read cannot erase B
        if(state.scope>lastScope)display.hide();
        lastScope=state.scope;
        const c=state.candidate;
        if(c===null){display.hide();return;}
        if(!c||Object.keys(c).length!==3||!Object.hasOwn(c,'id')||
            !Object.hasOwn(c,'revision')||!Object.hasOwn(c,'remainingMs'))throw Error('observer');
        display.show({candidateId:c.id,revision:c.revision,remainingMs:c.remainingMs,
          source:'owned_qt_fixture',reason:'confirmed_owned_read'},started);
      }catch(_){display.hide();}
      finally{if(!gone)setTimeout(observe,150);}
    }
    observe();
    return;
  }
  const fragment = location.hash.slice(1);
  const engineering = /^([A-Za-z0-9_-]{43})\.([A-Za-z0-9_-]{43})$/.exec(fragment);
  const token = engineering ? engineering[1] : fragment;
  if (/^[A-Za-z0-9_-]{43}$/.test(token)) {
    sessionStorage.setItem('local-session-key', token);
    history.replaceState(null, '', location.pathname);
  }
  const key = sessionStorage.getItem('local-session-key');
  if (!key) return;
  const headers = {'X-Xukong-Key': key, 'Content-Type': 'application/json'};
  let prior = null, pollEpoch = 0, pollRequest = null, visibleTaskId = null;
  const STATE_TIMEOUT_MS = 4000;
  const orderDisplay=orderCandidateDisplay();
  const hideOrderPreview=orderDisplay.hide;
  let orderScope=null, lastOrderScope=0, stoppedOrderScope=0;
  const orderStop=document.getElementById('order-preview-stop');
  const orderStopStatus=document.getElementById('order-preview-stop-status');
  let stoppingOrderScope=null, taskOrderFence=null, readableOrderScope=null;
  const draftCard=document.getElementById('order-draft-handoff');
  const draftLabel=document.getElementById('order-draft-label');
  const draftNote=document.getElementById('order-draft-note');
  let copiedDraft=null,draftAttempt=null,draftTimer=null,retiredDraft=null;
  const draftId=value=>typeof value==='string'&&/^[A-Za-z0-9_-]{43}$/.test(value);
  const draftNumber=value=>typeof value==='string'&&/^(A-017|B-025|C-031|D-048|E-052|F-063)$/.test(value);
  const draftMatch=(a,b)=>a.id===b?.id&&a.candidateId===b?.candidateId;
  const remaining=value=>Number.isSafeInteger(value?.remainingMs)&&value.remainingMs>0&&value.remainingMs<=12000;
  const tellDraft=text=>{if(draftNote)draftNote.textContent=text;};
  function hideCopiedDraft(){
    clearTimeout(draftTimer);
    copiedDraft=draftAttempt=null;
    if(draftCard)draftCard.hidden=true;
    if(draftLabel)draftLabel.textContent='';
  }
  function drawCopiedDraft(value,started,takenId){
    if(!draftCard)return;
    // Null alone could mean Stop, expiry or a B that was not copied.
    if(value==null&&draftAttempt&&takenId===copiedDraft?.id)return;
    if(!value||!draftId(value.id)||value.id===retiredDraft||!draftNumber(value.candidateId)||
       !remaining(value)||performance.now()>=started+value.remainingMs||document.hidden){
      if(draftAttempt)tellDraft('历史草稿已变更或撤销，未填入。');
      hideCopiedDraft();return;
    }
    if(copiedDraft&&draftMatch(copiedDraft,value))return;
    hideCopiedDraft();
    tellDraft('');
    const current=copiedDraft={...value,expires:started+value.remainingMs};
    draftCard.hidden=false;
    if(draftLabel)draftLabel.textContent='内置试指历史草稿：'+current.candidateId+'。不是当前指向，也未授权操作。';
    draftTimer=setTimeout(()=>{
      if(copiedDraft===current){retiredDraft=current.id;hideCopiedDraft();tellDraft('历史草稿已过期，未填入。');}
    },Math.max(0,current.expires-performance.now()));
  }
  async function draftRead(kind,chosen){
    const signal=AbortSignal.timeout(700), ends=performance.now()+700;
    try{
      const r=await fetch('/api/order-preview',{method:'POST',headers,signal,cache:'no-store',
        body:JSON.stringify({kind,id:chosen.id})});
      const value=r.status===200?await r.json():null;
      return !signal.aborted&&performance.now()<ends?value:null;
    }catch{return null;}
  }
  function bindDraftAction(button,action){
    if(!button)return;
    let press=null;
    button.addEventListener('pointerdown',e=>{
      if(e.isTrusted&&e.isPrimary!==false&&e.button===0)press={draft:copiedDraft,pointer:e.pointerId};
    });
    button.addEventListener('pointercancel',e=>{
      if(e.isTrusted&&press&&!press.key&&press.pointer===e.pointerId)press=null;
    });
    button.addEventListener('keydown',e=>{
      if(!e.isTrusted||e.isComposing||!['Enter',' ','Spacebar'].includes(e.key))return;
      if(e.repeat){e.preventDefault();return;}
      press={draft:copiedDraft,key:e.key};
    });
    button.addEventListener('keyup',e=>{
      if(e.isTrusted&&e.key==='Enter'&&press?.key==='Enter'&&press.used)press=null;
    });
    button.onclick=e=>{
      if(!e.isTrusted||!copiedDraft||document.hidden||!document.hasFocus()||draftCard.hidden||
         performance.now()>=copiedDraft.expires)return;
      const pointer=Boolean(e.pointerType)||e.detail>0, previous=press;
      if(pointer&&previous?.key)return;
      if(!pointer&&previous&&!previous.key){press=null;return;}
      if(previous?.key!=='Enter')press=null;
      if(previous?.used||previous&&previous.draft!==copiedDraft||
         pointer&&(!previous||Number.isInteger(e.pointerId)&&e.pointerId!==previous.pointer))return;
      if(previous)previous.used=true;
      void action(copiedDraft);
    };
  }
  bindDraftAction(document.getElementById('order-draft-take'),async chosen=>{
    if(draftAttempt)return;
    const fill=window.XukongPet.prepareOrderNumber(chosen.candidateId);
    if(!fill){tellDraft('请先处理当前输入，再明确填入编号。');return;}
    const attempt=draftAttempt={};
    const current=()=>draftAttempt===attempt&&copiedDraft===chosen&&!document.hidden&&
      document.hasFocus()&&performance.now()<chosen.expires;
    tellDraft('正在核对这份历史草稿，尚未填入。');
    const taken=await draftRead('draft_take',chosen);
    if(!current())return;
    const proof=draftMatch(chosen,taken)&&remaining(taken)?await draftRead('draft_proof',chosen):null;
    if(!current())return;
    retiredDraft=chosen.id;hideCopiedDraft();
    tellDraft(draftMatch(chosen,proof)&&remaining(proof)&&fill()?
      '只填入虚构编号；未发送，未创建操作授权。':'未填入历史草稿；不会自动重试。');
  });
  bindDraftAction(document.getElementById('order-draft-discard'),async chosen=>{
    retiredDraft=chosen.id;hideCopiedDraft();
    tellDraft('本页已撤下历史草稿；等待本机确认丢弃。');
    const receipt=await draftRead('draft_discard',chosen);
    if(retiredDraft===chosen.id&&!copiedDraft)tellDraft(receipt&&Object.keys(receipt).length===0?
      '本机已确认丢弃历史草稿。':'本页已撤下；丢弃未确认。');
  });
  window.addEventListener('xukong-pet-focus-lost',()=>{
    if(draftAttempt)retiredDraft=copiedDraft?.id;
    hideCopiedDraft();
  });
  function orderStopNote(text){
    if(orderStopStatus)orderStopStatus.textContent=text;
  }
  function drawOrderScope(scope,observed=false){
    if(observed&&scope===null){
      stoppedOrderScope=Math.max(stoppedOrderScope,lastOrderScope);
      if(stoppingOrderScope&&!stoppingOrderScope.confirmed){
        stoppingOrderScope.confirmed=true;
        orderStopNote('本机已确认本轮试指同步结束。');
      }
    }
    if(observed&&(scope===null||Number.isSafeInteger(scope))){
      if(taskOrderFence&&(scope===null||scope>taskOrderFence.scope))taskOrderFence=null;
      if(readableOrderScope!==null&&(scope===null||scope>readableOrderScope))readableOrderScope=null;
    }
    orderScope=Number.isSafeInteger(scope)&&scope>0&&scope>=lastOrderScope&&scope>stoppedOrderScope?scope:null;
    if(orderScope!==null){
      lastOrderScope=orderScope;
      if(stoppingOrderScope&&orderScope>stoppingOrderScope.scope){
        stoppingOrderScope=null;orderStopNote('');
      }
    }
    if(orderStop)orderStop.hidden=orderScope===null;
  }
  function suppressOrderScope(){
    taskOrderFence=readableOrderScope=null;
    if(orderScope!==null)stoppedOrderScope=orderScope;
    drawOrderScope(null);hideOrderPreview();hideCopiedDraft();requireFreshState();
  }
  function maskTaskOrderScope(){
    readableOrderScope=null;
    const fence=taskOrderFence=orderScope===null?null:{
      scope:orderScope, mayRestore:taskOrderFence?.scope!==orderScope
    };
    hideOrderPreview();hideCopiedDraft();requireFreshState();
    return fence;
  }
  function settleTaskOrderScope(fence,outcome){
    if(!fence||taskOrderFence!==fence)return;
    if(outcome==='accepted'){
      stoppedOrderScope=Math.max(stoppedOrderScope,fence.scope);
      taskOrderFence=null;
      drawOrderScope(null);hideOrderPreview();requireFreshState();
    }else if(outcome==='rejected'&&fence.mayRestore){
      // A verified rejection is not a stop. Do not clear an earlier
      // unacknowledged stop for this scope. Obtain a fresh authenticated
      // snapshot; a transport failure or timeout never gives this allowance.
      taskOrderFence=null;
      readableOrderScope=fence.scope;
      requireFreshState();
    }
  }
  if(orderStop)orderStop.onclick=e=>{
    if(!e.isTrusted||orderStop.hidden||orderScope===null)return;
    const scope=orderScope;
    const stop=stoppingOrderScope={scope,confirmed:false};
    suppressOrderScope();
    orderStopNote('候选已隐藏，正在确认停止同步。');
    // Separate from task Stop. No automatic retry or inferred confirmation.
    const settle=ok=>{
      if(stoppingOrderScope===stop&&!stop.confirmed){
        stop.confirmed=ok;
        orderStopNote(ok?'本机已停止试指同步。':'未能确认停止同步；候选已隐藏。');
      }
    };
    fetch('/api/order-preview',{method:'POST',headers,signal:AbortSignal.timeout(1000),
      body:JSON.stringify({kind:'stop',scope})}).then(r=>settle(r.status===200),()=>settle(false));
  };
  function drawOrderPreview(value,requestTime){
    if(value==null||orderScope===null||taskOrderFence?.scope===orderScope){hideOrderPreview();return;}
    if(orderDisplay.show(value,requestTime,readableOrderScope===orderScope))readableOrderScope=null;
  }
  function requireFreshState() {
    prior = null;
    ++pollEpoch;
    pollRequest?.abort();
  }
  // Reuse the active window's authenticated loopback transport only on an
  // explicit read. History is never put into the polling state or composer.
  const historyButton=document.getElementById('withdrawn-history-read');
  const historyText=document.getElementById('withdrawn-history-text');
  const historyPanel=document.getElementById('task-review');
  let historyScope=null, historyRead=0;
  function clearHistory(){
    ++historyRead;
    if(historyText){historyText.hidden=true;historyText.textContent=''}
  }
  function bindHistory(scope){
    if(scope!==historyScope){historyScope=scope;clearHistory()}
    if(historyButton)historyButton.hidden=!scope;
  }
  if(historyButton&&historyText&&historyPanel){
    const open=()=>{const panel=document.getElementById('panel'),mode=panel.dataset?.petView;
      return !document.hidden&&!panel.hidden&&(!mode||mode==='detail')&&panel.dataset?.detailOwner!=='stale'&&historyPanel.open};
    historyPanel.addEventListener('toggle',()=>{if(!open())clearHistory()});
    document.addEventListener('visibilitychange',()=>{if(document.hidden)clearHistory()});
    window.addEventListener('pagehide',()=>bindHistory(null));
    if(typeof MutationObserver!=='undefined')new MutationObserver(clearHistory)
      .observe(document.getElementById('panel'),{attributes:true,attributeFilter:['hidden','data-pet-view','data-detail-owner']});
    window.addEventListener('xukong-pet-focus-lost',clearHistory);
    historyButton.onclick=async event=>{
      if(!event.isTrusted||!historyScope||!open())return;
      const scope=historyScope,id=++historyRead,signal=AbortSignal.timeout(3000);
      historyText.hidden=false;historyText.textContent='正在读取本机档案。';
      try{
        const res=await fetch('/api/command',{method:'POST',headers,signal,cache:'no-store',
          body:JSON.stringify({kind:'read_withdrawn_history',replyId:scope})});
        if(!res.ok)throw Error('unavailable');
        const v=await res.json();
        const proof=await fetch('/api/state',{headers,signal,cache:'no-store'});
        if(!proof.ok||(await proof.json()).withdrawnHistoryId!==scope)throw Error('changed');
        if(id!==historyRead||scope!==historyScope||!open()||signal.aborted)return;
        historyText.textContent=v.ok===true&&typeof v.history==='string'?v.history:'本次未能核对本机对话。';
      }catch{if(id===historyRead&&open())historyText.textContent='本次未能核对本机对话。'}
    };
  }
  const drawError = detail => {
    bindHistory(null);
    window.XukongPet.forgetObservation?.();
    prior = null;visibleTaskId=null;
    drawOrderScope(null);hideOrderPreview();hideCopiedDraft();
    window.XukongPet.render({phase:'error',detail});
  };
  async function poll() {
    const epoch = pollEpoch;
    const controller = pollRequest = new AbortController();
    const started = performance.now(), expires = started + STATE_TIMEOUT_MS;
    const timer = setTimeout(() => controller.abort(), STATE_TIMEOUT_MS);
    try {
      const reply = await fetch('/api/state', {headers, signal: controller.signal});
      if (!reply.ok) throw Error('state');
      const state = await reply.json();
      if (epoch !== pollEpoch) return;
      if (controller.signal.aborted || performance.now() >= expires) throw Error('state timeout');
      if (state.timelineAvailable && !document.getElementById('timeline-link')) {
        const link = document.createElement('button');
        link.id = 'timeline-link';
        link.textContent = '时间轴';
        link.onclick = () => window.open('/timeline#' + key, '_blank', 'noopener');
        document.body.append(link);
      }
      const {orderPreview,orderPreviewScope,orderDraftOffer,orderDraftTakenId,...petState}=state;
      bindHistory(petState.phase==='stopping'&&petState.hermesEnabled===true&&petState.taskReview?.hermes==='withdrawn'&&
        typeof petState.withdrawnHistoryId==='string'&&/^[0-9a-f]{24}$/.test(petState.withdrawnHistoryId)?petState.withdrawnHistoryId:null);
      visibleTaskId=petState.taskId;
      drawOrderScope(orderPreviewScope,true);
      drawOrderPreview(orderPreview,started);
      drawCopiedDraft(orderDraftOffer,started,orderDraftTakenId);
      const line = JSON.stringify(petState);
      if (line !== prior) {
        window.XukongPet.render(petState);
        window.XukongPet.observeHost?.(petState);
        prior = line;
      }
    } catch (_) {
      if (epoch === pollEpoch) drawError('未能确认执行状态。请检查本机助手是否还在运行。');
    } finally {
      clearTimeout(timer);
      pollRequest = null;
      // Start the next read only after this one settled; never race two snapshots.
      setTimeout(poll, 300);
    }
  }
  async function sendAcknowledged(payload, settle) {
    // This already-authorized read-only navigation waits for the original
    // native Host's exact official-client receipt (7s plus up to 4s focus). Do not
    // cut that transaction off at the ordinary command's 3s deadline.
    const timeoutMs=payload.kind==='official_task_open'?12000:3000;
    const abort=new AbortController(), expires=performance.now()+timeoutMs;
    const timer=setTimeout(()=>abort.abort(),timeoutMs);
    let outcome='unknown', result=null, rejectedInTime=false;
    try {
      const reply=await fetch('/api/command',{method:'POST',headers,body:JSON.stringify(payload),signal:abort.signal,keepalive:payload.kind==='dsh_preview_cancel'});
      if(reply.status===200||reply.status===409){
        const receipt=await reply.json();
        if(reply.status===200&&receipt?.ok===true){
          if(payload.kind!=='snooze_due_reminder'){
            outcome='accepted';
            if(['dsh_scope_read','dsh_scope_prepare'].includes(payload.kind))result=receipt.permissionScope??null;
            if(payload.kind==='dsh_preview_prepare')result=receipt.previewOffer??null;
            if(payload.kind==='text'&&typeof receipt.reviewTaskId==='string'&&/^[a-f0-9]{24}$/.test(receipt.reviewTaskId))
              result={reviewTaskId:receipt.reviewTaskId};
            if(payload.kind==='text'&&receipt.dshDisplay==='not_connected')result={dshDisplay:'not_connected'};
            else if(payload.kind==='text'&&/^[a-f0-9]{32}$/.test(receipt.dshDisplay?.taskId)&&
              Number.isSafeInteger(receipt.dshDisplay.revision)&&receipt.dshDisplay.revision>0)
              result={dshDisplay:{taskId:receipt.dshDisplay.taskId,revision:receipt.dshDisplay.revision},
                      ...(Number.isSafeInteger(receipt.dshTextTurn)&&receipt.dshTextTurn>0?{dshTextTurn:receipt.dshTextTurn}:{})};

          }
          else{
            const s=receipt.snooze;
            if(s&&Object.keys(s).length===3&&s.id===payload.reminderId&&s.previousAt===payload.displayedAt&&
               Number.isSafeInteger(s.at)&&s.at>s.previousAt){
              outcome='accepted'; result=s;
            }
          }
        }else if(reply.status===409&&receipt?.ok===false){
          outcome='rejected';
          rejectedInTime=!abort.signal.aborted&&performance.now()<expires;
          const review=receipt.blockedByReviewTaskId;
          if(rejectedInTime&&payload.kind==='text'&&typeof review==='string'&&/^[a-f0-9]{24}$/.test(review)){
            // The panel's last poll can still show A after another panel changed it.
            // This bounded read supplies evidence only; never act on the task.
            const budget=Math.max(0,Math.min(350,Math.floor(expires-performance.now())));
            if(budget){
              const proofEnds=performance.now()+budget;
              const proofSignal=AbortSignal.timeout(budget);
              const proof=await fetch('/api/state',{headers,signal:proofSignal,cache:'no-store'});
              const current=proof.ok?await proof.json():null;
              if(!proofSignal.aborted&&performance.now()<proofEnds&&current?.phase==='awaiting_approval'&&
                 current.taskId===review&&!current.externalApproval&&!current.externalActive)
                result={blockedByReviewTaskId:review};
            }
          }
        }
      }
    } catch (_) {
      // A broken connection or unreadable response is not a Host acceptance.
    } finally {
      clearTimeout(timer);
      const timedOut=abort.signal.aborted||performance.now()>=expires;
      if(payload.kind==='voice_capture'&&(timedOut||outcome!=='accepted'))requireFreshState();
      settle(timedOut&&!rejectedInTime?'timeout':outcome,timedOut?null:result);
    }
  }
  async function readTaskHistoryPage(payload,settle){
    // A separate explicit read route, not a generic command/permission/data
    // transfer. Reconfirm the exact currently displayed history scope.
    const id=x=>typeof x==='string'&&/^[a-f0-9]{32}$/.test(x);
    if(!payload||Object.keys(payload).length!==3||payload.kind!=='dsh_history_page'||!id(payload.scope)||!id(payload.cursor)){
      settle('rejected',null);return;
    }
    const abort=new AbortController(),ends=performance.now()+3000,epoch=pollEpoch;
    const timer=setTimeout(()=>abort.abort(),3000);
    let outcome='unknown',page=null;
    try{
      const reply=await fetch('/api/task-history',{method:'POST',headers,body:JSON.stringify(payload),signal:abort.signal,cache:'no-store'});
      if(reply.status===200||reply.status===409){
        const result=await reply.json();
        if(reply.status===200&&result?.ok===true&&result.history?.scope===payload.scope){
          const proof=await fetch('/api/state',{headers,signal:abort.signal,cache:'no-store'});
          const current=proof.ok?await proof.json():null;
          if(!abort.signal.aborted&&performance.now()<ends&&epoch===pollEpoch&&current?.dshTaskHistory?.scope===payload.scope){
            outcome='accepted';page=result.history;
          }else outcome='scope_changed';
        }else if(reply.status===409&&result?.ok===false)outcome='rejected';
      }
    }catch{/* explicit read failed; no automatic retry */}
    finally{
      clearTimeout(timer);
      if(abort.signal.aborted||performance.now()>=ends){outcome='timeout';page=null;}
      const applied=settle(outcome,page);
      // Also re-read latest after a structurally invalid or out-of-order page
      // rejected by the actual panel, even if its HTTP/scope receipt was valid.
      if(outcome!=='accepted'||applied===false)requireFreshState();
    }
  }
  window.addEventListener('xukong-command', e => {
    e.preventDefault();
    const kind=e.detail?.kind;
    if(kind==='dsh_history_page'){
      if(typeof e.hostAck==='function')void readTaskHistoryPage(e.detail,e.hostAck);
      return;
    }
    const scopedTextStop=kind==='stop'&&Object.hasOwn(e.detail,'localReplyId');
    const taskScoped=!scopedTextStop&&(kind==='stop'||kind==='deny')&&e.detail.taskId!=null;
    if(taskScoped){
      const fence=maskTaskOrderScope();
      sendAcknowledged(e.detail,outcome=>{
        settleTaskOrderScope(fence,outcome);
        if(outcome!=='accepted'&&visibleTaskId===e.detail.taskId)
          window.XukongPet.noteRequest('请求未被确认。当前状态以执行回执为准。',e.detail);
      });
      return;
    }
    if(!scopedTextStop&&(kind==='stop'||kind==='deny')){
      // Independent/global Stops still mask immediately and permanently.
      suppressOrderScope();
    }
    if(['vision_prepare','vision_confirm','vision_withdraw'].includes(kind)){
      if(typeof e.hostAck==='function')sendAcknowledged(e.detail,outcome=>{
        requireFreshState();
        e.hostAck(outcome);
      });
      return;
    }
    if(scopedTextStop||['take_voice_draft','text','joint_memory','official_workbench_focus','official_task_open','snooze_due_reminder','ack_reminder','voice_capture','stop_monitor','dsh_revise','dsh_stop','independent_desktop_stop','dsh_preview_prepare','dsh_preview_start','dsh_preview_cancel','dsh_scope_prepare','dsh_scope_read','dsh_scope_grant','dsh_scope_step','dsh_scope_discard','dsh_scope_presence'].includes(kind)){
      if(typeof e.hostAck==='function')sendAcknowledged(e.detail,e.hostAck);
      return;
    }
    fetch('/api/command', {method:'POST', headers, body:JSON.stringify(e.detail)})
      .then(r => {if (!r.ok) window.XukongPet.noteRequest('请求未被确认。当前状态以执行回执为准。',e.detail);})
      .catch(() => window.XukongPet.noteRequest('未能确认请求是否送达。当前状态以执行回执为准。',e.detail));
  });
  poll();
  if(engineering) wireDictation(engineering[2]);

  function wireDictation(ticket) {
    const el=id=>document.getElementById(id), panel=el('panel'), input=el('message');
    const region=el('one-dictation'), start=el('one-dictation-start'), cancel=el('one-dictation-cancel');
    const preview=el('one-dictation-text'), take=el('one-dictation-take'), status=el('one-dictation-status');
    const scopedHeaders={...headers,'X-Xukong-Dictation':ticket};
    const opaque=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
    const page=opaque(), isId=x=>typeof x==='string'&&/^[0-9a-f]{32}$/.test(x);
    const visible=()=>!panel.hidden&&!document.hidden&&document.hasFocus();
    const eligible=()=>visible()&&!input.readOnly&&input.value===''&&
      !['awaiting_approval','acting','stopping','thinking'].includes(document.body.dataset.phase);
    const labels={
      dictation_starting:'正在准备合成录音，尚未开始采集。',
      dictation:'正在接收本次合成音频，不会发送或执行。',
      dictation_finishing:'正在结束本次听写，等待释放或退出回执。',
      dictation_decoding:'合成录音已关闭，正在本机转成文字。',
      dictation_release_unknown:'未能确认合成录音已释放，不能再开始。',
      error:'本次听写未生成草稿。'
    };
    let gen=1, available=false, grant=null, live=false, stage='off', attempt=null, pending=null, draft=null, note='';
    const draw=()=>{
      region.hidden=!available;
      start.disabled=!eligible()||!grant||Boolean(attempt||pending);
      cancel.hidden=!attempt||stage==='dictation_release_unknown';
      take.hidden=!draft; take.disabled=Boolean(pending)||!eligible();
      preview.hidden=!draft; preview.textContent=draft?.text||'';
      const line=draft?'已生成待核对听写，未发送。':labels[stage]||note||
         (input.value?'请先处理当前输入。':'仅使用合成音频；不会打开实际麦克风。');
      if(status.textContent!==line)status.textContent=line;
    };
    async function request(op, generation, fields={}, keepalive=false) {
      const abort=new AbortController(), timer=setTimeout(()=>abort.abort(),550);
      try {
        const reply=await fetch('/api/dictation',{method:'POST',headers:scopedHeaders,
          body:JSON.stringify({op,page,generation,...fields}),signal:abort.signal,keepalive});
        const state=await reply.json();
        if(!abort.signal.aborted&&reply.status===200&&state?.ok===true)return state;
      } catch (_) { /* Do not retry a click with an unknown delivery outcome. */ }
      finally { clearTimeout(timer); }
      return null;
    }
    async function observeRevokedRelease(revoked, generation) {
      const current=()=>gen===generation+1&&visible()&&input.value!==''&&
        !live&&!grant&&!attempt&&!pending&&!draft;
      if(!(await revoked)||!current())return;
      // At one normal heartbeat interval, observe only the already revoked
      // generation. No new generation/lease, no grants and no retry.
      await new Promise(resolve=>setTimeout(resolve,180));
      if(!current())return;
      const state=await request('status',generation);
      if(!current()||state?.generation!==generation||state.lease!==false||
         state.grant!==null||state.attempt!==null||state.draft!==null||state.taken!==null)return;
      if(state.stage==='dictation_release_unknown'){
        stage=state.stage;
        draw(); // display only
      }
    }
    function invalidate(message='', notify=true, observeRelease=false) {
      const before=gen++;
      const hadScope=live||Boolean(grant||attempt||pending||draft);
      const observe=observeRelease&&Boolean(attempt);
      grant=null; live=false; attempt=null; pending=null; draft=null;
      if(labels[stage]&&stage!=='dictation_release_unknown')stage='off';
      note=observe?'已保留当前输入。本次听写不会填入，录音释放尚未核实。':
        message||(hadScope?'已撤销本次听写，等待退出回执。':'');
      draw();
      if(notify&&hadScope){
        const revoked=request('revoke',before,{},true);
        if(observe)void observeRevokedRelease(revoked,before);
      }
    }
    function lost() {
      if(live||grant||attempt||pending||draft)invalidate('连接状态未确认，本次不会填入。');
    }
    async function update() {
      try {
        if(!eligible()){
          if(live||grant||attempt||pending||draft)invalidate();
          return;
        }
        const generation=gen, previousAttempt=attempt;
        const state=await request('status',generation);
        if(gen!==generation||!eligible())return;
        if(!state||state.generation!==generation){lost();return}
        available=true;
        stage=typeof state.stage==='string'?state.stage:'error';
        if(state.lease!==true){invalidate('本次面板时限已过，请重新点击。',false);return}
        live=true;
        grant=isId(state.grant)?state.grant:null;
        if(previousAttempt===attempt&&attempt&&state.attempt===attempt.id){
          const d=state.draft;
          if(!pending||pending.kind!=='take'){
            if(attempt.confirmed&&d&&isId(d.id)&&d.attempt===attempt.id&&typeof d.text==='string'&&
               d.text.length<=2000&&d.text.trim()&&!/[\r\n]/.test(d.text))draft=d;
            if(!draft&&attempt.confirmed&&!pending&&(stage==='off'||stage==='error')){
              invalidate('本次未生成草稿，可重新点击。');return;
            }
          }
        }
        draw();
      } finally {setTimeout(update,180)}
    }
    start.onclick=async e=>{
      if(!e.isTrusted||!eligible()||start.disabled)return;
      const scope=gen, one=attempt={id:opaque(),confirmed:false}, pressGrant=grant;
      const press=pending={kind:'start'};
      grant=null; stage='off'; note='等待本机确认本次听写。'; draw();
      const accepted=await request('start',scope,{attempt:one.id,grant:pressGrant});
      if(gen!==scope||attempt!==one||pending!==press||!eligible())return;
      pending=null;
      if(accepted?.attempt!==one.id){
        invalidate('未确认本次开始，已撤销。');return;
      }
      one.confirmed=true;
      draw();
    };
    cancel.onclick=e=>{if(e.isTrusted&&attempt)invalidate('已请求取消，不会填入本次听写。')};
    take.onclick=async e=>{
      if(!e.isTrusted||!eligible()||!draft||!attempt?.confirmed||pending)return;
      const scope=gen, one=attempt, picked=draft, transfer=pending={kind:'take'};
      draw();
      const ack=await request('take',scope,{attempt:one.id,draftId:picked.id});
      const current=()=>gen===scope&&attempt===one&&pending===transfer&&draft===picked&&eligible();
      if(!current())return;
      if(ack?.draftId!==picked.id){invalidate('这条听写没有确认，未填入。');return}
      // A late ACK cannot resurrect a draft after a takeover in another client.
      const proof=await request('status',scope);
      if(!current())return;
      if(proof?.generation!==scope||proof.lease!==true||proof.attempt!==one.id||proof.taken!==picked.id){
        invalidate('这条听写已经失效，未填入。');return;
      }
      const focusWasTake=document.activeElement===take;
      invalidate('已填入待核对听写，请核对后手动发送。');
      input.value=picked.text;
      input.dispatchEvent(new Event('input',{bubbles:true})); // normal editor revision; not a submission
      if(focusWasTake)input.focus(); // only the original explicit click may move focus
      draw();
    };
    function edited(event) {
      const manual=event?.isTrusted===true&&['beforeinput','input','compositionstart'].includes(event.type);
      if(live||grant||attempt||pending||draft)invalidate('当前输入已变更，本次听写已撤销。',true,manual);
      else draw();
    }
    for(const type of ['beforeinput','input','compositionstart'])input.addEventListener(type,edited);
    el('composer').addEventListener('submit',edited,true);
    window.addEventListener('blur',lost);
    window.addEventListener('pagehide',lost);
    document.addEventListener('visibilitychange',()=>{if(document.hidden)lost()});
    new MutationObserver(()=>{if(!eligible())edited();else draw()})
      .observe(panel,{attributes:true,attributeFilter:['hidden']});
    new MutationObserver(()=>{if(!eligible())edited();else draw()})
      .observe(document.body,{attributes:true,attributeFilter:['data-phase']});
    // No capture or owner request on page load; panel must be foregrounded.
    draw(); void update();
  }
})();
