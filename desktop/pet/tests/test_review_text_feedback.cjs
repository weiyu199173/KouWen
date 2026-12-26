'use strict';
// Real pet and loopback bridge, with controlled timing and a minimal DOM.
const vm=require('node:vm'), fs=require('node:fs'), path=require('node:path');
const assert=require('node:assert/strict'), test=require('node:test');
const web=process.env.XUKONG_REVIEW_WEB || path.join(__dirname,'../web');
const html=fs.readFileSync(path.join(web,'index.html'),'utf8');
const source=fs.readFileSync(path.join(web,'pet.js'),'utf8');
const taskReview=fs.readFileSync(path.join(web,'task-review.js'),'utf8');
const bridge=fs.readFileSync(path.join(web,'bridge.js'),'utf8');
const result=process.env.XUKONG_REVIEW_FIXTURE?JSON.parse(process.env.XUKONG_REVIEW_FIXTURE):{
  taskId:'a'.repeat(24), status:409, receipt:{ok:false,blockedByReviewTaskId:'a'.repeat(24)}
};
const A=result.taskId, B='b'.repeat(24), typed='你能做什么';
const specific='先撤回当前待确认任务，再发送已保留的文字。';
const generic='本次文字未接收，已保留输入。';
const done=()=>new Promise(resolve=>setImmediate(resolve));
function fixture(pet=source,initial,withBriefing=false,sessionToken='x'.repeat(43)) {
  const els=new Map(), dispatch=[], focused=[];
  let doc;
  function node(id, attrs='') {
    const at=Object.fromEntries([...attrs.matchAll(/([\w-]+)="([^"]*)"/g)].map(r=>[r[1],r[2]]));
    return {id, attrs:at, hidden:/\s+hidden(?:\s|>|$)/.test(attrs), textContent:'',
      value:at.value??'',type:at.type??'',min:at.min??'',max:at.max??'',dataset:{},checked:false, disabled:false,
      style:{items:{},getPropertyValue(k){return this.items[k]??''},setProperty(k,v){this.items[k]=v}},
      get valueAsNumber(){return Number(this.value)}, contains(node){return node===doc.activeElement},
      listeners:{}, addEventListener(k,handler){this.listeners[k]=handler},
      querySelectorAll(){return []},querySelector(){return {textContent:''}},matches(){return false},children:[],
      append(...items){this.children.push(...items)},removeChild(item){this.children.splice(this.children.indexOf(item),1)},replaceChildren(...items){this.children=items},
      setAttribute(k,v){this.attrs[k]=String(v)},getAttribute(k){return this.attrs[k]},
      focus(){doc.activeElement=this;focused.push(id)},scrollIntoView(){}};
  }
  for(const el of html.matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g)) els.set(el[3],node(el[3],el[2]));
  const $=id=>{assert(els.has(id),id+' not in pinned index.html');return els.get(id)};
  const keys=new Map();
  doc={getElementById:$,body:node('body'),activeElement:null,hidden:false,hasFocus(){return true},
    addEventListener(name,callback){keys.set(name,callback)}};
  if(withBriefing)doc.querySelector=sel=>sel==='#pet-shortcuts'?$('pet-shortcuts'):null;

  const posted=[], reads=[], memory=new Map(), listeners=new Map();
  let clock=100, latestRead=null, heldRead=null, nextPoll=null;
  const waiting={phase:'awaiting_approval',taskId:A};
  latestRead=initial||waiting;
  const w={addEventListener(k,fn){listeners.set(k,fn)},dispatchEvent(e){
    listeners.get(e.type)?.(e); return !e.defaultPrevented;
  }};
  const ctx=vm.createContext({document:doc,window:w,CSS:{supports(){return true}},
    matchMedia:()=>({matches:false,addEventListener(){}}),sessionStorage:{
      getItem:key=>memory.get(key),setItem:(k,v)=>memory.set(k,v)},
    MutationObserver:class {observe(){}}, Event:class {constructor(type){this.type=type}},
    CustomEvent:class{constructor(type,opt){this.type=type;this.detail=opt.detail}
      preventDefault(){this.defaultPrevented=true}},
    AbortController, AbortSignal, location:{hash:'#'+sessionToken,pathname:'/'}, history:{replaceState(){}},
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
  if(withBriefing){vm.runInContext(fs.readFileSync(path.join(web,'task-briefing.js'),'utf8'),ctx);w.XukongTaskBriefing=ctx.XukongTaskBriefing;}
  vm.runInContext(pet,ctx);vm.runInContext(bridge,ctx);
  return {$,w,posted,reads,doc,keys,setClock:v=>{clock=v},proof:v=>{latestRead=v},
    holdProof:()=>{
      let ready;
      heldRead={promise:new Promise(resolve=>{ready=resolve})};
      return value=>{heldRead=null;ready({ok:true,json:async()=>value})};
    },
    pollOnce:async()=>{assert.equal(typeof nextPoll,"function");const next=nextPoll;nextPoll=null;await next();},
    render:patch=>w.XukongPet.render({...waiting,...patch}),
    input:text=>{$('message').value=text;$('message').listeners.input({isTrusted:true})},
    submit:(isTrusted=true)=>$('composer').onsubmit({isTrusted,preventDefault(){}}),
    feedback:()=>$('composer-status').textContent,
    reject:(index=0, body=result.receipt)=>posted[index].resolve(result.status,body)};
}


test('a saved or missing previous result and an observation summary are read-only views',async()=>{
  const f=fixture();await done();
  for(const [replySource,phase,detail,expected,result] of [
    ['local_result_query','done','还没有经过核对的操作结果。','上次结果查询（只读）',null],
    ['local_result_query','done','从系统计算器读回：17 + 14 = 31。','上次结果查询（只读）',
      {taskId:A,status:'verified'}],
    ['visual_progress','done','当时用户核实；继续前先重新观察。','看屏任务进度（本机只读）',null],
    ['local_result_query','error','仍未确认，未重新执行。','上次结果查询（只读）',null],
    ['calculator_queue','done','普通 1 项，紧急 3 项，均未授权。','计算队列（只读）',null],
    ['observation_summary','done','总数未知，识别候选 1。','观察简报（只读）',null],
  ]){
    f.render({phase,taskId:null,replySource,detail,receipt:result,receiptCurrent:false,
      taskReview:{schema:1,local:'none',operation:null,step:null,receipt:result?'verified':'none',hermes:'disabled'}});
    assert.equal(f.$('phase-name').textContent,expected);
    assert.equal(f.$('detail').textContent,detail);
    assert.equal(f.$('detail').dataset.verifiedResult,'false');
    assert.equal(f.$('detail').dataset.assistantReply,'false');
    assert.equal(f.doc.body.dataset.phase,'idle');
    assert.equal(f.$('approval').hidden,true);
    assert.equal(f.$('approve').disabled,true);
    if(result)assert.match(f.$('task-review-local').textContent,/最近一笔本机操作已核实/);
  }
  assert.equal(f.posted.length,0);
});

test('query presentation cannot replace a current receipt or approval',async()=>{
  const f=fixture();await done();
  f.render({phase:'done',taskId:null,replySource:'local_result_query',detail:'测试错误标记',
    receipt:{taskId:A,status:'verified'},receiptCurrent:true});
  assert.equal(f.$('phase-name').textContent,'已完成');
  assert.equal(f.$('detail').dataset.verifiedResult,'true');
  assert.equal(f.doc.body.dataset.phase,'done');
  f.render({phase:'awaiting_approval',taskId:B,replySource:'observation_summary',
    receiptCurrent:false,detail:'当前任务'});
  assert.equal(f.$('phase-name').textContent,'等你授权');
  assert.equal(f.$('approval').hidden,false);
  assert.equal(f.$('approve').disabled,false);
  f.render({phase:'error',taskId:null,replySource:'observation_summary',
    receiptCurrent:false,detail:'本机账本读取失败'});
  assert.equal(f.$('phase-name').textContent,'未完成');
  assert.equal(f.posted.length,0);
});

test('actual valid pending request explains how to withdraw, retains text, does not withdraw',async()=>{
  const f=fixture();await done();
  f.input(typed);f.submit();assert.deepEqual(f.posted.map(x=>x.data),[{kind:'text',text:typed}]);
  f.reject();await done();
  assert.equal(f.feedback(),specific);assert.equal(f.$('message').value,typed);
  assert.equal(f.posted.length,1);assert.equal(f.reads.length,2);
  assert.equal(f.$('phase-name').textContent,'等你授权');
  f.render({phase:'paused',taskId:null});assert.equal(f.feedback(),generic);
});

test('confirmed voice take and human edit follow the same safe refusal, no auto action',async()=>{
  const f=fixture();await done();
  f.render({voiceDraft:{id:'d'.repeat(24),text:'另一条虚构听写'}});
  f.$('use-voice-draft').onclick({isTrusted:true});
  f.posted[0].resolve(200,{ok:true});await done();
  assert.equal(f.$('message').value,'另一条虚构听写');
  f.input(typed);f.submit();f.reject(1);await done();
  assert.equal(f.feedback(),specific);assert.equal(f.$('message').value,typed);
  assert.deepEqual(f.posted.map(x=>x.data.kind),['take_voice_draft','text']);
});

for(const [label,move] of [
  ['already withdrew A',f=>f.render({phase:'paused',taskId:null})],
  ['replaced with B',f=>f.render({taskId:B})],
  ['same task entered executing',f=>f.render({phase:'acting'})],
  ['stale roundtrip',f=>{f.render({phase:'thinking',taskId:null});f.render({})}],
  ['polled state unavailable',f=>f.render({phase:'error',taskId:null})],
  ['received newer edit',f=>f.input('更新的用户文字')],
  ['lost focus',f=>{f.doc.hasFocus=()=>false}],
  ['hidden view',f=>{f.doc.hidden=true}],
  ['closed and reopened same task',f=>{f.w.XukongPet.close();f.w.XukongPet.open()}],
]) {
  test('late rejection must not explain stale review: '+label,async()=>{
    const f=fixture();await done();
    f.input(typed);f.submit();move(f);f.reject();await done();
    assert.equal(f.feedback(),generic);assert.equal(f.posted.length,1);
    assert.equal(f.$('message').value,label==='received newer edit'?'更新的用户文字':typed);
  });
}

test('host never gave task-bound reason, mismatched ID, and untrusted submission are generic',async()=>{
  for(const [isTrusted,reply] of [[true,{ok:false}],[true,{ok:false,blockedByReviewTaskId:B}],
    [true,{ok:false,blockedByReviewTaskId:'not-an-id'}],[false,result.receipt]]){
    const f=fixture();await done();f.input(typed);f.submit(isTrusted);f.reject(0,reply);await done();
    assert.equal(f.feedback(),generic);assert.equal(f.posted.length,1);
  }
});

test('timeout and disconnection never report a verified pending block',async()=>{
  const f=fixture();await done();f.input(typed);f.submit();f.setClock(4000);f.reject();await done();
  assert.match(f.feedback(),/确认超时/);assert.equal(f.posted.length,1);
  const broken=fixture();await done();broken.input(typed);broken.submit();
  broken.posted[0].reject(Error('offline'));await done();
  assert.match(broken.feedback(),/未能确认是否送达/);assert.equal(broken.posted.length,1);
});

test('manual Stop or approve pending invalidates a late A refusal',async()=>{
  for (const which of ['stop','approve']) {
    const f=fixture();await done();f.input(typed);f.submit();f.$(which).onclick({isTrusted:true,detail:0});
    f.reject();await done();
    assert.equal(f.feedback(),generic);
    assert.deepEqual(f.posted.map(x=>x.data.kind),['text',which]);
  }
});

test('server already withdrew A or moved to B before the panel polls, or proof read failed',async()=>{
  for(const state of [{phase:'paused',taskId:null},{phase:'awaiting_approval',taskId:B},
    {phase:'awaiting_approval',taskId:A,externalApproval:{}},null]){
    const f=fixture();await done();f.input(typed);f.submit();
    f.proof(state);f.reject();await done();
    assert.equal(f.$('phase-name').textContent,'等你授权','panel still displays old A');
    assert.equal(f.feedback(),generic);
    assert.equal(f.$('message').value,typed);assert.equal(f.posted.length,1);assert.equal(f.reads.length,2);
  }
});

test('an in-flight proof does not overwrite a later edit, and a late proof remains known rejection',async()=>{
  for (const laterEdit of [true,false]) {
    const f=fixture();await done();f.input(typed);f.submit();
    const resolve=f.holdProof();f.reject();await done();
    assert.equal(f.reads.length,2);
    if(laterEdit)f.input('GET 等待时的更新文字');else f.setClock(4000);
    resolve({phase:'awaiting_approval',taskId:A});await done();
    assert.equal(f.feedback(),generic);
    assert.equal(f.$('message').value,laterEdit?'GET 等待时的更新文字':typed);
    assert.equal(f.posted.length,1);assert.equal(f.reads.length,2);
  }
});

test('pending task Stop blocks only old approval, even across a missing state',async()=>{
  const f=fixture();await done();
  f.$('stop').onclick();
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'stop',taskId:A}]);
  assert.equal(f.$('approve').disabled,true);
  assert.equal(f.$('stop').disabled,false);
  assert.equal(f.$('deny').disabled,false);
  assert.equal(f.$('phase-name').textContent,'等你授权'); // Not a stop receipt.
  f.$('approve').onclick({isTrusted:true,detail:0}); // The local handler also rejects an old activation.
  assert.equal(f.posted.length,1);
  f.posted[0].reject(Error('offline'));await done();
  assert.match(f.$('notice').textContent,/未(?:能|被)确认/); // No successful Stop acknowledgement.
  f.render({phase:'error',taskId:null});
  f.render({});
  assert.equal(f.$('approve').disabled,true);
  f.$('stop').onclick();
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'stop',taskId:A},{kind:'stop',taskId:A}]);
  f.render({taskId:B});
  assert.equal(f.$('approve').disabled,false);
  assert.equal(f.posted.length,2);
});

