(()=>{
const target=document.querySelector('#reference-canvas'),orb=document.querySelector('#summon');
if(!target||!orb)return;
const ctx=target.getContext('2d'), S=target.width, H=target.height;
const media=matchMedia('(prefers-reduced-motion: reduce)'), contrast=matchMedia('(forced-colors: active)');
const canv=(w,h)=>Object.assign(document.createElement('canvas'),{width:w,height:h});
const soft=(a,b,x)=>{let t=Math.max(0,Math.min(1,(x-a)/(b-a)));return t*t*(3-2*t)};
const read=(img,cx,cy,w,h)=>{const c=canv(w,h),g=c.getContext('2d',{willReadFrequently:true});g.drawImage(img,cx-w/2,cy-h/2,w,h,0,0,w,h);return[c,g,g.getImageData(0,0,w,h)];};
const bodies=[[296,320],[768,319],[1239,321],[297,769],[770,769],[1240,769],[297,1218],[777,1218],[1240,1219]];
const rings=[[287,376],[769,376],[1254,376],[286,796],[769,796],[1253,796],[286,1202],[770,1202],[1253,1203]];
const more=[[297,270],[767,270],[1245,270],[297,654],[767,654],[1245,654],[297,1023],[767,1023],[1245,1023],[297,1353],[767,1353],[1245,1353]];
const image=url=>new Promise((pass,fail)=>{const im=new Image();im.onload=()=>pass(im);im.onerror=fail;im.src=url});
function core(img,p){
 const [c,g,d]=read(img,...p,390,390), {data}=d, w=c.width, h=c.height;
 // Fit the top contour from the supplied plate. Keep every interior RGB pixel.
 const L=new Float32Array(h),R=new Float32Array(h);L.fill(w);R.fill(-1);
 for(let y=15;y<h-12;y++)for(let x=10;x<w-10;x++){
  const i=(y*w+x)*4; if(Math.max(data[i],data[i+1],data[i+2])<203){L[y]=Math.min(L[y],x);R[y]=x;}
 }
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const i=(y*w+x)*4;
  if(R[y]-L[y]<3){data[i+3]=0;continue;}
  const left=L[y]-1.4,right=R[y]+1.4;
  const outer=Math.hypot((x-195)/179,(y-194)/174);
  data[i+3]=255*soft(left-2,left+1,x)*(1-soft(right-1,right+2,x))*(1-soft(.991,1.008,outer));
 }
 g.putImageData(d,0,0);return c;
}
function ring(img,p,h){
 const [c,g,d]=read(img,...p,460,h),{data}=d;
 for(let y=0;y<h;y++)for(let x=0;x<460;x++){
  const i=(y*460+x)*4,r=data[i],gr=data[i+1],b=data[i+2];
  const gold=Math.max(r-b,(r+gr)*.5-b);
  const border=soft(0,16,x)*(1-soft(445,459,x))*soft(0,13,y)*(1-soft(h-15,h-1,y));
  const alpha=border*soft(12,77,gold);
  data[i+3]=Math.round(255*alpha);
  if(alpha>.025){data[i]=Math.min(255,r+19*(1-alpha));data[i+1]=gr;data[i+2]=Math.max(0,b-38*(1-alpha));}
 }
 g.putImageData(d,0,0);return c;
}
// In the source ellipse, hold the centerline while resampling across its
// width. A narrow band enlarges its inner hole and shrinks its outer edge.
const thicknessCache=new WeakMap();
function materialWidth(tile,width){
 const step=Math.round(width*18),q=step/18;
 let memo=thicknessCache.get(tile);if(!memo){memo=new Map();thicknessCache.set(tile,memo);}
 if(memo.has(step))return memo.get(step);
 const w=tile.width,h=tile.height,out=canv(w,h),g=out.getContext('2d');
 const source=tile.getContext('2d').getImageData(0,0,w,h).data,frame=g.createImageData(w,h),dst=frame.data;
 const ax=w*.455,ay=w*.235;
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const xd=x-w/2,yd=y-h/2;
  const rr=Math.hypot(xd/ax,yd/ay);
  if(rr<.03)continue;
  const rr0=.80+(rr-.80)/q, f=rr0/rr;
  const xx=w/2+xd*f,yy=h/2+yd*f,ix=Math.floor(xx),iy=Math.floor(yy);
  if(rr0<0||ix<0||ix>=w-1||iy<0||iy>=h-1)continue;
  const u=xx-ix,v=yy-iy, i=(y*w+x)*4,j=(iy*w+ix)*4;
  const offsets=[0,4,w*4,w*4+4], coeff=[(1-u)*(1-v),u*(1-v),(1-u)*v,u*v];
  let alpha=0,a=0,b=0,c=0;
  for(let k=0;k<4;k++){const at=j+offsets[k],wt=coeff[k]*source[at+3];alpha+=wt;a+=wt*source[at];b+=wt*source[at+1];c+=wt*source[at+2];}
  if(alpha>0){dst[i]=a/alpha;dst[i+1]=b/alpha;dst[i+2]=c/alpha;dst[i+3]=alpha;}
 }
 g.putImageData(frame,0,0);if(memo.size>=14)memo.delete(memo.keys().next().value);memo.set(step,out);return out;
}
const mode={
 calm:[0,0,1,.68],happy:[1,5,1.01,1],focused:[2,2,.99,.92],
 shy:[4,4,.99,.83],close:[4,7,1.04,.94],confused:[6,1,.97,.78],
 satisfied:[7,3,1,.79],busy:[8,8,1.03,.97],sleep:[7,0,.99,.48],
 listening:[1,4,1,.83],speaking:[4,5,1,.88],stopping:[2,2,1,.73],unconfirmed:[6,1,1,.67],error:[5,2,1,.85]
};
/* [time, body vertical offset, body X/Y stretch, ring stretch, ring brightness] */
const beats=Object.freeze({
 calm:{ms:3400,repeat:true,keys:[[0,0,1,1,1,.94],[.5,-2,1,1,1.01,1],[1,0,1,1,1,.94]]},
 happy:{ms:650,keys:[[0,0,1,1,1,.87],[.16,1,1.04,.94,.98,.96],[.38,-10,.98,1.04,1.02,1],[.68,-2,1.02,.99,1.01,.97],[1,0,1,1,1,1]]},
 focused:{ms:510,keys:[[0,0,1,1,1.04,.92],[.45,-2,.99,1.015,.96,.98],[1,0,1,1,1,1]]},
 shy:{ms:480,keys:[[0,0,1,1,1,.83],[.38,3,1.025,.96,.98,.91],[1,0,1,1,1,1]]},
 close:{ms:610,keys:[[0,0,1,1,.97,.91],[.6,-4,1.025,1.025,1.035,1],[1,0,1,1,1,1]]},
 confused:{ms:640,keys:[[0,0,1,1,1,.90],[.33,-3,1.015,1.03,1.01,1],[.72,1,.99,.985,.99,.91],[1,0,1,1,1,1]]},
 satisfied:{ms:560,keys:[[0,0,1,1,1,.94],[.45,2,1.025,.972,.985,.81],[1,0,1,1,1,1]]},
 busy:{ms:1280,repeat:true,keys:[[0,0,1,1,.965,.91],[.30,-2,1,1,1.022,1],[.64,1,1,.99,1.035,.96],[1,0,1,1,.965,.91]]},
 sleep:{ms:500,keys:[[0,0,1,1,1,.7],[1,0,1,1,1,.7]]},
 listening:{ms:950,repeat:true,keys:[[0,0,1,1,.98,.87],[.52,-1,1,1,1.015,1],[1,0,1,1,.98,.87]]},
 speaking:{ms:680,repeat:true,keys:[[0,0,1,1,.99,.92],[.42,-1,1.01,1.015,1.02,1],[1,0,1,1,.99,.92]]},
 stopping:{ms:320,keys:[[0,0,1,1,1.03,1],[1,0,1,1,.98,.78]]},
 unconfirmed:{ms:500,keys:[[0,0,1,1,.99,.95],[.4,1,1,.99,.98,.91],[1,0,1,1,1,.92]]},
 error:{ms:490,keys:[[0,0,1,1,1,1],[.25,3,1.04,.94,.99,.84],[.5,-4,.98,1.035,1.025,.94],[.78,1,1.012,.982,1,1],[1,0,1,1,1,1]]},
 dragging:{ms:260,keys:[[0,0,1,1,1,1],[.52,0,1.075,.94,1.024,.97],[1,0,1.055,.965,1.012,.98]]},
 snap:{ms:480,keys:[[0,0,1.055,.965,1.012,1],[.22,2,.978,1.045,.99,.94],[.52,-2,1.021,.985,1.006,1],[1,0,1,1,1,1]]},
 return:{ms:510,keys:[[0,0,.985,1.04,.98,.96],[.4,-5,1.015,1.02,1.012,1],[.7,2,1.02,.977,1,.97],[1,0,1,1,1,1]]}
});
function sampleBeat(name,elapsed,reduce){
 const b=beats[name]||beats.calm;
 if(reduce)return [0,1,1,1,1];
 const t=b.repeat?(elapsed%b.ms)/b.ms:Math.min(1,Math.max(0,elapsed/b.ms));
 const i=b.keys.findIndex(x=>x[0]>=t);
 if(i<=0)return b.keys[0].slice(1);
 const l=b.keys[i-1],r=b.keys[i],q=soft(0,1,(t-l[0])/(r[0]-l[0]));
 return l.slice(1).map((x,j)=>x+(r[j+1]-x)*q);
}

