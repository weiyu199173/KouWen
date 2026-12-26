import test from 'node:test';
import assert from 'node:assert/strict';
import {ScopedWindow,captureActor} from './scoped.mjs';

function fixture(){
  let now=1_000_000;
  let target={window:{},actor:{},id:8,pid:37,display:1,x:1,y:2,width:50,height:40,scale:1};
  const scope=new ScopedWindow(()=>now,()=>target);
  return {scope,get target(){return target;},advance(n){now+=n;},set(t){target=t;}};
}
test('no caller or arbitrary selected id can read before exact local approval',async()=>{
  const f=fixture(),s=f.scope;
  assert.equal(s.prepare(':1.10','ABCDEF'),true);
  assert.deepEqual(s.state(':1.11'),['unavailable',0,0,0,0,0]);
  assert.equal(s.prepare(':1.11','AAAAAA'),false);
  let reads=0;
  const acquire=async()=>{reads++;return ['pixels',1,2];};
  await assert.rejects(s.capture(':1.10',acquire));
  assert.equal(reads,0);
  assert.equal(s.approve({...f.target,id:9}),false);
  assert.equal(s.approve(s.selection()),true);
  await assert.rejects(s.capture(':1.11',acquire));
  assert.deepEqual(await s.capture(':1.10',acquire),['pixels',1,2,8,37,1,50,40]);
  assert.equal(reads,1);
  assert.equal(s.stop(':1.11'),false);
  assert.equal(s.stop(':1.10'),true);
});
test('same ID on replacement actor, focus loss, deadline and unique peer loss permanently retire lease',()=>{
  for(const fault of ['replacement','loss','deadline','peer']){
    const f=fixture(),s=f.scope;
    assert(s.prepare(':1.10','ABCDEF')); assert(s.approve(s.selection()));
    const original=f.target;
    if(fault==='replacement')f.set({...original,actor:{}});
    if(fault==='loss')f.set(null);
    if(fault==='deadline')f.advance(46_000_000);
    if(fault==='peer')s.lost(':1.10');
    assert.equal(s.current(),false);
    f.set(original);
    assert.equal(s.current(),false);
    assert.deepEqual(s.state(':1.10'),['retired',0,0,0,0,0]);
  }
});
test('Stop vetoes in-flight result; no new scope or second read until existing capture actually returns',async()=>{
  const f=fixture(),s=f.scope;
  assert(s.prepare(':1.10','ABCDEF'));assert(s.approve(s.selection()));
  let release;
  const held=new Promise(r=>release=r);
  const pending=s.capture(':1.10',async()=>{await held;return ['pixels',1,2];});
  await assert.rejects(s.capture(':1.10',async()=>[]));
  assert.equal(s.stop(':1.10'),false);
  assert.equal(s.prepare(':1.11','BBBBBB'),false);
  release();
  await assert.rejects(pending);
  assert.equal(s.stop(':1.10'),true);
  assert.equal(s.prepare(':1.11','BBBBBB'),true);
  assert.deepEqual(s.state(':1.11'),['pending',0,0,0,0,0]);
});
test('actual reused capture function crops actor pixels, closes memory sink, rejects lost scope',async()=>{
  let painted=0,composite=0,closed=0,now=100,live=true;
  const texture={get_width:()=>100,get_height:()=>80};
  const stream={close:()=>closed++,is_closed:()=>closed>0,get_data_size:()=>3,
                steal_as_bytes:()=>({get_data:()=>new Uint8Array([1,2,3])})};
  const gl={Gio:{MemoryOutputStream:{new_resizable:()=>stream}},
            GLib:{get_monotonic_time:()=>++now,base64_encode:()=> 'AQID'},
            Shell:{Screenshot:{composite_to_stream:async(...args)=>{
              composite++;assert.equal(args[0],texture);assert.deepEqual(args.slice(1,6),[2,2,50,40,1]);
            }}}};
  const target={x:1,y:2,width:50,height:40,scale:1,
    window:{get_frame_rect:()=>({x:1,y:2,width:50,height:40}),
            get_buffer_rect:()=>({x:-1,y:0})},
    actor:{paint_to_content:()=>{painted++;return {get_texture:()=>texture};}}};
  assert.deepEqual(await captureActor(gl,target,()=>live),['AQID',101,102]);
  assert.equal(painted,1);assert.equal(composite,1);assert.equal(closed,1);
  closed=0;
  gl.Shell.Screenshot.composite_to_stream=async()=>{live=false;};
  await assert.rejects(captureActor(gl,target,()=>live));
  assert.equal(closed,1);
});

test('each explicit scope has a bounded real capture count and rate',async()=>{
  const f=fixture(),s=f.scope;
  assert(s.prepare(':1.10','ABCDEF'));assert(s.approve(s.selection()));
  let reads=0;
  const acquire=async()=>{reads++;return ['pixels',1,2];};
  for(let i=0;i<8;i++){
    await s.capture(':1.10',acquire);
    await assert.rejects(s.capture(':1.10',acquire));
    f.advance(100_000);
  }
  await assert.rejects(s.capture(':1.10',acquire));
  assert.equal(reads,8);
});
test('point checks require separate explicit pairing, selected peer and live exact coordinates',()=>{
  const f=fixture(),s=f.scope;
  let picks=0;const probe=()=>{picks++;return true;};
  assert(s.prepare(':1.10','ABCDEF'));assert(s.approve(s.selection()));
  assert.equal(s.checkPoint(':1.10',5,5,probe),false);
  assert.equal(picks,0);s.stop(':1.10');
  assert(s.prepare(':1.10','BBBBBB',true));
  assert.equal(s.checkPoint(':1.10',5,5,probe),false);
  assert(s.approve(s.selection()));
  assert.equal(s.checkPoint(':1.11',5,5,probe),false);
  assert.equal(s.checkPoint(':1.10',500,5,probe),false);
  assert.equal(s.checkPoint(':1.10',5,5,probe),true);
  assert.equal(picks,1);
  f.set(null);
  assert.equal(s.checkPoint(':1.10',5,5,probe),false);
  assert.equal(picks,1);
});

test('explicit v3 pointer-motion consent exposes only same-window local position',()=>{
  let now=1_000_000;
  const t={window:{},actor:{},id:3,pid:42,display:1,x:10,y:20,width:80,height:60,scale:1};
  let actual=t;
  const s=new ScopedWindow(()=>now,()=>actual);
  assert.equal(s.prepare(':1.9','AAAAAA',true),true);
  assert.equal(s.approve(s.selection()),true);
  assert.deepEqual(s.localPoint(':1.9',()=>[7,8]),[false,0,0]);
  assert.equal(s.stop(':1.9'),true);
  assert.equal(s.prepare(':1.9','BBBBBB',true,true),true);
  assert.deepEqual(s.localPoint(':1.9',()=>[7,8]),[false,0,0]);
  assert.equal(s.approve(s.selection()),true);
  assert.deepEqual(s.localPoint(':1.10',()=>[7,8]),[false,0,0]);
  assert.deepEqual(s.localPoint(':1.9',()=>[7,8]),[true,7,8]);
  assert.deepEqual(s.localPoint(':1.9',()=>[80,8]),[false,0,0]);
  actual={...t,x:11};assert.deepEqual(s.localPoint(':1.9',()=>[7,8]),[false,0,0]);
  actual=t;assert.deepEqual(s.localPoint(':1.9',()=>[7,8]),[false,0,0]);
});
