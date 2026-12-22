// node --test desktop/pet/tests/test_voice_caption_tail.cjs
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

function fixture(forward=()=>{}){
  const nodes = new Map(), dispatched = [], events = [], keys = new Map();
  const no = () => {};
  function get(id){
    if(!nodes.has(id))nodes.set(id,{
      hidden: false, disabled: false, value: '', dataset: {}, textContent: '',
      style:{getPropertyValue: () => '', setProperty:no}, listeners:{},
      addEventListener(k,f){this.listeners[k]=f},
      attributes:{}, setAttribute(k,v){this.attributes[k]=v}, querySelector: () => get(id+'-child'), querySelectorAll: () => [],
      focus(){document.activeElement=this}, contains: () => false,
    });
    return nodes.get(id);
  }
  const window = {addEventListener:no, dispatchEvent:event => {dispatched.push(event.type);events.push(event);forward(event);return false;}};
  const document = {
    getElementById:get, body:get('body'), addEventListener:(k,fn)=>keys.set(k,fn), hasFocus: () => true
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../web/pet.js'),'utf8'),{
    window, document, sessionStorage:{getItem:()=>null,setItem:no},
    matchMedia:()=>({matches:false,addEventListener:no}),
    CSS:{supports:()=>false}, MutationObserver:class{observe(){}},
    Event, CustomEvent:class {constructor(type,opts){this.type=type;this.detail=opts.detail}}, innerWidth:800, innerHeight:600
  });
  const render = (partial,stage='instruction',active=true,more={}) => window.XukongPet.render({
    phase:'idle', voice:{partial, stage, active, hint:'请说指令', available:true, captureRevision:1,
                        prompt:'speak', ...(more.voice ?? {})},
    ...(more.state ?? {})
  });
  return {get,dispatched,events,render,actual:window.XukongPet.render,close:()=>window.XukongPet.close(),open:()=>window.XukongPet.open(),
    escape:(isTrusted=true)=>keys.get('keydown')({key:'Escape',isTrusted,preventDefault:no})};
}

const label = '临时转写（未发送）　';

test('long previews show the newest 36 characters, not the tail of an old prefix',()=>{
  const {get,render,dispatched}=fixture();
  get('message').value='手工草稿';
  const phrase='，先不要保存';
  const full='中'.repeat(350)+phrase;
  render(full);
  assert.equal(get('voice-status').textContent,label+'…'+full.slice(-36));
  const revision=full.replace(phrase,'，等我确认再继续');
  render(revision);
  assert.equal(get('voice-status').textContent,label+'…'+revision.slice(-36));
  assert.equal(get('message').value,'手工草稿');
  assert.equal(get('voice-draft-text').textContent,'');
  assert.deepEqual(dispatched,['xukong-pet-ready']);
});

test('a tail of supplementary characters keeps each whole character',()=>{
  const {get,render}=fixture();
  const tail='🌌'.repeat(35)+'停';
  render('🚀'.repeat(170)+tail);
  assert.equal(get('voice-status').textContent,label+'…'+tail);
  assert.equal(Array.from(get('voice-status').textContent.slice(label.length+1)).length,36);
});

test('exact-width previews do not add an ellipsis; empty and unrelated states show the hint',()=>{
  const {get,render}=fixture();
  const full='🌌'.repeat(36);
  render(full);
  assert.equal(get('voice-status').textContent,label+full);
  render('');
  assert.equal(get('voice-status').textContent,'请说指令');
  render('临时内容','decoding');
  assert.equal(get('voice-status').textContent,'请说指令');
  render('临时内容','instruction',false);
  assert.equal(get('voice-status').textContent,'请说指令');
});

test('collapsed dock shows the current invitation and editable draft, never its private text',()=>{
  const f=fixture(); f.close();
  f.render('虚构的局部文字');
  assert.equal(f.get('small-label').textContent,'请说指令');
  assert.match(f.get('summon').attributes['aria-label'],/请说指令/);
  assert.equal(f.get('panel').hidden,true);
  f.render('', 'instruction',true,{voice:{prompt:'possible'}});
  assert.equal(f.get('small-label').textContent,'可能已唤醒');
  f.render('', 'decoding');
  assert.equal(f.get('small-label').textContent,'识别中');
  f.render('', 'wake',true,{state:{voiceDraft:{id:'private-id',text:'虚构的草稿'}}});
  assert.equal(f.get('small-label').textContent,'听写待核对');
  assert.doesNotMatch(f.get('summon').attributes['aria-label'],/虚构的草稿/);
  f.render('', 'off',false,{voice:{captureRevision:2},state:{voiceDraft:null}});
  assert.equal(f.get('small-label').textContent,'虚空叩问');
  assert.deepEqual(f.dispatched,['xukong-pet-ready']);
});

