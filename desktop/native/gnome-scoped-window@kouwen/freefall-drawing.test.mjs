import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {DrawingStore,prepare,paintScene,LIMITS} from './freefall-drawing.mjs';
const require=createRequire(import.meta.url);
const m=[0,0,640,360],source=[1280,720],a=(shape,args,masks=[],now=10)=>prepare({shape,args},source,m,masks,now);
test('original shapes and actual source coordinate scale, blocked real masks',()=>{
 const fixture={
  box:{x:80,y:80,w:220,h:100,label:'Save'},highlight:{x:400,y:80,w:160,h:80},circle:{x:700,y:120,r:60},
  ellipse:{x:850,y:70,w:180,h:100},line:{x1:70,y1:240,x2:250,y2:240},arrow:{x1:350,y1:240,x2:550,y2:300},
  stroke:{pts:[[650,230],[690,260],[750,220]]},step:{n:3,x:900,y:250,label:'Next'},
  label:{x:120,y:420,text:'Guide'},card:{x:400,y:400,text:'Original note'},text:{x:650,y:420,text:'Hint'},
  pen:{x:820,y:390,moves:[[30,20],[50,-20]]},marker:{x:940,y:410,moves:[[70,5],[45,0]]},
  answer:{x:70,y:500,text:'Original answer'}
 };
 for(const [shape,args] of Object.entries(fixture)){let item=a(shape,args);assert.ok(item,shape);assert.equal(item.shape,shape);}
 assert.deepEqual(a('box',{x:80,y:80,w:220,h:100}).bounds,[40,40,110,50]);
 assert.equal(a('box',{x:80,y:80,w:220,h:100},[[45,50,30,20]]),null);
 assert.equal(a('circle',{x:700,y:120,r:60,color:'#00000001'}),null);
 assert.equal(a('label',{x:50,y:50,text:'Enter your password'}),null);
 assert.equal(a('pen',{x:100,y:100,moves:[[5000,0]]}),null);
 assert.equal(a('box',{x:1270,y:80,w:100,h:10}),null);
});
test('original board limits, replace by id, erase region/id, clear, expire and keep',()=>{
 const s=new DrawingStore();
 for(let i=0;i<LIMITS.kept;i++)assert.ok(s.apply(a('circle',{x:200+i*30,y:110,r:10,keep:true,id:'k'+i}),10));
 assert.equal(s.apply(a('circle',{x:500,y:100,r:10,keep:true,id:'k9'}),10),false);
 assert.ok(s.apply(a('box',{x:100,y:100,w:100,h:50,keep:true,id:'k0'}),10));assert.equal(s.items.length,8);
 for(let i=0;i<40;i++)assert.ok(s.apply(a('line',{x1:50,y1:200+i,x2:300,y2:200+i}),10));
 assert.equal(s.items.length,24);
 s.expire(20);assert.equal(s.items.length,8);
 assert.ok(s.apply(a('erase',{id:'k0'}),20));assert.equal(s.items.length,7);
 assert.ok(s.apply(a('erase',{x:0,y:0,w:1280,h:720}),20));assert.equal(s.items.length,0);
 s.apply(a('circle',{x:400,y:100,r:20}),20);s.apply(a('clear',{},[],20),20);
 assert.equal(s.items.length,0);
});
test('actual transparent offscreen canvas renders SAME original paths, labels, alpha, erasing',()=>{
 const {createCanvas}=require('@napi-rs/canvas');
 const canvas=createCanvas(640,360),ctx=canvas.getContext('2d');
 const css=c=>'rgba('+c.slice(0,3).map(x=>Math.round(x*255)).join(',')+','+c[3]+')';
 const sink={
  path(points,stroke,fill,w,closed){ctx.beginPath();ctx.moveTo(...points[0]);for(const p of points.slice(1))ctx.lineTo(...p);
   if(closed)ctx.closePath();if(fill){ctx.fillStyle=css(fill);ctx.fill();}if(stroke){ctx.strokeStyle=css(stroke);ctx.lineWidth=w;ctx.lineJoin='round';ctx.lineCap='round';ctx.stroke();}},
  circle(p,r,fill,stroke,w){ctx.beginPath();ctx.arc(...p,r,0,2*Math.PI);ctx.fillStyle=css(fill);ctx.fill();ctx.strokeStyle=css(stroke);ctx.lineWidth=w;ctx.stroke();}
 };
 const s=new DrawingStore();s.apply(a('box',{x:100,y:100,w:200,h:100,color:'red',id:'box'}),10);
 s.apply(a('arrow',{x1:400,y1:300,x2:700,y2:300,color:'green'}),10);
 s.apply(a('marker',{x:900,y:500,moves:[[120,0]],color:'yellow'}),10);
 s.apply(a('step',{x:1050,y:100,n:3,label:'Next'}),10);
 const labels=paintScene(sink,s,11);
 for(const l of labels){ctx.fillStyle=css(l.color);if(l.kind!=='step')ctx.fillRect(...l.r);ctx.fillStyle='white';ctx.font='12px sans-serif';ctx.fillText(l.text,l.r[0]+4,l.r[1]+15);}
 const px=(x,y)=>Array.from(ctx.getImageData(x,y,1,1).data);
 assert.ok(px(100,50)[0]>200&&px(100,50)[3]>200);assert.equal(px(10,10)[3],0);
 assert.ok(px(480,250)[3]>40&&px(480,250)[3]<230);
 assert.ok(labels.some(l=>l.kind==='step'&&l.text==='3'));assert.ok(labels.some(l=>l.text==='Next'));
 let visible=0;for(let i=3,b=ctx.getImageData(0,0,640,360).data;i<b.length;i+=4)if(b[i])visible++;
 assert.ok(visible>1500&&visible<640*360/5,visible);
 s.apply(a('erase',{id:'box'},[],11),11);ctx.clearRect(0,0,640,360);paintScene(sink,s,12);assert.equal(px(100,50)[3],0);
 s.clear();ctx.clearRect(0,0,640,360);paintScene(sink,s,12);assert.equal(ctx.getImageData(480,250,1,1).data[3],0);
});