const reviewEvent=(extra={})=>({isTrusted:true,detail:0,preventDefault(){this.prevented=true},...extra});
function pressReview(f,kind,mode,key=' '){
  if(mode==='pointer'){
    f.$(kind).listeners.pointerdown?.(reviewEvent({pointerId:7,button:0,isPrimary:true}));
  }else{
    f.$(kind).focus();
    return f.$(kind).listeners.keydown?.(reviewEvent({key,repeat:false}));
  }
}
const clickReview=(f,kind,mode)=>f.$(kind).onclick(
  reviewEvent(mode==='pointer'?{detail:1,pointerId:7}:{}));
const releaseReviewKey=(f,key=' ')=>f.keys.get('keyup')?.(reviewEvent({key}));

// A and B are inert render-only IDs, and every command stays in the fake
// transport above. No real Host, desktop operation or writable target exists.
for (const kind of ['approve','deny']) for (const mode of ['pointer','keyboard']) {
  test('review release belongs to the displayed fixture at press: '+kind+' '+mode,async()=>{
    const f=fixture();await done();
    f.render({detail:'第一条固定测试记录'});
    pressReview(f,kind,mode);
    f.render({taskId:B,detail:'第二条固定测试记录'});
    if(mode==='keyboard')releaseReviewKey(f);
    clickReview(f,kind,mode);
    assert.deepEqual(f.posted,[],'old input must not make a decision about the new review');
    assert.equal(f.$('stop').disabled,false);
    pressReview(f,kind,mode);
    if(mode==='keyboard')releaseReviewKey(f);
    clickReview(f,kind,mode);
    assert.deepEqual(f.posted.map(x=>x.data),[{kind,taskId:B}]);
  });
}

