'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const script=fs.readFileSync(require('node:path').join(__dirname,'../web/task-review.js'),'utf8');
for(const mode of ['timer','suspended tab click'])test('private ticket expires with unchanged public offered snapshot / '+mode,()=>{
 let now=1,fire;
 const win={},els=new Map(),el=id=>{if(!els.has(id))els.set(id,{hidden:false});return els.get(id)};
 el('panel').dataset={petView:'detail',detailOwner:'current'};el('appearance-settings').hidden=true;
  const doc={getElementById:el,hasFocus:()=>true,hidden:false};
 vm.runInNewContext(script,{window:win,document:doc,performance:{now:()=>now},
   setTimeout:fn=>(fire=fn,1),clearTimeout:()=>{},Object});
 const id={taskId:'a'.repeat(32),revision:1},posts=[];
 const draw=s=>win.XukongTaskReview.drawDshPreview(id,{...id,status:s},cmd);
 function cmd(kind,_payload,ack){posts.push(kind);if(kind==='dsh_preview_prepare')ack('accepted',{
   ...id,offerId:'0'.repeat(32),project:'A',goal:'test-only',originalGoal:'test-only'});return true}
 function click(k){const b=el('dsh-preview-'+k);b.onpointerdown({isTrusted:true,button:0});b.onclick({isTrusted:true})}
 draw('ready');click('prepare');draw('offered');assert.match(el('dsh-preview-detail').textContent,/test-only/);
 now+=30000;if(mode==='timer')fire();else click('start');  // No new public snapshot arrives.
 assert.equal(el('dsh-preview-start').hidden,true);assert.doesNotMatch(el('dsh-preview-detail').textContent,/test-only/);
 assert.deepEqual(posts,['dsh_preview_prepare']);draw('ready');assert.equal(el('dsh-preview-prepare').hidden,false)
});
