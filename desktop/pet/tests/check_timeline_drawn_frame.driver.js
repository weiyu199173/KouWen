'use strict';
// Actual timeline.js; deterministic Canvas/DOM/media; actual authenticated Host HTTP.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {createInterface} = require('node:readline');
const input=createInterface({input:process.stdin});
const lines=input[Symbol.asyncIterator]();
const write=value=>process.stdout.write(JSON.stringify(value)+'\n');
const ack=async msg=>{
  write(msg);
  const reply=await lines.next();
  assert.deepEqual(JSON.parse(reply.value),{ok:true});
};
const settled=()=>new Promise(resolve=>setImmediate(resolve));
const src=fs.readFileSync(path.join(__dirname,'../web/timeline.js'),'utf8');
const old=process.argv[2]==='--expect-old-bug';

async function fixture(config, holdBitmap=false) {
  await ack({reset:true});
  let now=1000, temp, track, stopped=0, closed=0, calls=0, responseAt=null;
  const nodes=new Map(), callbacks=[], bitmaps=[];
  const no=()=>{};
  function node() {
    const obj={width:1,height:1,options:[{},{}],style:{},textContent:'',events:{},
      addEventListener(kind,fn){this.events[kind]=fn;}, getBoundingClientRect:()=>({left:0,top:0,width:400,height:200}),
      append:no,replaceChildren:no,classList:{remove:no,toggle:no}};
    obj.getContext=()=>({
      drawImage(input) {obj.pixel=input.pixel; obj.image=input.image;},
      getImageData:()=>({data:[obj.pixel,0,0,255]}),
      arc(x,y) {obj.marker=[x,y];},beginPath:no,stroke:no,
    });
    obj.toBlob=cb=>{const blob={image:obj.image,pixel:obj.pixel};callbacks.push(()=>cb(blob));};
    return obj;
  }
  const get=id=>{if(!nodes.has(id))nodes.set(id,node());return nodes.get(id);};
  const context=vm.createContext({
    document:{getElementById:get,visibilityState:'visible',hasFocus:()=>true,createElement(tag) {
      if(tag!=='video')return node();
      temp={videoWidth:400,videoHeight:200,play:async()=>{},
        requestVideoFrameCallback(fn){this.next=fn;}};
      return temp;
    }},
    navigator:{mediaDevices:{getDisplayMedia:async()=>{track={readyState:'live', displaySurface:'window',
      muted:false,getSettings:()=>({displaySurface:track.displaySurface}),stop:()=>stopped++};
      return {getTracks:()=>[track],getVideoTracks:()=>[track]};}}},
    location:{hash:'',pathname:'/timeline'},history:{replaceState:no},sessionStorage:{getItem:()=>config.key},
    window:{addEventListener:no},performance:{now:()=>now},
    setTimeout:no,AbortSignal,createImageBitmap:async blob=>{
      const bitmap={...blob,width:400,height:200,close:()=>closed++};
      if(!holdBitmap)return bitmap;
      return new Promise((resolve,reject)=>bitmaps.push({resolve:()=>resolve(bitmap),reject}));
    },
    async fetch(url,options){
      assert.equal(url,'/api/timeline');calls++;
      const r=await fetch(config.url+url,options), data=await r.json();
      if(responseAt!==null){now=responseAt;responseAt=null;}
      return {ok:r.ok,json:async()=>data};
    },
  });
  await ack({now});
  await vm.runInContext(src,context,{timeout:1000});
  const snap=()=>({anchor:get('anchor').width>1 ? get('anchor').image : null,
    marker:get('anchor').width>1 ? get('anchor').marker??null : null,
    match:get('match').textContent,span:get('span').textContent,decision:get('voice-decision').textContent});
  return {
    start:()=>get('start').onclick({isTrusted:true}),
    stop:()=>get('stop').onclick(),
    frame(ms,image,pixel,width=400){now=ms;Object.assign(temp,{image,pixel,videoWidth:width});temp.next(ms,{presentationTime:ms});},
    encode(){assert.ok(callbacks.length);callbacks.shift()();},
    async bitmap(ok=true){
      assert.ok(bitmaps.length);
      const callback=bitmaps.shift();
      if(ok)callback.resolve();
      else callback.reject(Error('synthetic obsolete decode failure'));
      await settled();
    },
    resize(ms,width,dispatch=true){
      now=ms;temp.videoWidth=width;
      if(dispatch)temp.onresize?.();
    },
    trackChange(ms,settings){now=ms;Object.assign(track,settings);},
    closed:()=>closed,
    active:()=>vm.runInContext('session !== null',context),
    point(ms,x,y){now=ms;get('live').events.pointermove({isTrusted:true,pointerType:'mouse',clientX:x,clientY:y});},
    async poll(ms,speech,terminal,timing={}){
      now=ms;responseAt=timing.received??ms;
      await ack({now:timing.host??now,speech,terminal});
      await vm.runInContext('poll()',context,{timeout:1000});await settled();
    },
    async pcmPoll(ms,kind,onset){
      now=ms;
      await ack({now,pcm:[kind,onset]});
      await vm.runInContext('poll()',context,{timeout:1000});await settled();
    },
    get, snap, calls:()=>calls, stopped:()=>stopped,
  };
}

