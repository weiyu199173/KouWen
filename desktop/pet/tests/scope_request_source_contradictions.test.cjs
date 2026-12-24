'use strict';
// Pure renderer source contradiction checks. Synthetic states only.
const test=require('node:test'),assert=require('node:assert/strict');
const api=require('../web/task-briefing.js');
const taskId='a'.repeat(32),revision=2,turn=2;
const exact={taskId,revision,turn};
function direct(){
  return {phase:'done',taskId:null,receiptCurrent:false,replySource:'dsh_text_reply',
    dshTask:{taskId,revision,paused:false},dshTextOnly:true,dshTextReceiver:'local_fixture',
    dshNaturalScopeRequestFixture:true,
    continuousVoice:{scope:'native_dsh_scope_request_fixture',mode:'chat',evidence:'ordered_pcm',controlAuthorized:false},
    dshTextTurn:{...exact,status:'reply',events:['accepted','handoff','sdk_received','model_step','text_formed','reply'].map((stage,i)=>({sequence:i+1,stage}))}};
}
const proposal=()=>({...direct(),dshScopeRequest:{...exact,need:'operate',status:'requested_not_authorized'}});
function check(change){
  assert.deepEqual(api.scopeRequestFact(direct()),{need:null});
  assert.deepEqual(api.scopeRequestFact(proposal()),{need:'operate'});
  for(const make of [direct,proposal]){
    const s=make();change(s);
    assert.equal(api.scopeRequestFact(s),null);
    const m=api.create();m.ingest(s,{scope:'synthetic',sequence:1},0);
    assert.equal(m.view(0).records.length,0);
  }
}
test('explicit scope-request-only source cannot also represent a Search/natural result',()=>{
  check(s=>s.dshNaturalTurn={...exact,resultKind:'search',summary:'fictional source'});
});
test('explicit scope-request-only source cannot also represent an unrelated Team tree',()=>{
  check(s=>s.dshTeamTurn={...exact,schema:1,source:'dsh_local_fixture',status:'fixture-complete'});
});
test('new source cannot claim even direct text terminal without actual progress event evidence',()=>{
  check(s=>delete s.dshTextTurn.events);
});
