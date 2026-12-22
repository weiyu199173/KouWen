// Uses the real timeline.js sampling seam, fake time/canvas and manual encoder receipts.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const filename = process.env.XK_OBSERVATION_BASELINE || path.join(__dirname, '../web/timeline.js');
const script = fs.readFileSync(filename, 'utf8').replace(/\npoll\(\);\s*$/, '\n');
function fixture(delay = 650, w = 16, h = 9, trackReadiness = false) {
  const nodes = new Map();
  const no = () => {};
  let now = 100, scene, drawn, drawnAt, captures = 0, readbacks = 0, peak = 0, stopped = 0, network = 0;
  const waiting = [], encodes = [], samples = [], encodeSourceAge = [], firstReady = new Map();
  const node = id => ({
    width: 1, height: 1, textContent: '', disabled: false, addEventListener: no,
    classList: {remove: no},
    getContext: () => ({
      drawImage: () => { drawn = scene; drawnAt = now; captures++; },
      getImageData: (_x,_y,width,height) => {
        readbacks++;
        const data = new Uint8ClampedArray(width * height * 4);
        if (drawn === 'flash') data[0] = 255;
        if (drawn === 'subtle') data[0] = 20;
        if (drawn === 'alpha') data[3] = 1;
        if (typeof drawn === 'number') data[0] = drawn;
        if (drawn === 'new') data.fill(120);
        return {data};
      }
    }),
    toBlob: cb => {
      assert.equal(id, 'live');
      const job = {at:now, due:now+delay, image:drawn, cb};
      encodes.push({at:now, image:drawn});
      encodeSourceAge.push(now-drawnAt);
      waiting.push(job);
      peak = Math.max(peak, waiting.length);
    }
  });
  const get = id => {
    if (!nodes.has(id)) nodes.set(id, node(id));
    return nodes.get(id);
  };
  const ctx = vm.createContext({
    document:{getElementById:get}, location:{hash:'',pathname:'/timeline'},
    history:{replaceState:no}, sessionStorage:{getItem:()=>null},
    window:{addEventListener:no}, performance:{now:()=>now},
    fetch:()=>{network++; throw Error('network is unavailable in this fixture');},
    finiteSize:[w,h], sampleTime:()=>now, trackStopped:()=>{stopped++;},
  });
  const call = code => vm.runInContext(code,ctx);
  call(script);
  call(`const share = () => ({
    video:{videoWidth:finiteSize[0],videoHeight:finiteSize[1],requestVideoFrameCallback:()=>{}},
    track:{readyState:'live', getSettings:()=>({displaySurface:'window'})},
    stream:{getTracks:()=>[{stop:trackStopped}]}, display:'window',
    generation:0, imageRevision:0, samples:[], points:[], count:0, keys:0,
    started:sampleTime(), geometrySince:sampleTime(), last:-Infinity,
    coverage:{lastAt:null, lastKind:null, gapDetectedAt:null, gapReason:null, gapCount:0, lastGap:null}
  });
  session = share();
  const clockTick = () => {clock = {syncedAt:sampleTime()};};
  const frames = () => session.samples.map(f=>[f.ts,f.imageRevision,f.blob?.image??null,!!f.discarded]);
  const pendingCount = () => Number(!!session?.pendingImage);
  const nativeSample = () => sample(session, sampleTime(), {presentationTime:sampleTime()});`);
  function recordReady() {
    if (!trackReadiness) return;
    for (const [t, , blob] of JSON.parse(call('JSON.stringify(frames())'))) {
      if (blob !== null && !firstReady.has(t)) firstReady.set(t, now);
    }
  }
  function advance(t) {
    assert.ok(now <= t || t === 100);
    while (waiting[0]?.due <= t) {
      const {due,image,cb} = waiting.shift();
      now=due; call('clockTick()');
      cb({image,size:104}); // exact bitmap at invocation, not the later live canvas
      recordReady();
    }
    now=t; call('clockTick()');
  }
  function present(t,label) {
    advance(t); scene=label;
    const begin=process.hrtime.bigint();
    const old=captures;
    call('nativeSample()');
    const ns=Number(process.hrtime.bigint()-begin);
    if (captures !== old) samples.push({t,label,ns});
    recordReady();
  }
  return {advance, present, call, encodes, samples, get, encodeSourceAge, firstReady,
    readbacks:()=>readbacks, peak:()=>peak, waiting:()=>waiting.length, stopped:()=>stopped, network:()=>network,
    frames:()=>JSON.parse(call('JSON.stringify(frames())'))};
}

