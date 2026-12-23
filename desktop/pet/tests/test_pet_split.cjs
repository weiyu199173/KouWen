'use strict';
// Explicit split-DOM fixture: actual shipped scripts/state module, no browser,
// network, model, device or native operation. Native QA stays independent.
const vm=require('node:vm'), fs=require('node:fs'), path=require('node:path');
const assert=require('node:assert/strict'), test=require('node:test');
const web=path.join(__dirname,'../web'), read=name=>fs.readFileSync(path.join(web,name),'utf8');
function fixture(){
  const els=new Map(), commands=[], events=new Map(), vault=new Map();
  let doc, now=100, tick;
  const node=(id,attrs='')=>{
    const at=Object.fromEntries([...attrs.matchAll(/([\w-]+)="([^"]*)"/g)].map(r=>[r[1],r[2]]));
    return {id,attrs:at,hidden:/\s+hidden(?:\s|>|$)/.test(attrs),textContent:'',value:at.value||'',type:at.type||'',
      min:at.min||'',max:at.max||'',dataset:{},checked:false,disabled:false,children:[],listeners:{},
      style:{items:{},getPropertyValue(k){return this.items[k]||''},setProperty(k,v){this.items[k]=v}},
      get valueAsNumber(){return Number(this.value)},contains(el){return el===this},
      addEventListener(k,fn){this.listeners[k]=fn},querySelectorAll(){return []},
      querySelector(){return {textContent:''}},held:false,matches(){return this.held},
      setAttribute(k,v){at[k]=String(v)},getAttribute(k){return at[k]},focus(){doc.activeElement=this},scrollIntoView(){},
      append(...items){this.children.push(...items)},removeChild(item){this.children.splice(this.children.indexOf(item),1)},replaceChildren(...items){this.children=items}};
  };
  for(const m of read('index.html').matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g))
    els.set(m[3],node(m[3],m[2]));
  const $=id=>{assert.ok(els.has(id),id);return els.get(id)};
  doc={getElementById:$,querySelector:sel=>sel==='#pet-shortcuts'?$('pet-shortcuts'):null,
    createElement:id=>node(id),body:node('body'),activeElement:null,hidden:false,hasFocus:()=>true,addEventListener(){}};
  const window={addEventListener(k,fn){events.set(k,fn)},dispatchEvent(e){
    if(e.type==='xukong-command'){commands.push(e);return false}
    events.get(e.type)?.(e);return true}};
  const context=vm.createContext({document:doc,window,performance:{now:()=>now},innerWidth:388,innerHeight:540,
    CSS:{supports:()=>true},matchMedia:()=>({matches:false,addEventListener(){}}),sessionStorage:{getItem:k=>vault.get(k),setItem:(k,v)=>vault.set(k,v)},
    MutationObserver:class{observe(){}},Event:class{constructor(type){this.type=type}},
    CustomEvent:class{constructor(type,o){this.type=type;this.detail=o.detail}},
    setTimeout:fn=>{tick=fn;return 1},clearTimeout(){},requestAnimationFrame:fn=>{tick=fn;return 1},cancelAnimationFrame(){tick=null}});
  vm.runInContext(read('task-briefing.js'),context);
  window.XukongTaskBriefing=context.XukongTaskBriefing;
  vm.runInContext(read('pet.js'),context);
  const api=window.XukongPet, click=id=>$(id).onclick({isTrusted:true,detail:0});
  return {$,api,click,commands,window,observe:s=>{api.render(s);api.observeHost(s)},step:ms=>{now+=ms;const fn=tick;tick=null;fn?.()}};
}
test('idle only the existing summon; actual split controls, keyboard, back and settings do not post',()=>{
  const f=fixture(),{$}=f;
  for(const id of ['panel','pet-keyboard','voice','pet-tasks','stop'])assert.equal($(id).hidden,true,id);
  f.click('summon');
  assert.equal($('panel').hidden,true);
  for(const id of ['pet-keyboard','voice','pet-tasks'])assert.equal($(id).hidden,false,id);
  f.click('pet-keyboard');assert.equal($('panel').hidden,false);
  assert.equal($('panel').dataset.petView,'keyboard');
  f.click('keyboard-close');assert.equal($('panel').hidden,true);
  f.click('pet-tasks');assert.equal($('panel').dataset.petView,'tasks');
  f.api.openSettings();assert.equal($('panel').dataset.petView,'settings');
  f.click('appearance-done');assert.equal($('panel').dataset.petView,'tasks');
  assert.equal(f.commands.length,0);
});
test('paused DSH with unconfirmed revocation retains original explicit Stop, no automatic request',()=>{
  const f=fixture(),{$}=f;
  const taskId='1'.repeat(32),revision=4;
  f.observe({phase:'error',taskId:null,detail:'未能确认共享委托已撤销，请再试。',
    dshTask:{taskId,revision,paused:true}});
  assert.equal($('stop').hidden,false);assert.equal($('stop').disabled,false);
  assert.equal(f.commands.length,0);
  f.click('stop');assert.equal(f.commands.length,1);
  assert.equal(f.commands[0].detail.kind,'dsh_stop');
  assert.equal(f.commands[0].detail.taskId,taskId);assert.equal(f.commands[0].detail.revision,revision);
});
test('mic not configured remains honest while keyboard card open; no capture command',()=>{
  const f=fixture(),{$}=f;
  f.observe({phase:'idle',voice:{available:false,active:false,stage:'off',hint:'本机麦克风未配置，未开启。'}});
  f.click('summon');f.click('pet-keyboard');f.click('voice');
  assert.equal($('voice-card').hidden,false);
  assert.match($('voice-card-text').textContent,/未配置/);assert.equal(f.commands.length,0);
});
test('four fixed observations, max three cards, X replenishes without command; historical card cannot open successor details',()=>{
  const f=fixture(),{$}=f;
  for(let n=1;n<=4;n++){
    let taskId=String(n).repeat(32);
    f.observe({phase:'idle',taskId:null,dshTask:{taskId,revision:1,paused:true}});
  }
  const parent=$('task-briefs');assert.equal(parent.children.length,3);
  assert.equal($('pet-task-count').textContent,'任务 1');
  assert.equal(new Set(parent.children.map(x=>x.children[0].children[0].textContent)).size,3);
  f.step(30000);assert.equal(parent.children.length,3);
  parent.children[0].children[1].onclick({isTrusted:true});
  assert.equal(parent.children.length,3);assert.equal($('pet-task-count').textContent,'任务');
  assert.equal(f.commands.length,0);
  parent.children[0].children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.petView,'tasks');
  assert.match($('task-history-detail').textContent,/不会打开继任任务/);
  assert.equal($('observed-task-list').children.length,4);
  assert.equal(f.commands.length,0);
  f.api.forgetObservation();assert.equal($('observed-task-list').children.length,0);
});

