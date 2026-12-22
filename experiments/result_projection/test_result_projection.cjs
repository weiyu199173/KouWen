'use strict';
// DOM stub adapted from this repository's desktop/pet/tests/test_review_text_feedback.cjs.
// Tests load unmodified pet/bridge/review scripts. fetch is a closed in-memory double.
const vm=require('node:vm'), fs=require('node:fs'), path=require('node:path');
const {execFileSync}=require('node:child_process');
const assert=require('node:assert/strict'), test=require('node:test');
const ROOT=path.resolve(__dirname,'../..'), web=path.join(ROOT,'desktop/pet/web');
const files=n=>fs.readFileSync(path.join(web,n),'utf8');
const html=files('index.html'), source=files('pet.js'), bridge=files('bridge.js'), taskReview=files('task-review.js');
const A='a'.repeat(24), D='b'.repeat(32);
const done=()=>new Promise(resolve=>setImmediate(resolve));
function fixture(initial) {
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

  const posted=[], reads=[], memory=new Map(), listeners=new Map();
  let clock=100, latestRead=null, heldRead=null, nextPoll=null;
  const waiting={phase:'awaiting_approval',taskId:A};
  latestRead=initial;
  const w={addEventListener(k,fn){listeners.set(k,fn)},dispatchEvent(e){
    listeners.get(e.type)?.(e); return !e.defaultPrevented;
  }};
  const ctx=vm.createContext({document:doc,window:w,CSS:{supports(){return true}},
    matchMedia:()=>({matches:false,addEventListener(){}}),sessionStorage:{
      getItem:key=>memory.get(key),setItem:(k,v)=>memory.set(k,v)},
    MutationObserver:class {observe(){}}, Event:class {constructor(type){this.type=type}},
    CustomEvent:class{constructor(type,opt){this.type=type;this.detail=opt.detail}
      preventDefault(){this.defaultPrevented=true}},
    AbortController, AbortSignal, location:{hash:'#'+'x'.repeat(43),pathname:'/'}, history:{replaceState(){}},
    performance:{now:()=>clock}, innerWidth:600,innerHeight:500,setTimeout:(fn,ms)=>{if(ms===300)nextPoll=fn;return 1},clearTimeout(){},
    fetch:(url,options)=>{
      if(url==='/api/state'){
        reads.push(options);
        if(heldRead)return heldRead.promise;
        return latestRead===null?Promise.reject(Error('no proof')):
          Promise.resolve({ok:true,json:async()=>latestRead});
      }
      assert.equal(url,'/api/command');
      return new Promise((resolve,reject)=>posted.push({data:JSON.parse(options.body),reject,
        resolve:(status,body)=>resolve({ok:status===200,status,json:async()=>body})}));
    }
  });
  vm.runInContext(taskReview,ctx);
  vm.runInContext(source,ctx);vm.runInContext(bridge,ctx);
  return {$,w,posted,reads,doc,keys,setClock:v=>{clock=v},proof:v=>{latestRead=v},
    holdProof:()=>{
      let ready;
      heldRead={promise:new Promise(resolve=>{ready=resolve})};
      return value=>{heldRead=null;ready({ok:true,json:async()=>value})};
    },
    render:patch=>w.XukongPet.render({...waiting,...patch}),
    input:text=>{$('message').value=text;$('message').listeners.input({isTrusted:true})},
    submit:(isTrusted=true)=>$('composer').onsubmit({isTrusted,preventDefault(){}}),
    feedback:()=>$('composer-status').textContent,
    advance:async newState=>{latestRead=newState;assert.equal(typeof nextPoll,'function');
      const run=nextPoll;nextPoll=null;await run();}};
}