test('actual GNOME drawing RPC only same authorized current peer, no stale board or false display ACK',async()=>{
 const fs=await import('node:fs'),vm=await import('node:vm');
 const {DesktopMaskScope}=await import('./desktop-policy.mjs');
 const raw=fs.readFileSync(new URL('./extension.js',import.meta.url),'utf8');
 const source=raw.replace(/^import .*;$/gm,'').replace('export default class KouWenScopedWindow','globalThis.KouWenScopedWindow=class KouWenScopedWindow');
 let layers=[],signals=[];
 class Layer{constructor(opts){this.opts=opts;this.store={items:[{id:'actual-mark'}]};this.detached=false;layers.push(this)}
  ready(){return !this.destroyed} draw(spec,src,epoch,ttl,reply){this.call={spec,src,epoch,ttl};this.reply=reply}
  destroy(){this.destroyed=true} clear(){this.store.items=[]} finish(keep){assert.equal(keep,true);this.detached=true}}
 class Variant{constructor(sig,args){this.sig=sig;this.args=args}}
 const context={Extension:class{},GLib:{Variant},Gio:{DBus:{session:{emit_signal:(...args)=>signals.push(args)}}},
  Main:{uiGroup:{},layoutManager:{modalDialogGroup:{}}},ShellDrawing:Layer};
 vm.runInNewContext(source,context);const ext=new context.KouWenScopedWindow();ext._label=()=>{};
 const scene={monitor:[0,0,100,80],windows:[],chrome:[]};let tick=100;
 ext.desktop=new DesktopMaskScope(()=>++tick,()=>scene,()=>ext._dropDrawing());
 assert(ext.desktop.prepare(':1.2','A1B2C3',7));assert(ext.desktop.approve());
 const epoch=ext.desktop.state(':1.2').epoch,token='a'.repeat(32),token2='b'.repeat(32);
 const invoke=(method,args,peer=':1.2')=>{const r={value:undefined};ext[method](args,{get_sender:()=>peer,return_value:v=>{r.value=v.args[0]}});return r};
 const begin=(t,e=epoch,p=':1.2')=>invoke('DesktopDrawBeginAsync',[t,e],p).value;
 assert.equal(begin(token,epoch,':1.3'),false);assert.equal(begin(token,epoch+1),false);assert.equal(begin(token),true);assert.equal(begin(token2),false);
 const payload=JSON.stringify({token,epoch,shape:'box',args:{x:20,y:20,w:10,h:10},source:[100,80],ttl:null});
 assert.equal(invoke('DesktopDrawSubmitAsync',[payload],':1.3').value,false);
 const wrong=JSON.stringify({...JSON.parse(payload),token:token2});assert.equal(invoke('DesktopDrawSubmitAsync',[wrong]).value,false);
 const reply=invoke('DesktopDrawSubmitAsync',[payload]);assert.equal(reply.value,undefined);layers[0].reply(true);assert.equal(reply.value,true);
 ext._clearDrawingUser();assert.equal(signals.length,1);assert.equal(signals[0][0],':1.2');assert.equal(signals[0][3],'DesktopDrawCleared');
 assert.deepEqual(Array.from(signals[0][4].args[1]),['actual-mark']);
 assert.equal(invoke('DesktopDrawFinishAsync',[token,true],':1.3').value,false);
 assert.equal(invoke('DesktopDrawFinishAsync',[token,true]).value,true);assert.equal(begin(token2),true);assert.equal(layers[0].destroyed,true);
 assert(ext.desktop.stop(':1.2'));assert.equal(layers[1].destroyed,true);assert.equal(ext.drawing,null);
 assert.equal(invoke('DesktopDrawSubmitAsync',[payload]).value,false);
});
