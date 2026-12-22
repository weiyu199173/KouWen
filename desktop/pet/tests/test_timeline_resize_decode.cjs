// Run with node --test desktop/pet/tests/test_timeline_resize_decode.cjs.
// Uses the actual observation-page script and an isolated, synthetic DOM.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const script = fs.readFileSync(path.join(__dirname, '../web/timeline.js'), 'utf8');

async function fixture() {
  const nodes = new Map();
  const no = () => {};
  const ctx2d = {drawImage: no, beginPath: no, arc: no, stroke: no};
  const node = () => ({
    width: 1, height: 1, textContent: '', disabled: false,
    addEventListener: no, append: no, replaceChildren: no,
    classList: {remove: no}, getContext: () => ctx2d
  });
  const get = id => {
    if (!nodes.has(id)) nodes.set(id, node());
    return nodes.get(id);
  };
  const callbacks = [];
  let stopped = 0, closed = 0;
  const context = vm.createContext({
    document: {getElementById: get, createElement: node, visibilityState:'visible', hasFocus:()=>true},
    location: {hash: '', pathname: '/timeline'}, history: {replaceState: no},
    sessionStorage: {getItem: () => null}, window: {addEventListener: no},
    performance: {now: () => 1000},
    AbortSignal, fetch: async () => ({ok: true, json: async () => ({
      events: [], nowUs: 1000000, dropped: 0, projection: 'idle'
    })}), setTimeout: no,
    createImageBitmap: () => new Promise((resolve, reject) => callbacks.push({
      ok: () => resolve({width: 180, height: 180, close: () => closed++}),
      fail: () => reject(new Error('synthetic image failure'))
    })),
    stopTrack: () => { stopped++; }
  });
  const call = source => vm.runInContext(source, context);
  const flush = () => new Promise(resolve => setImmediate(resolve));
  call(script);
  await flush();
  call(`const fakeCapture = () => ({
    number: 1, generation: 0, display: 'window', points: [], surface: false, width:180, height:180, geometrySince:800,
    video:{videoWidth:180,videoHeight:180},
    track:{readyState:'live',muted:false,getSettings:()=>({displaySurface:'window'})},
    samples: [{shown: 900, blob: 'synthetic-image'}],
    stream: {getTracks: () => [{stop: stopTrack}]}
  });
  const currentVoice = {revision:1, afterSeq:0, openedUs:700000};
  const voiceRender = data => render({...data,voiceCapture:currentVoice});
  const speech = seq => voiceRender({projection:'idle', dropped:0,
    events:[{seq, revision:seq, source:'voice', kind:'speech', observedUs:950000, receivedUs:980000}]});
  session = fakeCapture(); speech(1);`);
  assert.equal(callbacks.length, 1);
  return {call, callbacks, flush, get, stopped: () => stopped, closed: () => closed};
}

test('a decode rejected after resize leaves sharing active and accepts a new anchor', async () => {
  const f = await fixture();
  f.call('resetGeometry(session, {videoWidth:180, videoHeight:180})');
  f.callbacks[0].fail();
  await f.flush();
  assert.equal(f.stopped(), 0, 'obsolete decode must not end current sharing');
  assert.equal(f.get('anchor').width, 1);
  f.call("session.geometrySince=900; session.samples.push({shown:910, blob:'new'}); speech(2)");
  f.callbacks[1].ok();
  await f.flush();
  assert.equal(f.get('anchor').width, 180);
  assert.match(f.get('match').textContent, /语句 2/);
  assert.equal(f.closed(), 1);
});

test('an obsolete successful decode is closed without drawing its image', async () => {
  const f = await fixture();
  f.call('resetGeometry(session, {videoWidth:180, videoHeight:180})');
  f.callbacks[0].ok();
  await f.flush();
  assert.equal(f.stopped(), 0);
  assert.equal(f.get('anchor').width, 1);
  assert.equal(f.closed(), 1);
});

test('a rejected decode for the current shape still releases and clears sharing', async () => {
  const f = await fixture();
  f.callbacks[0].fail();
  await f.flush();
  assert.equal(f.stopped(), 1);
  assert.equal(f.get('status').textContent, '画面解码失败，已清空');
  assert.equal(f.get('anchor').width, 1);
});

