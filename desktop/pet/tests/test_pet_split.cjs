'use strict';
// Explicit split-DOM fixture: actual shipped scripts/state module, no browser,
// network, model, device or native operation. Native QA stays independent.
const vm=require('node:vm'), fs=require('node:fs'), path=require('node:path');
const assert=require('node:assert/strict'), test=require('node:test');
const web=path.join(__dirname,'../web'), read=name=>fs.readFileSync(path.join(web,name),'utf8');
function fixture(size={}){
  const viewport={w:size.width??388,h:size.height??540};
  const els=new Map(), commands=[], events=new Map(), vault=new Map();
  let doc, now=100, tick;
  const node=(id,attrs='')=>{
    const at=Object.fromEntries([...attrs.matchAll(/([\w-]+)="([^"]*)"/g)].map(r=>[r[1],r[2]]));
    return {id,attrs:at,hidden:/\s+hidden(?:\s|>|$)/.test(attrs),textContent:'',value:at.value||'',type:at.type||'',
      min:at.min||'',max:at.max||'',dataset:{},checked:false,disabled:false,children:[],listeners:{},
      style:{items:{},getPropertyValue(k){return this.items[k]||''},setProperty(k,v){this.items[k]=v}},
      // Explicit layout-double for the inert native DOM measurement: use
      // differently sized boxes, not a claim of actual browser metrics.
      getBoundingClientRect(){
        if(this.className==='pet-brief'&&this.dataset.contentOnly==='true'){
          const summary=this.children[0]?.children.find(c=>c.className==='pet-brief-summary')?.textContent||'';
          const compact=viewport.h<=350,scale=compact?20:22,
            lines=compact?viewport.h<=253?1:2:viewport.h>=446?4:viewport.h>=380?3:2;
          const room=Math.min(280,viewport.w-(compact?12:28))-43;
          const n=Math.max(1,Math.floor(room/(compact?14:15)));
          return {height:Math.min(lines,Math.max(1,Math.ceil(Array.from(summary).length/n)))*scale+(compact?16:18)};
        }
        return {height:0};
      },
      get valueAsNumber(){return Number(this.value)},contains(el){return el===this},
      addEventListener(k,fn){this.listeners[k]=fn},querySelectorAll(){return []},
      querySelector(){return {textContent:''}},held:false,matches(){return this.held},
      setAttribute(k,v){at[k]=String(v)},getAttribute(k){return at[k]},focus(){doc.activeElement=this},scrollIntoView(){},
      append(...items){this.children.push(...items)},removeChild(item){this.children.splice(this.children.indexOf(item),1)},replaceChildren(...items){this.children=items}};
  };
  for(const m of read('index.html').matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g))
    els.set(m[3],node(m[3],m[2]));
  const $=id=>{assert.ok(els.has(id),id);return els.get(id)};
  doc={documentElement:{dataset:size.motionFactory?{orbPreview:'three',...(size.motionDemo?{orbMotionDemo:'true'}:{})}:{}},getElementById:$,querySelector:sel=>sel==='#pet-shortcuts'?$('pet-shortcuts'):null,
    createElement:id=>node(id),body:node('body'),activeElement:null,hidden:false,hasFocus:()=>true,addEventListener(){}};
  const window={addEventListener(k,fn){events.set(k,fn)},dispatchEvent(e){
    if(e.type==='xukong-command'){commands.push(e);return false}
    events.get(e.type)?.(e);return true}};
  const context=vm.createContext({document:doc,window,performance:{now:()=>now},innerWidth:viewport.w,innerHeight:viewport.h,
    CSS:{supports:()=>true},matchMedia:()=>({matches:false,addEventListener(){}}),sessionStorage:{getItem:k=>vault.get(k),setItem:(k,v)=>vault.set(k,v)},
    MutationObserver:class{observe(){}},Event:class{constructor(type){this.type=type}},
    CustomEvent:class{constructor(type,o){this.type=type;this.detail=o.detail}},
    setTimeout:fn=>{tick=fn;return 1},clearTimeout(){},requestAnimationFrame:fn=>{tick=fn;return 1},cancelAnimationFrame(){tick=null}});
  vm.runInContext(read('task-briefing.js'),context);
  window.XukongTaskBriefing=context.XukongTaskBriefing;
  const pet=read('pet.js');
  if(size.motionFactory){
    const call="import('/orb-motion-contract.mjs')";
    assert.equal(pet.split(call).length,2);
    context.loadOrbMotion=()=>Promise.resolve({createOrbMotionProjection:size.motionFactory});
    vm.runInContext(pet.replace(call,'loadOrbMotion()'),context);
  }else vm.runInContext(pet,context);
  const api=window.XukongPet, click=id=>$(id).onclick({isTrusted:true,detail:0});
  return {$,api,click,commands,window,doc,storedAppearance:()=>vault.get('xukong-appearance-v1'),observe:s=>{api.render(s);api.observeHost(s)},
    resize:(w,h)=>{viewport.w=context.innerWidth=w;viewport.h=context.innerHeight=h;events.get('resize')?.()},
    step:ms=>{now+=ms;const fn=tick;tick=null;fn?.()}};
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
test('native shortcut microphone is one icon-only original target with accessible state labels',()=>{
  const f=fixture(),{$}=f;
  const html=read('index.html'),css=read('pet-interaction.css');
  const markup=html.match(/<button id="voice"[^]*?<\/button>/)?.[0];
  assert.ok(markup);assert.equal((markup.match(/<button/g)||[]).length,1);
  assert.match(markup,/class="mic-off-slash"/);
  assert.equal($('voice-wide').hidden,true);assert.equal($('voice-tight').hidden,true);
  assert.equal($('voice-wide').attrs['aria-hidden'],'true');
  assert.equal($('voice-tight').attrs['aria-hidden'],'true');
  assert.match(css,/#pet-shortcuts button\{width:49px;min-width:0;height:48px/);
  assert.match(css,/#pet-shortcuts #voice:is\(\[data-mic-state=off\],\[data-mic-state=unavailable\]\) \.mic-off-slash\{display:block\}/);
  assert.match(css,/#pet-shortcuts #voice\[data-mic-state=on\]\{color:#805821/);
  assert.match(css,/\[data-mic-state=pending\],\[data-mic-state=unknown\]\) \.mic-shape\{stroke-dasharray:/);
  const v={available:true,active:false,stage:'off',captureRevision:1,hint:'未开启本机麦克风。'};
  f.observe({phase:'idle',voice:v});f.click('summon');
  assert.equal($('voice').hidden,false);
  assert.equal($('voice').dataset.micState,'off');
  assert.equal($('voice').attrs['aria-label'],'开启本机语音');
  assert.equal($('voice').attrs.title,'开启本机语音');
  assert.equal(f.commands.length,0);
  // An untracked trusted pointer still cannot enable capture.
  $('voice').onclick({isTrusted:true,detail:1,pointerType:'mouse',pointerId:8});
  assert.equal(f.commands.length,0);
  $('voice').listeners.pointerdown({isTrusted:true,button:0,isPrimary:true,pointerId:8});
  $('voice').onclick({isTrusted:true,detail:1,pointerType:'mouse',pointerId:8});
  assert.equal(f.commands.length,1);
  assert.deepEqual({...f.commands[0].detail},{kind:'voice_capture',enabled:true,captureRevision:1});
  assert.equal($('voice').dataset.micState,'pending');
  assert.match($('voice').attrs.title,/正在申请/);
  assert.equal($('voice').attrs['aria-label'],'正在申请开启麦克风');
  assert.equal($('voice').attrs['aria-pressed'],'mixed');
  f.commands[0].hostAck('accepted');
  f.observe({phase:'idle',voice:{...v,stage:'starting',active:true,captureRevision:2,hint:'正在开麦。'}});
  assert.equal($('voice').dataset.micState,'pending');
  assert.equal($('voice').attrs['aria-label'],'取消开启本机语音');
  assert.equal($('voice').attrs['aria-pressed'],'mixed');
  const live={...v,active:true,stage:'wake',captureRevision:2,hint:'本机待命'};
  f.observe({phase:'idle',voice:live});
  assert.equal($('voice').dataset.micState,'on');
  assert.equal($('voice').attrs['aria-pressed'],'true');
  assert.equal($('voice').attrs['aria-label'],'语音静音');
  assert.match($('voice').attrs.title,/麦克风已开/);
  f.click('voice');assert.equal(f.commands.length,2);
  assert.deepEqual({...f.commands[1].detail},{kind:'voice_capture',enabled:false,captureRevision:2});
  assert.equal($('voice').dataset.micState,'pending');
  f.observe({phase:'idle',voice:live});
  assert.equal($('voice').dataset.micState,'pending','old live poll cannot repaint the pending close gold');
  assert.equal($('voice').attrs['aria-label'],'关麦待确认');
  assert.equal($('voice').attrs['aria-pressed'],'mixed');
  f.commands[1].hostAck('accepted');
  f.observe({phase:'idle',voice:{...live,active:false,stage:'releasing',captureRevision:3}});
  assert.equal($('voice').dataset.micState,'pending');assert.equal($('voice').disabled,true);
  f.click('voice');assert.equal(f.commands.length,2);
  f.observe({phase:'idle',voice:{...live,stage:'release_unknown',captureRevision:3}});
  assert.equal($('voice').dataset.micState,'unknown');
  assert.equal($('voice').attrs['aria-pressed'],'mixed');
  assert.equal($('voice').attrs.title,'麦克风关闭未确认');
  assert.equal($('voice').disabled,true);
  f.observe({phase:'idle',voice:{...v,captureRevision:4,hint:'麦克风已关闭。'}});
  assert.equal($('voice').dataset.micState,'off');
  assert.equal($('voice').disabled,false);
  assert.equal($('voice').attrs['aria-label'],'开启本机语音');
  assert.equal(f.commands.length,2);
});
test('microphone icon cannot claim live on unknown, unavailable or unconfirmed request states',()=>{
  const f=fixture(),{$}=f;f.click('summon');
  const show=voice=>f.observe({phase:'idle',voice});
  show({available:false,active:false,stage:'off',hint:'本机麦克风未配置，未开启。'});
  assert.equal($('voice').dataset.micState,'unavailable');
  assert.equal($('voice').attrs['aria-label'],'麦克风未配置');
  f.click('voice');assert.equal(f.commands.length,0);assert.match($('voice-card-text').textContent,/未配置/);
  show({available:true,active:true,stage:'wake',captureRevision:0});
  assert.equal($('voice').dataset.micState,'unknown');
  assert.equal($('voice').attrs['aria-pressed'],'mixed');
  assert.equal($('voice').attrs['aria-label'],'麦克风状态未确认');
  show({available:true,active:true,stage:'wake',captureRevision:2});
  assert.equal($('voice').dataset.micState,'on');
  f.click('voice');assert.equal(f.commands.length,1);
  f.commands[0].hostAck('unknown');
  assert.equal($('voice').dataset.micState,'unknown');
  assert.equal($('voice').attrs['aria-pressed'],'mixed');
  assert.equal($('voice').attrs['aria-label'],'麦克风状态未确认');
  assert.equal($('voice').disabled,true);
  f.click('voice');assert.equal(f.commands.length,1);
  f.observe({phase:'error'});
  assert.equal($('voice').dataset.micState,'unknown');
  assert.equal($('voice').attrs['aria-label'],'麦克风状态未确认');
  assert.equal($('voice').attrs.title,'麦克风状态未确认');
  assert.equal($('voice').attrs['aria-pressed'],'mixed');
  // A missing desktop service leaves the exact pre-click accessible
  // presentation and focus, rather than asserting a pending acquisition.
  const disconnected=fixture(),mic=disconnected.$('voice');
  disconnected.observe({phase:'idle',voice:{available:true,active:false,stage:'off',captureRevision:7}});
  disconnected.click('summon');mic.focus();
  const before={glyph:mic.dataset.micState,title:mic.attrs.title,label:mic.attrs['aria-label'],pressed:mic.attrs['aria-pressed']};
  const attempted=[];
  disconnected.window.dispatchEvent=e=>{if(e.type==='xukong-command')attempted.push(e.detail);return true};
  disconnected.click('voice');
  assert.equal(attempted.length,1);assert.equal(attempted[0].captureRevision,7);
  assert.deepEqual({glyph:mic.dataset.micState,title:mic.attrs.title,label:mic.attrs['aria-label'],pressed:mic.attrs['aria-pressed']},before);
  assert.equal(disconnected.doc.activeElement,mic);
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

const rise=card=>Math.max(0,-Number.parseFloat(card.style.getPropertyValue('--brief-y')));
const opacity=card=>Number(card.style.getPropertyValue('--brief-opacity'));
const fact=(n,fixed=false)=>{const taskId=String(n).repeat(32),revision=1;return {
  phase:'idle',taskId:null,dshTask:{taskId,revision,paused:fixed},
  dshPreview:{taskId,revision,status:fixed?'cancelled':'ready'}
}};
const near=(actual,expected,eps=.03)=>assert.ok(Math.abs(actual-expected)<=eps,`${actual} != ${expected}`);
function spaced(cards,step=58){
  const order=cards.map(rise).sort((a,b)=>a-b);
  assert.ok(cards.length<=3);for(let i=1;i<order.length;i++)assert.ok(order[i]-order[i-1]>=step-.03,order);
}
test('transient continuously ascends and fades on one live node throughout its life',()=>{
  const f=fixture();f.observe(fact(1));const parent=f.$('task-briefs'),card=parent.children[0];
  near(rise(card),0);assert.equal(opacity(card),1);
  f.step(1000);near(rise(card),21.75);assert.ok(opacity(card)<1);
  const a=opacity(card);
  f.step(3000);near(rise(card),87);assert.ok(opacity(card)<a);
  f.step(3400);near(rise(card),160.95);
  assert.equal(parent.children[0],card);
  f.step(650);assert.equal(parent.children.length,0);assert.equal(f.commands.length,0);
});
test('actual births share the near-pet origin; second and third follow before first exits; full pressure never jumps',()=>{
  const f=fixture(),parent=f.$('task-briefs');
  f.observe(fact(1));const first=parent.children[0];
  f.step(700);f.observe(fact(2));f.step(700);f.observe(fact(3));
  assert.equal(parent.children.length,1);near(rise(first),30.45);
  f.step(1200);assert.equal(parent.children.length,1);near(rise(first),56.55);
  f.step(100);assert.equal(parent.children.length,2);
  const second=parent.children[1];near(rise(second),0);near(rise(first),58.725);
  f.observe(fact(4));f.observe(fact(5));
  const before=rise(first);assert.equal(parent.children[0],first);
  assert.equal(parent.children[1],second);near(rise(first),before);near(rise(second),0);
  f.step(2700);assert.equal(parent.children.length,3);
  const third=parent.children[2];near(rise(third),0);
  assert.ok(parent.children.includes(first));assert.ok(rise(first)>116);spaced(parent.children);
  const prior=[rise(first),rise(second),rise(third)];
  f.step(500);
  near(rise(first)-prior[0],32.625);near(rise(second)-prior[1],10.875);near(rise(third)-prior[2],10.875);
  spaced(parent.children);assert.deepEqual(parent.children,[first,second,third]);
  f.step(800);assert.ok(!parent.children.includes(first));assert.equal(parent.children.length,2);
  assert.ok(parent.children.includes(second)&&parent.children.includes(third));
  f.step(1400);assert.ok(parent.children.length<=3);spaced(parent.children);
  const replacement=parent.children.find(c=>c!==second&&c!==third);
  assert.ok(replacement,'fourth must enter while the older second/third still exist');
  near(rise(replacement),0);assert.equal(f.commands.length,0);
});
test('a lower fixed parking card stays stationary; later real temporary births clear it before following',()=>{
  const f=fixture(),parent=f.$('task-briefs');
  f.observe(fact(1,true));const fixed=parent.children[0];near(rise(fixed),0);
  f.observe(fact(2));const first=parent.children[1];near(rise(first),58);
  f.observe(fact(3));assert.equal(parent.children.length,2);
  f.step(2700);assert.equal(parent.children.length,3);
  const second=parent.children[2];near(rise(second),58);spaced(parent.children);
  near(rise(fixed),0);assert.equal(opacity(fixed),1);
  f.step(1200);assert.equal(parent.children[0],fixed);near(rise(fixed),0);assert.equal(opacity(fixed),1);
  spaced(parent.children);assert.equal(f.commands.length,0);
});
test('a late exact stop fixes the original moving card in place; a following card cannot pass through it',()=>{
  const f=fixture(),parent=f.$('task-briefs');
  f.observe(fact(1));const a=parent.children[0];f.click('stop');const stop=f.commands[0];
  f.observe(fact(2));f.step(2700);const b=parent.children[1];
  f.step(1000);const position=rise(a);assert.ok(position>58);const original=rise(b);
  stop.hostAck('accepted');
  near(rise(a),position);assert.equal(a.dataset.fixed,'true');assert.equal(opacity(a),1);
  f.observe(fact(3));f.step(1200);
  near(rise(a),position);assert.ok(rise(b)<=position-58+.03);
  assert.ok(rise(b)>=original);spaced(parent.children);
  assert.equal(parent.children[0],a);assert.equal(f.commands.length,1);
});
test('reduced motion admits stationary separated cards and only fades them',()=>{
  const f=fixture(),parent=f.$('task-briefs');f.doc.body.dataset.appearanceReduce='true';
  for(let i=1;i<=3;i++)f.observe(fact(i));
  assert.equal(parent.children.length,3);const before=parent.children.map(rise);assert.deepEqual(before,[0,58,116]);spaced(parent.children);
  f.step(1200);assert.deepEqual(parent.children.map(rise),before);assert.ok(parent.children.every(c=>opacity(c)<1));
  assert.equal(f.commands.length,0);
});
test('reading or hiding the panel pauses time without flashing a different node',()=>{
  const f=fixture(),parent=f.$('task-briefs');f.observe(fact(1));const card=parent.children[0];
  f.step(1200);const before=rise(card);
  parent.held=true;parent.listeners.pointerenter();f.step(20000);near(rise(card),before);assert.equal(parent.children[0],card);
  parent.held=false;parent.listeners.pointerleave();f.step(1200);near(rise(card),52.2);assert.equal(parent.children[0],card);
  f.api.open();assert.equal(parent.hidden,true);f.step(10000);
  f.api.close();near(rise(card),52.2);assert.equal(parent.children[0],card);
  f.step(500);assert.ok(rise(card)>52.2);assert.equal(f.commands.length,0);
});
test('opening settings through header and native menu both leave existing private preview once',()=>{
  const f=fixture();f.api.open();
  let leaves=0;f.window.XukongTaskReview={leaveDshPreview:()=>{leaves++}};
  f.click('appearance-open');assert.equal(leaves,1);
  f.click('appearance-done');f.api.openSettings();assert.equal(leaves,2);
  assert.equal(f.commands.length,0);
});

test('reduced motion permits an actual high static gap above an in-place fixed card, and normal resume cannot leave the track',()=>{
  const f=fixture(),parent=f.$('task-briefs');
  f.observe(fact(1));const a=parent.children[0];f.step(7800);
  f.click('stop');f.commands[0].hostAck('accepted');
  const anchor=rise(a);assert.ok(anchor>116);assert.equal(a.dataset.fixed,'true');
  f.doc.body.dataset.appearanceReduce='true';f.observe(fact(2));
  assert.equal(parent.children.length,2);const b=parent.children[1];
  near(rise(b),anchor+58);assert.ok(rise(b)+174>290);
  f.step(1000);near(rise(b),anchor+58);
  f.doc.body.dataset.appearanceReduce='false';f.step(4000);
  assert.ok(rise(b)<=290);near(rise(a),anchor);spaced(parent.children);
  assert.equal(f.commands.length,1);
});

test('explicit native DSH text mode discloses receiver and projects only the same text reply without a screen offer',()=>{
  const f=fixture(),{$}=f;
  const taskId='e'.repeat(32),revision=1;
  let previewArg;
  f.window.XukongTaskReview={
    draw(){},drawDshPreview(task,preview){previewArg=[task,preview]},scopeBrief(){throw Error('text only must not query scope')}
  };
  f.observe({phase:'idle',taskId:null,dshTextOnly:true,receiptCurrent:false,detail:'DSH 仅文字通道'});
  f.click('summon');f.click('pet-keyboard');
  assert.match($('composer-status').textContent,/DeepSeek.*计费.*不看屏/);
  assert.match($('message').getAttribute('placeholder'),/DeepSeek/);
  assert.deepEqual(previewArg,[null,null]);
  f.observe({phase:'thinking',taskId:null,dshTextOnly:true,receiptCurrent:false,detail:'waiting',
    dshTask:{taskId,revision,paused:false},dshTextTurn:{taskId,revision,turn:1,status:'waiting'}});
  f.observe({phase:'done',taskId:null,receiptCurrent:false,dshTextOnly:true,replySource:'dsh_text_reply',
    detail:'DSH 文字建议 · 虚构标题',dshTask:{taskId,revision,paused:false},dshTextTurn:{taskId,revision,turn:1,status:'reply'}});
  assert.equal($('phase-name').textContent,'文字回复');
  assert.equal($('detail').dataset.verifiedResult,'false');
  assert.match($('keyboard-receipt').textContent,/虚构标题/);
  f.click('keyboard-close');
  const card=$('task-briefs').children[0];
  assert.ok(card);
  card.children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.petView,'detail');
  assert.equal($('task-bound-summary').hidden,true);
  assert.match($('detail').textContent,/虚构标题/);
  assert.deepEqual(previewArg,[null,null]);
  // Closing a brief/reading detail never authorizes or replays the DSH request.
  card.children[1].onclick({isTrusted:true});
  assert.equal(f.commands.length,0);
});

test('native local SDK fixture is labelled fictional and never as a real DeepSeek destination',()=>{
  const f=fixture(),{$}=f;
  const taskId='d'.repeat(32),revision=1;
  f.observe({phase:'idle',taskId:null,dshTextOnly:true,dshTextReceiver:'local_fixture',receiptCurrent:false});
  f.click('summon');f.click('pet-keyboard');
  assert.match($('composer-status').textContent,/本机虚构.*未接真实模型/);
  assert.match($('message').getAttribute('placeholder'),/本机虚构/);
  f.observe({phase:'done',taskId:null,dshTextOnly:true,dshTextReceiver:'local_fixture',receiptCurrent:false,
    dshTask:{taskId,revision,paused:false},dshTextTurn:{taskId,revision,turn:1,status:'reply'},replySource:'dsh_text_reply',detail:'本机虚构回环答复，非真实模型'});
  f.click('keyboard-close');
  const card=$('task-briefs').children[0];assert.ok(card);
  assert.match(card.children[0].children[1].textContent,/不是实际模型/);
  assert.equal(f.commands.length,0);
});

const nativeMode={phase:'idle',taskId:null,dshTextOnly:true,dshTextReceiver:'local_fixture',receiptCurrent:false};
const nativeTask={taskId:'e'.repeat(32),revision:1,paused:false};
function nativeState(status,turn=1,task=nativeTask){
  return {...nativeMode,phase:status==='waiting'?'thinking':status==='reply'?'done':'error',
    replySource:status==='waiting'?null:status==='reply'?'dsh_text_reply':'dsh_text_failed',
    detail:status==='waiting'?'本机等待真实回环':status==='reply'?'合成文字答复':'本机未收到完整答复',
    localReplyId:status==='waiting'?'a'.repeat(24):null,dshTask:task,
    dshTextTurn:{taskId:task.taskId,revision:task.revision,turn,status}};
}
function nativeSubmit(f,text='DSH 给虚构蓝球写一段标题'){
  f.observe(nativeMode);f.click('summon');f.click('pet-keyboard');
  f.$('message').value=text;f.$('message').listeners.input();
  f.$('composer').onsubmit({preventDefault(){},isTrusted:true});
  assert.equal(f.commands.length,1);
  return f.commands[0];
}
const turnAck=(turn=1,task=nativeTask)=>({dshDisplay:{taskId:task.taskId,revision:task.revision},dshTextTurn:turn});
test('unchanged own native short input accepted then exact observed turn closes, shows named waiting and fixed reply without action',()=>{
  const f=fixture(),{$}=f,cmd=nativeSubmit(f);
  cmd.hostAck('accepted',turnAck());
  assert.equal($('panel').hidden,false); // no matching readback yet
  f.observe(nativeState('waiting'));
  assert.equal($('panel').hidden,true);
  assert.equal($('task-briefs').hidden,false);
  const row=$('task-briefs').children[0],title=row.children[0].children[0];
  assert.match(title.textContent,/等待文字答复.*虚构蓝球/);
  assert.equal($('stop').hidden,false);
  assert.equal(row.dataset.fixed,'false');
  f.step(9000);assert.equal($('task-briefs').children.length,0); // ordinary waiting is temporary
  assert.equal($('stop').hidden,false);assert.equal($('pet-tasks').hidden,false);
  // Host publication may fence an in-flight wait sample during completion.
  f.observe({...nativeState('waiting'),phase:'idle',dshTextTurn:undefined,replyRefreshPending:true});
  f.observe(nativeState('reply'));
  const completed=$('task-briefs').children[0];
  assert.ok(completed);assert.equal(completed.dataset.fixed,'true');
  assert.match(completed.children[0].children[0].textContent,/文字答复已返回.*虚构蓝球/);
  assert.match(completed.children[0].children[1].textContent,/不是实际模型或电脑操作/);
  completed.children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.detailOwner,'current');
  assert.equal($('detail').textContent,'合成文字答复');
  assert.equal($('detail').dataset.verifiedResult,'false');
  completed.children[1].onclick({isTrusted:true});assert.equal(f.commands.length,1);
});
test('exact snapshot may arrive before ack; same revision wrong turn or unrelated source cannot close or claim reply',()=>{
  const f=fixture(),{$}=f,cmd=nativeSubmit(f);
  f.observe(nativeState('waiting',1));
  assert.equal($('panel').hidden,false);
  cmd.hostAck('accepted',turnAck(2));
  assert.equal($('panel').hidden,false);
  f.observe({...nativeState('reply',2),replySource:'local_chat'});
  assert.equal($('panel').hidden,false);
  f.observe(nativeState('reply',2));
  assert.equal($('panel').hidden,true);
  assert.match($('task-briefs').children[0].children[0].children[0].textContent,/文字答复已返回/);
  assert.equal(f.commands.length,1);
});
test('native failure fixed on exact turn, detail readable; sensitive summary suppressed; ordinary help never becomes own DSH result',()=>{
  const f=fixture(),{$}=f,cmd=nativeSubmit(f,'DSH 假设 API key is SAMPLE_PRIVATE_VALUE');
  f.observe(nativeState('waiting'));cmd.hostAck('accepted',turnAck());
  f.observe(nativeState('failed'));
  const row=$('task-briefs').children[0];
  assert.equal(row.dataset.fixed,'true');
  assert.match(row.children[0].children[0].textContent,/DSH 文字未返回/);
  assert.doesNotMatch(row.children[0].children[0].textContent,/SAMPLE_PRIVATE_VALUE/);
  assert.match(row.children[0].children[1].textContent,/不要重复发送/);
  row.children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.detailOwner,'current');
  assert.equal($('detail').textContent,'本机未收到完整答复');
  f.observe({...nativeState('reply',2),replySource:'local_chat',detail:'普通帮助',dshTextTurn:undefined});
  assert.notEqual($('panel').dataset.detailOwner,'current');
  assert.equal(f.commands.length,1);
});
test('late native ack never closes edited/newly reopened/other pane, timeout or newer task; no automatic retry',()=>{
  for(const action of ['edit','reopen','tasks','timeout','newer']){
    const f=fixture(),{$}=f,cmd=nativeSubmit(f);
    if(action==='edit'){$('message').value='新的本地编辑';$('message').listeners.input();}
    if(action==='reopen'){f.click('keyboard-close');f.click('pet-keyboard');}
    if(action==='tasks')f.api.openTasks();
    if(action==='newer')f.observe(nativeState('waiting',2,{...nativeTask,taskId:'f'.repeat(32)}));
    cmd.hostAck(action==='timeout'?'timeout':'accepted',turnAck());
    f.observe(nativeState('waiting',action==='newer'?2:1,action==='newer'?{...nativeTask,taskId:'f'.repeat(32)}:nativeTask));
    assert.equal($('panel').hidden,false,action);
    if(action==='edit')assert.equal($('message').value,'新的本地编辑');
    if(action==='timeout')assert.match($('composer-status').textContent,/不要重复发送/);
    assert.equal(f.commands.length,1);
  }
});

function streamState(stages,turn=1,task=nativeTask){
  const last=stages.at(-1), state=nativeState(['reply','failed'].includes(last)?last:'waiting',turn,task);
  state.dshTextTurn.events=stages.map((stage,i)=>({sequence:i+1,stage}));
  return state;
}
test('real native cumulative milestones create distinct travelling nodes, terminal enters in order; one real task list and Stop',()=>{
  const f=fixture(),{$}=f,cmd=nativeSubmit(f);
  cmd.hostAck('accepted',turnAck());
  const stages=['accepted'];
  f.observe(streamState(stages));
  assert.equal($('panel').hidden,true);
  const parent=$('task-briefs'), first=parent.children[0];
  assert.equal(first.dataset.fixed,'false');
  assert.match(first.children[0].children[0].textContent,/本机已接收.*虚构蓝球/);
  assert.equal($('stop').hidden,false);assert.equal($('pet-tasks').hidden,false);
  stages.push('handoff','sdk_received');
  f.observe(streamState(stages));
  f.step(2700);
  const second=parent.children[1];assert.ok(second);assert.notEqual(second,first);
  assert.match(second.children[0].children[0].textContent,/本机已交接/);
  assert.ok(parent.children.includes(first));spaced(parent.children);
  stages.push('model_step');f.observe(streamState(stages));
  f.step(2700);
  const third=parent.children[2];assert.ok(third);assert.match(third.children[0].children[0].textContent,/已接收本机请求/);
  assert.ok(parent.children.includes(first));spaced(parent.children);
  const before=parent.children.slice();f.observe(streamState(stages));
  assert.deepEqual(parent.children,before);assert.equal($('observed-task-list').children.length,1);
  stages.push('text_formed','reply');
  f.observe(streamState(stages));
  const seen=new Set(parent.children.map(c=>c.dataset.briefKey));
  for(let i=0;i<100;i++){
    f.step(300);spaced(parent.children);
    for(const c of parent.children)seen.add(c.dataset.briefKey);
  }
  assert.equal(seen.size,6);
  assert.equal(parent.children.length,1);
  const terminal=parent.children[0];
  assert.equal(terminal.dataset.fixed,'true');
  assert.match(terminal.children[0].children[0].textContent,/文字答复已返回.*虚构蓝球/);
  assert.match(terminal.children[0].children[1].textContent,/非真实模型|不是实际模型/);
  assert.equal($('observed-task-list').children.length,1);
  terminal.children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.detailOwner,'current');
  assert.equal($('detail').textContent,'合成文字答复');
  terminal.children[1].onclick({isTrusted:true});
  assert.equal(f.commands.length,1);
});
test('waiting milestones fade, but task panel still has current model step and stop; exact accepted stop creates separate fixed event',()=>{
  const f=fixture(),{$}=f,cmd=nativeSubmit(f);
  f.observe(streamState(['accepted','handoff','sdk_received','model_step']));
  cmd.hostAck('accepted',turnAck());
  for(let i=0;i<100;i++)f.step(300);
  assert.equal($('task-briefs').children.length,0);
  assert.equal($('pet-tasks').hidden,false);assert.equal($('stop').hidden,false);
  assert.equal($('observed-task-list').children.length,1);
  assert.match($('observed-task-list').children[0].textContent,/模型步骤已开始/);
  f.click('stop');assert.equal(f.commands.length,2);
  assert.equal(f.commands[1].detail.kind,'dsh_stop');
  f.observe({...nativeMode,phase:'done',detail:'已撤回'});
  f.commands[1].hostAck('accepted');
  const stopped=$('task-briefs').children[0];assert.ok(stopped);
  assert.equal(stopped.dataset.fixed,'true');assert.match(stopped.children[0].children[0].textContent,/委托已撤销/);
  f.observe(streamState(['accepted','handoff','sdk_received','model_step']));
  assert.equal($('task-briefs').children.length,1);assert.equal(f.commands.length,2);
});

// Contract-only synthetic snapshots: the actual locked SDK / Host fixture is
// tested separately. No model/network/OS action is initiated by these nodes.
function teamState(terminal=false){
  const state={...nativeState(terminal?'reply':'waiting'),dshTextReceiver:'local_fixture',dshTeamMode:true};
  state.dshTextTurn.events=[{sequence:1,stage:'accepted'},{sequence:2,stage:'handoff'},
    ...(terminal?[{sequence:3,stage:'reply'}]:[])];
  const taskId=nativeTask.taskId,revision=nativeTask.revision,turn=1;
  const tasks=[{teamTaskId:'task-1',teamTaskRevision:terminal?3:2,status:terminal?'completed':'in_progress',
    ownerId:'child-1',blockedBy:[],ready:false},{teamTaskId:'task-2',teamTaskRevision:terminal?3:1,
    status:terminal?'completed':'pending',ownerId:terminal?'child-2':null,blockedBy:['task-1'],ready:false}];
  const list=[
    {stage:'root_received'},{stage:'root_step'},
    {stage:'task_pending',teamTaskId:'task-1',teamTaskRevision:1},
    {stage:'task_pending',teamTaskId:'task-2',teamTaskRevision:1},
    {stage:'child_created',childId:'child-1'},{stage:'child_created',childId:'child-2'},
    {stage:'child_working',childId:'child-1'},{stage:'child_working',childId:'child-2'},
    {stage:'task_working',teamTaskId:'task-1',teamTaskRevision:2},
    ...(terminal?[{stage:'task_completed',teamTaskId:'task-1',teamTaskRevision:3},{stage:'child_settled',childId:'child-1'},
      {stage:'task_working',teamTaskId:'task-2',teamTaskRevision:2},
      {stage:'task_completed',teamTaskId:'task-2',teamTaskRevision:3},{stage:'child_settled',childId:'child-2'},
      {stage:'root_review'},{stage:'root_complete'}]:[])];
  state.dshTeamTurn={schema:1,source:'dsh_local_fixture',taskId,revision,turn,projectionIncomplete:false,
    status:terminal?'fixture-complete':'observing',root:{id:'lead',state:terminal?'settled':'working'},
    children:[{id:'child-1',state:terminal?'settled':'working',taskIds:['task-1']},
      {id:'child-2',state:terminal?'settled':'working',taskIds:terminal?['task-2']:[]}],
    teamTasks:tasks,events:list.map((e,i)=>({sequence:i+1,...e}))};
  return state;
}
test('same native root team events share the original stream and one task row: actual IDs, deps, child state, terminal and X',()=>{
  const f=fixture(),{$}=f,cmd=nativeSubmit(f);
  const active=teamState();
  f.observe(active);cmd.hostAck('accepted',turnAck());
  assert.equal($('panel').hidden,true);
  assert.equal($('task-briefs').children[0].dataset.fixed,'false');
  assert.equal($('observed-task-list').children.length,1);
  assert.equal($('stop').hidden,false);
  f.api.open();
  assert.equal($('team-detail').hidden,false);
  assert.equal($('team-child-list').children.length,2);
  assert.match($('team-child-list').children[0].textContent,/子智能体 1.*模型步骤进行中/);
  assert.equal($('team-task-list').children.length,2);
  assert.match($('team-task-list').children[1].textContent,/子任务 2.*依赖：子任务 1.*未满足/);
  assert.doesNotMatch($('team-root-state').textContent,/已汇总/);
  f.api.close();
  const parent=$('task-briefs'),seen=new Set(parent.children.map(c=>c.dataset.briefKey));
  for(let i=0;i<22;i++){f.step(300);spaced(parent.children);for(const c of parent.children)seen.add(c.dataset.briefKey);}
  const complete=teamState(true);f.observe(complete);
  for(let i=0;i<220;i++){f.step(300);spaced(parent.children);for(const c of parent.children)seen.add(c.dataset.briefKey);}
  assert.equal(seen.size,18); // two actual Host milestones + sixteen team events
  assert.equal(parent.children.length,3);
  assert.ok(parent.children.every(c=>c.dataset.fixed==='true'));
  assert.equal($('observed-task-list').children.length,1);
  const terminal=parent.children.find(c=>c.children[0].children[0].textContent.includes('已汇总本次演练'));
  assert.ok(terminal);
  terminal.children[0].onclick({isTrusted:true});
  assert.equal($('team-detail').hidden,false);assert.match($('team-root-state').textContent,/已汇总/);
  assert.match($('team-task-list').children[1].textContent,/修订 3.*完成.*归属：子智能体 2/);
  assert.equal($('detail').dataset.verifiedResult,'false');
  assert.equal(f.commands.length,1);
  f.api.close();terminal.children[1].onclick({isTrusted:true});
  assert.equal(parent.children.length,2);assert.equal(f.commands.length,1);
});
test('team detail refuses wrong scope, false completion and ordinary text, never uses producer prose',()=>{
  const f=fixture(),{$}=f;
  const active=teamState();
  active.dshTeamTurn.root.title='synthetic private title';
  active.dshTeamTurn.teamTasks[0].title='synthetic private task';
  active.dshTeamTurn.events[0].summary='synthetic private event';
  f.observe(active);f.api.open();
  assert.equal($('team-detail').hidden,false);
  assert.doesNotMatch($('team-root-state').textContent,/private/);
  assert.doesNotMatch($('team-task-list').children[0].textContent,/private/);
  f.observe({...active,dshTeamTurn:{...active.dshTeamTurn,turn:9}});
  assert.equal($('team-detail').hidden,true);
  const falseDone=teamState(true);falseDone.dshTeamTurn.children[1].state='working';
  f.observe(falseDone);assert.equal($('team-detail').hidden,true);
  assert.ok(!$('task-briefs').children.some(c=>c.children[0].children[0].textContent.includes('已汇总本次演练')));
  f.observe(nativeState('reply'));assert.equal($('team-detail').hidden,true);
});

test('Team static final rows without child/task events, wrong owner, and fake child lifecycle are rejected',()=>{
  const f=fixture(),{$}=f;
  const trueEnd=teamState(true);
  f.observe(trueEnd);f.api.open();assert.equal($('team-detail').hidden,false);
  for(const mutate of [
    v=>v.events=[{sequence:1,stage:'root_received'},{sequence:2,stage:'root_complete'}],
    v=>v.events=v.events.slice(1).map((e,i)=>({...e,sequence:i+1})),
    v=>v.children[0].taskIds=['task-2'],v=>v.teamTasks[0].ownerId=null,
    v=>v.children[1].state='working',v=>v.teamTasks[1].status='in_progress']){
    const bad=JSON.parse(JSON.stringify(trueEnd));mutate(bad.dshTeamTurn);
    f.observe(bad);assert.equal($('team-detail').hidden,true);
  }
});

test('official cloud Team mode requires its distinct trusted source and never labels a real reply as fixture',()=>{
  const f=fixture(),{$}=f;
  const state=teamState(true);
  state.dshTextReceiver='deepseek';
  // A local fixture cannot masquerade as a real provider result.
  f.observe(state);f.api.open();assert.equal($('team-detail').hidden,true);
  const actual=JSON.parse(JSON.stringify(state));
  actual.dshTeamTurn.source='deepseek_team';actual.dshTeamTurn.status='team-complete';
  f.observe(actual);
  assert.equal($('team-detail').hidden,false);
  assert.match($('team-root-state').textContent,/DeepSeek 文字.*团队文字已汇总/);
  assert.doesNotMatch($('team-root-state').textContent,/虚构收件器/);
  assert.equal($('detail').dataset.verifiedResult,'false');
});

function observedHistory(scope='7'.repeat(32)){
  const prior=teamState(true).dshTeamTurn;
  const previous='c'.repeat(32);
  prior.taskId=previous;prior.turn=2;
  return {schema:1,scope,hasMore:true,records:[
    {ordinal:2,taskId:previous,revision:prior.revision,turn:2,kind:'team',receiver:'local_fixture',
      status:'reply',events:['accepted','handoff','reply'],team:prior,observedAt:1700000000},
    {ordinal:1,taskId:'b'.repeat(32),revision:1,turn:1,kind:'text',receiver:'deepseek',
      status:'observing',events:['accepted','handoff'],team:null,observedAt:1700000000}
  ]};
}
test('reopened original task list reads persisted distinct parent records; prior observing is unknown and cannot start/stop',()=>{
  const f=fixture(),{$}=f;
  f.observe({phase:'idle',taskId:null,receiptCurrent:false,dshTask:null,dshTaskHistory:observedHistory()});
  f.api.openTasks();
  assert.equal($('observed-task-list').children.length,2);
  assert.match($('task-list-hint').textContent,/尚有更早/);
  const row=$('observed-task-list').children[1];
  assert.match(row.textContent,/先前观察到进行中.*当前结果未知/);
  row.onclick({isTrusted:true});
  assert.equal($('panel').dataset.petView,'tasks');
  assert.match($('task-history-detail').textContent,/未自动恢复或重发/);
  assert.match($('task-history-detail').textContent,/不会开启继任任务/);
  assert.equal(f.commands.length,0);
  $('observed-task-list').children[0].onclick({isTrusted:true});
  assert.match($('task-history-detail').textContent,/子智能体 1.*子运行已返回/);
  assert.match($('task-history-detail').textContent,/子任务 2 \/ 修订 3.*登记完成/);
  assert.equal(f.commands.length,0);
});
test('invalid or different scope history retires selected details instead of displaying successor',()=>{
  const f=fixture(),{$}=f;
  const idle={phase:'idle',taskId:null,receiptCurrent:false,dshTask:null};
  f.observe({...idle,dshTaskHistory:observedHistory()});
  f.api.openTasks();$('observed-task-list').children[0].onclick({isTrusted:true});
  assert.equal($('task-history-detail').hidden,false);
  const next=observedHistory('8'.repeat(32));next.records=[];
  f.observe({...idle,dshTaskHistory:next});
  assert.equal($('task-history-detail').hidden,true);
  assert.equal($('task-history-detail').textContent,'');
  assert.equal($('observed-task-list').children.length,0);
  const damaged=observedHistory();damaged.records[0].team.taskId='d'.repeat(32);
  f.observe({...idle,dshTaskHistory:damaged});
  assert.equal($('observed-task-list').children.length,0);
  f.observe({...idle,dshTaskHistory:observedHistory()});
  assert.equal($('observed-task-list').children.length,2);
  f.api.forgetObservation();
  assert.equal($('observed-task-list').children.length,0);
  assert.equal(f.commands.length,0);
});
test('same current exact turn is one row, clicking X or historical detail cannot delete history or Stop',()=>{
  const f=fixture(),{$}=f;
  const current=nativeState('reply'),history=observedHistory();
  current.dshTextTurn.events=[{sequence:1,stage:'accepted'},{sequence:2,stage:'handoff'},{sequence:3,stage:'reply'}];
  history.records.unshift({ordinal:3,taskId:current.dshTask.taskId,revision:current.dshTask.revision,turn:current.dshTextTurn.turn,
    kind:'text',receiver:'deepseek',status:'reply',events:['accepted','handoff','reply'],team:null,observedAt:1700000000});
  f.observe({...current,dshTaskHistory:history});
  // Let actual temporary stages naturally depart so the fixed result is displayed.
  for(let i=0;i<40;i++)f.step(300);
  const fixed=$('task-briefs').children.find(x=>x.dataset.fixed==='true');
  assert.ok(fixed);fixed.children[1].onclick({isTrusted:true});
  f.api.openTasks();
  assert.equal($('observed-task-list').children.length,3);
  $('observed-task-list').children[1].onclick({isTrusted:true});
  assert.match($('task-history-detail').textContent,/本机虚构|先前真实本机记录/);
  assert.equal(f.commands.length,0);
  assert.equal($('observed-task-list').children.length,3);
});

test('isolated continuous standby orb attention and microphone close are distinct from task Stop',()=>{
  const f=fixture(),{$}=f;
  f.observe({phase:'idle',dshTask:null,voice:{available:true,active:true,stage:'wake',captureRevision:2,hint:'本机待命'},
    continuousVoice:{scope:'local_fixture',mode:'control',status:'standby',remainingSeconds:20,listening:true,awake:false,controlAuthorized:true,controlRevision:1}});
  assert.match($('voice-card-text').textContent,/本机语音操控演练/);
  f.click('summon');
  assert.equal(f.commands.length,1);assert.equal(f.commands[0].detail.kind,'voice_attention');
  assert.equal(f.commands[0].detail.captureRevision,2);
  f.click('voice');
  assert.equal(f.commands.length,2);assert.equal(f.commands[1].detail.kind,'voice_capture');
  assert.equal(f.commands[1].detail.enabled,false);
  assert.equal(f.commands[1].detail.captureRevision,2);
});

test('local recognition only displays actual Host caption; no extra take/send or control buttons',()=>{
  const f=fixture(),{$}=f;
  const voice={available:true,active:true,stage:'wake',captureRevision:2,hint:'本次本机待命'};
  const state={phase:'idle',voice,dshTask:null,continuousVoice:{scope:'local_recognition',mode:'chat',evidence:'ordered_pcm',
    status:'standby',remainingSeconds:20,listening:true,awake:false,kwsReady:false,requested:true}};
  f.observe(state);
  assert.equal($('voice-card-text').textContent,'');
  assert.equal($('voice-card').hidden,true);
  assert.match($('small-label').textContent,/待唤醒/);
  f.click('summon');
  assert.equal($('pet-keyboard').hidden,true);
  assert.equal($('pet-tasks').hidden,true);
  assert.equal(f.commands.length,1);assert.equal(f.commands[0].detail.kind,'voice_attention');
  f.observe({...state,voice:{...voice,stage:'instruction'},continuousVoice:{...state.continuousVoice,
     awake:true,status:'local_text',transcript:'公开样音实际转写',remainingSeconds:17}});
  assert.equal($('voice-card-text').textContent,'公开样音实际转写');
  assert.equal($('voice-draft').hidden,true);
  assert.equal(f.commands.length,1);
  f.observe({...state,voice:{...voice,active:false,stage:'off',captureRevision:3},continuousVoice:{...state.continuousVoice,
    listening:false,awake:false,status:'withdrawn',transcript:null,remainingSeconds:0}});
  assert.doesNotMatch($('voice-card-text').textContent,/公开样音实际转写/);
  assert.equal($('voice').disabled,true);
});


test('direct local recognition accepts one mic gesture; actual quiet/ASR/expiry labels without second wake',()=>{
  const f=fixture(),{$}=f;
  const d={validFrames:0,voicedFrames:0,quietFrames:0,decodeStarted:0,decodeAccepted:0,segments:0,
    maxConsecutiveQuiet:0,onsets:0,incompleteCount:0,gatePending:true,readerStage:'not_open'};
  const c={scope:'local_recognition',mode:'chat',evidence:'ordered_pcm',status:'waiting_mic',
    remainingSeconds:0,listening:false,awake:false,kwsReady:false,sourceOpened:false,localFinals:0,directLocalListen:true,localDiagnostic:d};
  const v={available:true,active:false,stage:'off',captureRevision:1,hint:'未开麦'};
  const show=(voice,continuousVoice)=>f.observe({phase:'idle',voice,dshTask:null,continuousVoice});
  show(v,c);f.click('summon');f.click('voice');
  assert.equal(f.commands.length,1);assert.equal(f.commands[0].detail.kind,'voice_capture');
  assert.equal(f.commands[0].detail.enabled,true);
  const open={...c,sourceOpened:true,listening:true,awake:true,status:'listening',remainingSeconds:28};
  const active={...v,active:true,stage:'instruction',captureRevision:2};
  show(active,open);
  assert.match($('small-label').textContent,/麦已开·等音帧/);
  show(active,{...open,localDiagnostic:{...d,validFrames:21,voicedFrames:21,readerStage:'waiting_quiet'}});
  assert.match($('small-label').textContent,/麦已开·等安静/);
  assert.equal($('voice-card-text').textContent,'');
  assert.equal($('voice-card').hidden,true);
  const ready={...d,validFrames:51,voicedFrames:21,quietFrames:30,gatePending:false,maxConsecutiveQuiet:30,readerStage:'ready'};
  show(active,{...open,localDiagnostic:ready});
  assert.match($('small-label').textContent,/正在聆听/);
  assert.equal($('voice-card-text').textContent,'');
  f.click('summon');assert.equal(f.commands.length,1);
  show(active,{...open,status:'speech_onset',localDiagnostic:{...ready,segments:1,decodeStarted:1,decodeActive:true}});
  assert.match($('small-label').textContent,/本机识别中/);
  show(active,{...open,status:'local_text',localFinals:1,transcript:'公开样音',localDiagnostic:{...ready,segments:1,decodeStarted:1,decodeAccepted:1}});
  assert.equal($('voice-card-text').textContent,'公开样音');
  assert.equal($('voice-card').hidden,false);
  assert.match($('small-label').textContent,/识别完成/);
  show({...active,active:false,stage:'off',captureRevision:3},{...open,status:'source_retired',listening:false,awake:false,remainingSeconds:0,localDiagnostic:{...ready,retireReason:'expired'}});
  assert.match($('small-label').textContent,/本次已结束/);
  assert.equal($('voice-card-text').textContent,'');
  assert.doesNotMatch($('voice-card-text').textContent,/公开样音/);
  assert.equal(f.commands.length,1);
});


test('local wake-cycle original chip returns from listening to same-session standby without a command or transcript',()=>{
  const f=fixture(),{$}=f;
  const d={validFrames:0,voicedFrames:0,quietFrames:0,decodeStarted:0,decodeAccepted:0,segments:0,
    maxConsecutiveQuiet:0,onsets:0,incompleteCount:0,gatePending:true,readerStage:'waiting_quiet'};
  const c={scope:'local_recognition',mode:'chat',evidence:'ordered_pcm',status:'waiting_mic',
    remainingSeconds:0,listening:false,awake:false,kwsReady:true,sourceOpened:false,localFinals:0,
    directLocalListen:false,localDiagnostic:d,acousticWakes:0,idleReturns:0};
  const v={available:true,active:false,stage:'off',captureRevision:1,hint:'未开麦'};
  const show=(voice,continuousVoice)=>f.observe({phase:'idle',voice,dshTask:null,continuousVoice});
  show(v,c);f.click('summon');f.click('voice');
  assert.equal(f.commands.length,1);assert.equal(f.commands[0].detail.kind,'voice_capture');
  const active={...v,active:true,stage:'wake',captureRevision:2};
  const standby={...c,sourceOpened:true,listening:true,status:'standby',remainingSeconds:89};
  show(active,standby);assert.match($('small-label').textContent,/待命·等安静/);
  const ready={...d,validFrames:30,quietFrames:30,maxConsecutiveQuiet:30,gatePending:false,readerStage:'ready'};
  show(active,{...standby,localDiagnostic:ready});assert.match($('small-label').textContent,/本机待命/);
  const awake={...standby,status:'listening',awake:true,localDiagnostic:ready,acousticWakes:1};
  show({...active,stage:'instruction'},awake);assert.match($('small-label').textContent,/正在聆听/);
  assert.equal($('voice-card-text').textContent,'');assert.equal($('voice-card').hidden,true);
  show(active,{...standby,localDiagnostic:ready,acousticWakes:1,idleReturns:1,remainingSeconds:82});
  assert.match($('small-label').textContent,/本机待命/);
  show({...active,stage:'instruction'},{...awake,acousticWakes:2,idleReturns:1,remainingSeconds:79});
  assert.match($('small-label').textContent,/正在聆听/);
  assert.equal($('voice-card-text').textContent,'');assert.equal(f.commands.length,1);
});

test('natural speech uses original task stream, caption only actual words, revised source reply not stale old turn',()=>{
  const f=fixture(),{$}=f;
  const voice={available:true,active:true,stage:'instruction',captureRevision:2,hint:'已开启本机语音'};
  const d={validFrames:94,voicedFrames:34,quietFrames:60,decodeStarted:1,decodeAccepted:1,segments:1,
    maxConsecutiveQuiet:30,onsets:1,incompleteCount:0,gatePending:false,readerStage:'ready'};
  const c={scope:'native_dsh_fixture',mode:'chat',evidence:'ordered_pcm',controlAuthorized:false,status:'delegated_text',
    remainingSeconds:69,listening:true,awake:true,kwsReady:true,sourceOpened:true,localFinals:1,requested:true,localDiagnostic:d};
  const stages=['accepted','handoff','sdk_received','model_step'];
  const a={...streamState(stages),voice,continuousVoice:{...c,transcript:'一下中国第一科人造卫星发射年份'},
    dshNaturalTurn:{taskId:nativeTask.taskId,revision:1,turn:1,summary:'一下中国第一科人造卫星发射年份',resultKind:'waiting'}};
  f.observe(a);
  assert.match($('small-label').textContent,/任务进行中/);
  assert.equal($('voice-card-text').textContent,a.continuousVoice.transcript);
  assert.equal($('stop').hidden,false);assert.equal($('pet-tasks').hidden,false);
  assert.equal($('pet-keyboard').hidden,true);
  assert.match($('task-briefs').children[0].children[0].children[0].textContent,/人造卫星/);
  const revised={...nativeTask,revision:2};
  const b={...streamState(stages,2,revised),voice,continuousVoice:{...c,transcript:'改城中国首次载人航天发射年份'},
    dshNaturalTurn:{taskId:nativeTask.taskId,revision:2,turn:2,summary:'改城中国首次载人航天发射年份',resultKind:'waiting'}};
  f.observe(b);
  assert.equal($('voice-card-text').textContent,b.continuousVoice.transcript);
  const terminal=[...stages,'text_formed','reply'];
  f.observe({...a,...streamState(terminal),dshNaturalTurn:{...a.dshNaturalTurn,resultKind:'search'}});
  f.observe({...b,...streamState(terminal,2,revised),
    continuousVoice:{...b.continuousVoice,awake:false,status:'standby',transcript:null},
    dshNaturalTurn:{...b.dshNaturalTurn,resultKind:'search'},detail:'仅本机虚构载人航天来源'});
  for(let i=0;i<100;i++)f.step(300);
  const cards=$('task-briefs').children.filter(x=>x.dataset.fixed==='true');
  assert.equal(cards.length,1);assert.equal(cards[0].dataset.fixed,'true');
  assert.match(cards[0].children[0].children[0].textContent,/已取得公开来源.*载人航天/);
  assert.match(cards[0].children[0].children[1].textContent,/不是互联网实际事实/);
  assert.equal($('voice-card-text').textContent,'');
  cards[0].children[0].onclick({isTrusted:true});
  assert.equal($('detail').textContent,'仅本机虚构载人航天来源');
  assert.equal($('detail').dataset.verifiedResult,'false');
  assert.equal(f.commands.length,0);
});

test('exhausted natural voice session preserves current completed task and shows a content-free limit chip',()=>{
  const f=fixture(),{$}=f;
  const voice={available:true,active:true,stage:'instruction',captureRevision:2,hint:'本机语音'};
  const d={validFrames:94,voicedFrames:34,quietFrames:60,decodeStarted:1,decodeAccepted:1,segments:1,
    maxConsecutiveQuiet:30,onsets:1,incompleteCount:0,gatePending:false,readerStage:'ready'};
  const c={scope:'native_dsh_fixture',mode:'chat',evidence:'ordered_pcm',controlAuthorized:false,status:'batch_exhausted',
    remainingSeconds:69,listening:true,awake:true,kwsReady:true,sourceOpened:true,localFinals:4,
    requested:true,localDiagnostic:d,transcript:'我刚说的话'};
  const stages=['accepted','handoff','sdk_received','model_step','text_formed','reply'];
  f.observe({...streamState(stages),voice,continuousVoice:c,
    dshNaturalTurn:{taskId:nativeTask.taskId,revision:1,turn:1,summary:'旧完整任务',resultKind:'text'}});
  assert.match($('small-label').textContent,/本批额度已到/);
  assert.equal($('voice-card-text').textContent,'我刚说的话');
  assert.equal($('pet-tasks').hidden,false);
  assert.equal(f.commands.length,0);
});

function pageHistory(top,bottom,scope='a'.repeat(32),cursor){
  const records=[];
  for(let n=top;n>=bottom;n--)records.push({
    ordinal:n,taskId:n.toString(16).padStart(32,'0'),revision:1,turn:1,kind:'text',receiver:'deepseek',
    status:'reply',events:['accepted','reply'],team:null,observedAt:1700000000+n});
  return {schema:1,scope,records,hasMore:bottom>1,...(cursor===undefined?{}:{cursor})};
}
test('explicit older history pages replace only the bounded historical list; new latest poll and return latest preserve original evidence',()=>{
  const f=fixture(),{$}=f,scope='a'.repeat(32),latest=pageHistory(45,26,scope,'b'.repeat(32));
  f.observe({phase:'idle',dshTaskHistory:latest});
  $('task-history-more').onclick({isTrusted:true});assert.equal(f.commands.length,0); // closed panel
  f.api.openTasks();
  assert.equal($('observed-task-list').children.length,20);
  $('task-history-more').onclick({isTrusted:false});assert.equal(f.commands.length,0);
  f.click('task-history-more');f.click('task-history-more');assert.equal(f.commands.length,1);
  const first=f.commands[0];assert.equal(first.detail.kind,'dsh_history_page');
  assert.equal(first.detail.scope,scope);assert.equal(first.detail.cursor,'b'.repeat(32));
  assert.equal(first.hostAck('accepted',pageHistory(25,6,scope,'c'.repeat(32))),true);
  assert.equal($('observed-task-list').children.length,20);
  assert.match($('observed-task-list').children[0].textContent,/记录 25/);
  $('observed-task-list').children[19].onclick({isTrusted:true});
  assert.match($('task-history-detail').textContent,/记录 6.*修订 1/);
  f.observe({phase:'idle',dshTaskHistory:pageHistory(46,27,scope,'d'.repeat(32))});
  assert.match($('observed-task-list').children[0].textContent,/记录 25/);
  assert.match($('task-history-detail').textContent,/记录 6/);
  f.click('task-history-more');assert.equal(f.commands.length,2);
  const second=f.commands[1];assert.equal(second.detail.cursor,'c'.repeat(32));
  assert.equal(second.hostAck('accepted',pageHistory(5,1,scope)),true);
  assert.equal($('observed-task-list').children.length,5);
  assert.equal($('task-history-more').hidden,true);
  $('observed-task-list').children[4].onclick({isTrusted:true});
  assert.match($('task-history-detail').textContent,/记录 1.*不会开启继任任务/s);
  f.click('task-history-recent');
  assert.equal($('task-history-detail').hidden,true);
  assert.equal($('observed-task-list').children.length,20);
  assert.match($('observed-task-list').children[0].textContent,/记录 46/);
  assert.equal(f.commands.length,2);
});
test('history late replies after scope change, pane close, focus loss and malformed boundaries cannot populate earlier details',()=>{
  const f=fixture(),{$}=f,a='a'.repeat(32),b='b'.repeat(32),more='c'.repeat(32);
  const put=(scope)=>f.observe({phase:'idle',dshTaskHistory:pageHistory(45,26,scope,more)});
  put(a);f.api.openTasks();f.click('task-history-more');
  const stale=f.commands.at(-1);
  put(b);stale.hostAck('accepted',pageHistory(25,6,a,'d'.repeat(32)));
  assert.match($('observed-task-list').children[0].textContent,/记录 45/);
  f.click('task-history-more');const hidden=f.commands.at(-1);
  f.api.close();f.api.openTasks();hidden.hostAck('accepted',pageHistory(25,6,b,'d'.repeat(32)));
  assert.match($('observed-task-list').children[0].textContent,/记录 45/);
  f.click('task-history-more');const blurred=f.commands.at(-1);
  f.doc.hasFocus=()=>false;
  blurred.hostAck('accepted',pageHistory(25,6,b,'d'.repeat(32)));
  f.doc.hasFocus=()=>true;
  assert.match($('observed-task-list').children[0].textContent,/记录 45/);
  f.click('task-history-more');const corrupt=f.commands.at(-1);
  assert.equal(corrupt.hostAck('accepted',pageHistory(26,7,b,'d'.repeat(32))),false);
  assert.equal($('observed-task-list').children.length,0);
  assert.equal($('task-history-detail').hidden,true);
  assert.match($('task-list-hint').textContent,/暂不可核对/);
  put(b);assert.match($('observed-task-list').children[0].textContent,/记录 45/);
  assert.equal(f.commands.length,4);
});
test('legacy missing cursor and malformed empty token pages never enable read; fixed three-card track unaffected by explicit older view',()=>{
  const f=fixture(),{$}=f,scope='a'.repeat(32);
  for(let n=1;n<=3;n++)f.observe(fact(n,true));
  const old=[...$('task-briefs').children];assert.equal(old.length,3);
  f.observe({phase:'idle',dshTaskHistory:pageHistory(45,26,scope)});
  f.api.openTasks();assert.equal($('task-history-more').hidden,true);
  f.click('task-history-more');assert.equal(f.commands.length,0);
  f.observe({phase:'idle',dshTaskHistory:{schema:1,scope,records:[],hasMore:true,cursor:'b'.repeat(32)}});
  assert.equal($('task-history-more').hidden,true);
  f.observe({phase:'idle',dshTaskHistory:pageHistory(45,26,scope,'b'.repeat(32))});
  f.click('task-history-more');
  f.commands.at(-1).hostAck('accepted',pageHistory(25,6,scope,'c'.repeat(32)));
  assert.deepEqual($('task-briefs').children,old);
  f.api.close();
  assert.deepEqual($('task-briefs').children,old);
  assert.equal(f.commands.length,1);
  old[0].children[1].onclick({isTrusted:true});
  assert.equal(f.commands.length,1);assert.equal($('task-briefs').children.length,2);
});

// User-facing natural summaries use the original exact Host source,
// not generic model wording or an arbitrary new execution claim.
const naturalScopeFixture=(stages,kind,task=nativeTask,turn=1,real=true,detail='')=>{
  const s=streamState(stages,turn,task);
  const terminal=['reply','failed'].includes(stages.at(-1));
  return {...s,dshTextReceiver:real?'deepseek':'local_fixture',detail,
    continuousVoice:{scope:real?'native_dsh':'native_dsh_fixture',mode:'chat',evidence:'ordered_pcm',controlAuthorized:false,
      status:terminal?'standby':'delegated_text',requested:true,sourceOpened:true,listening:true,awake:!terminal,
      remainingSeconds:60,kwsReady:true,transcript:terminal?null:'本人自然口述'},
    dshNaturalTurn:{taskId:task.taskId,revision:task.revision,turn,summary:'本人自然目标',resultKind:kind}};
};
const directDetail=text=>'DSH 文字建议 · 本轮仅 DSH 文字答复或计划，未取得公开查询回执，未操作电脑。\n'+text;
const searchDetail=(text,real=true)=>'DSH 文字建议 · DSH 模型整理（来源内容和结论仍需核对）：\n'+text+
  '\n'+(real?'DeepSeek Search API 已返回本轮公开来源':'本机合成 Search API 来源（并非实际互联网查询）')+
  '；实际查询：已获准公开查询。\n• 虚构来源 — https://example.org/source\n  真实格式的来源摘要';
const bubbleText=card=>[card.children[0].children[0].textContent,card.children[0].children[1].textContent].join(' ');
test('natural work shows one same node through all internal milestones and one genuine fixed answer with short actual text',()=>{
  const f=fixture(),{$}=f;
  const internal=['accepted','handoff','sdk_received','model_step','text_formed'];
  f.observe(naturalScopeFixture(internal.slice(0,1),'waiting'));
  const first=$('task-briefs').children[0];assert.ok(first);
  for(let n=2;n<=internal.length;n++){
    f.observe(naturalScopeFixture(internal.slice(0,n),'waiting'));f.step(40);
    assert.deepEqual($('task-briefs').children,[first]);
    assert.match(bubbleText(first),/正在处理：本人自然目标/);
    assert.doesNotMatch(bubbleText(first),/SDK|模型步骤|已交接|本窗|修订/);
  }
  assert.equal($('voice-card-text').textContent,'本人自然口述');
  const result='把周末安排成上午阅读，下午散步，晚上简单整理笔记。';
  const complete=naturalScopeFixture([...internal,'reply'],'text',nativeTask,1,true,directDetail(result));
  f.observe(complete);
  for(let i=0;i<35;i++)f.step(300);
  const fixed=$('task-briefs').children.filter(x=>x.dataset.fixed==='true');
  assert.equal(fixed.length,1);assert.equal($('task-briefs').children.length,1);
  assert.match(bubbleText(fixed[0]),/文字答复已返回：本人自然目标/);
  assert.match(bubbleText(fixed[0]),/把周末安排成上午阅读/);
  assert.doesNotMatch(bubbleText(fixed[0]),/SDK|模型步骤|本窗|修订/);
  fixed[0].children[0].onclick({isTrusted:true});
  assert.equal($('detail').textContent,complete.detail);
  assert.equal($('detail').dataset.verifiedResult,'false');
  f.click('close-panel');fixed[0].children[1].onclick({isTrusted:true});
  assert.equal($('task-briefs').children.length,0);
  assert.equal(f.commands.length,0);
});
test('first observed natural terminal does not replay unobserved internal progress; Search excerpt strips witnessed public links only',()=>{
  const f=fixture(),{$}=f;
  const stages=['accepted','handoff','sdk_received','model_step','text_formed','reply'];
  const detail=searchDetail('公开报道中的时间是1970年。[公开来源](https://example.org/source)');
  f.observe(naturalScopeFixture(stages,'search',nativeTask,1,true,detail));
  const cards=$('task-briefs').children;
  assert.equal(cards.length,1);assert.equal(cards[0].dataset.fixed,'true');
  assert.match(bubbleText(cards[0]),/已取得公开来源：本人自然目标/);
  assert.match(bubbleText(cards[0]),/结论待核对：公开报道中的时间是1970年/);
  assert.doesNotMatch(bubbleText(cards[0]),/https?:|SDK|请求|本窗|修订/);
  cards[0].children[0].onclick({isTrusted:true});
  assert.equal($('detail').textContent,detail);
  assert.equal(f.commands.length,0);
});
test('fixed natural failures and unverified Search are meaningful not success; privacy preview and old root never leak successor text',()=>{
  const f=fixture(),{$}=f;
  const stages=['accepted','handoff','sdk_received','model_step','text_formed','reply'];
  const first=naturalScopeFixture(stages,'text',nativeTask,1,true,directDetail('这是当前第一份真实格式的合成文字。'));
  f.observe(first);const old=$('task-briefs').children[0];
  assert.match(bubbleText(old),/当前第一份/);
  const secondTask={taskId:'f'.repeat(32),revision:1,paused:false};
  const second=naturalScopeFixture(stages,'search',secondTask,2,true,searchDetail('当前答案引用一个不同地址 https://example.org/unwitnessed'));
  f.observe(second);
  assert.doesNotMatch(bubbleText(old),/当前第一份|一个不同地址/);
  const newer=$('task-briefs').children[1];assert.ok(newer);
  assert.match(bubbleText(newer),/已取得公开来源.*结论仍需核对/);
  assert.doesNotMatch(bubbleText(newer),/不同地址|https?:/);
  old.children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.petView,'tasks');
  assert.doesNotMatch($('task-history-detail').textContent,/当前答案/);
  f.click('close-panel');
  const thirdTask={taskId:'a'.repeat(32),revision:1,paused:false};
  const failure=naturalScopeFixture(['accepted','handoff','failed'],'failed',thirdTask,3,true,'本次未取得完整答复。');
  f.observe(failure);const third=$('task-briefs').children[2];assert.ok(third);
  assert.match(bubbleText(third),/本次未取得答复.*可能已经发送/);
  assert.doesNotMatch(bubbleText(third),/已完成|SDK|模型步骤/);
  // Three real fixed facts stay fixed. Fourth waits; one X alone releases
  // exactly one slot, not a command or old task resurrection.
  const fourthTask={taskId:'b'.repeat(32),revision:1,paused:false};
  const unverified=naturalScopeFixture(stages,'unverified',fourthTask,4,true,searchDetail('不得采用的未经核实的说法。'));
  f.observe(unverified);assert.equal($('task-briefs').children.length,3);
  assert.deepEqual($('task-briefs').children,[old,newer,third]);
  old.children[1].onclick({isTrusted:true});
  const fourth=$('task-briefs').children.find(x=>x!==newer&&x!==third);assert.ok(fourth);
  assert.match(bubbleText(fourth),/查询结论未核实/);
  assert.doesNotMatch(bubbleText(fourth),/不得采用的未经核实的说法/);
  f.observe(first);assert.doesNotMatch(bubbleText(fourth),/当前第一份/);
  assert.equal(f.commands.length,0);
});
test('current private-looking, malformed or contradictory result is generic or absent, never a raw excerpt or a real operation claim',()=>{
  const f=fixture(),{$}=f;
  const stages=['accepted','reply'];
  const normal=naturalScopeFixture(stages,'text',nativeTask,1,true,directDetail('请勿展示密码：fictional-password'));
  f.observe(normal);
  assert.equal($('task-briefs').children.length,1);
  assert.doesNotMatch(bubbleText($('task-briefs').children[0]),/密码|fictional-password/);
  const fake=fixture();
  fake.observe({...normal,dshNaturalTurn:{...normal.dshNaturalTurn,turn:2}});
  assert.equal(fake.$('task-briefs').children.length,0);
  fake.observe({...normal,dshTextReceiver:'local_fixture'});
  assert.equal(fake.$('task-briefs').children.length,0);
  fake.observe({...normal,dshNaturalTeamFixture:true});
  assert.equal(fake.$('task-briefs').children.length,0);
  fake.observe(naturalScopeFixture(stages,'text',nativeTask,1,false,'无正常原包装的任意文字'));
  assert.match(bubbleText(fake.$('task-briefs').children[0]),/本机测试.*文字答复已返回.*本机虚构/);
  assert.doesNotMatch(bubbleText(fake.$('task-briefs').children[0]),/任意文字/);
  assert.equal(fake.commands.length,0);
});

// The original Host's abbreviation is not a full privacy filter. Refuse
// the visible half of a path/URI and leave the user's actual goal in detail.
test('natural floating goal and final excerpt reject visible local paths, non-HTTP URLs and truncated addresses',()=>{
  for(const goal of ['整理 /Users/虚构/记录','请查看很长的目录 /Us…','浏览 ft:…','查看 www.example.org','身份证相关内容','虚构路径 C:\\记录','打开 /tmp/展示','地址 \\u202e隐藏']){
    const f=fixture(),{$}=f;
    const s=naturalScopeFixture(['accepted'],'waiting');
    s.dshNaturalTurn.summary=goal.replace('\\u202e','\u202e');
    f.observe(s);const card=$('task-briefs').children[0];assert.ok(card);
    assert.match(bubbleText(card),/正在处理/);
    assert.doesNotMatch(bubbleText(card),/Users|\/Us|ft:|www|身份证|C:|\/tmp|隐藏/);
  }
  for(const answer of ['请参考 ftp://example.org/pub','请查看 ssh://sample.invalid/path','访问 www.example.org',
    '整理 /Users/虚构/记录','请看 ~/.config/example','使用 C:/fictional/profile','参考文件…/Us…']){
    const f=fixture(),{$}=f;
    f.observe(naturalScopeFixture(['accepted','reply'],'text',nativeTask,1,true,directDetail(answer)));
    const card=$('task-briefs').children[0];assert.ok(card);
    assert.match(bubbleText(card),/文字答复已返回/);
    assert.doesNotMatch(bubbleText(card),/ftp:|ssh:|www|Users|~\/|C:|\/Us/);
  }
  const f=fixture(),normal=naturalScopeFixture(['accepted','reply'],'text',nativeTask,1,true,directDetail('安排上午阅读，下午散步。'));
  f.observe(normal);assert.match(bubbleText(f.$('task-briefs').children[0]),/安排上午阅读/);
  const contradictory=fixture();delete normal.continuousVoice;
  contradictory.observe(normal);assert.equal(contradictory.$('task-briefs').children.length,0);
  assert.equal(f.commands.length+contradictory.commands.length,0);
});

// Current natural batch usage is detail-only: no automatic model calls,
// no task-history mutation or usage label in the speech/status bubbles.
function naturalBudgetState({real=false,task=nativeTask,turn=1,terminal=false,unknown=false}={}){
  const identity={taskId:task.taskId,revision:task.revision,turn};
  const s={...streamState(terminal?['accepted','handoff','model_step','reply']:['accepted'],turn,task),
    dshTextReceiver:real?'deepseek':'local_fixture',
    continuousVoice:{scope:real?'native_dsh':'native_dsh_fixture',mode:'chat',evidence:'ordered_pcm',controlAuthorized:false,
      status:terminal?'standby':'delegated_text',requested:true,sourceOpened:true,listening:true,awake:!terminal,remainingSeconds:60,
      transcript:terminal?null:'本人口述原文',naturalAcceptedTurns:1},
    dshNaturalTurn:{...identity,resultKind:terminal?'text':'waiting',summary:'本机示例'}};
  if(!unknown)s.dshNaturalBudget={...identity,service:real?'real':'fixture',model:'deepseek-flash',maxOutputTokens:1024,
    reasoning:'off',maxTurns:3,boundTurns:1,acceptedTurns:1,maxMessages:6,maxSearch:3,
    messagesAttempted:terminal?1:0,messagesValidated:terminal?1:0,searchAttempted:0,searchValidated:0};
  return s;
}
test('natural usage shows actual local reservations and validations only in explicitly opened current detail',()=>{
  const f=fixture(),{$}=f;
  const s=naturalBudgetState();
  f.observe(s);
  assert.equal($('natural-budget-detail').hidden,true);
  // Same original task detail, without another command or expanding the
  // accordion in the bubble.
  f.api.openTasks();f.click('task-list-current');
  assert.equal($('panel').dataset.petView,'detail');
  assert.equal($('natural-budget-detail').hidden,false);
  assert.match($('natural-budget-config').textContent,/本机虚构回环配置.*deepseek-flash.*1024.*关闭/);
  assert.match($('natural-budget-counts').textContent,/本批累计.*请求尝试 0\/6.*已验证回执 0.*公开搜索尝试 0\/3/);
  assert.match($('natural-budget-counts').textContent,/已接纳完整委托 1\/3/);
  assert.match($('natural-budget-counts').textContent,/不代表任务完成.*实际费用/);
  assert.doesNotMatch($('voice-card-text').textContent,/模型|回执|额度/);
  for(const card of $('task-briefs').children)assert.doesNotMatch(bubbleText(card),/已接纳完整委托|请求尝试|验证回执|deepseek-flash/);
  const before=$('task-briefs').children.length;
  const active={...s,dshNaturalBudget:{...s.dshNaturalBudget,messagesAttempted:1}};
  f.observe(active);
  assert.match($('natural-budget-counts').textContent,/模型请求尝试 1\/6， 本机已验证回执 0|模型请求尝试 1\/6，本机已验证回执 0/);
  assert.equal($('task-briefs').children.length,before);
  f.api.openTasks();assert.equal($('natural-budget-detail').hidden,true);
  assert.equal($('natural-budget-counts').textContent,'');
  f.api.openSettings();assert.equal($('natural-budget-detail').hidden,true);
  assert.equal(f.commands.length,0);
});
test('natural detail never upgrades unknown, contradictory, old scope or unverified mode to a zero usage fact',()=>{
  const f=fixture(),{$}=f;
  const s=naturalBudgetState({real:true});
  s.continuousVoice.naturalAcceptedTurns=2;s.dshNaturalBudget.acceptedTurns=2;
  f.observe(s);f.api.openTasks();f.click('task-list-current');
  assert.match($('natural-budget-config').textContent,/本次获准配置/);
  assert.match($('natural-budget-counts').textContent,/已接纳完整委托 2\/3/);
  const base=s.dshNaturalBudget;
  for(const bad of [undefined,{...base,turn:2},{...base,service:'fixture'},{...base,messagesValidated:1},
      {...base,messagesAttempted:7},{...base,boundTurns:0},{...base,token:'must-never-render'},
      {...base,acceptedTurns:1}]){
    const x={...s,dshNaturalBudget:bad};
    f.observe(x);
    assert.match($('natural-budget-config').textContent,/暂不可核对/);
    assert.equal($('natural-budget-counts').textContent,'未核对不等于零次请求。');
  }
  f.observe({...s,continuousVoice:{...s.continuousVoice,listening:false}});
  assert.equal($('natural-budget-detail').hidden,true);
  assert.equal($('natural-budget-counts').textContent,'');
  f.observe({...s,dshNaturalTeamFixture:true});assert.equal($('natural-budget-detail').hidden,true);
  f.observe(s);assert.equal($('natural-budget-detail').hidden,false);
  f.api.forgetObservation();assert.equal($('natural-budget-detail').hidden,true);
  assert.equal($('natural-budget-config').textContent,'');
  assert.equal(f.commands.length,0);
});
test('current natural budget follows exact new task detail, never a fixed old history or old scope',()=>{
  const f=fixture(),{$}=f;
  const a=naturalBudgetState({terminal:true});f.observe(a);
  for(let i=0;i<100;i++)f.step(300);
  const old=$('task-briefs').children.find(x=>x.dataset.fixed==='true');assert.ok(old);
  old.children[0].onclick({isTrusted:true});
  assert.match($('natural-budget-counts').textContent,/模型请求尝试 1\/6/);
  f.click('close-panel');
  const task={taskId:'f'.repeat(32),revision:1,paused:false};
  const b=naturalBudgetState({task,turn:2,terminal:true});b.dshNaturalBudget={...b.dshNaturalBudget,
    boundTurns:2,acceptedTurns:2,messagesAttempted:3,messagesValidated:3,searchAttempted:1,searchValidated:1};
  b.continuousVoice.naturalAcceptedTurns=2;
  f.observe(b);
  old.children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.petView,'tasks');assert.equal($('natural-budget-detail').hidden,true);
  f.click('task-list-current');assert.match($('natural-budget-counts').textContent,/模型请求尝试 3\/6/);
  f.observe({...b,dshNaturalBudget:a.dshNaturalBudget});
  assert.match($('natural-budget-config').textContent,/暂不可核对/);
  assert.equal(f.commands.length,0);
});
test('natural fixture and disabled Search use unified actual accepted budget and reject mismatched accepted counts',()=>{
  const f=fixture(),{$}=f,s=naturalBudgetState();
  s.continuousVoice.naturalAcceptedTurns=2;s.dshNaturalBudget.acceptedTurns=2;
  s.dshNaturalBudget.maxSearch=0;
  f.observe(s);f.api.openTasks();f.click('task-list-current');
  assert.match($('natural-budget-counts').textContent,/已接纳完整委托 2\/3.*未获准公开搜索/);
  const valid=s.dshNaturalBudget;
  for(const invalid of [{...valid,acceptedTurns:1},{...valid,searchAttempted:1},
    {...valid,boundTurns:3},{...valid,service:'real'}]){
    f.observe({...s,dshNaturalBudget:invalid});
    assert.match($('natural-budget-config').textContent,/暂不可核对/);
  }
  f.observe({...s,continuousVoice:{...s.continuousVoice,scope:'native_dsh_fixture',mode:'control'}});
  assert.equal($('natural-budget-detail').hidden,true);
  assert.equal(f.commands.length,0);
});