/* Reference action plate; approximate screen-space measurements.
 * [angle clockwise (deg), x/y offset, length, projected width, body tilt].
 * Per-state front/back compositing uses the same transform, not the orb's tilt. */
const planes=Object.freeze({
 calm:[-15,0,13,.98,.86,0],
 close:[-25,6,11,1,.81,-4],
 focused:[-20,2,12,.99,.82,-2],
 shy:[19,-9,14,.98,.82,5],
 dragging:[17,7,15,.99,.87,7],
 snap:[-63,-2,1,.77,1.12,-4],
 return:[-69,0,1,.77,1.10,-4],
 tuck:[-29,2,13,.96,.70,-6],
 happy:[-5,1,16,1.01,.87,0],
 satisfied:[-5,0,12,.98,.86,0],
 error:[1,0,15,.97,.83,0],
 busy:[-53,0,0,.77,1.12,-1],
 sleep:[-14,0,12,.98,.80,0],
 listening:[-12,0,13,1,.85,0],
 speaking:[-13,0,13,1,.85,0],
 stopping:[0,0,15,.96,.83,0],
 unconfirmed:[-6,1,14,.96,.84,0],
 confused:[-9,0,14,.98,.83,0],
});
function orbitPlane(action,ms,reduced){
 const final=planes[action]||planes.calm, v=final.slice();
 if(reduced)return final;
 if(action==='happy'){
  v[0]=-5-10*soft(.30,.88,ms/650);v[2]=16-3*soft(.25,.98,ms/650);
 }
 if(action==='close')v[0]+=(Math.cos(ms/280)-1)*2.35;
 if(action==='error')v[0]+=Math.sin(ms/60)*3.5*(1-soft(70,450,ms));
 if(action==='return'||action==='snap'){
   let t=soft(170,520,ms);for(let i=0;i<v.length;i++)v[i]+=t*(planes.calm[i]-v[i]);
 }
 if(action==='tuck'){
   let t=soft(320,600,ms);for(let i=0;i<v.length;i++)v[i]+=t*(planes.calm[i]-v[i]);
 }
 return v;
}

