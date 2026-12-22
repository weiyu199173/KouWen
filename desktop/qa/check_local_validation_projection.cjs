'use strict';
// Exact pet.js over actual Host snapshots; no browser or device.
const vm=require('node:vm');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');


const web=process.argv[2] ?? path.join(__dirname,'../pet/web');
const source=fs.readFileSync(path.join(web,'pet.js'),'utf8');
const html=fs.readFileSync(path.join(web,'index.html'),'utf8');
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
  const keys=new Map();
  doc={getElementById:$,body:node('body'),activeElement:null,hidden:false,hasFocus(){return true},
    addEventListener(name,callback){keys.set(name,callback)}};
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
  $('message').focus();
  return {$,w,pending};
}
const states=JSON.parse(fs.readFileSync(0,'utf8'));
const f=fixture();
const label=()=>f.$('phase-name').textContent;
const detail=()=>f.$('detail').textContent;
const paint=s=>{assert.equal(f.w.XukongPet.render(s),true)};
for(const key of ['memory','missedReminder','afterCancel','unsupportedDivision','zeroDivision']){
  paint(states[key]);
  assert.equal(label(),'未执行',key+' is a refusal to change data, not a successful operation');
  assert.equal(f.$('small-label').textContent,'未执行');
  assert.match(f.$('summon').attrs['aria-label'],/未执行/);
  assert.equal(detail(),states[key].detail);
  assert.equal(f.$('detail').attrs.role,'status');
  assert.equal(f.$('detail').dataset.verifiedResult,'false');
  assert.equal(f.$('detail').dataset.assistantReply,'false');
  assert.equal(f.$('approval').hidden,true);
}
paint(states.chat);
assert.equal(label(),'文字回复');
assert.equal(detail(),states.memory.detail,'word-for-word same wording as actual typed rejection');
assert.equal(f.$('detail').dataset.assistantReply,'true');
paint(states.clarify);
assert.equal(label(),'需要补充');
paint(states.waiting);
assert.equal(label(),'思考中');
paint(states.reset);
assert.equal(label(),'已完成');
assert.match(detail(),/已清除/);
paint(states.stale);
assert.equal(label(),'未完成');
assert.match(detail(),/已丢弃/);
paint(states.noResult);
assert.equal(label(),'未完成');
paint(states.checked);
assert.equal(label(),'未完成');
assert.match(detail(),/没有重新执行/);
paint(states.created);
assert.equal(label(),'已完成');
assert.match(detail(),/已设置/);
paint(states.pending);
assert.equal(label(),'等你授权');
assert.equal(f.$('approval').hidden,false);
paint(states.notStarted);
assert.equal(label(),'已取消，未开始');

// Mutants malformed by design: a mismatching phase/task/current receipt
// must not be masked by this presentation flag.
const sourceMarker='local_validation_rejection';
paint({...states.pending,replySource:sourceMarker});
assert.equal(label(),'等你授权');
paint({...states.notStarted,replySource:sourceMarker});
assert.equal(label(),'已取消，未开始');
paint({...states.created,replySource:sourceMarker,receiptCurrent:true,
  receipt:{taskId:'fake-verified-control', status:'verified'}});
assert.equal(label(),'已完成');
assert.equal(f.$('detail').dataset.verifiedResult,'true');
paint({...states.chat,replySource:sourceMarker,detail:' \t '});
assert.equal(label(),'已完成');
assert.equal(f.pending.length,0,'projection must never create any command');
console.log('5 typed rejections, 10 ordinary controls, 4 malformed controls, 0 commands');