test('same fixture reappearing after a hidden panel still requires a fresh press',async()=>{
  const f=fixture();await done();
  pressReview(f,'approve','keyboard');
  f.w.XukongPet.close();f.w.XukongPet.open();
  releaseReviewKey(f);clickReview(f,'approve','keyboard');
  assert.deepEqual(f.posted,[]);
  pressReview(f,'approve','keyboard');releaseReviewKey(f);clickReview(f,'approve','keyboard');
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'approve',taskId:A}]);
});

test('missing pointer press and untrusted activation do not substitute for explicit review',async()=>{
  const f=fixture();await done();
  clickReview(f,'approve','pointer');
  f.$('approve').onclick(reviewEvent({isTrusted:false}));
  assert.deepEqual(f.posted,[]);
  clickReview(f,'approve','assistive'); // standalone trusted button activation
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'approve',taskId:A}]);
});

test('ordinary Enter works and holding it cannot choose again for a newer review',async()=>{
  const f=fixture();await done();
  pressReview(f,'approve','keyboard','Enter');clickReview(f,'approve','keyboard');
  f.render({taskId:B});
  const repeated=reviewEvent({key:'Enter',repeat:true});
  f.$('approve').listeners.keydown?.(repeated);
  assert.equal(repeated.prevented,true);
  // A second pressed-state click still cannot use the replacement.
  clickReview(f,'approve','keyboard');
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'approve',taskId:A}]);
  releaseReviewKey(f,'Enter');
  pressReview(f,'approve','keyboard','Enter');clickReview(f,'approve','keyboard');
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'approve',taskId:A},{kind:'approve',taskId:B}]);
});