/* Half-width profile of the source material; separate from angle/depth.
 * Curves explicitly permit the band to expand while the solid material fades. */
const ringProfiles=Object.freeze({
 calm:[.88,.68,1],close:[.78,.8,1.01],focused:[.76,.87,1.03],
 shy:[.72,.61,1.04],dragging:[1.04,.78,1.04],snap:[.62,.77,1],
 return:[.60,.78,1],tuck:[.68,.62,.95],happy:[1.03,.89,1.03],
 satisfied:[.92,.86,1],error:[.95,.89,1.015],busy:[.73,.95,1.04],
 sleep:[.76,.34,.96],listening:[.86,.77,1],speaking:[.92,.83,1.03],
 stopping:[.76,.65,.99],unconfirmed:[.91,.62,1],confused:[.86,.67,1.01]
});
function ringProfile(action,ms,reduced){
 const [w,o,r]=ringProfiles[action]||ringProfiles.calm;
 if(reduced)return [w,o,r];
 const pulse=(1-Math.cos(ms/(action==='calm'?750:175)))/2;
 if(action==='busy')return [w+.18*pulse,o-.22*pulse,r+.060*pulse];
 if(action==='calm')return [w+.11*pulse,o+.14*pulse,r+.031*pulse];
 if(action==='return'||action==='snap'){let t=soft(160,530,ms);return [w+(.88-w)*t,o+(.68-o)*t,r+.075*(1-t)];}
 if(action==='dragging'){let t=soft(0,300,ms);return [w+.17*t,o-.19*t,r+.043*t];}
 if(action==='happy'||action==='error'||action==='tuck'){
   let impulse=Math.sin(Math.PI*Math.max(0,Math.min(1,ms/540)));
   return [w+.11*impulse,o-.15*impulse,r+.052*impulse];
 }
 return [w,o,r];
}

// The original gold disk, not a new status object or a sound meter.
// The slow breathing standby has lower energy. The awake ring widens and
// brightens smoothly, with two reserved static levels in reduced motion.
function voiceRingMaterial(attention,ms,reduced){
 const pulse=period=>reduced ? .5 :(1-Math.cos(ms/period*2*Math.PI))/2;
 if(attention==='standby'){const q=pulse(5400);return [.92,.53+.15*q];}
 if(attention==='listening'){const q=pulse(1900);return [1.12+.10*q,1.50+.28*q];}
 return [1,1];
}

/* Local eye motion; samples the user's source face, draws no replacement
   lid, pupil, outline, or particle. Geometry outside the eye patches is unchanged. */
const eyeBoxes=[
 [[116,173,48,45],[239,181,51,43]],[[121,122,62,63],[251,173,51,37]],
 [[124,184,52,47],[250,190,53,47]],[[111,174,48,44],[234,183,48,43]],
 [[121,127,61,66],[252,178,49,38]],[[122,178,49,45],[252,190,49,45]],
 [[116,119,62,64],[248,174,41,38]],[[126,158,54,39],[251,176,42,38]],
 [[115,132,60,65],[252,178,50,40]]
];
const faceMemo=new WeakMap();
const unit=(a,b,n)=>Math.max(a,Math.min(b,n));
const blink=(t,at,close,open)=>t<at||t>=at+close+open?0:
  t<at+close?soft(at,at+close,t):1-soft(at+close,at+close+open,t);
