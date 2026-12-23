'use strict';
// Test-only environment: run the shipped companion+bridge JS from real local HTTP.
// No browser binary, simulated DOM/control activation; deny any nonloopback URL.
const vm=require('node:vm'),FS=require('node:fs'),assert=require('node:assert/strict');
const {webcrypto}=require('node:crypto'), file=process.argv[2],opts=JSON.parse(FS.readFileSync(file));
const base=new URL(opts.origin);assert.equal(base.hostname,'127.0.0.1');
const sleep=ms=>new Promise(r=>setTimeout(r,ms)),until=async fn=>{for(let n=0;n<(opts.mode?.startsWith('scope-owned-')?320:120);n++){if(await fn())return;await sleep(30)}throw Error('timed out')};
async function page(){
 const posts=[],states=[],faults=[],events=[],storage=new Map();let doc,closed=false,releaseStart=null;const pageListeners=new Map(),elements=new Map(),timers=new Set(),win={};
 const make=(id,attrs={})=>({id,attrs,dataset:{},value:'',textContent:'',disabled:false,hidden:false,valueAsNumber:0,type:attrs.type||'',
 style:{v:{},getPropertyValue(k){return this.v[k]||''},setProperty(k,v){this.v[k]=v}},
 listeners:{},addEventListener(k,v){(this.listeners[k]??=[]).push(v)},getAttribute(k){return this.attrs[k]},setAttribute(k,v){this.attrs[k]=String(v);if(k==='src'&&String(v).startsWith('data:image/png;base64,')){
  const raw=Buffer.from(String(v).slice(22),'base64');this.complete=true;
  this.naturalWidth=raw.readUInt32BE(16);this.naturalHeight=raw.readUInt32BE(20);
 }},hasAttribute(k){return Object.hasOwn(this.attrs,k)},removeAttribute(k){delete this.attrs[k]},contains(x){return x===this},querySelectorAll(){return[]},querySelector(){return make('span')},focus(){doc.activeElement=this},scrollIntoView(){},append(){},appendChild(){},replaceChildren(){},classList:{toggle(){},add(){},remove(){}}});
 let html=await (await fetch(base)).text();
 for(const m of html.matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g)){const attrs=Object.fromEntries([...m[2].matchAll(/([\w-]+)="([^"]*)"/g)].map(x=>[x[1],x[2]]));let e=make(m[3],attrs);e.hidden=/\s+hidden(?:\s|$)/.test(m[2]);e.value=attrs.value||'';elements.set(m[3],e)}
 doc={getElementById:k=>elements.get(k)||null,createElement:t=>make(t),body:make('body'),addEventListener(){},hidden:false,hasFocus:()=>true};
 class Ev{constructor(type,init={}){Object.assign(this,{type,defaultPrevented:false},init)}preventDefault(){this.defaultPrevented=true}stopPropagation(){}}
 Object.assign(win,{crypto:webcrypto,atob:s=>Buffer.from(s,'base64').toString('binary'),addEventListener(k,v){if(!pageListeners.has(k))pageListeners.set(k,[]);pageListeners.get(k).push(v)},dispatchEvent(ev){events.push(ev.type);for(let f of pageListeners.get(ev.type)||[])f(ev);return !ev.defaultPrevented},removeEventListener(){}});
 const get=(id)=>{let e=doc.getElementById(id);assert.ok(e,id+' must exist in rendered source');return e};
 const wrapFetch=async(path,init={})=>{const url=new URL(path,base);assert.equal(url.origin,base.origin);let headers=new Headers(init.headers);if(init.method==='POST')headers.set('Origin',base.origin);const b=init.body?JSON.parse(init.body):null;let rec=b?{body:b,status:null}:null;if(rec)posts.push(rec);
 const r=await fetch(url,{...init,headers});if(rec){rec.status=r.status;
  if(opts.mode==='pending-cancel'&&rec.body.kind==='dsh_preview_start')await new Promise(resolve=>releaseStart=resolve)}
 if(url.pathname==='/api/state'&&r.ok)states.push(await r.clone().json());return r};
 const u=new URL(base);u.hash=opts.key;
 const ctx=vm.createContext({window:win,document:doc,fetch:wrapFetch,location:u,URL,URLSearchParams,history:{replaceState(){}},sessionStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)},CSS:{supports:()=>true},matchMedia:()=>({matches:false,addEventListener(){}}),AbortController,AbortSignal,TextEncoder,TextDecoder,performance,crypto:webcrypto,Uint8Array,Date,CustomEvent:Ev,Event:Ev,MutationObserver:class{observe(){}},innerWidth:600,innerHeight:500,console,setTimeout:(fn,ms)=>{let t=setTimeout(()=>{timers.delete(t);if(!closed)fn()},ms);timers.add(t);return t},clearTimeout,requestAnimationFrame:f=>setTimeout(f,0),cancelAnimationFrame:clearTimeout});
 for(const name of ['point-pair-review.js','task-review.js','pet.js','bridge.js']) vm.runInContext(await (await fetch(new URL(name,base))).text(),ctx,{filename:name});
 win.XukongPet.open();
 return {win,get,release(){releaseStart?.()},posts,states,elements,events,end(){closed=true;for(const t of timers)clearTimeout(t)},act(id,k='click',extra={}){const el=get(id);el.focus();const e=new Ev(k,{isTrusted:true,button:0,isPrimary:true,repeat:false,target:el,currentTarget:el,...extra});for(const f of el.listeners[k]||[])f.call(el,e);el['on'+k]?.call(el,e)}};
}
(async()=>{
 const a=await page(),b=await page();
 const click=(p,id)=>{p.act(id,'pointerdown',{button:0,isPrimary:true});p.act(id,'click',{button:0,detail:1})};
 const stage=(p)=>p.states.at(-1)?.dshPreview?.status;
 try{
  await until(()=>a.states.length&&b.states.length);
  a.get('message').value='DSH 用户合成的清单';a.act('message','input');a.act('composer','submit');
  await until(()=>stage(a)==='ready'&&stage(b)==='ready');
  assert(!a.get('dsh-preview-prepare').hidden);
  click(a,'dsh-preview-prepare');
  await until(()=>!a.get('dsh-preview-start').hidden&&stage(b)==='offered');
  assert.match(a.get('dsh-preview-detail').textContent,/用户合成的清单/);
  assert(b.get('dsh-preview-start').hidden);
  assert(!b.get('dsh-preview-detail').textContent.includes('用户合成的清单'));
  if(opts.mode==='expiry'){
   FS.writeFileSync(opts.expire,'synthetic timeout');await until(()=>stage(a)==='ready');
   assert(a.get('dsh-preview-start').hidden);assert(!a.get('dsh-preview-prepare').hidden);
   assert(!a.get('dsh-preview-detail').textContent.includes('用户合成的清单'));
   click(a,'dsh-preview-prepare');await until(()=>!a.get('dsh-preview-start').hidden);
  }
  click(a,'dsh-preview-start');
  await until(()=>stage(a)===opts.expected&&stage(b)===opts.expected);
  assert.equal(a.posts.filter(x=>x.body.kind==='dsh_preview_start').length,1);
  assert.equal(b.posts.length,0);
  assert(a.get('dsh-preview-start').hidden);
  if(opts.mode==='normal' && opts.expected==='awaiting_permissions'){
   assert(a.get('dsh-scope').hidden);
   const original=a.posts.find(x=>x.body.kind==='dsh_preview_start').body;
   for(const mode of ['local','send','input']){
    const refused=await fetch(new URL('/api/command',base),{
     method:'POST',headers:{Origin:base.origin,'Content-Type':'application/json','X-Xukong-Key':opts.key},
     body:JSON.stringify({...original,kind:'dsh_scope_prepare',mode})
    });
    assert.equal(refused.status,409);
   }
  }
  if(opts.mode?.startsWith('scope-')){
   const revokeAtStep=opts.mode==='scope-input-revoke';
   const ownedFlow=opts.mode?.startsWith('scope-owned-');
   const pair=opts.mode==='scope-point-pair'||ownedFlow;
   const mode=revokeAtStep?'input':pair?'point':opts.mode.slice(6);assert(b.get('dsh-scope').hidden);
   await until(()=>!a.get('dsh-scope').hidden);
   assert(a.get('dsh-scope-grant').hidden);assert(a.get('dsh-scope-accept').hidden);
   click(a,pair?'dsh-scope-point-pair-optin':'dsh-scope-'+mode);
   await until(()=>!a.get('dsh-scope-grant').hidden);
   assert.match(a.get('dsh-scope-detail').textContent,mode==='point'?/只核对指定测试窗口/:/整个已绑定显示器/);
   assert.match(a.get('dsh-scope-detail').textContent,/用户合成的清单/);
   if(mode!=='local'&&mode!=='point')assert.match(a.get('dsh-scope-detail').textContent,/127.0.0.1.*v1\/files.*v1\/messages/);
   click(a,'dsh-scope-grant');
   if(mode==='input'){
     await until(()=>!a.get('dsh-scope-accept').hidden);
     if(revokeAtStep){
       click(a,'dsh-preview-cancel');
       await until(()=>stage(a)==='cancelled');
       assert(!a.get('detail').textContent.includes('看屏简报：'));
       await sleep(2100); // keep original polling pages and receiver alive
       assert.equal(a.posts.filter(q=>q.body.kind==='dsh_preview_cancel'&&q.status===200).length,1);
       assert.equal(a.posts.filter(q=>q.body.kind==='dsh_scope_step').length,0);
       assert.equal(b.posts.length,0);
       console.log('two pages: received cancellation before step');return;
     }
     click(a,'dsh-scope-accept');
   }
   if(pair){
     await until(()=>!a.get('dsh-point-pair').hidden&&!a.get('dsh-point-pair-confirm').disabled);
     assert(a.get('dsh-point-pair-speaking').getAttribute('src').startsWith('data:image/png'));
     assert(a.get('dsh-point-pair-current').getAttribute('src').startsWith('data:image/png'));
     assert(b.get('dsh-point-pair').hidden);
     assert(!JSON.stringify(b.states).includes('data:image/png'));
     click(a,'dsh-point-pair-confirm');
     await until(()=>/两幅图已本机确认/.test(a.get('dsh-scope-detail').textContent));
     assert(a.get('dsh-point-pair').hidden);
     const choice=a.posts.find(q=>q.body.kind==='dsh_scope_pair_decide');
     assert.equal(choice.status,200);assert.equal(choice.body.selection.length,2);
     assert.deepEqual(choice.body.selection.map(r=>r.role),['speaking','current']);
     assert(!JSON.stringify(choice.body).includes('data:image/png'));
     if(ownedFlow){
       assert(!a.get('dsh-scope-input').hidden);
       click(a,'dsh-scope-input');await until(()=>!a.get('dsh-scope-grant').hidden);
       const requested=a.posts.find(q=>q.body.kind==='dsh_scope_prepare'&&q.body.mode==='input');
       assert.equal(requested.status,200);assert.equal(requested.body.referenceScopeId,choice.body.scopeId);
       assert.match(a.get('dsh-scope-detail').textContent,/专属虚构自有测试窗口/);
       assert.match(a.get('dsh-scope-detail').textContent,/先前本机指认两图不外发/);
       click(a,'dsh-scope-grant');await until(()=>!a.get('dsh-scope-accept').hidden);
       assert.match(a.get('dsh-scope-detail').textContent,/单步提议/);
       if(opts.mode==='scope-owned-stop'){
         click(a,'dsh-preview-cancel');await until(()=>stage(a)==='cancelled');
         await sleep(1700);assert.equal(a.posts.filter(q=>q.body.kind==='dsh_scope_step').length,0);
         assert.equal(b.posts.length,0);
         console.log('two pages: confirmed original pair, independent input scope cancelled before actual step');
         return;
       }
       click(a,'dsh-scope-accept');
       await until(()=>!a.get('dsh-scope-accept').hidden&&/另行核实本轮目标/.test(a.get('dsh-scope-accept').textContent));
       click(a,'dsh-scope-accept');
       await until(()=>a.states.at(-1)?.dshPreview?.visualTerminal==='user_verified'&&/用户已另行核实/.test(a.get('detail').textContent));
       assert.equal(a.posts.filter(q=>q.body.kind==='dsh_scope_step'&&q.status===200).length,2);
       const final=a.states.at(-1).dshPreview;
       const initial=a.posts.find(q=>q.body.kind==='dsh_preview_start').body;
       assert.equal(final.taskId,initial.taskId);assert.equal(final.revision,initial.revision);
       assert(!JSON.stringify(b.states).includes('data:image/png'));assert.equal(b.posts.length,0);
       console.log('two pages: exact same visual task, actual pair confirmation, separate input and readback confirmation');
       return;
     }
   }else await until(()=>(mode==='point'?/左图：说话时/:/已取得一张本机整屏|本轮已结束/).test(a.get('dsh-scope-detail').textContent));
   if(mode==='point'){assert(!a.get('dsh-scope-image').hidden);assert.match(a.get('dsh-scope-image').src,/^data:image\/png/);assert(a.get('dsh-scope-accept').hidden)}
   assert.match(a.get('detail').textContent,/看屏简报：/);
   assert(!b.get('detail').textContent.includes('看屏简报：'));
   assert.equal(b.posts.length,0);assert(!JSON.stringify(b.states).includes('data:image/png'));
   assert.equal(a.posts.filter(x=>x.body.kind==='dsh_scope_grant').length,1);
  }
  if(opts.mode.startsWith('permission-')){
   assert.match(a.get('dsh-preview-detail').textContent,/30 秒.*接收方.*键鼠输入均未授权/);
   const expired=opts.mode==='permission-expiry';
   if(expired)FS.writeFileSync(opts.expire,'timeout');
   else click(a,'dsh-preview-cancel');
   const terminal=expired?'expired':'cancelled';
   await until(()=>stage(a)===terminal&&stage(b)===terminal);
   assert(a.get('dsh-preview-cancel').hidden);
   assert(!a.get('dsh-preview-prepare').hidden);
   assert(b.get('dsh-preview-start').hidden);
   const old=a.posts.find(x=>x.body.kind==='dsh_preview_start').body;
   click(a,'dsh-preview-prepare');
   await until(()=>!a.get('dsh-preview-start').hidden);
   assert.equal(a.posts.filter(x=>x.body.kind==='dsh_preview_start').length,1);
   const response=await fetch(new URL('/api/command',base),{
    method:'POST',headers:{Origin:base.origin,'Content-Type':'application/json','X-Xukong-Key':opts.key},
    body:JSON.stringify({...old,kind:'dsh_preview_cancel'})
   });
   assert.equal(response.status,409);
   click(a,'dsh-preview-cancel');
   await until(()=>stage(a)==='ready');
   assert.notEqual(a.posts.at(-1).body.offerId,old.offerId);
   console.log('two pages: permission wait retired, fresh private review only');
   return;
  }
  click(a,'dsh-preview-cancel');
  await until(()=>stage(a)==='cancelled');
  assert(!a.get('detail').textContent.includes('看屏简报：'));
  a.release();await sleep(40);
  assert.equal(stage(a),'cancelled');
  assert.equal(a.posts.filter(q=>q.body.kind==='dsh_preview_cancel').length,1);
  assert.equal(a.posts.filter(q=>q.body.kind==='dsh_preview_start'&&q.status===200).length,1);
  console.log('two pages: original pet/bridge via HTTP, exact task/revision and private offer, one run, scoped cancel');
 }finally{a.end();b.end()}
})().catch(e=>{console.error(e.stack);process.exitCode=1});