test('Escape is an intentional current task Stop, never a review activation',async()=>{
  const f=fixture();await done();
  pressReview(f,'approve','keyboard');
  f.render({taskId:B});
  f.keys.get('keydown')(reviewEvent({key:'Escape'}));
  releaseReviewKey(f);
  clickReview(f,'approve','keyboard');
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'stop',taskId:B}]);
  assert.equal(f.$('approve').disabled,true);
  assert.equal(f.$('stop').disabled,false);
});


test('visible review detail is checked even if a fixture retains its identity',async()=>{
  const f=fixture();await done();
  f.render({detail:'原核对文字'});
  pressReview(f,'approve','pointer');
  f.render({detail:'新核对文字'});
  f.$('approve').onclick(reviewEvent({detail:0,pointerType:'touch',pointerId:7}));
  assert.deepEqual(f.posted,[]);
});

test('late Space after loss of focus is not treated as new assistive activation',async()=>{
  const f=fixture();await done();
  pressReview(f,'deny','keyboard');
  f.w.dispatchEvent({type:'blur'});
  releaseReviewKey(f);
  clickReview(f,'deny','keyboard');
  assert.deepEqual(f.posted,[]);
  clickReview(f,'deny','assistive');
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'deny',taskId:A}]);
});

test('a cancelled pointer or replacement pointer ID does not decide the current review',async()=>{
  for(const cancelled of [true,false]){
    const f=fixture();await done();
    pressReview(f,'deny','pointer');
    if(cancelled)f.$('deny').listeners.pointercancel?.(reviewEvent({pointerId:7}));
    f.$('deny').onclick(reviewEvent({detail:1,pointerId:cancelled?7:8}));
    assert.deepEqual(f.posted,[]);
    pressReview(f,'deny','pointer');clickReview(f,'deny','pointer');
    assert.deepEqual(f.posted.map(x=>x.data),[{kind:'deny',taskId:A}]);
  }
});


test('local task review is presentation only and cannot clear an approval or typed text',async()=>{
  const f=fixture();await done();
  f.input('不应被任务核对覆盖');
  const review={schema:1,local:'awaiting_approval',operation:'editor_draft',
                receipt:'none',step:null,hermes:'disabled'};
  f.render({taskReview:review});
  const panel=f.$('task-review');panel.open=true;
  assert.equal(panel.hidden,false);
  assert.match(f.$('task-review-local').textContent,/尚未启动/);
  assert.equal(f.$('approve').hidden,false);
  assert.equal(f.$('message').value,'不应被任务核对覆盖');
  assert.deepEqual(f.posted,[]);
  f.render({phase:'stopping',taskReview:{...review,local:'stopping',hermes:'withdrawn'}});
  assert.match(f.$('task-review-local').textContent,/仍在等待停止回执/);
  assert.match(f.$('task-review-hermes').textContent,/此桌宠会话.*不能确认.*已停止/);
  assert.deepEqual(f.posted,[]);
  f.render({phase:'error',taskId:null,taskReview:{
    ...review,local:'none',operation:null,receipt:'unknown',hermes:'not_waiting'}});
  assert.match(f.$('task-review-local').textContent,/结果未知/);
  f.render({phase:'error',taskId:null});
  assert.equal(panel.hidden,true);
  assert.equal(panel.open,false);
  assert.equal(f.$('task-review-local').textContent,'');
});


test('a persistence failure did not start the task; read-only task review does not claim cancellation',async()=>{
  const f=fixture();await done();
  f.render({phase:'error',taskId:null,detail:'无法记录操作状态，未启动系统操作。',
            receiptCurrent:true,receipt:{taskId:A,status:'not-started'},
            taskReview:{schema:1,local:'none',operation:null,step:null,
                        receipt:'not-started',hermes:'not_waiting'}});
  assert.match(f.$('task-review-local').textContent,/最近一笔未启动本机操作。/);
  assert.doesNotMatch(f.$('task-review-local').textContent,/取消/);
  assert.match(f.$('task-review-hermes').textContent,/此桌宠会话/);
  assert.deepEqual(f.posted,[]);
});


test('Hermes opt-in does not attest real readiness; only current text is response evidence', async()=>{
  const f=fixture(); await done();
  const wire=f.$('hermes-wire-evidence'), notice=f.$('hermes-notice');
  const replies=JSON.parse(process.env.XUKONG_HERMES_WIRE_STATES||'null')||{
    idle:{phase:'idle',taskId:null,hermesEnabled:true,receiptCurrent:false},
    text:{phase:'done',taskId:null,hermesEnabled:true,receiptCurrent:false,
          replySource:'hermes_text_reply',detail:'Hermes · 合成答复'},
    help:{phase:'done',taskId:null,hermesEnabled:true,receiptCurrent:false,replySource:null}
  };
  const textOnly=()=>assert.match(wire.textContent,/本条已收到网关文字答复.*实际模型.*未核实/);
  const unverified=()=>assert.match(wire.textContent,/尚无可核对的网关答复.*实际模型未核实/);
  const readsBefore=f.reads.length;
  f.render(replies.idle);
  assert.equal(notice.hidden,false); unverified();
  f.render({...replies.text,phase:'thinking'}); unverified();
  f.render({...replies.text,detail:''}); unverified();
  f.render({...replies.text,receiptCurrent:true}); unverified();
  f.render(replies.text); textOnly();
  for(const stale of [replies.help,{...replies.text,replySource:'hermes_reply_withdrawn'},
                      {...replies.text,replySource:'mock_external'},
                      {...replies.text,phase:'error'}]){
    f.render(stale); unverified();
  }
  f.render({phase:'error',taskId:null,detail:'断线'});
  assert.equal(notice.hidden,true); assert.equal(wire.textContent,'');
  assert.equal(f.reads.length,readsBefore);
  assert.equal(f.posted.length,0);
});