// The portrait's independent attention is a real local-source projection.
// No new Host commands or extra task bubble; caption remains actual text.
const attentionSnapshot=(awake=false,scope='local_recognition')=>{
  const natural=scope!=='local_recognition';
  return {phase:'idle',taskId:null,receiptCurrent:false,
    ...(natural?{dshTextOnly:true,dshTextReceiver:scope==='native_dsh'?'deepseek':'local_fixture'}:{}),
    voice:{available:true,active:true,stage:awake?'instruction':'wake',captureRevision:2},
    continuousVoice:{scope,mode:'chat',evidence:'ordered_pcm',controlAuthorized:false,
      requested:true,sourceOpened:true,listening:true,awake,remainingSeconds:58,kwsReady:true,
      status:awake?'listening':'standby',localFinals:0,transcript:null,
      localDiagnostic:{validFrames:40,voicedFrames:0,quietFrames:40,decodeStarted:0,decodeAccepted:0,
        segments:0,maxConsecutiveQuiet:40,onsets:0,incompleteCount:0,gatePending:false,readerStage:'ready',retireReason:null}}};
};
test('voice attention is same idle task phase but distinct real standby and awake, stable across polls',()=>{
  for(const scope of ['local_recognition','native_dsh','native_dsh_fixture']){
    const f=fixture(),{$}=f,dataset=f.doc.body.dataset;let writes=0,value;
    Object.defineProperty(dataset,'voiceAttention',{get:()=>value,set:v=>{value=v;writes++;}});
    const sleep=attentionSnapshot(false,scope),awake=attentionSnapshot(true,scope);
    f.observe(sleep);
    assert.equal(dataset.phase,'idle');assert.equal(value,'standby');
    assert.match($('small-label').textContent,/本机待命/);
    f.observe(awake);assert.equal(dataset.phase,'idle');assert.equal(value,'listening');
    assert.match($('small-label').textContent,/我在·正在聆听/);
    const n=writes;for(let i=0;i<4;i++) f.observe(awake);
    assert.equal(writes,n,'identical polls do not restart attention');
    assert.equal($('voice-card').hidden,true);
    const text='公开合成的完整语句，不添加采样计数';
    f.observe({...awake,continuousVoice:{...awake.continuousVoice,status:'local_text',localFinals:1,transcript:text}});
    assert.equal($('voice-card-text').textContent,text);
    assert.equal($('voice-card').dataset.localCaption,'true');
    assert.equal($('task-briefs').children.length,0);assert.equal(f.commands.length,0);
    f.observe(sleep);
    assert.equal(value,'standby');assert.equal($('voice-card').hidden,true);
    assert.equal($('voice-card').dataset.localCaption,'false');
    f.observe(awake);assert.equal(value,'listening');
    f.api.forgetObservation();assert.equal(value,'');assert.equal($('voice-card').hidden,true);
  }
});
test('voice attention fails dark for preparations, unknown release, different role, expiry and active task',()=>{
  const f=fixture(),base=attentionSnapshot(true,'native_dsh'),v=base.voice,r=base.continuousVoice;
  const cases=[
    {...base,voice:{...v,stage:'starting'}},
    {...base,voice:{...v,stage:'release_unknown'}},
    {...base,voice:{...v,active:false,stage:'off'}},
    {...base,voice:{...v,stage:'wake'}},
    {...base,voice:{...v,captureRevision:0}},
    {...base,continuousVoice:{...r,requested:false}},
    {...base,continuousVoice:{...r,sourceOpened:false}},
    {...base,continuousVoice:{...r,listening:false}},
    {...base,continuousVoice:{...r,awake:false}},
    {...base,continuousVoice:{...r,remainingSeconds:0}},
    {...base,continuousVoice:{...r,controlAuthorized:true}},
    {...base,continuousVoice:{...r,scope:'local_fixture',mode:'control'}},
    {...base,continuousVoice:{...r,status:'source_retired'}},
    {...base,continuousVoice:{...r,localDiagnostic:{...r.localDiagnostic,validFrames:0}}},
    {...base,continuousVoice:{...r,localDiagnostic:{...r.localDiagnostic,gatePending:true}}},
    {...base,continuousVoice:{...r,localDiagnostic:{...r.localDiagnostic,retireReason:'release_unknown'}}},
    {...base,continuousVoice:null},
    {...base,dshTextReceiver:'local_fixture'},
    {...base,phase:'acting',taskId:'actual-operation'},
    {...base,phase:'thinking'},
    {...base,phase:'awaiting_approval'},
    {...base,phase:'paused'},
    {...base,phase:'stopping'},
    {...base,phase:'error'},
    {...base,receiptCurrent:true},
    {...base,replyRefreshPending:true},
  ];
  for(const x of cases){
    f.observe(base);assert.equal(f.doc.body.dataset.voiceAttention,'listening');
    f.observe(x);assert.equal(f.doc.body.dataset.voiceAttention,'',JSON.stringify(x));
  }
  assert.equal(f.commands.length,0);
});
test('voice attention immediately darkens on exact user mute and old capture poll cannot brighten',()=>{
  const f=fixture(),s=attentionSnapshot(true);
  f.observe(s);assert.equal(f.doc.body.dataset.voiceAttention,'listening');
  f.click('voice');assert.equal(f.commands.length,1);
  assert.equal(f.commands[0].detail.kind,'voice_capture');
  assert.equal(f.commands[0].detail.enabled,false);assert.equal(f.commands[0].detail.captureRevision,2);
  assert.equal(f.doc.body.dataset.voiceAttention,'');
  f.observe(s);assert.equal(f.doc.body.dataset.voiceAttention,'');
  f.commands[0].hostAck('accepted');f.observe(s);
  assert.equal(f.doc.body.dataset.voiceAttention,'');
  f.observe({...s,voice:{...s.voice,active:false,stage:'off',captureRevision:3},
    continuousVoice:{...s.continuousVoice,awake:false,listening:false,remainingSeconds:0,status:'withdrawn'}});
  assert.equal(f.doc.body.dataset.voiceAttention,'');
});

