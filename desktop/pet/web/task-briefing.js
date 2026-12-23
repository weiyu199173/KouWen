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
  function project(s) {
    if(!s||typeof s!=='object'||s.replyRefreshPending===true)return null;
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
  function projectFacts(snapshot){
    const f=textFact(snapshot);
    if(f?.events){
      const fixture=snapshot.dshTextReceiver==='local_fixture';
      return f.events.map(event=>{
        const [status,title,data]=textStages[event.stage];
        const label=fixture?'本机测试 · '+title:title;
        return {...make('dsh',f.taskId,f.revision,status,label,
          event.stage==='reply'&&fixture?
            ['本机虚构回环文字答复已返回；不是实际模型或电脑操作回执。',true]:data),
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
    let scope=null, highest=0, currentKey=null, currentGroup=null, lineage=null, revision=null;
    let visible=[], tick=null, held=false, generation=0, ordinal=0;
    function clear(){
      generation++;ordinal=0;records.clear();retired.clear();revokedRevisions.clear();
      taskOrdinals.clear();streamHeads.clear();highestTurns.clear();visible=[];
      currentKey=currentGroup=lineage=revision=null;scope=null;held=false;
    }
    const laneOf=f=>JSON.stringify([f.kind,f.taskId]);
    const identityOf=f=>JSON.stringify([generation,f.kind,f.taskId,f.revision]);
    const groupOf=f=>f.eventSeq===undefined?null:JSON.stringify([identityOf(f),f.turn]);
    const keyOf=f=>f.eventSeq===undefined?identityOf(f):JSON.stringify([groupOf(f),f.eventSeq]);
    const isCurrent=r=>r&&(r.key===currentKey||currentGroup!==null&&groupOf(r)===currentGroup);
    const active=r=>r&&!r.closed;
    const waiting=()=>[...records.values()].filter(r=>active(r)&&!visible.includes(r.key));
    const nextWaiting=()=>{
      const q=waiting(), fixed=q.find(r=>r.fixed);
      // A new terminal native text event should follow its own already
      // observed milestones, not leap over them or claim completed early.
      return fixed&&groupOf(fixed)!==null?
        q.find(r=>groupOf(r)===groupOf(fixed)&&r.eventSeq<fixed.eventSeq)||fixed:
        fixed||q[0];
    };
    function displayRates(){
      const out=new Map();
      const shown=visible.filter(k=>active(records.get(k)));
      for(const k of shown)if(!records.get(k).fixed)out.set(k,held?0:1);
      // Pressure does not remove a card or change its elapsed progress.
      // Only the oldest displayed temporary card runs faster. The initial
      // eight-second budget remains the same; 1/2/3+ waiting cards produce
      // 2/3/4x pace, respectively. Fixed cards never enter this clock.
      const backlog=waiting().length;
      if(!held&&shown.length===3&&backlog>0&&out.size)
        out.set(out.keys().next().value,1+Math.min(3,backlog));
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
    }
    function fill(){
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
    function ingest(snapshot,meta,now=performance.now()){
      if(!meta||typeof meta.scope!=='string'||!meta.scope||meta.scope.length>128||
         !Number.isSafeInteger(meta.sequence)||meta.sequence<=highest)return false;
      advance(now);
      highest=meta.sequence;
      if(scope!==meta.scope){clear();scope=meta.scope;}
      const facts=projectFacts(snapshot), fact=facts.at(-1);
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
           facts.some(item=>records.has(keyOf(item))&&records.get(keyOf(item)).status!==item.status)){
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
          if(!records.has(key))records.set(key,{...item,key,ordinal:order,closed:false,left:ttl});
        }
        fill();return true;
      }
      let r=records.get(k);
      // A terminal local receipt and an exact paused DSH revision cannot
      // become active merely because a stale sampled state arrives late.
      if(r&&(r.kind==='local'&&Object.hasOwn(finalLocal,r.status)&&Object.hasOwn(activeLocal,fact.status)||
             r.kind==='dsh'&&(['paused','revoked'].includes(r.status)&&fact.status!==r.status))){
        currentKey=currentGroup=null;fill();return true;
      }
      if(!r){
        r={...fact,key:k,ordinal:++ordinal,closed:false,left:ttl};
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
    function card(r,rates){
      if(!r)return null;
      const current=isCurrent(r);
      const historical=current||r.eventSeq!==undefined||
        (r.kind==='local'&&Object.hasOwn(finalLocal,r.status)||
         r.kind==='dsh'&&['text-reply','text-failed','previewed','expired','cancelled','unavailable','paused','revoked'].includes(r.status));
      // These are observations within this page, not task ledger rows.
      // No authorization/review ticket, original text or project content is
      // retained. An old pending hint must not look like current authority.
      return Object.freeze({
        key:r.key,kind:r.kind,taskId:r.taskId,revision:r.revision,ordinal:r.ordinal,
        ...(r.turn!==undefined?{turn:r.turn}:{}),
        ...(r.eventSeq!==undefined?{eventSeq:r.eventSeq}:{}),
        remainingMs:r.fixed?null:Math.max(0,r.left),
        progress:r.fixed?0:Math.max(0,Math.min(1,1-r.left/ttl)),
        rate:rates.get(r.key)||0,
        status:historical?r.status:'stale',title:historical||r.turn===undefined?r.title:'DSH 状态待核对',
        summary:historical?(current?(r.eventSeq!==undefined&&r.key!==currentKey?'先前阶段：'+r.summary:r.summary):'曾观察：'+r.summary):'该任务已不在本页当前状态中；需重新核对，旧授权不再作为依据。',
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
        const event={...r,eventSeq:seq,status:'revoked',title:'DSH 委托已撤销',
          summary:'本机已撤销此委托；先前送达的请求或操作仍需核对。',fixed:true,closed:false,left:ttl};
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
    return Object.freeze({ingest,view,admit,dismiss,select,confirmDshRevoked,reset:clear});
  }
  const api=Object.freeze({create,textFact});
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.XukongTaskBriefing=api;
})(globalThis);