'use strict';
// Test-only. Load the shipped review component and its real element IDs, without booting a
// browser, HTTP server, screen, model or device. No second grant/state implementation.
const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const assert=require('node:assert/strict'),test=require('node:test');
const web=path.resolve(__dirname,'../../desktop/pet/web');
const html=fs.readFileSync(path.join(web,'index.html'),'utf8');
const js=fs.readFileSync(path.join(web,'task-review.js'),'utf8');
const A={taskId:'a'.repeat(32),revision:1}, B={taskId:'b'.repeat(32),revision:1};
function page(){
  const elems=new Map(),events=new Map(),posts=[];
  for(const node of html.matchAll(/<([a-z][\w-]*)\b([^<>]*?\bid="([^"]+)"[^<>]*)>/gi)){
    elems.set(node[3],{hidden:/\bhidden\b/.test(node[2]),disabled:false,textContent:''});
  }
  const get=id=>{let e=elems.get(id);assert(e,'missing original #'+id);return e};
  get('panel').hidden=false;
  const win={addEventListener(k,f){events.set('window:'+k,f)}};
  const doc={getElementById:get,hidden:false,hasFocus:()=>true,addEventListener(k,f){events.set('doc:'+k,f)}};
  let clock=0, seq=0;const timers=new Map(), setTimeout=(f,ms)=>{const id=++seq;timers.set(id,{f,at:clock+ms});return id}, clearTimeout=id=>timers.delete(id);
  vm.runInNewContext(js,{window:win,document:doc,performance:{now:()=>clock},setTimeout,clearTimeout});
  const api=win.XukongTaskReview,post=(kind,args,reply)=>{posts.push({kind,args,reply});return true};
  const draw=(scope,state)=>api.drawDshPreview(scope,state,post);
  return {get,posts,draw,label:()=>get('dsh-preview-detail').textContent,scope:(who,status)=>draw(who,{...who,status}),
    time:t=>{clock=t;for(const [id,timer] of [...timers])if(timer.at<=t){timers.delete(id);timer.f()}},leave:()=>{doc.hidden=true;events.get('doc:visibilitychange')()},
    enter:()=>{doc.hidden=false},press(n){get('dsh-preview-'+n).onpointerdown({isTrusted:true,button:0,isPrimary:true})},
    click(n){get('dsh-preview-'+n).onclick({isTrusted:true})},activate(n){this.press(n);this.click(n)}};
}
function respond(p,i,who=A,goal='虚构甲案',mark='e'){p.posts[i].reply('accepted',{...who,offerId:mark.repeat(32),project:'虚构项目',goal,originalGoal:goal});}
const status='awaiting_permissions';
test('a shared permission wait exposes no private scope controls on another page and initiates nothing',()=>{
  const a=page(),b=page();a.scope(A,'ready');b.scope(A,'ready');a.activate('prepare');
  respond(a,0);a.scope(A,'offered');b.scope(A,'offered');
  assert.match(a.label(),/虚构甲案/);assert(!b.label().includes('虚构甲案'));
  a.activate('start');a.posts[1].reply('accepted');b.scope(A,status);a.scope(A,status);
  for(const p of [a,b]){assert.match(p.label(),/等待.+授权/);assert.match(p.label(),/未读取、上传或操作/);assert(p.get('dsh-preview-start').hidden)}
  assert.equal(b.posts.length,0);
});
test('project/task switch, even at the same numeric revision: a late private confirmation cannot arm the new task',()=>{
  const p=page();p.scope(A,'ready');p.activate('prepare');p.scope(B,'ready');respond(p,0);
  assert.equal(p.posts.length,2);assert.equal(p.posts[1].kind,'dsh_preview_cancel');assert.equal(p.posts[1].args.taskId,A.taskId);
  assert(!p.label().includes('虚构甲案'));assert(p.get('dsh-preview-start').hidden);
  p.activate('prepare');respond(p,2,B,'虚构乙案','f');assert.match(p.label(),/虚构乙案/);
});
test('old page goes away before its private acknowledgement; re-opened view does not adopt or replay it',()=>{
  const p=page();p.scope(A,'ready');p.activate('prepare');p.leave();p.enter();respond(p,0);
  assert.equal(p.posts[1].kind,'dsh_preview_cancel');assert(p.get('dsh-preview-start').hidden);
  assert(!p.label().includes('虚构甲案'));assert.equal(p.posts.filter(x=>x.kind==='dsh_preview_start').length,0);
});
test('missing cancellation acknowledgement immediately hides private target but never displays a confirmed external undo',()=>{
  const p=page();p.scope(A,'ready');p.activate('prepare');respond(p,0);p.scope(A,'offered');p.activate('cancel');
  p.posts[1].reply('unknown');assert(!p.label().includes('虚构甲案'));assert(!p.label().includes('已取消'));
  assert(p.get('dsh-preview-start').hidden);
  p.scope(A,'cancelled');assert.match(p.label(),/不能据此判断外部操作/);
  assert.equal(p.posts.filter(x=>x.kind==='dsh_preview_cancel').length,1);
});
test('the offered-to-ready downgrade clears private text and an armed pointer before a second click',()=>{
  const p=page();p.scope(A,'ready');p.activate('prepare');respond(p,0);p.scope(A,'offered');p.press('start');
  p.time(30001);p.scope(A,'ready');p.click('start');
  assert(p.get('dsh-preview-start').hidden);assert(!p.get('dsh-preview-prepare').hidden);assert(!p.label().includes('虚构甲案'));
  assert.equal(p.posts.filter(x=>x.kind==='dsh_preview_start').length,0);
});
test('previewed, unavailable and mismatched revision cannot become authority or a successful action',()=>{
  const p=page();p.scope(A,'previewed');assert.match(p.label(),/不是操作回执/);p.scope(A,'unavailable');assert.match(p.label(),/未确认结果/);
  p.draw(A,{...A,revision:2,status:'previewed'});assert(p.get('dsh-preview').hidden);assert.equal(p.label(),'');
  assert.equal(p.posts.length,0);
});
