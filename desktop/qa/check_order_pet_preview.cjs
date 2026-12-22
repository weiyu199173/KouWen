'use strict';
// Actual Host on 127.0.0.1 and actual application JS. Only DOM/timer scheduling
// is doubled; capability headers and results go over the real loopback wire.
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path');
const vm=require('node:vm'), test=require('node:test'), {spawn}=require('node:child_process');
const {once}=require('node:events'), readline=require('node:readline');
const web=path.resolve(__dirname,'../pet/web');
const read=name=>fs.readFileSync(path.join(web,name),'utf8');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const until=async(predicate)=>{
  const end=performance.now()+3000;
  do{if(predicate())return;await sleep(5);}while(performance.now()<end);
  assert.fail('fictional loopback transition did not settle');
};
function target(){
  const listeners=new Map();
  return {addEventListener(k,fn){const list=listeners.get(k)||[];list.push(fn);listeners.set(k,list)},
    fire(k,e={}){for(const fn of listeners.get(k)||[])fn(e)}};
}
async function withHost(fn,withLocalReply=false){
  const voiceGesture=['voice-draft-gesture','voice-draft-gesture-planner'].includes(withLocalReply);
  const module=withLocalReply==='order-history-draft'?'desktop.grounding.test_order_pet_preview':voiceGesture?'desktop.qa.voice_draft_gesture_fixture':['native-candidate','native-fence','native-stale-task','native-cross-lanes'].includes(withLocalReply)?'desktop.smoke.test_qt_candidate_preview':withLocalReply==='planner'?'desktop.grounding.test_plan_preview_fixture':['spoken','spoken-planner'].includes(withLocalReply)?'desktop.qa.order_spoken_preview_fixture':withLocalReply?'desktop.qa.local_reply_order_stop_fixture':'desktop.grounding.test_order_pet_preview';
  const p=spawn('python3',['-B','-m',module,withLocalReply==='order-history-draft'?'--draft-fixture':'--fixture',...(['spoken-planner','voice-draft-gesture-planner'].includes(withLocalReply)?['--planner']:withLocalReply==='native-fence'?['--voice-fence']:withLocalReply==='native-stale-task'?['--scoped-task-preview']:withLocalReply==='native-cross-lanes'?['--cross-lanes']:[])],
    {cwd:path.resolve(web,"../../.."),stdio:['pipe','pipe','pipe']});
  const exit=once(p,'exit'), stream=readline.createInterface({input:p.stdout});
  let errors='';
  p.stderr.on('data',x=>errors+=x);
  try{
    const start=await Promise.race([once(stream,'line'),exit.then(()=>[null])]);
    assert.ok(start[0],errors||'fictional Host did not start');
    const config=JSON.parse(start[0]); // do not print credentials
    assert.match(config.origin,/^http:\/\/127\.0\.0\.1:\d+$/);
    const holds=new Map(), beforeHost=new Map();
    let drop=false, droppedTaskStop=null;
    const calls=[];
    async function wire(route,opts={}){
      const body=opts.body&&JSON.parse(opts.body);
      const row={route,kind:body?.kind,localStop:body?.kind==='stop'&&Object.hasOwn(body,'localReplyId')};
      calls.push(row);
      const headers={...opts.headers,Origin:config.origin};
      const type=row.localStop?'local-stop':row.kind??route;
      if(beforeHost.has(type)){
        const gate=beforeHost.get(type);
        beforeHost.delete(type);
        await new Promise(resolve=>{gate.release=resolve});
      }
      const actual=await fetch(config.origin+route,{...opts,headers});
      row.status=actual.status;
      if(holds.has(type)){
        const gate=holds.get(type);
        holds.delete(type);
        const body=await actual.text();
        await new Promise(resolve=>{gate.release=resolve});
        return new Response(body,{status:actual.status});
      }
      if(drop&&route==='/api/state')throw Error('fixture state transport lost');
      if(droppedTaskStop===row.kind&&route==='/api/command')throw Error('fixture command receipt lost');
      return actual;
    }
    const state=async()=>{
      const packet=await wire('/api/state',{headers:{'X-Xukong-Key':config.key}});
      assert.equal(packet.status,200);
      return packet.json();
    };
    const command=(body)=>wire('/api/command',{method:'POST',body:JSON.stringify(body),headers:{
      'X-Xukong-Key':config.key,'Content-Type':'application/json'}});
    function hold(kind){const q={release:null};holds.set(kind,q);return q}
    async function fixture(body){
      assert(withLocalReply);
      const reply=once(stream,'line');
      p.stdin.write(JSON.stringify(body)+'\n');
      const finished=await Promise.race([reply,exit.then(()=>[null])]);
      assert.ok(finished[0],errors||'fictional Host exited before its private test response');
      return JSON.parse(finished[0]);
    }
    await fn({key:config.key,wire,state,command,calls,hold,fixture,
      holdBefore(kind){const q={release:null};beforeHost.set(kind,q);return q},
      holdPrepare:()=>hold('prepare'),dropState(v){drop=v},dropTaskStop(kind){droppedTaskStop=kind}});
  } finally {
    stream.close();
    p.stdin.end();
    const [code]=await exit;
    assert.equal(code,0,errors||'fictional Host failed');
  }
}
function observer(host, sharedCapture=false){
  const doc=target(), win=target(), orders=target(), demo={open:true}, candidate={textContent:''}, attrs={};
  const button={setAttribute(k,v){attrs[k]=v}};
  const painted=[], plan={hidden:true,textContent:''};
  const rows=['同名星图 A-017','同名星图 B-025'].map((textContent,i)=>{
    const classes=new Set();
    return {textContent,contains(node){return node===this},dataset:{row:String(i+1)},
      classList:{add(k){classes.add(k);if(k==="hit")painted.push(i)},
        remove:k=>classes.delete(k),contains:k=>classes.has(k)},
      getBoundingClientRect(){const y=orders.children.indexOf(this)*50;return {left:0,top:y,right:100,bottom:y+50}}};
  });
  Object.assign(orders,{children:[...rows],clientWidth:100,offsetWidth:100,clientHeight:100,offsetHeight:100,
    prepend:row=>{orders.children=[row,...orders.children.filter(x=>x!==row)]},
    getBoundingClientRect:()=>({left:0,top:0,width:100,height:100})});
  const notes=[];
  const note={get textContent(){return notes.at(-1)||''},set textContent(text){notes.push(text)}};
  const ids={orders,demo,candidate,reorder:{},cards:{},'order-preview-share':button,
    'order-preview-share-status':note,'order-plan-fixture':plan,
    'order-draft-source':target(),'order-draft-source-status':{textContent:''}};
  let focused=true, covered=false, video, holdBitmap=false, lastTimeline, trackStops=0;
  const bitmaps=[];
  const no=()=>{};
  function fixtureNode(){
    const obj=Object.assign(target(),{width:1,height:1,options:[{},{}],style:{},textContent:'',
      append:no,replaceChildren:no,classList:{remove:no,toggle:no},
      getBoundingClientRect:()=>({left:0,top:0,width:400,height:200})});
    obj.getContext=()=>({
      drawImage(input){obj.pixel=input.pixel;obj.image=input.image;obj.marker=null;},
      getImageData:()=>({data:[obj.pixel,0,0,255]}),
      arc(x,y){obj.marker=[x,y]},beginPath:no,stroke:no
    });
    obj.toBlob=cb=>cb({image:obj.image,pixel:obj.pixel});
    return obj;
  }
  const get=id=>ids[id] ?? (sharedCapture?(ids[id]=fixtureNode()):null);
  const track={readyState:'live',muted:false,getSettings:()=>({displaySurface:'window'}),stop:()=>trackStops++};

  Object.assign(doc,{visibilityState:'visible',hasFocus:()=>focused,elementFromPoint:(x,y)=>covered?null:orders.children[Math.floor(y/50)]||null,getElementById:get,
    createElement(tag){
      if(tag!=='video')return fixtureNode();
      // Deliver the initial video geometry before the first timestamped sample, as a loaded stream does.
      video={videoWidth:400,videoHeight:200,play:async()=>video.onresize(),requestVideoFrameCallback(fn){this.next=fn;}};
      return video;
    }
  });
  const ctx=vm.createContext({document:doc,window:win,AbortController,AbortSignal,performance,
    location:{hash:'',pathname:'/timeline'},history:{replaceState:no},sessionStorage:{getItem:()=>host.key},
    navigator:{mediaDevices:{getDisplayMedia:async()=>({getTracks:()=>[track],getVideoTracks:()=>[track]})}},
    createImageBitmap:blob=>{
      const image={...blob,width:400,height:200,close:no};
      if(!holdBitmap)return Promise.resolve(image);
      holdBitmap=false;
      return new Promise(resolve=>bitmaps.push(()=>resolve(image)));
    },
    MutationObserver:class{observe(){}},ResizeObserver:class{observe(){}},

    getComputedStyle:()=>({visibility:'visible',opacity:1}),
    setTimeout:(f,ms)=>sharedCapture&&ms===400?null:setTimeout(f,ms).unref(),clearTimeout,
    async fetch(url,opts){
      const reply=await host.wire(url,opts);
      if(url!=='/api/timeline')return reply;
      return {ok:reply.ok,json:async()=>{lastTimeline=await reply.json();return lastTimeline;}};
    }});
  vm.runInContext(read('order-preview.js'),ctx);
  vm.runInContext(read('order-demo.js'),ctx);
  if(sharedCapture)vm.runInContext(read('timeline.js'),ctx);
  const demoApi=sharedCapture?null:vm.runInContext('createOrderDemo',ctx)(host.key,()=>true);
  demo.ontoggle();
  return {initialReady:()=>until(()=>lastTimeline&&vm.runInContext('validClock()',ctx)),
    stageDraft:()=>win.fire('keydown',{isTrusted:true,shiftKey:true,code:'Enter',preventDefault(){}}),
    draftNote:()=>ids['order-draft-source-status'].textContent,plan,planKey:code=>win.fire('keydown',{isTrusted:true,shiftKey:code==='KeyP',code,preventDefault(){}}),demoApi,rows,painted,read:get,
    async poll(){await vm.runInContext('poll()',ctx);return lastTimeline;},
    start:()=>get('start').onclick({isTrusted:true}),
    endTrackQuietly(){track.readyState='ended';},trackStops:()=>trackStops,
    frame(image,pixel){const t=performance.now();Object.assign(video,{image,pixel});video.next(t,{presentationTime:t});return t;},
    capturePoint(x,y){const t=performance.now();get('live').fire('pointermove',
      {isTrusted:true,pointerType:'mouse',clientX:x,clientY:y});return t;},
    bounds:event=>vm.runInContext('onsetBounds('+JSON.stringify(event)+')',ctx),
    mark(){const a=get('anchor');return a.width>1&&a.marker?[a.image,...a.marker]:null;},
    holdBitmap(){holdBitmap=true;},pendingBitmaps(){return bitmaps.length;},releaseBitmap(){bitmaps.shift()();},
    link:()=>button.onclick({isTrusted:true}),linked:()=>attrs['aria-pressed']==='true',
    point:(y=20)=>orders.fire('pointermove',{isTrusted:true,pointerType:'mouse',clientX:10,clientY:y}),
    press:()=>win.fire('keydown',{isTrusted:true,code:'KeyP'}),
    cover:value=>{covered=value;},text:()=>candidate.textContent,note:()=>note.textContent,notes,
    reorder:()=>ids.reorder.onclick(),
    blur(){focused=false;win.fire('blur')},refocus(){focused=true},
    close(){demo.open=false;demo.ontoggle()},open(){demo.open=true;demo.ontoggle();}};
}
function pet(host){
  const nodes=new Map(), win=target();
  let doc, timer=null, pollTimer, nowOffset=0, focused=true;
  function node(id, raw=''){
    const attrs=Object.fromEntries([...raw.matchAll(/([\w-]+)="([^"]*)"/g)].map(x=>[x[1],x[2]]));
    return {id,attrs,hidden:/\s+hidden(?:\s|>|$)/.test(raw),textContent:'',
      value:attrs.value??'',type:attrs.type??'',min:attrs.min??'',max:attrs.max??'',dataset:{},
      style:{items:{},getPropertyValue(k){return this.items[k]??''},setProperty(k,v){this.items[k]=v}},
      get valueAsNumber(){return Number(this.value)},contains(x){return x===doc.activeElement},listeners:{},
      addEventListener(k,f){this.listeners[k]=f},querySelectorAll(){return []},querySelector(){return {textContent:''}},
      setAttribute(k,v){attrs[k]=String(v)},getAttribute(k){return attrs[k]},focus(){doc.activeElement=this}};
  }
  for(const match of read('index.html').matchAll(/<[A-Za-z][\w.-]*\b([^>]*?\sid="([^"]+)"[^>]*)>/g))
    nodes.set(match[2],node(match[2],match[1]));
  const $=id=>nodes.get(id)??null;
  doc={getElementById:$,body:node('body'),activeElement:null,hidden:false,hasFocus:()=>focused,
    addEventListener(){},createElement:()=>node('')};
  doc.body.append=n=>nodes.set(n.id,n);
  win.dispatchEvent=e=>{win.fire(e.type,e);return !e.defaultPrevented};
  const ctx=vm.createContext({document:doc,window:win,AbortController,AbortSignal,
    CSS:{supports:()=>true},matchMedia:()=>({matches:false,addEventListener(){}}),
    sessionStorage:{getItem:k=>k==='local-session-key'?host.key:null,setItem(){assert.fail('no preview storage')}},
    location:{hash:''},performance:{now:()=>performance.now()+nowOffset},
    MutationObserver:class{observe(){}},Event:class{constructor(type){this.type=type}},
    CustomEvent:class{
      constructor(type,options){this.type=type;this.detail=options.detail}
      preventDefault(){this.defaultPrevented=true}
    },
    innerWidth:650,innerHeight:530,
    setTimeout:(f,ms)=>{
      if(ms===300){pollTimer=f;return null;}
      if(ms<1201){timer=f;return null;}
      return setTimeout(f,ms).unref();
    },clearTimeout,fetch:host.wire});
  vm.runInContext(read('pet.js'),ctx);
  vm.runInContext(read('bridge.js'),ctx);
  win.XukongPet.open();
  return {status:()=>$('order-preview').textContent,hidden:()=>$('order-preview').hidden,
    async poll(){await until(()=>pollTimer);const f=pollTimer;pollTimer=null;await f();},
    expire(){nowOffset+=1300;assert(timer);timer();},
    stopHidden:()=>$('order-preview-stop')?.hidden,
    taskStopDisabled:()=>$('stop').disabled,
    taskStop:()=>$('stop').onclick({isTrusted:true}),
    taskDeny(){
      const button=$('deny');
      const press={isTrusted:true,button:0,isPrimary:true,pointerId:1};
      button.listeners.pointerdown?.(press);
      button.onclick({...press,detail:1,pointerType:'mouse'});
    },
    taskTitle:()=>$('stop').getAttribute('aria-label'),
    phase:()=>$('phase-name').textContent, detail:()=>$('detail').textContent,
    notice:()=>$('notice').textContent,
    approval:()=>!$('approval').hidden,
    voice:()=>$('voice').getAttribute('aria-label'),
    voiceDraftText:()=>$('voice-draft-text').textContent,
    composer:()=>$('message').value,
    edit(value){$('message').value=value;$('message').listeners.input?.({isTrusted:true});},
    historical:()=>$('order-draft-label').textContent,
    handoffNote:()=>$('order-draft-note').textContent,
    orderTake(method){
      const control=$('order-draft-take');
      control.onclick({isTrusted:true,detail:method==='pointer'?1:0,pointerId:1});
    },
    orderDown(method){const control=$('order-draft-take');
      if(method==='pointer')control.listeners.pointerdown?.({isTrusted:true,button:0,isPrimary:true,pointerId:1});
      else control.listeners.keydown?.({isTrusted:true,key:' ',repeat:false});
    },
    orderDiscard(){$('order-draft-discard').onclick({isTrusted:true,detail:0});},
    draftDown(method){
      const button=$('use-voice-draft');
      if(method==='pointer')button.listeners.pointerdown?.({isTrusted:true,button:0,isPrimary:true,pointerId:1});
      else button.listeners.keydown?.({isTrusted:true,key:' ',repeat:false});
    },
    draftClick(method){
      $('use-voice-draft').onclick({isTrusted:true,detail:method==='pointer'?1:0,pointerId:method==='pointer'?1:-1});
    },
    draftKeyup(){$('use-voice-draft').listeners.keyup?.({isTrusted:true,key:' '});},
    draftBlur(){focused=false;win.fire('blur');},draftRefocus(){focused=true;},
    stopNote:()=>$('order-preview-stop-status')?.textContent,
    stop(e={isTrusted:true}){$('order-preview-stop')?.onclick(e)}};

}
const route=(h,k)=>h.calls.filter(x=>x.route==='/api/order-preview'&&x.kind===k);
const by=async(h,id)=>{
  const end=performance.now()+1800;
  while(performance.now()<end){
    const s=await h.state();
    if(s.orderPreview?.candidateId===id){assert.equal(s.taskId,null);assert.equal(s.receipt,null);return;}
    await sleep(5);
  }
  assert.fail('expected matching Host candidate or no candidate');
};

test('built-in P and Host candidate actually reach pet, then reorder, blur and second page',async()=>{
  await withHost(async h=>{
    const a=observer(h), b=observer(h), overlay=pet(h);
    await a.link();await b.link();
    assert(a.linked()&&!b.linked());
    a.point();a.press();await by(h,'A-017');
    await overlay.poll();
    assert.match(overlay.status(),/内置订单试指 · A-017 · 只命中一行，未确认/);
    assert(!overlay.hidden());
    a.reorder();await by(h,undefined);await overlay.poll();assert(overlay.hidden());
    a.point();a.press();await by(h,'B-025');await overlay.poll();
    assert.match(overlay.status(),/B-025/);
    a.blur();await by(h,undefined);await overlay.poll();assert(overlay.hidden());
    assert(!a.linked());
    await b.link();assert(b.linked());
    b.point();b.press();await by(h,'A-017');await overlay.poll();
    assert.match(overlay.status(),/A-017/);
    b.close();await by(h,undefined);await overlay.poll();assert(overlay.hidden());
    assert(h.calls.every(call=>call.route!=='/api/command'));
  });
});

test('new Chinese preview cancels in-flight host offer; late response does not commit',async()=>{
  await withHost(async h=>{
    const a=observer(h), overlay=pet(h);
    await a.link();
    const delayed=h.holdPrepare();
    a.point();a.press();await until(()=>delayed.release);
    a.demoApi.preview({revision:3});
    await until(()=>route(h,'clear').some(call=>call.status===200));
    delayed.release();
    await sleep(30);
    await by(h,undefined);await overlay.poll();
    assert(overlay.hidden());
    assert.equal(route(h,'commit').length,0);
    assert.match(a.text(),/临时转写/);
    a.point();a.press();await by(h,'A-017');await overlay.poll();
    assert.match(overlay.status(),/A-017/);
    assert.equal(route(h,'commit').length,1);
    // Unrelated native executor is not active; Stop clears just the read-only
    // preview, and doesn't falsely return a task stop receipt.
    const stop=await h.command({kind:'stop'});
    assert.equal(stop.status,409);
    await by(h,undefined);await overlay.poll();
    assert(overlay.hidden());
  });
});

test('pet hides an expired candidate without a new reply and connection loss never revives it',async()=>{
  await withHost(async h=>{
    const a=observer(h), overlay=pet(h);
    await a.link();a.point();a.press();await by(h,'A-017');await overlay.poll();
    assert(!overlay.hidden());
    overlay.expire();assert(overlay.hidden());
    h.dropState(true);await overlay.poll();assert(overlay.hidden());
    h.dropState(false);await overlay.poll();assert(overlay.hidden(),'old revision is not repainted');
    a.demoApi.disconnected();
    await by(h,undefined);assert(!a.linked());
  });
});

test('same revision discard settles the observer but cannot bring back a candidate in pet',async()=>{
  await withHost(async h=>{
    const a=observer(h), overlay=pet(h);
    await a.link();
    a.point();a.press();await by(h,'A-017');await overlay.poll();
    assert.match(overlay.status(),/A-017/);
    a.demoApi.preview({revision:3});
    await until(()=>route(h,'clear').some(call=>call.status===200));
    await by(h,undefined);await overlay.poll();assert(overlay.hidden());
    a.demoApi.discardPreview({kind:'preview_discarded',revision:3});
    assert.match(a.text(),/过长，已丢弃/);
    assert.equal(route(h,'commit').length,1);
    a.demoApi.final({kind:'decoded',revision:3,orderCue:'select'});
    a.press();await by(h,undefined);await overlay.poll();assert(overlay.hidden());
    assert.equal(route(h,'commit').length,1);
    a.point(75);a.press();await by(h,'B-025');await overlay.poll();
    a.demoApi.discardPreview({kind:'preview_discarded',revision:3});
    assert.match(overlay.status(),/B-025/);assert.match(a.text(),/B-025/);
    assert.equal(route(h,'commit').length,2);
    assert(h.calls.every(call=>call.route!=='/api/command'));
  });
});

test('pet Stop is available before a candidate; held original 200 cannot restore it',async()=>{
  await withHost(async h=>{
    const a=observer(h), overlay=pet(h);
    await a.link();await overlay.poll();
    assert.equal(overlay.taskStopDisabled(),true,'this is not a system task');
    assert.equal(overlay.stopHidden(),false,'the actual pet must offer withdrawal before a candidate exists');
    const delayed=h.holdPrepare();
    a.point();a.press();await until(()=>delayed.release);
    assert.equal(overlay.hidden(),true);
    overlay.stop({isTrusted:false});
    assert.equal(route(h,'stop').length,0);
    overlay.stop();
    assert.equal(overlay.stopHidden(),true);
    assert.match(overlay.stopNote(),/正在确认/);
    await until(()=>route(h,'stop').some(call=>call.status===200));
    const packet=await h.wire('/api/timeline',{headers:{'X-Xukong-Key':h.key}});
    const read=await packet.json();
    assert.equal(read.orderPreviewScope,null);
    a.demoApi.observeScope(read.orderPreviewScope,performance.now());
    assert(!a.linked());
    assert.match(a.text(),/本机已停止同步/);
    delayed.release();await sleep(25);
    await by(h,undefined);await overlay.poll();
    assert(overlay.hidden());
    assert.match(overlay.stopNote(),/本机已停止|本机已确认.*结束/);
    assert.equal(route(h,'commit').length,0);
    assert(h.calls.every(call=>call.route!=='/api/command'));
  });
});

test('visible pet Stop hides before HTTP, ignores old GET/Stop response, allows scope B',async()=>{
  await withHost(async h=>{
    const a=observer(h), b=observer(h), overlay=pet(h);
    await a.link();a.point();a.press();await by(h,'A-017');await overlay.poll();
    assert.match(overlay.status(),/A-017/);
    const oldScope=(await h.state()).orderPreviewScope;
    const stale=h.hold('/api/state'), oldRead=overlay.poll();await until(()=>stale.release);
    const stopAck=h.hold('stop');
    overlay.stop();
    assert(overlay.hidden());assert(overlay.stopHidden());
    await until(()=>stopAck.release);
    await b.link();
    const newer=(await h.state()).orderPreviewScope;
    assert(newer>oldScope);
    b.point(75);b.press();await by(h,'B-025');
    stale.release();await oldRead;
    assert(overlay.hidden(),'a held older 200 must not repaint even though the publisher is no longer current');
    await overlay.poll();
    assert.match(overlay.status(),/B-025/);
    assert.equal(overlay.stopNote(),'');
    stopAck.release();await sleep(20);
    assert.equal(overlay.stopNote(),'','old Stop response must not hide or name a newer scope');
    assert.match(overlay.status(),/B-025/);
    assert(h.calls.every(call=>call.route!=='/api/command'));
  });
});

test('old opt-in 200 cannot re-arm the observing page after a later read saw Stop',async()=>{
  await withHost(async h=>{
    const a=observer(h), overlay=pet(h);
    const held=h.hold('open'), pending=a.link();
    await until(()=>held.release);
    assert(!a.linked());
    await overlay.poll();
    assert.equal(overlay.stopHidden(),false);
    overlay.stop();
    await until(()=>route(h,'stop').some(call=>call.status===200));
    const read=await h.wire('/api/timeline',{headers:{'X-Xukong-Key':h.key}});
    const body=await read.json();
    assert.equal(body.orderPreviewScope,null);
    a.demoApi.observeScope(body.orderPreviewScope,performance.now());
    held.release();await pending;
    assert(!a.linked(),'a later observed revocation beats the earlier HTTP 200');
    assert.equal(route(h,'commit').length,0);
    assert(h.calls.every(call=>call.route!=='/api/command'));
  });
});

async function stateMatching(h,check){
  const expires=performance.now()+2500;
  do{
    const result=await h.state();
    if(check(result))return result;
    await sleep(5);
  }while(performance.now()<expires);
  assert.fail('expected state did not settle');
}
const tell=async(h,tag)=>{
  assert.equal((await h.command({kind:'text',text:'讲讲虚构灯塔'+tag})).status,200);
  return stateMatching(h,s=>s.phase==='thinking'&&s.localReplyId);
};

test('cross: withdraw only text A, leave preview A live, then ignore delayed 200 during B',async()=>{
  await withHost(async h=>{
    const a=observer(h),b=observer(h),overlay=pet(h);
    await a.link();
    const reply=await tell(h,'甲');
    a.point();a.press();await by(h,'A-017');await overlay.poll();
    const ownScope=(await h.state()).orderPreviewScope;
    assert.equal(overlay.taskTitle(),'撤回文字回复');
    assert.match(overlay.status(),/A-017/);
    const ack=h.hold('local-stop');overlay.taskStop();
    assert.match(overlay.status(),/A-017/,'scoped text Stop must not suppress independent preview');
    assert.equal(overlay.stopHidden(),false);
    await until(()=>ack.release);
    const draining=await stateMatching(h,s=>s.localReplyDraining);
    assert.equal(draining.orderPreviewScope,ownScope);
    assert.equal(draining.orderPreview.candidateId,'A-017');
    assert.equal(draining.voice.captureRevision,reply.voice.captureRevision);
    await overlay.poll();assert.match(overlay.status(),/A-017/);
    assert.equal(overlay.taskTitle(),'等待本机模型结束');
    await h.fixture({kind:'release',tag:'甲'});
    await stateMatching(h,s=>s.replySource==='local_chat_cancelled');
    await overlay.poll();
    assert.equal(overlay.phase(),'文字回复已撤回');
    const newer=await tell(h,'乙');
    assert.notEqual(newer.localReplyId,reply.localReplyId);
    a.blur();
    await stateMatching(h,s=>s.orderPreviewScope===null);
    await b.link();b.point(75);b.press();await by(h,'B-025');await overlay.poll();
    assert.match(overlay.status(),/B-025/);
    const stale=await h.command({kind:'stop',localReplyId:reply.localReplyId});
    assert.equal(stale.status,409);
    const unchanged=await h.state();
    assert.equal(unchanged.orderPreview.candidateId,'B-025');
    assert.equal(unchanged.localReplyId,newer.localReplyId);
    ack.release();await sleep(20);
    assert.doesNotMatch(overlay.notice(),/已申请撤回/);
    assert.equal((await h.state()).localReplyId,newer.localReplyId);
    await h.fixture({kind:'release',tag:'乙'});
    await stateMatching(h,s=>s.replySource==='local_chat');
    assert.deepEqual(await h.fixture({kind:'check'}),{micChanges:0,aStored:false,bStored:true});
  },true);
});

test('cross: stop preview A while text B is thinking; later B completes normally',async()=>{
  await withHost(async h=>{
    const a=observer(h),overlay=pet(h);
    await a.link();const before=await tell(h,'乙');
    a.point();a.press();await by(h,'A-017');await overlay.poll();
    const withheld=h.hold('stop');
    overlay.stop();assert(overlay.hidden());
    await until(()=>withheld.release);
    const still=await stateMatching(h,s=>s.orderPreviewScope===null);
    assert.equal(still.localReplyId,before.localReplyId);
    assert.equal(still.phase,'thinking');assert.equal(still.taskId,null);
    assert.equal(still.voice.captureRevision,before.voice.captureRevision);
    await overlay.poll();assert.equal(overlay.taskTitle(),'撤回文字回复');
    await h.fixture({kind:'release',tag:'乙'});
    await stateMatching(h,s=>s.replySource==='local_chat');
    await overlay.poll();assert.equal(overlay.phase(),'文字回复');
    assert.match(overlay.detail(),/虚构灯塔乙的普通回答/);
    withheld.release();await sleep(15);
    assert.equal(overlay.phase(),'文字回复');
    assert(!h.calls.some(x=>x.route==='/api/command'&&x.kind==='stop'));
    assert.deepEqual(await h.fixture({kind:'check'}),{micChanges:0,aStored:false,bStored:true});
  },true);
});

test('cross: scoped preview Stop preserves approval; explicit task Stop still revokes both',async()=>{
  await withHost(async h=>{
    const a=observer(h),b=observer(h),overlay=pet(h);
    await a.link();
    const accepted=await h.command({kind:'text',text:'算 3+4'});
    assert.equal(accepted.status,200);
    const task=(await accepted.json()).reviewTaskId;
    const waiting=await stateMatching(h,s=>s.phase==='awaiting_approval'&&s.taskId===task);
    a.point();a.press();
    await stateMatching(h,s=>s.orderPreview?.candidateId==='A-017');
    await overlay.poll();assert(overlay.approval());
    assert.equal(overlay.taskTitle(),'停止任务');
    overlay.stop();
    await stateMatching(h,s=>s.orderPreviewScope===null&&s.taskId===task);
    await overlay.poll();assert(overlay.approval());
    await b.link();b.point(75);b.press();
    await stateMatching(h,s=>s.orderPreview?.candidateId==='B-025');
    await overlay.poll();assert.match(overlay.status(),/B-025/);
    overlay.taskStop();
    assert(overlay.hidden());
    const done=await stateMatching(h,s=>s.phase==='paused');
    assert.equal(done.receipt.status,'not-started');
    assert.equal(done.receipt.taskId,task);
    assert.equal(done.orderPreviewScope,null);
    assert.equal(done.voice.captureRevision,waiting.voice.captureRevision);
    await overlay.poll();assert.equal(overlay.phase(),'已取消，未开始');
    assert(!overlay.approval());
    assert.equal(h.calls.filter(x=>x.route==='/api/command'&&x.kind==='stop').length,1);
    assert.deepEqual(await h.fixture({kind:'check'}),{micChanges:0,aStored:false,bStored:false});
  },true);
});

test('cross: existing native/global Stop remains broad; only pet scoped controls separate',async()=>{
  await withHost(async h=>{
    const a=observer(h),overlay=pet(h);
    await a.link();const before=await tell(h,'甲');
    a.point();a.press();await by(h,'A-017');await overlay.poll();
    assert.match(overlay.status(),/A-017/);
    assert.deepEqual(await h.fixture({kind:'native_stop'}),{ok:true});
    const stopped=await stateMatching(h,s=>s.localReplyDraining&&s.orderPreviewScope===null);
    assert.equal(stopped.voice.captureRevision,before.voice.captureRevision);
    assert.equal(stopped.taskId,null);assert.equal(stopped.receipt,null);
    await overlay.poll();assert(overlay.hidden());
    assert.equal(overlay.taskTitle(),'等待本机模型结束');
    await h.fixture({kind:'release',tag:'甲'});
    await stateMatching(h,s=>s.replySource==='local_chat_cancelled');
    assert.deepEqual(await h.fixture({kind:'check'}),{micChanges:0,aStored:false,bStored:false});
  },true);
});

test('reused row slot with a new record never sends the old fictional ID to the pet',async()=>{
  await withHost(async h=>{
    const a=observer(h);
    await a.link();
    a.rows[0].textContent='替换数据 X-121';
    a.point();a.press();
    await until(()=>a.text().includes('X-121'));
    await until(()=>h.calls.some(c=>c.kind==='clear'&&c.status===200));
    assert(!h.calls.some(c=>c.kind==='commit'));
    await by(h,undefined);
    a.close();
  });
});

for (const [end, held] of [['cancel',false], ['cancel',true], ['clarify',true], ['reject',true], ['oversize',true]]) {
  test('typed Host voice fence before observer poll: '+end+' held='+held, async t=>{
    await withHost(async h=>{
      const a=observer(h,true), overlay=pet(h);
      await until(()=>a.read('connection').textContent==='本机已连接');
      await h.fixture('wake');await a.poll();
      await a.link();assert(a.linked());
      const old=held?h.holdPrepare():null;
      a.point();a.press();
      if(held)await until(()=>old.release);
      else {await by(h,'A-017');await overlay.poll();assert.match(overlay.status(),/A-017/);}
      const injected=performance.now();
      await h.fixture('partial'); // no observer poll or direct UI invalidation here
      const finalFirst=end==='clarify'||end==='reject';
      if(finalFirst)await h.fixture(end);
      if(held){
        old.release();
        await until(()=>route(h,'commit').some(x=>x.status!==undefined));
        assert.equal(route(h,'commit').at(-1).status,409,'pre-correction A committed after Host knew about speech');
      }
      if(held)assert.deepEqual(a.painted,[],'no local flash from rejected offer');
      assert.equal((await h.state()).orderPreview,undefined,'Host must not project A before observer polls');
      const hostCleared=performance.now();
      await overlay.poll();assert(overlay.hidden());
      t.diagnostic('Synthetic PCM injection to observed empty Host/virtual pet (ms, not device latency): '+
        Math.round(hostCleared-injected)+'/'+Math.round(performance.now()-injected));
      assert(a.linked(),'retire evidence, not opt-in');
      // New prepare from the still-uninformed page cannot get a fresh proof.
      a.point();a.press();await until(()=>route(h,'prepare').length===2&&route(h,'prepare')[1].status!==undefined);
      assert.equal(route(h,'prepare')[1].status,409);
      if(!finalFirst)await h.fixture(end);
      const endState=await a.poll();
      const tail=endState.events.at(-1);
      assert.equal(end==='oversize'?tail.kind:tail.orderCue,end==='oversize'?'preview_discarded':end);
      await h.fixture('wake');await a.poll();
      a.point(75);await sleep(80); // Only the unambiguous positive fixture; overlap has its own controls.
      await h.fixture('partial');await a.poll();
      await h.fixture('select');await a.poll();
      await by(h,'B-025');await overlay.poll();assert.match(overlay.status(),/B-025/);
      assert.equal(route(h,'commit').filter(x=>x.status===200).length,held?1:2);
      assert(h.calls.every(c=>c.route!=='/api/command'));
    },'spoken');
  });
}

test('a successful commit reply held across a consumed correction cannot flash A locally',async()=>{
  await withHost(async h=>{
    const a=observer(h,true), overlay=pet(h);
    await until(()=>a.read('connection').textContent==='本机已连接');
    await h.fixture('wake');await a.poll();await a.link();
    const receipt=h.hold('commit');
    a.point();a.press();await until(()=>receipt.release);
    assert.equal((await h.state()).orderPreview.candidateId,'A-017','commit happened first');
    assert.deepEqual(a.painted,[]);
    await sleep(80); // Explicit timing for this positive cancellation cue.
    await h.fixture('partial');await a.poll();
    assert.equal((await h.state()).orderPreview,undefined);
    await h.fixture('cancel');await a.poll();
    receipt.release();await overlay.poll();await sleep(15);
    assert.deepEqual(a.painted,[]);assert(overlay.hidden());
    assert.match(a.text(),/已取消/);
    assert.equal(route(h,'commit').length,1);
    assert(h.calls.every(c=>c.route!=='/api/command'));
  },'spoken');
});

for (const heldBitmap of [false,true]) test('one Host voice cancel retires both previews; B requires fresh evidence (held bitmap='+heldBitmap+')',async()=>{
  await withHost(async h=>{
    const a=observer(h,true), overlay=pet(h);
    await until(()=>a.read('connection').textContent==='本机已连接');
    await h.fixture('wake');await a.poll();
    await a.start();
    a.frame('A',20);a.capturePoint(80,50);
    await a.link();assert(a.linked());
    const lateCommit=h.hold('commit');
    a.point();a.press();await until(()=>lateCommit.release);
    await by(h,'A-017');await overlay.poll();assert.match(overlay.status(),/A-017/);
    await h.fixture('partial');await by(h,undefined);
    await overlay.poll();assert(overlay.hidden(),'Host fence beats the page poll');
    await a.poll();
    if(heldBitmap)a.holdBitmap();
    await h.fixture('hold_cancel');await a.poll();
    if(heldBitmap)assert.equal(a.pendingBitmaps(),1);
    else {await until(()=>a.mark());assert.deepEqual(a.mark(),['A',80,50]);}
    assert.match(a.read('voice-decision').textContent,/等待整句/);
    await h.fixture('finish_cancel');await a.poll();
    assert.equal(a.read('anchor').width,1);
    assert.match(a.read('voice-decision').textContent,/已取消/);
    lateCommit.release();if(heldBitmap)a.releaseBitmap();
    await sleep(25);
    await overlay.poll();
    assert.equal(a.read('anchor').width,1,'old bitmap never flashes');
    assert.deepEqual(a.painted,[],'old commit acknowledgement never highlights');
    assert(overlay.hidden());assert(a.linked());

    // Same content and pointer cannot authorize a new current mark. A
    // diagnostic image may still exist, but never a fresh mark or pet row.
    await h.fixture('wake');await a.poll();
    await h.fixture('partial');await a.poll();
    await h.fixture('select');await a.poll();
    await sleep(15); // Wait for asynchronous canvas paint before assessing the counterexample.
    assert.match(a.read('voice-decision').textContent,/重新指示/);
    assert.equal(a.mark(),null);
    await by(h,undefined);await overlay.poll();assert(overlay.hidden());

    await h.fixture('wake');await a.poll();
    await sleep(190);
    a.frame('B',210);a.capturePoint(320,150);a.point(75);
    // This positive case requires distinct input times. Near-simultaneous
    // evidence is allowed to be refused by the unchanged clock alignment.
    await sleep(80);
    await h.fixture('partial');await a.poll();
    await h.fixture('select');await a.poll();
    await by(h,'B-025');await overlay.poll();assert.match(overlay.status(),/B-025/);
    assert.deepEqual(a.mark(),['B',320,150]);
    assert.match(a.read('voice-decision').textContent,/只读建议.*未执行/);
    assert.equal(route(h,'commit').filter(x=>x.status===200).length,2);
    assert(h.calls.every(c=>c.route!=='/api/command'));
  },'spoken');
});

test('actual order preview keyboard opt-in shows only the complete local fictional plan',async t=>{
  await withHost(async h=>{
    const a=observer(h);
    async function poll(){
      const before=performance.now();
      const r=await h.wire('/api/timeline',{headers:{'X-Xukong-Key':h.key}});
      const state=await r.json();
      a.demoApi.observeScope(state.orderPreviewScope,before,state.orderPlanFixture);
    }
    await a.link();await poll();assert(a.plan.hidden);
    a.point();a.press();await by(h,'A-017');await poll();
    assert.match(a.plan.textContent,/Shift\+P/);
    assert.equal(route(h,'plan_start').length,0);
    const started=performance.now();
    a.planKey('KeyP');
    assert.match(a.plan.textContent,/等待.*未执行/);
    await until(()=>route(h,'plan_start').some(x=>x.status===200));
    await poll();
    assert.match(a.plan.textContent,/替身计划.*未执行.*核对.*显示/);
    t.diagnostic('Local canned stream from explicit key to first complete virtual UI (ms): '+Math.round(performance.now()-started));
    a.planKey('Escape');
    await until(()=>route(h,'plan_cancel').some(x=>x.status===200));
    await poll();
    assert.match(a.plan.textContent,/宿主已确认取消/);
    assert.doesNotMatch(a.plan.textContent,/核对当前/);
    assert(h.calls.every(c=>c.route!=='/api/command'));
  },'planner');
});

test('a poll begun after Esc cannot repaint A while its cancellation is still held before Host',async()=>{
  await withHost(async h=>{
    const a=observer(h);
    async function poll(){
      const before=performance.now();
      const r=await h.wire('/api/timeline',{headers:{'X-Xukong-Key':h.key}});
      const state=await r.json();
      a.demoApi.observeScope(state.orderPreviewScope,before,state.orderPlanFixture);
      return state;
    }
    await a.link();a.point();a.press();await by(h,'A-017');await poll();
    a.planKey('KeyP');
    await until(()=>route(h,'plan_start').some(x=>x.status===200));
    const shown=await poll();
    assert.match(a.plan.textContent,/核对当前/);
    const held=h.holdBefore('plan_cancel');
    a.planKey('Escape');
    await until(()=>held.release);
    try{
      assert.match(a.plan.textContent,/等待宿主确认/);
      assert.doesNotMatch(a.plan.textContent,/宿主已确认|核对当前/);
      const freshRead=await poll();
      assert.equal(freshRead.orderPlanFixture.status,'complete','Host has not received Esc');
      assert.equal(freshRead.orderPlanFixture.revision,shown.orderPlanFixture.revision);
      assert.doesNotMatch(a.plan.textContent,/宿主已确认|核对当前/,'local Esc cannot be undone by a later read of old A');
      // A temporary missing optional projection hides the text, not the withdrawal.
      a.demoApi.observeScope(freshRead.orderPreviewScope,performance.now(),{});
      assert(a.plan.hidden);
      await poll();
      assert.doesNotMatch(a.plan.textContent,/宿主已确认|核对当前/);
      // Replacing the candidate is allowed without a cancelled A reply.
      a.point(75);a.press();await by(h,'B-025');await poll();
      assert.match(a.plan.textContent,/Shift\+P/);
      a.planKey('KeyP');
      await until(()=>route(h,'plan_start').filter(x=>x.status===200).length===2);
      await poll();
      assert.match(a.plan.textContent,/核对当前/);
      held.release();
      await until(()=>route(h,'plan_cancel').some(x=>x.status===409));
      const b=await poll();
      assert.equal(b.orderPlanFixture.candidateId,'B-025');
      assert.match(a.plan.textContent,/核对当前/);
    }finally{held.release();}
    assert(h.calls.every(c=>c.route!=='/api/command'));
  },'planner');
});


test('Esc arriving at Host before a delayed plan start seals A, but not new B',async()=>{
  await withHost(async h=>{
    const a=observer(h);
    async function poll(){
      const before=performance.now();
      const r=await h.wire('/api/timeline',{headers:{'X-Xukong-Key':h.key}});
      const state=await r.json();
      a.demoApi.observeScope(state.orderPreviewScope,before,state.orderPlanFixture);
      return state.orderPlanFixture;
    }
    await a.link();a.point();a.press();await by(h,'A-017');await poll();
    const held=h.holdBefore('plan_start');
    a.planKey('KeyP');
    await until(()=>held.release);
    try{
      assert.match(a.plan.textContent,/等待.*未执行/);
      a.planKey('Escape');
      assert.match(a.plan.textContent,/等待宿主确认/);
      await until(()=>route(h,'plan_cancel').some(x=>x.status!==undefined));
      const cancelledBeforeStart=await poll();
      held.release();
      await until(()=>route(h,'plan_start').some(x=>x.status!==undefined));
      const afterDelayedStart=await poll();
      assert.notEqual(afterDelayedStart.status,'complete','Host cannot complete the withdrawn plan');
      assert.equal(route(h,'plan_cancel')[0].status,200);
      assert.equal(route(h,'plan_start')[0].status,409);
      assert.equal(cancelledBeforeStart.status,'cancelled');
      assert.equal(afterDelayedStart.status,'cancelled');
      assert.match(a.plan.textContent,/宿主已确认取消/);
      assert.doesNotMatch(a.plan.textContent,/核对当前/);
      a.point(75);a.press();await by(h,'B-025');await poll();
      assert.match(a.plan.textContent,/Shift\+P/);
      a.planKey('KeyP');
      await until(()=>route(h,'plan_start').some(x=>x.status===200));
      assert.equal((await poll()).candidateId,'B-025');
      assert.match(a.plan.textContent,/核对当前/);
    }finally{held.release();}
    assert(h.calls.every(c=>c.route!=='/api/command'));
  },'planner');
});

test('voice correction removes the displayed A plan; replacement B needs a new explicit start',async()=>{
  await withHost(async h=>{
    const a=observer(h,true), overlay=pet(h);
    await until(()=>a.read('connection').textContent==='本机已连接');
    await h.fixture('wake');await a.poll();
    await a.link();
    a.point();a.press();await by(h,'A-017');await a.poll();
    assert.match(a.plan.textContent,/Shift\+P/);
    a.planKey('KeyP');
    await until(()=>route(h,'plan_start').some(x=>x.status===200));
    await a.poll();
    assert.match(a.plan.textContent,/替身计划.*未执行/);
    await overlay.poll();assert.match(overlay.status(),/A-017/);

    await h.fixture('partial');
    await by(h,undefined);await overlay.poll();assert(overlay.hidden());
    await a.poll();
    assert(a.plan.hidden);
    await h.fixture('cancel');await a.poll();

    await h.fixture('wake');await a.poll();
    a.point(75);await sleep(80);
    await h.fixture('partial');await a.poll();
    await h.fixture('select');await a.poll();
    await by(h,'B-025');await overlay.poll();assert.match(overlay.status(),/B-025/);
    await a.poll();
    assert.match(a.plan.textContent,/Shift\+P/);
    assert.equal(route(h,'plan_start').length,1);
    a.planKey('KeyP');
    await until(()=>route(h,'plan_start').filter(x=>x.status===200).length===2);
    await a.poll();
    assert.match(a.plan.textContent,/替身计划.*未执行/);
    assert(h.calls.every(c=>c.route!=='/api/command'));
    const state=await h.state();
    assert.equal(state.taskId,null);assert.equal(state.receipt,null);
  },'spoken-planner');
});

test('owned native fixture on real Host projects A, clears, then ignores late A while displaying B',async()=>{
  await withHost(async h=>{
    const overlay=pet(h);
    async function stage(phase){
      assert.deepEqual(await h.fixture({phase}),{ok:true});
      await overlay.poll();
    }
    await stage('show-a');
    assert.match(overlay.status(),/自有测试窗口核对 · QA-ATLAS-01 · 仅核对固定合成记录，未执行/);
    await stage('close-a'); assert.equal(overlay.hidden(),true);
    await stage('show-b'); assert.match(overlay.status(),/QA-SEEDS-01/);
    await stage('late-a'); assert.match(overlay.status(),/QA-SEEDS-01/);
    await stage('close-b'); assert.equal(overlay.hidden(),true);
    assert.equal(h.calls.length,6);
    assert(h.calls.every(x=>x.route==='/api/state'));
  },'native-candidate');
});


test('one real Host retires owned native evidence on voice correction without giving it a plan',async()=>{
  await withHost(async h=>{
    const overlay=pet(h), stage=async phase=>assert.deepEqual(await h.fixture({phase}),{ok:true});
    const getTimeline=async()=> (await h.wire('/api/timeline',{headers:{'X-Xukong-Key':h.key}})).json();
    const post=body=>h.wire('/api/order-preview',{method:'POST',body:JSON.stringify(body),
      headers:{'Content-Type':'application/json','X-Xukong-Key':h.key}});
    await stage('wake');await stage('show-a');await overlay.poll();
    assert.match(overlay.status(),/QA-ATLAS-01/);
    const a=await h.state(), firstScope=a.orderPreviewScope;
    assert.equal(a.orderPreview.source,'owned_qt_fixture');
    assert.deepEqual((await getTimeline()).orderPlanFixture,{},'native evidence is never planning input');
    assert.equal((await post({kind:'plan_start',lease:'z'.repeat(43),revision:a.orderPreview.revision})).status,409);
    assert.equal((await post({kind:'open'})).status,409,'web cannot take native ownership');
    await stage('partial');await overlay.poll();assert(overlay.hidden());
    assert.equal((await h.state()).orderPreviewScope,firstScope,'voice only clears evidence');
    await stage('compete-for-cleared-a');
    assert.equal((await post({kind:'open'})).status,409,'the cleared slot is not a vacant lease');
    assert.equal((await post({kind:'plan_start',lease:'z'.repeat(43),revision:a.orderPreview.revision})).status,409);
    assert.deepEqual((await getTimeline()).orderPlanFixture,{});
    await stage('hold-before-cancel');await stage('cancel-and-return');
    await overlay.poll();assert(overlay.hidden(),'a late Qt completion did not publish');
    // A is still an eligible native lifetime, but only a fresh explicit read can republish it.
    await stage('show-a');await overlay.poll();assert.match(overlay.status(),/QA-ATLAS-01/);
    await stage('close-a');await overlay.poll();assert(overlay.hidden());

    // Reuse this Host's real PCM/VAD timeline in the ordinary browser preview.
    // Its diagnostic pixels and pointer do not identify either Qt source.
    let view;
    for(const changeFrame of [true,false]){
      view=observer(h,true);
      await until(()=>view.read('connection').textContent==='本机已连接');
      await stage('wake');await view.poll();
      await view.start();
      view.frame('A',20);view.capturePoint(80,50);
      await sleep(190); // actual sample interval is at least 180ms
      await stage('partial');
      const change=changeFrame?view.frame('B',210):view.frame('A',20);
      const moved=view.capturePoint(320,150);
      await stage('select');
      const held=h.hold('/api/timeline'), next=view.poll();
      await until(()=>held.release);
      // Offset remains consistent; late receipt widens the actual lower/upper bracket.
      await sleep(90);held.release();
      const real=await next;
      const speech=real.events.findLast(e=>e.source==='voice'&&e.kind==='speech');
      const bounds=view.bounds(speech), edge=changeFrame?change:moved;
      assert(bounds.early<edge&&edge<bounds.late,'this request really straddled the new evidence');
      if(changeFrame){
        assert.equal(view.read('anchor').width,1,'different frames under one onset interval are ambiguous');
        assert.match(view.read('match').textContent,/没有可信/);
      }else{
        await until(()=>view.read('anchor').width>1);
        assert.equal(view.read('anchor').image,'A','unchanged historical pixels are diagnostic only');
        assert.equal(view.mark(),null,'a newer pointer inside the onset interval is not a target');
      }
      assert.doesNotMatch(view.read('voice-decision').textContent,/只读建议/);
      assert.equal((await h.state()).orderPreview,undefined);
      assert.deepEqual((await getTimeline()).orderPlanFixture,{});
    }

    // Unambiguously younger read-only evidence still works in both projections.
    await stage('wake');await view.poll();
    await sleep(190);view.frame('B',210);view.capturePoint(320,150);
    await sleep(80);await stage('partial');await view.poll();await stage('select');await view.poll();
    await until(()=>view.mark()?.[0]==='B');
    assert.deepEqual(view.mark(),['B',320,150]);
    assert.equal((await h.state()).orderPreview,undefined,'a browser mark never creates a native row');
    await stage('show-b');await overlay.poll();assert.match(overlay.status(),/QA-SEEDS-01/);
    const b=await h.state();
    assert(b.orderPreviewScope>firstScope);
    await stage('late-a');await stage('repeat-a-terminal');
    assert.equal((await post({kind:'stop',scope:firstScope})).status,409);
    await overlay.poll();assert.match(overlay.status(),/QA-SEEDS-01/);
    assert.equal((await h.state()).orderPreview.revision,b.orderPreview.revision);
    assert.deepEqual((await getTimeline()).orderPlanFixture,{});
    assert(h.calls.every(x=>x.route!=='/api/command'));
  },'native-fence');
});

async function staleTaskWithNewPreview(h, overlay){
  const a=observer(h);
  assert.equal((await h.command({kind:'text',text:'计算 1+2'})).status,200);
  const old=(await h.state()).taskId;
  await h.fixture({kind:'arm_state'});
  const read=overlay.poll();
  assert.deepEqual(await h.fixture({kind:'state_entered'}),{entered:true});
  // A real Host snapshot captures old task A, then waits in local due()
  // while another local panel replaces its task and read-only candidate.
  assert.equal((await h.command({kind:'deny',taskId:old})).status,200);
  assert.equal((await h.command({kind:'text',text:'计算 3+4'})).status,200);
  const current=(await h.state()).taskId;
  assert.notEqual(old,current);
  await a.link();a.point(75);a.press();
  const live=await stateMatching(h,s=>s.orderPreview?.candidateId==='B-025'&&s.taskId===current);
  await h.fixture({kind:'release_state'});
  await read;
  assert.match(overlay.status(),/B-025/);
  assert(overlay.approval());
  return {old,current,scope:live.orderPreviewScope,revision:live.orderPreview.revision};
}

test('cross: stale task Stop cannot revoke another current candidate on the real Host',async()=>{
  await withHost(async h=>{
    const overlay=pet(h), b=await staleTaskWithNewPreview(h,overlay);
    const hold=h.hold('stop');
    overlay.taskStop();
    assert(overlay.hidden(),'a pending stop hides the candidate immediately');
    await until(()=>hold.release);
    assert.equal(h.calls.filter(c=>c.kind==='stop').at(-1).status,409);
    const live=await h.state();
    assert.equal(live.taskId,b.current);
    assert.equal(live.orderPreviewScope,b.scope);
    assert.equal(live.orderPreview.revision,b.revision);
    hold.release();
    for(let tries=0;tries<5&&overlay.hidden();tries++)await overlay.poll();
    assert.match(overlay.status(),/B-025/);
    overlay.taskStop();
    const stopped=await stateMatching(h,s=>s.phase==='paused');
    assert.equal(stopped.receipt.taskId,b.current);
    assert.equal(stopped.receipt.status,'not-started');
    assert.equal(stopped.orderPreviewScope,null);
  },true);
});

test('cross: explicit rejection of old task deny restores only a freshly confirmed same candidate',async()=>{
  await withHost(async h=>{
    const overlay=pet(h), b=await staleTaskWithNewPreview(h,overlay);
    const hold=h.hold('deny');
    overlay.taskDeny();
    assert(overlay.hidden());
    await until(()=>hold.release);
    assert.equal(h.calls.filter(c=>c.kind==='deny').at(-1).status,409);
    await overlay.poll(); // real same-scope snapshot without the rejection acknowledgement
    assert(overlay.hidden(),'still no confirmation; must not redraw even if the server result exists');
    hold.release();
    for(let tries=0;tries<5&&overlay.hidden();tries++)await overlay.poll();
    assert.match(overlay.status(),/B-025/,'explicit 409 + a fresh Host read can update the same active scope');
    assert.equal((await h.state()).orderPreview.revision,b.revision);
    assert.doesNotMatch(overlay.notice(),/未被确认/,'an old rejection is not the current task result');
  },true);
});

test('cross: lost task stop reply cannot re-display candidate; independent Stop still works',async()=>{
  await withHost(async h=>{
    const overlay=pet(h), b=await staleTaskWithNewPreview(h,overlay);
    h.dropTaskStop('stop');
    overlay.taskStop();
    await until(()=>h.calls.some(c=>c.route==='/api/command'&&c.kind==='stop'&&c.status===409));
    await overlay.poll();
    assert(overlay.hidden());
    const actual=await h.state();
    assert.equal(actual.orderPreviewScope,b.scope,'fixture lost only the response, not the Host state');
    assert.equal(actual.taskId,b.current);
    assert.equal(overlay.stopHidden(),false,'the independent explicit revoke remains available');
    overlay.stop();
    const blank=await stateMatching(h,s=>s.orderPreviewScope===null);
    assert.equal(blank.taskId,b.current);
  },true);
});


test('cross: a later rejection does not undo a previous unknown Stop on the same scope',async()=>{
  await withHost(async h=>{
    const overlay=pet(h), b=await staleTaskWithNewPreview(h,overlay);
    h.dropTaskStop('stop');
    overlay.taskStop();
    const previous=await stateMatching(h,s=>s.taskId===b.current&&s.orderPreviewScope===b.scope);
    assert.equal(previous.orderPreview.revision,b.revision);
    await until(()=>h.calls.some(c=>c.route==='/api/command'&&c.kind==='stop'&&c.status===409));
    const second=h.hold('stop');
    h.dropTaskStop(null);
    overlay.taskStop(); // old task A still displayed; no refresh of its approval screen yet
    await until(()=>second.release);
    second.release();
    await overlay.poll();
    assert(overlay.hidden());
    assert.equal((await h.state()).orderPreviewScope,b.scope);
    assert.equal(overlay.stopHidden(),false);
  },true);
});

test('cross: late rejection cannot suppress or relabel a newer synchronized scope',async()=>{
  await withHost(async h=>{
    const overlay=pet(h), b=await staleTaskWithNewPreview(h,overlay);
    const hold=h.hold('deny');
    overlay.taskDeny();await until(()=>hold.release);
    // Independently revoke the currently masked preview and explicitly sync a new source.
    overlay.stop();
    await stateMatching(h,s=>s.orderPreviewScope===null);
    const c=observer(h);
    await c.link();c.point();c.press();
    const before=await stateMatching(h,s=>s.orderPreview?.candidateId==='A-017'&&s.taskId===b.current);
    assert(before.orderPreviewScope>b.scope);
    await overlay.poll();
    assert.match(overlay.status(),/A-017/);
    hold.release();
    await overlay.poll();
    assert.match(overlay.status(),/A-017/);
    assert.doesNotMatch(overlay.notice(),/未被确认/);
    assert.equal((await h.state()).orderPreviewScope,b.scope+1);
  },true);
});

test('native G04 + G08: stale Stop/deny or unknown reply never revoke the new owned B', async t=>{
  for(const mode of ['stop','deny','unknown']){
    await t.test(mode,async()=>{
      await withHost(async h=>{
        const overlay=pet(h), stage=phase=>h.fixture({phase});
        const getTimeline=async()=>(await h.wire('/api/timeline',
          {headers:{'X-Xukong-Key':h.key}})).json();
        assert.equal((await h.command({kind:'text',text:'计算 1+2'})).status,200);
        const old=(await h.state()).taskId;
        await stage('show-a');await overlay.poll();
        assert.match(overlay.status(),/QA-ATLAS-01/);
        const a=await h.state();
        await stage('arm_state');
        const read=overlay.poll();
        assert.deepEqual(await stage('state_entered'),{entered:true});

        // Real older /api/state captured task A. Current task B and the distinct
        // fixed source B now replace A while due() holds that same local read.
        assert.equal((await h.command({kind:'deny',taskId:old})).status,200);
        assert.equal((await h.command({kind:'text',text:'计算 3+4'})).status,200);
        await stage('close-a');await stage('show-b');await stage('late-a');
        const b=await h.state();
        assert.notEqual(b.taskId,old);
        assert(b.orderPreviewScope>a.orderPreviewScope);
        assert.equal(b.orderPreview.source,'owned_qt_fixture');
        assert.equal(b.orderPreview.candidateId,'QA-SEEDS-01');
        await stage('release_state');await read;
        assert(overlay.approval());
        assert.match(overlay.status(),/自有测试窗口核对 · QA-SEEDS-01 · 仅核对固定合成记录，未执行/);

        const kind=mode==='deny'?'deny':'stop', callStart=h.calls.length;
        const held=mode==='unknown'?null:h.hold(kind);
        if(!held)h.dropTaskStop(kind);
        kind==='deny'?overlay.taskDeny():overlay.taskStop();
        assert(overlay.hidden(),'pending stop must hide the candidate immediately');
        await until(()=>h.calls.slice(callStart).some(c=>c.route==='/api/command'&&c.kind===kind&&c.status===409));
        if(held)await until(()=>held.release);
        const live=await h.state();
        assert.equal(live.taskId,b.taskId);
        assert.equal(live.orderPreviewScope,b.orderPreviewScope,'a stale task control is not native revocation');
        assert.equal(live.orderPreview.revision,b.orderPreview.revision);
        assert(live.orderPreview.remainingMs<=b.orderPreview.remainingMs);
        assert.deepEqual((await getTimeline()).orderPlanFixture,{},'native candidates must remain non-plannable');

        await overlay.poll();
        assert(overlay.hidden(),'same-scope polling alone cannot unmask an unacknowledged request');
        assert.equal(overlay.stopHidden(),false,'the independent explicit revoke stays available');
        if(held){
          held.release();
          for(let i=0;i<5&&overlay.hidden();i++)await overlay.poll();
          assert.match(overlay.status(),/QA-SEEDS-01/);
          assert.equal((await h.state()).orderPreview.revision,b.orderPreview.revision);
          assert.doesNotMatch(overlay.notice(),/未被确认/);
        }else{
          await overlay.poll();
          assert(overlay.hidden(),'a lost reply never restores the candidate');
        }
        overlay.stop();
        const stopped=await stateMatching(h,x=>x.orderPreviewScope===null);
        assert.equal(stopped.taskId,b.taskId,'independent Stop cannot cancel task B');
        assert.equal(stopped.receipt,null);
        assert(!('orderPreview' in stopped));
        assert.equal(route(h,'stop').filter(r=>r.status===200).length,1);
        assert(h.calls.every(r=>r.kind!=='approve'));
        assert.deepEqual(await stage('close-b'),{ok:true});
      },'native-stale-task');
    });
  }
});

test('ordinary console loss and a silent browser track end cannot revoke the other evidence lane',async()=>{
  await withHost(async h=>{
    const overlay=pet(h), view=observer(h,true);
    const stage=async phase=>assert.deepEqual(await h.fixture({phase}),{ok:true});
    await until(()=>view.read('connection').textContent==='本机已连接');
    await stage('arm-voice-a');
    await stage('wake');await view.poll();
    await view.start(); // Explicit browser selection, not a Qt identity or an OS action.
    view.frame('shared-preview-A',20);
    view.capturePoint(80,50);
    await sleep(80);
    await stage('partial');await view.poll();
    await stage('select');
    const typed=await view.poll();
    await until(()=>view.mark()?.[0]==='shared-preview-A');
    assert.deepEqual(view.mark(),['shared-preview-A',80,50]);
    assert.match(view.read('voice-decision').textContent,/只读建议/);
    assert.equal(typed.events.findLast(e=>e.source==='voice').orderCue,'select');
    assert.deepEqual(typed.orderPlanFixture,{});
    // Native A is established only by the local fixture; no browser ticket.
    await stage('show-a');await overlay.poll();
    assert.match(overlay.status(),/QA-ATLAS-01/);
    const a=await h.state();

    await stage('lose-console-a');await overlay.poll();const retired=await view.poll();
    assert(overlay.hidden(),'the console loss invalidates the native candidate');
    assert.equal((await h.state()).orderPreviewScope,null);
    // This fixture stops the microphone too. Its hint must disappear, while
    // the independently selected screen keeps producing new observations.
    assert.equal(retired.voiceCapture,null);
    assert.equal(view.mark(),null);
    assert.doesNotMatch(view.read('voice-decision').textContent,/只读建议/);
    await sleep(190);
    view.frame('shared-preview-next',35);
    assert.match(view.read('stats').textContent,/采样 2 帧/);
    assert.equal(view.mark(),null,'a fresh frame cannot resurrect muted speech');
    assert.equal(view.trackStops(),0);

    await stage('restore-console');await stage('show-b');await stage('late-a');
    const b=await h.state();
    assert(b.orderPreviewScope>a.orderPreviewScope);
    await overlay.poll();assert.match(overlay.status(),/QA-SEEDS-01/);
    view.endTrackQuietly();
    const final=await view.poll(); // No media callback and no new voice event.
    assert.equal(view.read('anchor').width,1,'silent track end invalidates the browser anchor');
    assert.equal(view.trackStops(),1);
    await overlay.poll();assert.match(overlay.status(),/QA-SEEDS-01/);
    const after=await h.state();
    assert.equal(after.orderPreviewScope,b.orderPreviewScope);
    assert.equal(after.orderPreview.revision,b.orderPreview.revision);
    assert.equal(after.taskId,null);
    assert.equal(after.receipt,null);
    assert.equal(after.voiceDraft,null);
    assert.deepEqual(final.orderPlanFixture,{});
    assert(h.calls.every(r=>r.route==='/api/state'||r.route==='/api/timeline'));
    await stage('close-b');await overlay.poll();assert(overlay.hidden());
  },'native-cross-lanes');
});

test('a gesture begun on voice draft A cannot take same-text B after a voice withdrawal race',async t=>{
  for(const mode of ['accepted','rejected-late']){
    await t.test(mode,async()=>{
      await withHost(async h=>{
        const overlay=pet(h), method=mode==='accepted'?'pointer':'key';
        const stage=async kind=>assert.deepEqual(await h.fixture({kind}),{ok:true});
        await stage('draft');await overlay.poll();
        assert.match(overlay.voiceDraftText(),/同一条虚构听写/);
        const old=(await h.state()).voiceDraft;
        overlay.draftDown(method);
        if(method==='key')overlay.draftBlur();
        if(mode==='accepted'){
          await stage('withdraw');await overlay.poll();
          assert.equal(overlay.voiceDraftText(),'');
          await stage('draft');
        }else await stage('reject-late-withdraw');
        const current=(await h.state()).voiceDraft;
        assert.notEqual(old.id,current.id);
        assert.equal(old.text,current.text);
        await overlay.poll();
        assert.match(overlay.voiceDraftText(),/同一条虚构听写/);

        if(method==='key'){overlay.draftRefocus();overlay.draftKeyup();}
        overlay.draftClick(method);
        await overlay.poll();
        const takes=h.calls.filter(x=>x.kind==='take_voice_draft');
        if(takes.length){
          await until(()=>takes.every(x=>x.status!==undefined));
          const remaining=(await h.state()).voiceDraft;
          assert.fail('stale click sent '+takes.length+' take, HTTP '+takes[0].status+
            '; visible replacement remained: '+(remaining?.id===current.id));
        }
        assert.equal(overlay.composer(),'');
        assert.deepEqual((await h.state()).voiceDraft,current);

        overlay.draftDown(method);
        if(method==='key')overlay.draftKeyup();
        overlay.draftClick(method);
        await until(()=>h.calls.some(x=>x.kind==='take_voice_draft'&&x.status===200));
        await until(()=>overlay.composer()===current.text);
        const end=await h.state();
        assert.equal(end.voiceDraft,null);
        assert.equal(end.taskId,null);
        assert.equal(end.receipt,null);
        assert.deepEqual(h.calls.filter(x=>x.route==='/api/command').map(x=>x.kind),['take_voice_draft']);
      },'voice-draft-gesture');
    });
  }
});

async function consumePlanPoll(h, observer){
  const started=performance.now();
  const r=await h.wire('/api/timeline',{headers:{'X-Xukong-Key':h.key}});
  const body=await r.json();
  observer.demoApi.observeScope(body.orderPreviewScope,started,body.orderPlanFixture);
  return body.orderPlanFixture;
}

test('G09 source receipt: moving to B cannot repaint A plan before clear reaches Host',async()=>{
  await withHost(async h=>{
    const a=observer(h);
    await a.link();a.point();a.press();await by(h,'A-017');
    await until(()=>/A-017/.test(a.text()));
    await consumePlanPoll(h,a);
    a.planKey('KeyP');
    await until(()=>route(h,'plan_start').some(c=>c.status===200));
    const complete=await consumePlanPoll(h,a);
    assert.match(a.plan.textContent,/核对当前/);
    const heldClear=h.holdBefore('clear');
    a.point(75); // B is a fresh pointer sample, but no candidate/proof until P.
    await until(()=>heldClear.release);
    try{
      assert(a.plan.hidden);
      const old=await consumePlanPoll(h,a);
      assert.equal(old.status,'complete');
      assert.equal(old.revision,complete.revision);
      assert(a.plan.hidden,'locally withdrawn A cannot repaint from a later GET while clear is in transit');
      heldClear.release();
      await by(h,undefined);
      a.press();await by(h,'B-025');await until(()=>/B-025/.test(a.text()));
      assert.equal(route(h,'plan_start').length,1);
      const fresh=await consumePlanPoll(h,a);assert.equal(fresh.candidateId,'B-025');
      assert.match(a.plan.textContent,/Shift\+P/);
      a.planKey('KeyP');
      await until(()=>route(h,'plan_start').filter(c=>c.status===200).length===2);
      await consumePlanPoll(h,a);assert.match(a.plan.textContent,/核对当前/);
    }finally{heldClear.release();}
    const state=await h.state();
    assert.equal(state.taskId,null);assert.equal(state.receipt,null);
    assert(h.calls.every(c=>c.route!=='/api/command'));
  },'planner');
});

test('G09 source receipt: unacknowledged A cannot start, and late A commit is not B evidence',async()=>{
  await withHost(async h=>{
    const a=observer(h);
    const heldCommit=h.hold('commit');
    await a.link();a.point();a.press();
    await until(()=>heldCommit.release);
    try{
      assert.doesNotMatch(a.text(),/A-017/);
      const hostA=await consumePlanPoll(h,a);
      assert.equal(hostA.candidateId,'A-017');assert.equal(hostA.ready,true);
      assert(a.plan.hidden,'raw Host A must not grant planning UI before the owning page sees the commit');
      a.planKey('KeyP');
      assert.equal(route(h,'plan_start').length,0);

      const heldClear=h.holdBefore('clear');
      a.point(75);
      await until(()=>heldClear.release);
      try{
        heldCommit.release(); // the now-obsolete A receipt eventually gets back to the page
        const old=await consumePlanPoll(h,a);
        assert.equal(old.revision,hostA.revision);
        assert(a.plan.hidden,'a late old receipt cannot replace B source or make Shift+P live');
        a.planKey('KeyP');
        assert.equal(route(h,'plan_start').length,0);
        heldClear.release();await by(h,undefined);

        a.press();await by(h,'B-025');await until(()=>/B-025/.test(a.text()));
        assert.match((await consumePlanPoll(h,a)).candidateId,/B-025/);
        assert.match(a.plan.textContent,/Shift\+P/);
        assert.equal(route(h,'plan_start').length,0);
        a.planKey('KeyP');
        await until(()=>route(h,'plan_start').some(c=>c.status===200));
        const result=await consumePlanPoll(h,a);
        assert.equal(result.status,'complete');assert.equal(result.candidateId,'B-025');
      }finally{heldClear.release();}
    }finally{heldCommit.release();}
    assert(h.calls.every(c=>c.route!=='/api/command'));
  },'planner');
});

test('G09 source receipt: a quiet covering panel closes current-source planning until a fresh proof',async()=>{
  await withHost(async h=>{
    const a=observer(h);
    await a.link();a.point();a.press();await by(h,'A-017');await until(()=>/A-017/.test(a.text()));
    assert.equal((await consumePlanPoll(h,a)).candidateId,'A-017');
    assert.match(a.plan.textContent,/Shift\+P/);
    a.cover(true); // No pointer, resize, mutation callback, or server revocation.
    const quiet=await consumePlanPoll(h,a);
    assert.equal(quiet.ready,true);assert.equal(quiet.candidateId,'A-017');
    assert(a.plan.hidden);
    a.planKey('KeyP');
    assert.equal(route(h,'plan_start').length,0);
    a.cover(false);
    await consumePlanPoll(h,a);
    assert(a.plan.hidden,'removing the covering panel must not revive a proof already found invalid');
    a.point();a.press();await until(()=>/A-017/.test(a.text()));
    await by(h,'A-017');
    const fresh=await consumePlanPoll(h,a);
    assert(fresh.revision>quiet.revision);
    assert.match(a.plan.textContent,/Shift\+P/);
    a.cover(true);
    a.planKey('KeyP'); // Invalidate even before another Host poll.
    assert.equal(route(h,'plan_start').length,0);
    assert(a.plan.hidden);
    assert(h.calls.every(c=>c.route!=='/api/command'));
  },'planner');
});
// The delay holds the actual stop request before it reaches the local Host.
test('publisher manual Stop clears A immediately, distinguishes unconfirmed revoke, and B needs a fresh point',async()=>{
  await withHost(async h=>{
    let allowClose, releaseAck;
    const sent=new Promise(resolve=>{allowClose=resolve;});
    const heard=new Promise(resolve=>{releaseAck=resolve;});
    let atHost=false;
    const a=observer({...h,wire:async(route,opts)=>{
      if(route==='/api/order-preview'&&JSON.parse(opts.body).kind==='close'){
        await sent;
        const reply=await h.wire(route,opts);
        atHost=true;
        await heard;
        return reply;
      }
      return h.wire(route,opts);
    }});
    try{
      await a.link();a.point();a.press();await by(h,'A-017');
      await until(()=>/A-017/.test(a.text()));
      assert(a.rows[0].classList.contains('hit'));
      const aScope=(await h.state()).orderPreviewScope;
      await a.link(); // same native-facing observation button, now Stop
      assert(!a.linked());
      assert(!/A-017/.test(a.text()),'old observer candidate must leave with local Stop');
      assert(!a.rows[0].classList.contains('hit'));
      assert.match(a.note(),/正在确认停止同步/);
      assert(a.notes.every(text=>!/^(本机已确认停止同步|本机试指同步已结束)/.test(text)));
      assert.equal((await h.state()).orderPreviewScope,aScope,'Host has not seen Stop yet');
      assert.equal((await h.state()).orderPreview.candidateId,'A-017');
      const localProbes=h.calls.filter(x=>x.route==='/api/order-demo').length;
      a.press(); // do not use the old point after the explicit local Stop
      assert.equal(h.calls.filter(x=>x.route==='/api/order-demo').length,localProbes);

      allowClose();await until(()=>atHost);
      await by(h,undefined);
      await a.link();assert(a.linked(),'fresh explicit sync after Host revocation');
      a.press(); // new lease by itself proves no new geometric sample
      assert.equal(route(h,'prepare').length,1);
      a.point(70);a.press();await by(h,'B-025');
      assert.equal(route(h,'prepare').length,2);
      const bScope=(await h.state()).orderPreviewScope;
      assert(bScope>aScope);

      releaseAck();await sleep(20);
      assert.match(a.note(),/同步已开启/,'a late A close ACK cannot label B stopped');
      assert.equal((await h.state()).orderPreviewScope,bScope);
      assert.equal((await h.state()).orderPreview.candidateId,'B-025');
      assert.equal(route(h,'close').length,1);
      assert(h.calls.every(call=>call.route!=='/api/command'));
    } finally {allowClose();releaseAck();}
  });
});
test('publisher manual Stop only claims verified acknowledgement of its own loopback close',async()=>{
  await withHost(async h=>{
    let lose=true, wrongShape=false;
    const a=observer({...h,wire:async(route,opts)=>{
      if(route==='/api/order-preview'&&JSON.parse(opts.body).kind==='close'){
        if(lose)throw Error('fixture: request did not reach Host');
        const reply=await h.wire(route,opts);
        return wrongShape?new Response('{"unrelated":true}',{status:reply.status}):reply;
      }
      return h.wire(route,opts);
    }});
    await a.link();const first=(await h.state()).orderPreviewScope;
    await a.link();await until(()=>/未确认/.test(a.note()));
    assert.equal((await h.state()).orderPreviewScope,first);
    assert(!a.linked());
    const stopped=await h.wire('/api/order-preview',{method:'POST',body:JSON.stringify({kind:'stop',scope:first}),
      headers:{'X-Xukong-Key':h.key,'Content-Type':'application/json'}});
    assert.equal(stopped.status,200);
    lose=false;
    await a.link();await a.link();
    await until(()=>/本机已确认停止同步/.test(a.note()));
    assert.equal((await h.state()).orderPreviewScope,null);
    wrongShape=true;
    await a.link();await a.link();
    assert.match(a.note(),/正在确认停止同步/);
    await until(()=>/未确认/.test(a.note()));
    assert.equal((await h.state()).orderPreviewScope,null);
    assert.equal(route(h,'close').length,2,'no retry after an unconfirmed receipt');
  });
});

test('G01 source Stop plus G09: local A disappears immediately, delayed receipt cannot overwrite B',async t=>{
  for(const independent of [false,true]){
    await t.test(independent?'desktop Stop reaches Host first':'source close reaches Host',async()=>{
      await withHost(async h=>{
        const a=observer(h), overlay=pet(h);
        async function poll(){
          const started=performance.now();
          const state=await (await h.wire('/api/timeline',{headers:{'X-Xukong-Key':h.key}})).json();
          a.demoApi.observeScope(state.orderPreviewScope,started,state.orderPlanFixture);
          return state.orderPlanFixture;
        }
        await a.link();a.point();a.press();await by(h,'A-017');await poll();
        assert(a.rows[0].classList.contains('hit'));
        assert.match(a.plan.textContent,/Shift\+P/);
        a.planKey('KeyP');
        await until(()=>route(h,'plan_start').some(k=>k.status===200));
        const planA=await poll(), scopeA=planA.scope;
        assert.equal(planA.candidateId,'A-017');
        assert.equal(planA.status,'complete');
        assert.match(a.plan.textContent,/替身计划.*未执行/);

        const delayedClose=h.holdBefore('close'), closeReceipt=h.hold('close');
        let delayedCommit=null;
        try{
          await a.link(); // Source page's existing manual Sync toggle.
          await until(()=>delayedClose.release);
          assert(a.plan.hidden,'local Stop clears its own plan before the HTTP request reaches Host');
          assert(!a.linked());
          assert(!a.rows[0].classList.contains('hit'),'local Stop clears its own A hit');
          assert.doesNotMatch(a.text(),/A-017/);
          assert.match(a.note(),/正在确认停止同步/);
          const stillA=await poll();
          assert.equal(stillA.scope,scopeA);
          assert.equal(stillA.revision,planA.revision);
          assert.equal(stillA.status,'complete','actual Host still has A until revocation arrives');
          assert(a.plan.hidden,'new GET cannot repaint A during the local shutdown');
          const previousPrepare=route(h,'prepare').length, previousProbe=h.calls.filter(e=>e.route==='/api/order-demo').length;
          a.press();a.planKey('KeyP');
          assert.equal(route(h,'prepare').length,previousPrepare);
          assert.equal(h.calls.filter(e=>e.route==='/api/order-demo').length,previousProbe);

          if(independent){
            await overlay.poll();assert.match(overlay.status(),/A-017/);
            overlay.stop();
            await until(()=>route(h,'stop').some(k=>k.status===200));
            await by(h,undefined);
          }
          delayedClose.release();
          await until(()=>closeReceipt.release);
          assert.equal(route(h,'close')[0].status,independent?409:200);
          await by(h,undefined);

          await a.link();assert(a.linked());
          a.press();a.planKey('KeyP');
          assert.equal(route(h,'prepare').length,previousPrepare,'new sync still needs a fresh point');
          delayedCommit=h.hold('commit');
          a.point(75);a.press();await until(()=>delayedCommit.release);
          await by(h,'B-025');
          const rawB=await poll();
          assert.equal(rawB.candidateId,'B-025');
          assert(rawB.scope>scopeA&&rawB.revision>planA.revision);
          assert(a.plan.hidden,'the new current-source commit receipt is still in flight');
          a.planKey('KeyP');
          assert.equal(route(h,'plan_start').length,1);
          delayedCommit.release();
          await until(()=>a.rows[1].classList.contains('hit'));
          await poll();assert.match(a.plan.textContent,/Shift\+P/);
          a.planKey('KeyP');
          await until(()=>route(h,'plan_start').filter(k=>k.status===200).length===2);
          const planB=await poll();
          assert.equal(planB.candidateId,'B-025');
          assert.equal(planB.revision,rawB.revision);
          assert.equal(planB.status,'complete');

          closeReceipt.release();
          await sleep(15);
          assert.match(a.note(),/同步已开启/,'A response cannot replace B status');
          assert.match(a.plan.textContent,/替身计划.*未执行/);
          const after=await poll();
          assert.equal(after.scope,planB.scope);
          assert.equal(after.revision,planB.revision);
          assert.equal(after.candidateId,'B-025');
          assert.equal(route(h,'close').length,1);
          assert.equal(route(h,'clear').length,0,'local Stop sends close, not a second mutation');
          assert(h.calls.every(e=>e.route!=='/api/command'));
        }finally{delayedClose.release?.();closeReceipt.release?.();delayedCommit?.release?.();}
      },'planner');
    });
  }
});


test('combined acceptance: source Stop A, scoped draft gesture, then fresh B proof',async()=>{
  await withHost(async h=>{
    const a=observer(h,true), overlay=pet(h);
    const stage=async kind=>assert.deepEqual(await h.fixture({kind}),{ok:true});
    const planPoll=async()=>(await a.poll()).orderPlanFixture;
    await stage('draft');
    await overlay.poll();
    const draftA=(await h.state()).voiceDraft;
    assert.match(overlay.voiceDraftText(),/同一条虚构听写/);

    await planPoll(); // production timeline consumes all prior voice revisions
    await a.link();
    a.point();a.press();await by(h,'A-017');
    await until(()=>a.rows[0].classList.contains('hit'));
    await planPoll();
    assert.match(a.plan.textContent,/Shift\+P/);
    a.planKey('KeyP');
    await until(()=>route(h,'plan_start').some(x=>x.status===200));
    const planA=await planPoll();
    assert.equal(planA.candidateId,'A-017');
    assert.equal(planA.status,'complete');

    const delayedClose=h.holdBefore('close'), closeReceipt=h.hold('close');
    let delayedCommit=null;
    try {
      overlay.draftDown('pointer');
      await a.link();
      await until(()=>delayedClose.release);
      assert.equal((await planPoll()).scope,planA.scope,'Host has not yet seen the local Stop');
      assert(a.plan.hidden&&!a.rows[0].classList.contains('hit'));
      assert.match(a.note(),/正在确认停止同步/);
      assert.deepEqual((await h.state()).voiceDraft,draftA,'Stop cannot withdraw a real staged draft');

      delayedClose.release();await until(()=>closeReceipt.release);
      assert.equal(route(h,'close')[0].status,200);
      await by(h,undefined);
      assert.deepEqual((await h.state()).voiceDraft,draftA);

      await stage('withdraw');await overlay.poll();
      assert.equal(overlay.voiceDraftText(),'');
      await stage('draft');await overlay.poll();
      const draftB=(await h.state()).voiceDraft;
      assert.equal(draftB.text,draftA.text);assert.notEqual(draftB.id,draftA.id);
      overlay.draftClick('pointer');
      await overlay.poll();
      assert.equal(h.calls.filter(x=>x.kind==='take_voice_draft').length,0,
        'old physical gesture cannot take identical text from a new owner');
      assert.equal(overlay.composer(),'');
      assert.deepEqual((await h.state()).voiceDraft,draftB);
      overlay.draftDown('pointer');overlay.draftClick('pointer');
      await until(()=>overlay.composer()===draftB.text);
      assert.equal((await h.state()).voiceDraft,null);

      await planPoll(); // the new lease consumes the fresh voice watermark
      await a.link();assert(a.linked());
      const previous=route(h,'prepare').length;
      a.press();a.planKey('KeyP');
      assert.equal(route(h,'prepare').length,previous,'new lease alone does not resurrect a source point');
      delayedCommit=h.hold('commit');
      a.point(75);a.press();await until(()=>delayedCommit.release);
      await by(h,'B-025');
      const offeredB=await planPoll();
      assert.equal(offeredB.candidateId,'B-025');
      assert(offeredB.scope>planA.scope&&offeredB.revision>planA.revision);
      assert(a.plan.hidden,'Host B is not yet acknowledged by the current observer');
      a.planKey('KeyP');assert.equal(route(h,'plan_start').length,1);
      delayedCommit.release();await until(()=>a.rows[1].classList.contains('hit'));
      await planPoll();assert.match(a.plan.textContent,/Shift\+P/);
      a.planKey('KeyP');await until(()=>route(h,'plan_start').filter(x=>x.status===200).length===2);

      closeReceipt.release();
      const planB=await planPoll();
      assert.deepEqual([planB.scope,planB.revision,planB.candidateId,planB.status],
        [offeredB.scope,offeredB.revision,'B-025','complete']);
      assert.match(a.note(),/同步已开启/);
      assert.match(a.plan.textContent,/替身计划.*未执行/);
      assert.equal(overlay.composer(),draftB.text,'planning cannot alter manually staged text');
      const state=await h.state();
      assert.deepEqual([state.taskId,state.receipt,state.voiceDraft],[null,null,null]);
      assert.deepEqual(h.calls.filter(x=>x.route==='/api/command').map(x=>x.kind),['take_voice_draft']);
      assert.equal(route(h,'close').length,1);
      assert.equal(route(h,'clear').length,0);
    } finally {
      delayedClose.release?.();closeReceipt.release?.();delayedCommit?.release?.();
    }
  },'voice-draft-gesture-planner');
});


async function stageOrder(h,source,y=20){
  if(!source.linked())await source.link();
  source.point(y);source.press();
  await until(()=>/（指向位置只命中这一行，未确认）/.test(source.text()));
  source.stageDraft();
  await until(()=>/未发送、未授权/.test(source.draftNote()));
}
test('D3 copy on original source, blur withdraws live preview, pet fills exact historical ID only',async()=>{
  await withHost(async h=>{
    const a=observer(h,true), b=pet(h);
    await a.initialReady();
    await stageOrder(h,a);
    a.blur();
    await until(()=>route(h,'close').some(r=>r.status===200));
    await b.poll();
    assert.match(b.historical(),/A-017.*不是当前指向/);
    assert.equal((await h.state()).orderPreview,undefined);
    b.edit('用户输入在先');
    b.orderTake();
    assert.equal(b.composer(),'用户输入在先');
    assert.equal(route(h,'draft_take').length,0);
    b.edit('');b.orderTake();
    await until(()=>b.composer()==='A-017');
    assert.equal(route(h,'draft_take').length,1);
    assert.equal(route(h,'draft_proof').length,1);
    assert.equal(h.calls.filter(x=>x.route==='/api/command').length,0);
    assert.equal((await h.state()).taskId,null);
    assert.equal((await h.state()).receipt,null);
  },'order-history-draft');
});
test('D3 late take or proof never fills after input-edit then erase, explicit discard, or replacement B',async t=>{
  for(const mode of ['edit','discard','replacement']){
    await t.test(mode,async()=>{
      await withHost(async h=>{
        const a=observer(h,true), b=pet(h);
        await a.initialReady();await stageOrder(h,a);await b.poll();
        assert.match(b.historical(),/A-017/);
        const held=h.hold(mode==='discard'?'draft_proof':'draft_take');
        b.orderTake();
        await until(()=>held.release!==null);
        if(mode==='edit'){b.edit('用户输入已更改');b.edit('');}
        else if(mode==='discard'){
          b.orderDiscard();await until(()=>/已确认丢弃/.test(b.handoffNote()));
        } else {
          await stageOrder(h,a,80);await b.poll();assert.match(b.historical(),/B-025/);
        }
        held.release();
        await until(()=>mode==='replacement'||/丢弃|未填入/.test(b.handoffNote()));
        await sleep(20);
        assert.equal(b.composer(),'');
        if(mode==='replacement'){
          b.orderTake();await until(()=>b.composer()==='B-025');
        }
        assert.equal(h.calls.filter(x=>x.route==='/api/command').length,0);
      },'order-history-draft');
    });
  }
});
test('D3 older pointer and Space gestures cannot take a newly staged order number',async t=>{
  for(const method of ['pointer','space']) await t.test(method,async()=>{
    await withHost(async h=>{
      const a=observer(h,true), b=pet(h);
      await a.initialReady();await stageOrder(h,a);await b.poll();
      b.orderDown(method);
      await stageOrder(h,a,80);await b.poll();assert.match(b.historical(),/B-025/);
      b.orderTake(method);
      assert.equal(route(h,'draft_take').length,0);
      b.orderDown(method);b.orderTake(method);
      await until(()=>b.composer()==='B-025');
      assert.equal(route(h,'draft_take').length,1);
      assert.equal(h.calls.filter(x=>x.route==='/api/command').length,0);
    },'order-history-draft');
  });
});


test('D3 late successful proof is invalidated by an intervening B without a staged draft or global Stop',async t=>{
  for(const kind of ['B without copy','global Stop']) await t.test(kind,async()=>{
    await withHost(async h=>{
      const a=observer(h,true), b=pet(h);
      await a.initialReady();await stageOrder(h,a);await b.poll();
      const held=h.hold('draft_proof');
      b.orderTake();await until(()=>held.release!==null);
      if(kind==='global Stop'){
        await h.command({kind:'stop'});
      }else{
        a.point(80);a.press();await by(h,'B-025');
      }
      await b.poll();
      held.release();await sleep(30);
      assert.equal(b.composer(),'');
    },'order-history-draft');
  });
});


test('D3 expired or closed source before stage reaches Host creates no historical draft',async()=>{
  await withHost(async h=>{
    const a=observer(h,true), b=pet(h);
    await a.initialReady();await a.link();a.point();a.press();await by(h,'A-017');
    await until(()=>/只命中这一行/.test(a.text()));
    const held=h.holdBefore('draft_stage');
    a.stageDraft();await until(()=>held.release!==null);
    a.blur();
    await until(()=>route(h,'close').some(r=>r.status===200));
    held.release();
    await until(()=>route(h,'draft_stage').some(r=>r.status===409));
    await b.poll();
    assert.equal(b.historical(),'');
    assert.equal((await h.state()).orderDraftOffer,null);
  },'order-history-draft');
});
