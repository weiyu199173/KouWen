/* Private point-page LOCAL pair projection + trusted choice preparation.
 * No network, storage, screen/mic access, task submission or permission.
 * The original private task-review page supplies its current owner + epoch,
 * existing elements and submit callback. A transport ACK is not confirmation.
 */
(function(root){
  'use strict';
  const ROLE=['speaking','current'];
  const LABEL=['讲话时（仅用于理解指代）','当前画面'];
  const NOTICE='仅在本机核对这两幅画面。没有发送、模型调用或操作电脑。';
  const PROOF=/^[a-f0-9]{32}$/, HASH=/^[a-f0-9]{64}$/;
  const isId=(v,re)=>typeof v==='string'&&re.test(v);
  const positive=v=>Number.isSafeInteger(v)&&v>0;
  const sameTask=(a,b)=>a&&b&&typeof b.taskId==='string'&&b.taskId.length>0&&b.taskId.length<=128&&
    positive(b.revision)&&a.taskId===b.taskId&&a.revision===b.revision;
  function safePng(v){
    if(typeof v!=='string'||!v.startsWith('data:image/png;base64,'))return false;
    const body=v.slice(22);
    return body.length>0&&body.length<=180000&&body.length%4===0&&/^[A-Za-z0-9+/]+={0,2}$/.test(body);
  }
  function project(scope,bound){
    if(!sameTask(scope,bound)||scope.mode!=='point'||scope.phase!=='point_review'||
       !isId(scope.scopeId,PROOF)||scope.recipient!==null||!Array.isArray(scope.routePaths)||scope.routePaths.length!==0||
       !positive(scope.remainingMs)||scope.remainingMs>15000)return null;
    const row=scope.pointReview;
    if(!sameTask(row,bound)||row.status!=='offered'||!isId(row.reviewId,PROOF)||
       !Array.isArray(row.images)||row.images.length!==2)return null;
    const images=[];
    for(let i=0;i<2;i++){
      const p=row.images[i];
      if(!p||p.role!==ROLE[i]||!positive(p.ordinal)||!positive(p.width)||p.width>240||
         !positive(p.height)||p.height>160||!isId(p.sha256,HASH)||!safePng(p.image)||
         (i>0&&p.ordinal<=images[i-1].ordinal))return null;
      images.push(Object.freeze({role:ROLE[i],label:LABEL[i],ordinal:p.ordinal,width:p.width,
                                height:p.height,sha256:p.sha256,image:p.image}));
    }
    return Object.freeze({taskId:bound.taskId,revision:bound.revision,scopeId:scope.scopeId,
                          reviewId:row.reviewId,notice:NOTICE,images:Object.freeze(images)});
  }
  function same(a,b){
    return !!(a&&b&&sameTask(a,b)&&a.scopeId===b.scopeId&&a.reviewId===b.reviewId&&
      a.images.every((p,i)=>{
        const q=b.images[i];
        return p.role===q.role&&p.ordinal===q.ordinal&&p.sha256===q.sha256&&
               p.width===q.width&&p.height===q.height&&p.image===q.image;
      }));
  }
  const key=card=>card.scopeId+'/'+card.reviewId;
  function choicePayload(card,choice){
    if(!card||!['confirm_both','reject'].includes(choice))return null;
    return Object.freeze({scopeId:card.scopeId,reviewId:card.reviewId,choice,
      selection:Object.freeze(choice==='reject'?[]:card.images.map(({role,ordinal,sha256})=>
        Object.freeze({role,ordinal,sha256})))});
  }
  function attach(nodes,context,submit){
    // No lookup outside the caller's already-existing private detail controls.
    // Only caller owns offerId and the actual HTTP command/presence challenge.
    let shown=null,shownOwner=null,shownEpoch=null,pressed=null,digestMarker=null,digestsOK=false;
    const retired=new Set();
    const choices=[['confirm_both',nodes.confirm],['reject',nodes.decline]];
    function retire(card){
      if(!card)return;
      retired.add(key(card));
      if(retired.size>64)retired.delete(retired.values().next().value);
    }
    function clear(){
      retire(shown);shown=null;shownOwner=null;shownEpoch=null;pressed=null;digestMarker=null;digestsOK=false;
      nodes.root.hidden=true;nodes.notice.textContent='';
      for(const n of nodes.images){
        n.label.textContent='';n.img.removeAttribute('src');n.img.hidden=true;
        n.img.alt='';
      }
      for(const [,b] of choices)b.disabled=true;
    }
    function read(){
      const c=context();
      if(!c||c.active!==true||c.visible!==true||c.owned!==true||
         !c.owner||typeof c.owner!=='object'||!Number.isSafeInteger(c.epoch)||c.epoch<0)return null;
      const card=project(c.scope,c.bound);
      return card?{...c,card}:null;
    }
    function ready(card){
      return digestsOK&&!nodes.root.hidden&&card.images.every((p,i)=>{
        const img=nodes.images[i].img;
        return !img.hidden&&img.getAttribute('src')===p.image&&img.complete===true&&
               img.naturalWidth===p.width&&img.naturalHeight===p.height;
      });
    }
    async function verifyDigests(card,marker){
      let valid=false;
      try {
        // Verify the bytes actually bound to the two rendered image sources,
        // not merely the SHA strings in a DTO. No image crosses another API.
        const hashes=await Promise.all(card.images.map(async p=>{
          const bytes=Uint8Array.from(root.atob(p.image.slice(22)),c=>c.charCodeAt(0));
          const digest=await root.crypto.subtle.digest('SHA-256',bytes);
          return Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('');
        }));
        valid=hashes.every((h,i)=>h===card.images[i].sha256);
      } catch (_) {
        // Without a verified digest, confirmation is disabled; refusal works.
      }
      if(digestMarker!==marker||!same(shown,card))return;
      digestsOK=valid;
      render();
    }
    function render(){
      const c=read();
      if(!c||retired.has(key(c.card))){clear();return null;}
      if(shown&&(!same(shown,c.card)||shownOwner!==c.owner||shownEpoch!==c.epoch)){
        retire(shown);pressed=null;
        // A new image/prepared view using an OLD reviewId is not a fresh offer.
        if(retired.has(key(c.card))){clear();return null;}
      }
      const fresh=!shown||!same(shown,c.card)||shownOwner!==c.owner||shownEpoch!==c.epoch;
      shown=c.card;shownOwner=c.owner;shownEpoch=c.epoch;nodes.root.hidden=false;nodes.notice.textContent=NOTICE;
      if(fresh){digestMarker={};digestsOK=false;verifyDigests(shown,digestMarker);}
      shown.images.forEach((p,i)=>{
        const n=nodes.images[i];n.label.textContent=p.label;n.img.alt=p.label;n.img.hidden=false;
        if(n.img.getAttribute('src')!==p.image)n.img.setAttribute('src',p.image);
      });
      nodes.confirm.disabled=c.busy===true||!ready(shown);
      nodes.decline.disabled=c.busy===true;
      return shown;
    }
    function arm(event,choice,button,kind){
      pressed=null;
      if(event.isTrusted!==true||button.disabled||button.hidden)return;
      if(kind==='pointer'&&(event.button!==0||event.isPrimary===false))return;
      if(kind==='key'&&(event.repeat||event.isComposing||!['Enter',' ','Spacebar'].includes(event.key)))return;
      const c=read();
      if(!c){clear();return;}
      if(c.busy===true||shownOwner!==c.owner||shownEpoch!==c.epoch||!same(shown,c.card)||retired.has(key(c.card))||
         (choice==='confirm_both'&&!ready(c.card)))return;
      pressed={card:c.card,owner:c.owner,epoch:c.epoch,choice,kind,
               pointerId:Number.isSafeInteger(event.pointerId)?event.pointerId:null};
    }
    function clicked(event,choice,button){
      const p=pressed;pressed=null;
      if(event.isTrusted!==true||button.hidden||button.disabled||!p||p.choice!==choice)return;
      const fromPointer=Number.isSafeInteger(event.detail)&&event.detail>0;
      if((p.kind==='pointer')!==fromPointer||
         (fromPointer&&p.pointerId!==null&&Number.isSafeInteger(event.pointerId)&&p.pointerId!==event.pointerId))return;
      const c=read();
      if(!c){clear();return;}
      if(c.busy===true||c.owner!==p.owner||c.epoch!==p.epoch||
         !same(p.card,c.card)||!same(shown,c.card)||retired.has(key(c.card))||
         (choice==='confirm_both'&&!ready(c.card)))return;
      const payload=choicePayload(c.card,choice);
      // Spend this local gesture and remove displayed copies before delegating.
      // Neither an ACK, a stale read, nor a callback error resurrects the offer.
      retire(c.card);clear();
      submit(payload,c.owner,c.epoch);
    }
    for(const [,n] of nodes.images.entries()){
      n.img.onload=render;n.img.onerror=render;
    }
    for(const [choice,b] of choices){
      b.onpointerdown=e=>arm(e,choice,b,'pointer');
      b.onkeydown=e=>arm(e,choice,b,'key');
      b.onpointercancel=()=>{pressed=null;};
      b.onclick=e=>clicked(e,choice,b);
    }
    clear();
    return Object.freeze({render,clear});
  }
  root.XukongPointPairReview=Object.freeze({project,same,choicePayload,attach});
})(typeof window==='object'?window:globalThis);
