// MIT KouWen. GNOME-only local metadata complement to the actual Freefall
// Portal/PipeWire desktop capture. No image capture, input, Titles, clipboard,
// external destination, user event logging or general window-list interface.
const finite = n => typeof n === 'number' && Number.isFinite(n);
const rect = r => Array.isArray(r) && r.length === 4 && r.every(finite) && r[2] > 0 && r[3] > 0;
const safePeer = peer => typeof peer === 'string' && /^:[0-9]+\.[0-9]+$/.test(peer);
const sensitive = /keepass|1password|bitwarden|lastpass|passbolt|password|secrets?|credential|private key|wallet|banking|密码|口令|密钥|银行|支付|私密/i;

export function protectedRegisteredApp(id,name,excluded=[]){
  return typeof id!=='string'||typeof name!=='string'||excluded.includes(id)||
    excluded.includes(id.replace(/\.desktop$/,''))||sensitive.test(id+' '+name)||/kouwen|叩问/i.test(id+' '+name);
}

export function protectedWindow(row, ownPid, excluded=[]) {
  // Actual local Shell window metadata only; no title/class ever returned.
  if (!Number.isSafeInteger(row.pid) || row.pid <= 0 || row.pid === ownPid) return true;
  const ids=[row.app,row.kind].filter(v=>typeof v==='string');
  return ids.some(v=>excluded.includes(v)||sensitive.test(v)) || (typeof row.title==='string'&&sensitive.test(row.title));
}
function clip(r, m) {
  if (!rect(r) || !rect(m)) return null;
  const x=Math.max(m[0],Math.floor(r[0])), y=Math.max(m[1],Math.floor(r[1]));
  const right=Math.min(m[0]+m[2],Math.ceil(r[0]+r[2])),bottom=Math.min(m[1]+m[3],Math.ceil(r[1]+r[3]));
  return right>x&&bottom>y?[x,y,right-x,bottom-y]:null;
}
export function protectedSnapshot(data,ownPid,excluded=[]) {
  if (!data || !rect(data.monitor) || !Array.isArray(data.windows) || !Array.isArray(data.chrome)) return null;
  const masks=[];let focusMasked=false, focus=0, focusRect=null;
  for(const row of data.windows) {
    if (!rect(row.rect) || !Number.isSafeInteger(row.id) || row.id<=0) return null;
    const hide=protectedWindow(row,ownPid,excluded);
    if(hide){
      const a=clip(row.rect,data.monitor);if(a)masks.push(a);
      if(!rect(row.actorRect))return null;
      const b=clip(row.actorRect,data.monitor);if(b)masks.push(b);
    }
    if(row.focus===true){if(focus!==0)return null;focus=row.id;focusMasked=hide;focusRect=clip(row.rect,data.monitor);}
  }
  for(const area of data.chrome){if(!rect(area))return null;const r=clip(area,data.monitor);if(r)masks.push(r);}
  masks.sort((a,b)=>a[0]-b[0]||a[1]-b[1]||a[2]-b[2]||a[3]-b[3]);
  const unique=masks.filter((v,i)=>i===0||String(v)!==String(masks[i-1]));
  return {monitor:data.monitor,masks:unique,focus,focus_masked:focusMasked,focus_rect:focusRect,shell_overview:data.shellOverview===true};
}

// The actual local proposal is plain text, not markup or an instruction to
// the Shell. The immutable authorization copy is separate and always shown.
export function validDesktopConsent(goal,recovery) {
  return typeof goal==='string'&&goal.trim().length>0&&Array.from(goal).length<=2000&&
    !/[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]/u.test(goal)&&typeof recovery==='boolean';
}
export function desktopConsentText(code,recovery) {
  if(!/^[0-9A-F]{6}$/.test(code)||typeof recovery!=='boolean')return null;
  const sections=[
    '核对叩问本机任务与验证码：'+code+'。允许本次系统所选的整个当前桌面：查看画面、启动或切换已注册应用、点击、拖拽、滚动和键鼠输入。',
    '受任务所需、已本地遮挡（已知敏感窗口及叩问自身）后的图像交给已配置的官方 DeepSeek 视觉模型；原图不长期保存，不使用 Files。请勿显示未遮挡的私人内容。',
    '此许可可持续用于明确的新任务，随时停止或在系统撤回。重大操作应另行确认；随后请本人选择系统屏幕及键鼠授权。'
  ];
  if(recovery)sections.push('先前操作结果仍未知，本次仅授权新的目标，不自动重放旧操作。');
  return sections.join('\n\n');
}

export class DesktopMaskScope {
  constructor(now,read,notify){this.now=now;this.read=read;this.notify=notify;this.request=null;this.epoch=0;this.epochStart=now();this.signature=null;}
  pending(){return this.request?.phase==='pending';}
  active(){return this.request?.phase==='active';}
  prepare(peer,code,pid,excluded=[],modal=false){
    if(this.pending()||this.active()||!safePeer(peer)||!/^[0-9A-F]{6}$/.test(code)||!Number.isSafeInteger(pid)||pid<=0||!Array.isArray(excluded)||excluded.length>32||excluded.some(s=>typeof s!=='string'||s.length>128)||typeof modal!=='boolean')return false;
    this.request={peer,code,pid,excluded:[...excluded],modal,phase:'pending',expires:this.now()+120_000_000};this.signature=null;this.bump();return true;
  }
  approve(request=this.request,modal=false){
    if(request!==this.request||!this.pending()||request.modal!==modal)return false;
    if(this.now()>=request.expires){this.retire();return false;}
    // User just approved in the Shell popup, which may transiently be modal.
    // The next actual state sample (after it closes) is independently validated.
    this.request.phase='active';this.bump();return true;
  }
  bump(){if(this.epoch>=Number.MAX_SAFE_INTEGER-1){this.retire();return;}this.epoch++;this.epochStart=this.now();}
  retire(){
    if(!this.pending()&&!this.active())return;
    this.request.phase='retired';this.signature=null;this.notify?.();
  }
  lost(peer){if(this.request?.peer===peer)this.retire();}
  stop(peer){if(this.request?.peer!==peer)return false;this.retire();return true;}
  state(peer){
    if(this.request?.peer!==peer)return {phase:'inactive'};
    if(this.pending()&&this.now()>=this.request.expires)this.retire();
    if(!this.active())return {phase:this.request.phase};
    const now=this.now();let s;
    try{s=protectedSnapshot(this.read(),this.request.pid,this.request.excluded);}catch{s=null;}
    if(!s){this.signature=null;this.bump();return {phase:'unavailable'};}
    // Also catch an observed geometry/mask change that missed a signal.
    const signature=JSON.stringify(s);if(signature!==this.signature){this.signature=signature;this.bump();}
    return {phase:'active',epoch:this.epoch,epoch_started_us:this.epochStart,sampled_us:this.now(),...s};
  }
}