test('Hermes text is not a verified operation; an old receipt stays historical',async()=>{
  const f=fixture(); await done();
  f.render({phase:'done',taskId:null,hermesEnabled:true,replySource:'hermes_text_reply',
    detail:'Hermes · 模型声称操作完成 666',receiptCurrent:false,
    receipt:{taskId:A,status:'verified'},taskReview:{schema:1,local:'none',
      operation:null,step:null,receipt:'verified',hermes:'not_waiting'}});
  assert.equal(f.$('phase-name').textContent,'Hermes 文本答复（非操作回执）');
  assert.equal(f.$('small-label').textContent,'Hermes 答复');
  assert.equal(f.$('detail').dataset.verifiedResult,'false');
  assert.equal(f.$('detail').dataset.assistantReply,'true');
  assert.match(f.$('task-review-local').textContent,/最近一笔本机操作已核实/);
  assert.equal(f.$('approval').hidden,true);
  assert.equal(f.$('approve').disabled,true);
  assert.equal(f.posted.length,0);
});


test('Hermes transport evidence does not relabel a local receipt or claim remote cancellation', async()=>{
  const f=fixture();await done();
  const review={schema:1,local:'none',operation:null,step:null,receipt:'verified'};
  for(const [hermes,label] of [
    ['waiting',/等待.*首个响应/],
    ['receiving',/已收到.*响应头.*尚无可展示答复/],
    ['withdrawn',/不能确认.*已停止/],
    ['withdrawn_ended',/本机已结束等待.*不能确认.*已停止/],
    ['not_delivered',/文字未发送/],
    ['delivery_unknown',/处理结果未知.*不会自动重试/],
    ['text_only',/文字答复.*不是.*回执/],
  ]){
    f.render({phase:'done',taskId:null,taskReview:{...review,hermes}});
    assert.equal(f.$('task-review').hidden,false);
    assert.match(f.$('task-review-local').textContent,/最近一笔本机操作已核实/);
    assert.match(f.$('task-review-hermes').textContent,label);
  }
  assert.equal(f.posted.length,0);
});

test('late Hermes completion after withdrawal stays withdrawn; the remote outcome is not asserted',async()=>{
  const f=fixture(); await done();
  f.render({phase:'done',taskId:null,hermesEnabled:true,replySource:'hermes_reply_withdrawn',
    receiptCurrent:false,detail:'本页未展示回复。请在 Hermes 核对服务端任务。'});
  assert.equal(f.$('phase-name').textContent,'已撤回本地显示');
  assert.equal(f.$('small-label').textContent,'已撤回');
  assert.equal(f.$('detail').textContent,'本页未展示回复。请在 Hermes 核对服务端任务。');
  assert.equal(f.$('detail').dataset.verifiedResult,'false');
  assert.equal(f.$('detail').dataset.assistantReply,'false');
  assert.equal(f.posted.length,0);
});

test('Hermes labels do not replace current native receipts or model substitutes',async()=>{
  const f=fixture(); await done();
  f.render({phase:'done',taskId:null,hermesEnabled:true,replySource:'hermes_text_reply',
    detail:'异常投影',receiptCurrent:true,receipt:{taskId:A,status:'verified'}});
  assert.doesNotMatch(f.$('phase-name').textContent,/Hermes/);
  assert.equal(f.$('detail').dataset.assistantReply,'false');
  f.render({phase:'done',taskId:null,hermesEnabled:false,replySource:'hermes_text_reply',
    detail:'异常投影',receiptCurrent:false});
  assert.doesNotMatch(f.$('phase-name').textContent,/Hermes/);
  f.render({phase:'done',taskId:null,hermesEnabled:true,replySource:'mock_external',
    detail:'这是替身',externalAvailable:true,receiptCurrent:false});
  assert.equal(f.$('phase-name').textContent,'已收到模拟答复');
  assert.equal(f.$('reply-source').hidden,false);
  assert.equal(f.posted.length,0);
});

const withdrawn={phase:'stopping',taskId:null,hermesEnabled:true,localReplyDraining:true,
  withdrawnHistoryId:A,taskReview:{schema:1,local:'none',operation:null,receipt:'none',
                                   step:null,hermes:'withdrawn'}};
test('withdrawn Hermes can show only an explicit local history read, without reposting the old text',async()=>{
  const f=fixture(source,withdrawn);await done();
  f.$('task-review').open=true;f.$('panel').hidden=false;
  const read=f.$('withdrawn-history-read'),out=f.$('withdrawn-history-text');
  assert.equal(read.hidden,false);
  assert.equal(f.$('stop').attrs['aria-label'],'本页已撤回，等待网关回复');
  assert.equal(f.$('phase-name').textContent,'本页已撤回，服务端状态未知');
  read.onclick({isTrusted:false});assert.equal(f.posted.length,0);
  read.onclick({isTrusted:true});
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'read_withdrawn_history',replyId:A}]);
  f.posted[0].resolve(200,{ok:true,history:'助手：只存在本机'});await done();
  assert.equal(out.textContent,'助手：只存在本机');
  assert.equal(f.$('message').value,'');
  f.$('task-review').open=false;f.$('task-review').listeners.toggle();
  assert.equal(out.textContent,'');assert.equal(out.hidden,true);
});
test('late history data is not painted after the withdrawn request stops owning the view',async()=>{
  const f=fixture(source,withdrawn);await done();
  f.$('task-review').open=true;f.$('panel').hidden=false;
  f.$('withdrawn-history-read').onclick({isTrusted:true});
  f.proof({phase:'done',taskId:null});
  f.posted[0].resolve(200,{ok:true,history:'旧档案，不应显示'});await done();
  assert.equal(f.$('withdrawn-history-text').textContent,'本次未能核对本机对话。');
  assert.equal(f.posted.length,1);
});

test('DSH suggestions use the existing text bubble without creating an action receipt',async()=>{
  const f=fixture(); await done();
  const detail='DSH 文字建议 · 模型自称已完成';
  f.render({phase:'done',taskId:null,replySource:'dsh_text_reply',detail,
    receiptCurrent:false,receipt:{taskId:A,status:'verified'}});
  assert.equal(f.$('phase-name').textContent,'文字回复');
  assert.equal(f.$('detail').textContent,detail);
  assert.equal(f.$('detail').dataset.assistantReply,'true');
  assert.equal(f.$('detail').dataset.verifiedResult,'false');
  assert.equal(f.$('approval').hidden,true);
  assert.equal(f.posted.length,0);
});

