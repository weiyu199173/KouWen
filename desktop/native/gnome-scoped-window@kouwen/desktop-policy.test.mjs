import test from 'node:test';import assert from 'node:assert/strict';
import {DesktopMaskScope,protectedSnapshot} from './desktop-policy.mjs';
const row=(id,pid,title,rect,focus=false)=>({id,pid,title,app:'fictional',kind:'fictional',rect,actorRect:rect,focus});
const scene={monitor:[0,0,100,80],windows:[row(1,7,'assistant own',[0,0,10,10]),row(2,8,'Password manager',[10,10,20,20]),row(3,9,'Normal',[30,25,40,30],true)],chrome:[[5,6,4,8]]};
test('known sensitive/own/notification masks only, no title or window list',()=>{
 const s=protectedSnapshot(scene,7);assert.equal(s.focus,3);assert.equal(s.focus_masked,false);assert.deepEqual(s.masks,[[0,0,10,10],[5,6,4,8],[10,10,20,20]]);assert(!JSON.stringify(s).includes('Password'));
});
test('one actual local owner, no stale epoch revival, no unrelated peer access',()=>{
 let now=100,retired=0;const scope=new DesktopMaskScope(()=>++now,()=>scene,()=>retired++);
 assert(scope.prepare(':1.2','A1B2C3',7));assert(!scope.prepare(':1.3','ABCDEF',8));assert.deepEqual(scope.state(':1.3'),{phase:'inactive'});assert(scope.approve());
 const first=scope.state(':1.2');assert(first.epoch_started_us<=first.sampled_us);scope.bump();const second=scope.state(':1.2');assert(second.epoch>first.epoch);assert(second.epoch_started_us>first.epoch_started_us);
 assert(!scope.stop(':1.3'));assert(scope.stop(':1.2'));assert.equal(retired,1);assert.equal(scope.state(':1.2').phase,'retired');
});
