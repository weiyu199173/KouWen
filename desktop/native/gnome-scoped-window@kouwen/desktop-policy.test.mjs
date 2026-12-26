import test from 'node:test';import assert from 'node:assert/strict';
import {DesktopMaskScope,protectedSnapshot,validDesktopConsent,desktopConsentText} from './desktop-policy.mjs';
import fs from 'node:fs';import vm from 'node:vm';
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

test('v5 exact pending Shell modal cannot be approved through old menu, stale request or another peer',()=>{
 let now=100,retired=0;const scope=new DesktopMaskScope(()=>now,()=>scene,()=>retired++);
 assert(scope.prepare(':1.2','A1B2C3',7,[],true));const first=scope.request;
 assert.equal(scope.approve(),false);assert.equal(scope.approve({...first},true),false);
 assert.equal(scope.stop(':1.3'),false);assert(scope.approve(first,true));
 assert.equal(scope.state(':1.2').phase,'active');
 scope.lost(':1.2');assert.equal(retired,1);
 assert(scope.prepare(':1.2','D4E5F6',7,[],true));assert.equal(scope.approve(first,true),false);
 now+=120_000_001;assert.equal(scope.approve(scope.request,true),false);
 assert.equal(scope.state(':1.2').phase,'retired');assert.equal(retired,2);
 assert(validDesktopConsent('fictional new goal',true));assert(!validDesktopConsent('\x00bad',false));
 const disclosure=desktopConsentText('A1B2C3',true);
 for(const word of ['整个当前桌面','DeepSeek','停止','旧操作','A1B2C3'])assert(disclosure.includes(word));
});
test('original extension native modal call uses exact pending request and fails closed on open failure or cancel',()=>{
 // Execute the actual extension method against a small Shell UI double;
 // this is not a claim of a live GJS compositor or native user interaction.
 let opened,permit=true;
 class MockDialog {
  constructor(){this.buttons=[];this.contentLayout={add_child:()=>{}};opened=this;}
  addButton(b){this.buttons.push(b)}
  connect(name,fn){if(name==='closed')this.onClosed=fn}
  open(){return permit}
  close(){this.onClosed?.()}
  destroy(){this.destroyed=true}
 }
 class Label {constructor(o){this.text=o.text;this.clutter_text={}}}
 class Scroll {}
 class Box {add_child(){}}
 const raw=fs.readFileSync(new URL('./extension.js',import.meta.url),'utf8');
 const source=raw.replace(/^import .*;$/gm,'').replace('export default class KouWenScopedWindow','globalThis.KouWenScopedWindow=class KouWenScopedWindow');
 const context={Extension:class{},ModalDialog:{ModalDialog:MockDialog},Dialog:{MessageDialogContent:Label},
   St:{Label,BoxLayout:Box,ScrollView:Scroll,PolicyType:{NEVER:0,AUTOMATIC:1}},Main:{modalCount:0},Clutter:{KEY_Escape:27},
   DesktopMaskScope,validDesktopConsent,desktopConsentText};
 vm.runInNewContext(source,context);const ext=new context.KouWenScopedWindow();ext._desktopConsentEnvironment=()=>true;
 ext._watchDesktopGeometry=()=>{};ext._label=()=>{};ext.desktop=new DesktopMaskScope(()=>100,()=>scene,()=>ext._closeDesktopConsent());
 assert(ext.desktop.prepare(':1.2','A1B2C3',7,[],true));const first=ext.desktop.request;
 assert(ext._openDesktopConsent(first,'fictional',false));assert.equal(opened.buttons.length,2);
 const oldAction=opened.buttons[1].action;assert.equal(ext.desktop.active(),false);
 opened.buttons[0].action();assert.equal(ext.desktop.state(':1.2').phase,'retired');
 assert(ext.desktop.prepare(':1.2','D4E5F6',7,[],true));
 assert(ext._openDesktopConsent(ext.desktop.request,'new fictional',true));
 oldAction();assert.equal(ext.desktop.pending(),true);
 opened.buttons[1].action();assert.equal(ext.desktop.state(':1.2').phase,'active');
 ext.desktop.stop(':1.2');assert(ext.desktop.prepare(':1.2','F0E1D2',7,[],true));
 permit=false;assert.equal(ext._openDesktopConsent(ext.desktop.request,'fictional',false),false);
 assert.equal(opened.destroyed,true);assert.equal(ext.desktop.active(),false);
});
