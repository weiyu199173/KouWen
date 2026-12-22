'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const vm = require('node:vm');
const source = readFileSync(join(__dirname, '../web/order-demo.js'), 'utf8');

// Only local, fictional geometry. A controlled reply can arrive after abort.
function fixture() {
  const target = () => {
    const listeners = {};
    return {addEventListener: (type, fn) => {listeners[type] = fn;},
      fire: (type, event = {}) => listeners[type](event)};
  };
  const doc = target(), win = target(), orders = target(), demo = {open:true}, candidate = {textContent:''};
  const names = ['同名 A-017', '同名 B-025'];
  const rows = names.map((textContent, i) => {
    const hits = new Set();
    return {textContent, dataset:{row:String(i+1)}, classList:{add:k=>hits.add(k), remove:k=>hits.delete(k)}, hits,
      contains: node => node === rows[i],
      getBoundingClientRect() {
        const y = orders.children.indexOf(this)*50;
        return {left:0,top:y,right:100,bottom:y+50};
      }};
  });
  Object.assign(orders, {children:[...rows], clientWidth:100, offsetWidth:100, clientHeight:100, offsetHeight:100,
    prepend:row=>{ orders.children = [row,...orders.children.filter(r=>r!==row)]; },
    getBoundingClientRect:()=>({left:0,top:0,width:100,height:100})});
  const ids = {orders,demo,candidate,reorder:{},cards:{}};
  Object.assign(doc, {visibilityState:'visible',hasFocus:()=>true,getElementById:id=>ids[id],
    elementFromPoint:(x,y)=>orders.children.findLast(row=>{
      const r=row.getBoundingClientRect();
      return x>=r.left && x<r.right && y>=r.top && y<r.bottom;
    })??null});
  const calls = [], timeouts = new Map();
  let now = 100, timer = 0, connected = true, changed;
  class MutationObserver { constructor(fn) { changed = fn; } observe() {} }
  class ResizeObserver { observe() {} }
  const sandbox = {document:doc,window:win,AbortController,performance:{now:()=>now},MutationObserver,ResizeObserver,
    setTimeout:(fn,ms)=>{timeouts.set(++timer,{fn,ms}); return timer;}, clearTimeout:id=>timeouts.delete(id),
    getComputedStyle:()=>({visibility:'visible',opacity:1}),
    fetch:(url, options)=>new Promise(resolve=>{
      assert.equal(url, '/api/order-demo');
      const body = JSON.parse(options.body);
      assert.deepEqual(Object.keys(body).sort(),['layout','rows','x','y']);
      calls.push({body,signal:options.signal,reply:(ids,version=body.layout)=>resolve({
        ok:true,json:async()=>({ids,layout:version})})});
    })};
  const build = vm.runInNewContext(source+'\ncreateOrderDemo',sandbox);
  const api = build('fictional-test',()=>connected);
  demo.ontoggle();
  return {ids, calls, rows, api,
    point:(y=20)=>orders.fire('pointermove',{isTrusted:true,pointerType:'mouse',clientX:10,clientY:y}),
    p:()=>win.fire('keydown',{isTrusted:true,code:'KeyP'}),
    text:()=>candidate.textContent, hits:()=>rows.filter(r=>r.hits.has('hit')).map(r=>r.dataset.row),
    change:()=>changed([]), close:()=>{demo.open=false;demo.ontoggle();}, open:()=>{demo.open=true;demo.ontoggle();},
    disconnect:()=>{connected=false; (api.disconnected || api.clear)();},
    reconnect:()=>{connected=true; (api.clockChanged || api.clear)();},
    timeout:()=>{now+=1500; for (const {fn,ms} of [...timeouts.values()]) if (ms===1500) fn();},
    expire:()=>{now+=10000; for (const {fn,ms} of [...timeouts.values()]) if (ms===10000) fn();}};
}
const settled = () => new Promise(resolve=>setImmediate(resolve));