test('a late rejection cannot affect a newer speech event or a replacement capture', async () => {
  const events = await fixture();
  events.call('speech(2)');
  events.callbacks[0].fail();
  await events.flush();
  assert.equal(events.stopped(), 0);
  events.callbacks[1].ok();
  await events.flush();
  assert.match(events.get('match').textContent, /语句 2/);
  const replacement = await fixture();
  replacement.call('session = fakeCapture(); speech(2)');
  replacement.callbacks[0].fail();
  await replacement.flush();
  assert.equal(replacement.stopped(), 0);
  replacement.callbacks[1].ok();
  await replacement.flush();
  assert.match(replacement.get('match').textContent, /语句 2/);
});

test('speech span uses intervening changes and ignores movements after speech', async () => {
  const f = await fixture();
  f.call(`const span = () => formatSpan(spanEvidence(session,
    {observedUs:950000, lastVoicedUs:1600000, receivedUs:2200000}, 950,
    f => f.shown, session.samples[0], {x:.5,y:.5}));
    session.points.push({ts:1650, position:null});`);
  assert.match(f.call('span()'), /采样有缺口/);
  f.call("session.samples.push({shown:1200,blob:'synthetic-image'}, {shown:1500,blob:'synthetic-image'})");
  assert.match(f.call('span()'), /未见变化，目标未确认/);
  f.call("session.samples[1].blob = 'changed'; session.points.push({ts:1100,position:null})");
  assert.match(f.call('span()'), /画面有变化、指针移动或离开/);
});

test('cancel verdict retires a pending bitmap but not this sharing or the next anchor', async () => {
  const f = await fixture();
  f.call(`const terminal = (seq,revision,orderCue) => voiceRender({projection:'idle',dropped:0,
    events:[{seq,revision,source:'voice',kind:'decoded',receivedUs:995000,orderCue}]});
    terminal(2,1,'cancel');`);
  assert.match(f.get('voice-decision').textContent,/已取消/);
  f.callbacks[0].ok();
  await f.flush();
  assert.equal(f.get('anchor').width,1,'old decode cannot repaint a cancelled reference');
  assert.equal(f.closed(),1);
  assert.equal(f.stopped(),0);
  f.call("voiceRender({projection:'idle',dropped:0,events:[{seq:3,revision:2,source:'voice',kind:'speech',observedUs:950000,receivedUs:985000}]});terminal(4,1,'cancel')");
  f.callbacks[1].ok();
  await f.flush();
  assert.equal(f.get('anchor').width,180);
  assert.match(f.get('match').textContent,/语句 2/);
  assert.equal(f.stopped(),0);
});

test('strictly local suggestion waits for paint, then expires on pointer movement', async () => {
  const f = await fixture();
  f.call(`session.samples=[{shown:900,imageRevision:1,blob:'stable'}];
    session.points=[{ts:920,position:{x:.2,y:.3},imageRevision:1}];
    voiceRender({projection:'idle',dropped:0,events:[
      {seq:2,revision:2,source:'voice',kind:'speech',observedUs:950000,lastVoicedUs:980000,receivedUs:985000},
      {seq:3,revision:2,source:'voice',kind:'decoded',observedUs:990000,receivedUs:990000,orderCue:'select'}]});`);
  assert.match(f.get('voice-decision').textContent,/等待参考画面/);
  f.callbacks[1].ok();
  await f.flush();
  assert.match(f.get('voice-decision').textContent,/只读建议.*未执行/);
  f.call(`session.points.push({ts:1000,imageRevision:1,position:null}); refreshVoiceHint(session);`);
  assert.match(f.get('voice-decision').textContent,/重新指示/);
  f.call(`session.points.pop(); refreshVoiceHint(session);`);
  assert.doesNotMatch(f.get('voice-decision').textContent,/只读建议/,'invalid evidence cannot revive');
  assert.equal(f.stopped(),0);
});

test('a cancel from a replaced observation scope cannot clear a fresh render', async () => {
  const f = await fixture();
  f.call(`session = fakeCapture(); speech(2);
    voiceRender({projection:'idle',dropped:0,events:[
    {seq:3,revision:1,source:'voice',kind:'decoded',receivedUs:990000,orderCue:'cancel'}]});`);
  f.callbacks[0].ok();
  f.callbacks[1].ok();
  await f.flush();
  assert.match(f.get('match').textContent,/语句 2/);
  assert.equal(f.get('anchor').width,180);
  assert.equal(f.stopped(),0);
});