test('confirmed natural task Stop retains actual awake-false source standby; unknown Stop does not',()=>{
  const f=fixture(),s=attentionSnapshot(true,'native_dsh'),r=s.continuousVoice;
  const text='公开合成的真实当前转写';
  f.observe({...s,phase:'thinking',continuousVoice:{...r,status:'delegated_text',transcript:text}});
  assert.equal(f.doc.body.dataset.phase,'thinking');
  assert.equal(f.doc.body.dataset.voiceAttention,'');
  assert.match(f.$('small-label').textContent,/任务进行中/);
  assert.equal(f.$('voice-card-text').textContent,text);
  assert.equal(f.$('voice-card').dataset.localCaption,'true');
  // Exact confirmed original task_stopped() returns phase done and
  // awake=false/wake only after the still-live source transitions.
  const stopped={...s,phase:'done',detail:'已撤销这项委托，已送达的请求或操作仍需核对。',
    voice:{...s.voice,stage:'wake'},continuousVoice:{...r,awake:false,status:'stopped'}};
  f.observe(stopped);
  assert.equal(f.doc.body.dataset.phase,'done');
  assert.equal(f.doc.body.dataset.voiceAttention,'standby');
  assert.match(f.$('small-label').textContent,/本机待命/);
  assert.equal(f.$('voice-card-text').textContent,'');
  f.observe({...stopped,phase:'error',voice:{...stopped.voice,stage:'release_unknown'},
    continuousVoice:{...stopped.continuousVoice,status:'stop_unconfirmed',listening:false,remainingSeconds:0}});
  assert.equal(f.doc.body.dataset.phase,'error');
  assert.equal(f.doc.body.dataset.voiceAttention,'');
  // A contradictory old open view with unconfirmed Stop is not standby.
  f.observe({...stopped,continuousVoice:{...stopped.continuousVoice,status:'stop_unconfirmed'}});
  assert.equal(f.doc.body.dataset.voiceAttention,'');
  assert.equal(f.commands.length,0);
});