test('slow encoder: an exact A return has its own time/revision; the missing flash stays a gap', () => {
  const f = fixture();
  f.present(100,'still');
  f.present(300,'flash');
  f.present(500,'still');
  assert.equal(f.call('pendingCount()'),0,'do not encode a second, exactly equal draw');
  assert.deepEqual(f.samples.map(x=>x.label), ['still','flash','still']);
  assert.equal(f.frames()[1][3],true,'superseded flash must never borrow a blob');
  assert.deepEqual(f.frames()[2],[500,3,null,false],'do not backdate or adopt the old revision');
  f.advance(770);
  assert.deepEqual(f.encodes,[{at:100,image:'still'}]);
  assert.deepEqual(f.frames(),[[100,1,'still',false],[300,2,null,true],[500,3,'still',false]]);
  assert.match(f.call(`formatSpan(spanEvidence(session,
    {observedUs:100000,lastVoicedUs:550000,receivedUs:770000}, 100, f=>f.shown,
    session.samples[0], {x:.5,y:.5}))`), /有采样未保留.*画面有变化/);
  assert.equal(f.peak(),1);
  assert.equal(f.network(),0);
});

test('exact repeats alias a single buffer; the next fresh identical sample after revocation has a new revision', () => {
  const f = fixture();
  f.present(100,'still'); f.present(300,'still');
  assert.deepEqual(f.frames().map(x=>x[1]),[1,1]);
  assert.equal(f.encodes.length,1);
  f.advance(400);
  f.call('session.evidenceAfter=sampleTime();');
  f.present(500,'still'); f.present(700,'still');
  assert.deepEqual(f.frames().map(x=>x[1]),[1,1,2,2]);
  f.advance(780);
  assert.deepEqual(f.frames().map(x=>x[2]),[null,null,null,null]);
  f.advance(1400);
  assert.deepEqual(f.frames().map(x=>x[2]),[null,null,'still','still']);
  assert.equal(f.network(),0);
});

test('stop drops all queued evidence, and old completion cannot enter a restarted sharing', () => {
  const f = fixture();
  f.present(100,'still'); f.present(300,'flash');
  f.call("let old = session; stop('stopped');");
  assert.equal(f.call('old.samples.length'),0);
  assert.equal(f.call('old.previous === null && old.pendingImage === null && old.voiceHint === null && old.imageAnchor === null'),true);
  assert.equal(f.call('imageEncode.owner'),null);
  assert.equal(f.get('live').width,1);
  assert.equal(f.stopped(),1);
  f.call('session = share();');
  f.present(500,'new');
  assert.deepEqual(f.encodes,[{at:100,image:'still'}]);
  f.advance(800);
  assert.deepEqual(f.encodes,[{at:100,image:'still'},{at:750,image:'new'}]);
  assert.equal(f.frames()[0][2],null);
  f.advance(1400);
  assert.equal(f.frames()[0][2],'new');
  assert.equal(f.peak(),1);
  assert.equal(f.network(),0);
});

test('old geometry and expired queued images cannot be encoded or promoted', () => {
  const f = fixture(1100);
  f.present(100,'still'); f.present(300,'flash');
  f.advance(310);
  f.call('session.video.videoWidth=20; syncSource(session);');
  assert.equal(f.call('pendingCount()'),0);
  f.present(500,'new');
  f.advance(1200);
  assert.equal(f.encodes.length,1,'700 ms old queued frame must not start compression');
  assert.equal(f.frames()[0][3],true);
  f.present(1300,'new');
  assert.equal(f.encodes[1].image,'new');
  assert.equal(f.network(),0);
});