async function check() {
  const config=JSON.parse((await lines.next()).value);
  const a=await fixture(config);
  await a.start();
  a.frame(1020,'A',20);a.encode();a.point(1040,80,50);a.frame(1220,'B',210);
  // B is already visible, but its toBlob callback has not been released.
  assert.equal(a.get('live').image,'B');
  a.point(1230,320,150);
  await a.poll(1310,[1,1240,1290]);
  const pending=a.snap();
  if(old) {
    assert.equal(pending.anchor,'A');
    assert.deepEqual(pending.marker,[320,150]);
    assert.match(pending.span,/采样中未见变化/);
  } else {
    assert.equal(pending.anchor,null);
    assert.match(pending.match,/尚未就绪/);
  }
  a.encode();await a.poll(1360);
  assert.deepEqual(a.snap(),pending,'old utterance is not rerun after B is encoded');
  a.point(1380,320,150);await a.poll(1460,[2,1390,1440]);
  assert.equal(a.snap().anchor,'B');
  assert.deepEqual(a.snap().marker,[320,150]);

  const b=await fixture(config);
  await b.start();
  b.frame(1020,'A',20);b.encode();b.point(1040,80,50);
  b.frame(1220,'B',210);b.point(1230,320,150);
  await b.poll(1310,[1,1070,1160]);
  const earlier=b.snap();
  assert.equal(earlier.anchor,'A');assert.deepEqual(earlier.marker,[80,50]);
  await b.poll(1360,[2,1070,1280]);
  const during=b.snap();
  assert.equal(during.anchor,'A');assert.deepEqual(during.marker,[80,50]);
  if(!old) assert.match(during.span,/画面尚未就绪/);

  const c=await fixture(config);
  await c.start();
  c.frame(1020,'A',20);c.encode();c.point(1040,80,50);
  c.frame(1220,'A',20); // unchanged pixels: no new encoding required
  await c.poll(1310,[1,1240,1290]);
  const same=c.snap();
  assert.equal(same.anchor,'A');assert.deepEqual(same.marker,[80,50]);

  const d=await fixture(config);
  await d.start();
  d.frame(1020,'A',20);d.encode();d.point(1040,80,50);
  d.frame(1220,'B',210);d.encode(); // new image before speech, no new pointer
  await d.poll(1310,[1,1240,1290]);
  const unpaired=d.snap();
  assert.equal(unpaired.anchor,'B');
  if(old) assert.deepEqual(unpaired.marker,[80,50]);
  else assert.equal(unpaired.marker,null);

  const e=await fixture(config);
  await e.start();
  e.frame(1020,'A',20);e.encode();e.point(1040,80,50);
  e.frame(1220,'B',210,420);e.encode();
  await e.poll(1310,[1,1070,1160]);
  const resized=e.snap();
  assert.equal(resized.anchor,null);
  e.stop();await e.start();e.frame(1340,'C',120);e.encode();
  await e.poll(1480,[2,1150,1190]);
  const restarted=e.snap();
  assert.equal(restarted.anchor,null);
  assert.equal(e.stopped(),1);
  let voice=null;
  if (!old) {
    const f=await fixture(config);
    await f.start();
    f.frame(1020,'A',20);f.encode();f.point(1040,80,50);
    await f.poll(1140,[1,1070,1110]);
    assert.equal(f.snap().anchor,'A');

    const startCancel=performance.now();
    await f.poll(1160,undefined,[1,'cancel']);
    const cancelPollMs=performance.now()-startCancel;
    assert.equal(f.snap().anchor,null,'a real Host cancellation cue clears the current anchor');
    assert.match(f.snap().decision,/已取消/);
    assert.equal(f.stopped(),0,'cancelling a turn does not revoke window capture');
    f.frame(1220,'B',210);f.encode();f.point(1240,320,150);
    f.frame(1420,'B',210);
    const startSelect=performance.now();
    await f.poll(1490,[2,1260,1450],[2,'select']);
    const selectPollMs=performance.now()-startSelect;
    assert.equal(f.snap().anchor,'B');assert.deepEqual(f.snap().marker,[320,150]);
    assert.match(f.snap().decision,/只读建议.+核对/);
    assert.equal(f.stopped(),0);
    await f.poll(1510,undefined,[1,'cancel']);
    assert.match(f.snap().decision,/只读建议/,'an old terminal leaves the next anchor alone');
    f.frame(1620,'C',20);
    assert.doesNotMatch(f.snap().decision,/只读建议/);
    assert.match(f.snap().decision,/重新指示/);
    f.encode();
    f.point(1640,80,50);f.frame(1820,'C',20);
    await f.poll(1880,[3,1650,1840],[3,'clarify']);
    assert.equal(f.snap().anchor,null);
    assert.match(f.snap().decision,/不明确/);
    f.point(1900,80,50);f.frame(2020,'C',20);
    f.point(2040,320,150);
    await f.poll(2080,[4,1910,2050],[4,'select']);
    assert.match(f.snap().decision,/无法连续核对/);
    assert.equal(f.stopped(),0);
    assert.equal(f.calls(),7,'only authenticated read-only timeline requests');
    voice={cancelPollMs,selectPollMs,timelineGets:f.calls(),userOperations:0};
  }
  let clockOverlap=null;
  if (!old) {
    const midpoint=process.env.XK_CLOCK_VARIANT==='midpoint';
    const paint=await fixture(config);await paint.start();
    paint.frame(1020,'A',20);paint.encode();paint.point(1040,80,50);
    paint.frame(1220,'B',210);paint.encode();paint.point(1230,320,150);
    await paint.poll(1310,[1,1220,1280],[1,'select'],{host:1314,received:1350});
    const changedFrame=paint.snap();
    assert.equal(changedFrame.anchor,midpoint?'B':null);
    assert.deepEqual(changedFrame.marker,midpoint?[320,150]:null);
    paint.point(1360,320,150);paint.frame(1410,'B',210);
    await paint.poll(1510,[2,1450,1500],[2,'select'],{host:1514,received:1550});
    assert.deepEqual(paint.snap().marker,[320,150],'clearly newer speech still marks B');

    const pointer=await fixture(config);await pointer.start();
    pointer.frame(1020,'A',20);pointer.encode();pointer.point(1040,80,50);
    pointer.frame(1220,'A',20);pointer.point(1230,320,150);
    await pointer.poll(1310,[1,1225,1280],[1,'select'],{host:1314,received:1350});
    const movedPointer=pointer.snap();
    assert.equal(movedPointer.anchor,'A','unchanged pixels remain diagnostic');
    assert.deepEqual(movedPointer.marker,midpoint?[320,150]:null);
    if(!midpoint)assert.match(movedPointer.decision,/重新指示/);
    clockOverlap={changedFrame,movedPointer,fresh:paint.snap(),userOperations:0};
  }
  const lifecycle=old?null:await sourceLifecycle(config);
  const pcmLifecycle=old?null:await pcmSourceLifecycle(config);
  write({report:{node:process.version,old,pending,earlier,during,same,unpaired,resized,restarted,
    clockOverlap,voice,lifecycle,pcmLifecycle,actualTimelineGets:[a,b,c,d,e].reduce((sum,x)=>sum+x.calls(),0)}});
}
async function sourceLifecycle(config) {
  const size=await fixture(config,true);
  await size.start();
  size.frame(1020,'A',20);size.encode();size.point(1040,80,50);
  await size.poll(1140,[1,1070,1110],[1,'select']);
  // The source's dimensions change without requiring a new video-frame callback.
  size.resize(1160,440,false);
  await size.bitmap();
  assert.equal(size.snap().anchor,null,'A was decoded after a raw resize and must not reappear');
  assert.equal(size.closed(),1);
  assert.equal(size.active(),true,'resize retires evidence, not the sharing selection');
  assert.equal(size.get('live').width,1);
  size.frame(1200,'B',210,440);size.encode();
  await size.poll(1280,[2,1230,1250],[2,'select']);
  await size.bitmap();
  assert.equal(size.snap().anchor,'B','newly observed B may remain visible for diagnosis');
  assert.equal(size.snap().marker,null,'paint alone does not reuse a pointer from A');
  size.point(1300,320,150);size.frame(1410,'B',210,440);
  await size.poll(1470,[3,1310,1440],[3,'select']);
  await size.bitmap();
  assert.equal(size.snap().anchor,'B');
  assert.ok(size.snap().marker,'fresh pointer, image and voice can designate B');
  assert.match(size.snap().decision,/只读建议/);
  await size.poll(1490,undefined,[1,'cancel']);
  assert.match(size.snap().decision,/只读建议/,'old A terminal cannot revoke fresh B');
  // A queued resize may arrive after the exposed dimensions return to 440.
  size.resize(1510,440);
  assert.equal(size.snap().anchor,null,'a queued video resize clears the anchor even with the same current size and no new frame');
  assert.equal(size.get('live').width,1);
  assert.equal(size.active(),true);

  const reject=await fixture(config,true);
  await reject.start();
  reject.frame(1020,'A',20);reject.encode();reject.point(1040,80,50);
  await reject.poll(1140,[1,1070,1110],[1,'select']);
  reject.resize(1160,440,false);
  await reject.bitmap(false);
  assert.equal(reject.active(),true,'obsolete decode rejection must not revoke the current sharing selection');
  assert.equal(reject.stopped(),0);

  const ended=await fixture(config,true);
  await ended.start();
  ended.frame(1020,'A',20);ended.encode();ended.point(1040,80,50);
  await ended.poll(1140,[1,1070,1110],[1,'select']);
  ended.trackChange(1160,{readyState:'ended'});
  await ended.bitmap();
  assert.equal(ended.snap().anchor,null,'a delayed decode cannot republish after silent end');
  assert.equal(ended.get('live').width,1);
  assert.equal(ended.stopped(),1);
  assert.equal(ended.active(),false);
  await ended.start();
  ended.frame(1200,'B',210);ended.encode();ended.point(1230,320,150);
  await ended.poll(1300,[2,1240,1280],[2,'select']);
  await ended.bitmap();
  assert.equal(ended.snap().anchor,'B','only a new explicit start and evidence regain an anchor');
  assert.equal(ended.stopped(),1);

  const wrong=await fixture(config);
  await wrong.start();
  wrong.frame(1020,'A',20);wrong.encode();wrong.point(1040,80,50);
  await wrong.poll(1140,[1,1070,1110],[1,'select']);
  assert.equal(wrong.snap().anchor,'A');
  wrong.trackChange(1160,{displaySurface:'monitor'});
  await wrong.poll(1200);
  assert.equal(wrong.snap().anchor,null,'an invalid surface clears a painted anchor on the next poll even without a media callback');
  assert.equal(wrong.get('live').width,1);
  assert.equal(wrong.stopped(),1);

  const disabled=await fixture(config,true);
  await disabled.start();
  disabled.frame(1020,'A',20);disabled.encode();disabled.point(1040,80,50);
  await disabled.poll(1140,[1,1070,1110],[1,'select']);
  disabled.trackChange(1160,{enabled:false});
  await disabled.bitmap();
  assert.equal(disabled.snap().anchor,null,'a disabled but live track is no longer evidence');
  assert.equal(disabled.stopped(),1);

  return {oldSuccessAfterResize:false,oldFailureStoppedSharing:false,
    sameSizeResizeClearedWithoutFrame:true,endedClearedWithoutEvent:true,invalidSurfaceClearedOnPoll:true,
    disabledCleared:true,
    freshB:true, timelineGets:[size,reject,ended,wrong,disabled].reduce((sum,x)=>sum+x.calls(),0),userOperations:0};
}
async function pcmSourceLifecycle(config) {
  const v=await fixture(config,true);
  await v.pcmPoll(1750,'wake',1050); // Not observing a screen during the wake.
  await v.start();
  v.frame(1770,'A',20);v.encode();v.point(1790,80,50);
  for(const ms of [1970,2170,2370,2570,2770])v.frame(ms,'A',20);
  await v.pcmPoll(2840,'select',1820);
  assert.match(v.snap().decision,/等待参考画面/);
  v.trackChange(2860,{readyState:'ended'});
  await v.bitmap();
  assert.equal(v.snap().anchor,null);
  assert.equal(v.stopped(),1);
  await v.pcmPoll(3560,'wake',2880);
  await v.start(); // A new explicit selection, never automatic re-opening.
  v.frame(3580,'B',210);v.encode();v.point(3600,320,150);
  for(const ms of [3780,3980,4180,4380,4580])v.frame(ms,'B',210);
  await v.pcmPoll(4650,'select',3630);
  await v.bitmap();
  assert.equal(v.snap().anchor,'B');
  assert.deepEqual(v.snap().marker,[320,150]);
  assert.match(v.snap().decision,/只读建议/);
  assert.equal(v.stopped(),1);
  v.stop();
  assert.equal(v.stopped(),2);
  assert.equal(v.snap().anchor,null);
  return {pcm:'synthetic PCM16, actual VoiceController VAD and Host, scripted decoder',
    offeredA:false,freshB:true,manualStopCleared:true,timelineGets:v.calls(),userOperations:0};
}
check().catch(error=>{console.error(error);process.exitCode=1;}).finally(()=>{input.close();process.stdin.pause();});