test('trusted Esc with focus on the collapsed pet mutes only the current shown capture',()=>{
  const f=fixture(); f.close();
  f.render('');
  f.get('message').value='手动输入不会被改变';
  f.get('message').focus(); f.escape(); // other focus must not mute
  assert.equal(f.events.length,1);
  f.get('summon').focus(); f.escape(false);
  assert.equal(f.events.length,1);
  f.escape(); f.escape(); // pending request is single-flight
  const command=f.events[1];
  assert.deepEqual(JSON.parse(JSON.stringify(command.detail)),{
    kind:'voice_capture',enabled:false,captureRevision:1,
  });
  assert.equal(f.events.length,2);
  assert.match(f.get('small-label').textContent,/关麦待确认/);
  command.hostAck('accepted');
  f.render('旧套件中仍在路上的字');
  assert.match(f.get('small-label').textContent,/关麦待确认/);
  f.render('', 'off',false,{voice:{captureRevision:3}});
  assert.equal(f.get('small-label').textContent,'虚空叩问');
  assert.equal(f.get('message').value,'手动输入不会被改变');
});

test('an active task keeps visual precedence and owns the existing Esc action',()=>{
  const f=fixture(); f.close();
  f.render('', 'instruction',true,{state:{phase:'acting',taskId:'test-operation'}});
  assert.equal(f.get('small-label').textContent,'执行中');
  f.get('summon').focus();f.escape();
  assert.equal(f.events.at(-1).detail.kind,'stop');
  assert.equal(f.events.at(-1).detail.taskId,'test-operation');
});

test('an Enter held across failed startup and dependency recovery cannot retry capture',()=>{
  const f=fixture();f.open();
  const button=f.get('voice');button.focus();
  const key=(kind,repeat=false)=>button.listeners[kind]?.({key:'Enter',isTrusted:true,repeat,preventDefault(){}});
  f.render('', 'off',false,{voice:{captureRevision:1}});
  key('keydown');
  button.onclick({isTrusted:true,detail:0});
  f.events.at(-1).hostAck('accepted');
  f.render('', 'error',false,{voice:{hint:'本机中文转写模型或识别组件未就绪。',captureRevision:3}});
  key('keydown',true);  // old held Enter; emulate its trusted default click as well
  button.onclick({isTrusted:true,detail:0});
  assert.equal(f.events.length,2,'holding the original key must not retry or reopen the device');
  key('keyup');key('keydown');
  button.onclick({isTrusted:true,detail:0});
  assert.deepEqual(JSON.parse(JSON.stringify(f.events.at(-1).detail)),
                   {kind:'voice_capture',enabled:true,captureRevision:3});
  assert.equal(f.events.length,3);
});

test('Space and pointer presses cannot open a newer capture revision than the one shown',()=>{
  for(const kind of ['space','mouse']){
    const f=fixture();f.open();
    const button=f.get('voice');button.focus();
    f.render('', 'wake',true,{voice:{captureRevision:3}});
    const pointer={isTrusted:true,button:0,isPrimary:true,pointerId:5,pointerType:'mouse',detail:1};
    const space={key:' ',isTrusted:true,repeat:false,preventDefault(){}};
    if(kind==='mouse')button.listeners.pointerdown?.(pointer);
    else button.listeners.keydown?.(space);
    // A separate lock/revoke advances the Host while this physical press is held.
    f.render('', 'off',false,{voice:{captureRevision:5}});
    if(kind==='space')button.listeners.keyup?.(space);
    button.onclick(kind==='mouse'?pointer:{isTrusted:true,detail:0});
    assert.equal(f.events.length,1,'an old gesture cannot change direction from mute to open');
    if(kind==='mouse')button.listeners.pointerdown?.(pointer);
    else button.listeners.keydown?.(space);
    button.onclick(kind==='mouse'?pointer:{isTrusted:true,detail:0});
    assert.deepEqual(JSON.parse(JSON.stringify(f.events.at(-1).detail)),
                     {kind:'voice_capture',enabled:true,captureRevision:5});
  }
});