test('sustained overload has one queued slot, one active compression and bounded historical retention', t => {
  const f = fixture(650,640,360);
  let peakQueued=0, peakHistory=0, peakRetained=0;
  const period = 200, count = 64;
  const expected = new Set();
  for (let i=0;i<count;i++) {
    const at=100+period*i;
    const flash=i%7===2;
    // A single presented frame is a localized temporary change. The full
    // screen changes independently every 4 seconds.
    const scene=flash?'flash':Math.floor(i/20)%2?'new':'still';
    if (flash) expected.add(at);
    f.present(at,scene);
    peakQueued=Math.max(peakQueued,f.call('pendingCount()'));
    peakHistory=Math.max(peakHistory,f.call('session.samples.length'));
    peakRetained=Math.max(peakRetained,f.call('new Set(session.samples.map(x=>x.blob).filter(Boolean)).size'));
  }
  const report = {
    presented:count, captured:f.samples.length, encodes:f.encodes.length,
    flashed:expected.size, observedFlashes:f.samples.filter(x=>expected.has(x.t)).length,
    preservedFlashes:f.encodes.filter(x=>x.image==='flash').length,
    pendingMax:peakQueued, activeMax:f.peak(), historyMax:peakHistory, compressedMax:peakRetained
  };
  const micros=f.samples.map(x=>x.ns/1000).sort((a,b)=>a-b);
  report.sampleHandlerUsP50=Math.round(micros[Math.ceil(micros.length/2)-1]);
  report.sampleHandlerUsWorst=Math.round(micros.at(-1));
  const ages=f.encodeSourceAge.sort((a,b)=>a-b);
  report.encodeSourceAgeMsP50=ages[Math.ceil(ages.length/2)-1];
  report.encodeSourceAgeMsWorst=ages.at(-1);
  t.diagnostic(JSON.stringify(report));
  assert.equal(report.observedFlashes,report.flashed);
  assert.equal(report.captured,report.presented);
  assert.equal(peakQueued,1);
  assert.equal(f.peak(),1);
  assert.ok(peakHistory<=64);
  assert.equal(f.network(),0);
});

test('low optical difference does not assign the old blob a new observation time', () => {
  const f = fixture(100);
  f.present(100,'still'); f.advance(250); f.present(300,'subtle'); f.advance(360);
  assert.deepEqual(f.frames(), [[100,1,'still',false],[300,2,null,false]]);
  f.advance(400);
  assert.deepEqual(f.frames(), [[100,1,'still',false],[300,2,'subtle',false]]);
  assert.equal(f.network(),0);
});

test('low-delta workload reports occupancy and explicit gaps', t => {
  const f = fixture(650,640,360,true);
  const seen = new Map(), expected = new Map();
  let pendingMax = 0;
  const period = 200, count = 64;
  function record() {
    for (const [at, , blob, dropped] of f.frames()) seen.set(at,{blob,dropped});
  }
  for (let i=0;i<count;i++) {
    const at = 100 + i*period;
    // Enough quiet samples to retain A, then small alternating changes.
    const scene = i >= 5 && i % 2 ? 'subtle' : 'still';
    expected.set(at,scene); f.present(at,scene); record();
    pendingMax=Math.max(pendingMax,f.call('pendingCount()'));
  }
  f.advance(100+(count-1)*period+1300); record();
  const report = {
    captured:f.samples.length, encodes:f.encodes.length,
    explicitGaps:[...seen.values()].filter(s=>s.dropped).length,
    mismatchedAliases:[...seen].filter(([at,s])=>s.blob && s.blob!==expected.get(at)).length,
    retained:[...seen.values()].filter(s=>s.blob).length,
    readyWithin400:[...f.firstReady].filter(([at,ready])=>ready-at<=400).length,
    readbacks:f.readbacks(), pendingMax, activeMax:f.peak()
  };
  t.diagnostic(JSON.stringify(report));
  assert.equal(report.captured,count);
  assert.ok(report.pendingMax <= 1);
  assert.equal(report.activeMax,1);
  assert.equal(f.network(),0);
});

test('a completed exact anchor may be displayed immediately but cannot cross a new evidence cutoff', () => {
  const f = fixture(100);
  f.present(100,'still'); f.advance(230); f.present(300,'still');
  assert.deepEqual(f.frames()[1],[300,1,'still',false]);
  f.advance(350); f.call('session.evidenceAfter=sampleTime();');
  f.present(500,'still');
  assert.deepEqual(f.frames()[2],[500,2,null,false]);
  f.advance(600);
  assert.deepEqual(f.frames()[2],[500,2,'still',false]);
});