const D1='a'.repeat(32), D2='b'.repeat(32);
const dsh=(task=D1,revision=1)=>({phase:'thinking',taskId:null,dshTask:{taskId:task,revision,paused:false}});

test('explicit DSH correction goes to the selected revision; never starts a new text task',async()=>{
  const f=fixture();await done();f.render(dsh());
  f.input('DSH 改口 修改后的虚构目标');f.submit();
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'dsh_revise',taskId:D1,revision:1,text:'修改后的虚构目标'}]);
  f.posted[0].resolve(200,{ok:true});await done();assert.equal(f.$('message').value,'');
});

test('stale correction composer is not silently redirected to a newer DSH task',async()=>{
  const f=fixture();await done();f.render(dsh());f.input('DSH 改口 修改目标');
  f.render(dsh(D1,2));f.submit();assert.equal(f.posted.length,0);assert.match(f.feedback(),/委托已变化/);
  assert.equal(f.$('message').value,'DSH 改口 修改目标');
  f.input('');f.input('DSH 改口 再次核对');f.submit();
  assert.deepEqual(f.posted[0].data,{kind:'dsh_revise',taskId:D1,revision:2,text:'再次核对'});
});

test('voice draft attached to a DSH revision requires manual send and keeps its trusted draft id',async()=>{
  const f=fixture();await done();const id='e'.repeat(24), text='修改为另外一个虚构目标';
  f.render({...dsh(),dshTask:{taskId:D1,revision:1,paused:true},voiceDraft:{id,text,dshTask:{taskId:D1,revision:1}}});
  f.$('use-voice-draft').onclick({isTrusted:true});f.posted[0].resolve(200,{ok:true});await done();
  assert.equal(f.posted.length,1);assert.equal(f.$('message').value,text);
  f.submit();assert.deepEqual(f.posted[1].data,{kind:'dsh_revise',taskId:D1,revision:1,text,voiceDraftId:id});
});

test('a newer DSH revision retires a filled listening draft and an old stop gesture',async()=>{
  const f=fixture();await done();const id='e'.repeat(24), text='旧听写';
  f.render({...dsh(),voiceDraft:{id,text,dshTask:{taskId:D1,revision:1}}});
  f.$('use-voice-draft').onclick({isTrusted:true});f.posted[0].resolve(200,{ok:true});await done();
  f.$('stop').listeners.pointerdown({isTrusted:true,button:0,isPrimary:true});
  f.render(dsh(D2,1));f.submit();f.$('stop').onclick();
  assert.equal(f.posted.length,1);assert.equal(f.$('message').value,text);
  f.$('stop').onclick();assert.deepEqual(f.posted[1].data,{kind:'dsh_stop',taskId:D2,revision:1});
});

test('editing a bound voice correction preserves task scope without pretending it is unedited speech',async()=>{
  const f=fixture();await done();const id='e'.repeat(24), text='先前的改口';
  f.render({...dsh(),voiceDraft:{id,text,dshTask:{taskId:D1,revision:1}}});
  f.$('use-voice-draft').onclick({isTrusted:true});f.posted[0].resolve(200,{ok:true});await done();
  f.input('修订过的目标');f.submit();
  assert.deepEqual(f.posted[1].data,{kind:'dsh_revise',taskId:D1,revision:1,text:'修订过的目标'});
});

test('new DSH voice provenance is sent only for explicitly trusted, unedited draft',async()=>{
  for(const trusted of [false,true]){
    const f=fixture();await done();const id='e'.repeat(24), text='DSH 虚构任务';
    f.render({phase:'idle',taskId:null,voiceDraft:{id,text,dshVoiceSource:trusted}});
    f.$('use-voice-draft').onclick({isTrusted:true});f.posted[0].resolve(200,{ok:true});await done();f.submit();
    assert.deepEqual(f.posted[1].data,{kind:'text',text,...(trusted?{voiceDraftId:id}:{})});
  }
});

test('IME is never submitted before confirmation, with a visible reason',async()=>{
  const f=fixture();await done(); f.input('虚构');
  f.$('message').listeners.compositionstart({isTrusted:true});
  f.submit();assert.equal(f.posted.length,0);assert.match(f.feedback(),/先确认输入法/);
});

test('accepted DSH text hints only at the same current, ready task and revision',async()=>{
  const id='1'.repeat(32), base={phase:'done',taskId:null};
  const current=(taskId,revision,status='ready')=>({...base,
    dshTask:{taskId,revision,paused:false},dshPreview:{taskId,revision,status}});
  const f=fixture(undefined,base);await done();
  f.input('DSH 虚构测试板');f.submit();f.posted[0].resolve(200,{ok:true,dshDisplay:{taskId:id,revision:1}});await done();
  assert.doesNotMatch(f.feedback(),/请打开详情，核对看屏委托/);
  f.render(current(id,2));assert.doesNotMatch(f.feedback(),/请打开详情，核对看屏委托/);
  f.render(current(id,1));assert.match(f.feedback(),/请打开详情，核对看屏委托/);
  f.render(current(id,1,'cancelled'));assert.doesNotMatch(f.feedback(),/请打开详情，核对看屏委托/);
  assert.equal(f.posted.length,1);
});

test('offline Host acknowledgement states nothing was sent to a model',async()=>{
  const f=fixture(undefined,{phase:'idle',taskId:null});await done();
  f.input('DSH 虚构测试板');f.submit();f.posted[0].resolve(200,{ok:true,dshDisplay:'not_connected'});await done();
  assert.match(f.feedback(),/没有发送给模型/);assert.equal(f.$('message').value,'');assert.equal(f.posted.length,1);
});


