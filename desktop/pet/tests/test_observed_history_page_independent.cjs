'use strict';
// Independent actual delivered JS + HTML, controlled DOM and HTTP replies.
// No real browser, server, input, device, API, or actual user history.
const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const assert=require('node:assert/strict'),test=require('node:test');
const web=process.env.XUKONG_HISTORY_WEB||path.join(__dirname,'../web');
const read=n=>fs.readFileSync(path.join(web,n),'utf8');
const scope='7'.repeat(32),cursor='8'.repeat(32),nextCursor='9'.repeat(32);
const row=n=>({ordinal:n,taskId:n.toString(16).padStart(32,'0'),revision:1,turn:n,kind:'text',receiver:'local_fixture',
  status:'reply',events:['accepted','handoff','reply'],team:null,observedAt:1700000000+n});
const page=(from,to,options={})=>({schema:1,scope,records:Array.from({length:from-to+1},(_,i)=>row(from-i)),
  hasMore:to!==1,...(to!==1?{cursor}:{}),...options});
const latest=()=>page(25,6);
const old=()=>page(5,1);
const state=h=>({phase:'idle',taskId:null,receiptCurrent:false,dshTask:null,dshTaskHistory:h});
const done=()=>new Promise(r=>setImmediate(r));
function fixture(initial=latest()){
  const all=new Map(),wEvents=new Map(),dEvents=new Map(),posts=[],reads=[],storage=new Map();
  let doc, proof=state(initial),focused=true;
  const listeners=(map,k,fn)=>map.set(k,[...(map.get(k)||[]),fn]);
  function node(id,attrs=''){
    const at=Object.fromEntries([...attrs.matchAll(/([\w-]+)="([^"]*)"/g)].map(x=>[x[1],x[2]]));
    return {id,attrs:at,hidden:/\s+hidden(?:\s|>|$)/.test(attrs),disabled:false,dataset:{},checked:false,
      type:at.type||'',value:at.value||'',min:at.min||'',max:at.max||'',textContent:'',children:[],listeners:{},
      style:{items:{},getPropertyValue(k){return this.items[k]||''},setProperty(k,v){this.items[k]=v}},
      get valueAsNumber(){return Number(this.value)},contains(el){return el===this},
      addEventListener(k,fn){this.listeners[k]=fn},querySelectorAll(){return []},
      querySelector(){return {textContent:''}},matches(){return false},
      setAttribute(k,v){at[k]=String(v)},getAttribute:k=>at[k],focus(){doc.activeElement=this},scrollIntoView(){},
      append(...c){this.children.push(...c)},removeChild(c){this.children.splice(this.children.indexOf(c),1)},
      replaceChildren(...c){this.children=c}};
  }
  for(const m of read('index.html').matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g))all.set(m[3],node(m[3],m[2]));
  const $=id=>{assert.ok(all.has(id),id);return all.get(id)};
  doc={getElementById:$,querySelector:s=>s==='#pet-shortcuts'?$('pet-shortcuts'):null,createElement:node,
    body:node('body'),activeElement:null,hidden:false,hasFocus:()=>focused,addEventListener:(k,fn)=>listeners(dEvents,k,fn)};
  const window={addEventListener:(k,fn)=>listeners(wEvents,k,fn),dispatchEvent(e){
    for(const fn of wEvents.get(e.type)||[])fn(e);return !e.defaultPrevented}};
  const ctx=vm.createContext({document:doc,window,CSS:{supports:()=>true},matchMedia:()=>({matches:false,addEventListener(){}}),
    sessionStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},MutationObserver:class{observe(){}},
    Event:class{constructor(type){this.type=type}},CustomEvent:class{constructor(type,o){this.type=type;this.detail=o.detail}
      preventDefault(){this.defaultPrevented=true}},AbortController,AbortSignal,
    location:{hash:'#'+'x'.repeat(43),pathname:'/'},history:{replaceState(){}},performance:{now:()=>100},
    innerWidth:388,innerHeight:540,setTimeout:()=>1,clearTimeout(){},requestAnimationFrame:()=>1,cancelAnimationFrame(){},
    fetch:(url,o)=>{
      if(url==='/api/state'){
        reads.push(url);const current=proof;
        return Promise.resolve({ok:true,json:async()=>current});
      }
      assert.equal(url,'/api/task-history','pagination must not use command/other route');
      assert.equal(o.method,'POST');
      return new Promise(resolve=>posts.push({data:JSON.parse(o.body),respond:(status,body)=>resolve({ok:status===200,status,json:async()=>body})}));
    }});
  vm.runInContext(read('task-briefing.js'),ctx);
  window.XukongTaskBriefing=ctx.XukongTaskBriefing;
  vm.runInContext(read('pet.js'),ctx);vm.runInContext(read('bridge.js'),ctx);
  const api=window.XukongPet;
  return {$,api,doc,window,posts,reads,proof:h=>{proof=state(h)},blur:()=>{focused=false;},
    observe:s=>{api.render(s);api.observeHost(s)},click:(id,trusted=true)=>$(id).onclick({isTrusted:trusted,detail:0}),
    historical:()=>$('observed-task-list').children.filter(n=>n.textContent.endsWith('（本机历史）'))};
}
test('one exact explicit page POST and fresh state proof; local return and fixed bubbles do not invoke commands',async()=>{
  const f=fixture();await done();
  for(let n=1;n<=3;n++){
    const taskId=String(n).repeat(32);
    f.observe({...state(latest()),dshTask:{taskId,revision:1,paused:true},dshPreview:{taskId,revision:1,status:'cancelled'}});
  }
  const fixed=[...f.$('task-briefs').children];
  assert.equal(fixed.length,3);
  f.api.openTasks();
  assert.equal(f.historical().length,20);
  assert.equal(f.$('task-history-more').hidden,false);
  f.click('task-history-more',false);assert.equal(f.posts.length,0);
  f.click('task-history-more');f.click('task-history-more');assert.equal(f.posts.length,1);
  assert.deepEqual(f.posts[0].data,{kind:'dsh_history_page',scope,cursor});
  f.posts[0].respond(200,{ok:true,history:old()});await done();
  assert.equal(f.reads.length,2);
  assert.equal(f.historical().length,5);
  assert.match(f.$('task-list-hint').textContent,/更早一页/);
  assert.equal(f.$('task-history-more').hidden,true);
  assert.equal(f.$('task-history-recent').hidden,false);
  f.historical()[0].onclick({isTrusted:true});
  assert.equal(f.$('task-history-detail').hidden,false);
  assert.match(f.$('task-history-detail').textContent,/文字答复曾返回；非电脑操作回执/);
  assert.match(f.$('task-history-detail').textContent,/不会开启继任任务、恢复执行或发出授权/);
  f.observe(state(latest())); // ordinary latest poll must not overwrite the older page
  assert.equal(f.historical().length,5);
  f.click('task-history-recent');
  assert.equal(f.historical().length,20);
  assert.equal(f.$('task-history-detail').hidden,true);
  assert.equal(f.posts.length,1);
  assert.ok(fixed.every(n=>f.$('task-briefs').children.includes(n)));
});
test('bad scope proof, malformed continuation and late response after leaving do not reveal old page',async()=>{
  for(const kind of ['changed-proof','bad-page','leave-reopen']){
    const f=fixture();await done();f.api.openTasks();f.click('task-history-more');
    let result=old();
    if(kind==='changed-proof')f.proof(page(25,6,{scope:'a'.repeat(32)}));
    if(kind==='bad-page')result={...result,hasMore:true,cursor:'not-a-cursor'};
    if(kind==='leave-reopen'){f.api.close();f.api.openTasks()}
    f.posts[0].respond(200,{ok:true,history:result});await done();
    assert.notEqual(f.historical().length,5,kind);
    assert.equal(f.$('task-history-detail').hidden,true,kind);
    assert.equal(f.posts.length,1,kind);
  }
});
test('focus lost while read pending, hidden and legacy without cursor do not admit old page',async()=>{
  const f=fixture();await done();f.api.openTasks();f.click('task-history-more');
  f.blur();f.posts[0].respond(200,{ok:true,history:old()});await done();
  assert.notEqual(f.historical().length,5);
  const legacy=latest();delete legacy.cursor;
  const h=fixture(legacy);await done();h.api.openTasks();
  assert.equal(h.$('task-history-more').hidden,true);
  h.click('task-history-more');assert.equal(h.posts.length,0);
});