test('changing the alpha byte is not an exact return', () => {
  const f = fixture(100);
  f.present(100,'still'); f.advance(250); f.present(300,'alpha');
  assert.deepEqual(f.frames()[1],[300,2,null,false]);
  f.advance(400);
  assert.deepEqual(f.frames()[1],[300,2,'alpha',false]);
});

test('wholly unique frames still drop rather than acquire another revision’s Blob', t => {
  const f = fixture(650,640,360,true), seen = new Map();
  for (let i=0; i<64; i++) {
    f.present(100+200*i, i+1);
    for (const [at, , blob, dropped] of f.frames()) seen.set(at,{blob,dropped});
  }
  f.advance(14000);
  for (const [at, , blob, dropped] of f.frames()) seen.set(at,{blob,dropped});
  const counts = {
    unique:seen.size, retained:[...seen.values()].filter(s=>s.blob!==null).length,
    explicitGaps:[...seen.values()].filter(s=>s.dropped).length,
    mismatches:[...seen].filter(([at,s])=>s.blob!==null && s.blob!==1+(at-100)/200).length,
    activeMax:f.peak()
  };
  t.diagnostic(JSON.stringify(counts));
  assert.equal(counts.unique,64);
  assert.ok(counts.explicitGaps>0);
  assert.equal(counts.mismatches,0);
  assert.equal(counts.activeMax,1);
  assert.equal(f.network(),0);
});

test('quiet repeat and three-state schedules expose the throughput tradeoff', t => {
  for (const [name, labels] of [['quiet', ['still']], ['three-state', ['still','subtle','new']]]) {
    const f = fixture(650, 640, 360, true), seen = new Map(), expected = new Map();
    function record() {
      for (const [at, , blob, dropped] of f.frames()) seen.set(at,{blob,dropped});
    }
    for (let i=0; i<64; i++) {
      const label=labels[i%labels.length], at=100+200*i;
      expected.set(at,label); f.present(at,label); record();
    }
    f.advance(14000); record();
    const wall=f.samples.map(x=>x.ns/1000).sort((a,b)=>a-b);
    const report = {name, retained:[...seen.values()].filter(s=>s.blob!==null).length,
      readyWithin400:[...f.firstReady].filter(([at,ready])=>ready-at<=400).length,
      gaps:[...seen.values()].filter(s=>s.dropped).length,
      mismatches:[...seen].filter(([at,s])=>s.blob!==null && s.blob!==expected.get(at)).length,
      readbacks:f.readbacks(), encodes:f.encodes.length, activeMax:f.peak(),
      handlerUsP50: Math.round(wall[Math.ceil(wall.length/2)-1]),
      handlerUsWorst: Math.round(wall.at(-1))};
    t.diagnostic(JSON.stringify(report));
    assert.equal(report.mismatches,0);
    assert.equal(report.activeMax,1);
    assert.equal(f.network(),0);
    if (name==='quiet') {
      assert.equal(report.retained,64);
      assert.equal(report.encodes,1);
    }
  }
});

test('only the accepted latest canvas was encoded, not the later unaccepted presentation', () => {
  const f = fixture();
  f.present(100,'still'); f.present(300,'flash'); f.present(500,'new');
  f.present(550,'alpha'); // rate gate: source advanced, canvas did not
  f.advance(760);
  assert.deepEqual(f.encodes,[{at:100,image:'still'},{at:750,image:'new'}]);
  f.advance(1400);
  assert.deepEqual(f.frames(),[[100,1,'still',false],[300,2,null,true],[500,3,'new',false]]);
});

test('same-size orientation reset retires old exact pixels and the old callback', () => {
  const f = fixture();
  f.present(100,'still'); f.advance(210);
  f.call('resetGeometry(session, session.video);'); // same-size browser resize event
  assert.equal(f.call('session.imageAnchor === null && session.previous === null'),true);
  f.present(300,'still'); f.present(700,'still');
  f.advance(750);
  assert.deepEqual(f.frames().map(x=>x[2]),[null,null]);
  assert.equal(f.encodes.length,2);
  f.advance(1400);
  assert.deepEqual(f.frames().map(x=>x[2]),['still','still']);
  assert.equal(f.peak(),1);
});