test('post-speech movement before the final uses historical A, not current B', async () => {
  const f = await fixture();
  f.call(`const left = {x:.17,y:.32}, right = {x:.79,y:.61};
    session.samples=[{shown:900,imageRevision:1,blob:'fictional-settings'}];
    session.points=[{ts:920,position:left,imageRevision:1}];
    voiceRender({projection:'idle',dropped:0,events:[
      {seq:2,revision:2,source:'voice',kind:'speech',observedUs:950000,lastVoicedUs:970000,receivedUs:975000}]});
    session.points.push({ts:990,position:right,imageRevision:1});`);
  f.callbacks[1].ok();
  await f.flush();
  assert.match(f.get('voice-decision').textContent,/等待整句/);
  f.call(`voiceRender({projection:'idle',dropped:0,events:[
    {seq:3,revision:2,source:'voice',kind:'decoded',receivedUs:997000,orderCue:'select'}]});`);
  assert.match(f.get('voice-decision').textContent,/历史标记.*未执行/);
  assert.equal(f.call('session.voiceHint.pointer.position === left'),true);
  assert.equal(f.call('session.voiceHint.pointer.position === right'),false);
});

test('missing or millisecond host timestamps and a point outside the voiced span do not bind a reference', async () => {
  const f = await fixture();
  f.call(`session.samples=[{shown:900,imageRevision:2,blob:'fictional-diagram'}];
    session.points=[{ts:990,position:{x:.62,y:.21},imageRevision:2}];
    voiceRender({projection:'idle',dropped:0,events:[
      {seq:2,revision:2,source:'voice',kind:'speech',observedUs:950000,lastVoicedUs:970000,receivedUs:975000},
      {seq:3,revision:2,source:'voice',kind:'decoded',receivedUs:997000,orderCue:'select'}]});`);
  f.callbacks[1].ok();
  await f.flush();
  assert.match(f.get('voice-decision').textContent,/重新指示/);
  assert.equal(f.call('session.voiceHint.frame'),null);
  f.call(`voiceRender({projection:'idle',dropped:0,events:[
    {seq:4,revision:3,source:'voice',kind:'speech',observedUs:950,lastVoicedUs:970,receivedUs:975},
    {seq:5,revision:3,source:'voice',kind:'decoded',receivedUs:998000,orderCue:'select'}]});`);
  assert.match(f.get('voice-decision').textContent,/重新指示/);
  assert.equal(f.callbacks.length,2);
});

test('a newer partial, sequence gaps, and a mute/reopen without new events revoke pending paint', async () => {
  const f = await fixture();
  f.call(`voiceRender({projection:'idle',dropped:0,events:[
    {seq:2,revision:3,source:'voice',kind:'preview',receivedUs:990000},
    {seq:3,revision:2,source:'voice',kind:'speech',observedUs:950000,lastVoicedUs:970000,receivedUs:991000}]});`);
  f.callbacks[0].ok();
  await f.flush();
  assert.equal(f.get('anchor').width,1);
  assert.equal(f.callbacks.length,1);
  f.call(`speech(4);
    observeVoiceCapture({voiceCapture:null});
    observeVoiceCapture({voiceCapture:{revision:2,afterSeq:4,openedUs:993000}});`);
  f.callbacks[1].ok();
  await f.flush();
  assert.equal(f.get('anchor').width,1);
  f.call(`render({projection:'idle', dropped:0, voiceCapture:{revision:2,afterSeq:4,openedUs:993000},
    events:[{seq:5,revision:4,source:'voice',kind:'decoded',receivedUs:996000,orderCue:'select'},
      {seq:7,revision:5,source:'voice',kind:'speech',observedUs:995000,receivedUs:998000}]});`);
  assert.equal(f.callbacks.length,2);
  assert.doesNotMatch(f.get('voice-decision').textContent,/只读建议/);
});

test('revisiting A after a mid-utterance visit to B is not stable evidence', async () => {
  const f = await fixture();
  f.call(`const a = {x:.11,y:.68}, b = {x:.87,y:.23};
    session.samples=[{shown:900,imageRevision:3,blob:'fictional-transit-map'}];
    session.points=[{ts:915,position:a,imageRevision:3},
      {ts:965,position:b,imageRevision:3},{ts:975,position:a,imageRevision:3}];
    voiceRender({projection:'idle',dropped:0,events:[
      {seq:2,revision:2,source:'voice',kind:'speech',observedUs:950000,lastVoicedUs:985000,receivedUs:990000},
      {seq:3,revision:2,source:'voice',kind:'decoded',receivedUs:995000,orderCue:'select'}]});`);
  f.callbacks[1].ok();
  await f.flush();
  assert.match(f.get('voice-decision').textContent,/重新指示/);
  assert.match(f.get('span').textContent,/指针移动或离开/);
  assert.equal(f.call('session.voiceHint.pointer'),null);
});
