'use strict';
// Actual pet.js and bridge.js over a minimal DOM; controlled responses, no devices.
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const test=require('node:test');
const web=process.env.XUKONG_DRAFT_WEB || path.join(__dirname,'../web');
const html=fs.readFileSync(path.join(web,'index.html'),'utf8');
const source=fs.readFileSync(path.join(web,'pet.js'),'utf8');
const bridge=fs.readFileSync(path.join(web,'bridge.js'),'utf8');
const draftText='同一条虚构听写';
const voice={available:true,active:true,stage:'wake',hint:'',captureRevision:3};
const snap=id=>({phase:'idle',voice,voiceDraft:{id,text:draftText}});
const facts=process.env.XUKONG_DRAFT_FIXTURE?JSON.parse(process.env.XUKONG_DRAFT_FIXTURE):{
  a:snap('a'.repeat(24)),b:snap('b'.repeat(24)),c:snap('c'.repeat(24)),sparse:null,
  rejected:{status:409,body:{ok:false}},accepted:{status:200,body:{ok:true}}
};
const WAIT='正在确认这条听写，尚未填入。';
const REJECT='本机拒绝了这次领取，没有填入输入框。请查看当前草稿。';
const UNKNOWN='未能确认是否领取这条听写；没有填入输入框。';
const NO_FILL='本机已确认领取，但这条听写没有填入输入框。';
const done=()=>new Promise(resolve=>setImmediate(resolve));
function fixture(first) {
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


  const posted=[], memory=new Map(), listeners=new Map();
  let clock=100;
  const w={addEventListener(k,fn){listeners.set(k,fn)},dispatchEvent(e){
    listeners.get(e.type)?.(e); return !e.defaultPrevented;
  }};
  const ctx=vm.createContext({document:doc,window:w,CSS:{supports(){return true}},
    matchMedia:()=>({matches:false,addEventListener(){}}),sessionStorage:{
      getItem:key=>memory.get(key),setItem:(k,v)=>memory.set(k,v)},
    MutationObserver:class {observe(){}}, Event:class {constructor(type){this.type=type}},
    CustomEvent:class{constructor(type,opt){this.type=type;this.detail=opt.detail}
      preventDefault(){this.defaultPrevented=true}},
    AbortController, location:{hash:'#'+'x'.repeat(43),pathname:'/'}, history:{replaceState(){}},
    performance:{now:()=>clock}, innerWidth:600,innerHeight:500,setTimeout:()=>1,clearTimeout(){},
    fetch:(url,options)=>{
      if(url==='/api/state')return Promise.resolve({ok:true,json:async()=>first});
      assert.equal(url,'/api/command');
      return new Promise((resolve,reject)=>posted.push({data:JSON.parse(options.body),reject,
        reply:({status,body})=>resolve({status,ok:status===200,json:async()=>body})}));
    }
  });
  vm.runInContext(source,ctx);vm.runInContext(bridge,ctx);
  w.XukongPet.open();
  return {$,w,posted,doc,setClock:v=>{clock=v},
    text:()=>$('message').value, notice:()=>$('notice').textContent,
    draw:state=>w.XukongPet.render(state),
    click:options=>$('use-voice-draft').onclick({isTrusted:true,detail:0,...options}),
    draftEvent:(type,options)=>$('use-voice-draft').listeners[type]?.({isTrusted:true,...options}),
    visibility:hidden=>{doc.hidden=hidden;keys.get('visibilitychange')?.()},
    blur:()=>listeners.get('blur')?.(),
    input:v=>{$('message').value=v;$('message').listeners.input({isTrusted:true})}};
}

async function currentTake(first=facts.a) {
  const f=fixture(first);await done();
  f.click();
  assert.equal(f.notice(),WAIT);
  assert.equal(f.posted.length,1);
  assert.deepEqual(f.posted[0].data,{kind:'take_voice_draft',draftId:first.voiceDraft.id});
  assert.equal(f.text(),'');
  return f;
}

test('old explicit 409 after a same-text new ID explains no fill; next draft stays manual',async()=>{
  const f=await currentTake();
  if(facts.sparse)f.draw(facts.sparse);
  f.draw(facts.b);
  f.posted[0].reply(facts.rejected);await done();
  assert.equal(f.notice(),REJECT);
  assert.equal(f.text(),'');assert.equal(f.posted.length,1);
  assert.equal(f.$('voice-draft').hidden,false);
  f.click();
  assert.deepEqual(f.posted[1].data,{kind:'take_voice_draft',draftId:facts.b.voiceDraft.id});
  assert.equal(f.text(),'');assert.equal(f.posted.length,2);
});