function eyesFor(pose,t,clock,gx,gy,reduce){
 if(reduce||pose==='sleep')return [1,1,0,0,0,0];
 const natural=blink(clock%5100,3250,62,119);
 let l=1-.78*natural,r=1-.83*natural,lb=0,rb=0;
 if(pose==='focused'){const s=soft(20,240,t);l=.83+.17*(1-s);r=.74+.26*(1-s);lb=2.8*s;rb=4*s;gx*=.25;gy*=.25;}
 if(pose==='close'||pose==='shy'){
   const glance=soft(12,120,t);gx*=glance;gy*=glance;
   const wink=blink(t,170,66,132);
   r*=1-.31*wink;l*=1-.10*wink;rb=-2.5*glance;lb=-1.2*glance;
 }
 if(pose==='happy'){
   const open=soft(5,90,t)*(1-soft(290,540,t));
   l=1+.18*open-.32*blink(t,420,65,130);
   r=.98-.42*open;lb=-6*open;rb=-3.3*open;
 }
 if(pose==='satisfied'){
   const s=soft(0,225,t);l=1-.18*s;r=1-.12*s;lb=1.8*s;rb=1.2*s;
 }
 if(pose==='confused'||pose==='unconfirmed'){
   const s=soft(30,180,t)*(1-.4*soft(530,780,t));l=1+.17*s;r=1-.15*s;lb=-5.5*s;rb=3*s;gx*=.18;gy*=.18;
 }
 if(pose==='listening'||pose==='speaking'){
   const s=soft(0,160,t);l=1+.105*s;r=1+.07*s;lb=-2.2*s;rb=-1.4*s;
 }
 if(pose==='error'||pose==='stopping'){
   const s=soft(0,90,t)*(1-soft(280,510,t));l=1-.17*s;r=1-.21*s;lb=3*s;rb=4*s;gx=0;gy=0;
 }
 return [l,r,gx,gy,lb,rb];
}
function faceArt(tile,index,eyes){
 const key=eyes.map((v,i)=>i<2?Math.round(v*24):Math.round(v)).join(':');
 let m=faceMemo.get(tile);
 if(!m){m={base:tile.getContext('2d').getImageData(0,0,tile.width,tile.height).data,cache:new Map()};faceMemo.set(tile,m);}
 if(key==='24:24:0:0:0:0')return tile;
 if(m.cache.has(key))return m.cache.get(key);
 const w=tile.width,h=tile.height,src=m.base;
 const out=canv(w,h),g=out.getContext('2d');g.drawImage(tile,0,0);
 const [il,ir,lookx,looky,lb,rb]=key.split(':').map(Number);
 eyeBoxes[index].forEach(([cx,cy,rx,ry],eye)=>{
  const x0=Math.floor(cx-rx),y0=Math.floor(cy-ry),nx=2*rx+1,ny=2*ry+1;
  const patch=g.createImageData(nx,ny),dst=patch.data;
  const ap=Math.max(.25,(eye?ir:il)/24),brow=eye?rb:lb;
  for(let v=0;v<ny;v++)for(let u=0;u<nx;u++){
   const x=x0+u,y=y0+v,dx=x-cx,dy=y-cy;
   const influence=1-soft(.42,1,Math.hypot(dx/rx,dy/ry));
   const wB=1-soft(-14,14,dy),sx=unit(0,w-1.001,x-lookx*influence),sy=unit(0,h-1.001,y+dy*(1/ap-1)*influence-looky*influence-brow*wB*influence);
   const ix=Math.floor(sx),iy=Math.floor(sy),a=sx-ix,b=sy-iy,j=(iy*w+ix)*4,k=(v*nx+u)*4;
   for(let ch=0;ch<4;ch++){
    const i=j+ch;dst[k+ch]=(src[i]*(1-a)+src[i+4]*a)*(1-b)+(src[i+w*4]*(1-a)+src[i+w*4+4]*a)*b;
   }
  }
  g.putImageData(patch,x0,y0);
 });
 if(m.cache.size>=14)m.cache.delete(m.cache.keys().next().value);
 m.cache.set(key,out);return out;
}

/* Normalized time, L/R aperture, visual gaze offset X/Y, L/R brow offset.
 * All poses sample the approved source art; timing/curvature are independent. */