test('direct ordinary source readiness and provisional caption are not wake or accepted task',()=>{
  for(const scope of ['native_dsh','native_dsh_fixture']){
    const f=fixture(),base=attentionSnapshot(true,scope),r={...base.continuousVoice,
      ...(scope==='native_dsh'?{directOrdinaryAudio:true}:{directOrdinaryAudioFixture:true}),
      remainingSeconds:25,kwsReady:false};
    const view=(data,voice=base.voice)=>f.observe({...base,voice,continuousVoice:{...r,...data}});
    const diag={...r.localDiagnostic,ordinaryCaptureBound:true};
    view({localDiagnostic:{...diag,ordinaryCaptureBound:false},transcript:'旧临时文字',transcriptKind:'partial'});
    assert.equal(f.doc.body.dataset.voiceAttention,'');
    assert.match(f.$('small-label').textContent,/待就绪/);
    assert.equal(f.$('voice-card-text').textContent,'');
    view({localDiagnostic:diag});
    assert.equal(f.doc.body.dataset.voiceAttention,'listening');
    assert.equal(f.$('small-label').textContent,'正在聆听');
    view({localDiagnostic:diag,status:'speech_onset',transcript:'虚构暂稿',transcriptKind:'partial'});
    assert.equal(f.$('small-label').textContent,'临时转写');
    assert.equal(f.$('voice-card-text').textContent,'虚构暂稿');
    assert.equal(f.doc.body.dataset.phase,'idle');
    assert.equal(f.commands.length,0);
    view({localDiagnostic:diag,status:'speech_onset',transcript:'未知字幕'});
    assert.equal(f.$('voice-card-text').textContent,'');
    view({localDiagnostic:diag,status:'delegated_text',transcript:'虚构完整句',transcriptKind:'final',localFinals:1});
    assert.equal(f.$('voice-card-text').textContent,'虚构完整句');
    view({localDiagnostic:diag,status:'stopped',awake:false},{...base.voice,stage:'wake'});
    assert.equal(f.doc.body.dataset.voiceAttention,'');
    assert.equal(f.$('small-label').textContent,'本次已停止');
    assert.equal(f.$('voice-card-text').textContent,'');
    f.observe({...base,dshTextReceiver:'unknown',continuousVoice:{...r,localDiagnostic:diag,transcriptKind:'partial',transcript:'不应显示'}});
    assert.equal(f.doc.body.dataset.voiceAttention,'');
    assert.equal(f.$('voice-card-text').textContent,'');
  }
});

test('direct ordinary retirement exposes only verified failure reasons, never a completed task',()=>{
  const f=fixture(),base=attentionSnapshot(true,'native_dsh'),r={...base.continuousVoice,
    directOrdinaryAudio:true,kwsReady:false,awake:false,listening:false,status:'source_retired',
    remainingSeconds:0,naturalAcceptedTurns:0,naturalReplies:0};
  const v={...base.voice,active:false,stage:'off',captureRevision:3};
  const diag={...r.localDiagnostic,ordinaryCaptureBound:false,retireReason:'withdrawn'};
  const observe=(d,patch={})=>f.observe({...base,voice:v,continuousVoice:{...r,...patch,localDiagnostic:{...diag,...d}}});
  for(const [d,expected] of [
    [{directLaneRetireKind:'incomplete_after_prefix',incompleteReason:'too_long'},'本句过长·未提交'],
    [{directLaneRetireKind:'new_onset_after_final'},'语音分段·未提交'],
    [{directLaneRetireKind:'new_onset_after_prefix'},'语音分段·未提交'],
    [{retireReason:'expired'},'时间已到·未提交'],
    [{retireReason:'capture_failed',captureFailureKind:'unknown'},'采音中断·未提交'],
    [{directLaneRetireKind:'private content not a reason'},'本次未完成'],
    [{directLaneRetireKind:'incomplete_after_prefix',incompleteReason:'unknown'},'本次未完成']
  ]){
    observe(d,{transcript:'不应留存的旧字幕',transcriptKind:'partial'});
    assert.equal(f.$('small-label').textContent,expected);
    assert.equal(f.doc.body.dataset.voiceAttention,'');
    assert.equal(f.$('voice-card-text').textContent,'');
  }
  observe({directLaneRetireKind:'new_onset_after_final'},{naturalAcceptedTurns:1,localFinals:1});
  assert.equal(f.$('small-label').textContent,'本次语音已结束');
  observe({},{naturalAcceptedTurns:1,naturalReplies:1,localFinals:1});
  assert.equal(f.$('small-label').textContent,'本次已答复');
  observe({},{naturalAcceptedTurns:undefined});
  assert.equal(f.$('small-label').textContent,'本次语音已结束');
  assert.equal(f.commands.length,0);
});

test('separate long direct profile shows actual 60s readiness but not listening after hard seal',()=>{
  const f=fixture(),base=attentionSnapshot(true,'native_dsh'),r={...base.continuousVoice,
    directOrdinaryAudio:true,kwsReady:false,remainingSeconds:53};
  const diag={...r.localDiagnostic,ordinaryCaptureBound:true,directProfile:'long',directFinalPublished:false};
  const show=(d,patch={})=>f.observe({...base,continuousVoice:{...r,...patch,localDiagnostic:{...diag,...d}}});
  show({directProfile:'short'});
  assert.equal(f.doc.body.dataset.voiceAttention,'');
  assert.match(f.$('small-label').textContent,/待就绪/);
  show({});
  assert.equal(f.doc.body.dataset.voiceAttention,'listening');
  assert.equal(f.$('small-label').textContent,'正在聆听');
  show({directFinalPublished:true},{status:'speech_onset'});
  assert.equal(f.doc.body.dataset.voiceAttention,'');
  assert.equal(f.$('small-label').textContent,'语音已收·处理中');
  show({directFinalPublished:true},{status:'delegated_text',transcriptKind:'final',transcript:'本次唯一完整稿'});
  assert.equal(f.$('voice-card-text').textContent,'本次唯一完整稿');
  assert.equal(f.$('small-label').textContent,'任务进行中');
  assert.equal(f.commands.length,0);
});

test('known direct capture release keeps only original task waiting and mic disabled',()=>{
  const f=fixture(),base=attentionSnapshot(true,'native_dsh'),r={...base.continuousVoice,
    directOrdinaryAudio:true,kwsReady:false,remainingSeconds:0,awake:false,listening:false,
    status:'delegated_text',localFinals:1,naturalAcceptedTurns:1,naturalReplies:0,naturalFailures:0};
  const d={...r.localDiagnostic,directProfile:'long',ordinaryCaptureBound:false,directFinalPublished:true};
  f.observe({...base,voice:{...base.voice,active:false,stage:'releasing'},
    continuousVoice:{...r,ordinaryTaskCaptureRelease:'pending',localDiagnostic:d}});
  assert.equal(f.doc.body.dataset.voiceAttention,'');
  assert.match(f.$('small-label').textContent,/关麦/);
  f.observe({...base,voice:{...base.voice,active:false,stage:'off'},
    continuousVoice:{...r,ordinaryTaskCaptureRelease:'known',localDiagnostic:d}});
  assert.equal(f.doc.body.dataset.voiceAttention,'');
  assert.equal(f.$('small-label').textContent,'麦已关·任务处理中');
  assert.equal(f.$('voice').disabled,true);
  f.observe({...base,voice:{...base.voice,active:false,stage:'off'},
    continuousVoice:{...r,ordinaryTaskCaptureRelease:'known',naturalReplies:1,localDiagnostic:d}});
  assert.equal(f.$('small-label').textContent,'本次已答复');
  assert.equal(f.commands.length,0);
});