test('known refusal after omission and before next full snapshot clears old card',async()=>{
  const f=await currentTake();
  if(facts.sparse)f.draw(facts.sparse);
  else {const {voice,voiceDraft,...sparse}=facts.a;f.draw(sparse);}
  f.posted[0].reply(facts.rejected);await done();
  assert.equal(f.notice(),REJECT);assert.equal(f.$('voice-draft').hidden,true);
  f.draw(facts.b);
  assert.equal(f.$('use-voice-draft').disabled,false);
  assert.equal(f.posted.length,1);assert.equal(f.text(),'');
});

test('disconnect, malformed positive and timeout after invalidation never assert consumption',async()=>{
  for(const mode of ['disconnect','malformed','timeout']){
    const f=await currentTake();f.draw(facts.b);f.input('保留用户输入');
    if(mode==='disconnect')f.posted[0].reject(Error('offline'));
    if(mode==='malformed')f.posted[0].reply({status:200,body:{ok:false}});
    if(mode==='timeout'){f.setClock(3300);f.posted[0].reply(facts.accepted);}
    await done();
    assert.equal(f.notice(),mode==='timeout'?'确认领取超时，未能确认是否领取；没有填入输入框。':UNKNOWN);
    assert.equal(f.posted.length,1);assert.equal(f.text(),'保留用户输入');
  }
});

test('accepted reply after user edits or a same-text new card cannot imply it filled',async()=>{
  for(const change of ['typing','newer']){
    const f=await currentTake(facts.b);
    if(change==='typing')f.input('保留用户输入');
    else f.draw(facts.c);
    f.posted[0].reply(facts.accepted);await done();
    assert.equal(f.notice(),NO_FILL);
    assert.equal(f.text(),change==='typing'?'保留用户输入':'');
    assert.equal(f.posted.length,1);
  }
});

test('late old ack after close/open or mic click never replaces the newer notice',async()=>{
  const f=await currentTake();f.w.XukongPet.close();f.w.XukongPet.open();
  f.w.XukongPet.noteRequest('面板里的一条新提示。');
  f.posted[0].reply(facts.rejected);await done();
  assert.equal(f.notice(),'面板里的一条新提示。');assert.equal(f.text(),'');assert.equal(f.posted.length,1);
  const mic=await currentTake(facts.b);mic.$('voice').onclick({isTrusted:true});
  assert.deepEqual(mic.posted.map(x=>x.data.kind),['take_voice_draft','voice_capture']);
  assert.deepEqual(mic.posted[1].data,{kind:'voice_capture',enabled:false,captureRevision:3});
  mic.posted[0].reply(facts.accepted);await done();
  assert.equal(mic.notice(),'已请求关闭麦克风。');assert.equal(mic.text(),'');
  assert.equal(mic.posted.length,2);
});

test('a matching notice string from another owner is not authority to overwrite it',async()=>{
  const f=await currentTake();
  f.draw(facts.b);
  f.w.XukongPet.noteRequest(WAIT);
  f.posted[0].reply(facts.rejected);await done();
  assert.equal(f.notice(),WAIT);assert.equal(f.posted.length,1);assert.equal(f.text(),'');
});

test('confirmed matching handoff still fills exact text once with no auto-send',async()=>{
  const f=await currentTake(facts.b);
  f.draw({...facts.b,voiceDraft:null});
  f.posted[0].reply(facts.accepted);await done();
  assert.equal(f.text(),draftText);
  assert.match(f.notice(),/已填入待核对听写/);
  assert.equal(f.posted.length,1);
});

test('refreshing the same draft during a press preserves a single exact pointer take',async()=>{
  const f=fixture(facts.a);await done();
  f.draftEvent('pointerdown',{pointerId:7,button:0});
  f.draw({...facts.a,voiceDraft:{...facts.a.voiceDraft}});
  f.click({detail:1,pointerType:'mouse',pointerId:7});
  assert.deepEqual(f.posted.map(p=>p.data),[{kind:'take_voice_draft',draftId:facts.a.voiceDraft.id}]);
  f.posted[0].reply(facts.accepted);await done();
  assert.equal(f.text(),facts.a.voiceDraft.text);
});

