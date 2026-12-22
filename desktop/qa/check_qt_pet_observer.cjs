'use strict';
// Actual QA route's JSON and product pet+bridge JS. Stand-ins: Qt, native
// witness, WebEngine fetch, DOM, and request clock. No socket/device/actions.
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path');
const vm=require('node:vm'), test=require('node:test'), {execFileSync}=require('node:child_process');
const web=path.resolve(__dirname,'../pet/web');
const source=name=>fs.readFileSync(path.join(web,name),'utf8');
const samples=JSON.parse(execFileSync('python3',['-B','-m','desktop.smoke.test_qt_pet_observer','--snapshots'],
  {cwd:path.resolve(web,'../../..'),encoding:'utf8'}));
const tick=()=>new Promise(resolve=>setImmediate(resolve));

function boot(url={}){
  const els=new Map(), listeners=new Map(), domEvents=new Map(), calls=[], pending=[], timers=new Map();
  let doc, now=0, index=0;
  function node(id,attrs=''){
    const at=Object.fromEntries([...attrs.matchAll(/([\w.-]+)="([^"]*)"/g)].map(r=>[r[1],r[2]]));
    return {id,hidden:/\s+hidden(?:\s|>|$)/.test(attrs),textContent:'',value:at.value??'',
      type:at.type??'',min:at.min??'',max:at.max??'',dataset:{},checked:false,disabled:false,
      style:{items:{},getPropertyValue(k){return this.items[k]??''},setProperty(k,v){this.items[k]=v}},
      get valueAsNumber(){return Number(this.value)},contains(n){return n===doc.activeElement},
      addEventListener(){},querySelectorAll(){return []},querySelector(){return {textContent:''}},
      setAttribute(k,v){at[k]=String(v)},getAttribute(k){return at[k]},
      focus(){doc.activeElement=this},scrollIntoView(){}};
  }
  for(const n of source('index.html').matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g))
    els.set(n[3],node(n[3],n[2]));
  const get=id=>{assert.ok(els.has(id),id);return els.get(id);};
  doc={getElementById:get,body:node('body'),activeElement:null,hidden:false,hasFocus(){return false;},
    addEventListener(k,fn){domEvents.set(k,fn);}};
  const w={addEventListener(n,fn){listeners.set(n,fn);},dispatchEvent(e){listeners.get(e.type)?.(e);return !e.defaultPrevented;}};
  const ctx=vm.createContext({document:doc,window:w,CSS:{supports(){return true;}},
    matchMedia:()=>({matches:false,addEventListener(){}}),
    sessionStorage:{getItem(k){assert.notEqual(k,'local-session-key');return null;},setItem(){assert.fail('QA stored a token');}},
    history:{replaceState(){assert.fail('QA rewrote a token');}},
    location:{protocol:'xk-qa-pet:',host:'observer',hash:'',search:'',pathname:'/',...url},
    MutationObserver:class{observe(){}},Event:class{constructor(type){this.type=type;}},
    CustomEvent:class{constructor(type,opts){this.type=type;this.detail=opts.detail;}preventDefault(){this.defaultPrevented=true;}},
    performance:{now(){return now;}},AbortSignal,innerWidth:390,innerHeight:490,
    setTimeout(fn,delay){timers.set(++index,{fn,at:now+delay,delay});return index;},
    clearTimeout(n){timers.delete(n);},
    fetch(route,opts){
      calls.push([route,opts.method]);
      assert.deepEqual([route,opts.method,opts.credentials,opts.cache,opts.headers],
        ['/candidate','GET','omit','no-store',undefined]);
      return new Promise((resolve,reject)=>pending.push({resolve,reject}));
    }
  });
  vm.runInContext(source('pet.js'),ctx,{filename:'pet.js'});
  vm.runInContext(source('bridge.js'),ctx,{filename:'bridge.js'});
  function advance(ms){
    now+=ms;
    for(const [id,t] of [...timers.entries()].sort((a,b)=>a[1].at-b[1].at))
      if(t.at<=now&&timers.delete(id))t.fn();
  }
  async function deliver(value,failed=false){
    assert.equal(pending.length,1,'requests never overlap');
    const p=pending.shift();
    if(failed)p.reject(Error('fixture disconnected'));
    else p.resolve({ok:true,json:async()=>value});
    await tick();
  }
  function deferReplyBody(){
    assert.equal(pending.length,1,'requests never overlap');
    let finish;
    pending.shift().resolve({ok:true,json:()=>new Promise(resolve=>{finish=resolve;})});
    return async function deliverBody(value){
      assert.equal(typeof finish,'function','response arrived and body is pending');
      finish(value); await tick();
    };
  }
  return {get,doc,domEvents,w,calls,listeners,pending,advance,deliver,deferReplyBody,
    next(){advance(150);}};
}

