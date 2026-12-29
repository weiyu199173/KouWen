/* KouWen optical rig. Units GM/c². Radiance and motion are art directed. */
(function(root){
'use strict';
const {sin,cos,exp,atan2,sqrt,PI,max,min,abs,floor}=Math;
const clamp=(x,a=0,b=1)=>max(a,min(x,b)), bell=x=>exp(-x*x);
const smooth=x=>(x=clamp(x),x*x*(3-2*x));
let table,gas;
const K=408;
function init(){
 if(table)return;
 table=new Float32Array(1841*K);
 // Integrate u'' = 3u²-u, u = 1/r, one row per impact parameter.
 for(let i=1;i<=1840;i++){
  let u=0,v=100/i;
  for(let j=1;j<K;j++){
   v+=.008*u*(3*u-1);u+=.016*v;v+=.008*u*(3*u-1);
   if(u<=0||u>=.5)break;
   table[i*K+j]=u;
  }
 }
 gas=new Float32Array(512*512);
 const random=(x,y)=>{let n=Math.imul(x,1597334677)+Math.imul(y,3812015801);n=Math.imul(n^(n>>>16),2246822519);n=Math.imul(n^(n>>>13),3266489917);return ((n^(n>>>16))>>>0)/4294967296};
 function noise(x,y){
  const i=floor(x),j=floor(y),s=smooth(x-i),t=smooth(y-j);
  return (1-t)*((1-s)*random(i,j)+s*random(i+1,j))+t*((1-s)*random(i,j+1)+s*random(i+1,j+1));
 }
 for(let j=0;j<512;j++)for(let i=0;i<512;i++){
  let a=i*PI/256,r=5.45+j*10.16/512;
  const rad=r+.11*sin(3*a+1.9*r)+.18*sin(2*a-r*.65)+.035*sin(9*a+2*r);
  let flux=0;
  for(let n=1;n<=8;n*=2)flux+=noise(n*rad*4,n*(cos(a)*3+sin(a)*2+rad*.52))/n;
  const cloud=noise(cos(a)*3+r*.64,sin(a)*3-r*.54);
  gas[j*512+i]=(.35+cloud*.85)*(.23+.8*flux*flux)*smooth((r-5.45)*1.45)*smooth((15.6-r)/5.6)*(6.8/r)**2.55;
 }
}
function sample(b,a){
 const i=floor(b),j=floor(a),s=b-i,t=a-j,k=i*K+j;
 return (1-s)*((1-t)*table[k]+t*table[k+1])+s*((1-t)*table[k+K]+t*table[k+K+1]);
}
// label, group, elevation, roll, orbital speed, exposure, size, duration, next
const clips={
 flip:['纵向翻转','翻转',.084,-.15,3.4,1.06,1,2.9,'idle'],
 barrel:['轴向翻滚','翻转',.084,-.15,3.1,1.06,1,2.55,'idle'],
 tumble:['复合翻转','翻转',.084,-.15,3.8,1.08,1,3.8,'idle'],
 arrive:['出现','陪伴',.09,-.15,.44,1,1,1.2,'idle'],
 idle:['待命','陪伴',.084,-.15,.064,1,1],
 near:['靠近','陪伴',.132,-.08,.17,1.12,1.025],
 tap:['轻触','陪伴',.076,-.15,.43,1.1,1,.86,'idle'],
 rest:['休眠','陪伴',.032,-.025,0,.54,.84],
 wake:['唤醒','陪伴',.12,-.17,.57,1.18,1,1.15,'idle'],
 listen:['聆听','对话',.196,-.045,.25,1.17,1.035],
 speak:['回应','对话',.112,-.145,.39,1.02,1],
 rethink:['改口','对话',.061,.19,-.36,1,1,.95,'listen'],
 unsure:['需要澄清','对话',.16,.24,.094,.96,.98],
 mute:['静音','对话',.035,-.03,0,.69,.93],
 think:['思考','任务',.125,-.32,.94,1.05,.97],
 act:['执行','任务',.052,-.24,1.24,1.18,1.02],
 verify:['核验','任务',.214,.025,.46,1.14,.99],
 approve:['等待授权','任务',.154,0,0,1,1],
 done:['已核验','任务',.093,-.15,.24,1,1,1.55,'idle'],
 notice:['提醒','任务',.126,-.17,.29,1,1,2.1,'idle'],
 stop:['停止中','中断',.026,0,0,.86,.955],
 hold:['待回执','中断',.06,0,0,.74,.93],
 fail:['未完成','中断',.073,.25,.015,.82,.96],
 lift:['拖起','空间',.17,-.28,.18,1.12,.94],
 land:['落定','空间',.084,-.15,.14,1,1,.93,'idle'],
 yield:['让位','空间',.04,-.36,.12,.78,.8],
 hide:['收起','空间',.028,0,0,.6,.78,.95,'rest']
};
class Rig{
 constructor(key='idle'){init();this.key=key;this.age=0;this.angle=.15;this.p=clips[key].slice(2,7);this.input={};this.base=[0,0];}
 set(key){if(!Object.hasOwn(clips,key))throw Error('Unknown pose '+key);this.key=key;this.age=0;
  this.base=[0,1].map(i=>2*PI*Math.round((this.p[i]-clips[key][2+i])/(2*PI)));
 }
 step(dt,still=false){
  const key=this.key,C=clips[key],input=this.input;
  this.age+=dt;const t=this.age,k=C[7]?clamp(t/C[7]):0;
  let [a,r,v,e,s]=C.slice(2,7),y=0,wave=0,tint=0;
  const turn=2*PI*smooth(k),range=input.range??1;
  const impulse=sin(k*PI),beat=sin(t*3.7),voice=clamp(input.level??(.38+.23*sin(9*t)+.18*sin(t*17.2)+.13*cos(6*t)));
  if(!still)switch(key){
   case 'flip':a+=turn;r+=.29*sin(turn);break;
   case 'barrel':r-=turn;a+=.57*impulse;break;
   case 'tumble':a-=turn;r+=turn+.52*sin(turn);break;
   case 'idle':a+=.092*sin(t*1.34);r+=.18*sin(.94*t);break;
   case 'arrive': s*=.64+.36*smooth(k*1.38);r-=1.37*(1-k)**3;a+=.97*impulse;wave=k;break;
   case 'near':r+=1.4*(input.x||0);a+=1.22*(input.y||0);break;
   case 'tap':a+=.68*impulse;r-=.62*sin(2*PI*k);s+=.056*sin(PI*2*k)*impulse;wave=k;break;
   case 'wake':a+=1.17*impulse;r-=.84*sin(PI*2*k);e+=.32*impulse;wave=k;break;
   case 'listen':a+=.22*voice;e+=voice*.47;r+=.23*beat;break;
   case 'speak':e+=.86*voice;a+=.4*voice;r+=.29*sin(t*2.6);wave=t%1;break;
   case 'rethink':r+=1.48*impulse;a-=.84*impulse;s-=.1*impulse;break;
   case 'unsure':r+=.39*sin(t*1.92);a+=.26*sin(t*2);break;
   case 'think':a+=.94*sin(t*2.3);r+=.88*sin(t*1.68);break;
   case 'act':e+=.07*sin(6*t);r+=t*1.96;a+=.39*sin(2.4*t);break;
   case 'verify':a+=1.26*sin(t*1.82);r+=.58*sin(t*2.1);wave=t/1.85%1;break;
   case 'approve':e+=.06*sin(t*2);break;
   case 'done':a+=.91*impulse;r+=.75*sin(k*2*PI);wave=k;e+=.66*bell((k-.24)/.17);s+=.05*impulse;break;
   case 'notice':wave=k*2%1;y=-.033*sin(k*PI*2)**2;break;
   case 'fail':r+=.12*exp(-4*t)*sin(15*t);break;
   case 'lift':r+=clamp(input.dx||0,-1.8,1.8);a+=clamp(input.dy||0,-1.5,1.5);break;
   case 'land':s+=.055*sin(10*k)*exp(-2*k);y=.025*impulse;break;
   case 'hide':s-=.13*impulse;break;
  }
  if(key==='fail')tint=1;if(key==='approve'||key==='hold')tint=.5;
  if(!still){
   a=C[2]+(a-C[2])*range;r=C[3]+(r-C[3])*range;
   a+=this.base[0];r+=this.base[1];
  }
  if(v!==0)v=Math.sign(v)*(C[1]==='翻转'?abs(v):.68+abs(v)*3.1);
  const damp=still?1:1-exp(-dt*(key==='stop'?26:key==='idle'?5:C[1]==='翻转'?24:11));
  const targets=[a,r,v,e,s];for(let i=0;i<5;i++)this.p[i]=still?targets[i]:this.p[i]+damp*(targets[i]-this.p[i]);
  if(!still&&key!=='stop'&&key!=='hold')this.angle+=this.p[2]*dt*(input.flow??1);
  const inc=this.p[0]+(still?0:input.pitch||0),roll=this.p[1]+(still?0:input.roll||0);
  return {inc,roll,time:this.angle,exposure:this.p[3]*(input.gain??1),size:this.p[4],y,wave,tint}
 }
}
// Analytic disc-plane intersection at phi and phi+pi; the narrow critical
// curve is resolved separately so it survives downsampling in the dock.
function render(w,h,p,out=new Uint8ClampedArray(w*h*4),palette="black"){
 init();out.fill(0);
 const tilt=sin(p.inc),ca=cos(p.inc),sa=abs(tilt),sign=tilt<0?-1:1;
 // Fit the projected disc in the transparent 5:4 surface, including face-on views.
 const vertical=sqrt(1-(ca*cos(p.roll))**2);
 const scale=38/(w*min(p.size,1.048-.227*smooth((vertical-.42)/.55)));
 const C=cos(p.roll)*scale,S=sin(p.roll)*scale;
 // Blend the two photosphere surfaces at grazing incidence.
 const thick=max(.034,sa),cross=sa<.034,blend=.5+.5*smooth(sa/.034);
 const horizon=ca*ca,coolGrade=palette==="white"||palette==="silver";
 for(let j=0;j<h;j++)for(let i=0;i<w;i++){
  const u=i+.5-w*.5,v=j+.5-h*(.5+p.y),x=u*C+v*S,y=v*C-u*S,b2=x*x+y*y;
  if(b2>307)continue;
  const b=sqrt(b2)+1e-7,q=abs(b-5.196);

  let sum=0,heat=0;
  for(let face=0;face<=(cross?1:0);face++){
   const Y=(face?-sign:sign)*y,phi=atan2(thick*b,ca*Y);
   let energy=0,temperature=0;
   for(let k=1;k>=0;k--){
   if(k===1&&b<5.19)continue;
   const a=phi+k*PI,r=1/sample(b*100,a*62.5);
   if(!(r>=5.45&&r<15.59)||b<5.16&&a>Math.asin(min(1,b/5.45))+.01)continue;
   // The disc-plane basis stays finite at both poles. Keep shear bounded.
   const az=atan2(x*thick,Y)+k*PI+p.time+.43*sin(p.time*.86+r*.42);
   const col=az*256/PI,row=(r-5.45)*50.39,I=floor(col),J=floor(row)*512,f=col-I,g=row-floor(row);
   const a0=J+(I&511),a1=J+((I+1)&511);
   const plasma=((1-f)*gas[a0]+f*gas[a1])*(1-g)+((1-f)*gas[a0+512]+f*gas[a1+512])*g;
   const beam=1-.48*ca*x/r,flux=plasma*beam*beam*beam*(k?1.06:1.59);
   const trans=1-.92*smooth((r-5.45)*1.5)*smooth((15.6-r)/5.6);
   energy=energy*trans+flux;temperature=temperature*trans+flux*clamp(.55+ca*x*.07);
   }
   const weight=face?1-blend:blend;
   sum+=weight*energy;heat+=weight*temperature;
  }
  const halo=(.097*bell(q/.41)+.056*bell(q/1.21)+.61*bell(q/max(.05,scale*.61)))*(.85-.46*ca*x/b);
  const pulse=p.wave?.28*sin(PI*p.wave)*bell((b-5.3-p.wave*6)/.27):0;
  const light=(sum+halo+pulse+.078*horizon*exp(-abs(y)*1.6-abs(x)*.12)*smooth((16-b)/7))*p.exposure;
  const alpha=smooth((17.45-b)/2.25)*max(clamp((6.4-b)*.91),clamp(light*6+.26*horizon*bell(y/2)*bell(x/10)));
  if(alpha<.002)continue;
  const f=heat/(sum+.00001),id=(j*w+i)*4,gain=255/max(alpha,.003);
  out[id]=gain*(1-exp(-light*(1.16+.47*f+.46*p.tint)*1.48));
  out[id+1]=gain*(1-exp(-light*(1.15-.23*f-.23*p.tint)*1.48));
  out[id+2]=gain*(1-exp(-light*(1.14-.53*f-.29*p.tint)*1.48));
  const rawBrightness=coolGrade?(out[id]+out[id+1]+out[id+2])/765:0;
  // The original ray trace has already selected the visible foreground
  // disc (including rays crossing the projected horizon). Only tint the
  // uncovered interior; radial colour must never overpaint its radiance.
  // Weak glancing samples blend smoothly instead of cutting a hard edge.
  const interiorVisibility=palette==="black"?1:1-smooth(sum/.08);
  // Ice-blue white hole: re-grade the same optical samples, never invert
  // highlights into black. The horizon stays luminous pearl; deep blue
  // shadows, cobalt midtones and ice-blue/white highlights define the disc.
  if(palette==="white"){
    const lv=(out[id]*.2126+out[id+1]*.7152+out[id+2]*.0722)/255;
    let R,G,B,t;
    if(lv<.28){
      t=smooth(lv/.28);R=32+6*t;G=57+63*t;B=85+130*t;
    }else if(lv<.64){
      t=smooth((lv-.28)/.36);R=38+77*t;G=120+80*t;B=215+27*t;
    }else{
      t=smooth((lv-.64)/.36);R=115+131*t;G=200+51*t;B=242+13*t;
    }
    // Across the luminous interior let pearl shade toward silver-blue
    // near its rim, with the unchanged disc resolving the dark contour.
    const core=(1-smooth((b-4.55)/.85))*interiorVisibility,shade=smooth(b/5.2);
    out[id]=R*(1-core)+(249-28*shade)*core;
    out[id+1]=G*(1-core)+(252-16*shade)*core;
    out[id+2]=B*(1-core)+(255-5*shade)*core;
  }
  // Silver-blue comparison: desaturated steel shadows, silver-blue
  // disc and cool white interior. The ice-blue and black modes are unchanged.
  if(palette==="silver"){
    const lv=(out[id]*.2126+out[id+1]*.7152+out[id+2]*.0722)/255;
    let R,G,B,t;
    if(lv<.28){
      t=smooth(lv/.28);R=61+53*t;G=82+59*t;B=103+65*t;
    }else if(lv<.64){
      t=smooth((lv-.28)/.36);R=114+70*t;G=141+67*t;B=168+57*t;
    }else{
      t=smooth((lv-.64)/.36);R=184+64*t;G=208+43*t;B=225+30*t;
    }
    const core=(1-smooth((b-4.55)/.85))*interiorVisibility,shade=smooth(b/5.2);
    out[id]=R*(1-core)+(246-30*shade)*core;
    out[id+1]=G*(1-core)+(248-20*shade)*core;
    out[id+2]=B*(1-core)+(251-10*shade)*core;
  }
  // Eternal Inferno: the same optical intensity drives obsidian shadows,
  // crimson plasma, molten red-orange and sparse white-hot highlights.
  // It is a distinct colour grade, not another geometry or a colour filter.
  if(palette==="inferno"){
    const lv=(out[id]*.2126+out[id+1]*.7152+out[id+2]*.0722)/255;
    let R,G,B,t;
    if(lv<.22){
      t=smooth(lv/.22);R=17+109*t;G=2+6*t;B=6+18*t;
    }else if(lv<.58){
      t=smooth((lv-.22)/.36);R=126+104*t;G=8+22*t;B=24-17*t;
    }else if(lv<.84){
      t=smooth((lv-.58)/.26);R=230+25*t;G=30+88*t;B=7+20*t;
    }else{
      t=smooth((lv-.84)/.16);R=255;G=118+110*t;B=27+141*t;
    }
    const core=(1-smooth((b-4.48)/.77))*interiorVisibility,shade=smooth(b/5.2);
    out[id]=R*(1-core)+(6+20*shade)*core;
    out[id+1]=G*(1-core)+(2+shade)*core;
    out[id+2]=B*(1-core)+(4+5*shade)*core;
  }
  // At grazing incidence the real projected disc gets very thin. Preserve
  // its optical energy and the transparent carrier; only deepen the cool
  // colour grade where that actual disc has energy, never draw a fixed line.
  if(coolGrade){
    const side=(1-smooth(sa/.26))*smooth(sum/.12)*smooth((b-4.9)/.65)*.62*(1-smooth((rawBrightness-.72)/.16)*smooth(sa/.075));
    if(side>0){
      const ice=palette==="white",R=ice?27:52,G=ice?65:75,B=ice?129:103;
      out[id]=out[id]*(1-side)+R*side;
      out[id+1]=out[id+1]*(1-side)+G*side;
      out[id+2]=out[id+2]*(1-side)+B*side;
    }
  }
  out[id+3]=255*alpha;
 }
 return out;
}
// Compose the already projected native clip with the existing DSH lane.
// No task state is created here. Invalid/absent native data leaves DSH alone.
function selectNativeMotion(clip,active,dsh){
 if(!Object.hasOwn(clips,clip))return null;
 const busy=['listening','waiting','thinking','acting','stopping','approving','verifying','clarifying'].includes(dsh);
 // A real current native operation is never subordinated to a stale DSH
 // snapshot (especially 'uncertain'); DSH's own controls remain unchanged.
 if(active)return clip;
 if(busy||dsh==='complete'||dsh==='failed')return null;
 return clip;
}
// Only the existing trusted owner calls this display-only packet adapter.
function applyNativeMotion(body,packet){
 if(!body?.dataset||!packet||typeof packet.active!=='boolean')return false;
 if(packet.clip===null){delete body.dataset.orbNativeMotion;delete body.dataset.orbNativeActive;return true;}
 if(typeof packet.clip!=='string'||!Object.hasOwn(clips,packet.clip))return false;
 body.dataset.orbNativeMotion=packet.clip;
 body.dataset.orbNativeActive=String(packet.active);
 return true;
}
root.KWLight={Rig,clips,render,selectNativeMotion,applyNativeMotion};
})(typeof module==='object'?module.exports:window);