test('cancelled or foreign pointer gestures never substitute the current card',async()=>{
  const f=fixture(facts.a);await done();
  f.draftEvent('pointerdown',{pointerId:7,button:0});
  f.draftEvent('pointercancel',{pointerId:7});
  f.click({detail:1,pointerType:'touch',pointerId:7});
  f.draftEvent('pointerdown',{pointerId:7,button:0});
  f.click({detail:1,pointerType:'touch',pointerId:8});
  assert.equal(f.posted.length,0);
  assert.equal(f.text(),'');
  f.click(); // A subsequent trusted assistive activation still works.
  assert.deepEqual(f.posted.map(p=>p.data),[{kind:'take_voice_draft',draftId:facts.a.voiceDraft.id}]);
});

test('an already-held Enter and a user edit cannot take a replacement card',async()=>{
  const f=fixture(facts.a);await done();
  f.draftEvent('keydown',{key:'Enter'});
  f.click();
  f.draw(facts.b);
  f.posted[0].reply(facts.rejected);await done();
  f.draftEvent('keydown',{key:'Enter',repeat:true});
  f.click();
  assert.equal(f.posted.length,1);
  f.draftEvent('keyup',{key:'Enter'});
  f.draftEvent('pointerdown',{pointerId:1,button:0});
  f.input('手写输入');
  f.click({detail:1,pointerType:'mouse',pointerId:1});
  assert.equal(f.posted.length,1);
  assert.equal(f.text(),'手写输入');
});

test('cancelled Space remains blocked after keyup, including a newly visible empty composer',async()=>{
  for(const reason of ['hidden','blur','edit']){
    const f=fixture(facts.a);await done();
    f.draftEvent('keydown',{key:' '});
    if(reason==='hidden')f.visibility(true);
    else if(reason==='blur')f.blur();
    else {f.input('尚未发送的手写输入');f.input('');}
    f.draw(facts.b);
    f.visibility(false);
    assert.equal(f.text(),'');
    assert.equal(f.$('panel').hidden,false);
    assert.equal(f.$('use-voice-draft').disabled,false);
    f.draftEvent('keyup',{key:' '});
    // The browser sends keyboard click after keyup, not during keydown.
    f.click();
    assert.equal(f.posted.length,0,reason+' must not convert the cancelled key release into an activation for B');
    f.draftEvent('keydown',{key:' '});
    f.draftEvent('keyup',{key:' '});
    f.click();
    assert.deepEqual(f.posted.map(x=>x.data),[{kind:'take_voice_draft',draftId:facts.b.voiceDraft.id}]);
  }
});

test('if a cancelled Space produces no keyboard click, withhold one ambiguous direct activation',async()=>{
  const f=fixture(facts.a);await done();
  f.draftEvent('keydown',{key:' '});f.blur();
  f.draw(facts.b);
  f.draftEvent('keyup',{key:' '});
  // This is an independent assistive click in the fixture, but the event
  // itself cannot be distinguished from a delayed Space click.
  f.click();
  assert.equal(f.posted.length,0,'one indistinguishable activation is conservatively withheld');
  f.click();
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'take_voice_draft',draftId:facts.b.voiceDraft.id}]);
});

test('a stale Space click and an unrelated pointer do not consume each other’s gesture',async()=>{
  const cancelled=async()=>{
    const f=fixture(facts.a);await done();
    f.draftEvent('keydown',{key:' '});
    f.blur();
    f.draw(facts.b);
    return f;
  };
  const pointer={detail:1,pointerType:'mouse',pointerId:7};
  const f=await cancelled();
  f.draftEvent('pointerdown',{pointerId:7,button:0});
  f.draftEvent('keyup',{key:' '});
  f.click();
  assert.equal(f.posted.length,0,'an older keyboard click is not the fresh pointer release');
  f.click(pointer);
  assert.equal(f.posted.length,0,'an ambiguous mixed gesture must be restarted explicitly');
  f.draftEvent('pointerdown',{pointerId:7,button:0});
  f.click(pointer);
  assert.deepEqual(f.posted.map(x=>x.data),[{kind:'take_voice_draft',draftId:facts.b.voiceDraft.id}]);

  const g=await cancelled();
  g.click(pointer); // Not preceded by a corresponding pointer-down.
  g.draftEvent('keyup',{key:' '});
  g.click();
  assert.equal(g.posted.length,0,'an unrelated pointer click cannot spend the cancelled Space');
  g.click();
  assert.deepEqual(g.posted.map(x=>x.data),[{kind:'take_voice_draft',draftId:facts.b.voiceDraft.id}]);
});
