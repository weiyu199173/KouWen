'use strict';
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');
const read = name => readFileSync(path.join(__dirname, '../web', name), 'utf8');
const tick = () => new Promise(resolve => setImmediate(resolve));
function hold() {
  let resolve, reject;
  const p = new Promise((yes,no) => { resolve=yes; reject=no; });
  return {p,resolve,reject};
}
async function setup(upstream=null) {
  const ids = new Map(), keys = new Map(), stops = [], tracks = [], requests=[];
  const noop = () => {};
  function node() {
    return {width:1,height:1,textContent:'',disabled:false,options:[{},{}],
      classList:{toggle:noop,remove:noop},getContext:()=>({}),append:noop,replaceChildren:noop,
      addEventListener:noop,play:async()=>{},requestVideoFrameCallback:noop};
  }
  const get = id => { if (!ids.has(id)) ids.set(id,node()); return ids.get(id); };
  const normal = data => ({ok:true,json:async()=>data});
  let serial=0, failPoll=false, now=1000, micSnapshot=null;
  const ctx=vm.createContext({
    document:{getElementById:get,createElement:node}, window:{addEventListener:(k,fn)=>keys.set(k,fn)},
    history:{replaceState:noop},location:{pathname:'/timeline',hash:upstream?'#'+upstream.token:''},
    sessionStorage:{getItem:()=>upstream?.token??null,setItem:noop},
    performance:{now:()=>upstream?performance.now():now},setTimeout:noop,AbortSignal,crypto:{randomUUID:()=>(++serial).toString(16).padStart(32,'0')},
    navigator:{mediaDevices:{getDisplayMedia:async ({video})=>{
      const t={readyState:'live',stop(){this.readyState='ended';},getSettings:()=>({displaySurface:video.displaySurface})};
      tracks.push(t);return {getTracks:()=>[t],getVideoTracks:()=>[t]};
    }}},
    async fetch(url,opts) {
      requests.push([url,opts?.method??'GET']);
      if(upstream) return fetch(new URL(url,upstream.origin),{...opts,headers:{...opts.headers,Origin:upstream.origin}});
      if (url==='/api/timeline') {
        if(failPoll) throw Error('offline');
        return normal({events:[],nowUs:now*1000,projection:'idle',dropped:0});
      }
      if (url==='/api/state') {
        if(micSnapshot?.p) return micSnapshot.p;
        return normal(micSnapshot ?? {voice:{available:true,active:false,captureRevision:serial*2}});
      }
      assert.equal(url,'/api/command');
      const payload=JSON.parse(opts.body);
      if(payload.action==='stop') {
        const h=hold();stops.push({h,payload});return h.p;
      }
      return normal({ok:true});
    }
  });
  await vm.runInContext(read('timeline.js'),ctx);
  return {get,stops,tracks,normal,requests,begin:async (mode='supervised')=>{
    get('scope').value=mode;await get('start').onclick({isTrusted:true});
  },esc:()=>keys.get('keydown')({key:'Escape'}),stop:()=>get('stop').onclick(),
  offline:async()=>{failPoll=true;await vm.runInContext('poll()',ctx);},
  poll:()=>vm.runInContext('poll()',ctx),
  holdMic:()=>{micSnapshot=hold();return micSnapshot;},
  useDefaultMic:()=>{micSnapshot=null;},
  sample:async voice=>{micSnapshot={voice};await vm.runInContext('poll()',ctx);},
  wait:async ms=>{now+=ms;await vm.runInContext('poll()',ctx);},
  status:()=>get('status').textContent,receipt:()=>get('takeover-receipt').textContent};
}
for(const via of ['stop','esc']) test(via+' separates cleared screen from driver/task completion',async()=>{
  const f=await setup();await f.begin();const before=f.requests.length;f[via]();
  assert.equal(f.tracks[0].readyState,'ended');
  assert.equal(f.stops.length,1);
  assert.match(f.receipt(),/等待宿主/,'danger: primary status was '+f.status());
  f.stops[0].h.resolve(f.normal({ok:true}));await tick();
  assert.match(f.receipt(),/宿主已接收.*桌宠/);
  assert.doesNotMatch(f.receipt(),/麦克风已关闭|任务已停止/);
  assert.deepEqual(f.requests.slice(before),[['/api/command','POST']]);
  await f.offline();
  assert.match(f.receipt(),/宿主已接收/,'an idle timeline poll cannot erase the last takeover receipt');
});
for (const mode of ['deny','disconnect','bad-json','missing-ok']) test('unconfirmed stop: '+mode,async()=>{
  const f=await setup();await f.begin();f.stop();
  const h=f.stops[0].h;
  if(mode==='disconnect') h.reject(Error('offline'));
  else if(mode==='bad-json') h.resolve({ok:true,json:async()=>{throw Error('broken')}});
  else if(mode==='missing-ok') h.resolve(f.normal({}));
  else h.resolve({ok:false});
  await tick();await f.offline();await f.offline();
  assert.match(f.receipt(),/未确认.*桌宠/);
  assert.equal(f.stops.length,1,'no retries from idle recalculation');
});
test('late stop reply from A cannot replace current B or its stop receipt',async()=>{
  const f=await setup();await f.begin();f.stop();await f.begin();
  assert.equal(f.receipt(),'');
  f.esc();f.stops[1].h.resolve(f.normal({ok:true}));await tick();
  const current=f.receipt();assert.match(current,/宿主已接收/);
  f.stops[0].h.reject(Error('late A'));await tick();
  assert.equal(f.receipt(),current);assert.equal(f.stops.length,2);
  assert.doesNotMatch(f.status(),/关麦未确认/);
});
test('ordinary sharing generates neither supervisor command nor receipt',async()=>{
  const f=await setup();await f.begin('window');const before=f.requests.length;f.stop();
  assert.equal(f.requests.length,before);
  assert.equal(f.receipt(),'');assert.equal(f.stops.length,0);
});
test('actual page has a dedicated live output for the scoped stop receipt',()=>{
  assert.match(read('timeline.html'),/<output id="takeover-receipt"[^>]*aria-live="polite"/);
});


