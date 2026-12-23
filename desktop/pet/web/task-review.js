/* Per-window task status and explicit, read-only synthetic image review. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const task = {
    none: '没有进行中的本机操作。',
    awaiting_approval: '等待你授权，尚未启动本机操作。',
    acting: '正在执行，尚未确认最终结果。',
    stopping: '已请求停止，仍在等待停止回执。'
  };
  const operations = {calculator:'系统计算器', editor_draft:'系统编辑器', owned_x11_draft:'自有 X11 草稿测试窗'};
  const steps = {
    opened:'已记录打开步骤。',
    target:'已记录目标核对步骤。',
    invoked:'已进入输入阶段。',
    submitted:'已有输入提交记录。',
    readback:'已记录读回步骤，仍须等待最终回执。'
  };
  const receipts = {
    none:'本机会话没有可显示的本机操作回执。',
    verified:'最近一笔本机操作已核实。不代表内容已保存或外发。',
    stopped:'最近一笔收到本机停止回执，此前可能已有操作。',
    'not-started':'最近一笔未启动本机操作。',
    unavailable:'最近一笔未获得系统操作结果。',
    unknown:'最近一笔结果未知。请先到目标应用核对，不要重试。'
  };
  const requests = {
    disabled:'本机会话未启用 Hermes 网关。',
    waiting:'此桌宠会话正在等待 Hermes 网关的首个响应，未核对服务端任务。',
    receiving:'已收到 Hermes 响应头，正在读取并核对正文，尚无可展示答复。',
    withdrawn:'此桌宠会话已撤回回复，不能确认 Hermes 服务端已停止。',
    withdrawn_ended:'本机已结束等待。撤回的文字不会展示，不能确认 Hermes 服务端已停止。',
    not_delivered:'本次未连接到 Hermes 网关，文字未发送。',
    delivery_unknown:'本次 Hermes 处理结果未知，未收到可核对答复。请到服务端核对，不会自动重试。',
    text_only:'最近一次 Hermes 返回的是文字答复，不是工具执行或系统操作的回执。',
    not_waiting:'此桌宠会话没有等待中的 Hermes 回复，无法据此判断服务端状态。'
  };
  function draw(value) {
    const panel = $('task-review'), local = $('task-review-local'), gateway = $('task-review-hermes');
    if (!panel || !local || !gateway) return;
    const valid = value?.schema === 1 && Object.hasOwn(task,value.local) &&
      Object.hasOwn(receipts,value.receipt) && Object.hasOwn(requests,value.hermes) &&
      (value.local === 'none' ? value.operation === null : Object.hasOwn(operations,value.operation)) &&
      (value.step === null || value.local === 'acting' && Object.hasOwn(steps,value.step));
    panel.hidden = !valid;
    if (!valid) {panel.open=false;local.textContent=gateway.textContent='';return}
    const active = value.local !== 'none';
    const detail = (active ? operations[value.operation]+'：' : '') + task[value.local] +
      (value.step === null ? '' : steps[value.step]) + (active ? '' : receipts[value.receipt]);
    if(local.textContent!==detail)local.textContent=detail;
    if(gateway.textContent!==requests[value.hermes])gateway.textContent=requests[value.hermes];
  }

  const visionLabels = Object.freeze({
    idle: '只核对内置合成图，不读取桌面、麦克风、对话或记忆。',
    review: '以下合成图和固定问题将在确认后送到所列接收方，不会执行电脑操作。',
    waiting: '正在等待本次只读判定；可立即撤回本页展示。',
    unknown: '没有可核对的判定。无法确认服务端结果，不会自动重试。',
    not_sent: '本次未交出合成图，未显示判定。',
    withdrawn_unsent: '本页已撤回。本次合成图未交给请求适配器。',
    withdrawn_unknown: '本页已撤回。合成图可能已送达，无法确认服务端是否停止。',
    result: '本次只读判定：'
  });
  const visionReasons = Object.freeze({
    ambiguous: '画面有歧义', not_visible: '未看到圆点', unreadable: '画面无法读清'
  });
  const approvalId=id=>typeof id==='string'&&/^[0-9a-f]{24}$/.test(id);
  let previousVision=null, visionCommand=null, visionOffer=null, localWithdrawal=null;
  function sendVision(kind, spec, button=null) {
    if (!visionCommand || kind!=='vision_withdraw' && document.hidden) return false;
    const send=visionCommand;
    if (kind==='vision_withdraw') {
      localWithdrawal=spec.offerId;
      const review=$('vision-review-approval');
      if(review)review.textContent='';
      const status=$('vision-review-status');
      if(status)status.textContent='本页已隐藏本次内容，正在确认撤回。';
    }
    if (button) button.disabled=true;
    if (send(kind,spec,outcome=>{
      if(outcome!=='accepted'&&previousVision?.offerId===(spec.offerId??null)) {
        const status=$('vision-review-status');
        if(status)status.textContent='本次请求未确认，请以更新后的状态为准。不会自动重试。';
        if(kind==='vision_prepare'&&button?.isConnected)button.disabled=false;
      }
    })) return true;
    if (kind==='vision_withdraw') localWithdrawal=null;
    if (button) button.disabled=false;
    return false;
  }
  function hasVisionOffer(){return visionOffer!==null&&localWithdrawal!==visionOffer}
  function withdrawVision(){return hasVisionOffer()&&sendVision('vision_withdraw',{offerId:visionOffer})}
  function drawVision(view, command) {
    const valid=view&&Object.hasOwn(visionLabels,view.status)&&typeof view.ready==='boolean'&&
      typeof view.busy==='boolean';
    // Older/default Hosts do not initialize or touch the optional review panel.
    if (!valid) {
      if (previousVision===null) return;
      previousVision=visionCommand=visionOffer=null;
      const region=$('vision-review'), review=$('vision-review-approval'), status=$('vision-review-status');
      if(region)region.hidden=true;
      if(review)review.textContent='';
      if(status)status.textContent='';
      return;
    }
    const region=$('vision-review'), review=$('vision-review-approval'), options=$('vision-review-samples');
    const status=$('vision-review-status');
    if (!region||!review||!options||!status) return;
    visionCommand=command;
    visionOffer=approvalId(view.offerId)?view.offerId:null;
    region.hidden=false;
    const key=JSON.stringify(view);
    if (key===previousVision?.key) return;
    previousVision={key,offerId:visionOffer};
    review.textContent='';
    options.querySelectorAll('button').forEach(button=>{
      button.disabled=!view.ready;
      button.onclick=event=>{
        if (event.isTrusted && !button.disabled && !region.hidden && !document.hidden && document.hasFocus())
          sendVision('vision_prepare',{sample:button.dataset.visionSample},button);
      };
    });
    status.textContent=visionLabels[view.status];
    if (visionOffer&&localWithdrawal===visionOffer) {
      status.textContent='本页不会再显示已撤回的内容。';
      return;
    }
    if (view.status==='result') {
      const d=view.decision;
      if(d?.kind==='candidate'&&d.reason==='visible'&&['left','right'].includes(d.candidate))
        status.textContent+=d.candidate==='left'?'左侧方框。':'右侧方框。';
      else if(d?.kind==='wait'&&d.candidate===null&&Object.hasOwn(visionReasons,d.reason))
        status.textContent+='等待确认（'+visionReasons[d.reason]+'）。';
      else status.textContent='未收到有效的只读判定。';
    }
    if (view.busy&&view.status!=='waiting') status.textContent+=' 本机仍在等待请求退出。';
    if (!visionOffer) return;
    const id=visionOffer;
    function addButton(kind,label) {
      const button=document.createElement('button');
      button.type='button'; button.textContent=label;
      button.onclick=event=>{
        if (event.isTrusted && button.isConnected && !button.disabled && id===visionOffer &&
            !region.hidden && !document.hidden && document.hasFocus())
          sendVision(kind,{offerId:id},button);
      };
      review.append(button);
    }
    if(view.status==='review') {
      if(typeof view.png!=='string'||!/^data:image\/png;base64,[A-Za-z0-9+/=]{1,4096}$/.test(view.png)||
         typeof view.destination!=='string'||view.destination.length>80||
         typeof view.prompt!=='string'||view.prompt.length>1024) return;
      const destination=document.createElement('p'), image=document.createElement('img'), prompt=document.createElement('p');
      destination.textContent='接收方：'+view.destination; prompt.textContent=view.prompt;
      image.alt='本次将发送的合成测试图'; image.width=160; image.height=56; image.src=view.png;
      review.append(destination,image,prompt);
      addButton('vision_confirm','确认发送这一张合成图');
    }
    addButton('vision_withdraw','撤回视觉核对');
  }

  const stages={ready:'可核对当前委托，不读取真实屏幕。',offered:'本机核对请求已准备。',starting:'正在连接原委托。',expired:'本机请求已过期，请重新核对。',awaiting_permissions:'已关联，核对请求自准备起 30 秒有效。屏幕、接收方、任务范围和期限、键鼠输入均未授权。未读取、上传或操作电脑。',scoped:'原窗已核对过本次范围。是否已读取、发送或操作须独立核实。',previewed:'只读演练已返回，不是操作回执。',cancelled:'本机预览已取消；已发出的内容不能撤回，输入结果不明时先核实，不要重试。',unavailable:'未取得本次预览，未确认结果。'};
  let bound=null,view=null,send=null,local=null,pending=null,pressed=null,expiryTimer=null;
  function expireUnused(){
    if(!local||local.used||performance.now()<local.until)return false;
    local=null;pressed=null;return true;
  }
  function armExpiry(){
    if(expiryTimer!==null)clearTimeout(expiryTimer);
    expiryTimer=null;
    if(local&&!local.used)expiryTimer=setTimeout(tickExpiry,Math.max(0,Math.ceil(local.until-performance.now())));
  }
  function tickExpiry(){
    expiryTimer=null;
    if(expireUnused())renderPreview();else armExpiry();
  }
  const same=(a,b)=>a&&b&&a.taskId===b.taskId&&a.revision===b.revision;
  const reviewPane=()=>{
    const panel=$('panel'),mode=panel?.dataset?.petView;
    return !panel?.hidden&&(!mode||mode==='detail')&&panel?.dataset?.detailOwner!=='stale'&&
      $('appearance-settings')?.hidden!==false;
  };
  const visible=()=>!document.hidden&&reviewPane()&&document.hasFocus();
  function leaveDshPreview(){
    clearPermission();pressed=null;pending=null;
    const old=local;local=null;armExpiry();
    if(old)send?.('dsh_preview_cancel',{...old.id,offerId:old.token},()=>{});
    renderPreview();
  }
  function renderPreview(){
    const box=$('dsh-preview'),prepare=$('dsh-preview-prepare'),start=$('dsh-preview-start'),cancel=$('dsh-preview-cancel');
    if(!box||!prepare||!start||!cancel)return;
    const status=view?.status;
    box.hidden=!bound;
    const retired=status==='expired'||status==='cancelled';
    const canPrepare=status==='ready'||(retired&&view.canReviewAgain===true);
    prepare.hidden=!bound||!!local||!canPrepare;
    prepare.disabled=!!pending;
    // A new private offer can arrive before the old terminal snapshot changes.
    start.hidden=!local||local.used||retired;
    start.disabled=!!pending;
    cancel.hidden=!local;
    cancel.textContent=status==='scoped'?'撤销本次看屏、发送及输入许可':'取消预览';
    const label=$('dsh-preview-detail');
    if(label)label.textContent=!bound?'':local&&!local.used
      ? '项目：'+(local.project??'默认项目')+' · 修订 '+bound.revision+'。'+
        (local.original!==local.goal?'原始目标（仅作上下文）：'+local.original+'。':'')+
        '本次目标：'+local.goal+'。仅关联本机委托；不采集屏幕、不发送、不输入。'
      : status==='awaiting_permissions'&&view?.scopeAvailable!==true
        ? '已关联，核对自准备起 30 秒有效。屏幕、接收方、任务范围和键鼠输入均未授权。当前环境未开放看屏、发送和输入。'
        : stages[status]??'未取得本机状态。';
    drawPermission();
    for(const [button,action] of [[prepare,'prepare'],[start,'start'],[cancel,'cancel']]){
      const arm=e=>{pressed=e.isTrusted&&visible()&&!button.hidden&&!button.disabled&&bound?
        {id:bound,action,token:local?.token}:null};
      button.onpointerdown=e=>{if(e.button===0&&e.isPrimary!==false)arm(e)};
      button.onkeydown=e=>{if(!e.repeat&&['Enter',' ','Spacebar'].includes(e.key))arm(e)};
      button.onpointercancel=()=>{pressed=null};
      button.onclick=e=>{
        if(expireUnused()){renderPreview();return}
        const press=pressed;pressed=null;
        if(!e.isTrusted||!visible()||button.disabled||button.hidden||!same(press?.id,bound)||
           press.action!==action||press.token!==local?.token||(pending&&action!=='cancel'))return;
        const id=bound,request=pending={at:performance.now()};
        if(action==='cancel'){leaveDshPreview();return}
        if(action==='start')local.used=true;
        renderPreview();
        send('dsh_preview_'+action,{...id,...(action==='start'?{offerId:local.token}:{})},(ack,offer)=>{
          const valid=ack==='accepted'&&same(id,offer)&&typeof offer.offerId==='string'&&/^[a-f0-9]{32}$/.test(offer.offerId);
          if(request!==pending||!same(bound,id)||!visible()){
            if(action==='prepare'&&valid)send('dsh_preview_cancel',{...id,offerId:offer.offerId},()=>{});
            return
          }
          pending=null;
          if(action==='prepare'&&valid&&typeof offer.goal==='string'&&typeof offer.originalGoal==='string'){
            local={id,token:offer.offerId,goal:offer.goal,original:offer.originalGoal,project:offer.project,used:false,until:request.at+30000};armExpiry();
          }
          renderPreview();
        });
      };
    }
  }
  // The owner view alone can read the short private grant. Shared polling
  // carries no scope, picture, suggestion or reusable permission.
  let permission=null,permissionEpoch=0,permissionTimer=null,permissionBusy=false,scopeTimer=null,scopeUntil=0,expiryKey=null;
  let pairReview=null;
  function clearPermission(){
    pairReview?.clear();
    if(scopeTimer!==null)clearTimeout(scopeTimer);scopeTimer=null;scopeUntil=0;expiryKey=null;
    ++permissionEpoch;permission=null;permissionBusy=false;if(permissionTimer!==null)clearTimeout(permissionTimer);permissionTimer=null;
    const img=$('dsh-scope-image');if(img){img.removeAttribute?.('src');img.hidden=true}
  }
  const scopes={point:'只在本机核对已许可的测试窗、语音时间和窗内指针；不点击，不发送',local:'只在本机看一张，不发送、不输入',send:'发送至列出的接收方；只指示，禁止系统输入',
                input:'允许发送；每笔系统输入仍需在这里单独核对，拒绝即不投递'};
  const owned=()=>!!(view?.scopeAvailable===true&&local?.used&&bound&&same(bound,local.id)&&['awaiting_permissions','scoped'].includes(view?.status)&&
                        !document.hidden&&reviewPane());
  function expirePermission(){
    if(!permission||!scopeUntil||performance.now()<scopeUntil)return false;
    const old=permission;clearPermission();
    // Retire the epoch, including in-flight reads. No old image, proposal,
    // scope token or target detail remains usable after tab suspension.
    permission={taskId:old.taskId,revision:old.revision,mode:old.mode,phase:'expired',uncertainInput:old.uncertainInput===true};
    drawPermission();return true;
  }
  function receiveScope(x,started){
    if(scopeTimer!==null)clearTimeout(scopeTimer);
    scopeTimer=null;
    if(!Number.isSafeInteger(x.remainingMs)||x.remainingMs<0||x.remainingMs>90000){clearPermission();return}
    const key=x.scopeId+':'+(x.actionId||(['offered','selecting'].includes(x.phase)?'offer':'active'));
    const observed=started+x.remainingMs;
    scopeUntil=expiryKey===key?Math.min(scopeUntil,observed):observed;expiryKey=key;permission=x;
    if(!expirePermission()){
      scopeTimer=setTimeout(function expire(){scopeTimer=null;if(!expirePermission()&&permission)
        scopeTimer=setTimeout(expire,Math.max(1,Math.ceil(scopeUntil-performance.now())))},Math.max(1,Math.ceil(scopeUntil-performance.now())));
    }
  }
  function lostScope(){
    // An ambiguous reply never means consent. Retire private media, stop
    // presence replies and veto this exact association without resubmission.
    const owner=local;
    clearPermission();
    permission={phase:'lost'};
    drawPermission();
    if(owner)send('dsh_preview_cancel',{...owner.id,offerId:owner.token},()=>{});
  }
  function pollScope(afterConfirmedGesture=false){
    if(permissionTimer!==null)clearTimeout(permissionTimer);
    if(!owned()||!permission?.scopeId||permissionBusy||expirePermission())return;
    const epoch=permissionEpoch,owner=local,old=permission;
    permissionTimer=setTimeout(()=>{
      if(!owned()||epoch!==permissionEpoch||local!==owner||permissionBusy)return;
      const started=performance.now();
      send('dsh_scope_read',{...owner.id,offerId:owner.token,scopeId:old.scopeId},(ack,x)=>{
        if(epoch!==permissionEpoch||local!==owner||!owned())return;
        if(ack==='accepted'&&same(x,bound)&&x.scopeId===old.scopeId&&x.mode===old.mode){
          receiveScope(x,started);
          if(epoch===permissionEpoch&&owned()&&permission?.scopeId===old.scopeId&&
             typeof x.presenceId==='string'&&/^[a-f0-9]{32}$/.test(x.presenceId))
            send('dsh_scope_presence',{...owner.id,offerId:owner.token,scopeId:old.scopeId,presenceId:x.presenceId},()=>{});
        }
        else {lostScope();return}
        drawPermission();
        if(permission&&!['finished','local_viewed','point_missing','unavailable','cancelled','expired','disconnected'].includes(permission.phase))pollScope();
      });
    },afterConfirmedGesture?0:340);
  }
  // Only the original private view may add a brief to its existing bubble.
  // No frame, target, model prose, identifier, or permission leaves this view.
  function scopeBrief(id){
    const x=permission;
    if(!owned()||view.status!=='scoped'||!same(id,bound)||!same(x,bound)||!x.scopeId||!scopeUntil||
       performance.now()>=scopeUntil)return '';
    if(x.uncertainInput===true||x.phase==='finished'&&x.outcome==='input_outcome_unknown')
      return '此笔输入可能已执行；请先核实原窗口，不要重试。';
    if(x.phase==='disconnected')return '核对页失联，本次许可已停；先核实已经提交的内容。';
    if(x.phase==='unavailable')return '本次通道不可用，结果未核实。请先检查原窗口。';
    if(x.phase==='point_shown'&&x.mode==='point')return '已对照说话时与当前测试窗；未外发、未点击。';
    if(x.phase==='point_missing'&&x.mode==='point')return '指认证据不足，本轮已停；请重新核对来源和许可后再指，未执行操作。';
    if(x.phase==='local_viewed'&&x.mode==='local')return '已在本机取得一张画面，未外发、未输入。';
    if(x.phase!=='finished')return '';
    if(x.mode==='input'&&x.uncertainInput===false&&x.outcome==='user_verified')return '用户已另行核实本轮目标。';
    if(x.outcome==='pending_previous_input')return '有先前输入尚未核实；请核对原窗口，不要重试。';
    if(['readback_focus_changed','readback_geometry_changed','readback_focus_unbound','readback_target_changed',
        'readback_scope_unbound','readback_unavailable'].includes(x.outcome))
      return x.mode==='input'?'已提交输入，但新画面未能核实结果；请核对原窗口，不要重试。':
        '回执与本次输入限制不一致，无法核实结果；请先核对原窗口。';
    if(x.outcome==='stopped'||x.outcome==='interrupted')return '本轮已中止，目标未核实；先检查原窗口。';
    if(x.outcome==='needs_user')return '本轮需要澄清，目标尚未核实。';
    return '目标尚未核实。';
  }
  function renderPairReview(){
    if(!pairReview&&window.XukongPointPairReview){
      const nodes={root:$('dsh-point-pair'),notice:$('dsh-point-pair-notice'),
        confirm:$('dsh-point-pair-confirm'),decline:$('dsh-point-pair-decline'),
        images:['speaking','current'].map(role=>({img:$('dsh-point-pair-'+role),label:$('dsh-point-pair-'+role+'-label')}))};
      if(nodes.root&&nodes.notice&&nodes.confirm&&nodes.decline&&nodes.images.every(n=>n.img&&n.label)){
        pairReview=window.XukongPointPairReview.attach(nodes,()=>({
          active:!!scopeUntil&&performance.now()<scopeUntil,visible:visible(),owned:owned(),
          owner:local,epoch:permissionEpoch,busy:permissionBusy,scope:permission,bound}), (choice,owner,priorEpoch)=>{
          if(!owned()||permissionBusy||local!==owner||permissionEpoch!==priorEpoch||expirePermission())return;
          const epoch=++permissionEpoch;
          if(permissionTimer!==null)clearTimeout(permissionTimer);permissionBusy=true;
          permission={...permission,phase:'point_review_pending',image:null,pointReview:null};
          drawPermission();
          send('dsh_scope_pair_decide',{...owner.id,offerId:owner.token,...choice},ack=>{
            if(!owned()||local!==owner||epoch!==permissionEpoch)return;
            permissionBusy=false;
            if(ack!=='accepted'){lostScope();return}
            drawPermission();pollScope(true);
          });
        });
      }
    }
    pairReview?.render();
  }
  function drawPermission(){
    const box=$('dsh-scope');if(!box)return;
    box.hidden=!owned();
    window.XukongPet?.refreshScopeBrief?.();
    const x=permission;
    const proposalText=a=>{
      const names={click:'点击',key:'按键',type_text:'输入文本',scroll_up:'向上滚动',scroll_down:'向下滚动',wait:'等待',done:'核实目标是否完成',ask:'需要澄清'};
      const args=a.key?' '+a.key:a.text?'「'+a.text+'」':Number.isInteger(a.x)&&Number.isInteger(a.y)?'（'+a.x+'，'+a.y+'）':'';
      return (names[a.action]||'未识别的提议')+args+'。画面依据：'+(a.evidence||'未提供')+'。预期变化：'+(a.expected||'未提供');
    };
    let msg='';
    if(x?.phase==='lost'){
      msg='无法核对授权状态，已请求撤回。已发出的内容或输入请先核实，不要重试。';
    }else if(x?.phase==='expired'){msg='本次核对或许可已过期，已隐藏画面，不能确认或继续。已发出的内容不能撤回。'+(x.uncertainInput===true?'此笔输入可能已执行，先核实，不要重试。':'')}else if(x){
      const target=x.target||'尚未取得前台范围';let what='';
      if(x.phase==='selecting')what='只核对窗口身份，请切到目标，再返回此处；尚未读取或发送。';
      else if(x.phase==='offered')what=x.realBatchOnly===true?'尚未授权。本次目标是独立私有自有测试窗口，无需切换你的桌面窗口；核对后才可同意。':'尚未授权。核对后如同意，请在 3 秒内切回同一窗口；不自动激活窗口。';
      else if(x.phase==='accepted')what='本机已收到本次许可，不代表已看见、已发送或执行成功。';
      else if(x.phase==='step')what='以下是待核对的单步提议；不是操作回执。';
      else if(x.phase==='finished')what='本轮已结束。'+scopeBrief(bound)+'已发送或已提交的内容不会被撤回。';
      else if(x.phase==='local_viewed')what=x.ownedWindowOnly?'已取得一张本机自有测试窗；没有网络发送或输入。':'已取得一张本机整屏；没有网络发送或输入。';
      else if(x.phase==='unavailable')what='本次通道不可用。若已发出数据或逐步核准过输入，结果可能未知；先核实，不要重发或重试。';
      else if(x.phase==='disconnected')what='本机核对页失联，许可已停。已发送的不能撤回，输入结果不明时先核实，不要重试。';
      else if(x.phase==='expired')what='许可已过期，不能继续，已发送的请求不能撤回。';
      else what='本次已停止或等待本机核对，未确认结果。';
      msg='项目：'+(x.project??'默认项目')+' · 委托 '+x.taskId+' · 修订 '+x.revision+'。本次目标：'+x.goal+'。'+
        (x.originalGoal!==x.goal?'同时作为上下文的原目标：'+x.originalGoal+'。':'')+
        (x.ownedWindowOnly===true?'范围：仅本次专属虚构自有测试窗口，不是用户桌面。':'范围：整个已绑定显示器，可能含其他窗口和通知，不是只发单窗；若只允许指定窗口或区域，不要批准。')+target+'。'+(x.realBatchOnly===true?'仅本轮一笔点击仍需逐步核对；核实需另一明确手势':scopes[x.mode])+'。'+
        (x.mode==='local'?'无接收方，不调用模型，不产生模型费用。':
         (x.recipient?'接收方 '+x.recipient+'；本次同时允许 '+(x.routePaths||[]).join('、')+
           '。Files 可先上传（原 SDK 请求 7 天后过期，不保证届时删除）；Messages 可引用文件或在同一服务内联同图。':'正式云通道已关闭。原 SDK 的 DeepSeek 接口包括 api.deepseek.com/models（凭据查询模型列表）、/anthropic/v1/files 与 /anthropic/v1/messages；本次不准向其发出请求。')+
          (x.realBatchOnly===true?'仅当前目标测试窗操作前/后两幅必要图与本轮明确目标及动作历史；真人原音不外发。最多2次图片上传尝试和2次模型判断，各1024输出token，关闭思考，不重试；可能计费和留存，非金额硬上限。':
          x.ownedWindowOnly===true?'范围包括测试窗口当前图、后续独立新图、目标及本轮动作历史；先前本机指认两图不外发。':'范围包括整屏图、目标及本轮动作历史、服务识别字段；正式服务可能留存及计费，不能保证删除、免费或撤回。'))+
        '核对票最长 30 秒；确认后最多 90 秒，不续期。原核对页须保持可见，不必一直聚焦；关页或失联即停止新增操作。'+what+
        (x.uncertainInput===true?' 此笔输入可能已执行，最终回执不确定；先在原目标核实，不要重试。':'')+
        (x.action?' 模型提议（不是授权）：'+proposalText(x.action):'');
    }
    if(x?.mode==='point'&&!['expired','disconnected','cancelled','lost'].includes(x.phase)){
      const note={selecting:'只核对现有来源。',offered:'本次专用于指认，不是改口；确认后请指向测试窗并说“这个”。',
        accepted:'请指给我看。',point_review:'请确认两图的角色和来源。仅本机核对。',
        point_review_pending:'正在核对你的选择，尚未确认。',point_handoff_closing:'正在结束本次指认声音采样，尚未允许输入。',point_review_declined:'本机双图已拒绝，未发送、未操作。',
        point_shown:x.pointReviewOutcome==='confirmed_local_only'?'两幅图已本机确认；没有外发或操作。可另行明确核对输入范围。':'左图：说话时（红圈是记录到的窗内指针候选位置）；右图：后续当前观察。未操作。',
        point_missing:'我没有足够资料确认你指的地方。本轮已停，请重新准备并核对同一测试窗和许可后再指。',unavailable:'来源不可用，请重新核对。'};
      msg='本次目标：'+(x.goal||'')+'。只核对指定测试窗口；'+
          (x.pointThenInput===true?'本次明确选择后才开启专用本地麦克风、采集本次自有测试窗和窗内指针；先结束原听写，15秒内收尾，不外发、不输入。':
            '仅使用已另行许可的专用声音采样时段、窗内指针和既有测试画面。本机最多暂存四张缩略图，许可最长15秒，退出清除；不开麦、不另抓屏、不外发、不点击。')+(note[x.phase]||'请等待当前核对。');
    }
    const detail=$('dsh-scope-detail');if(detail)detail.textContent=box.hidden?'':msg;
    const img=$('dsh-scope-image');
    if(img){img.alt=x?.mode==='point'?'左：说话时，红圈为窗内指针；右：当前观察':x?.ownedWindowOnly===true?'本次自有测试窗缩略图（仅本窗）':'本次已获准的整屏缩略图（仅本窗）';if(!box.hidden&&typeof x?.image==='string'&&/^data:image\/png;base64,[A-Za-z0-9+/=]{1,360000}$/.test(x.image)){
      img.src=x.image;img.hidden=false;
    }else{img.removeAttribute?.('src');img.hidden=true}}
    for(const action of ['point','point-pair-optin','local','send','input','grant','accept','decline']){
      const b=$('dsh-scope-'+action);if(!b)continue;
      const mode=action==='point-pair-optin'?'point':action;
      const selecting=Object.hasOwn(scopes,mode);
      const allowed=Array.isArray(view?.scopeModes)&&view.scopeModes.includes(mode);
      const handoffRequired=view?.pointThenInput===true;
      const referenceReady=x?.mode==='point'&&x.phase==='point_shown'&&x.pointReviewOutcome==='confirmed_local_only'&&!!x.scopeId;
      b.hidden=box.hidden||['lost','disconnected'].includes(x?.phase)||(selecting&&!allowed)||
                       (handoffRequired&&(action==='point'||action==='input'&&!referenceReady))||
                       (selecting?!!x&&['accepted','step','observation','finished','point_review','point_review_pending','point_handoff_closing'].includes(x.phase):
                       action==='grant'?x?.phase!=='offered':x?.phase!=='step'||!x?.actionId);
      b.disabled=permissionBusy;
      if(action==='grant')b.textContent=x?.mode==='point'&&x.pointThenInput===true?'启动本次本机指认麦克风':'仅同意上述本次范围';
      if(action==='input')b.textContent=view?.realBatchOnly===true?'核对专属测试窗发送及逐步输入':'核对整屏发送及逐步输入';
      if(action==='accept'&&x?.action)b.textContent=x.action.action==='done'?'我另行核实本轮目标达成':x.realBatchOnly===true?'仅允许此测试窗这一步':'仅允许这一步，随后切回原窗口';
      const arm=e=>{pressed=e.isTrusted&&visible()&&!b.hidden&&!b.disabled&&owned()?
        {id:bound,action,scope:x?.scopeId,step:x?.actionId,epoch:permissionEpoch}:null};
      b.onpointerdown=e=>{if(e.button===0&&e.isPrimary!==false)arm(e)};
      b.onkeydown=e=>{if(!e.repeat&&['Enter',' ','Spacebar'].includes(e.key))arm(e)};
      b.onpointercancel=()=>{pressed=null};
      b.onclick=e=>{
        const q=pressed;pressed=null;
        if(expirePermission())return;
        if(!e.isTrusted||!visible()||b.disabled||b.hidden||!owned()||!same(q?.id,bound)||q.action!==action||
          q.scope!==x?.scopeId||q.step!==x?.actionId||q.epoch!==permissionEpoch)return;
        const owner=local,epoch=++permissionEpoch,started=performance.now();
        if(permissionTimer!==null)clearTimeout(permissionTimer);permissionBusy=true;
        const kind=selecting?'prepare':action==='grant'?'grant':'step';
        if(selecting){if(scopeTimer!==null)clearTimeout(scopeTimer);scopeTimer=null;scopeUntil=0;expiryKey=null;permission=null}
        drawPermission();
        const p={...owner.id,offerId:owner.token,...(selecting?{mode,...(action==='point-pair-optin'?{pointReviewOptIn:true}:{}),
                    ...(action==='input'&&handoffRequired?{referenceScopeId:x.scopeId}:{})}:kind==='grant'?{scopeId:x.scopeId}:
                      {scopeId:x.scopeId,actionId:x.actionId,accept:action==='accept'})};
        send('dsh_scope_'+kind,p,(ack,offer)=>{
          if(!owned()||local!==owner||epoch!==permissionEpoch)return;
          permissionBusy=false;
          if(ack!=='accepted'){lostScope();return}
          if(selecting){
            if(!same(offer,bound)||offer.mode!==mode||typeof offer.scopeId!=='string'||!/^[a-f0-9]{32}$/.test(offer.scopeId)){
              lostScope();return
            }
            receiveScope(offer,started);
          }else if(permission){permission={...permission,phase:'waiting',actionId:null,action:null,image:null}}
          drawPermission();
          // The Host may already be waiting on this private page. Once we
          // have the real grant/step receipt, service its first read without
          // another polling interval. Never answer while the receipt is
          // pending or lost; all later reads retain their regular cadence.
          pollScope(!selecting);
        });
      };
    }
    renderPairReview();
  }
  function drawDshPreview(id,state,command){
    const next=id&&same(id,state)&&Object.hasOwn(stages,state.status)?id:null;
    if(!same(next,bound)){leaveDshPreview();bound=next}
    if(permission&&(!local||!same(next,bound)||!['awaiting_permissions','scoped'].includes(state?.status)))clearPermission()
    // A successful prepare response may precede the poll that observes its offer.
    // Once actually retired/expired, clear private text and allow a fresh gesture.
    if(local&&!local.used&&((view?.status==='offered'&&state?.status==='ready')||
        performance.now()>=local.until))local=null;
    if(local?.used&&view?.status==='offered'&&state?.status==='ready')local=null;
    view=next?state:null;send=command;
    if(state?.status==='unavailable'||(local?.used&&['expired','cancelled'].includes(state?.status)))local=null;
    renderPreview();
  }
  window.addEventListener?.('pagehide',leaveDshPreview);
  document.addEventListener?.('visibilitychange',()=>{if(document.hidden)leaveDshPreview()});
  window.XukongTaskReview = Object.freeze({draw,drawVision,hasVisionOffer,withdrawVision,drawDshPreview,leaveDshPreview,scopeBrief});
})();