test('a delayed Space release after blur cannot become a direct accessibility open',()=>{
  const f=fixture();f.open();f.render('', 'off',false,{voice:{captureRevision:7}});
  const button=f.get('voice');button.focus();
  const space={key:' ',isTrusted:true,repeat:false,preventDefault(){}};
  button.listeners.keydown?.(space);
  button.listeners.blur?.();
  button.listeners.keyup?.(space);
  button.onclick({isTrusted:true,detail:0});
  assert.equal(f.events.length,1);
  button.onclick({isTrusted:true,detail:0});
  assert.equal(f.events.at(-1).detail.enabled,true,'next standalone trusted accessibility activation still works');
});

test('fresh pointer and direct assistive mute remain available for the current revision',()=>{
  for(const input of ['pointer','assistive','untracked-mute']){
    const f=fixture();f.open();
    f.render('', 'wake',true,{voice:{captureRevision:6}});
    const button=f.get('voice'), mouse={isTrusted:true,pointerId:3,pointerType:'mouse',button:0,detail:1};
    if(input==='pointer')button.listeners.pointerdown?.(mouse);
    button.onclick(input==='assistive'?{isTrusted:true,detail:0}:mouse);
    assert.deepEqual(JSON.parse(JSON.stringify(f.events.at(-1).detail)),
                     {kind:'voice_capture',enabled:false,captureRevision:6});
  }
});
test('direct assistive activation can start capture without a manufactured pointer or key',()=>{
  const f=fixture();f.open();f.render('', 'off',false,{voice:{captureRevision:7}});
  const button=f.get('voice');
  button.onclick({isTrusted:true,pointerId:3,pointerType:'mouse',button:0,detail:1});
  assert.equal(f.events.length,1,'an untracked pointer click is not an open gesture');
  button.onclick({isTrusted:true,detail:0});
  assert.deepEqual(JSON.parse(JSON.stringify(f.events.at(-1).detail)),
                   {kind:'voice_capture',enabled:true,captureRevision:7});
});

test('a fresh urgent mute of a proven newer active capture can overtake a delayed enable ACK',()=>{
  for(const via of ['pointer','escape']){
    const f=fixture();f.open();
    f.render('', 'off',false,{voice:{captureRevision:5}});
    const button=f.get('voice');button.onclick({isTrusted:true,detail:0});
    const opening=f.events.at(-1);
    assert.equal(opening.detail.enabled,true);
    f.render('', 'instruction',true,{voice:{captureRevision:6}});
    const physical={isTrusted:true,pointerType:'mouse',pointerId:9,button:0,detail:1};
    const close=()=>{
      if(via==='escape'){
        f.close();f.get('summon').focus();f.escape();
      }else{
        button.listeners.pointerdown(physical);button.onclick(physical);
      }
    };
    close();
    assert.equal(f.events.length,3,'current urgent mute must not wait for the old enable response');
    const closing=f.events.at(-1);
    assert.deepEqual(JSON.parse(JSON.stringify(closing.detail)),
                     {kind:'voice_capture',enabled:false,captureRevision:6});
    opening.hostAck('accepted');  // late open acknowledgment cannot retire the still-pending mute
    close();
    assert.equal(f.events.length,3);
    closing.hostAck('accepted');
  }
});

const fixtureOrigin=process.env.XK_DOCK_HTTP_ORIGIN;
if(fixtureOrigin) test('Linux CLI loopback Host drives the collapsed dock voice round trip',async()=>{
  const {writeFileSync}=require('node:fs');
  const url=new URL(fixtureOrigin);
  assert.equal(url.origin,fixtureOrigin);
  assert.equal(url.protocol,'http:');
  assert.equal(url.hostname,'127.0.0.1');
  assert.ok(url.port);
  const headers={'X-Xukong-Key':process.env.XK_DOCK_HTTP_TOKEN};
  const requests=[];
  const f=fixture(event=>{
    if(event.type!=='xukong-command')return;
    assert.equal(event.detail.kind,'voice_capture','this test permits no task/external command');
    requests.push(fetch(url.origin+'/api/command',{method:'POST',
      headers:{...headers,Origin:url.origin,'Content-Type':'application/json'},
      body:JSON.stringify(event.detail),signal:AbortSignal.timeout(1000)})
      .then(res=>{assert.equal(res.status,200);event.hostAck('accepted');}));
  });
  async function waitFor(chip) {
    const budget=performance.now()+2800;
    for(;;) {
      const res=await fetch(url.origin+'/api/state',{headers,signal:AbortSignal.timeout(1000)});
      assert.equal(res.status,200);
      const state=await res.json();
      f.actual(state);
      if(f.get('small-label').textContent===chip)return state;
      assert.ok(performance.now()<budget,'expected '+chip+'; saw '+f.get('small-label').textContent);
      await new Promise(resolve=>setTimeout(resolve,25));
    }
  }
  f.open();
  await waitFor('虚空叩问');
  f.get('voice').onclick({isTrusted:true});
  await requests[0];
  f.close();
  await waitFor('待唤醒');
  const invited=await waitFor('请说指令');
  assert.equal(invited.voice.prompt,'speak');
  assert.equal(f.get('panel').hidden,true);
  writeFileSync(path.join(process.env.XK_DOCK_MARKERS,'wake-displayed'),'');
  const drafted=await waitFor('听写待核对');
  assert.equal(drafted.voiceDraft.text,'不要发送，改成手工核对');
  assert.equal(drafted.taskId,null);
  assert.equal(drafted.receipt,null);
  f.get('summon').focus(); f.escape();
  await requests[1];
  const closed=await waitFor('虚空叩问');
  assert.equal(closed.voice.stage,'off');
  assert.equal(closed.voice.hint,'麦克风已关闭。');
  assert.equal(closed.voiceDraft,null);
  assert.equal(requests.length,2);
});

