'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');
const read = n => fs.readFileSync(path.join(__dirname, '../web', n), 'utf8');
const source = read('timeline.js');

async function run({startAtLoad=true}={}) {
  let now=1000, level=0, video=null, track=null, next=null, hold=false, blobCallback=null, readFailure=false;
  let chosen=0, stops=0; const requests=[],nodes=new Map(), noop=()=>{};
  let onPageHide;
  const ctx2d={drawImage:noop,getImageData:()=>{
    if(readFailure)throw Error('synthetic read failure');
    return {data:Uint8ClampedArray.of(level,level,level,255)};
  }};
  const node=()=>({width:1,height:1,textContent:'',options:[{},{}],classList:{remove:noop,toggle:noop},
    getContext:()=>ctx2d,append:noop,replaceChildren:noop,addEventListener:noop,
    toBlob:fn=>{ if(hold) blobCallback=fn; else fn({size:60}); }});
  const get=id=>{if(!nodes.has(id))nodes.set(id,node());return nodes.get(id);};
  const env=vm.createContext({document:{getElementById:get,createElement:tag=>{
    if(tag!=='video')return node();
    video={...node(),videoWidth:1,videoHeight:1,play:async()=>{},requestVideoFrameCallback:cb=>{next=cb;}};
    return video;
  },hasFocus:()=>true,visibilityState:'visible'},window:{addEventListener:(kind,fn)=>{if(kind==='pagehide')onPageHide=fn;}},history:{replaceState:noop},location:{pathname:'/timeline',hash:''},
  navigator:{mediaDevices:{getDisplayMedia:async()=>{chosen++;track={enabled:true,readyState:'live',muted:false,
    getSettings:()=>({displaySurface:'window'}),stop(){stops++;this.readyState='ended';}};
    return {getTracks:()=>[track],getVideoTracks:()=>[track]};}}},
  sessionStorage:{getItem:()=>null},AbortSignal,setTimeout:noop,performance:{now:()=>now},
  fetch:async url=>{requests.push(url);assert.equal(url,'/api/timeline');return {ok:true,json:async()=>({events:[],dropped:0,projection:'idle',nowUs:now*1000})};}
  });
  await vm.runInContext(source,env);
  const start=async()=>{get('scope').value='window';await get('start').onclick({isTrusted:true});};
  const frame=(time,ts=time,tint=level)=>{now=time;level=tint;const f=next;assert.equal(typeof f,'function');f(time,{presentationTime:ts});};
  const poll=async time=>{now=time;await vm.runInContext('poll()',env);};
  if(startAtLoad)await start();
  return {start,frame,poll,now:t=>{now=t;},status:()=>get('coverage').textContent,
    pagehide:()=>onPageHide({persisted:true}),shareStatus:()=>get('status').textContent,
    stop:()=>get('stop').onclick(),pending:()=>next,hold:()=>{hold=true;},complete:()=>{hold=false;blobCallback({size:60});},
    resize:(time,width=video.videoWidth,height=video.videoHeight)=>{
      now=time;video.videoWidth=width;video.videoHeight=height;video.onresize();
    },
    mute:()=>{track.muted=true;track.onmute();},
    failRead:value=>{readFailure=value;},
    armHint:()=>vm.runInContext(`{
      voiceCapture={revision:1,afterSeq:0,openedUs:1000000};
      const frame=session.samples.at(-1);
      remember(session,{x:.15,y:.6});
      session.voiceHint={captureRevision:1,cue:'select',frame,pointer:session.points.at(-1),
        onset:frame.shown,latestOnset:frame.shown,painted:true};
      refreshVoiceHint(session);
    }`,env),
    hint:()=>get('voice-decision').textContent,
    tryPoint:()=>vm.runInContext('remember(session,{x:.15,y:.6}); session.points.length',env),
    revision:()=>vm.runInContext('session?.samples.at(-1)?.imageRevision',env),
    verifies:()=>({chosen,stops,requests})};
}