test('same DSH identity followed by unrelated help cannot pass general detail off as original task history',()=>{
  const f=fixture(),{$}=f,taskId='8'.repeat(32);
  const dshTask={taskId,revision:1,paused:false};
  const dshPreview={taskId,revision:1,status:'ready'};
  f.observe({phase:'done',taskId:null,receiptCurrent:false,replySource:'dsh_text_reply',
    detail:'合成原委托回信',dshTask,dshPreview});
  $('task-briefs').children[0].children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.detailOwner,'current');
  assert.equal($('detail').textContent,'合成原委托回信');
  f.observe({phase:'done',taskId:null,receiptCurrent:false,replySource:'local_clarification',
    detail:'完全无关帮助',dshTask,dshPreview});
  assert.equal($('panel').dataset.detailOwner,'dsh-summary');
  assert.match($('task-bound-summary').textContent,/完整对话当前不可核对/);
  assert.doesNotMatch($('task-bound-summary').textContent,/完全无关帮助/);
  f.observe({phase:'idle',taskId:null,dshTask:{taskId:'9'.repeat(32),revision:1,paused:false}});
  assert.equal($('panel').dataset.detailOwner,'stale');
  assert.equal(f.commands.length,0);
});

test('exact accepted DSH Stop reply marks its original card fixed after Host detaches, not a successor',()=>{
  const f=fixture(),{$}=f,taskId='7'.repeat(32),revision=3;
  const state={phase:'idle',taskId:null,dshTask:{taskId,revision,paused:false},
    dshPreview:{taskId,revision,status:'ready'}};
  f.observe(state);f.click('stop');
  const cmd=f.commands[0];assert.equal(cmd.detail.taskId,taskId);
  f.observe({phase:'done',taskId:null,detail:'已撤销'});
  cmd.hostAck('accepted');
  const card=$('task-briefs').children[0];assert.equal(card.dataset.fixed,'true');
  assert.match(card.children[0].children[1].textContent,/已撤销此委托.*仍需核对/);
  f.observe(state); // stale poll does not resurrect the revoked delegation
  assert.match($('task-briefs').children[0].children[0].children[1].textContent,/已撤销此委托/);
  assert.equal(f.commands.length,1);
});
test('rejected/unknown or an accepted acknowledgement after observation resets cannot create a revoked success',()=>{
  for(const ack of ['rejected','timeout']){
    const f=fixture(),taskId='6'.repeat(32),revision=1;
    f.observe({phase:'idle',dshTask:{taskId,revision,paused:false},dshPreview:{taskId,revision,status:'ready'}});
    f.click('stop');f.commands[0].hostAck(ack);
    assert.doesNotMatch(f.$('task-briefs').children[0].children[0].children[1].textContent,/已撤销此委托/);
  }
  const f=fixture(),taskId='5'.repeat(32),revision=1;
  f.observe({phase:'idle',dshTask:{taskId,revision,paused:false},dshPreview:{taskId,revision,status:'ready'}});
  f.click('stop');f.api.forgetObservation();f.commands[0].hostAck('accepted');
  assert.equal(f.$('task-briefs').children.length,0);
});

