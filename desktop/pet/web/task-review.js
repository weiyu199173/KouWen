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

  const stages={ready:'可核对当前委托，不读取真实屏幕。',offered:'本机核对请求已准备。',starting:'正在连接原委托。',expired:'本机请求已过期，请重新核对。',awaiting_permissions:'已关联，核对请求自准备起 30 秒有效。屏幕、接收方、任务范围和期限、键鼠输入均未授权。未读取、上传或操作电脑。',previewed:'只读演练已返回，不是操作回执。',cancelled:'本机预览已取消，不能据此判断外部操作。',unavailable:'未取得本次预览，未确认结果。'};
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
  const visible=()=>!document.hidden&&!$('panel')?.hidden&&document.hasFocus();
  function leaveDshPreview(){
    pressed=null;pending=null;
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
    const label=$('dsh-preview-detail');
    if(label)label.textContent=!bound?'':local&&!local.used
      ? '项目：'+(local.project??'默认项目')+' · 修订 '+bound.revision+'。'+
        (local.original!==local.goal?'原始目标（仅作上下文）：'+local.original+'。':'')+
        '本次目标：'+local.goal+'。仅关联本机委托；不采集屏幕、不发送、不输入。'
      : stages[status]??'未取得本机状态。';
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
  function drawDshPreview(id,state,command){
    const next=id&&same(id,state)&&Object.hasOwn(stages,state.status)?id:null;
    if(!same(next,bound)){leaveDshPreview();bound=next}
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
  window.XukongTaskReview = Object.freeze({draw,drawVision,hasVisionOffer,withdrawVision,drawDshPreview,leaveDshPreview});
})();