test('no frame and an unchanged but freshly sampled image are different',async()=>{
  const f=await run();
  await f.poll(1450);assert.match(f.status(),/采样缺口/);
  f.frame(1500);assert.match(f.status(),/首帧/);assert.match(f.status(),/缺口 1 段/);
  f.frame(1700);assert.match(f.status(),/新采样未检出变化/);assert.match(f.status(),/缺口 1 段/);
  f.frame(1900,1900,180);assert.match(f.status(),/采样检测到变化/);
  const {chosen,stops,requests}=f.verifies();assert.equal(chosen,1);assert.equal(stops,0);
  assert.deepEqual(requests,['/api/timeline','/api/timeline']);
});
test('poll discovers missing frames; late or replayed timestamps cannot close the gap',async()=>{
  const f=await run();f.frame(1010);f.frame(1210);const first=f.revision();
  await f.poll(1610);assert.doesNotMatch(f.status(),/采样缺口：/);
  await f.poll(1611);assert.match(f.status(),/采样缺口：.*不能判断/);
  f.frame(1700,1210);assert.match(f.status(),/采样缺口：/);
  f.frame(1900,1550);assert.match(f.status(),/采样缺口：/);
  assert.equal(f.revision(),first,'delayed images do not enter source evidence');
  f.frame(2100,2100);assert.match(f.status(),/已恢复采样/);assert.match(f.status(),/缺口 1 段/);
  assert.ok(f.revision()>first,'an identical image after a gap is a new reference');
  f.frame(2400);await f.poll(2450);f.frame(3200);assert.match(f.status(),/缺口 2 段/);
});
test('sampling continues during compression; a late blob cannot heal a real gap',async()=>{
  const f=await run();f.hold();f.frame(1100);f.frame(1350);f.frame(1510);
  await f.poll(1550);assert.match(f.status(),/新采样未检出变化/);
  await f.poll(1950);assert.match(f.status(),/采样缺口：/);
  f.complete();assert.match(f.status(),/采样缺口：/);
  f.frame(2050);assert.match(f.status(),/缺口 1 段/);assert.match(f.status(),/已恢复采样/);
});
test('stop/new share clears old evidence, delayed old callbacks cannot change its status',async()=>{
  const f=await run();f.frame(1100);await f.poll(1580);const old=f.pending();f.stop();
  assert.doesNotMatch(f.status(),/采样缺口：/);await f.start();old(1600,{presentationTime:1600});
  assert.match(f.status(),/等待首帧/);f.frame(1700);assert.match(f.status(),/首帧/);
  assert.doesNotMatch(f.status(),/缺口 1 段/);assert.equal(f.verifies().chosen,2);
});
test('a backwards or future video stamp cannot promote its pixels to evidence of stability',async()=>{
  const f=await run();f.frame(1010);const revision=f.revision();f.frame(1210,1010,240);
  f.frame(1410,1410,0);assert.match(f.status(),/新采样未检出变化/);assert.equal(f.revision(),revision);
  f.frame(1620,4000,80);assert.equal(f.revision(),revision);
  f.frame(1850,1850,0);assert.match(f.status(),/已恢复采样/);assert.ok(f.revision()>revision);
  f.frame(2050);assert.match(f.status(),/新采样未检出变化/);
});
test('the existing ten second idle cutoff closes sharing, not an invented no-event result',async()=>{
  const f=await run();f.frame(1100);
  for(let t=1400;t<=11400;t+=400)await f.poll(t);
  assert.equal(f.verifies().stops,1);
  assert.match(f.status(),/未核实.*不能按零事件/);
});
test('a source shape round trip opens a new gap and rejects pre-resize frames',async()=>{
  const f=await run();f.frame(1010);f.resize(1200);
  assert.match(f.status(),/采样缺口：.*几何/);assert.equal(f.revision(),undefined);
  f.frame(1300,1190);assert.match(f.status(),/采样缺口：/);assert.equal(f.revision(),undefined);
  f.frame(1500);assert.match(f.status(),/已恢复采样/);
  assert.match(f.status(),/0\.01–0\.50 秒.*未补查/);
});
test('an open sampling gap is recognized even if Stop precedes the next poll',async()=>{
  const f=await run();f.frame(1010);f.now(1460);f.stop();
  assert.match(f.status(),/未核实.*不能按零事件/);assert.equal(f.verifies().stops,1);
});
test('a muted source is revoked; a stale source callback cannot reissue the gap status',async()=>{
  const f=await run();f.frame(1010);const old=f.pending();f.mute();
  assert.equal(f.verifies().stops,1);assert.equal(f.status(),'未在采样');
  await f.start();old(1100,{presentationTime:1100});assert.match(f.status(),/等待首帧/);
  f.frame(1150);assert.match(f.status(),/首帧/);assert.doesNotMatch(f.status(),/缺口/);
});
test('failed pixel read leaves no pointing evidence; a new good frame begins a reference',async()=>{
  const f=await run();f.frame(1010);const first=f.revision();f.failRead(true);
  f.frame(1210,1210,180);
  assert.match(f.status(),/采样缺口：.*读取画面失败/);assert.equal(f.revision(),undefined);
  f.failRead(false);f.frame(1400);
  assert.match(f.status(),/已恢复采样/);assert.ok(f.revision()>first);assert.match(f.status(),/缺口 1 段/);
});
test('slow presentation delivery cannot leave an old read-only pointer suggestion active',async()=>{
  const f=await run();await f.poll(1100);
  f.frame(1120);f.frame(1430,1140);f.armHint();
  assert.match(f.hint(),/只读建议/);
  await f.poll(1541);assert.match(f.status(),/采样缺口/);
  assert.match(f.hint(),/重新指示/);assert.equal(f.tryPoint(),1,'no new pointer on stale source');
  f.frame(1700);assert.match(f.status(),/已恢复采样/);
  assert.doesNotMatch(f.hint(),/只读建议/,'reacquisition cannot promote the old hint');
});
test('page exposes sampling coverage independently of raw frame/keyframe counters',()=>{
  assert.match(read('timeline.html'),/id="coverage"/);
});

test('page exit distinguishes a sharing session from a page that never shared',async()=>{
  const f=await run({startAtLoad:false});
  f.pagehide();await f.poll(1100);
  assert.equal(f.shareStatus(),'本页未共享屏幕');
  assert.equal(f.status(),'未在采样');
  assert.equal(f.verifies().chosen,0);
  assert.equal(f.verifies().stops,0);

  await f.start();f.pagehide();await f.poll(1200);
  assert.equal(f.shareStatus(),'本页共享已停止');
  assert.equal(f.status(),'未在采样');
  assert.equal(f.verifies().chosen,1);
  assert.equal(f.verifies().stops,1);
  assert.deepEqual(f.verifies().requests,Array(3).fill('/api/timeline'));
});
