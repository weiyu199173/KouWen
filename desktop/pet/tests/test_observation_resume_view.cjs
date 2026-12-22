const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const test=require('node:test');
const web=join(__dirname,'../web');
const archived={taskId:'a'.repeat(24),taskKind:'calculator',status:'verified',result:13,
  evidence:'native-calculator-display'};
const ordinary={schema:1,local:'none',operation:null,step:null,receipt:'verified',hermes:'disabled'};
const fake={
  prior:{phase:'done',taskId:null,receipt:archived,receiptCurrent:true,detail:'合成计算结果 13',taskReview:ordinary},
  lookup:{phase:'done',taskId:null,receipt:archived,receiptCurrent:false,replySource:'observation_resume',
    detail:'本机观察续办 lab r：第 1 段：已核实本地生成；第 2 段：未开始。',taskReview:ordinary},
  queued:{phase:'awaiting_approval',taskId:'b'.repeat(24),receipt:null,receiptCurrent:false,
    replySource:null,detail:'等待新任务授权',taskReview:{...ordinary,local:'awaiting_approval',
      operation:'calculator',receipt:'none'}},
};
const snapshots=process.env.XUKONG_G12_SNAPSHOTS?
  JSON.parse(readFileSync(process.env.XUKONG_G12_SNAPSHOTS,'utf8')):fake;

function fixture(){
  const els=new Map(),commands=[];
  let doc;
  function node(id,attributes=''){
    const at=Object.fromEntries([...attributes.matchAll(/([\w-]+)="([^"]*)"/g)].map(r=>[r[1],r[2]]));
    return {id,hidden:/\s+hidden(?:\s|>|$)/.test(attributes),textContent:'',value:at.value||'',
      min:at.min,max:at.max,type:at.type,style:{items:{},getPropertyValue(k){return this.items[k]||''},setProperty(k,v){this.items[k]=v}},
      dataset:{},getAttribute(k){return at[k]||null},setAttribute(k,v){at[k]=String(v)},contains(){return false},
      querySelector(){return {textContent:''}},querySelectorAll(){return []},
      focus(){doc.activeElement=this},events:{}, addEventListener(type,fn){this.events[type]=fn},scrollIntoView(){}};
  }
  for(const m of readFileSync(join(web,'index.html'),'utf8').matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g))
    els.set(m[3],node(m[3],m[2]));
  const get=id=>{assert.ok(els.has(id),id);return els.get(id)};
  doc={body:node('body'),getElementById:get,activeElement:null,hidden:false,hasFocus:()=>true,addEventListener(){}};
  const window={addEventListener(){},dispatchEvent(e){if(e.type==='xukong-command')commands.push(e);return false}};
  const context=vm.createContext({document:doc,window,CSS:{supports:()=>true},sessionStorage:{getItem(){return null}},
      matchMedia:()=>({matches:false,addEventListener(){}}),MutationObserver:class{observe(){}},
      performance:{now:()=>100},innerWidth:680,innerHeight:525,Event:class{constructor(type){this.type=type}},
      CustomEvent:class{constructor(type, options){this.type=type;this.detail=options.detail}}
  });
  for(const file of ['task-review.js','pet.js'])vm.runInContext(readFileSync(join(web,file),'utf8'),context);
  window.XukongPet.open();
  return {get,doc,commands,draw:window.XukongPet.render,w:window};
}

test('observation continuation has a neutral read-only presentation, independently of the previous receipt',()=>{
  const f=fixture(),{get}=f;
  f.draw(snapshots.prior);
  assert.equal(get('phase-line').dataset.verified,'true');
  f.draw(snapshots.lookup);
  assert.equal(get('phase-name').textContent,'观察续办（只读）');
  assert.equal(get('phase-line').dataset.verified,'false');
  assert.equal(get('detail').dataset.assistantReply,'false');
  assert.equal(f.doc.body.dataset.phase,'idle');
  assert.match(get('detail').textContent,/本机观察续办/);
  assert.match(get('task-review-local').textContent,/最近一笔本机操作已核实/);
  assert.equal(get('approval').hidden,true);
  assert.deepEqual(f.commands,[]);
});