test('an accepted stop remains pending until the same capture emits a known-close receipt',async()=>{
  const f=await setup();await f.begin();f.esc();
  f.stops[0].h.resolve(f.normal({ok:true}));await tick();
  assert.match(f.receipt(),/已接收/);
  await f.sample({available:true,active:false,stage:'releasing',captureRevision:2});
  assert.match(f.receipt(),/等待.*关闭确认/);
  await f.sample({available:true,active:false,stage:'off',captureRevision:3,hint:'麦克风已关闭。'});
  assert.match(f.receipt(),/本次麦克风已关闭/);
  assert.doesNotMatch(f.receipt(),/任务已停止/);
  assert.equal(f.stops.length,1);
});

test('a failed driver close stays unknown even after an accepted stop',async()=>{
  const f=await setup();await f.begin();f.stop();
  f.stops[0].h.resolve(f.normal({ok:true}));await tick();
  await f.sample({available:true,active:true,stage:'release_unknown',captureRevision:3});
  assert.match(f.receipt(),/麦克风关闭未确认/);
  assert.doesNotMatch(f.receipt(),/麦克风已关闭|任务已停止/);
});

test('a closed snapshot from another or unproven capture never confirms the stopped one',async()=>{
  for (const [rev,hint] of [[1,'麦克风已关闭。'],[4,'麦克风已关闭。'],[3,'未知']]) {
    const f=await setup();await f.begin();f.stop();
    f.stops[0].h.resolve(f.normal({ok:true}));await tick();
    await f.sample({available:true,active:false,stage:'off',captureRevision:rev,hint});
    assert.match(f.receipt(),/麦克风关闭未确认/);
    assert.doesNotMatch(f.receipt(),/麦克风已关闭/);
    assert.equal(f.stops.length,1);
  }
});

test('a releasing driver that outlasts observation remains unconfirmed',async()=>{
  const f=await setup();await f.begin();f.stop();
  f.stops[0].h.resolve(f.normal({ok:true}));await tick();
  await f.sample({available:true,active:false,stage:'releasing',captureRevision:2});
  await f.wait(3000);
  assert.match(f.receipt(),/麦克风关闭未确认/);
  await f.sample({available:true,active:false,stage:'off',captureRevision:3,hint:'麦克风已关闭。'});
  assert.match(f.receipt(),/麦克风关闭未确认/,'this receipt is not reopened by unrelated polls');
});


test('a late device observation from A cannot update another session',async()=>{
  const f=await setup();await f.begin();f.esc();
  f.stops[0].h.resolve(f.normal({ok:true}));await tick();
  const held=f.holdMic();
  const oldPoll=f.poll();await tick();
  f.useDefaultMic();
  await f.begin('window');
  held.resolve(f.normal({voice:{available:true,active:false,stage:'off',
                               captureRevision:3,hint:'麦克风已关闭。'}}));
  await oldPoll;
  assert.equal(f.receipt(),'');
  assert.match(f.status(),/正在观察/);
  assert.equal(f.stops.length,1);
});

const fixtureOrigin=process.env.XK_MIC_HTTP_ORIGIN;
if(fixtureOrigin) test('loopback Host drives the actual timeline from stop ACK through driver outcome',async()=>{
  const {existsSync,writeFileSync}=require('node:fs');
  const origin=new URL(fixtureOrigin);
  assert.equal(origin.origin,fixtureOrigin);
  assert.equal(origin.protocol,'http:');
  assert.equal(origin.hostname,'127.0.0.1');
  assert.ok(origin.port);
  const token=process.env.XK_MIC_HTTP_TOKEN, markers=process.env.XK_MIC_MARKERS;
  const mark = name=>writeFileSync(path.join(markers,name),'');
  const seen = name=>existsSync(path.join(markers,name));
  const until=async predicate=>{
    const end=performance.now()+2800;
    while(!(await predicate())) {
      assert.ok(performance.now()<end,'no change before integration test deadline');
      await new Promise(resolve=>setTimeout(resolve,25));
    }
  };
  const f=await setup({origin:origin.origin,token});await f.begin();
  assert.match(f.status(),/整屏监督中/);
  mark('supervised');
  await until(()=>seen('speech-verified'));
  f.esc();
  assert.equal(f.tracks[0].readyState,'ended');
  await until(()=>f.receipt().includes('宿主已接收'));
  await f.poll();
  assert.match(f.receipt(),/等待本次麦克风关闭确认/);
  assert.doesNotMatch(f.receipt(),/本次麦克风已关闭|任务已停止/);
  mark('release-pending-verified');
  const expected=process.env.XK_MIC_CLOSE_FAIL==='1' ? '麦克风关闭未确认' : '本次麦克风已关闭';
  await until(async()=>{await f.poll();return f.receipt().includes(expected);});
  assert.doesNotMatch(f.receipt(),/任务已停止/);
});