test('transient moves and fades continuously from initial lifetime, on exactly the same DOM node',()=>{
  const f=fixture(),taskId='3'.repeat(32),revision=1;
  f.observe({phase:'idle',dshTask:{taskId,revision,paused:false},dshPreview:{taskId,revision,status:'ready'}});
  const parent=f.$('task-briefs'),card=parent.children[0];
  const progress=()=>Number(card.style.getPropertyValue('--brief-progress'));
  const opacity=()=>Number(card.style.getPropertyValue('--brief-opacity'));
  assert.equal(progress(),0);assert.equal(opacity(),1);
  f.step(1000);assert.equal(progress(),.125);assert.ok(opacity()<1);
  const a=opacity();
  f.step(3000);assert.equal(progress(),.5);assert.ok(opacity()<a);
  f.step(3400);assert.equal(progress(),.925);
  assert.equal(parent.children[0],card);
  f.step(650);assert.equal(parent.children.length,0);assert.equal(f.commands.length,0);
});
test('pressure accelerates the oldest temporary card without replacing any live node, fixed does not move',()=>{
  const f=fixture(), parent=f.$('task-briefs');
  const add=(n,fixed=false)=>{
    const taskId=String(n).repeat(32),revision=1;
    f.observe({phase:'idle',taskId:null,dshTask:{taskId,revision,paused:fixed},
      dshPreview:{taskId,revision,status:fixed?'cancelled':'ready'}});
  };
  const progress=c=>Number(c.style.getPropertyValue('--brief-progress'));
  const opacity=c=>Number(c.style.getPropertyValue('--brief-opacity'));
  const slot=c=>c.style.getPropertyValue('--brief-slot');
  add(1);f.step(1000);add(2,true);f.step(1000);add(3);f.step(1000);
  const [first,fixed,third]=parent.children;
  const firstProgress=progress(first),thirdProgress=progress(third);
  assert.equal(firstProgress,.375);assert.equal(thirdProgress,.125);
  const s=[slot(first),slot(fixed),slot(third)];
  add(4);add(5,true); // 2 waiting: 3× first only; neither creates a fourth node.
  assert.equal(parent.children.length,3);assert.deepEqual(parent.children,[first,fixed,third]);
  assert.equal(progress(first),firstProgress);assert.equal(progress(third),thirdProgress);
  f.step(500);assert.equal(progress(first),.5625);assert.equal(progress(third),.1875);
  assert.equal(progress(fixed),0);assert.equal(opacity(fixed),1);
  f.step(1000);assert.equal(parent.children.length,3);
  assert.ok(parent.children.includes(first)); // still in its remaining lifetime
  f.step(200);assert.equal(parent.children.length,3);
  assert.ok(!parent.children.includes(first));
  assert.ok(parent.children.includes(fixed)&&parent.children.includes(third));
  assert.equal(slot(fixed),s[1]);assert.equal(slot(third),s[2]);
  const replacement=parent.children.find(c=>c!==fixed&&c!==third);
  assert.equal(slot(replacement),s[0]);assert.equal(replacement.dataset.fixed,'true');
  assert.equal(progress(replacement),0);assert.equal(opacity(replacement),1);
  assert.equal(f.commands.length,0);
});
test('reading or hiding the panel pauses time without flashing a different node',()=>{
  const f=fixture(),parent=f.$('task-briefs'),taskId='4'.repeat(32),revision=1;
  f.observe({phase:'idle',dshTask:{taskId,revision,paused:false},dshPreview:{taskId,revision,status:'ready'}});
  const card=parent.children[0],progress=()=>Number(card.style.getPropertyValue('--brief-progress'));
  f.step(1200);const before=progress();
  parent.held=true;parent.listeners.pointerenter();
  f.step(20000);assert.equal(progress(),before);assert.equal(parent.children[0],card);
  parent.held=false;parent.listeners.pointerleave();f.step(1200);
  assert.equal(progress(),.3);assert.equal(parent.children[0],card);
  f.api.open();assert.equal(parent.hidden,true);f.step(10000);
  f.api.close();assert.equal(progress(),.3);assert.equal(parent.children[0],card);
  f.step(500);assert.ok(progress()>.3);assert.equal(f.commands.length,0);
});
test('opening settings through header and native menu both leave existing private preview once',()=>{
  const f=fixture();f.api.open();
  let leaves=0;f.window.XukongTaskReview={leaveDshPreview:()=>{leaves++}};
  f.click('appearance-open');assert.equal(leaves,1);
  f.click('appearance-done');f.api.openSettings();assert.equal(leaves,2);
  assert.equal(f.commands.length,0);
});