test('P: uniquely hit row has a reason; overlap is never confirmed', async () => {
  const f = fixture();
  f.point(); f.p();
  assert.match(f.text(),/正在核对/);
  f.calls[0].reply([1]); await settled();
  assert.match(f.text(),/A-017.*只命中这一行.*未确认/);
  assert.deepEqual(f.hits(),['1']);
  f.rows[1].getBoundingClientRect = () => f.rows[0].getBoundingClientRect();
  f.change(); f.point(20); f.p(); f.calls[1].reply([1,2]); await settled();
  assert.match(f.text(),/多个候选.*A-017.*B-025/);
});

test('reorder invalidates work; repeated P preserves the reason, then fresh P works', async () => {
  const f = fixture(); f.point(); f.p();
  f.ids.reorder.onclick(); f.change();
  assert.equal(f.calls[0].signal.aborted,true);
  f.calls[0].reply([1]); await settled(); f.p();
  assert.match(f.text(),/订单布局或内容已变化.*重新指示/);
  assert.deepEqual(f.hits(),[]); assert.equal(f.calls.length,1);
  f.point(20); f.p(); f.calls[1].reply([2]); await settled();
  assert.match(f.text(),/B-025/); assert.deepEqual(f.hits(),['2']);
});

test('response revision mismatch and invalid speech timing each explain re-point', async () => {
  const f = fixture(); f.point(); f.p();
  f.calls[0].reply([1], f.calls[0].body.layout+1); await settled();
  assert.match(f.text(),/与当前页面不一致/); assert.deepEqual(f.hits(),[]);
  f.point(); f.api.speech({kind:'untimed',revision:2,observedUs:0},null);
  assert.match(f.text(),/语音时刻.*无法核对/);
  assert.equal(f.calls.length,1);
});

test('disconnect and close invalidate delayed results, reconnection does not replay', async () => {
  const f = fixture(); f.point(); f.p(); f.disconnect(); f.calls[0].reply([1]); await settled();
  f.p(); assert.match(f.text(),/本机连接或时钟不可用/);
  assert.deepEqual(f.hits(),[]); f.reconnect(); f.p(); assert.equal(f.calls.length,1);
  f.point(70); f.p(); f.close(); f.calls[1].reply([2]); await settled();
  assert.equal(f.text(),''); f.open(); f.p(); assert.equal(f.calls.length,2);
  assert.deepEqual(f.hits(),[]); assert.doesNotMatch(f.text(),/A-017|B-025/);
});

test('10s expiry drops visible highlight and P does not resurrect it', async () => {
  const f = fixture(); f.point(); f.p(); f.calls[0].reply([1]); await settled(); f.expire(); f.p();
  assert.match(f.text(),/超过 10 秒.*重新指示/); assert.deepEqual(f.hits(),[]); assert.equal(f.calls.length,1);
});

test('a delayed success cannot undo the timeout or replace its reason', async () => {
  const f = fixture(); f.point(); f.p(); f.timeout();
  assert.equal(f.calls[0].signal.aborted,true);
  f.calls[0].reply([1]); await settled();
  assert.deepEqual(f.hits(),[]);
  assert.match(f.text(),/本机核对超时.*重新指示/); f.p(); assert.equal(f.calls.length,1);
});

test('wake clears pointer but a contiguous cancellation can explain the cleared result', async () => {
  const f = fixture();
  f.point(); f.p(); f.calls[0].reply([1]); await settled();
  const heard = revision => f.api.speech({kind:'speech', revision, seq:2*revision,
    observedUs:101000, lastVoicedUs:110000, receivedUs:120000},{early:101,late:102});
  heard(1);
  f.api.final({kind:'decoded',revision:1,seq:3});
  assert.deepEqual(f.hits(),[]);
  heard(2);
  f.api.final({kind:'decoded',revision:2,seq:5,orderCue:'cancel'});
  assert.match(f.text(),/已取消/);
  f.api.final({kind:'decoded',revision:2,seq:6,orderCue:'select'});
  assert.deepEqual(f.hits(),[]);
  assert.equal(f.calls.length,1);
});

