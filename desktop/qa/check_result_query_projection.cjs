'use strict';
// Real pet.js projection over actual Host snapshots on stdin; no browser or devices.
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
const results=JSON.parse(fs.readFileSync(0,'utf8'));
const f=fixture();
assert.equal(results.executorCalls,2,'manual result query must not run the observed application');
f.w.XukongPet.render(results.earlier);
assert.equal(f.$('phase-name').textContent,'已完成');
assert.equal(f.$('detail').dataset.verifiedResult,'true');
assert.match(f.$('detail').textContent,/= 7/);
f.w.XukongPet.render(results.unknown);
assert.equal(f.$('detail').dataset.verifiedResult,'false');
f.w.XukongPet.render(results.queried);
assert.notEqual(f.$('phase-name').textContent,'已完成','unknown latest task was presented as completed');
assert.match(f.$('detail').textContent,/结果仍未确认.*原应用核对.*不要重复执行/);
assert.doesNotMatch(f.$('detail').textContent,/= 7/);
assert.equal(f.$('detail').dataset.verifiedResult,'false');
assert.equal(f.pending.length,0);
console.log(JSON.stringify({fallbackForLatestUnknown:true,commandsCreatedByProjection:0,executorCalls:results.executorCalls}));