// Only the existing receipt-based visual projection drives actual status.
(()=>{
 if(typeof document==='undefined')return;
 const body=document.body,orb=document.getElementById('summon'),canvas=document.getElementById('reference-canvas');
 if(!orb||!canvas||body.dataset.renderer!=='horizon'||!window.KWLight)return;
 const ctx=canvas.getContext('2d',{alpha:true});if(!ctx)return;
 const {Rig,clips,render,selectNativeMotion}=window.KWLight,rig=new Rig('arrive');
 const reduce=matchMedia('(prefers-reduced-motion: reduce)'),contrast=matchMedia('(forced-colors: active)');
 const graph=document.getElementById('appearance-motion-curve')?.querySelector('polyline'),history=[];
 const modes={standby:'idle',listening:'listen',waiting:'think',thinking:'think',acting:'act',stopping:'stop',stopped:'idle',approving:'approve',verifying:'verify',clarifying:'unsure',failed:'fail',uncertain:'hold',complete:'idle'};
 let timer=0,raf=0,prev=0,ambient=0,frame,last='',hover=false,extra='arrive',completionSeen=null,pulse=false,voiceSeen=null,idleSince=0,nextAccent=0;
 function visualState(){
   const d=body.dataset,m=d.orbMotion||'uncertain',n=Number(d.orbMotionCompletion);
   if(Number.isSafeInteger(n)&&n>=0){
     if(completionSeen===null)completionSeen=n;
     else if(n>completionSeen){completionSeen=n;pulse=m==='complete';}
   }
   if(m!=='complete')pulse=false;
   const native=selectNativeMotion(d.orbNativeMotion,d.orbNativeActive==='true',m);
   if(native)return native;
   if(pulse)return 'done';
   if(m==='standby'&&orb.dataset.drag==='dragging')return 'lift';
   return Object.hasOwn(modes,m)?modes[m]:'hold';
 }
 function clear(){clearTimeout(timer);cancelAnimationFrame(raf);timer=raf=0;}
 function request(){
   if(document.hidden){clear();prev=0;return;}
   clearTimeout(timer);timer=0;
   // Multiple state/appearance notifications in the same frame must not
   // repeatedly cancel the already scheduled draw.
   if(!raf)raf=requestAnimationFrame(draw);
 }
 function draw(now){
   raf=0;if(document.hidden)return;
   if(contrast.matches||body.dataset.positioned==='true'){canvas.hidden=true;delete orb.dataset.referencePose;prev=0;return;}
   const src=visualState(),still=reduce.matches||body.dataset.appearanceReduce==='true';
   const native=selectNativeMotion(body.dataset.orbNativeMotion,body.dataset.orbNativeActive==='true',body.dataset.orbMotion||'uncertain');
   if(src!==last){
     if(last==='lift'&&src==='idle')extra='land';else if(last||src!=='idle')extra='';
     rig.set(src==='idle'&&extra?extra:src);last=src;
   }
   const clip=clips[rig.key];
   if(clip[8]&&(still||rig.age>=clip[7])){if(rig.key==='done')pulse=false;rig.set(clip[8]);extra='';}
   if(src==='idle'&&!extra&&!pulse){const k=hover&&body.dataset.appearanceFollow!=='false'&&!still?'near':'idle';if(k!==rig.key)rig.set(k);}
   const voice={stage:body.dataset.orbVoiceStage,revision:body.dataset.orbVoiceRevision,onsets:Number(body.dataset.orbVoiceOnsets)};
   if(!native&&voiceSeen&&voice.revision!==voiceSeen.revision&&src==='idle'&&!still){
     if(voice.stage==='instruction'&&voiceSeen.stage==='off'){extra='wake';rig.set(extra)}
     if(voice.stage==='off'&&voiceSeen.stage==='instruction'){extra='mute';rig.set(extra)}
   }
   if(!native&&voiceSeen&&voice.onsets>voiceSeen.onsets&&['act','think'].includes(src)&&!still){extra='rethink';rig.set(extra)}
   voiceSeen=voice;
   if(src==='idle'&&!hover&&!still){
     if(!idleSince){idleSince=now;nextAccent=now+30000+Math.random()*40000}
     if(!extra&&rig.key==='idle'&&now>=nextAccent){const a=['flip','barrel','tumble'];extra=a[Math.floor(Math.random()*a.length)];rig.set(extra);nextAccent=now+30000+Math.random()*40000}
     if(extra==='mute'&&rig.age>.9){extra='';rig.set('idle')}
   }else{idleSince=nextAccent=0;}
   if(extra==='rethink'&&rig.age>=clips.rethink[7]){extra='';rig.set(src)}
   const dt=prev?Math.min(.2,(now-prev)/1000):.04;prev=now;
   rig.input.gain=Math.max(.35,Math.min(1.45,(Number(body.dataset.appearanceIntensity)||100)/100));
   const scalar=(name,lo,hi)=>{const n=Number(body.dataset[name]??100);return Number.isFinite(n)?Math.max(lo,Math.min(hi,n))/100:1};
   rig.input.flow=scalar('appearanceFlow',0,350);rig.input.range=scalar('appearanceRange',0,180);
   const pose=rig.step(dt*scalar('appearanceRate',50,150),still),w=orb.clientWidth>140?240:orb.clientWidth>72?160:110;
   // 'hold' is no proof of task activity. Keep the lens softly alive
   // without changing the clip, emitting a completion or spinning up a
   // second renderer. An explicit Stop/rest/reduced-motion stays still.
   if(src==='hold'&&!still){ambient+=dt*scalar('appearanceRate',50,150);pose.inc+=.045*Math.sin(ambient*1.25)*rig.input.range;pose.time+=ambient*.36*rig.input.flow;}
   if(!frame||frame.width!==w){canvas.width=w;canvas.height=Math.round(w*.8);frame=ctx.createImageData(canvas.width,canvas.height);}
   render(w,frame.height,pose,frame.data,['white','silver','inferno'].includes(body.dataset.kwOrbPalette)?body.dataset.kwOrbPalette:'black');ctx.putImageData(frame,0,0);
   if(graph&&graph.getClientRects().length){history.push((39-Math.min(1,Math.abs(Math.sin(pose.inc)))*34).toFixed(1));if(history.length>31)history.shift();graph.setAttribute('points',history.map((y,i)=>(190-(history.length-i-1)*6)+','+y).join(' '));}
   canvas.hidden=false;orb.dataset.referencePose=rig.key;orb.dataset.visualPose=rig.key;
   if(still||(['rest','stop'].includes(src)&&rig.age>.8))return;
   timer=setTimeout(request,Math.max(0,1000/(src==='hold'?8:rig.key==='idle'&&rig.age>1.5?14:24)-(performance.now()-now)-8));
 }
 orb.addEventListener('pointerenter',()=>{hover=true;request()});orb.addEventListener('pointerleave',()=>{hover=false;request()});
 orb.addEventListener('pointermove',e=>{const r=orb.getBoundingClientRect();rig.input.x=2*(e.clientX-r.left)/Math.max(1,r.width)-1;rig.input.y=2*(e.clientY-r.top)/Math.max(1,r.height)-1;rig.input.dx=e.movementX*.041||0;rig.input.dy=e.movementY*.041||0;});
 orb.addEventListener('click',()=>{if(visualState()==='idle'&&rig.key!=='land'){extra='tap';rig.set(extra);request();}});
 new MutationObserver(request).observe(body,{attributes:true,attributeFilter:['data-orb-motion','data-orb-motion-transition','data-orb-motion-completion','data-orb-native-motion','data-orb-native-active','data-positioned','data-appearance-reduce','data-appearance-intensity','data-appearance-follow','data-appearance-size','data-appearance-flow','data-appearance-range','data-appearance-rate','data-kw-orb-palette','data-orb-voice-stage','data-orb-voice-revision','data-orb-voice-onsets']});
 new MutationObserver(request).observe(orb,{attributes:true,attributeFilter:['data-drag']});
 for(const m of [contrast,reduce])m.addEventListener('change',request);
 const remind=document.getElementById('reminder');if(remind){let hidden=remind.hidden;new MutationObserver(()=>{if(hidden&&!remind.hidden&&visualState()==='idle'){extra='notice';rig.set(extra);request()}hidden=remind.hidden}).observe(remind,{attributes:true,attributeFilter:['hidden']});}
 document.addEventListener('visibilitychange',request);window.addEventListener('pagehide',clear);window.addEventListener('pageshow',request);request();
})();