const eyeTracks=Object.freeze({
 idlebreath:[[0,1,1,0,0,0,0],[.24,.97,1,0,.6,.5,0],[.42,.44,.38,0,.3,1.8,1.9],[.51,1,1,0,0,0,0],[1,1,1,0,0,0,0]],
 survey:[[0,1,1,-2,-.4,0,0],[.26,1.10,.88,3,-1.5,-4,1],[.58,.95,.83,-4,.4,1,-2],[1,1,1,0,0,0,0]],
 jumpStart:[[0,.90,.89,0,1.1,1.8,2],[.32,1.17,1.11,0,-2.5,-4,-3],[.68,1.04,.93,0,-.8,-1,0],[1,1,1,0,0,0,0]],
 jumpLand:[[0,1,1,0,-.4,0,0],[.28,.69,.72,0,2,4,3],[.56,1.06,.94,0,-.6,-2,1],[1,1,1,0,0,0,0]],
 pull:[[0,1.05,.98,-1,0,-2,0],[.35,.86,.77,4,.4,2,4],[.69,.76,.93,4,.7,3,1],[1,.91,.89,2,0,1,2]],
 yieldAway:[[0,1.05,.93,-1,-.5,-2,0],[.29,.81,.48,-5,1.1,2,5],[.55,.89,.72,-3,.7,1,3],[1,1,.94,0,0,0,1]],
 foldAway:[[0,1,1,0,0,0,0],[.31,.91,.80,1.5,1.8,2,3],[.63,.54,.52,.6,2.4,4,4],[1,.68,.72,0,1.1,2,2]],
 magnetHome:[[0,.88,.95,-4,1,2,1],[.30,1.13,1.05,4,-.5,-4,-2],[.62,.82,.88,.6,.3,3,2],[1,1,1,0,0,0,0]],
 verified:[[0,1.02,.97,0,-.5,-1,0],[.21,1.19,.82,1,-1.3,-5,-3],[.55,.92,.60,0,.5,-1,3],[1,1.02,.81,0,0,0,1]],
 errorHit:[[0,1.02,1,0,0,0,1],[.20,1.20,1.17,0,-2,-5,-4],[.42,.68,.55,0,1.8,5,7],[1,.91,.80,0,0,1,3]],
 errorSettle:[[0,.79,.67,-2,.6,4,5],[.23,.91,.59,2,1.1,1,4],[.48,.76,.84,-1,.2,3,2],[1,.99,.92,0,0,0,1]],
 loadingArc:[[0,.78,.77,0,1.6,2,2],[.26,.88,.69,-1.4,.4,0,3],[.60,.73,.87,1.4,1.1,3,0],[1,.78,.77,0,1.6,2,2]],
 lowSleep:[[0,1,1,0,0,0,0],[.39,.98,.99,0,.8,0,0],[.72,.94,.96,0,1.7,.3,.3],[1,.94,.96,0,1.7,.3,.3]],
 executePanel:[[0,1.02,.96,-1.5,0,-1,0],[.22,.95,.81,3,-1.6,1,3],[.60,.84,.72,2,-.3,3,5],[1,.83,.74,2,0,3,4]]
});
function sceneEyes(slot,p,gx,gy,reduce){
 const points=eyeTracks[slot];
 if(!points||reduce)return [1,1,0,0,0,0];
 const i=points.findIndex(q=>q[0]>=p),right=points[i<0?points.length-1:i],left=points[Math.max(0,(i<0?points.length-1:i)-1)];
 const q=right===left?1:soft(left[0],right[0],p);
 const v=left.slice(1).map((a,k)=>a+(right[k+1]-a)*q);
 if(['idlebreath','survey','pull','yieldAway'].includes(slot)){
   v[2]=unit(-8,8,v[2]+gx*.75);
   v[3]=unit(-5,5,v[3]+gy*.62);
 }
 return v;
}

/* Order matches the supplied board: four across top, four middle, five
   across bottom, then the right "执行动作" panel. No command authority. */