test('a stale continuation label does not override a pending new task or current verified receipt',()=>{
  const f=fixture(),{get}=f;
  f.draw(snapshots.lookup);
  f.draw({...snapshots.queued,replySource:'observation_resume'});
  assert.equal(get('phase-name').textContent,'等你授权');
  assert.equal(get('approval').hidden,false);
  f.draw({...snapshots.prior,replySource:'observation_resume'});
  assert.equal(get('phase-line').dataset.verified,'true');
  assert.notEqual(get('phase-name').textContent,'观察续办（只读）');
  assert.deepEqual(f.commands,[]);
});

test('monitor snapshots show schedule evidence without claiming a device stop or issuing commands',()=>{
  const f=fixture(),{get}=f;
  for(const [phase,detail] of [['done','停止请求已由调度器确认；资源释放未核实'],['error','状态未知']]){
    f.draw({...snapshots.lookup,phase,detail,replySource:'monitor_status'});
    assert.equal(get('phase-name').textContent,'监看调度（只读）');
    assert.equal(get('detail').textContent,detail);
    assert.equal(get('phase-line').dataset.verified,'false');
    assert.equal(get('approval').hidden,true);
  }
  f.draw({...snapshots.queued,replySource:'monitor_status'});
  assert.equal(get('approval').hidden,false);
  assert.notEqual(get('phase-name').textContent,'监看调度（只读）');
  assert.deepEqual(f.commands,[]);
});


test('only a trusted activation of the current monitor button sends one scoped request',()=>{
  const f=fixture(),{get}=f;
  const a={...snapshots.lookup,detail:'lab / watch A',replySource:'monitor_status',monitorStopOffer:{offerId:'a'.repeat(32)}};
  const b={...a,detail:'lab / watch B',monitorStopOffer:{offerId:'b'.repeat(32)}};
  const button=get('stop-monitor');
  f.draw(a);
  assert.equal(button.hidden,false);
  button.onclick({isTrusted:false});
  assert.deepEqual(f.commands,[]);
  button.events.pointerdown({isTrusted:true,button:0,pointerId:8});
  f.draw(b);
  button.onclick({isTrusted:true,detail:1,pointerId:8});
  assert.deepEqual(f.commands,[]);
  button.events.pointerdown({isTrusted:true,button:0,pointerId:8});
  button.onclick({isTrusted:true,detail:1,pointerId:8});
  assert.equal(button.hidden,true);
  assert.equal(f.commands.length,1);
  assert.equal(f.commands[0].detail.kind,'stop_monitor');
  assert.equal(f.commands[0].detail.offerId,'b'.repeat(32));
  f.draw(b); // same poll while request is pending does not restore the button
  assert.equal(button.hidden,true);
  button.onclick({isTrusted:true});
  assert.equal(f.commands.length,1);
  f.draw({...a,phase:'error'});
  assert.equal(button.hidden,true);
});

for(const pointer of [true,false])
  test(`closing and reopening cancels a monitor ${pointer?'pointer':'key'} gesture, not the offer`,()=>{
    const f=fixture(), button=f.get('stop-monitor');
    const offerId='b'.repeat(32);
    const click={isTrusted:true,detail:pointer?1:0,...(pointer?{pointerId:8}:{})};
    const press=()=>pointer?button.events.pointerdown({isTrusted:true,button:0,pointerId:8}):
      button.events.keydown({isTrusted:true,key:' '});
    f.draw({...snapshots.lookup,replySource:'monitor_status',monitorStopOffer:{offerId}});
    press();
    f.w.XukongPet.close();
    f.w.XukongPet.open();
    assert.equal(button.hidden,false);
    button.onclick(click);
    assert.equal(f.commands.length,0,`stale ${pointer?'pointer':'key'} activation escaped closed panel`);
    press();
    button.onclick(click);
    assert.equal(f.commands.length,1);
    assert.equal(f.commands[0].detail.kind,'stop_monitor');
    assert.equal(f.commands[0].detail.offerId,offerId);
  });
