const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
require('../web/point-pair-review.js');
const api=globalThis.XukongPointPairReview,proof=c=>c.repeat(32),hash=c=>crypto.createHash('sha256').update(c==='a'?'xyz':'abc').digest('hex');
const id={taskId:'fictional-task',revision:1};
// Synthetic tiny URI for projection checks. Fake DOM image readiness is explicit;
// real WebKit/native pixel/gesture evidence remains an integration test.
function fixture(){
  const rows=['speaking','current'].map((role,i)=>({role,ordinal:i+1,width:8,height:8,sha256:hash(i?'b':'a'),image:'data:image/png;base64,'+(i?'YWJj':'eHl6')}));
  return { ...id, scopeId:proof('c'),mode:'point',phase:'point_review',remainingMs:5000,
    recipient:null,routePaths:[],pointReview:{...id,status:'offered',reviewId:proof('d'),images:rows} };
}
function node(){return {hidden:false,disabled:false,textContent:'',attrs:{},complete:false,naturalWidth:0,naturalHeight:0,
  setAttribute(k,v){this.attrs[k]=v;},getAttribute(k){return this.attrs[k]??null;},removeAttribute(k){delete this.attrs[k];}};}
function surface(){
  const nodes={root:node(),notice:node(),confirm:node(),decline:node(),images:[{img:node(),label:node()},{img:node(),label:node()}]};
  const context={scope:fixture(),bound:id,epoch:3,owner:{private:true},active:true,visible:true,owned:true,busy:false};
  const sent=[],controller=api.attach(nodes,()=>context,(payload,owner,epoch)=>sent.push({payload,owner,epoch}));
  async function load(){
    for(const n of nodes.images){n.img.complete=true;n.img.naturalWidth=8;n.img.naturalHeight=8;n.img.onload();}
    for(let i=0;i<30&&nodes.confirm.disabled;i++)await new Promise(r=>setTimeout(r,2));
  }
  function pointer(button){button.onpointerdown({isTrusted:true,button:0,isPrimary:true,pointerId:8});}
  function click(button){button.onclick({isTrusted:true,detail:1,pointerId:8});}
  return {nodes,context,sent,controller,load,pointer,click};
}
test('only exact private local source and two role/ordinal/geometry/digests project',()=>{
  const s=fixture();assert.equal(api.project(s,id).images[0].role,'speaking');
  const corrupt=[
    x=>x.recipient='remote',x=>x.routePaths=['/v1/messages'],x=>x.mode='send',x=>x.phase='point_shown',
    x=>x.remainingMs=0,x=>x.pointReview.revision=2,x=>x.pointReview.reviewId='wrong',
    x=>x.pointReview.images.reverse(),x=>x.pointReview.images[0].ordinal=true,
    x=>x.pointReview.images[1].ordinal=1,x=>x.pointReview.images[0].width=241,
    x=>x.pointReview.images[0].sha256='not-hash',x=>x.pointReview.images[0].image='https://example.invalid/image',
    x=>x.pointReview.images[0].image='data:image/png;base64,abc'
  ];
  for(const change of corrupt){const q=fixture();change(q);assert.equal(api.project(q,id),null);}
  assert.equal(api.project(s,{...id,revision:2}),null);
});
test('actual two image elements must load and match before trusted one-shot confirm',async()=>{
  const a=surface();a.controller.render();
  assert.equal(a.nodes.root.hidden,false);assert.equal(a.nodes.confirm.disabled,true);
  assert.match(a.nodes.notice.textContent,/没有发送/);
  a.pointer(a.nodes.confirm);a.click(a.nodes.confirm);assert.equal(a.sent.length,0);
  await a.load();assert.equal(a.nodes.confirm.disabled,false);
  a.pointer(a.nodes.confirm);a.click(a.nodes.confirm);
  assert.equal(a.sent.length,1);
  assert.deepEqual(a.sent[0].payload.selection,[{role:'speaking',ordinal:1,sha256:hash('a')},{role:'current',ordinal:2,sha256:hash('b')}]);
  assert.equal(a.sent[0].owner,a.context.owner);assert.equal(a.sent[0].epoch,3);
  assert.equal(a.nodes.root.hidden,true);assert.equal(a.nodes.images[0].img.getAttribute('src'),null);
  // Receipt is pending; even a stale poll showing the same offered row cannot re-arm.
  a.controller.render();a.pointer(a.nodes.confirm);a.click(a.nodes.confirm);assert.equal(a.sent.length,1);
});
test('explicit refusal works even before all images load, no images or auth in command',()=>{
  const a=surface();a.controller.render();assert.equal(a.nodes.decline.disabled,false);
  a.pointer(a.nodes.decline);a.click(a.nodes.decline);
  assert.equal(a.sent.length,1);assert.equal(a.sent[0].payload.choice,'reject');
  assert.deepEqual(a.sent[0].payload.selection,[]);
  assert.equal(Object.hasOwn(a.sent[0].payload,'offerId'),false);
});
test('changed images during press invalidate even if reviewId and claimed digest reused',async()=>{
  const a=surface();a.controller.render();await a.load();a.pointer(a.nodes.confirm);
  a.context.scope.pointReview.images[0].image='data:image/png;base64,ZGVm';
  a.controller.render();a.click(a.nodes.confirm);
  assert.equal(a.sent.length,0);assert.equal(a.nodes.root.hidden,true);
});
test('wrong page, epoch, hidden, and lost role each prohibit release and clear copies',async()=>{
  for(const change of [c=>c.owner={},c=>c.epoch++,c=>c.visible=false,c=>c.owned=false,c=>c.active=false]){
    const a=surface();a.controller.render();await a.load();a.pointer(a.nodes.confirm);
    change(a.context);a.click(a.nodes.confirm);assert.equal(a.sent.length,0);
    a.controller.clear();assert.equal(a.nodes.images[0].img.getAttribute('src'),null);
    a.context.visible=a.context.owned=a.context.active=true;a.controller.render();
    assert.equal(a.nodes.root.hidden,true);
  }
});
test('actual displayed image tampering is not an approved choice',async()=>{
  const a=surface();a.controller.render();await a.load();a.pointer(a.nodes.confirm);
  a.nodes.images[0].img.setAttribute('src','data:image/png;base64,ZGVm');
  a.click(a.nodes.confirm);assert.equal(a.sent.length,0);
});
test('keyboard direct click, repeated key, untrusted gesture or wrong pointer id not a choice',async()=>{
  const a=surface();a.controller.render();await a.load();const b=a.nodes.confirm;
  b.onclick({isTrusted:true,detail:0});assert.equal(a.sent.length,0);
  b.onkeydown({isTrusted:true,key:'Enter',repeat:true});b.onclick({isTrusted:true,detail:0});
  b.onpointerdown({isTrusted:false,button:0,pointerId:8});a.click(b);
  a.pointer(b);b.onclick({isTrusted:true,detail:1,pointerId:7});
  assert.equal(a.sent.length,0);
  b.onkeydown({isTrusted:true,key:'Enter',repeat:false});b.onclick({isTrusted:true,detail:0});
  assert.equal(a.sent.length,1);assert.equal(a.sent[0].payload.choice,'confirm_both');
});

test('initial rendered bytes must match each digest; refusal remains possible',async()=>{
  const a=surface();a.context.scope.pointReview.images[0].sha256=hash('b');
  a.controller.render();await a.load();
  assert.equal(a.nodes.confirm.disabled,true);
  a.pointer(a.nodes.decline);a.click(a.nodes.decline);
  assert.equal(a.sent.length,1);assert.equal(a.sent[0].payload.choice,'reject');
});

test('owner or epoch replacement cannot retain private card on next render',async()=>{
  for(const change of [c=>c.owner={},c=>c.epoch++]){
    const a=surface();a.controller.render();await a.load();change(a.context);
    a.controller.render();assert.equal(a.nodes.root.hidden,true);
    assert.equal(a.nodes.images[0].img.getAttribute('src'),null);
  }
});