const storyboard=Object.freeze([
 ['idlebreath','待机呼吸','calm',1600,0,0,2,-15,-14,.99,.95,'shadow'],
 ['survey','旋转观察','close',880,-4,7,3,-15,-26,1.02,.91,'sweep'],
 ['jumpStart','弹跳反馈 · 离地','happy',720,0,0,23,-5,-4,1.03,.95,'ripple'],
 ['jumpLand','弹跳反馈 · 落定','happy',710,0,0,6,-15,-14,.98,.89,'land'],
 ['pull','拖拽移动','close',850,-13,13,5,8,18,1.07,.91,'trail'],
 ['yieldAway','躲避避让','shy',720,0,16,5,5,20,1.03,.84,'trail'],
 ['foldAway','收起待机','calm',650,0,5,3,-18,-31,.86,.81,'shadow'],
 ['magnetHome','吸附归位','calm',790,15,0,3,-68,-15,.79,.84,'magnet'],
 ['verified','成功确认','happy',850,0,0,6,-2,-1,.98,.96,'check'],
 ['errorHit','错误回弹 · 警示','error',690,0,3,4,2,-1,1,.92,'warn'],
 ['errorSettle','错误回弹 · 余震','unconfirmed',800,5,0,7,4,0,.97,.85,'settle'],
 ['loadingArc','加载处理','busy',1050,0,0,3,-54,-43,.77,.98,'arc'],
 ['lowSleep','休眠低功耗','sleep',680,0,0,0,-15,-15,.96,.35,'sleep'],
 ['executePanel','执行动作','focused',880,-6,8,7,-14,-24,1.01,.89,'panel']
]);
const byAction=Object.fromEntries(storyboard.map(q=>[q[0],q]));
function sceneRig(scene,ms,reduced){
 const [id,title,face,dur,x0,x1,lift,a0,a1,scale,alpha,fx]=scene;
 let p=reduced?1:unit(0,1,ms/dur);
 if(!reduced && ['idlebreath','loadingArc'].includes(id))p=(ms%dur)/dur;
 const e=soft(0,1,p), impulse=Math.sin(Math.PI*p);
 let y=-lift*impulse, xx=x0+(x1-x0)*e, stretch=1, squeeze=1;
 if(id==='jumpStart'){y=-23*Math.pow(Math.sin(Math.PI*p),1.35);stretch=1+.075*(1-soft(.11,.35,p))*p*3.7;squeeze=1+.032*impulse;}
 if(id==='jumpLand'){let v=Math.sin(p*Math.PI*2.0)*(1-p);stretch=1+.16*v;squeeze=1-.13*v;y=4*v;}
 if(id==='pull'){stretch=1+.12*soft(.09,.52,p);squeeze=1-.07*soft(.09,.56,p);}
 if(id==='yieldAway'){stretch=1-.055*impulse;squeeze=1+.065*impulse;}
 if(id==='foldAway'){stretch=1-.09*e;squeeze=1-.08*e;}
 if(id==='magnetHome'){stretch=1+.11*Math.sin(p*Math.PI*2)*(1-p);squeeze=1-.08*Math.sin(p*Math.PI*2)*(1-p);}
 if(id==='errorHit'||id==='errorSettle'){xx+=Math.sin(p*Math.PI*(id==='errorHit'?3:5))*(1-p)*(id==='errorHit'?10:5);stretch=1+.07*impulse;squeeze=1-.05*impulse;}
 return {p,y,xx,stretch,squeeze,angle:a0+(a1-a0)*e,scale,alpha:id==='lowSleep'?(.72-(.72-alpha)*e):alpha,fx,impulse};
}
function referenceEffect(ctx,shape,rig,front,neutral){
 if(!rig)return;
 const {p,fx,impulse}=rig;
 function stamp(x,y,w,h,a,ang=0){
   ctx.save();ctx.translate(x,y);ctx.rotate(ang);ctx.globalAlpha=a;ctx.drawImage(shape,-w/2,-h/2,w,h);ctx.restore();
 }
 if(!front){
  ctx.save();
  const ry=12+Math.abs(rig.y)*.22;
  ctx.translate(0,112);
  ctx.scale(1,ry/64);
  const grad=ctx.createRadialGradient(0,0,4,0,0,64);
  grad.addColorStop(0,'rgba(40,34,31,.17)');grad.addColorStop(1,'rgba(40,34,31,0)');
  ctx.fillStyle=grad;ctx.fillRect(-65,-65,130,130);ctx.restore();
  if(!neutral && fx==='ripple')stamp(0,108,112+68*p,23+10*p,.72*(1-p),0);
  if(!neutral && fx==='land')stamp(0,110,128+18*p,18,.23*impulse,0);
  if(!neutral && fx==='trail')stamp(-rig.xx*.8,17,248,82,.12*impulse,rig.angle*Math.PI/180);
  if(!neutral && fx==='sweep')stamp(0,0,298,195,.22*impulse,(rig.angle-17)*Math.PI/180);
  if(!neutral && fx==='magnet')stamp(0,0,262,189,.52*(1-p),-1.06);
  if(!neutral && fx==='arc')stamp(0,0,256,192,.45+.26*impulse,-1.12+p*.58);
  if(!neutral && fx==='panel')stamp(0,85,165,26,.33*impulse,-.11);
 }
 if(front && ['check','warn','settle'].includes(fx)){
  ctx.save();ctx.translate(106,-65);
  ctx.globalAlpha=fx==='settle'?.55+.25*(1-p):.9;
  ctx.strokeStyle='#b87919';ctx.fillStyle='#dcad57';ctx.lineWidth=4;ctx.lineCap='round';ctx.lineJoin='round';
  if(fx==='check'){ctx.beginPath();ctx.moveTo(-11,0);ctx.lineTo(-3,9);ctx.lineTo(14,-10);ctx.stroke();}
  else {ctx.beginPath();ctx.moveTo(0,-11);ctx.lineTo(0,3);ctx.stroke();ctx.beginPath();ctx.arc(0,10,2.9,0,2*Math.PI);ctx.fill();}
  ctx.restore();
 }
}

