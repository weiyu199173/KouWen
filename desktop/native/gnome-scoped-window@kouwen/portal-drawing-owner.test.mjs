import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {createRequire} from 'node:module';
import {PortalDrawingOwner,APP_ID} from './portal-drawing-owner.mjs';
import {DrawingStore,prepare,paintScene} from './freefall-drawing.mjs';
const {createCanvas}=createRequire(import.meta.url)('@napi-rs/canvas');
const token='a'.repeat(32),second='b'.repeat(32),monitor=[10,20,100,100],size=[100,100],unit='app-gnome-'+APP_ID+'-4321.scope';
const peer=(p,over={})=>({peer:p,pid:42,uid:1000,shellUid:1000,managerPeer:':1.9',unitPath:'/org/freedesktop/systemd1/unit/app_2dKouWen',unit,appId:APP_ID,...over});
test('only actual app owner can create/keep exact source presentation lease',()=>{
 let id=peer(':1.2'),allowed=true,monitors=[monitor];const o=new PortalDrawingOwner({identify:()=>id,monitors:()=>monitors,allowed:()=>allowed});
 assert.equal(o.begin(':1.3',token,monitor,size),null);
 for(const bad of [{unit:'app-org.gnome.Terminal-42.scope'},{uid:1001},{pid:1},{appId:APP_ID+'Fake'},{unit:unit+'-fake'},{managerPeer:'org.freedesktop.systemd1'}]){id=peer(':1.2',bad);assert.equal(o.begin(':1.2',token,monitor,size),null);}
 id=peer(':1.2');monitors=[monitor,monitor];assert.equal(o.begin(':1.2',token,monitor,size),null);monitors=[monitor];
 const l=o.begin(':1.2',token,monitor,size);assert(l);assert.equal(o.state(l).kind,'app-drawing-only');assert.equal(o.current(l,':1.3',token),false);assert.equal(o.current(l,':1.2',second),false);
 assert(o.current(l,':1.2',token));id=peer(':1.2',{pid:43});assert.equal(o.current(l,':1.2',token),false);allowed=false;assert.equal(o.state(l),null);assert(o.retire(l));
});
test('actual extension PortalDraw RPC, original stroke star painted before ACK; wrong app, wrong source and peer loss rejected',()=>{
 const code=fs.readFileSync(new URL('./extension.js',import.meta.url),'utf8').replace(/^import .*;$/gm,'').replace('export default class KouWenScopedWindow','globalThis.KouWenScopedWindow=class KouWenScopedWindow');
 const layers=[],watchers=new Map(),canvas=createCanvas(100,100),ctx=canvas.getContext('2d');
 class V{constructor(sig,args){this.args=args;}}
 class Layer{constructor(opts){this.opts=opts;this.store=new DrawingStore();this.detached=false;layers.push(this);}
  ready(){return true;} draw(spec,src,ep,ttl,reply){const s=this.opts.readState();const item=s?.epoch===ep&&prepare(JSON.parse(JSON.stringify(spec)),Array.from(src),Array.from(s.monitor),[],10);if(!item||!this.store.apply(item,10))return reply(false);this.reply=reply;}
  paint(){ctx.clearRect(0,0,100,100);paintScene({path(p,stroke,fill,width,closed){ctx.beginPath();ctx.moveTo(...p[0]);for(const q of p.slice(1))ctx.lineTo(...q);if(closed)ctx.closePath();ctx.strokeStyle='yellow';ctx.lineWidth=width;ctx.stroke();},circle(){}},this.store,12);const a=ctx.getImageData(0,0,100,100).data;let n=0;for(let i=3;i<a.length;i+=4)if(a[i])n++;this.reply(n>0);return n;}
  destroy(){this.destroyed=true;this.store.clear();} clear(){this.store.clear();} finish(){this.detached=true;}}
 const box={Extension:class{},GLib:{Variant:V},Gio:{DBus:{session:{}},BusNameWatcherFlags:{NONE:0},bus_watch_name_on_connection:(_b,p,_f,_on,lost)=>{const n=watchers.size+1;watchers.set(n,lost);return n;},bus_unwatch_name:n=>watchers.delete(n)},Main:{uiGroup:{},layoutManager:{modalDialogGroup:{}}},ShellDrawing:Layer};
 vm.runInNewContext(code,box);const ext=new box.KouWenScopedWindow();ext._label=()=>{};ext.desktop=new Proxy({},{get(){throw Error('legacy product approval accessed');}});
 ext.portalDrawingOwner=new PortalDrawingOwner({identify:p=>peer(p,p===':1.2'?{}:{unit:'app-org.gnome.Terminal-43.scope'}),monitors:()=>[monitor],allowed:()=>true});
 const invoke=(method,args,p=':1.2')=>{const r={};ext[method](args,{get_sender:()=>p,return_value:v=>{r.value=v.args}});return r;};
 const begin=(t,p)=>invoke('PortalDrawBeginAsync',[t,monitor,size],p);
 assert.equal(begin(token,':1.3').value[0],false);const [ok,ep]=begin(token).value;assert(ok);
 const star=[[50,5],[58,35],[90,35],[64,54],[75,85],[50,66],[25,85],[36,54],[10,35],[42,35],[50,5]];
 const payload={token,epoch:ep,shape:'stroke',args:{pts:star,color:'yellow',width:3,keep:true},source:size,ttl:null};
 const submit=(d,p)=>invoke('PortalDrawSubmitAsync',[JSON.stringify(d)],p);
 assert.equal(submit(payload,':1.3').value[0],false);assert.equal(submit({...payload,source:[101,100]}).value[0],false);
 const r=submit(payload);assert.equal(r.value,undefined);const n=layers[0].paint();assert.ok(n>100&&n<7000,n);assert.equal(ctx.getImageData(0,0,1,1).data[3],0);assert.equal(ctx.getImageData(99,99,1,1).data[3],0);assert.equal(r.value[0],true);
 assert.equal(invoke('PortalDrawFinishAsync',[token,true],':1.3').value[0],false);assert.equal(invoke('PortalDrawFinishAsync',[token,true]).value[0],true);
 assert.equal(begin(second,':1.3').value[0],false);assert.equal(begin(second).value[0],true);assert(layers[0].destroyed);
 [...watchers.values()][0]();assert.equal(ext.portalDrawing,null);assert(layers[1].destroyed);
});
