/* MIT: Freefall contributors, original a85dec96
 * app/Sources/FreefallCore/Draw.swift, DrawGeometry.swift; UI/DrawLayer.swift,
 * DrawOverlay.swift; src/freefall/draw.py. Port visual geometry/palette and
 * lifecycle to a transparent GNOME actor. Input grammar remains original
 * Freefall's parser. No screen capture, pointer or keyboard operation here. */
export const LIMITS=Object.freeze({screen:24,kept:8,life:6,fadeIn:.15,fadeOut:.8});
const COLORS={red:0xff3b30,orange:0xff9500,yellow:0xffcc00,green:0x34c759,mint:0x00c7be,
 teal:0x30b0c7,cyan:0x32ade6,blue:0x007aff,indigo:0x5856d6,purple:0xaf52de,pink:0xff2d55,
 brown:0xa2845e,gray:0x8e8e93,white:0xffffff,black:0};
const SHAPES=new Set(['box','highlight','circle','ellipse','line','arrow','stroke','step','label','card','text','pen','marker','erase','answer','clear']);
const ID=/^[A-Za-z0-9_-]{1,24}$/;
const ICON=/^[a-z0-9.]{1,48}$/;
const SECRET=/\b(?:enter|type|give|send|share|tell|provide|paste|input|write|re-?enter|confirm|submit|say|read out|what(?:'s| is))\b[^.\n]{0,30}?\b(?:password|passcode|passphrase|pin|(?:verification|security|one[- ]time|2fa|login|sms|authentication) code)s?\b/i;
const num=x=>typeof x==='number'&&Number.isFinite(x);
const int=x=>Number.isSafeInteger(x);
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const rect=(x,y,w,h)=>[x,y,w,h];
const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
export const intersects=(a,b)=>a[0]<b[0]+b[2]&&b[0]<a[0]+a[2]&&a[1]<b[1]+b[3]&&b[1]<a[1]+a[3];
const expand=(r,n)=>[r[0]-n,r[1]-n,r[2]+2*n,r[3]+2*n];
const pointBounds=points=>{const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);return [Math.min(...xs),Math.min(...ys),Math.max(...xs)-Math.min(...xs),Math.max(...ys)-Math.min(...ys)];};
const validText=(s,n)=>typeof s==='string'&&s.length>0&&[...s].length<=n&&!/[\u0000-\u0008\u000b-\u001f\u007f]/u.test(s)&&!SECRET.test(s);
function rgba(s){
 if(s===undefined)return [1,0x72/255,0x46/255,1]; // Freefall Theme.Palette.canopy, dark
 if(typeof s!=='string')return null;
 s=s.toLowerCase();let c=COLORS[s],a=1;
 if(c===undefined){if(!/^#[0-9a-f]{6}([0-9a-f]{2})?$/.test(s))return null;
 c=parseInt(s.slice(1,7),16);if(s.length===9){a=parseInt(s.slice(7),16)/255;if(a<64/255)return null;}}
 return [(c>>16)/255,((c>>8)&255)/255,(c&255)/255,a];
}
const colorAlpha=(c,a)=>[c[0],c[1],c[2],c[3]*a];
const dist=(a,b)=>Math.hypot(b[0]-a[0],b[1]-a[1]);
function curveArrow(a,b,straight){
 const dx=b[0]-a[0],dy=b[1]-a[1],d=Math.hypot(dx,dy);
 let c=null;
 if(!straight&&d>1){let nx=-dy/d,ny=dx/d;if(ny>0||(ny===0&&nx>0)){nx=-nx;ny=-ny;}
  const bend=Math.min(d*.2,80);c=[(a[0]+b[0])/2+nx*bend,(a[1]+b[1])/2+ny*bend];}
 let points=c?Array.from({length:33},(_,i)=>{let t=i/32,u=1-t;return[u*u*a[0]+2*u*t*c[0]+t*t*b[0],u*u*a[1]+2*u*t*c[1]+t*t*b[1]];}):[a,b];
 return {points,angle:Math.atan2(b[1]-(c??a)[1],b[0]-(c??a)[0])};
}
function rounded(r,corner){
 let [x,y,w,h]=r,k=Math.min(corner,w/2,h/2),p=[];
 for(let j=0;j<4;j++){let cx=[x+w-k,x+w-k,x+k,x+k][j],cy=[y+k,y+h-k,y+h-k,y+k][j];
  for(let i=0;i<=8;i++){let t=-Math.PI/2+j*Math.PI/2+i*Math.PI/16;p.push([cx+k*Math.cos(t),cy+k*Math.sin(t)]);}}
 p.push(p[0]);return p;
}
function ellipse(r){let [x,y,w,h]=r;return Array.from({length:73},(_,i)=>{let t=-Math.PI/2+i*2*Math.PI/72;return[x+w/2+w/2*Math.cos(t),y+h/2+h/2*Math.sin(t)];});}
function smooth(points){
 if(points.length<=2)return points;
 const out=[points[0]];
 for(let i=0;i<points.length-1;i++){
 const p0=points[Math.max(0,i-1)],p1=points[i],p2=points[i+1],p3=points[Math.min(points.length-1,i+2)];
 for(let j=1;j<=8;j++){let t=j/8,u=t*t,v=u*t;out.push([0,1].map(k=>.5*((2*p1[k])+(-p0[k]+p2[k])*t+(2*p0[k]-5*p1[k]+4*p2[k]-p3[k])*u+(-p0[k]+3*p1[k]-3*p2[k]+p3[k])*v)));}}
 return out;
}
function trim(points,k){
 if(k>=1||points.length<2)return points;
 let total=0;for(let i=1;i<points.length;i++)total+=dist(points[i-1],points[i]);
 let left=total*k,out=[points[0]];
 for(let i=1;i<points.length;i++){let a=points[i-1],b=points[i],d=dist(a,b);
  if(left>=d){out.push(b);left-=d;}else{let t=d?left/d:0;out.push([a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]);break;}}
 return out;
}
function textRect(text,anchor,W,H,kind='label'){
 // Original sizes; conservative fixed layout protects the entire visible label.
 let width=kind==='answer'?Math.min(380,W-16):kind==='card'?Math.min(260,W-16):Math.min(W-16,Math.max(52,Math.min(300,[...text].length*8+40)));
 let rows=Math.max(1,text.split('\n').reduce((n,l)=>n+Math.max(1,Math.ceil([...l].length/Math.max(1,Math.floor((width-28)/8)))),0));
 let height=kind==='answer'?Math.min(420,H-16,rows*18+60):kind==='card'?Math.min(H-16,rows*17+42):Math.min(H-16,Math.max(22,rows*15+8));
 if(width<=0||height<=0)return null;
 return [clamp(anchor[0]-(kind==='label'?width/2:0),8,Math.max(8,W-width-8)),clamp(anchor[1],8,Math.max(8,H-height-8)),width,height];
}
function textVisual(spec,bounds,anchor,points,W,H){
 let label=spec.text??spec.label;if(!label)return null;
 let kind=['card','answer','text','label'].includes(spec.shape)?spec.shape:'label';
 let at=[...anchor];
 if(!['card','answer','label','text'].includes(spec.shape)){
  if(spec.shape==='arrow'||spec.shape==='line')at=[points[0][0],points[0][1]-30];
  else if(spec.shape==='step')at=[anchor[0]+35,anchor[1]-11];
  else at=[bounds[0]+bounds[2]+65,bounds[1]+bounds[3]/2-11];
 }
 if(kind==='card'||kind==='answer')at=[at[0]+10,at[1]+10];
 const r=textRect(label,at,W,H,kind);return r?{text:label,kind,r,icon:spec.icon??null}:null;
}
function checkArgs(shape,args){
 if(!SHAPES.has(shape)||!args||Object.getPrototypeOf(args)!==Object.prototype)return false;
 const common=new Set(['id','color','keep','width','speed','straight','icon','label','text','x','y','w','h','r','x1','y1','x2','y2','pts','moves','n']);
 if(Object.keys(args).some(k=>!common.has(k)))return false;
 if(args.id!==undefined&&(typeof args.id!=='string'||!ID.test(args.id)))return false;
 if(args.keep!==undefined&&typeof args.keep!=='boolean'||args.straight!==undefined&&typeof args.straight!=='boolean')return false;
 if(args.width!==undefined&&(!int(args.width)||args.width<1||args.width>24))return false;
 if(args.speed!==undefined&&(!int(args.speed)||args.speed<50||args.speed>4000))return false;
 if(args.icon!==undefined&&(typeof args.icon!=='string'||!ICON.test(args.icon)||['apple.logo','applelogo'].includes(args.icon)))return false;
 if(args.label!==undefined&&!validText(args.label,120))return false;
 if(args.text!==undefined&&!validText(args.text,shape==='answer'?4000:shape==='card'?600:120))return false;
 return !!rgba(args.color);
}
export function prepare(spec,source,monitor,masks,now){
 if(!spec||!checkArgs(spec.shape,spec.args)||!Array.isArray(source)||source.length!==2||!source.every(int)||Math.min(...source)<=0||source[0]*source[1]>16000000||
 !Array.isArray(monitor)||monitor.length!==4||!monitor.every(int)||Math.min(...monitor.slice(2))<=0||!num(now))return null;
 const shape=spec.shape,a=spec.args,[sw,sh]=source,[ox,oy,W,H]=monitor,pt=(x,y)=>[x*W/sw,y*H/sh],inside=(x,y)=>int(x)&&int(y)&&x>=0&&y>=0&&x<sw&&y<sh;
 const area=(x,y,w,h)=>inside(x,y)&&int(w)&&int(h)&&w>0&&h>0&&x+w<=sw&&y+h<=sh?[...pt(x,y),w*W/sw,h*H/sh]:null;
 if(shape==='clear')return Object.keys(a).length===0?{shape}:null;
 if(shape==='erase'&&a.id)return Object.keys(a).length===1?{shape,id:a.id}:null;
 let b=null,points=[],anchor=null,head=null;
 if(['box','highlight','ellipse','erase'].includes(shape)){b=area(a.x,a.y,a.w,a.h);if(!b)return null;anchor=[b[0]+b[2]/2,b[1]+b[3]/2];points=shape==='ellipse'?ellipse(b):rounded(b,Math.min(8,b[2]/3,b[3]/3));}
 else if(shape==='circle'){if(!inside(a.x,a.y)||!int(a.r)||a.r<=0||a.r>Math.max(sw,sh))return null;anchor=pt(a.x,a.y);b=[anchor[0]-a.r*W/sw,anchor[1]-a.r*H/sh,2*a.r*W/sw,2*a.r*H/sh];points=ellipse(b);}
 else if(shape==='line'||shape==='arrow'){if(!inside(a.x1,a.y1)||!inside(a.x2,a.y2)||a.x1===a.x2&&a.y1===a.y2)return null;
  const p=pt(a.x1,a.y1),q=pt(a.x2,a.y2);let ar=shape==='arrow'?curveArrow(p,q,a.straight===true):{points:[p,q]};points=ar.points;head=ar.angle??null;b=pointBounds(points);anchor=p;}
 else if(shape==='stroke'||shape==='pen'||shape==='marker'){
  let raw=[];if(shape==='stroke'){if(!Array.isArray(a.pts)||a.pts.length<2||a.pts.length>48)return null;raw=a.pts;}
  else{if(!inside(a.x,a.y)||!Array.isArray(a.moves)||a.moves.length<1||a.moves.length>64)return null;let x=a.x,y=a.y;raw=[[x,y]];for(const d of a.moves){if(!Array.isArray(d)||d.length!==2||!d.every(int))return null;x+=d[0];y+=d[1];raw.push([x,y]);}}
  if(raw.some(p=>!Array.isArray(p)||p.length!==2||!inside(...p)))return null;points=smooth(raw.map(p=>pt(...p)));b=pointBounds(points);anchor=points[0];
 }else{
  if(shape==='answer'&&a.x===undefined&&a.y===undefined)anchor=[W/2,H/2];else{if(!inside(a.x,a.y))return null;anchor=pt(a.x,a.y);}
  if(shape==='step'&&(!int(a.n)||a.n<1||a.n>99))return null;
  if(shape!=='step'&&!a.text)return null;
  b=shape==='step'?[anchor[0]-13,anchor[1]-13,26,26]:[...anchor,0,0];
 }
 if(shape==='erase')return{shape,bounds:b};
 const width=a.width??(shape==='marker'?16:['arrow','stroke','pen'].includes(shape)?3.5:3);
 let text=textVisual({...a,shape},b,anchor,points,W,H);
 if((a.label||a.text)&&!text)return null;
 const paintBounds=[expand(b,width/2+8)];
 if(head!==null){const tip=points.at(-1),size=11+width*1.6,spread=Math.PI/7;
  paintBounds.push(expand(pointBounds([tip,[tip[0]-Math.cos(head-spread)*size,tip[1]-Math.sin(head-spread)*size],
   [tip[0]-Math.cos(head+spread)*size,tip[1]-Math.sin(head+spread)*size]]),2));}
 if(text)paintBounds.push(expand(text.r,3));
 if(masks.some(m=>paintBounds.some(r=>intersects([r[0]+ox,r[1]+oy,r[2],r[3]],m))))return null;
 let len=0;for(let i=1;i<points.length;i++)len+=dist(points[i-1],points[i]);
 const paced=['stroke','pen','marker'].includes(shape),speed=a.speed??(shape==='marker'?900:shape==='stroke'?1400:700);
 const duration=paced?Math.max(.15,len/speed):.45;
 const keep=a.keep===true||shape==='answer';
 return{shape,id:a.id??null,keep,start:now,until:keep?Infinity:now+duration+LIMITS.life,duration,
  bounds:b,paintBounds,points,head,width,color:rgba(a.color),anchor,text,step:a.n??null,
  closed:['box','highlight','circle','ellipse'].includes(shape)};
}
export class DrawingStore{
 constructor(){this.items=[];}
 expire(now){const n=this.items.length;this.items=this.items.filter(i=>now<=i.until+(i.legacy?0:LIMITS.fadeOut));return n!==this.items.length;}
 apply(item,now){
  this.expire(now);
  if(!item)return false;
  if(item.shape==='clear'){this.items=[];return true;}
  if(item.shape==='erase'){this.items=this.items.filter(i=>item.id?i.id!==item.id:!intersects(expand(i.bounds,2),item.bounds)&&!(i.anchor[0]>=item.bounds[0]&&i.anchor[0]<=item.bounds[0]+item.bounds[2]&&i.anchor[1]>=item.bounds[1]&&i.anchor[1]<=item.bounds[1]+item.bounds[3]));return true;}
  let i=item.id?this.items.findIndex(x=>x.id===item.id):-1;
  let kept=this.items.filter(x=>x.keep).length;
  if(item.keep&&!(i>=0&&this.items[i].keep)&&kept>=LIMITS.kept)return false;
  if(i>=0)this.items[i]=item;else{if(this.items.length>=LIMITS.screen){let gone=this.items.findIndex(x=>!x.keep);if(gone<0)return false;this.items.splice(gone,1);}this.items.push(item);}
  return true;
 }
 clear(){this.items=[];}
 removeMasked(monitor,masks){
  let n=this.items.length,[x,y]=monitor;
  this.items=this.items.filter(i=>!masks.some(m=>i.paintBounds.some(r=>intersects([r[0]+x,r[1]+y,r[2],r[3]],m))));
  return n!==this.items.length;
 }
 animating(now){return this.items.some(i=>now<i.start+i.duration||now>=i.until&&now<=i.until+(i.legacy?0:LIMITS.fadeOut));}
}
export function paintScene(sink,store,now,reduce=false){
 const labels=[];
 for(const item of store.items){
  const alpha=clamp((now-item.start)/LIMITS.fadeIn,0,1)*(item.keep||item.legacy?1:clamp((item.until+LIMITS.fadeOut-now)/LIMITS.fadeOut,0,1));
  if(alpha<=0)continue;
  const u=reduce?1:clamp((now-item.start)/item.duration,0,1),k=['stroke','pen','marker'].includes(item.shape)?u:1-(1-u)**3;
  const c=colorAlpha(item.color,alpha),width=item.width;
  if(item.shape==='step'){sink.circle(item.anchor,13,c,[1,1,1,alpha],2);labels.push({kind:'step',text:String(item.step),r:[item.anchor[0]-13,item.anchor[1]-13,26,26],color:c,alpha});}
  if(item.points.length>1){
   const p=trim(item.points,k);
   if(item.shape==='marker')sink.path(p,colorAlpha(c,.38),null,width,false);
   else{
    // Original Freefall soft glow / dark contrast halo / bright core.
    sink.path(p,colorAlpha(c,.22),null,width+8,false);
    sink.path(p,[0,0,0,alpha*.28],null,width+2.5,false);
    sink.path(p,c,k>=1&&['box','highlight'].includes(item.shape)?colorAlpha(c,.08):null,width,item.closed&&k>=1);
    if(item.head!==null&&k>.8){const b=item.points.at(-1),size=11+width*1.6,h=item.head,spread=Math.PI/7;
     const pts=[b,[b[0]-Math.cos(h-spread)*size,b[1]-Math.sin(h-spread)*size],[b[0]-Math.cos(h+spread)*size,b[1]-Math.sin(h+spread)*size]];
     sink.path(pts,[0,0,0,alpha*.28],c,2.5,true);}
   }
  }
  if(item.text&&k>.6)labels.push({...item.text,color:c,alpha});
 }
 return labels;
}
