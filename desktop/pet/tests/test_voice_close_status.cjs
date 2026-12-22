// Run: node --test desktop/pet/tests/test_voice_close_status.cjs
// Actual page projection over a minimal DOM double, not a screen-reader or device test.
'use strict';
const vm=require('node:vm');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const test=require('node:test');

const source=fs.readFileSync(path.join(__dirname,'../web/pet.js'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
const EDITED='用户已经人工编辑、没有发送的中文';
const REQUESTED='已请求关闭麦克风。';
const CLOSED='麦克风已关闭。';
const OTHER='正在核对另一条通知。';

function fixture(pet=source) {
  const els=new Map(), dispatch=[], focused=[];
  let doc;
  function node(id, attrs='') {
    const at=Object.fromEntries([...attrs.matchAll(/([\w-]+)="([^"]*)"/g)].map(r=>[r[1],r[2]]));
    return {id, attrs:at, hidden:/\s+hidden(?:\s|>|$)/.test(attrs), textContent:'',
      value:at.value??'',type:at.type??'',min:at.min??'',max:at.max??'',dataset:{},checked:false, disabled:false,
      style:{items:{},getPropertyValue(k){return this.items[k]??''},setProperty(k,v){this.items[k]=v}},
      get valueAsNumber(){return Number(this.value)}, contains(node){return node===doc.activeElement},
      listeners:{}, addEventListener(k,handler){this.listeners[k]=handler},
      querySelectorAll(){return []},querySelector(){return {textContent:''}},
      setAttribute(k,v){this.attrs[k]=String(v)},getAttribute(k){return this.attrs[k]},
      focus(){doc.activeElement=this;focused.push(id)},scrollIntoView(){}};
  }
  for(const el of html.matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g)) els.set(el[3],node(el[3],el[2]));
  const $=id=>{assert(els.has(id),id+' not in pinned index.html');return els.get(id)};
  doc={getElementById:$,body:node('body'),activeElement:null,hidden:false,hasFocus(){return true},addEventListener(){}};
  const pending=[];
  const w={addEventListener(){},dispatchEvent(e){
    dispatch.push(e.type);
    if (e.type==='xukong-command') {pending.push(e); return false;}
    return true;
  }};
  const ctx=vm.createContext({document:doc,window:w,CSS:{supports(){return true}},
       matchMedia:()=>({matches:false,addEventListener(){}}),sessionStorage:{getItem(){return null},setItem(){}},
       MutationObserver:class {observe(){}},Event:class {constructor(type){this.type=type}},
       CustomEvent:class {constructor(type, options){this.type=type;this.detail=options.detail}},
       performance:{now(){return 123}},innerWidth:680,innerHeight:525});
  vm.runInContext(pet,ctx,{filename:'pinned-pet.js'});
  w.XukongPet.open();
  $('message').value=EDITED;
  $('message').focus();
  $('message').listeners.input?.({isTrusted:true});


  const voice=$('voice'), editor=$('message'), status=$('voice-status'), feedback=$('voice-feedback'), notice=$('notice');
  const exposed=()=>!$('panel').hidden&&!feedback.hidden&&!status.hidden&&status.attrs.role==='status';
  const draw=(stage,active,hint,revision,hasDraft=false)=>w.XukongPet.render({phase:'idle',
    voice:{available:true,stage,active,hint,captureRevision:revision},
    voiceDraft:hasDraft?{id:'fixture-chinese-draft',text:'这是待核对的中文听写'}:null});
  const draftVisible=()=>!$('voice-draft').hidden;
  return {voice,editor,status,feedback,notice,exposed,draw,doc,w,pending,dispatch,draftVisible};
}
function activateClose(f) {
  f.draw('wake',true,'已生成听写草稿，请核对。',1,true);
  assert.equal(f.voice.type,'button');
  assert.equal(f.voice.attrs.tabindex,undefined);
  assert.equal(f.voice.disabled,false);
  assert.equal(f.status.attrs.role,'status');
  assert.equal(f.notice.attrs['aria-live'],'polite');

  // A native button's activation is modeled here, not real keyboard/AT input.
  f.voice.focus();
  f.voice.onclick({isTrusted:true});
  assert.equal(f.pending.length,1);
  assert.equal(JSON.stringify(f.pending[0].detail),JSON.stringify({
    kind:'voice_capture',enabled:false,captureRevision:1
  }));
  f.editor.focus();
  f.pending[0].hostAck('accepted');
  assert.equal(f.notice.textContent,REQUESTED);
  assert.notEqual(f.status.textContent,CLOSED);
  f.draw('releasing',false,'已停用语音指令，正在等待麦克风关闭。',2);
  assert(f.exposed());
  assert(f.status.textContent.includes('等待麦克风关闭'));
  assert.notEqual(f.status.textContent,CLOSED);
  assert(f.voice.disabled);
}
function unchangedInteraction(f) {
  assert.equal(f.doc.activeElement,f.editor);
  assert.equal(f.editor.value,EDITED);
  assert.equal(f.pending.length,1);
  assert.deepEqual(f.dispatch,['xukong-pet-ready','xukong-command']);
}
test('initial off and unproven receipts do not announce closure',()=>{
  const f=fixture();
  f.draw('off',false,'麦克风未开启。需要听写时，请点「开启本机语音」。',0);
  assert(!f.exposed());
  assert.equal(f.notice.textContent,'');
  f.draw('off',false,CLOSED,0);
  assert(!f.exposed());
  f.draw('off',undefined,CLOSED,1);
  assert(!f.exposed());
  assert.equal(f.voice.type,'button');
  assert.equal(f.voice.disabled,false);
});
test('confirmed close remains exposed, stale own request retires',()=>{
  const f=fixture();
  activateClose(f);
  f.draw('off',false,CLOSED,3);
  assert(f.exposed(),'the confirmed host receipt must not stay hidden');
  assert.equal(f.status.textContent,CLOSED);
  assert.equal(f.notice.textContent,'');
  assert.equal(f.voice.disabled,false);
  assert.equal(f.voice.attrs['aria-label'],'开启本机语音');
  f.draw('off',false,CLOSED,3);
  unchangedInteraction(f);
});
test('release unknown preserves warning and prevents new capture',()=>{
  const f=fixture();
  activateClose(f);
  f.draw('release_unknown',true,
    '已拒绝后续语音指令，未确认麦克风硬件已释放。请检查系统麦克风状态。',3);
  assert(f.exposed());
  assert(f.status.textContent.includes('未确认麦克风硬件已释放'));
  assert.notEqual(f.status.textContent,CLOSED);
  assert.equal(f.notice.textContent,REQUESTED);
  assert(f.voice.disabled);
  assert.equal(f.voice.attrs['aria-label'],'麦克风关闭未确认');
  unchangedInteraction(f);
});
test('known release never takes over another notice',()=>{
  const f=fixture();
  activateClose(f);
  f.w.XukongPet.noteRequest(OTHER);
  f.draw('off',false,CLOSED,3);
  assert(f.exposed());
  assert.equal(f.status.textContent,CLOSED);
  assert.equal(f.notice.textContent,OTHER);
  unchangedInteraction(f);
});
test('natural expiry is visible, preserves both drafts and requires an explicit new request',()=>{
  const f=fixture();
  const expired='本次语音已到时限。若有草稿，可核对后手动发送。';
  f.draw('wake',true,'已生成听写草稿，请核对。',4,true);
  f.draw('expired',false,expired,5,true);
  assert(f.exposed());
  assert.equal(f.status.textContent,expired);
  assert.equal(f.voice.attrs['aria-label'],'开启本机语音');
  assert.equal(f.voice.disabled,false);
  assert.equal(f.doc.activeElement,f.editor);
  assert.equal(f.editor.value,EDITED);
  assert(f.draftVisible());
  assert.equal(f.pending.length,0,'expiry alone must not request the microphone');
  f.voice.onclick({isTrusted:true});
  assert.equal(f.pending.length,1);
  assert.equal(JSON.stringify(f.pending[0].detail),JSON.stringify({
    kind:'voice_capture',enabled:true,captureRevision:5,
  }));
});
test('an unproven expiry cannot announce closure or enable a capture request',()=>{
  const f=fixture();
  f.draw('expired',false,'本次语音已到时限。',0);
  assert(!f.exposed());
  assert(f.voice.disabled);
  f.draw('expired',true,'本次语音已到时限。',5);
  assert(!f.exposed());
  assert(f.voice.disabled);
  assert.equal(f.pending.length,0);
});