let voiceAttention='',attentionStart=0;
let bank, raf=0, idleTimer=0, pageAway=false, shown='', active='', start=0, changed=0, tuckUntil=0, observedDrag="", dragBegan=0, gazeX=0,gazeY=0,gazeWantX=0,gazeWantY=0,reviewStart=0,reviewSeen='', bounce=-1, errorStart=-1;
const setOrbData=(key,value)=>{if(orb.dataset[key]!==value)orb.dataset[key]=value;};
function cancelPaint(){
 if(idleTimer)clearTimeout(idleTimer);
 if(raf)cancelAnimationFrame(raf);
 idleTimer=raf=0;
}
function requestPaint(){
 if(document.body.dataset.renderer==='horizon')return;
 if(!pageAway&&!document.hidden&&!raf)raf=requestAnimationFrame(paint);
}
function paint(t){
 raf=0;
 // The final VIS renderer owns this canvas. The sprite bank must not
 // paint over it or clear its pose.
 if(document.body.dataset.renderer==='horizon')return;
 if(pageAway||document.hidden)return;
 const requested='', prior=orb.dataset.visualPose, picked=null;
 const taskPhase=document.body.dataset.phase;
 const attention=['idle','done','listening'].includes(taskPhase)?document.body.dataset.voiceAttention:'';
 if(attention!==voiceAttention){voiceAttention=attention;attentionStart=t;}
 const key=picked?picked[2]:attention==='standby'?'calm':attention==='listening'?'listening':prior, state=mode[key],motion=!(media.matches||document.body.dataset.appearanceReduce==='true');
 if(!bank||!state||contrast.matches||document.body.dataset.positioned==='true'){
   target.hidden=true;delete orb.dataset.referencePose;return;
 }
 const [bodyIdx,ringIdx,scale,amp]=state, [body, rings, variants]=bank;
 const drag=orb.dataset.drag||'';
 if(drag!==observedDrag){observedDrag=drag;dragBegan=t;}
 const moveAllowed=['calm','close','shy'].includes(key)||key==='listening'&&attention==='listening';
 const dragging=moveAllowed&&(drag==='dragging'||(['snap','return'].includes(drag)&&t-dragBegan<560));
 const action=moveAllowed&&t<tuckUntil?'tuck':dragging?drag:key;
 if(requested!==reviewSeen){reviewSeen=requested;reviewStart=t;}
 const receipt=document.querySelector('#detail')?.dataset.verifiedResult==='true';
 if(taskPhase==='error'&&errorStart<0)errorStart=t;
 else if(taskPhase!=='error')errorStart=-1;
 const sinceClick=bounce<0?Infinity:t-bounce;
 const runtimeMap={dragging:'pull',return:'magnetHome',snap:'magnetHome',tuck:'foldAway',shy:'yieldAway',close:'survey',busy:'loadingArc',sleep:'lowSleep',focused:'executePanel',error:'errorHit',unconfirmed:'errorSettle',calm:'idlebreath'};
  const ambient=['calm','close','shy'].includes(action);
 const clickStage=ambient&&sinceClick<1050&&motion?(sinceClick<580?'jumpStart':'jumpLand'):'';
 const errorStage=errorStart>=0&&t-errorStart>=680?'errorSettle':'';
 const slot=picked||byAction[clickStage||errorStage||runtimeMap[action]]||(taskPhase==='done'&&receipt?byAction.verified:null);
 const sceneMS=picked?t-reviewStart:clickStage?(clickStage==='jumpStart'?sinceClick:sinceClick-580):
  errorStage?t-errorStart-680:t-start;
 const rig=slot?sceneRig(slot,sceneMS,!motion):null;
 if(orb.dataset.reviewResolved!==(slot?.[0]||''))orb.dataset.reviewResolved=slot?.[0]||'';
 if(rig)setOrbData('scenePosition',rig.p.toFixed(3));
 if(active!==action){active=action;start=t;}
 if(shown!==key){shown=key;changed=t;}
 const elapsed=t-start;
 const [bodyY,stretchX,stretchY,ringW,ringGlow]=sampleBeat(action,elapsed,!motion);
 const shape=rings[ringIdx];
 const motionReadout=document.querySelector('#appearance-motion-curve');
 if(motionReadout && (motionReadout.dataset.action!==action || motionReadout.dataset.still!==String(!motion))){
  motionReadout.dataset.action=action;motionReadout.dataset.still=String(!motion);
  const beat=beats[action]||beats.calm,points=[];
  for(let j=0;j<=30;j++){
    const y=sampleBeat(action,j/30*(beat.ms-.01),!motion)[0];
    points.push((10+j*6)+','+Math.max(4,Math.min(39,23+y*1.5)).toFixed(2));
  }
  motionReadout.querySelector('polyline').setAttribute('points',points.join(' '));
 }
 const glow=Number(document.body.dataset.appearanceIntensity||100)/100;
 const [baseDegrees,offsetX,offsetY,length,depth,bodyTilt]=orbitPlane(action,elapsed,!motion);
 const degrees=rig?.angle??baseDegrees;
 setOrbData('orbitAngle',degrees.toFixed(1));
 setOrbData('orbitOffset',offsetY.toFixed(1));
 // Replace the source face on a single blink beat, never blend double eyes.
 const tween=t-changed;
 const follows=document.body.dataset.appearanceFollow!=='false' && motion &&
  ['calm','close','shy','listening'].includes(key);
 gazeX+=( (follows?gazeWantX:0)-gazeX)*.21;gazeY+=( (follows?gazeWantY:0)-gazeY)*.21;
  const eye=slot?sceneEyes(slot[0],rig.p,gazeX,gazeY,!motion):eyesFor(key,tween,t,gazeX,gazeY,!motion);
 setOrbData('eyeTrack',slot?.[0]||key);
 setOrbData('eyeVector',eye.map(v=>v.toFixed(3)).join(','));
 const faceIndex=bodyIdx;
 const face=faceArt(body[faceIndex],faceIndex,eye);
 setOrbData('eyeOpen',eye.slice(0,2).map(x=>x.toFixed(2)).join(','));
 setOrbData('eyeGaze',eye.slice(2,4).map(x=>x.toFixed(1)).join(','));
 if(orb.dataset.referenceAction!==action)orb.dataset.referenceAction=action;
 const phase=Math.min(...eye.slice(0,2))<.58?'blink':'settled';
 if(orb.dataset.referenceFace!==phase)orb.dataset.referenceFace=phase;
 ctx.clearRect(0,0,S,H);
 ctx.save();ctx.translate(S/2+(rig?.xx??0),H*.46);ctx.scale(scale,scale);
 const [baseWidth,materialAlpha,radius]=ringProfile(action,elapsed,!motion);
 const [attentionWidth,attentionAlpha]=voiceRingMaterial(!dragging&&action===key?attention:'',t-attentionStart,!motion);
 const width=baseWidth*attentionWidth;
 const sourceArt=(action==='busy'||action==='return'||action==='snap')?variants[10]:shape;
 const third=materialWidth(sourceArt,width);
 const pw=344*ringW*length*radius*(rig?.scale??1);
 const ph=pw*third.height/third.width*(action==='busy'||action==='return'||action==='snap'?depth*1.27:depth);
 const opacity=Math.min(1,amp*ringGlow*(rig?.alpha??materialAlpha)*(Number.isFinite(glow)?glow:1)*attentionAlpha);
 setOrbData('orbitThickness',width.toFixed(3));
 setOrbData('orbitAlpha',opacity.toFixed(3));
 setOrbData('orbitDiameter',pw.toFixed(2));
 function ringDraw(front){
   ctx.save();ctx.globalAlpha=opacity;ctx.translate(offsetX,offsetY+bodyY*.45);ctx.rotate(degrees*Math.PI/180);
   ctx.beginPath();
   if(front){
      ctx.moveTo(-pw/2,-2);
      ctx.bezierCurveTo(-pw*.27,-1,-pw*.27,ph*.22,0,ph*.22);
      ctx.bezierCurveTo(pw*.27,ph*.22,pw*.27,-1,pw/2,-2);
      ctx.lineTo(pw/2,ph/2+3);ctx.lineTo(-pw/2,ph/2+3);ctx.closePath();
   }else ctx.rect(-pw/2,-ph/2-3,pw,ph+6);
   ctx.clip();ctx.drawImage(third,-pw/2,-ph/2,pw,ph);ctx.restore();
 }
 referenceEffect(ctx,third,rig,false,!motion);ringDraw(false);
 ctx.save();ctx.translate(0,rig?.y??bodyY);ctx.rotate(bodyTilt*Math.PI/180);ctx.scale(stretchX*(rig?.stretch??1),stretchY*(rig?.squeeze??1));
 ctx.drawImage(face,-105,-105,210,210);ctx.restore();
 ringDraw(true);referenceEffect(ctx,third,rig,true,!motion);ctx.restore();
 if(target.hidden)target.hidden=false;
 setOrbData('referencePose',key);
 if(motion&&!document.hidden&&(key!=='sleep'||(picked?t-reviewStart:t-start)<700)){
   // Keep the approved pixels and wall-clock curves. Only settled calm
   // standby uses fewer actual wakeups; interaction and voice stay full-rate.
   const quiet=(taskPhase==='idle'||attention==='standby')&&action==='calm'&&!dragging&&!clickStage&&elapsed>=700;
   if(quiet)idleTimer=setTimeout(()=>{idleTimer=0;requestPaint();},40);
   else requestPaint();
 }
}
function wake(){
 if(pageAway||document.hidden){cancelPaint();return;}
 if(idleTimer){clearTimeout(idleTimer);idleTimer=0;}
 requestPaint();
}
const sized=imageRef=>{const out=canv(imageRef.naturalWidth,imageRef.naturalHeight);out.getContext('2d').drawImage(imageRef,0,0);return out};
const family=(stub,indices)=>Promise.all(indices.map(i=>image(stub+'-'+i+'.webp').then(sized)));
const order=[0,1,2,3,4,5,6,7,8];
Promise.all([family('face',order),family('disk',order),family('wave',[10])]).then(([body,disc,extra])=>{
 bank=[body,disc,Array.from({length:12},()=>extra[0])];wake();
}).catch(()=>{target.hidden=true});
for(const [node,attrs] of [[orb,['data-visual-pose','data-drag']],[document.body,['data-appearance-intensity','data-positioned','data-appearance-reduce','data-voice-attention','data-phase']]])
 new MutationObserver(wake).observe(node,{attributes:true,attributeFilter:attrs});
for(const m of [media,contrast])m.addEventListener('change',wake);
document.addEventListener('visibilitychange',wake);
window.addEventListener('pagehide',()=>{pageAway=true;cancelPaint();});
window.addEventListener('pageshow',()=>{pageAway=false;wake();});
 orb.addEventListener('click',e=>{
   if(!e.isTrusted||e.defaultPrevented||document.body.dataset.positioned==='true')return;
   if(document.body.dataset.phase==='idle'&&!orb.dataset.reviewAction){
     bounce=performance.now();wake();
   }
 });
})();