test('actual Host stage evidence shows a separate SDK timeline only in exact opened detail',()=>{
  const f=fixture(),{$}=f;
  const a=naturalScopeFixture(['accepted','handoff'],'waiting',nativeTask,1,true,'不应复制到SDK观察的正文');
  f.observe(a);
  const timeline=$('dsh-sdk-observation'),rows=$('dsh-sdk-observation-events');
  assert.equal(timeline.hidden,true);
  f.api.openTasks();f.click('task-list-current');
  assert.equal(timeline.hidden,false);
  assert.match($('dsh-sdk-observation-scope').textContent,/已配置的官方 DSH SDK 入口.*本机任务修订 1.*本机轮次 1.*非 SDK 原始事件编号/);
  assert.deepEqual(rows.children.map(n=>n.textContent),[
    '本机已接纳委托：叩问本机记录任务；尚不是 SDK 收件。',
    '本机已交接：已写入原 DSH 私有管道；不是模型服务收件。'
  ]);
  assert.match($('dsh-sdk-observation-limit').textContent,/未观察到：官方 SDK 收件、模型步骤、公开文字/);
  assert.doesNotMatch(rows.children.map(n=>n.textContent).join(' '),/不应复制|模型步骤已开始|密码/);
  timeline.open=true;
  const b=naturalScopeFixture(['accepted','handoff','sdk_received','model_step'],'waiting');
  f.observe(b);
  assert.equal(timeline.open,true);assert.equal(rows.children.length,4);
  assert.match(rows.children[2].textContent,/官方 SDK 已收件/);
  assert.match(rows.children[3].textContent,/实际 SDK 步骤.*不证明外部请求已送达/);
  assert.match($('dsh-sdk-observation-limit').textContent,/当前未观察到：公开文字/);
  const saved=rows.children.slice();f.observe(b);assert.deepEqual(rows.children,saved);
  const terminal=naturalScopeFixture(['accepted','handoff','sdk_received','model_step','failed'],'failed');
  f.observe(terminal);
  assert.match($('dsh-sdk-observation-title').textContent,/未取得完整答复/);
  assert.match(rows.children.at(-1).textContent,/不自动重试/);
  assert.doesNotMatch(rows.children.map(n=>n.textContent).join(' '),/本机核对答复已返回/);
  for(const card of $('task-briefs').children)
    assert.doesNotMatch(bubbleText(card),/官方 SDK 已收件|私有管道|SDK 原始事件编号/);
  assert.equal(f.commands.length,0);
  f.api.openTasks();assert.equal(timeline.hidden,true);assert.equal(rows.children.length,0);
  f.api.openSettings();assert.equal(timeline.hidden,true);
});

test('SDK observation rejects stale mismatched, regressive, invalid or disconnected facts without inventing stages',()=>{
  const f=fixture(),{$}=f;
  const s=naturalScopeFixture(['accepted','handoff','sdk_received','model_step','text_formed','reply'],'text',nativeTask,1,false,directDetail('合成结果'));
  f.observe(s);f.api.openTasks();f.click('task-list-current');
  const panel=$('dsh-sdk-observation'),rows=$('dsh-sdk-observation-events');
  assert.equal(panel.hidden,false);
  assert.match($('dsh-sdk-observation-scope').textContent,/本机虚构回环/);
  assert.match(rows.children[4].textContent,/公开文字/);
  assert.match(rows.children[5].textContent,/真实本轮文字结果/);
  f.observe({...s,dshTextReceiver:'deepseek'});assert.equal(panel.hidden,true);
  f.observe(s);assert.equal(panel.hidden,false);
  // Exact earlier same-turn stage or late prior revision cannot replace a
  // fixed real terminal observation with an apparently current timeline.
  f.observe(naturalScopeFixture(['accepted','handoff'],'waiting',nativeTask,1,false));
  assert.equal(panel.hidden,true);assert.equal(rows.children.length,0);
  f.observe(s);assert.equal(panel.hidden,false);
  f.observe({...s,replyRefreshPending:true});assert.equal(panel.hidden,true);
  f.observe(s);assert.equal(panel.hidden,false);
  const task={taskId:'f'.repeat(32),revision:1,paused:false};
  const newer=naturalScopeFixture(['accepted'],'waiting',task,2,false);
  f.observe(newer);assert.equal(panel.hidden,true); // original selected old detail stays scoped
  f.api.openTasks();f.click('task-list-current');assert.equal(panel.hidden,false);
  assert.match($('dsh-sdk-observation-scope').textContent,/本机轮次 2/);
  f.observe(s);assert.equal(panel.hidden,true);
  f.observe(newer);assert.equal(panel.hidden,false);
  f.observe({...newer,dshTextTurn:{...newer.dshTextTurn,events:[{sequence:1,stage:'accepted',secret:'MUST-NOT-SHOW'}]}});
  assert.equal(panel.hidden,true);assert.equal(rows.children.length,0);
  f.observe({...newer,dshTextReceiver:'unknown'});assert.equal(panel.hidden,true);
  f.observe(newer);assert.equal(panel.hidden,false);
  f.api.forgetObservation();assert.equal(panel.hidden,true);assert.equal(rows.children.length,0);
  assert.equal($('dsh-sdk-observation-scope').textContent,'');
  assert.equal(f.commands.length,0);
});

test('exact local Stop immediately hides SDK observer, late same-task snapshot does not revive it',()=>{
  const f=fixture(),{$}=f,s=naturalScopeFixture(['accepted','handoff','sdk_received','model_step'],'waiting');
  f.observe(s);f.api.openTasks();f.click('task-list-current');
  const p=$('dsh-sdk-observation');assert.equal(p.hidden,false);
  f.click('stop');assert.equal(f.commands.length,1);assert.equal(f.commands[0].detail.kind,'dsh_stop');
  assert.equal(p.hidden,true);
  f.observe(s);assert.equal(p.hidden,true); // an early poll or unconfirmed Stop is not live evidence
  f.commands[0].hostAck('accepted');
  f.observe(s);assert.equal(p.hidden,true);
  const next={...nativeTask,revision:2};
  const b=naturalScopeFixture(['accepted'],'waiting',next,2);
  f.observe(b);f.api.openTasks();f.click('task-list-current');
  assert.equal(p.hidden,false);assert.match($('dsh-sdk-observation-scope').textContent,/修订 2/);
  assert.equal(f.commands.length,1);
});

test('normal released direct task keeps exact original SDK and model receipt detail without reviving microphone',()=>{
  const f=fixture(),{$}=f,s=naturalBudgetState({real:true});
  s.dshTextTurn.events=['accepted','handoff','sdk_received','model_step'].map((stage,i)=>({sequence:i+1,stage}));
  const d={directProfile:'long',retireReason:'complete_released',directLaneRetireKind:'normal_release',
    directFinalPublished:true,directFinalTaken:true,ordinaryCaptureBound:false};
  s.continuousVoice={...s.continuousVoice,directOrdinaryAudio:true,kwsReady:false,ordinaryTaskCaptureRelease:'known',
    listening:false,awake:false,remainingSeconds:0,localDiagnostic:d};
  s.voice={available:true,active:false,stage:'off',captureRevision:2};
  s.dshNaturalBudget={...s.dshNaturalBudget,maxTurns:1,maxMessages:2,maxSearch:0,messagesAttempted:1,messagesValidated:0};
  f.observe(s);f.api.openTasks();f.click('task-list-current');
  assert.equal($('dsh-sdk-observation').hidden,false);
  assert.match($('dsh-sdk-observation-title').textContent,/官方 SDK 开始模型步骤/);
  assert.equal($('natural-budget-detail').hidden,false);
  assert.match($('natural-budget-counts').textContent,/模型请求尝试 1\/2.*已验证回执 0/);
  assert.equal($('voice').disabled,true);
  assert.equal(f.doc.body.dataset.voiceAttention,'');
  for(const x of [
    {...s,voice:{...s.voice,active:true,stage:'release_unknown'}},
    {...s,continuousVoice:{...s.continuousVoice,ordinaryTaskCaptureRelease:'pending'}},
    {...s,continuousVoice:{...s.continuousVoice,directOrdinaryAudio:false}},
    {...s,continuousVoice:{...s.continuousVoice,status:'withdrawn'}},
    {...s,continuousVoice:{...s.continuousVoice,localDiagnostic:{...d,ordinaryCaptureBound:true}}},
    {...s,continuousVoice:{...s.continuousVoice,localDiagnostic:{...d,directFinalTaken:false}}}]) {
    f.observe(x);assert.equal($('natural-budget-detail').hidden,true);
    assert.equal($('natural-budget-counts').textContent,'');
  }
  f.observe({...s,dshNaturalBudget:{...s.dshNaturalBudget,turn:2}});
  assert.match($('natural-budget-config').textContent,/暂不可核对/);
  assert.equal($('natural-budget-counts').textContent,'未核对不等于零次请求。');
  f.observe(s);assert.equal($('natural-budget-detail').hidden,false);
  f.click('stop');assert.equal(f.commands.length,1);
  assert.equal($('natural-budget-detail').hidden,true);
  f.observe(s);assert.equal($('natural-budget-detail').hidden,true);
  f.commands[0].hostAck('accepted');
  f.api.forgetObservation();assert.equal($('natural-budget-detail').hidden,true);
  assert.equal($('dsh-sdk-observation').hidden,true);
  assert.equal(f.commands.length,1);
});