test('one real Host produces A, retires A, and publishes new B for the actual product renderer',async()=>{
  const f=boot(), row=f.get('order-preview');
  assert.equal(f.get('panel').hidden,false);
  for(const id of ['composer','panel-controls','appearance-open','close-panel','order-preview-stop']){
    assert.equal(f.get(id).inert,true);
    assert.equal(f.get(id).hidden,true);
  }
  assert.equal(f.listeners.has('xukong-command'),false);
  await f.deliver(samples.initial);
  assert.equal(row.hidden,true);
  f.next(); await f.deliver(samples.a);
  assert.equal(row.textContent,'自有测试窗口核对 · QA-ATLAS-01 · 仅核对固定合成记录，未执行');
  assert.equal(row.hidden,false);
  f.next(); await f.deliver(samples.rechecking);
  assert.equal(row.hidden,true);
  f.next(); await f.deliver(samples.withdrawn);
  assert.equal(row.textContent,'');
  f.next(); await f.deliver(samples.a);
  assert.equal(row.hidden,true,'retired A can never be displayed by a stale result');
  f.next(); await f.deliver(samples.b);
  assert.match(row.textContent,/QA-SEEDS-01/);
  f.next(); await f.deliver(samples.a);
  assert.match(row.textContent,/QA-SEEDS-01/,'late A cannot clear B');
  assert.equal(row.hidden,false);
  assert.deepEqual(f.calls,Array.from({length:7},()=>['/candidate','GET']));
});

test('does not redraw expired, malformed, lost, hidden or closed content',async()=>{
  const f=boot(), row=f.get('order-preview');
  await f.deliver(samples.a);
  f.next(); assert.equal(f.pending.length,1);
  f.advance(1300);
  assert.equal(f.pending.length,1);
  assert.equal(row.hidden,true,'no newer reply is needed to expire a visible row');
  await f.deliver(samples.b);
  assert.equal(row.hidden,true,'request-spent time is subtracted');
  f.next(); await f.deliver({...samples.b,candidate:{...samples.b.candidate,id:'A-017'}});
  assert.equal(row.hidden,true,'not a web preview transport');
  f.next(); await f.deliver({...samples.b,command:'stop'});
  assert.equal(row.hidden,true);
  f.next(); await f.deliver(samples.b);
  assert.equal(row.hidden,false,'a valid read may paint until naturally expired or revoked');
  f.next(); await f.deliver(null,true);
  assert.equal(row.hidden,true);
  f.next();
  f.doc.hidden=true; f.domEvents.get('visibilitychange')();
  await f.deliver(samples.b);
  assert.equal(row.hidden,true);
  f.doc.hidden=false;
  f.next(); assert.equal(f.pending.length,1);
  f.listeners.get('pagehide')();
  await f.deliver(samples.b);
  f.advance(5000);
  assert.equal(row.hidden,true);
  assert.equal(f.pending.length,0);
});

test('invalid QA origin/query/fragment fails without crossing into ordinary auth or commands',()=>{
  for(const bad of [{host:'unexpected'},{pathname:'/not-viewer'},{hash:'#not-a-token'},{search:'?not-a-token'}]){
    const f=boot(bad);
    assert.deepEqual(f.calls,[]);
    assert.equal(f.listeners.has('xukong-command'),false);
  }
});

for(const pause of ['reply','JSON body']){
  test('QA visibility round trip rejects old A stalled at '+pause+' and accepts current B',async()=>{
    const f=boot(), row=f.get('order-preview');
    await f.deliver(samples.initial);
    assert.equal(row.hidden,true);
    f.next();
    assert.equal(f.pending.length,1,'snapshot A is in flight');
    const finishA=pause==='JSON body'?f.deferReplyBody():f.deliver;
    await tick();
    f.doc.hidden=true; f.domEvents.get('visibilitychange')();
    f.doc.hidden=false; f.domEvents.get('visibilitychange')();
    assert.equal(row.hidden,true,'restoring the page cannot restore a candidate');
    await finishA(samples.a);
    assert.equal(row.hidden,true,'A started before the visibility change is not current');
    assert.equal(row.textContent,'');
    assert.match(f.get('detail').textContent,/当前来源未核实/);
    assert.match(f.get('detail').textContent,/停止请在自有源窗完成/);
    f.next();
    await f.deliver(samples.b);
    assert.equal(row.hidden,false);
    assert.match(row.textContent,/QA-SEEDS-01.*未执行/);
    assert.equal(f.listeners.has('xukong-command'),false);
    assert.deepEqual(f.calls,Array.from({length:3},()=>['/candidate','GET']));
  });
}
