'use strict';
// Real pet.js and bridge.js with exact Host snapshots and an inert DOM/transport.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const web=path.join(__dirname,'../pet/web');
const source=name=>fs.readFileSync(path.join(web,name),'utf8');
const states=JSON.parse(fs.readFileSync(0,'utf8'));
const els=new Map(), listeners=new Map(), sent=[];
let doc;
function node(id, attrs='') {
  const at=Object.fromEntries([...attrs.matchAll(/([\w-]+)="([^"]*)"/g)].map(r=>[r[1],r[2]]));
  return {id, attrs:at, hidden:/\s+hidden(?:\s|>|$)/.test(attrs), textContent:'',
    value:at.value??'',type:at.type??'',min:at.min??'',max:at.max??'',dataset:{},checked:false,disabled:false,
    style:{items:{},getPropertyValue(k){return this.items[k]??''},setProperty(k,v){this.items[k]=v}},
    get valueAsNumber(){return Number(this.value)},contains(n){return n===doc.activeElement},
    addEventListener(){},querySelectorAll(){return []},querySelector(){return {textContent:''}},
    setAttribute(k,v){this.attrs[k]=String(v)},getAttribute(k){return this.attrs[k]},
    focus(){doc.activeElement=this},scrollIntoView(){}};
}
for(const n of source('index.html').matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g))
  els.set(n[3],node(n[3],n[2]));
const $=id=>{assert(els.has(id),id+' not in index.html');return els.get(id)};
doc={getElementById:$,body:node('body'),activeElement:null,hidden:false,hasFocus(){return true},addEventListener(){}};
const w={addEventListener(n,fn){listeners.set(n,fn)},dispatchEvent(e){listeners.get(e.type)?.(e);return !e.defaultPrevented}};
const ctx=vm.createContext({document:doc,window:w,CSS:{supports(){return true}},
  matchMedia:()=>({matches:false,addEventListener(){}}),sessionStorage:{getItem(){return 'A'.repeat(43)},setItem(){}},
  location:{hash:'',pathname:'/'},history:{replaceState(){}},MutationObserver:class {observe(){}},
  Event:class {constructor(type){this.type=type}},
  CustomEvent:class {constructor(type,opts){this.type=type;this.detail=opts.detail}preventDefault(){this.defaultPrevented=true}},
  performance:{now(){return 123}},AbortController,innerWidth:680,innerHeight:525,
  setTimeout(){},clearTimeout(){},
  fetch(url,request) {
    if(url==='/api/state')return Promise.resolve({ok:true,json:async()=>states.first});
    assert.equal(url,'/api/command');
    const payload=JSON.parse(request.body);
    return new Promise(resolve=>sent.push({payload,respond:status=>resolve({
      ok:status===200,status,json:async()=>({ok:status===200})
    })}));
  }
});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
async function main(){
  vm.runInContext(source('pet.js'),ctx,{filename:'pet.js'});
  vm.runInContext(source('bridge.js'),ctx,{filename:'bridge.js'});
  await tick();
  w.XukongPet.open();
  const paint=s=>assert.equal(w.XukongPet.render(s),true);
  assert.equal($('stop').getAttribute('aria-label'),'撤回文字回复');
  assert.equal($('stop').disabled,false);
  $('stop').onclick();
  assert.deepEqual(sent[0].payload,{kind:'stop',localReplyId:states.first.localReplyId});
  paint(states.draining);
  assert.equal($('phase-name').textContent,'文字回复已撤回，等待模型');
  assert.equal($('stop').disabled,true);
  paint(states.withdrawn);
  assert.equal($('phase-name').textContent,'文字回复已撤回');
  assert.equal($('detail').dataset.verifiedResult,'false');
  paint(states.second);
  assert.equal($('stop').disabled,false);
  sent[0].respond(409);  // old tab/late HTTP response must not show a notice against B
  await tick();
  assert.equal($('notice').textContent,'');
  assert.equal(sent.length,1);
  paint(states.completed);
  assert.equal($('phase-name').textContent,'文字回复');
  assert.equal($('detail').textContent,states.completed.detail);
  paint({...states.second,localReplyId:null});
  assert.equal($('stop').disabled,true);
  console.log('5 real Host snapshots; exact scoped Stop; 0 stale notices or new commands');
}
main().catch(e=>{console.error(e);process.exitCode=1});