test('explicit alternative asks for one order and never probes or restores old rows', async () => {
  const f = fixture();
  const heard = (revision, seq) => f.api.speech({kind:'speech',revision,seq,
    observedUs:101000,lastVoicedUs:110000,receivedUs:120000},{early:101,late:102});
  f.point(); f.p(); f.calls[0].reply([1]); await settled();
  heard(1,1);
  f.api.final({kind:'decoded',revision:1,seq:2});
  heard(2,3);
  f.api.final({kind:'decoded',revision:2,seq:5,orderCue:'clarify'});
  assert.doesNotMatch(f.text(),/只指向一条订单/); // Uncorrelated no-pointer terminal.
  heard(3,6);
  f.api.final({kind:'decoded',revision:3,seq:7,orderCue:'clarify'});
  assert.match(f.text(),/不确定你指的是哪条.*只指向一条订单/);
  f.api.final({kind:'decoded',revision:3,seq:8,orderCue:'select'});
  assert.deepEqual(f.hits(),[]);
  f.point(70); heard(4,9);
  f.api.final({kind:'empty',revision:4,seq:10,orderCue:'clarify'});
  assert.doesNotMatch(f.text(),/只指向一条订单/); // Not a final speech decode.
  assert.equal(f.calls.length,1);
  assert.deepEqual(f.hits(),[]);
});

test('new preview invalidates delayed fetch and earlier speech without issuing a probe', async () => {
  const f = fixture();
  f.point(); f.p();
  f.api.preview({revision:3});
  assert.equal(f.calls[0].signal.aborted,true);
  f.calls[0].reply([1]); await settled();
  const heard = revision => f.api.speech({kind:'speech',revision,observedUs:101000,
    lastVoicedUs:110000,receivedUs:120000},{early:101,late:102});
  heard(2);
  f.api.final({kind:'decoded',revision:2,orderCue:'select'});
  assert.match(f.text(),/临时转写中/);
  heard(3);
  f.api.final({kind:'decoded',revision:3,orderCue:'cancel'});
  f.api.final({kind:'decoded',revision:3,orderCue:'select'});
  assert.match(f.text(),/已取消/);
  assert.equal(f.calls.length,1);
  assert.deepEqual(f.hits(),[]);
});

test('discard settles only its still visible preview, not manual pointing or later speech', async () => {
  const f = fixture();
  const discard = revision => f.api.discardPreview({kind:'preview_discarded',revision});
  const heard = revision => f.api.speech({kind:'speech',revision,observedUs:101000,
    lastVoicedUs:110000,receivedUs:120000},{early:101,late:102});
  f.point();
  discard(1);
  assert.match(f.text(),/按 P/);
  f.api.preview({revision:2});
  discard(1);
  f.api.discardPreview({kind:'decoded',revision:2,orderCue:'cancel'});
  assert.match(f.text(),/临时转写中/);
  discard(2);
  assert.match(f.text(),/过长，已丢弃.*重新指示/);
  heard(2);
  f.api.final({kind:'decoded',revision:2,orderCue:'select'});
  f.p();
  assert.equal(f.calls.length,0);
  assert.deepEqual(f.hits(),[]);
  f.point(70); heard(3);
  discard(2);
  assert.match(f.text(),/等待整句识别/);
  f.api.final({kind:'decoded',revision:3,orderCue:'select'});
  f.calls[0].reply([2]); await settled();
  discard(2);
  assert.match(f.text(),/B-025/);
  assert.deepEqual(f.hits(),['2']);
  f.api.preview({revision:4});
  f.point(20); f.p();
  discard(4);
  assert.equal(f.calls[1].signal.aborted,false);
  f.calls[1].reply([1]); await settled();
  assert.deepEqual(f.hits(),['1']);
  f.api.preview({revision:5});
  f.disconnect();
  discard(5);
  assert.match(f.text(),/本机连接或时钟不可用/);
  assert.deepEqual(f.hits(),[]);
});