test('paired real mode has only the two approved shortcuts, not a second workbench command',async()=>{
  const state={phase:'idle',taskId:null,dshTextOnly:true,dshTextReceiver:'deepseek',receiptCurrent:false};
  for(const officialWorkbench of [{available:true},{available:false},{available:true,extra:true},{available:'yes'},null]){
    const f=fixture(source,{...state,officialWorkbench},true);await done();
    assert.equal(f.$('pet-tasks').hidden,true);assert.equal(f.$('panel').hidden,true);
    f.$('summon').onclick({isTrusted:true});
    assert.equal(f.$('pet-keyboard').hidden,false);assert.equal(f.$('voice').hidden,false);
    assert.equal(f.$('pet-tasks').hidden,true);
    f.$('pet-tasks').onclick({isTrusted:false});f.$('pet-tasks').onclick({isTrusted:true});
    f.$('pet-tasks').onclick({isTrusted:true});await done();
    assert.equal(f.posted.length,0);assert.equal(f.$('panel').hidden,true);
    assert.doesNotMatch(f.$('notice').textContent,/工作台/);
  }
  // The non-paired local task view is still available, without a new command.
  const g=fixture(source,{phase:'idle',taskId:null},true);await done();
  g.$('summon').onclick({isTrusted:true});assert.equal(g.$('pet-tasks').hidden,false);
  g.$('pet-tasks').onclick({isTrusted:true});assert.equal(g.$('panel').hidden,false);
  assert.equal(g.$('panel').dataset.petView,'tasks');assert.equal(g.posted.length,0);
});

const dueState=row=>({phase:'idle',taskId:null,dshTextOnly:true,dshTextReceiver:'deepseek',
  receiptCurrent:false,officialTextPreview:{available:true},reminder:row,reminderSnoozeAvailable:true});
const reminderA={id:1,at:1700000000,text:'虚构到点提醒一'},reminderB={id:2,at:1700000001,text:'虚构到点提醒二'};
const reminderCommand=(kind,row)=>({kind,reminderId:row.id,displayedAt:row.at});

test('paired reminder dismissal awaits exact Host acknowledgement once, not optimistic hide or repeat',async()=>{
  const f=fixture(source,dueState(reminderA),true);await done();
  const $=f.$,dismiss=()=>$('dismiss').onclick({isTrusted:true}),snooze=()=>$('snooze-reminder').onclick({isTrusted:true});
  assert.equal($('panel').hidden,true);assert.equal($('reminder').hidden,false);
  $('dismiss').onclick({isTrusted:false});assert.equal(f.posted.length,0);
  dismiss();dismiss();snooze();
  assert.equal(f.posted.length,1,'one displayed reminder action while awaiting Host');
  assert.deepEqual(f.posted[0].data,reminderCommand('ack_reminder',reminderA));
  assert.equal($('dismiss').getAttribute('aria-disabled'),'true');
  assert.equal($('snooze-reminder').getAttribute('aria-disabled'),'true');
  assert.equal($('reminder').hidden,false);
  f.posted[0].resolve(200,{ok:true});await done();
  assert.match($('reminder-snooze-status').textContent,/本机已确认关闭/);
  assert.equal($('reminder-text').textContent,reminderA.text);
  f.render(dueState(reminderA));dismiss();assert.equal(f.posted.length,1);
  f.render(dueState(reminderB));assert.equal($('reminder-snooze-status').textContent,'');
  assert.equal($('dismiss').getAttribute('aria-disabled'),'false');
  dismiss();assert.deepEqual(f.posted[1].data,reminderCommand('ack_reminder',reminderB));
  f.render(dueState(null));f.posted[1].resolve(200,{ok:true});await done();
  assert.equal($('reminder').hidden,true);assert.equal($('reminder-snooze-status').textContent,'');
});

test('paired reminder dismissal distinguishes known rejection from unknown and never blind-repeats unknown',async()=>{
  const f=fixture(source,dueState(reminderA),true);await done();
  const $=f.$,dismiss=()=>$('dismiss').onclick({isTrusted:true});
  dismiss();f.posted[0].resolve(409,{ok:false});await done();
  assert.match($('reminder-snooze-status').textContent,/未关闭|未能关闭/);
  assert.equal($('reminder-text').textContent,reminderA.text);
  assert.equal($('dismiss').getAttribute('aria-disabled'),'false');
  // A fresh explicit click after a determinate rejection is not automatic.
  dismiss();assert.equal(f.posted.length,2);f.posted[1].reject(Error('lost receipt'));await done();
  assert.match($('reminder-snooze-status').textContent,/未(?:能)?确认.*关闭/);
  assert.equal($('reminder').hidden,false);
  f.render(dueState(reminderA));dismiss();assert.equal(f.posted.length,2);
  // Preserve the existing independent ability to choose the other action
  // after the previous one is no longer in flight; Host still checks CAS.
  $('snooze-reminder').onclick({isTrusted:true});assert.equal(f.posted.length,3);
  assert.deepEqual(f.posted[2].data,reminderCommand('snooze_due_reminder',reminderA));
  f.render(dueState(reminderB));f.posted[2].resolve(409,{ok:false});await done();
  assert.equal($('reminder-text').textContent,reminderB.text);
  assert.equal($('reminder-snooze-status').textContent,'');
});

test('paired reminder in-flight snooze and dismissal mutually exclude, unknown permits explicit different action',async()=>{
  const f=fixture(source,dueState(reminderA),true);await done();
  const $=f.$,dismiss=()=>$('dismiss').onclick({isTrusted:true});
  $('snooze-reminder').onclick({isTrusted:true});dismiss();
  assert.equal(f.posted.length,1,'snooze pending cannot send dismissal');
  f.posted[0].reject(Error('offline before admission'));await done();
  assert.match($('reminder-snooze-status').textContent,/未能确认是否稍后/);
  dismiss();assert.equal(f.posted.length,2);
  assert.deepEqual(f.posted[1].data,reminderCommand('ack_reminder',reminderA));
  f.render(dueState(reminderB));f.posted[1].resolve(409,{ok:false});await done();
  assert.equal($('reminder-text').textContent,reminderB.text);
  assert.equal($('reminder-snooze-status').textContent,'');
  dismiss();assert.equal(f.posted.length,3);
});


