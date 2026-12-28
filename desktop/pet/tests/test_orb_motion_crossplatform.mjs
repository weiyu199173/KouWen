import assert from 'node:assert/strict';
import {test} from 'node:test';
import briefing from '../web/task-briefing.js';
import {orbVisualState} from '../web/three-orb-scene.mjs';
import {createOrbMotionProjection,aggregateActiveMotion} from '../web/orb-motion-contract.mjs';
// Only source-derived artificial snapshots; never a real Host or remote call.
const A='a'.repeat(32),B='b'.repeat(32),L='c'.repeat(24),base={phase:'idle',taskId:null,receiptCurrent:false};
const stageOrder=['accepted','handoff','sdk_received','model_step','text_formed','reply'];
const observation=(stage='accepted',revision=1,turn=1,taskId=A)=>{
  const status=stage==='reply'?'reply':stage==='failed'?'failed':'waiting';
  const seq=stage==='failed'?['accepted','handoff','sdk_received','model_step','failed']:stageOrder.slice(0,stageOrder.indexOf(stage)+1);
  return {...base,dshTextOnly:true,dshTextReceiver:'deepseek',dshTask:{taskId,revision,paused:false},phase:status==='waiting'?'thinking':status==='reply'?'done':'error',replySource:status==='reply'?'dsh_text_reply':status==='failed'?'dsh_text_failed':null,dshTextTurn:{taskId,revision,turn,status,events:seq.map((stage,i)=>({sequence:i+1,stage}))},detail:'DSH 文字建议 · 虚构测试答复'};
};
const microphone={available:true,active:true,captureRevision:1,stage:'instruction'};
const voiceLive={scope:'native_dsh',mode:'chat',kwsReady:false,directOrdinaryAudio:true,evidence:'ordered_pcm',controlAuthorized:false,requested:true,sourceOpened:true,listening:true,awake:true,remainingSeconds:55,localDiagnostic:{gatePending:false,retireReason:null,directFinalPublished:false},naturalAcceptedTurns:0,naturalReplies:0};
const ready={...base,voice:microphone,continuousVoice:voiceLive};
const voiceObservation=(stage,r=1,t=1)=>{
  const s=observation(stage,r,t),f=s.dshTextTurn,done=f.status==='reply';
  return {...s,officialWorkbench:{available:true},continuousVoice:{...voiceLive,ordinaryTaskCaptureRelease:'known',naturalAcceptedTurns:1,naturalReplies:+done,listening:false,awake:false,localDiagnostic:{...voiceLive.localDiagnostic,directFinalPublished:true}},voice:{...microphone,active:false,stage:'off'},dshNaturalTurn:{taskId:A,revision:r,turn:t,resultKind:done?'text':f.status,summary:'虚构'}};
};
const native=(phase='acting')=>({...base,phase,taskId:L,taskReview:{schema:1,local:phase,operation:'calculator',receipt:'none'}});
const receipt=(status='verified',phase='done')=>({...base,phase,receiptCurrent:true,receipt:{taskId:L,status,taskKind:'calculator',evidence:'native-calculator-display',stopConfirmed:status==='stopped'},taskReview:{schema:1,local:phase,operation:'calculator',receipt:status}});
const motion=()=>createOrbMotionProjection(briefing).update;
test('baseline raw phase cannot prove completion or sleep',()=>{
  assert.equal(orbVisualState('done',''), 'settled');assert.equal(orbVisualState('idle',''), 'standby');
  const o=motion();assert.equal(o({ ...base,phase:'done'}).mode,'uncertain');assert.equal(o({...base,replyRefreshPending:true}).mode,'uncertain');
});
test('empty current, disconnected, replay; no raw phase acts',()=>{
  const o=motion();assert.equal(o(base).mode,'standby');assert.equal(o(base,{connected:false}).mode,'uncertain');
  assert.equal(o({...base,officialReplyVisualReplay:true}).mode,'uncertain');assert.equal(o({...base,phase:'acting'}).mode,'uncertain');
});
test('valid attention, mute, incomplete raw listening and real seal',()=>{
  const o=motion();assert.equal(o(ready,{attention:'listening'}).mode,'listening');
  assert.equal(o(ready,{attention:'listening',micMuted:true}).mode,'uncertain');
  assert.equal(o({...base,phase:'listening'}).mode,'uncertain');
  assert.equal(o({...ready,continuousVoice:{...voiceLive,localDiagnostic:{...voiceLive.localDiagnostic,directFinalPublished:true}}},{attention:'listening'}).mode,'waiting');
});
test('official acknowledged steps are not computer action',()=>{
  const o=motion();assert.equal(o(observation()).mode,'waiting');
  for(const stage of ['handoff','sdk_received']) assert.equal(o(observation(stage)).mode,'waiting');
  assert.equal(o(observation('model_step')).mode,'thinking');assert.equal(o(observation('text_formed')).mode,'waiting');
});
test('new exact terminal once, replay or stale rev cannot re-animate',()=>{
  const o=motion();o(base);o(observation('model_step'));
  const first=o(observation('reply'));assert.equal(first.mode,'complete');assert.equal(first.completion,1);
  assert.deepEqual(o(observation('reply')),first);
  assert.equal(o(observation('accepted',2,2)).mode,'waiting');assert.equal(o(observation('reply')).mode,'uncertain');
  const last=o(observation('reply',2,2));assert.equal(last.completion,2);
  assert.equal(o(observation('accepted',1,1,B)).mode,'uncertain');
  assert.equal(motion()(observation('reply')).completion,0);
});
test('ordinary official voice release does not mean task completion',()=>{
  const o=motion();assert.equal(o(voiceObservation('model_step')).mode,'thinking');
  const s=voiceObservation('reply');assert.equal(o({...s,continuousVoice:{...s.continuousVoice,ordinaryTaskCaptureRelease:'unknown'}}).mode,'uncertain');
  assert.equal(o(s).mode,'complete');
});
test('temporary mic suppression while task live is not stop or sleep',()=>{
  const o=motion();assert.equal(o(voiceObservation('model_step'),{micMuted:true}).mode,'thinking');
  assert.equal(o({...voiceObservation('handoff',2,2),dshTask:{taskId:A,revision:2,paused:true},continuousVoice:{...voiceLive,status:'pause_unconfirmed'}}).mode,'uncertain');
});
test('actual normalized native action and supported independent readback only',()=>{
  const o=motion();assert.equal(o(native()).mode,'acting');const r=receipt();assert.equal(o({...r,receipt:{...r.receipt,evidence:'untrusted'}}).mode,'uncertain');
  const done=o(r);assert.equal(done.mode,'complete');assert.equal(done.completion,1);
  assert.equal(o({...r,receipt:{...r.receipt,taskId:'d'.repeat(24)}}).mode,'uncertain');
});
test('known stopped vs unknown effect or native failure',()=>{
  const o=motion();o(native());const s=receipt('stopped','paused');assert.equal(o({...s,receipt:{...s.receipt,stopConfirmed:false}}).mode,'uncertain');
  assert.equal(o(s).mode,'stopped');assert.equal(o(receipt('unknown','error')).mode,'uncertain');assert.equal(o(receipt('unavailable','error')).mode,'failed');
});
test('exact local Stop veto, unknown, successor isolation',()=>{
  const o=motion();o(observation('model_step'));
  const stop={taskId:A,revision:1,status:'requested'};
  assert.equal(o(observation('model_step'),{stop}).mode,'stopping');
  assert.equal(o({...base,phase:'done'},{stop:{...stop,status:'unknown'}}).mode,'uncertain');
  assert.equal(o({...base,phase:'done'},{stop:{...stop,status:'local_revoked'}}).mode,'stopped');
  assert.equal(o(observation('accepted',1,2,B),{stop:{...stop,status:'local_revoked'}}).mode,'waiting');
});
test('exact text failure and fixture/legacy/replay refuse success',()=>{
  const o=motion();o(observation('model_step'));assert.equal(o(observation('failed')).mode,'failed');
  const s=observation('reply',2,2);assert.equal(o({...s,dshTextReceiver:'local_fixture'}).mode,'uncertain');
  const noEvents={...s,dshTextTurn:{...s.dshTextTurn}};delete noEvents.dshTextTurn.events;assert.equal(o(noEvents).mode,'uncertain');
  assert.equal(o({...s,officialReplyVisualReplay:true}).mode,'uncertain');
});
test('future ownership registry aggregate never sleeps while one root active or unknown',()=>{
  assert.equal(aggregateActiveMotion(['complete','waiting']), 'waiting');
  assert.equal(aggregateActiveMotion(['complete','acting']), 'acting');
  assert.equal(aggregateActiveMotion(['complete','uncertain']), 'uncertain');
  assert.equal(aggregateActiveMotion(['stopped','failed']), null);
  assert.equal(aggregateActiveMotion(['unknown']), 'uncertain');
});
test('exact terminal task navigation display fact; no route or identifier expansion',()=>{
 const s=observation('reply');
 const current={taskId:A,revision:1,turn:1,title:'虚构当前任务',available:true};
 const older={taskId:B,revision:1,turn:1,title:'虚构旧任务',available:true};
 const ui={...s,officialOrdinaryInput:{available:true,connected:true,voiceAvailable:true},officialTaskNavigation:current};
 assert.deepEqual(briefing.officialTaskNavigationFact(ui),current);
 assert.equal(briefing.officialTaskNavigationFact({...ui,officialTaskNavigation:{...current,turn:2}}),null);
 assert.equal(briefing.officialTaskNavigationFact({...ui,officialTaskNavigation:{...current,sessionId:'untrusted'}}),null);
 assert.equal(briefing.officialTaskNavigationFact({...ui,replyRefreshPending:true}),null);
 assert.deepEqual(briefing.officialTaskNavigationList({...ui,officialTaskNavigationList:[current,older,{...older,title:'https://example.invalid'}]}),[current,older]);
});