let snapshots;
function live(){
  if(!snapshots)snapshots=JSON.parse(execFileSync('python3', ['-B','-m','experiments.result_projection.host_fixtures'],
    {cwd:ROOT, encoding:'utf8',timeout:12000}));
  return snapshots;
}
const current=(revision=1)=>({phase:'thinking',taskId:null,receiptCurrent:false,detail:'等待本机状态',
  dshTask:{taskId:D,revision,paused:false}});
const approval={phase:'awaiting_approval',taskId:A,detail:'核对当前待确认任务',receiptCurrent:false};
function confirmUntouched(f){
  assert.equal(f.$('phase-name').textContent,'等你授权');
  assert.equal(f.$('detail').textContent,approval.detail);
  assert.equal(f.$('approval').hidden,false);
  assert.equal(f.$('approve').disabled,false);
  assert.equal(f.$('detail').dataset.verifiedResult,'false');
}
test('actual synthetic Host/SQLite unknown reaches the original read-only bubble via bridge poll', async()=>{
  const s=live().unknown.own, f=fixture(s); await done();
  assert.equal(f.$('phase-name').textContent,'看屏任务进度（本机只读）');
  assert.equal(f.$('detail').textContent,s.detail);
  assert.match(s.detail,/结果未知/);
  assert.equal(f.$('detail').dataset.verifiedResult,'false');
  assert.equal(f.doc.body.dataset.phase,'idle');
  assert.equal(f.$('approval').hidden,true);
  assert.equal(f.posted.length,0);
});
test('same task round verification is not independent proof of an individual input', async()=>{
  const s=live().goal.own, f=fixture(s); await done();
  assert.match(f.$('detail').textContent,/不等于逐笔效果已证实/);
  assert.match(f.$('detail').textContent,/不代表应用完成/);
  assert.equal(f.$('phase-line').dataset.verified,'false');
  assert.equal(f.posted.length,0);
});
test('switch to a second project removes the former scoped result on the next poll', async()=>{
  const s=live().unknown, f=fixture(s.own);await done();
  const match=s.own.detail.match(/委托 ([a-f0-9]{8})/); assert.ok(match);
  await f.advance(s.other);
  assert.equal(f.$('detail').textContent,s.other.detail);
  assert.ok(!f.$('detail').textContent.includes(match[1]));
  assert.equal(f.posted.length,0);
});
test('late DSH stop acknowledgement cannot claim a stop or replace a newer approval', async()=>{
  const f=fixture(current());await done();
  const stop=f.$('stop');
  stop.listeners.pointerdown({isTrusted:true,button:0,isPrimary:true});
  stop.onclick();
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'dsh_stop',taskId:D,revision:1}]);
  await f.advance(approval);confirmUntouched(f);
  f.posted[0].resolve(200,{ok:true}); await done();
  confirmUntouched(f);assert.equal(f.posted.length,1);
  assert.doesNotMatch(f.$('notice').textContent,/已申请停止|已停止/);
});
test('unconfirmed response to a correction leaves its text, does not relabel or retry under a newer approval', async()=>{
  const f=fixture(current());await done();
  f.input('DSH 改口 只说明不操作');f.submit();
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'dsh_revise',taskId:D,revision:1,text:'只说明不操作'}]);
  await f.advance(approval);confirmUntouched(f);
  f.posted[0].reject(Error('synthetic acknowledgement loss'));await done();
  assert.match(f.feedback(),/未能确认是否送达/);
  assert.equal(f.$('message').value,'DSH 改口 只说明不操作');
  confirmUntouched(f);assert.equal(f.posted.length,1);
});
test('a gesture and typed correction bound to an older revision never operate on a new one', async()=>{
  const f=fixture(current(1));await done();
  f.input('DSH 改口 甲');f.$('stop').listeners.pointerdown({isTrusted:true,button:0,isPrimary:true});
  await f.advance(current(2));f.submit();f.$('stop').onclick();
  assert.equal(f.posted.length,0);assert.match(f.feedback(),/委托已变化/);
  assert.equal(f.$('message').value,'DSH 改口 甲');
});