const pairedTextReady={phase:'idle',taskId:null,dshTextOnly:true,dshTextReceiver:'deepseek',
  receiptCurrent:false,officialTextPreview:{available:true}};
const firstText='虚构的原本机文字';
const otherText='虚构的另一条编辑内容';
const pairedTextAck={ok:true,dshDisplay:{taskId:'5'.repeat(32),revision:1},dshTextTurn:1};
async function pairedTextFixture(state=pairedTextReady,sessionToken){
  const f=fixture(source,state,true,sessionToken);await done();
  f.$('summon').onclick({isTrusted:true});f.$('pet-keyboard').onclick({isTrusted:true});
  f.input(firstText);assert.equal(f.$('send').disabled,false);return f;
}

test('paired one-text acceptance immediately fences the page while the old true state is still held',async()=>{
  const f=await pairedTextFixture();
  f.submit();assert.equal(f.posted.length,1);assert.equal(f.$('send').disabled,true);
  f.input(otherText);f.submit();assert.equal(f.posted.length,1);
  f.posted[0].resolve(200,pairedTextAck);await done();
  assert.equal(f.$('message').value,otherText,'late acceptance preserves a newer edit');
  f.submit();assert.equal(f.posted.length,1,'no second local POST after exact acceptance');
  assert.equal(f.$('send').disabled,true,'exact Host acceptance consumes this one-shot UI opportunity');
  assert.equal(f.$('message').attrs.placeholder,'本轮试验已使用');
  f.submit();assert.equal(f.posted.length,1);
  f.proof({...pairedTextReady,detail:'旧的真可用状态仍在返回。'});await f.pollOnce();
  assert.equal(f.$('send').disabled,true);f.submit();assert.equal(f.posted.length,1);
  // Actual bridge disconnection and re-observation do not change the
  // already selected original Host's identity.
  f.proof(null);await f.pollOnce();f.submit();assert.equal(f.posted.length,1);
  f.proof(pairedTextReady);await f.pollOnce();assert.equal(f.$('send').disabled,true);
  f.submit();assert.equal(f.posted.length,1);
  // A separately authenticated new page has no inherited UI veto.
  const next=await pairedTextFixture(pairedTextReady,'y'.repeat(43));next.submit();assert.equal(next.posted.length,1);
  next.posted[0].resolve(409,{ok:false});await done();
});

test('paired one-text unknown or late acceptance preserves draft and rejects blind repeat',async()=>{
  for(const late of [false,true]){
    const f=await pairedTextFixture();f.submit();
    assert.equal(f.posted.length,1);
    const preserved=late?otherText:firstText;
    if(late)f.input(otherText);
    if(late){f.setClock(4000);f.posted[0].resolve(200,pairedTextAck);}
    else f.posted[0].reject(Error('fictional lost response'));
    await done();
    assert.equal(f.$('message').value,preserved);
    f.submit();assert.equal(f.posted.length,1,'no second local POST after an ambiguous receipt');
    assert.equal(f.$('send').disabled,true,'ambiguous delivery may have consumed the one shot');
    assert.match(f.$('send').attrs['aria-label'],/提交状态待核对/);
    assert.equal(f.$('message').attrs.placeholder,'提交状态待核对');
    assert.match(f.feedback(),/可能已送达.*不要重复发送/);
    assert.match(f.$('voice-card-text').textContent,/可能已送达/);
    f.submit();assert.equal(f.posted.length,1);
    f.proof({...pairedTextReady,detail:'上一条请求未必已结算。'});await f.pollOnce();
    assert.equal(f.$('send').disabled,true);f.submit();assert.equal(f.posted.length,1);
    f.proof(null);await f.pollOnce();f.submit();assert.equal(f.posted.length,1);
    f.proof(pairedTextReady);await f.pollOnce();assert.equal(f.$('send').disabled,true);
    assert.equal(f.$('message').attrs.placeholder,'提交状态待核对');
    assert.equal(f.$('message').value,preserved);
    f.submit();assert.equal(f.posted.length,1);
  }
});

test('paired one-text known rejection retains ordinary explicit retry; other modes are unchanged',async()=>{
  const f=await pairedTextFixture();f.submit();f.posted[0].resolve(409,{ok:false});await done();
  assert.equal(f.$('message').value,firstText);assert.equal(f.$('send').disabled,false);
  assert.equal(f.posted.length,1);f.submit();assert.equal(f.posted.length,2);
  f.posted[1].resolve(409,{ok:false});await done();
  // An independently observed unavailable local slot is not itself
  // evidence that this page submitted or that a model received anything.
  const unavailable=fixture(source,{...pairedTextReady,officialTextPreview:{available:false}},true);
  await done();unavailable.$('summon').onclick({isTrusted:true});unavailable.$('pet-keyboard').onclick({isTrusted:true});
  unavailable.input(firstText);assert.equal(unavailable.$('send').disabled,true);
  assert.equal(unavailable.$('message').attrs.placeholder,'本轮不可再提交');
  unavailable.submit();assert.equal(unavailable.posted.length,0);
  const legacy={...pairedTextReady};delete legacy.officialTextPreview;
  const g=await pairedTextFixture(legacy);g.submit();g.posted[0].reject(Error('fictional lost legacy reply'));await done();
  assert.equal(g.$('message').value,firstText);assert.equal(g.$('send').disabled,false);
  assert.equal(g.posted.length,1);g.submit();assert.equal(g.posted.length,2);
  g.posted[1].resolve(409,{ok:false});await done();
});