// Actual paired Desktop has the existing ordinary real text receiver,
// exact original Host turn, no natural/team or preview mode. These rows
// are synthetic DOM proof, not a provider or a physical visual acceptance.
function plainOfficialState(events,answer='事件视界是连光也无法从内部逃脱的边界。',turn=1,task=nativeTask){
  const s=streamState(events,turn,task);
  s.dshTextReceiver='deepseek';
  s.detail=events.at(-1)==='reply'?'DSH 文字建议 · '+answer:
    events.at(-1)==='failed'?'DSH 未返回完整建议。':'正在等待 DSH 文字建议，可撤回本轮显示。';
  return s;
}
test('real ordinary typed completion displays literal answer and tiny X without legacy detail',()=>{
  const f=fixture(),{$}=f,parent=$('task-briefs');
  f.observe(plainOfficialState(['accepted','handoff','sdk_received','model_step']));
  assert.equal($('panel').hidden,true);assert.equal(parent.children.length,1);
  const first=parent.children[0];
  assert.equal(first.dataset.contentOnly,'true');assert.equal(first.dataset.fixed,'false');
  assert.equal(first.children[0].children[0].textContent,'');
  assert.equal(first.children[0].children[1].textContent,'正在准备答复…');
  f.observe(plainOfficialState(['accepted','handoff','sdk_received','model_step','text_formed','reply']));
  // A real current terminal is not queued behind its own obsolete
  // preparation bubble or an eight-second display clock.
  const completed=parent.children.find(c=>c.dataset.fixed==='true');assert.ok(completed);
  assert.equal(parent.children.length,1);
  assert.ok(parent.children.length<=3);
  assert.equal(completed.children[0].children[0].textContent,'');
  assert.equal(completed.children[0].children[1].textContent,'事件视界是连光也无法从内部逃脱的边界。');
  assert.equal(completed.children[0].onclick,undefined);
  assert.equal(completed.children[1].textContent,'×');
  assert.equal($('dsh-sdk-observation').hidden,true);
  assert.equal($('panel').hidden,true);
  f.api.open();assert.equal($('panel').hidden,true);
  f.click('summon');f.click('pet-tasks');assert.equal($('panel').hidden,true);
  assert.equal($('pet-task-count').textContent,'');assert.equal($('pet-tasks').hidden,true);
  assert.equal(f.commands.length,0);
  f.api.openSettings();assert.equal($('panel').dataset.petView,'settings');
  f.click('appearance-done');assert.equal($('panel').hidden,true);
  f.click('pet-keyboard');assert.equal($('panel').dataset.petView,'keyboard');
  assert.equal($('keyboard-detail').hidden,true);assert.equal($('keyboard-close').hidden,true);
  f.click('pet-keyboard');assert.equal($('panel').hidden,true);
  completed.children[1].onclick({isTrusted:true});
  assert.ok(!parent.children.includes(completed));assert.equal(f.commands.length,0);
  // Dismissal can never be interpreted as a task command or a replay request.
  f.observe(plainOfficialState(['accepted','handoff','sdk_received','model_step','text_formed','reply']));
  assert.ok(!parent.children.some(c=>c.dataset.fixed==='true'));assert.equal(f.commands.length,0);
});
test('real final after first poll is one fixed content bubble, without source wrapper or technical panel',()=>{
  const f=fixture(),{$}=f,parent=$('task-briefs');
  f.observe(plainOfficialState(['accepted','handoff','sdk_received','model_step','text_formed','reply'],
    '**事件视界**是不可返回的边界。'));
  assert.equal(parent.children.length,1);
  assert.equal(parent.children[0].dataset.fixed,'true');
  assert.equal(parent.children[0].children[0].children[1].textContent,'事件视界是不可返回的边界。');
  assert.equal($('panel').hidden,true);assert.equal(f.commands.length,0);
  assert.doesNotMatch(bubbleText(parent.children[0]),/DSH|核对|建议|SDK/);
  f.step(20000);assert.equal(parent.children.length,1);
});
test('actual original joint text terminal appears before memory ready with no stale progress or unsafe suffix',()=>{
  const f=fixture(),{$}=f,parent=$('task-briefs'),j={phase:'text',reason:null,textAvailable:false,voiceAvailable:false,voiceState:'waiting_voice'};
  const waiting={...plainOfficialState(['accepted']),officialTextPreview:{available:false},officialJointPreview:j,
    officialJointMemory:{state:'waiting_owner',available:false}};
  f.observe(waiting);assert.equal(parent.children.length,1);
  const complete={...plainOfficialState(['accepted','handoff','sdk_received','model_step','text_formed','reply'],
    '这是一条可显示的虚构回答。其后参考 https://example.invalid/fictional'),officialTextPreview:{available:false},
    officialJointPreview:j,officialJointMemory:{state:'ready_remember',available:true}};
  f.observe(complete);assert.equal(parent.children.length,1);assert.equal(parent.children[0].dataset.fixed,'true');
  assert.equal(parent.children[0].children[0].children[1].textContent,'这是一条可显示的虚构回答。');
  assert.doesNotMatch(bubbleText(parent.children[0]),/已收到你的问题|https|example/);
  assert.equal(f.commands.length,0);
  f.observe(complete);assert.equal(parent.children.length,1);
  parent.children[0].children[1].onclick({isTrusted:true});f.observe(complete);
  assert.equal(parent.children.length,0);assert.equal(f.commands.length,0);
});
test('actual idle joint dock has a real status before any click, and disconnect removes standby claim',()=>{
  const f=fixture(),{$}=f;
  const s={phase:'idle',taskId:null,dshTask:null,receiptCurrent:false,dshTextOnly:true,dshTextReceiver:'deepseek',
    officialWorkbench:{available:true},officialTextPreview:{available:true},
    officialJointPreview:{phase:'text',reason:null,textAvailable:true,voiceAvailable:false,voiceState:'waiting_text'},
    officialJointMemory:{state:'waiting_owner',available:false},voice:{available:false,active:false,stage:'off'}};
  f.observe(s);assert.equal($('pet-quickbar').dataset.open,'false');
  assert.equal(f.doc.body.dataset.plainVoiceStatus,'true');assert.equal($('small-label').textContent,'待命');
  f.api.forgetObservation();assert.equal($('small-label').textContent,'连接待确认');
  assert.equal(f.commands.length,0);
});
test('real content bubble is exact-current only; private result and stale receipt never leak',()=>{
  const f=fixture(),{$}=f,parent=$('task-briefs');
  f.observe(plainOfficialState(['accepted','reply'],'密码 fictional-password'));
  assert.equal(parent.children.length,1);
  assert.equal(parent.children[0].children[0].children[1].textContent,'答复已完成。');
  assert.doesNotMatch(bubbleText(parent.children[0]),/密码|fictional/);
  const other=fixture(),s=plainOfficialState(['accepted','reply'],'合成答复从此显示。');
  s.dshTextTurn={...s.dshTextTurn,taskId:'f'.repeat(32)};
  other.observe(s);assert.equal(other.$('task-briefs').children.length,0);
  const exact=plainOfficialState(['accepted','reply'],'真实形状的合成答复。');
  other.observe(exact);assert.match(bubbleText(other.$('task-briefs').children[0]),/合成答复/);
  other.observe({...exact,replyRefreshPending:true,detail:'私有另一个旧结果'});
  assert.doesNotMatch(bubbleText(other.$('task-briefs').children[0]),/合成答复|私有另一个/);
  assert.equal(f.commands.length+other.commands.length,0);
});
test('content-only bubble styles retain same track, wrap body and shrink only visible X',()=>{
  const css=read('pet-interaction.css');
  assert.match(css,/\.pet-brief\[data-content-only=true\] \.pet-brief-title\{display:none\}/);
  assert.match(css,/data-content-only=true\] \.pet-brief-summary\{[\s\S]*?-webkit-line-clamp:4/);
  assert.match(css,/data-content-only=true\] \.pet-brief-x\{width:24px/);
  assert.match(css,/#task-briefs\{--brief-height:50px/);
});

test('compact real controls keep original accessible targets and single native typed submission',()=>{
  const f=fixture(),{$}=f;
  const mode={...nativeMode,dshTextReceiver:'deepseek'};
  f.observe(mode);f.click('summon');assert.equal(f.doc.body.dataset.plainRealText,'true');
  assert.equal($('pet-keyboard').hidden,false);assert.equal($('voice').hidden,false);assert.equal($('pet-tasks').hidden,true);
  assert.equal($('pet-quickbar').dataset.open,'true');
  assert.equal($('pet-keyboard').getAttribute('aria-label'),'键盘输入');
  f.click('pet-keyboard');assert.equal($('panel').dataset.petView,'keyboard');
  assert.equal($('keyboard-detail').hidden,true);assert.equal($('keyboard-close').hidden,true);
  $('message').value='DSH 合成短文字';
  $('message').listeners.input();
  $('composer').onsubmit({preventDefault(){},isTrusted:true});
  assert.equal(f.commands.length,1);
  assert.equal(f.commands[0].detail.kind,'text');assert.equal(f.commands[0].detail.text,'DSH 合成短文字');
  const css=read('pet-interaction.css');
  assert.match(css,/plain-real-text=true\] #pet-quickbar button:not\(\[hidden\]\)\{\s*width:28px;height:26px/);
  assert.match(css,/#pet-quickbar\[data-open=true\]\{[^}]*height:28px/);
  assert.match(css,/plain-real-text=true\] #pet-shortcuts button > span\{display:none!important\}/);
  assert.match(css,/plain-real-text=true\] #panel\[data-pet-view=keyboard\] \.input-line\{\s*height:36px/);
  assert.match(css,/plain-real-text=true\] #panel\[data-pet-view=keyboard\] #send\{\s*width:26px;height:26px/);
});
test('official workbench is no longer a ball shortcut, even with actual focus capability',()=>{
  const f=fixture(),{$}=f,mode={...nativeMode,dshTextReceiver:'deepseek'};
  for(const forged of [{available:true,extra:true},{available:'yes'},null]){
    f.observe({...mode,officialWorkbench:forged});f.click('summon');f.click('pet-tasks');
    assert.equal(f.commands.length,0);
  }
  f.observe({...mode,officialWorkbench:{available:true}});
  $('pet-tasks').onclick({isTrusted:false});assert.equal(f.commands.length,0);
  $('pet-tasks').onclick({isTrusted:true});
  assert.equal(f.commands.length,0);
  assert.equal($('pet-tasks').hidden,true);
  assert.equal($('panel').hidden,true);
  assert.doesNotMatch($('notice').textContent,/工作台/);
});
test('explicit read-only actual-result replay is visibly disclosed and never enables workbench command',()=>{
  const f=fixture(),s=plainOfficialState(['accepted','handoff','sdk_received','model_step','text_formed','reply']);
  f.observe({...s,officialReplyVisualReplay:true});
  assert.equal(f.doc.body.dataset.officialReplyVisualReplay,'true');
  assert.equal(f.$('small-label').textContent,'本轮结果预览');
  for(const id of ['pet-keyboard','voice','pet-tasks'])assert.equal(f.$(id).hidden,true,id);
  f.click('summon');for(const id of ['pet-keyboard','voice'])assert.equal(f.$(id).hidden,false,id);
  assert.equal(f.$('pet-tasks').hidden,true);
  f.click('summon');for(const id of ['pet-keyboard','voice','pet-tasks'])assert.equal(f.$(id).hidden,true,id);
  f.click('summon');f.click('pet-tasks');assert.equal(f.commands.length,0);
});

test('plain real material uses original pearl relief, alpha tint and dark ink with small glass beads',()=>{
  const css=read('pet-interaction.css'),start=css.indexOf('/* Reference 19 / 16 / 17:');
  assert.ok(start>=0);
  const shell=css.slice(start);
  assert.doesNotMatch(shell,/#171410|#302417|#f6e3b9|#e7ce99/);
  assert.match(shell,/--content-glass-ink:#29262b/);
  assert.match(shell,/--content-glass-tint:clamp\(\.42,var\(--pearl-opacity,\.32\),\.94\)/);
  assert.match(shell,/background-image:var\(--pearl-glass\)/);
  assert.match(shell,/background-color:rgb\(var\(--content-glass-palette\) \/ var\(--content-glass-tint\)\)/);
  assert.match(shell,/box-shadow:var\(--content-glass-relief\)/);
  assert.match(shell,/#pet-quickbar\[data-open=true\]\{[^}]*border-radius:14px/);
  assert.match(css,/data-content-only=true\] \.pet-brief-summary\{[^}]*line-height:22px;font-size:15px/);
  assert.match(shell,/#panel\[data-pet-view=keyboard\]::before,[\s\S]*?::after\{display:none\}/);
  assert.match(shell,/#panel\[data-pet-view=keyboard\] #composer \.input-line/);
  assert.match(shell,/\[data-plain-real-text=true\]\[data-official-reply-visual-replay=true\] #pet-shortcuts #stop\{display:none!important\}/);
  assert.equal(shell.split('\n').filter(line=>/#stop\{[^}]*display:none/.test(line)).length,1);
  assert.match(shell,/@media\(prefers-reduced-transparency:reduce\)/);
  assert.match(shell,/@media\(forced-colors:active\)/);
});

test('content cards reserve actual differing heights with one track, three fixed max and safe viewport reflow',()=>{
  const f=fixture(),parent=f.$('task-briefs'),terminal=['accepted','handoff','sdk_received','model_step','text_formed','reply'];
  const short='短答复。',long='这是虚构的材料测试，用来核对实际轨道中长句的文字排版与空间，并检查不同高度的气泡不会彼此遮挡。';
  for(let n=1;n<=4;n++){
    f.observe(plainOfficialState(terminal,n%2?long:short,n,{...nativeTask,taskId:String(n).repeat(32)}));
  }
  assert.equal(parent.dataset.variableCards,'true');
  assert.equal(parent.children.length,3);assert.equal(f.doc.body.children.length,0,'size probe removed synchronously');
  function fit(rail,gap){
    const items=parent.children.slice().sort((a,b)=>rise(a)-rise(b));
    for(let j=0;j<items.length;j++){
      const h=items[j].getBoundingClientRect().height;
      assert.ok(rise(items[j])+h<=rail+.03);
      if(j)assert.ok(rise(items[j])-rise(items[j-1])>=items[j-1].getBoundingClientRect().height+gap-.03);
    }
  }
  // Older exact results may become the shorter honest historical label.
  fit(340,8);const last=parent.children.at(-1);
  assert.equal(last.dataset.fixed,'true');f.step(20000);assert.ok(parent.children.includes(last));
  f.resize(260,340);fit(228,6);
  parent.children[0].children[1].onclick({isTrusted:true});
  assert.equal(parent.children.length,3);fit(228,6);assert.equal(f.commands.length,0);
  const css=read('pet-interaction.css');
  assert.match(css,/#task-briefs\[data-variable-cards=true\]\{[^}]*width:min\(286px,calc\(100vw - 28px\)\)/);
  assert.match(css,/\.pet-brief\[data-content-only=true\]\{[^}]*width:max-content;max-width:min\(280px,calc\(100vw - 28px\)\);height:auto/);
  assert.match(css,/data-content-only=true\] \.pet-brief-x\{[^}]*position:absolute;right:3px;top:3px/);
});
test('current long literal result follows any older temporary card, fits the rail and does not get cut to a label',()=>{
  const f=fixture(),p=f.$('task-briefs'),working=['accepted','handoff','sdk_received','model_step'];
  const long='虚构的较长答复是一段用于测试中文字排版的句子，应该在真实原生气泡空间内完全可读，而且不能重叠其他通知。';
  f.observe(plainOfficialState(working));f.step(1600);
  f.observe(plainOfficialState([...working,'text_formed','reply'],long));
  for(let i=0;i<15&&!p.children.some(c=>c.dataset.fixed==='true');i++)f.step(400);
  const result=p.children.find(c=>c.dataset.fixed==='true');assert.ok(result);
  assert.equal(result.children[0].children[1].textContent,long);
  assert.ok(result.getBoundingClientRect().height>=84);
  const rows=p.children.slice().sort((a,b)=>rise(a)-rise(b));
  for(let j=1;j<rows.length;j++)assert.ok(rise(rows[j])-rise(rows[j-1])>=rows[j-1].getBoundingClientRect().height+8-.03);
  assert.equal(f.commands.length,0);
});
test('real short editor has neutral placeholder, disabled empty send and clears only an old optional mic hint',()=>{
  const f=fixture(),{$}=f,mode={...nativeMode,dshTextReceiver:'deepseek',voice:{available:false,active:false,stage:'off',hint:'本机语音未配置，麦克风未开启。'}};
  f.observe(mode);f.click('summon');f.click('voice');assert.equal($('voice-card').hidden,false);
  f.click('pet-keyboard');assert.equal($('voice-card').hidden,true);
  assert.equal($('message').attrs.placeholder,'输入内容');assert.equal($('send').disabled,true);
  $('message').value='  ';$('message').listeners.input();assert.equal($('send').disabled,true);
  $('message').value='虚构文字';$('message').listeners.input();assert.equal($('send').disabled,false);
  f.observe(mode);assert.equal($('voice-card').hidden,true);
  f.click('voice');assert.equal($('voice-card').hidden,false,'explicit mic click remains visible inside editor');
  assert.equal(f.commands.length,0);
  const html=read('index.html'),css=read('pet-interaction.css');
  assert.match(html,/class="send-up" d="M9 14V4m-4 4 4-4 4 4"/);
  assert.match(css,/#send\{[^}]*display:grid;place-items:center;[^}]*background:transparent!important;border:0/);
  assert.match(css,/#send:disabled\{color:#706d71/);
});

test('official cosmetic cache updates only existing appearance and never sends commands or writes local prefs',()=>{
  const f=fixture(),{$}=f,body=f.doc.body
  const appearance={translucency:80,intensity:125,reduce:true,follow:false};
  f.observe({phase:'idle',officialAppearance:appearance});
  assert.equal(body.dataset.appearanceIntensity,'125');
  assert.equal(body.dataset.appearanceReduce,'true');
  assert.equal(body.dataset.appearanceFollow,'false');
  assert.equal(body.style.getPropertyValue('--pearl-opacity'),String(.94-.87*80/100));
  assert.equal($('appearance-intensity').disabled,true);
  assert.equal($('appearance-reset').disabled,true);
  assert.equal(f.storedAppearance(),undefined);
  f.api.openSettings();f.click('appearance-reset');
  assert.equal(body.dataset.appearanceIntensity,'125');
  f.observe({phase:'idle',officialAppearance:{...appearance,intensity:999,mic:true}});
  assert.equal(body.dataset.appearanceIntensity,'125');
  assert.equal($('appearance-reset').disabled,false);
  f.observe({phase:'idle'});
  assert.equal(body.dataset.appearanceIntensity,'125');
  assert.equal(f.commands.length,0);
  assert.equal(f.storedAppearance(),undefined);
  const newer={translucency:35,intensity:80,reduce:false,follow:true};
  f.observe({phase:'idle',officialAppearance:newer});
  assert.equal(body.dataset.appearanceIntensity,'80');
  assert.equal(body.dataset.appearanceReduce,'false');
  assert.equal(body.dataset.appearanceFollow,'true');
  assert.equal(f.commands.length,0);
});

test('explicit one official native text preview submits arbitrary user text once and keeps real result visible',()=>{
  const f=fixture(),{$}=f,mode={...nativeMode,dshTextReceiver:'deepseek',officialTextPreview:{available:true}};
  f.observe(mode);f.click('summon');f.click('pet-keyboard');
  const goal='一个完全虚构的普通问题';
  $('message').value=goal;$('message').listeners.input();
  assert.equal($('send').disabled,false);assert.equal($('message').attrs.placeholder,'输入内容');
  $('composer').onsubmit({preventDefault(){},isTrusted:true});
  assert.equal(f.commands.length,1);assert.deepEqual({...f.commands[0].detail},{kind:'text',text:goal});
  f.commands[0].hostAck('accepted',turnAck());
  const stages=['accepted','handoff','sdk_received','model_step'];
  f.observe({...plainOfficialState(stages),officialTextPreview:{available:false}});
  assert.equal($('panel').hidden,true);
  f.observe({...plainOfficialState([...stages,'text_formed','reply'],'合成的最终答复。'),officialTextPreview:{available:false}});
  for(let i=0;i<15&&!$('task-briefs').children.some(c=>c.dataset.fixed==='true');i++)f.step(800);
  const reply=$('task-briefs').children.find(c=>c.dataset.fixed==='true');assert.ok(reply);
  assert.equal(reply.children[0].children[1].textContent,'合成的最终答复。');
  f.click('summon');f.click('pet-keyboard');
  $('message').value='另一个虚构文字';$('message').listeners.input();
  assert.equal($('send').disabled,true);
  assert.equal($('message').attrs.placeholder,'本轮试验已使用');
  $('composer').onsubmit({preventDefault(){},isTrusted:true});
  // Reordered stale poll cannot revive the consumed local allowance.
  f.observe({...plainOfficialState([...stages,'text_formed','reply'],'合成的最终答复。'),officialTextPreview:{available:true}});
  assert.equal($('send').disabled,true);assert.equal(f.commands.length,1);
});

function plainOfficialVoiceState(events,answer='这是虚构的自然语言回答，用于核对原语音路径的正文显示，不应该再拼接任务标题或技术回执。'){
  const s=plainOfficialState(events,answer),terminal=events.at(-1)==='reply';
  s.officialWorkbench={available:true};
  s.continuousVoice={scope:'native_dsh',mode:'chat',evidence:'ordered_pcm',controlAuthorized:false,
    directOrdinaryAudio:true,kwsReady:false,requested:true,sourceOpened:true,listening:false,awake:false,
    status:terminal?'reply':'delegated_text',remainingSeconds:0,ordinaryTaskCaptureRelease:'known',
    naturalAcceptedTurns:1,naturalReplies:terminal?1:0,naturalFailures:0,localFinals:1,
    localDiagnostic:{directProfile:'long',retireReason:'complete_released',directLaneRetireKind:'normal_release',
      directFinalPublished:true,directFinalTaken:true,ordinaryCaptureBound:false}};
  s.voice={available:true,active:false,stage:'off',captureRevision:3,hint:'麦克风已关闭。'};
  s.dshNaturalTurn={taskId:s.dshTextTurn.taskId,revision:s.dshTextTurn.revision,turn:s.dshTextTurn.turn,
    resultKind:terminal?'text':'waiting',summary:'虚构语音委托目标！'};
  return s;
}
test('real ordinary typed and speech show once-only actual preparation after the first brief fades',()=>{
  const before=['accepted','handoff','sdk_received'],during=[...before,'model_step'];
  for(const shape of [plainOfficialState,plainOfficialVoiceState]){
    const f=fixture(),parent=f.$('task-briefs');
    f.observe(shape(['accepted']));
    assert.equal(parent.children.length,1);
    assert.match(bubbleText(parent.children[0]),/正在处理你的问题/);
    f.observe(shape(before));assert.equal(parent.children.length,1);
    f.step(9000);assert.equal(parent.children.length,0);
    // A real, newer phase: never a timer-generated progress notification.
    f.observe(shape(during));assert.equal(parent.children.length,1);
    const preparation=parent.children[0];
    assert.equal(preparation.children[0].children[1].textContent,'正在准备答复…');
    assert.equal(preparation.dataset.fixed,'false');
    for(let i=0;i<4;i++)f.observe(shape(during));
    assert.equal(parent.children.length,1);assert.equal(parent.children[0],preparation);
    assert.doesNotMatch(bubbleText(preparation),/DSH|SDK|模型|远端|执行/);
    preparation.children[1].onclick({isTrusted:true});
    f.observe(shape(during));assert.equal(parent.children.length,0);
    f.observe(shape([...during,'text_formed','reply'],'这是一条虚构的完整答复。'));
    assert.equal(parent.children.length,1);
    assert.equal(parent.children[0].dataset.fixed,'true');
    assert.equal(parent.children[0].children[0].children[1].textContent,'这是一条虚构的完整答复。');
    assert.equal(f.commands.length,0);
  }
});
test('preparation notice is not replayed by stale phases, changed revisions or local Stop',()=>{
  const before=['accepted','handoff','sdk_received'],during=[...before,'model_step'];
  const body=(f)=>f.$('task-briefs').children.map(bubbleText).join(' ');
  const late=fixture();
  late.observe(plainOfficialState(during));
  assert.equal(late.$('task-briefs').children.length,1);
  assert.match(body(late),/正在准备答复/);
  late.observe(plainOfficialState(before));
  // Shorter cumulative old snapshot cannot create another live phase.
  assert.equal(late.$('task-briefs').children.length,1);
  assert.doesNotMatch(body(late),/正在准备答复|正在处理你的问题/);
  late.observe(plainOfficialState(during));
  assert.equal(late.$('task-briefs').children.length,1);
  late.step(9000);assert.equal(late.$('task-briefs').children.length,0);
  late.observe(plainOfficialState(during));assert.equal(late.$('task-briefs').children.length,0);
  const incomplete=fixture();
  incomplete.observe(plainOfficialState(['accepted','model_step']));
  assert.match(body(incomplete),/正在处理你的问题/);
  assert.doesNotMatch(body(incomplete),/正在准备答复/);
  const changed=fixture(),newer={...nativeTask,revision:2};
  changed.observe(plainOfficialState(before));
  changed.observe(plainOfficialState(before,'',2,newer));
  changed.observe(plainOfficialState(during));
  for(let i=0;i<5;i++)changed.step(1000);
  assert.doesNotMatch(body(changed),/正在准备答复|已开始准备答复/);
  assert.equal(changed.commands.length,0);
  const failed=fixture();
  failed.observe(plainOfficialState([...during,'failed']));
  assert.equal(failed.$('task-briefs').children.length,1);
  assert.equal(failed.$('task-briefs').children[0].dataset.fixed,'true');
  assert.match(body(failed),/没有取得完整答复，可能已发送/);
  assert.doesNotMatch(body(failed),/正在准备答复|SDK/);
  assert.equal(failed.commands.length,0);
  const stopped=fixture();
  stopped.observe(plainOfficialState(before));stopped.click('stop');
  assert.equal(stopped.commands.length,1);assert.equal(stopped.commands[0].detail.kind,'dsh_stop');
  stopped.observe(plainOfficialState(during));for(let i=0;i<4;i++)stopped.step(1000);
  assert.doesNotMatch(body(stopped),/正在准备答复|已开始准备答复/);
  stopped.commands[0].hostAck('unknown');
  stopped.observe(plainOfficialState(during));
  assert.doesNotMatch(body(stopped),/正在准备答复|已开始准备答复/);
  assert.equal(stopped.commands.length,1);
  const voice=fixture();voice.observe(plainOfficialVoiceState(during));
  assert.match(body(voice),/正在准备答复/);
  voice.click('stop');assert.equal(voice.commands.length,1);
  assert.doesNotMatch(body(voice),/正在准备答复/);
  voice.commands[0].hostAck('unknown');
  voice.observe(plainOfficialVoiceState(during));
  assert.doesNotMatch(body(voice),/正在准备答复/);
});
test('actual official voice shape uses content-only literal reply, no goal heading, redundant chip or terminal Stop',()=>{
  const f=fixture(),{$}=f,b=$('task-briefs');
  const working=['accepted','handoff','sdk_received','model_step'];
  f.observe(plainOfficialVoiceState(working));
  assert.equal(f.doc.body.dataset.plainRealText,'true');
  assert.equal(b.children.length,1);assert.equal(b.children[0].dataset.contentOnly,'true');
  assert.equal(b.children[0].children[0].children[0].textContent,'');
  assert.equal(b.children[0].children[0].children[1].textContent,'正在准备答复…');
  assert.equal($('stop').hidden,false);
  const reply='这是虚构的自然语言回答，用于核对原语音路径中多行答案的完整排版。这里不应出现原问题或技术回执标签。';
  f.observe(plainOfficialVoiceState([...working,'text_formed','reply'],reply));
  for(let i=0;i<15&&!b.children.some(c=>c.dataset.fixed==='true');i++)f.step(400);
  const done=b.children.find(c=>c.dataset.fixed==='true');assert.ok(done);
  assert.equal(done.dataset.contentOnly,'true');assert.equal(done.children[0].children[0].textContent,'');
  assert.equal(done.children[0].children[1].textContent,reply);
  assert.doesNotMatch(bubbleText(done),/文字答复已返回|文字答案已返回|查看详情|虚构语音委托目标|DSH|SDK/);
  assert.equal(done.children[0].onclick,undefined);assert.equal(done.children[1].textContent,'×');
  assert.ok(done.getBoundingClientRect().height>=84);assert.ok(b.children.length<=3);
  assert.equal($('stop').hidden,true);assert.equal($('voice').disabled,true);
  assert.doesNotMatch($('small-label').textContent,/本次已答复/);
  if($('pet-keyboard').hidden)f.click('summon');
  assert.equal($('pet-tasks').hidden,true);assert.equal($('pet-keyboard').hidden,false);assert.equal($('pet-keyboard').disabled,true);
  assert.equal($('pet-quickbar').dataset.open,'true');
  f.click('pet-tasks');f.click('pet-keyboard');assert.equal($('panel').hidden,true);assert.equal(f.commands.length,0);
  f.step(20000);assert.ok(b.children.includes(done));done.children[1].onclick({isTrusted:true});
  assert.ok(!b.children.includes(done));assert.equal(f.commands.length,0);
  f.observe(plainOfficialVoiceState([...working,'text_formed','reply'],reply));assert.ok(!b.children.some(c=>c.dataset.fixed==='true'));
});
test('official voice stale/unknown retains safety Stop; contradictory natural fact cannot show answer',()=>{
  const f=fixture(),{$}=f,s=plainOfficialVoiceState(['accepted','reply'],'仅虚构的完整回答。');
  f.observe({...s,continuousVoice:{...s.continuousVoice,ordinaryTaskCaptureRelease:'pending'},
    voice:{...s.voice,active:true,stage:'release_unknown'}});
  assert.equal($('stop').hidden,false);assert.match($('small-label').textContent,/关麦待核实/);
  const wrong=fixture(),w=plainOfficialVoiceState(['accepted','reply'],'不应复用的虚构文字');
  w.dshNaturalTurn={...w.dshNaturalTurn,turn:2};wrong.observe(w);
  assert.ok(!wrong.$('task-briefs').children.some(c=>c.dataset.fixed==='true'));
  assert.equal(wrong.$('stop').hidden,false);assert.equal(f.commands.length+wrong.commands.length,0);
});

test('real official idle exposes no controls; click opens only a single two-icon strip',()=>{
  const f=fixture(),{$}=f,mode={...nativeMode,dshTextReceiver:'deepseek',officialWorkbench:{available:true}};
  f.observe(mode);
  for(const id of ['pet-keyboard','voice','pet-tasks','stop'])assert.equal($(id).hidden,true,id);
  assert.equal($('pet-quickbar').dataset.open,'false');
  f.click('summon');
  for(const id of ['pet-keyboard','voice'])assert.equal($(id).hidden,false,id);
  for(const id of ['pet-tasks','stop'])assert.equal($(id).hidden,true,id);
  assert.equal($('pet-quickbar').dataset.open,'true');
  f.click('pet-tasks');assert.equal(f.commands.length,0);
  f.click('summon');assert.equal($('pet-quickbar').dataset.open,'false');
  const html=read('index.html'),css=read('pet-interaction.css');
  assert.match(html,/<div id="pet-quickbar"[^>]*>\s*<button id="pet-keyboard"[\s\S]*?<button id="voice"[\s\S]*?<\/div><button id="pet-tasks"/);
  assert.match(css,/#pet-quickbar\[data-open=true\]\{[^}]*height:28px/);
  assert.match(css,/#pet-quickbar button:not\(\[hidden\]\)\{[^}]*width:28px;height:26px[^}]*background:transparent!important/);
});
test('old real ordinary direct result also uses literal content without its technical source wrapper',()=>{
  const f=fixture(),s=plainOfficialVoiceState(['accepted','reply'],'虚构的旧普通语音真实形状答复。');
  delete s.officialWorkbench;
  s.detail='DSH 文字建议 · 本轮仅 DSH 文字答复或计划，未取得公开查询回执，未操作电脑。\n虚构的旧普通语音真实形状答复。';
  f.observe(s);const node=f.$('task-briefs').children[0];assert.ok(node);
  assert.equal(node.dataset.contentOnly,'true');assert.equal(node.children[0].children[0].textContent,'');
  assert.equal(node.children[0].children[1].textContent,'虚构的旧普通语音真实形状答复。');assert.equal(f.commands.length,0);
});

test('unopened real official voice keeps dock clear, then shows two icon strip without reviving text permission',()=>{
  const f=fixture(),{$}=f;
  const ready=plainOfficialVoiceState(['accepted']);
  ready.phase='idle';ready.dshTask=null;delete ready.dshTextTurn;delete ready.dshNaturalTurn;
  ready.continuousVoice={...ready.continuousVoice,status:'waiting_mic',requested:false,sourceOpened:false,
    ordinaryTaskCaptureRelease:null,naturalAcceptedTurns:0,localFinals:0,remainingSeconds:60};
  ready.voice={available:true,active:false,stage:'off',captureRevision:1,hint:'尚未开麦。',captureOpenAllowed:true,captureOpenReason:'ready'};
  f.observe(ready);
  for(const id of ['pet-keyboard','voice','pet-tasks','stop'])assert.equal($(id).hidden,true,id);
  assert.equal($('pet-quickbar').dataset.open,'false');assert.equal(f.doc.body.dataset.plainVoiceStatus,'true');
  assert.equal($('small-label').textContent,'待命');
  f.click('summon');assert.equal($('pet-keyboard').hidden,false);assert.equal($('pet-keyboard').disabled,true);
  assert.equal($('voice').hidden,false);assert.equal($('voice').disabled,false);
  assert.equal($('pet-tasks').hidden,true);assert.equal($('stop').hidden,true);
  assert.equal($('pet-quickbar').dataset.open,'true');f.click('pet-keyboard');
  assert.equal($('panel').hidden,true);assert.equal(f.commands.length,0);
  f.click('summon');assert.equal($('pet-quickbar').dataset.open,'false');
});



function officialUnopenedVoice(){
  const s=plainOfficialVoiceState(['accepted']);
  s.phase='idle';s.taskId=null;s.localReplyId=null;s.receiptCurrent=false;s.dshTask=null;delete s.dshTextTurn;delete s.dshNaturalTurn;
  s.continuousVoice={...s.continuousVoice,status:'waiting_mic',requested:false,sourceOpened:false,awake:false,
    ordinaryTaskCaptureRelease:null,naturalAcceptedTurns:0,localFinals:0,remainingSeconds:60};
  s.voice={available:true,active:false,stage:'off',captureRevision:1,hint:'尚未开麦。',
    captureOpenAllowed:true,captureOpenReason:'ready'};
  return s;
}
test('official expired voice displays a closed input not a false clickable microphone',()=>{
  const f=fixture(),{$}=f,s=officialUnopenedVoice();
  s.voice={...s.voice,stage:'expired',captureOpenAllowed:false,captureOpenReason:'expired'};
  f.observe(s);assert.equal($('voice').hidden,true);
  f.click('summon');assert.equal($('voice').disabled,true);
  assert.equal($('voice').getAttribute('title'),'语音许可已结束');
  assert.equal($('pet-keyboard').disabled,true);
  assert.equal($('small-label').textContent,'语音许可已结束');assert.equal(f.doc.body.dataset.plainVoiceStatus,'true');
  f.click('voice');f.click('pet-keyboard');assert.equal(f.commands.length,0);
  f.click('summon');assert.equal(f.doc.body.dataset.plainVoiceStatus,'true');
  assert.equal($('small-label').textContent,'语音许可已结束');
});
test('official direct voice opening immediately shows pending and waits for actual listening',async()=>{
  const {createOrbMotionProjection}=await import('../experiments/orb-motion-contract.mjs');
  const f=fixture({motionFactory:createOrbMotionProjection}),{$}=f,s=officialUnopenedVoice(),d=f.doc.body.dataset;
  f.observe(s);await Promise.resolve();await Promise.resolve();
  assert.equal(d.orbMotion,'standby');f.click('summon');
  assert.equal($('small-label').textContent,'点麦后自然说一句');
  f.click('voice');assert.equal(f.commands.length,1);
  assert.deepEqual({...f.commands[0].detail},{kind:'voice_capture',enabled:true,captureRevision:1});
  assert.equal($('small-label').textContent,'正在开麦');assert.equal($('voice').disabled,true);
  assert.notEqual(d.orbMotion,'listening');
  f.commands[0].hostAck('accepted');f.observe(s);f.click('voice');
  assert.equal(f.commands.length,1);
  const live={...s,voice:{...s.voice,active:true,stage:'instruction',captureRevision:2,
    captureOpenAllowed:false,captureOpenReason:'in_use'},continuousVoice:{...s.continuousVoice,
    requested:true,sourceOpened:true,awake:true,listening:true,status:'listening',
    localDiagnostic:{directProfile:'long',ordinaryCaptureBound:true,gatePending:false,validFrames:42,
      retireReason:null,directFinalPublished:false}}};
  f.observe(live);assert.equal(d.voiceAttention,'listening');assert.equal(d.orbMotion,'listening');
  assert.equal($('small-label').textContent,'正在聆听');assert.equal($('voice').disabled,false);
  f.click('voice');assert.deepEqual({...f.commands.at(-1).detail},{kind:'voice_capture',enabled:false,captureRevision:2});
  assert.notEqual(d.orbMotion,'listening');
});
test('unknown opening receipt cannot turn an unchanged admitted revision into a second click',()=>{
  const f=fixture(),{$}=f,s=officialUnopenedVoice();
  f.observe(s);f.click('summon');f.click('voice');
  assert.equal(f.commands.length,1);f.commands[0].hostAck('unconfirmed');
  f.observe(s);assert.equal($('voice').disabled,true);
  assert.equal($('small-label').textContent,'开麦状态待确认');
  f.click('voice');assert.equal(f.commands.length,1);
});
test('same keyboard admits only explicit new memory operation after real text, then actual next voice gate',async()=>{
  const {createOrbMotionProjection}=await import('../experiments/orb-motion-contract.mjs');
  const f=fixture({motionFactory:createOrbMotionProjection}),{$}=f,done=plainOfficialState(['accepted','handoff','sdk_received','model_step','text_formed','reply']);
  done.officialTextPreview={available:false};
  done.officialJointPreview={phase:'text',reason:null,textAvailable:false,voiceAvailable:false,voiceState:'waiting_voice'};
  done.voice={available:false,active:false,stage:'off'};
  const observe=(state,available)=>f.observe({...done,officialJointMemory:{state,available}});
  const submit=text=>{$('message').value=text;$('message').listeners.input();$('composer').onsubmit({isTrusted:true,preventDefault(){}})};
  observe('waiting_owner',false);await Promise.resolve();await Promise.resolve();f.click('summon');assert.equal($('pet-keyboard').disabled,true);assert.equal($('voice').disabled,true);
  observe('ready_remember',true);assert.equal($('pet-keyboard').disabled,false);assert.equal(f.doc.body.dataset.orbMotion,'standby');
  f.click('pet-keyboard');assert.equal($('panel').hidden,false);assert.equal($('message').attrs.placeholder,'记住：一条新事实');
  submit('任意其它模型任务');assert.equal(f.commands.length,0);
  submit('记住了吗？');assert.equal(f.commands.length,0);
  submit('请记住测试代号是远星');assert.equal(f.commands.length,1);
  assert.deepEqual({...f.commands[0].detail},{kind:'joint_memory',text:'请记住测试代号是远星'});
  assert.equal($('stop').hidden,false);assert.equal($('stop').disabled,false);
  f.commands[0].hostAck('accepted');observe('remembering',false);assert.equal(f.doc.body.dataset.orbMotion,'waiting');submit('记住：不要再发');assert.equal(f.commands.length,1);
  observe('ready_find',true);assert.equal($('message').attrs.placeholder,'查找：刚才的事实');assert.equal(f.doc.body.dataset.orbMotion,'complete');
  observe('ready_remember',true);assert.equal($('message').attrs.placeholder,'查找：刚才的事实');
  submit('你还记得远星吗');assert.equal(f.commands.length,2);
  assert.equal(f.commands[1].detail.kind,'joint_memory');f.commands[1].hostAck('accepted');
  observe('complete',false);submit('查找：远星');assert.equal(f.commands.length,2);assert.equal($('pet-keyboard').disabled,true);
  const voice={...officialUnopenedVoice(),officialTextPreview:{available:false},officialJointMemory:{state:'complete',available:false},
    officialJointPreview:{phase:'voice',reason:null,textAvailable:false,voiceAvailable:true,voiceState:'ready'}};
  f.observe(voice);assert.equal($('voice').disabled,false);assert.equal($('pet-keyboard').disabled,true);
});
test('joint same-page text then authorised voice controls reflect exact two-slot facts',()=>{
  const f=fixture(),{$}=f;
  const t={phase:'idle',taskId:null,receiptCurrent:false,dshTextOnly:true,dshTextReceiver:'deepseek',
    officialWorkbench:{available:true},officialTextPreview:{available:true},
    officialJointPreview:{phase:'text',reason:null,textAvailable:true,voiceAvailable:false,voiceState:'waiting_text'},
    voice:{available:false,active:false,stage:'off'}};
  f.observe(t);f.click('summon');assert.equal($('pet-keyboard').disabled,false);
  assert.equal($('voice').disabled,true);assert.equal($('small-label').textContent,'先完成本轮文字');
  f.click('voice');assert.equal(f.commands.length,0);
  f.click('pet-keyboard');assert.equal($('panel').hidden,false);
  f.click('pet-keyboard');assert.equal($('panel').hidden,true);
  f.observe({...t,officialTextPreview:{available:false},officialJointPreview:{...t.officialJointPreview,
    textAvailable:false,voiceState:'waiting_voice'}});
  assert.equal($('pet-keyboard').disabled,true);assert.equal($('voice').disabled,true);
  assert.equal($('small-label').textContent,'语音准备中');
  const v={...officialUnopenedVoice(),officialTextPreview:{available:false},
    officialJointPreview:{phase:'voice',reason:null,textAvailable:false,voiceAvailable:true,voiceState:'ready'}};
  f.observe(v);assert.equal($('pet-keyboard').disabled,true);assert.equal($('voice').disabled,false);
  assert.equal($('small-label').textContent,'点麦后自然说一句');
  f.click('voice');assert.equal(f.commands.length,1);
  assert.equal(f.commands[0].detail.kind,'voice_capture');
});

test('Three motion uses only authenticated Host observation, monotone actual steps and exact Stop',async()=>{
  const {createOrbMotionProjection}=await import('../experiments/orb-motion-contract.mjs');
  const f=fixture({motionFactory:createOrbMotionProjection}),d=f.doc.body.dataset;
  const base={phase:'idle',taskId:null,receiptCurrent:false};
  const A='a'.repeat(32),B='b'.repeat(32);
  const stages=['accepted','handoff','sdk_received','model_step','text_formed','reply'];
  function row(stage,turn=1,taskId=A){
    const status=stage==='reply'?'reply':'waiting';
    return {...base,dshTextOnly:true,dshTextReceiver:'deepseek',dshTask:{taskId,revision:1,paused:false},
      phase:status==='reply'?'done':'thinking',replySource:status==='reply'?'dsh_text_reply':null,
      dshTextTurn:{taskId,revision:1,turn,status,events:stages.slice(0,stages.indexOf(stage)+1).map((stage,i)=>({sequence:i+1,stage}))},
      detail:'DSH 文字建议 · 虚构测试答复'};
  }
  // Actual Host observation before lazy module completion is used as
  // the first seed. Plain render (including initialization) is not trust.
  f.observe(base);await Promise.resolve();await Promise.resolve();
  assert.equal(d.orbMotion,'standby');
  f.api.render(row('model_step'));assert.equal(d.orbMotion,'standby');
  f.observe(row('accepted'));assert.equal(d.orbMotion,'waiting');
  f.observe(row('model_step'));assert.equal(d.orbMotion,'thinking');
  const steady=d.orbMotionTransition;
  f.observe(row('model_step'));assert.equal(d.orbMotionTransition,steady);
  f.observe(row('reply'));assert.equal(d.orbMotion,'complete');assert.equal(d.orbMotionCompletion,'1');
  f.observe(row('reply'));assert.equal(d.orbMotionCompletion,'1');
  f.observe(row('accepted',2,B));assert.equal(d.orbMotion,'waiting');
  f.observe(row('model_step',2,B));assert.equal(d.orbMotion,'thinking');
  f.click('stop');assert.equal(f.commands.at(-1).detail.kind,'dsh_stop');assert.equal(d.orbMotion,'stopping');
  f.commands.at(-1).hostAck('accepted');
  f.observe({...base,phase:'done'});assert.equal(d.orbMotion,'stopped');
  f.api.forgetObservation();assert.equal(d.orbMotion,'uncertain');
  f.observe(row('reply'));assert.equal(d.orbMotion,'uncertain');assert.equal(d.orbMotionCompletion,'1');
  assert.deepEqual(Object.keys(d).filter(k=>k.startsWith('orbMotion')).sort(),
    ['orbMotion','orbMotionCompletion','orbMotionTransition']);
  const ordinary=fixture();ordinary.observe(base);assert.equal(ordinary.doc.body.dataset.orbMotion,undefined);
  const demo=fixture({motionFactory:createOrbMotionProjection,motionDemo:true});
  demo.observe(row('model_step'));await Promise.resolve();await Promise.resolve();
  assert.equal(demo.doc.body.dataset.orbMotion,undefined);assert.equal(demo.commands.length,0);
  // An import/loading/disconnect before the first actual observation
  // is not an observed task. Opening onto an existing result is silent.
  const reopened=fixture({motionFactory:createOrbMotionProjection});
  await Promise.resolve();await Promise.resolve();reopened.api.forgetObservation();
  reopened.observe(row('reply'));
  assert.equal(reopened.doc.body.dataset.orbMotion,'complete');
  assert.equal(reopened.doc.body.dataset.orbMotionCompletion,'0');
});

test('Three motion listening uses current direct capture and local close veto, never a raw phase',async()=>{
  const {createOrbMotionProjection}=await import('../experiments/orb-motion-contract.mjs');
  const f=fixture({motionFactory:createOrbMotionProjection}),d=f.doc.body.dataset;
  const base={phase:'idle',taskId:null,receiptCurrent:false};
  const v={available:true,active:true,captureRevision:3,stage:'instruction',prompt:'speak'};
  const live={scope:'native_dsh',mode:'chat',kwsReady:false,directOrdinaryAudio:true,evidence:'ordered_pcm',
    controlAuthorized:false,requested:true,sourceOpened:true,listening:true,awake:true,remainingSeconds:54,status:'listening',
    localDiagnostic:{gatePending:false,ordinaryCaptureBound:true,retireReason:null,directFinalPublished:false,directProfile:'long',validFrames:4},
    naturalAcceptedTurns:0,naturalReplies:0};
  const s={...base,dshTextOnly:true,dshTextReceiver:'deepseek',voice:v,continuousVoice:live};
  f.observe(s);await Promise.resolve();await Promise.resolve();assert.equal(d.orbMotion,'listening');
  f.click('summon');f.click('voice');
  assert.equal(f.commands.at(-1).detail.kind,'voice_capture');
  assert.equal(f.commands.at(-1).detail.enabled,false);assert.notEqual(d.orbMotion,'listening');
  f.observe({...s,phase:'listening',continuousVoice:{...live,localDiagnostic:{...live.localDiagnostic,gatePending:true}}});
  assert.notEqual(d.orbMotion,'listening');assert.equal(d.orbMotionCompletion,'0');
});

test('same actual-linked receipt projection replaces the prior scope card with content only and X stays local',()=>{
  const f=fixture(),{$}=f,b=$('task-briefs');
  const task='3'.repeat(32),mode={phase:'done',taskId:null,receiptCurrent:false,
    dshTask:{taskId:task,revision:1,paused:false},
    dshPreview:{taskId:task,revision:1,status:'scoped'}};
  f.observe(mode);
  assert.equal(b.children.length,1);
  const old=b.children[0],close=old.children[1];
  assert.equal(old.dataset.contentOnly,'false');
  f.observe({...mode,dshPreview:{...mode.dshPreview,actionReceipt:'submitted_unverified'}});
  assert.equal(b.children.length,1);assert.equal(b.children[0],old);
  assert.equal(old.dataset.contentOnly,'true');assert.equal(old.dataset.fixed,'true');
  assert.equal(old.children[0].children[0].textContent,'');
  assert.equal(old.children[0].children[1].textContent,'操作已提交，结果还需核对。');
  assert.equal(old.children[0].onclick,undefined);assert.equal(old.children[1],close);
  assert.equal(close.textContent,'×');assert.equal(f.commands.length,0);
  // No stale generic scope or contradictory outcome can overwrite the
  // established one-run terminal observation for this task/revision.
  f.observe(mode);
  assert.equal(old.children[0].children[1].textContent,'曾观察：操作已提交，结果还需核对。');
  f.observe({...mode,dshPreview:{...mode.dshPreview,actionReceipt:'user_verified'}});
  assert.equal(old.children[0].children[1].textContent,'曾观察：操作已提交，结果还需核对。');
  f.step(20000);assert.ok(b.children.includes(old));
  close.onclick({isTrusted:true});assert.ok(!b.children.includes(old));
  f.observe({...mode,dshPreview:{...mode.dshPreview,actionReceipt:'submitted_unverified'}});
  assert.ok(!b.children.includes(old));assert.equal(f.commands.length,0);
  const next={...mode,dshTask:{...mode.dshTask,revision:2},
    dshPreview:{...mode.dshPreview,revision:2}};
  f.observe(next);
  f.observe({...mode,dshPreview:{...mode.dshPreview,actionReceipt:'unknown'}});
  assert.ok(!b.children.includes(old));assert.equal(f.commands.length,0);
});

test('resident official ordinary text permits distinct successive explicit inputs without a spent batch',()=>{
  const f=fixture(),{$}=f,ordinary={available:true,connected:true,voiceAvailable:false};
  f.observe({...nativeMode,dshTextReceiver:'deepseek',officialOrdinaryInput:ordinary});
  assert.equal($('small-label').textContent,'待命');
  f.click('summon');f.click('pet-keyboard');
  assert.equal($('voice').disabled,true);
  $('message').value='虚构第一个普通问题';$('message').listeners.input();
  assert.equal($('send').disabled,false);
  $('composer').onsubmit({preventDefault(){},isTrusted:true});
  f.commands[0].hostAck('accepted',turnAck());
  const stages=['accepted','handoff','sdk_received','model_step'];
  f.observe({...plainOfficialState(stages),officialOrdinaryInput:{...ordinary,available:false}});
  f.observe({...plainOfficialState([...stages,'text_formed','reply'],'虚构实际普通答案。'),officialOrdinaryInput:ordinary});
  assert.equal($('small-label').textContent,'待命');
  assert.equal($('task-briefs').children.find(c=>c.dataset.fixed==='false').children[0].children[1].textContent,'DSH 已完成');
  f.click('summon');f.click('pet-keyboard');
  $('message').value='虚构第二个不同问题';$('message').listeners.input();
  assert.equal($('send').disabled,false);
  $('composer').onsubmit({preventDefault(){},isTrusted:true});
  assert.deepEqual({...f.commands[1].detail},{kind:'text',text:'虚构第二个不同问题'});
  f.commands[1].hostAck('unknown',null);
  assert.equal($('send').disabled,true);assert.equal($('message').value,'虚构第二个不同问题');
  $('message').value='另一个明确新问题';$('message').listeners.input();
  assert.equal($('send').disabled,false);
});

test('ordinary microphone remains independently available without disabling the ordinary keyboard',()=>{
  const f=fixture(),{$}=f,ordinary={available:true,connected:true,voiceAvailable:true};
  const s={...nativeMode,dshTextReceiver:'deepseek',officialOrdinaryInput:ordinary,
    voice:{available:true,active:false,stage:'off',captureRevision:1,hint:'麦克风已关闭。',captureOpenAllowed:true,captureOpenReason:'ready'}};
  f.observe(s);f.click('summon');
  assert.equal($('voice').disabled,false);assert.equal($('pet-keyboard').disabled,false);
  f.click('voice');assert.deepEqual({...f.commands[0].detail},{kind:'voice_capture',enabled:true,captureRevision:1});
  f.commands[0].hostAck('accepted');
  f.observe({...s,voice:{...s.voice,active:true,stage:'instruction',captureRevision:2,hint:'正在聆听。'}});
  assert.equal($('pet-keyboard').disabled,false);
  assert.equal(f.doc.body.dataset.voiceAttention,'listening');
  f.click('voice');assert.deepEqual({...f.commands.at(-1).detail},{kind:'voice_capture',enabled:false,captureRevision:2});
});

test('native pinned Three rail fits current completion card without replacing its X after reflow',()=>{
  const f=fixture(),{$}=f,track=$('task-briefs');
  track.dataset.kwPinnedRail='true';track.dataset.kwPinnedHeight='190';track.dataset.kwPinnedEmpty='false';
  const stages=['accepted','handoff','sdk_received','model_step','text_formed','reply'];
  f.observe({...plainOfficialState(stages,'虚构实际较长的普通回答，应该仍留在黑洞实际轮廓之外供本人阅读。'),officialOrdinaryInput:{available:true,connected:true,voiceAvailable:true}});
  const fixed=track.children.find(c=>c.dataset.fixed==='false');assert.ok(fixed);
  const x=fixed.children[1];
  assert.equal(track.style.getPropertyValue('--kw-brief-cap'),'58px');
  track.dataset.kwPinnedHeight='150';f.window.dispatchEvent({type:'xukong-native-brief-reflow'});
  assert.equal(track.style.getPropertyValue('--kw-brief-cap'),'44px');
  assert.equal(track.children.find(c=>c.dataset.fixed==='false'),fixed);
  assert.equal(fixed.children[1],x);assert.ok(track.children.length<=3);
  assert.ok(rise(fixed)<=106);assert.equal(f.commands.length,0);
});

test('independent root actual reply is an auto-flowing literal bubble without a DSH task or extra action',()=>{
  const f=fixture(),{$}=f,track=$('task-briefs');
  const base={...nativeMode,dshTextReceiver:'deepseek',officialOrdinaryInput:{available:true,connected:true,voiceAvailable:true},
    independentRoot:true,phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat',detail:'你好，我在。'};
  const s={...base,independentRootReply:{id:'a'.repeat(24),status:'reply'}};
  f.observe(base);assert.equal(track.children.length,0); // generic phase is not an exact receipt
  f.observe(s);
  const card=track.children.find(c=>c.dataset.fixed==='false');assert.ok(card);
  assert.equal(card.dataset.contentOnly,'true');
  assert.equal(card.children[0].children[0].textContent,'');
  assert.equal(card.children[0].children[1].textContent,'你好，我在。');
  assert.equal(card.children[0].onclick,undefined);assert.equal($('small-label').textContent,'待命');
  assert.equal(f.commands.length,0);
  card.children[1].onclick({isTrusted:true});assert.equal(f.commands.length,0);
  f.observe(s);assert.ok(!track.children.includes(card));
});

test('independent root selected-window code is visible and native result requires user verification',()=>{
 const f=fixture(),{$}=f,track=$('task-briefs'),id='4'.repeat(32);
 const base={...nativeMode,dshTextReceiver:'deepseek',officialOrdinaryInput:{available:false,connected:true,voiceAvailable:true}, independentRoot:true,phase:'thinking',taskId:null,receiptCurrent:false,detail:'请选择窗口 · ABCDEF'};
 f.observe({...base,independentRootWork:{taskId:id,revision:1,kind:'visual',status:'running',stage:'select_window'}});
 assert.match($('small-label').textContent,/ABCDEF/);
 f.observe({...base,phase:'done',detail:'已操作并重新查看结果，请你核对。',replySource:'independent_work',independentRootWork:{taskId:id,revision:1,kind:'visual',status:'needs_user_verification',stage:'waiting_after_observation'}});
 const card=track.children.find(c=>c.dataset.fixed==='true');assert.ok(card);assert.equal(card.dataset.contentOnly,'true');
 assert.equal(card.children[0].children[1].textContent,'已操作并重新查看结果，请你核对。');
 assert.equal(f.commands.length,0);
 card.children[1].onclick({isTrusted:true});assert.equal(f.commands.length,0);
})

test('ordinary own native microphone specifies scope and only one trusted click opens native, never HTTP',()=>{
  const f=fixture(),{$}=f,posted=[];
  f.window.webkit={messageHandlers:{xukongVoiceClick:{postMessage:p=>posted.push(JSON.parse(p))}}};
  const v={available:true,active:false,stage:'off',captureRevision:1,hint:'麦克风已关闭。',
    captureOpenAllowed:true,captureOpenReason:'ready',nativeClickToAuthorize:true,scopeHint:'点击开启；完整语段发至官方语音服务，可能计费及留存。关麦撤销。'};
  f.observe({phase:'idle',voice:v,officialOrdinaryInput:{available:true,connected:true,voiceAvailable:true}});
  f.click('summon');
  assert.equal($('voice').hidden,false);assert.match($('voice').attrs.title,/完整语段/);
  assert.match($('voice').attrs['aria-label'],/关麦撤销/);assert.equal(f.commands.length,0);
  $('voice').onclick({isTrusted:false,detail:1,pointerType:'mouse',pointerId:1,clientX:20,clientY:20});
  $('voice').onclick({isTrusted:true,detail:1,pointerType:'mouse',pointerId:1,clientX:20,clientY:20});
  assert.equal(posted.length,0);
  $('voice').listeners.pointerdown({isTrusted:true,button:0,isPrimary:true,pointerId:1});
  $('voice').onclick({isTrusted:true,detail:1,pointerType:'mouse',pointerId:1,clientX:20,clientY:20});
  assert.deepEqual(posted,[[1,1,'pointer',20,20]]);assert.equal(f.commands.length,0);
  f.window.__kwNativeMicAck(1,1,true);
  f.observe({phase:'idle',voice:{...v,active:true,stage:'instruction',captureRevision:2,hint:'正在聆听。',captureOpenAllowed:false},
    officialOrdinaryInput:{available:true,connected:true,voiceAvailable:true}});
  f.click('voice');
  assert.deepEqual({...f.commands[0].detail},{kind:'voice_capture',enabled:false,captureRevision:2});
  assert.equal(posted.length,1);
});

test('independent root blocked visual effect uses literal feedback and live mic state',()=>{
 const f=fixture(),{$}=f,track=$('task-briefs');
 const state={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,phase:'error',taskId:null,receiptCurrent:false,
   detail:'前一项操作的结果尚待核对；我没有执行新的电脑操作。普通交流仍可继续。',
   replySource:'local_validation_rejection',independentRootReply:{id:'b'.repeat(24),status:'blocked'},
   officialOrdinaryInput:{available:true,connected:true,voiceAvailable:true},
   voice:{available:true,active:true,stage:'instruction',ordinaryStage:'transcribing',captureRevision:2}};
 f.observe(state);
 const card=track.children.find(c=>c.dataset.fixed==='false');assert.ok(card);
 assert.equal(card.children[0].children[1].textContent,state.detail);
 assert.equal($('small-label').textContent,'正在识别');
 assert.equal(f.doc.body.dataset.voiceAttention,'listening');
 assert.equal($('pet-keyboard').disabled,false);
 assert.equal(f.commands.length,0);
});

test('ordinary exact RootOwner acknowledgement closes only its original editor; verified rejection or unknown keeps draft',()=>{
  const ordinary={available:true,connected:true,voiceAvailable:true};
  const state={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:ordinary};
  const setup=()=>{
    const f=fixture(),{$}=f;
    f.observe(state);f.click('summon');f.click('pet-keyboard');
    $('message').value='同一个真实普通问题';$('message').listeners.input();
    $('composer').onsubmit({isTrusted:true,preventDefault(){}});
    assert.equal(f.commands.length,1);assert.equal($('panel').hidden,false);
    return f;
  };
  const accepted=setup();accepted.commands[0].hostAck('accepted',null);
  assert.equal(accepted.$('panel').hidden,true);assert.equal(accepted.$('message').value,'');
  assert.equal(accepted.$('pet-keyboard').hidden,true);
  assert.equal(accepted.commands.length,1);
  accepted.observe({...state,phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat',
    detail:'这是独立叩问真实答复。',independentRootReply:{id:'8'.repeat(24),status:'reply'}});
  assert.equal(accepted.$('task-briefs').children.length,1);
  for(const [outcome,result,blocked] of [['rejected',null,false],['unknown',null,true],['timeout',null,true],['accepted',{dshDisplay:'not_connected'},false]]){
    const f=setup();f.commands[0].hostAck(outcome,result);
    assert.equal(f.$('panel').hidden,false);assert.equal(f.$('message').value,'同一个真实普通问题');
    assert.equal(f.$('send').disabled,blocked);assert.equal(f.commands.length,1);
  }
  const edited=setup();
  edited.$('message').value='更新的用户草稿';edited.$('message').listeners.input();
  edited.commands[0].hostAck('accepted',null);
  assert.equal(edited.$('panel').hidden,false);assert.equal(edited.$('message').value,'更新的用户草稿');
  const reopened=setup();reopened.click('pet-keyboard');reopened.click('pet-keyboard');
  reopened.commands[0].hostAck('accepted',null);
  assert.equal(reopened.$('panel').hidden,false);assert.equal(reopened.$('message').value,'同一个真实普通问题');
  assert.equal(reopened.commands.length,1);
});

test('confirmed ordinary microphone close does not create a persistent card over a flowing answer',()=>{
  const f=fixture(),{$}=f,ordinary={available:true,connected:true,voiceAvailable:true};
  const base={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:ordinary};
  const off={available:true,active:false,stage:'off',captureRevision:1,hint:'麦克风已关闭。'};
  f.observe({...base,voice:off});
  assert.equal($('voice-card').hidden,true);
  f.observe({...base,voice:{...off,active:true,stage:'instruction',captureRevision:2,hint:'正在聆听。'}});
  assert.equal($('small-label').textContent,'正在聆听');assert.equal($('voice-card').hidden,true);
  f.observe({...base,voice:{...off,stage:'releasing',captureRevision:3,hint:'正在关闭麦克风。'}});
  f.observe({...base,voice:{...off,captureRevision:3}});
  assert.equal($('small-label').textContent,'麦已关闭');assert.equal($('voice-card').hidden,true);
  f.step(2600);f.observe({...base,voice:{...off,captureRevision:3}});
  assert.equal($('small-label').textContent,'待命');
  const reply={...base,phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat',
    detail:'天气晴朗，适合出门。',independentRootReply:{id:'8'.repeat(24),status:'reply'},voice:{...off,captureRevision:3}};
  for(let i=0;i<8;i++){f.observe(reply);f.step(400)}
  const card=$('task-briefs').children[0];
  assert.ok(card);assert.equal(card.dataset.fixed,'false');assert.equal($('voice-card').hidden,true);
  assert.equal(card.children[0].children[1].textContent,reply.detail);
  f.observe({...reply,voice:{...off,active:true,stage:'release_unknown',captureRevision:4,hint:'麦克风关闭未确认。'}});
  assert.equal($('voice').dataset.micState,'unknown');assert.equal($('voice').disabled,true);
  assert.equal($('voice-card').hidden,false);assert.match($('voice-card-text').textContent,/关闭未确认/);
  assert.equal(f.commands.length,0);
});

test('ordinary progress is a single readable current turn; long literal answer is scrollable and expires without X',()=>{
  const f=fixture(),{$}=f,b=$('task-briefs'),ordinary={available:true,connected:true,voiceAvailable:true};
  const stages=['accepted','handoff','sdk_received','model_step'];
  f.observe({...plainOfficialState(stages.slice(0,1)),officialOrdinaryInput:ordinary});
  assert.equal(b.children.length,1);
  f.observe({...plainOfficialState(stages),officialOrdinaryInput:ordinary});
  assert.equal(b.children.length,1);assert.equal(b.children[0].children[0].children[1].textContent,'正在准备答复…');
  f.step(8100);
  assert.equal(b.children.length,1);
  assert.ok(Number(b.children[0].style.getPropertyValue('--brief-opacity'))>.9);
  const literal='今日天气：晴。\n气温：十二至二十五度。\n风向：西南风三级。\n建议：'+('早晚注意保暖，午后适合散步。'.repeat(6));
  const completion={...plainOfficialState([...stages,'text_formed','reply'],literal),officialOrdinaryInput:ordinary};
  f.observe(completion);assert.equal(b.children.length,1);
  const dsh=b.children[0];assert.equal(dsh.dataset.fixed,'false');assert.equal(dsh.dataset.readableResult,'false');
  assert.equal(dsh.children[0].children[1].textContent,'DSH 已完成');
  dsh.children[1].onclick({isTrusted:true});assert.equal(b.children.length,0);
  // New explicit requirement: DSH uses the Session title; independent
  // root answers retain the exact long/literal readable result contract.
  const direct={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:ordinary,
    phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat',
    detail:literal,independentRootReply:{id:'5'.repeat(24),status:'reply'}};
  f.observe(direct);assert.equal(b.children.length,1);const fixed=b.children[0];
  assert.equal(fixed.dataset.fixed,'false');assert.equal(fixed.dataset.readableResult,'true');
  assert.equal(fixed.children[0].attrs.tabindex,'0');
  assert.equal(fixed.children[0].children[1].textContent,literal);
  assert.ok(literal.length>64);
  f.step(45000);assert.equal(b.children.length,0);
  assert.equal(f.commands.length,0);
  fixed.children[1].onclick({isTrusted:true});assert.equal(b.children.length,0);
  f.observe(direct);assert.equal(b.children.length,0);assert.equal(f.commands.length,0);
});


test('ordinary readable literal preserves only preceding safe complete answer and flows within the three-card rail',()=>{
  const f=fixture(),{$}=f,b=$('task-briefs'),ordinary={available:true,connected:true,voiceAvailable:true};
  const base={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:ordinary,
    phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat'};
  const prefix='今天晴朗。\n风向西南，气温适中。\n建议带薄外套。';
  f.observe({...base,detail:prefix+'\n凭据 token abcdefghijklmnop',independentRootReply:{id:'6'.repeat(24),status:'reply'}});
  const first=b.children[0];assert.ok(first);
  assert.equal(first.children[0].children[1].textContent,prefix);
  for(const char of ['7','8','9']){
    f.observe({...base,detail:'实际新答复 '+char,independentRootReply:{id:char.repeat(24),status:'reply'}});
    assert.ok(b.children.length<=3);
  }
  for(let i=0;i<30&&b.children.length<2;i++)f.step(200);
  assert.ok(b.children.includes(first));assert.ok(b.children.length>=2&&b.children.length<=3);
  first.children[1].onclick({isTrusted:true});
  assert.ok(!b.children.includes(first));assert.ok(b.children.length<=3);assert.equal(f.commands.length,0);
});

test('audit actual retained desktop Stop remains available on completed original reply',()=>{
 const f=fixture(),{$}=f,ordinary={available:true,connected:true,voiceAvailable:true};
 const base={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:ordinary,
    phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat',detail:'虚构真实答复。',
    independentRootReply:{id:'2'.repeat(24),status:'reply'}};
 const dp={permission_active:true,operation_active:false,stop_pending:false};
 f.observe({...base,independentDesktopPermission:dp});
 assert.equal($('stop').attrs['aria-label'],'释放电脑操作授权');
 assert.equal($('stop').hidden,false);assert.equal($('stop').disabled,false);
 f.click('stop');assert.deepEqual({...f.commands[0].detail},{kind:'independent_desktop_stop'});
 f.commands[0].hostAck('accepted');assert.match($('notice').textContent,/等待实际回执/);
 f.observe({...base,independentDesktopPermission:{permission_active:false,operation_active:false,stop_pending:true}});
 assert.equal($('stop').hidden,false);assert.equal($('stop').disabled,false);
 f.observe({...base,independentDesktopPermission:{permission_active:false,operation_active:false,stop_pending:false}});
 assert.equal($('stop').hidden,true);assert.equal(f.commands.length,1);
});
test('remembered product consent without OS sharing has its own visible explicit revoke',()=>{
 const f=fixture(),{$}=f,ordinary={available:true,connected:true,voiceAvailable:true};
 const base={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:ordinary,
    phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat',detail:'虚构真实答复。',
    independentRootReply:{id:'2'.repeat(24),status:'reply'}};
 f.observe({...base,independentDesktopPermission:{permission_active:false,operation_active:false,stop_pending:false,product_consent_active:true}});
 assert.equal($('stop').attrs['aria-label'],'撤销电脑操作许可');
 assert.equal($('stop').hidden,false);assert.equal($('stop').disabled,false);
 f.click('stop');assert.deepEqual({...f.commands[0].detail},{kind:'independent_desktop_stop'});
 f.commands[0].hostAck('accepted');assert.match($('notice').textContent,/撤销电脑操作许可/);
 f.observe({...base,independentDesktopPermission:{permission_active:false,operation_active:false,stop_pending:false,product_consent_active:false}});
 assert.equal($('stop').hidden,true);
});
test('ordinary active DSH Stop takes priority over idle retained desktop permission',()=>{
 const f=fixture(),{$}=f,ordinary={available:true,connected:true,voiceAvailable:true};
 const s={...plainOfficialState(['accepted','handoff','sdk_received','model_step']),
    independentRoot:true,officialOrdinaryInput:ordinary,
    independentDesktopPermission:{permission_active:true,operation_active:false,stop_pending:false}};
 f.observe(s);assert.equal($('stop').hidden,false);assert.equal($('stop').disabled,false);
 assert.equal($('stop').attrs['aria-label'],'停止当前 DSH 任务');
 f.click('stop');assert.deepEqual({...f.commands[0].detail},{kind:'dsh_stop',taskId:nativeTask.taskId,revision:nativeTask.revision});
 assert.equal(f.commands.length,1);
});

test('ordinary actual desktop operation has its own explicit Stop label',()=>{
 const f=fixture(),{$}=f,ordinary={available:true,connected:true,voiceAvailable:true};
 const s={...plainOfficialState(['accepted','handoff','sdk_received','model_step']),
    independentRoot:true,officialOrdinaryInput:ordinary,
    independentDesktopPermission:{permission_active:true,operation_active:true,stop_pending:false}};
 f.observe(s);assert.equal($('stop').hidden,false);assert.equal($('stop').disabled,false);
 assert.equal($('stop').attrs['aria-label'],'停止电脑操作并释放授权');
 f.click('stop');assert.deepEqual({...f.commands[0].detail},{kind:'independent_desktop_stop'});
});


test('ordinary official DSH completion shows only verified Session title and clicks the exact current turn once',()=>{
 const f=fixture(),{$}=f,b=$('task-briefs'),ordinary={available:true,connected:true,voiceAvailable:true};
 const stages=['accepted','handoff','sdk_received','model_step','text_formed','reply'];
 const reply={...plainOfficialState(stages,'这是真实官方完整正文，不应出现在完成胶囊。'),officialOrdinaryInput:ordinary};
 const meta={taskId:reply.dshTextTurn.taskId,revision:reply.dshTextTurn.revision,turn:reply.dshTextTurn.turn,title:'检查星湾未来天气',available:true};
 const body=card=>card.children[0].children[1].textContent;
 f.observe(reply);assert.equal(b.children.length,1);const card=b.children[0],x=card.children[1];
 assert.equal(body(card),'DSH 已完成');assert.equal(card.children[0].onclick,undefined);
 f.observe({...reply,officialTaskNavigation:{...meta,available:false}});
 assert.equal(b.children[0],card);assert.equal(card.children[1],x);assert.equal(body(card),'检查星湾未来天气 · 已完成');
 assert.equal(card.children[0].onclick,undefined);
 f.observe({...reply,officialTaskNavigation:meta});
 assert.equal(b.children[0],card);assert.equal(card.children[1],x);const click=card.children[0].onclick;
 assert.equal(typeof click,'function');assert.match(card.children[0].attrs['aria-label'],/检查星湾未来天气/);
 click({isTrusted:false});assert.equal(f.commands.length,0);click({isTrusted:true});click({isTrusted:true});
 assert.equal(f.commands.length,1);assert.deepEqual({...f.commands[0].detail},{kind:'official_task_open',taskId:meta.taskId,revision:meta.revision,turn:meta.turn});
 // While the actual Host owns the pending navigation, availability
 // temporarily becomes false. This must not retire the original attempt.
 f.observe({...reply,officialTaskNavigation:{...meta,available:false}});
 f.commands[0].hostAck('rejected');
 assert.equal(b.children[0],card);assert.match(body(card),/未确认打开/);
 f.observe({...reply,officialTaskNavigation:{...meta,title:'官方改名后的会话'}});
 assert.match(body(card),/^官方改名后的会话 · 已完成/);assert.match(card.children[0].attrs['aria-label'],/官方改名后的会话/);
 card.children[0].onclick({isTrusted:true});assert.equal(f.commands.length,2);
 f.observe({...reply,officialTaskNavigation:{...meta,available:false}});
 f.commands[1].hostAck('accepted');
 assert.equal(b.children.length,0,'only the matching actual accepted navigation closes this bubble');
 x.onclick({isTrusted:true});click({isTrusted:true});assert.equal(f.commands.length,2);
 f.observe({...reply,officialTaskNavigation:meta});assert.equal(b.children.length,0);
});
test('ordinary DSH title/navigation cannot be invented or rebound from a different or stale receipt; root direct answer stays literal',()=>{
 const f=fixture(),{$}=f,b=$('task-briefs'),ordinary={available:true,connected:true,voiceAvailable:true};
 const stages=['accepted','handoff','sdk_received','model_step','text_formed','reply'];
 const reply={...plainOfficialState(stages,'官方正文'),officialOrdinaryInput:ordinary};
 const meta={taskId:reply.dshTextTurn.taskId,revision:reply.dshTextTurn.revision,turn:reply.dshTextTurn.turn,title:'官方会话',available:true};
 for(const hostile of [{...meta,taskId:'9'.repeat(32)},{...meta,revision:meta.revision+1},{...meta,turn:meta.turn+1},{...meta,title:'token 假凭据'}, {...meta,sessionId:'bad-added-identity'}]){
   f.observe({...reply,officialTaskNavigation:hostile});
   assert.equal(b.children[0].children[0].children[1].textContent,'DSH 已完成');assert.equal(b.children[0].children[0].onclick,undefined);
 }
 f.observe({...reply,officialTaskNavigation:meta});const card=b.children[0],old=card.children[0].onclick;
 const direct={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:ordinary,
    phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat',detail:'独立叩问的原始答复。',
    independentRootReply:{id:'8'.repeat(24),status:'reply'},officialTaskNavigation:meta};
 f.observe(direct);
 assert.equal(card.children[0].children[1].textContent,'官方会话 · 已完成');
 assert.equal(card.children[0].onclick,undefined);
 old({isTrusted:true});assert.equal(f.commands.length,0);
 for(let i=0;i<30&&!b.children.some(c=>c.children[0].children[1].textContent===direct.detail);i++)f.step(200);
 const body=b.children.find(c=>c.children[0].children[1].textContent===direct.detail);
 assert.ok(body);assert.equal(body.children[0].onclick,undefined);
});


test('late navigation success dismisses only its original completion, not another actual result or a reset page',()=>{
 const f=fixture(),{$}=f,b=$('task-briefs'),ordinary={available:true,connected:true,voiceAvailable:true};
 const reply={...plainOfficialState(['accepted','handoff','sdk_received','model_step','text_formed','reply'],'虚构官正文'),officialOrdinaryInput:ordinary};
 const meta={taskId:reply.dshTextTurn.taskId,revision:reply.dshTextTurn.revision,turn:reply.dshTextTurn.turn,title:'虚构官网会话',available:true};
 const root={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:ordinary,
   phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat',detail:'新的虚构独立叩问答复。',
   independentRootReply:{id:'8'.repeat(24),status:'reply'}};
 f.observe({...reply,officialTaskNavigation:meta});const card=b.children[0];
 card.children[0].onclick({isTrusted:true});assert.equal(f.commands.length,1);
 f.observe(root);for(let i=0;i<30&&!b.children.some(x=>x!==card);i++)f.step(200);const other=b.children.find(x=>x!==card);assert.ok(other);
 f.commands[0].hostAck('accepted');
 assert.ok(!b.children.includes(card));assert.ok(b.children.includes(other));
 f.observe({...reply,officialTaskNavigation:meta});assert.ok(!b.children.includes(card));
 const second=fixture(),bs=second.$('task-briefs');second.observe({...reply,officialTaskNavigation:meta});
 bs.children[0].children[0].onclick({isTrusted:true});second.api.forgetObservation();
 second.observe(root);const newCard=bs.children[0];second.commands[0].hostAck('accepted');
 assert.equal(bs.children[0],newCard);
});

test('the new v5 desktop protection code is current-only, never a stale bubble after another observation',()=>{
 const f=fixture(),{$}=f,track=$('task-briefs'),id='4'.repeat(32);
 const base={...nativeMode,dshTextReceiver:'deepseek',officialOrdinaryInput:{available:false,connected:true,voiceAvailable:true},
   independentRoot:true,phase:'thinking',taskId:null,receiptCurrent:false,detail:'请在系统弹窗确认桌面操作 · ABCDEF'};
 f.observe({...base,independentRootWork:{taskId:id,revision:1,kind:'visual',status:'running',stage:'desktop_policy_modal'}});
 assert.match($('small-label').textContent,/ABCDEF/);
 f.observe({...base,phase:'done',detail:'本机后续回复',replySource:'local_chat',
   independentRootReply:{id:'a'.repeat(24),status:'reply'}});
 assert.doesNotMatch($('small-label').textContent,/ABCDEF/);
 assert.ok(!track.children.some(c=>c.children[0]?.children[1]?.textContent?.includes('ABCDEF')));
 assert.equal(f.commands.length,0);
})

test('independent detached root reply retains actual original DSH progress and Stop',()=>{
 const f=fixture(),{$}=f,track=$('task-briefs');
 const s={...plainOfficialState(['accepted','handoff','sdk_received','model_step'],'fictional earlier actual work'),phase:'thinking',
   independentRoot:true,independentRootReply:{id:'d'.repeat(24),status:'reply',body:'当前没有读取屏幕。'},
   officialOrdinaryInput:{available:true,connected:true,voiceAvailable:true}};
 f.observe(s);
 assert.ok(track.children.some(c=>c.dataset.fixed==='false'&&c.children[0].children[1].textContent==='当前没有读取屏幕。'));
 assert.equal($('stop').disabled,false);assert.equal($('pet-keyboard').disabled,false);
});

test('independent parallel second completion is an exact own title and navigation without retiring primary',()=>{
 const f=fixture(),{$}=f,b=$('task-briefs'),ordinary={available:true,connected:true,voiceAvailable:true};
 const primary={...plainOfficialState(['accepted','handoff','sdk_received','model_step'],'fictional primary'),phase:'thinking',independentRoot:true,officialOrdinaryInput:ordinary};
 const row={taskId:'9'.repeat(32),revision:1,turn:33,status:'active',title:null,available:false};
 f.observe({...primary,independentParallelTasks:[row]});
 for(let i=0;i<30;i++)f.step(200);
 assert.ok(b.children.some(c=>c.children[0]?.children[1]?.textContent==='DSH 独立任务进行中'),JSON.stringify(b.children.map(c=>c.children[0]?.children.map(x=>x.textContent))));
 assert.equal($('stop').disabled,false);
 const done={...row,status:'completed',title:'并行星湾任务',available:true};
 f.observe({...primary,independentParallelTasks:[done]});
 for(let i=0;i<30;i++)f.step(200);
 const card=b.children.find(c=>c.children[0]?.children[1]?.textContent==='并行星湾任务 · 已完成');
 assert.ok(card);assert.equal(typeof card.children[0].onclick,'function');
 card.children[0].onclick({isTrusted:false});assert.equal(f.commands.length,0);
 card.children[0].onclick({isTrusted:true});assert.equal(f.commands.length,1);
 assert.deepEqual({...f.commands[0].detail},{kind:'official_task_open',taskId:row.taskId,revision:row.revision,turn:row.turn});
 f.commands[0].hostAck('accepted');assert.equal($('stop').disabled,false);
 f.observe({...primary,independentParallelTasks:[done]});
 assert.ok(!b.children.some(c=>c.children[0]?.children[1]?.textContent==='并行星湾任务 · 已完成'));
 f.observe({...primary,independentParallelTasks:[row]});
 assert.ok(!b.children.some(c=>c.children[0]?.children[1]?.textContent==='DSH 独立任务进行中'));
});

test('actual ordinary clarification keeps the complete safe question, not a generic answer prefix',()=>{
  const f=fixture(),{$}=f,b=$('task-briefs');
  const base={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:{available:true,connected:true,voiceAvailable:true},
    phase:'done',taskId:null,receiptCurrent:false,replySource:'local_clarification'};
  const short='你计划旅行几天？';
  f.observe({...base,detail:short,independentRootReply:{id:'a'.repeat(24),status:'clarify'}});
  assert.equal(b.children.length,1);assert.equal(b.children[0].children[0].children[1].textContent,short);
  const old=b.children[0];old.children[1].onclick({isTrusted:true});
  // A genuinely longer, essential combination of choices cannot be cut in
  // the middle or have the final question hidden merely to fit the bubble.
  const long='请在安排方案之前确认这些具体需求：'+('希望兼顾交通便利、适合休息、室内活动、当地特色饮食与公共交通路线。'.repeat(8))+'你实际有几天时间、倾向哪类活动？';
  assert.ok(Array.from(long).length>240);
  f.observe({...base,detail:long,independentRootReply:{id:'b'.repeat(24),status:'clarify'}});
  assert.equal(b.children.length,1);assert.equal(b.children[0].children[0].children[1].textContent,long);
  assert.equal(f.commands.length,0);
});


test('only the actual clarification card dismissal stops its own read-aloud, never a task',()=>{
  const f=fixture(),{$}=f,b=$('task-briefs'),id='c'.repeat(24);
  const base={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:{available:true,connected:true,voiceAvailable:true},
    phase:'done',taskId:null,receiptCurrent:false,replySource:'local_clarification',
    detail:'你计划旅行几天？',independentRootReply:{id,status:'clarify'},independentClarificationSpeech:{id,stage:'pcm_submitted'}};
  f.observe(base);assert.equal(b.children.length,1);
  b.children[0].children[1].onclick({isTrusted:true});
  assert.equal(b.children.length,0);assert.equal(f.commands.length,1);
  assert.deepEqual(JSON.parse(JSON.stringify(f.commands[0].detail)),{kind:'independent_clarification_stop',id});
});

test('ordinary dialogue automatic flow: four subsequent verified replies and failures advance without manual X',()=>{
  const f=fixture(),b=f.$('task-briefs'),read=()=>b.children.map(c=>c.children[0].children[1].textContent);
  const base={...nativeMode,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:{available:true,connected:true,voiceAvailable:true},
    phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat'};
  const messages=['真实答复甲。','真实答复乙。','真实答复丙。','真实错误提示丁。','真实答复戊。'];
  const seen=new Set();
  for(let i=0;i<messages.length;i++){
    const failed=i===3;
    f.observe({...base,phase:failed?'error':'done',replySource:failed?'local_validation_rejection':'local_chat',
      detail:messages[i],independentRootReply:{id:(i+1).toString(16).repeat(24),status:failed?'blocked':'reply'}});
    for(const t of read())seen.add(t);
    assert.ok(b.children.length<=3);
  }
  for(let i=0;i<100;i++){f.step(300);for(const t of read())seen.add(t);assert.ok(b.children.length<=3);}
  assert.deepEqual([...seen].sort(),[...messages].sort());
  f.step(18000);assert.equal(b.children.length,0);
  f.observe({...base,detail:messages[4],independentRootReply:{id:'5'.repeat(24),status:'reply'}});
  assert.equal(b.children.length,0,'repeat poll does not revive an expired true result');
  assert.equal(f.commands.length,0);
});

test('ordinary actual clarification persists through interim audio and closes on the next accepted Root input without a command',()=>{
  const f=fixture(),b=f.$('task-briefs'),id='a'.repeat(24),ordinary={available:true,connected:true,voiceAvailable:true};
  const base={...nativeMode,phase:'done',taskId:null,receiptCurrent:false,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:ordinary,
    replySource:'local_clarification',detail:'你想旅行几天？',independentRootReply:{id,status:'clarify'},independentRootDiagnostic:'reply_published'};
  f.observe(base);const question=b.children[0];assert.ok(question);assert.equal(question.dataset.fixed,'true');
  f.step(60000);assert.equal(b.children[0],question);
  f.observe({...base,voice:{available:true,active:true,stage:'instruction',captureRevision:4,ordinaryStage:'speech'}});
  assert.equal(b.children[0],question,'partial speech is not an accepted answer');
  f.observe({...base,phase:'thinking',replySource:null,detail:'正在理解你的话。',independentRootReply:undefined,independentRootDiagnostic:'model_waiting',localReplyId:'b'.repeat(24)});
  assert.ok(!b.children.includes(question),'accepted new input supersedes only the old question');
  assert.equal(f.commands.length,0,'automatic closure cannot stop tasks, mic or TTS itself');
});

test('ordinary actual DSH completed navigation remains clickable but unattended completion expires without a manual X',()=>{
  const f=fixture(),b=f.$('task-briefs'),ordinary={available:true,connected:true,voiceAvailable:true};
  const done={...plainOfficialState(['accepted','handoff','sdk_received','model_step','text_formed','reply']),officialOrdinaryInput:ordinary};
  const nav={taskId:done.dshTextTurn.taskId,revision:done.dshTextTurn.revision,turn:done.dshTextTurn.turn,title:'虚构可点击会话',available:true};
  f.observe({...done,officialTaskNavigation:nav});
  const card=b.children[0];assert.ok(card);assert.equal(typeof card.children[0].onclick,'function');
  assert.equal(card.dataset.fixed,'false');
  f.step(16000);assert.equal(b.children.length,0);
  f.observe({...done,officialTaskNavigation:nav});assert.equal(b.children.length,0);assert.equal(f.commands.length,0);
});

test('ordinary exact visual permission prompt stays fixed only while actual consent is required',()=>{
  const f=fixture(),b=f.$('task-briefs'),id='9'.repeat(32),ordinary={available:false,connected:true,voiceAvailable:true};
  const base={...nativeMode,phase:'thinking',taskId:null,receiptCurrent:false,dshTextReceiver:'deepseek',independentRoot:true,officialOrdinaryInput:ordinary};
  const live=(stage,detail)=>({...base,detail,independentRootWork:{taskId:id,revision:1,kind:'visual',status:'running',stage}});
  f.observe(live('desktop_policy_modal','请在系统弹窗确认桌面操作 · ABCDEF'));
  const prompt=b.children[0];assert.ok(prompt);assert.equal(prompt.dataset.fixed,'true');
  f.step(60000);assert.equal(b.children[0],prompt);
  f.observe(live('waiting_model','正在理解当前桌面…'));assert.ok(b.children.length<=3);
  assert.ok(!b.children.some(c=>c.children[0].children[1].textContent.includes('ABCDEF')));
  assert.equal(b.children[0].dataset.fixed,'false');
  f.step(16000);assert.equal(b.children.length,0);assert.equal(f.commands.length,0);
});