if(fixtureOrigin) test('Linux CLI mic recovery requires a fresh gesture and preserves an urgent mute',async()=>{
  const url=new URL(fixtureOrigin);
  assert.match(url.origin,/^http:\/\/127\.0\.0\.1:\d+$/);
  const marker=name=>path.join(process.env.XK_DOCK_MARKERS,name);
  const headers={'X-Xukong-Key':process.env.XK_DOCK_HTTP_TOKEN};
  const declarations=[], waits=[];
  let openedAck;
  async function req(payload) {
    const options=payload?{method:'POST',headers:{...headers,Origin:url.origin,'Content-Type':'application/json'},
                           body:JSON.stringify(payload)}:{headers};
    return fetch(url.origin+(payload?'/api/command':'/api/state'),{
      ...options,signal:AbortSignal.timeout(1000)
    });
  }
  const f=fixture(e=>{
    if(e.type!=='xukong-command')return;
    assert.equal(e.detail.kind,'voice_capture');
    declarations.push(e.detail);
    const index=declarations.length;
    waits.push(req(e.detail).then(res=>{
      assert.equal(res.status,200);
      if(index===2)openedAck=()=>e.hostAck('accepted'); // Hold only the UI ACK, not the real Host response.
      else e.hostAck('accepted');
    }));
  });
  async function snapshot(){
    const res=await req();assert.equal(res.status,200);
    const data=await res.json();f.actual(data);return data;
  }
  async function until(predicate){
    const end=performance.now()+2800;
    while(!(await predicate())){
      assert.ok(performance.now()<end,'no microphone transition before test deadline');
      await new Promise(resolve=>setTimeout(resolve,20));
    }
  }
  f.open();
  await snapshot();
  const button=f.get('voice');button.focus();
  const key=(kind,repeat=false)=>button.listeners[kind]?.({
    key:'Enter',isTrusted:true,repeat,preventDefault(){}
  });
  key('keydown');button.onclick({isTrusted:true,detail:0});await waits[0];
  await until(async()=> (await snapshot()).voice.stage==='error');
  assert.match(f.get('voice-status').textContent,/本机中文转写模型或识别组件未就绪|语音已停止/);
  const text=await req({kind:'text',text:'你能做什么'});assert.equal(text.status,200);
  assert.match((await snapshot()).detail,/本机文字/);
  fs.writeFileSync(marker('restore-dependency'),'');
  await until(()=>fs.existsSync(marker('dependency-restored')));
  // A recovered dependency alone and a repeat from the old Enter press are not opening gestures.
  await new Promise(resolve=>setTimeout(resolve,100));
  const failed=await snapshot();
  assert.equal(failed.voice.stage,'error');
  key('keydown',true);button.onclick({isTrusted:true,detail:0});
  assert.equal(declarations.length,1);
  key('keyup');key('keydown');button.onclick({isTrusted:true,detail:0});await waits[1];
  assert.equal(declarations[1].captureRevision,failed.voice.captureRevision);
  key('keyup');
  await until(async()=> (await snapshot()).voice.stage==='instruction');
  fs.writeFileSync(marker('wake-displayed'),'');
  const gesture={isTrusted:true,pointerType:'mouse',pointerId:8,button:0,detail:1};
  button.listeners.pointerdown(gesture);button.onclick(gesture);await waits[2];
  assert.equal(declarations[2].enabled,false,'an unchanged explicit mute always reaches Host');
  openedAck();
  await until(async()=> (await snapshot()).voice.stage==='off');
  assert.equal(declarations.length,3);
});
