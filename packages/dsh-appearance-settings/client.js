// Official client bundle registration shape (same built loader API used by
// DSH). No separate iframe/window, no task/model, no direct remote settings
// namespace beyond the plugin's own configForms handle.
window.__ModuleLoader__.load({
  id:"@kouwen/dsh-appearance-settings",
  factory: (require) => {
    const React=require("react")
    const {Switch,Button}=require("@deepseek-ai/dsh-client-ui-primitives/client")
    const h=React.createElement
    const NS="kouwen-appearance"
    const defaults=Object.freeze({translucency:85,intensity:100,reduce:false,follow:true,size:100,flow:100,range:100,rate:100})
    const fields=Object.keys(defaults)
    const optional={size:[65,135],flow:[0,350],range:[0,180],rate:[50,150]}
    const valid=v=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).every(k=>fields.includes(k))&&
      fields.every(k=>Object.hasOwn(optional,k)||Object.hasOwn(v,k))&&Number.isSafeInteger(v.translucency)&&v.translucency>=0&&v.translucency<=100&&
      Number.isSafeInteger(v.intensity)&&v.intensity>=35&&v.intensity<=145&&typeof v.reduce==="boolean"&&typeof v.follow==="boolean"&&
      Object.entries(optional).every(([k,[lo,hi]])=>!Object.hasOwn(v,k)||(Number.isSafeInteger(v[k])&&v[k]>=lo&&v[k]<=hi))
    const ready=s=>s?.status==="ready"&&s.writable===true&&Number.isSafeInteger(s.revision)&&s.revision>=0&&valid(s.value)
    // Official acceptance is not necessarily the latest accepted value:
    // another editor can change this shared namespace before the response
    // arrives. Confirm the exact current readback, never a rejected/stale
    // write or a claim that the separate native window already changed.
    const same=(a,b)=>valid(a)&&valid(b)&&fields.every(k=>(a[k]??defaults[k])===(b[k]??defaults[k]))
    const valueCopy=value=>Object.fromEntries(fields.map(k=>[k,value[k]??defaults[k]]))
    const confirmed=(form,expected,revision)=>{
      const s=form.getSnapshot()
      return s?.status==="ready"&&Number.isSafeInteger(s.revision)&&s.revision>=revision&&same(s.value,expected)
    }
    // Explicit Save / Reset with an exact revision and only our own fields.
    const actions=form=>Object.freeze({
      async save(value,revision){
        if(!valid(value))return false
        const s=form.getSnapshot()
        if(!ready(s)||revision!==s.revision)return false
        const expected=valueCopy(value)
        try{return await form.mutate(fields.map(k=>({op:"set",path:[k],value:expected[k]})),revision)===true&&
          confirmed(form,expected,revision)}catch{return false}
      },
      async reset(revision){
        const s=form.getSnapshot()
        if(!ready(s)||revision!==s.revision||!valid(s.base))return false
        const inherited=valueCopy(s.base)
        try{return await form.mutate(fields.map(k=>({op:"unset",path:[k]})),revision)===true&&
          confirmed(form,inherited,revision)}catch{return false}
      }
    })
    // Reuse the official palette/card typography and native controls.
    const sectionStyle={display:"flex",flexDirection:"column",gap:24,minWidth:0,padding:"8px 0",color:"var(--dsw-alias-label-primary)"}
    const cardStyle={padding:"0 16px",border:"0.5px solid var(--dsw-alias-settings-card-stroke)",borderRadius:"var(--dsw-radius-xl)",background:"var(--dsw-alias-settings-card-fill)"}
    const rowStyle={display:"flex",alignItems:"center",justifyContent:"space-between",gap:20,padding:"14px 0",borderBottom:"0.5px solid var(--dsw-alias-border-l2)"}
    const titleStyle={fontSize:18,lineHeight:"28px",fontWeight:500,margin:0}
    const subtitleStyle={fontSize:13,lineHeight:"22px",fontWeight:500,margin:"0 0 10px"}
    const descriptionStyle={fontSize:12,marginTop:4,color:"var(--dsw-alias-label-secondary)"}
    // BEGIN GENERATED MOTION STUDIO
    function mountMotionStudio(host,settings){
      const root=host.shadowRoot||host.attachShadow({mode:'open'}),optics={};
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
})(optics);

      const KWLight=optics.KWLight;
      root.innerHTML="<style>\n*{box-sizing:border-box}:host{display:block;min-width:0;color:var(--dsw-alias-label-primary,#161719);font:inherit;font-size:14px;line-height:1.6;container-type:inline-size}main,header{width:min(1410px,93%);margin:auto}header,.line,nav,.tools,.transport,.badge{display:flex;align-items:center;justify-content:space-between;gap:10px}header{height:84px;border-bottom:1px solid #dadbdc}header svg{width:34px}header b{font-size:23px;font-weight:500;letter-spacing:-1px}header span{margin-left:15px;padding-left:18px;border-left:1px solid #ccc}small,.muted{color:#66696f;font-size:12px}main{padding:29px 0;display:grid;grid-template-columns:minmax(0,1fr) 330px;gap:36px}button,select{font:inherit;background:none;color:inherit;border:1px solid #dadbdd;border-radius:9px;cursor:pointer;padding:9px 13px}button:hover,select:hover{border-color:#717376}button:focus-visible,select:focus-visible{outline:2px solid #365eed;outline-offset:2px}button[aria-pressed=true],.solid{background:#141517;color:white;border-color:#141517}#stage{position:relative;background:#050609;color:white;border-radius:16px;overflow:hidden;height:clamp(400px,54vh,620px);isolation:isolate}\n#stars{position:absolute;inset:0;width:100%;height:100%;z-index:-1}#stage.light{background:white;color:black;border:1px solid #ddd}#stage.light #stars{display:none}#pet{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);touch-action:none;cursor:grab;width:min(88%,550px);aspect-ratio:1.25}#pet:active{cursor:grabbing}.badge{position:absolute;inset:22px 24px auto;font-size:12px;letter-spacing:.06em;pointer-events:none}.badge i{display:inline-block;width:6px;height:6px;background:#d4a780;border-radius:50%;margin-right:8px}#caption{position:absolute;inset:auto 0 22px;text-align:center;pointer-events:none}#caption strong{font-size:23px;font-weight:450}#caption div{opacity:.65;font-size:12px}nav{justify-content:start;flex-wrap:wrap;margin:14px 0 0}nav button{border-radius:24px;padding:6px 14px;font-size:13px}nav select{margin-left:auto;padding:6px 10px}h1{margin:0;font-size:25px;font-weight:500}h2{font-size:12px;color:#64676c;font-weight:500;margin:19px 0 8px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}.grid button{padding:8px 2px;background:white;font-size:13px}.grid button[aria-pressed=true]{background:#17181a}.transport{margin-top:20px;flex-wrap:wrap}.transport button{border-radius:24px}#story{flex:1;min-width:130px;background:white}.track{height:3px;margin-top:17px;background:#ddd;overflow:hidden}.track div{background:#292b2d;height:100%;width:0}#steps{margin:9px 0;font-size:12px;color:#6a6d74;line-height:2}.current{color:black;font-weight:700;border-bottom:1px solid black}.tools{border-top:1px solid #ddd;margin-top:20px;padding:15px 0;flex-wrap:wrap}.tools label{display:flex;align-items:center;gap:6px}input{accent-color:#171819}#stop{color:#942d27}#stage.light .badge i{background:#2857da}aside .line button{font-size:12px;border:0;text-decoration:underline}.info{margin:16px 0;color:#666;font-size:12px}\n@media(max-width:900px){main{grid-template-columns:1fr;gap:12px;padding-top:16px}header{height:64px}#stage{height:380px}.grid{grid-template-columns:repeat(4,1fr)}#pet{max-width:410px}header small{display:none}}\n@media(max-width:520px){#stage{height:312px}#pet{max-width:326px}.grid{grid-template-columns:repeat(3,1fr)}nav{gap:6px}nav button,nav select{font-size:12px;padding:6px 9px}#caption{bottom:11px}.badge{inset:15px 16px auto}.transport{gap:5px}.transport button{padding:8px 12px}#story{width:100%;flex-basis:100%}}\n.spin,.spin label{display:flex;gap:9px;align-items:center;justify-content:space-between;flex-wrap:wrap}.spin{margin-top:18px;border-block:1px solid #ddd;padding:13px 0;font-size:13px}.spin input{width:112px}.spin output,#angle{font:12px monospace}#angle{min-width:110px;text-align:right}#pet{max-height:88%;width:min(86%,54vh,560px);object-fit:contain}#caption{bottom:12px}.badge{top:15px}#pet:focus-visible{outline:1px solid #85858a}\n@media(max-width:640px){.spin label{width:100%}.spin input{flex:1}#angle{width:100%;text-align:center}nav button,nav select{padding:6px 8px}#pet{width:min(81%,300px)}}\n\nmain{width:100%;margin:0;padding:12px 0;grid-template-columns:1fr;gap:14px}#stage{height:clamp(220px,50vh,420px)}#pet{width:min(81%,360px)}button,select,.grid button,#story{background:var(--dsw-alias-settings-card-fill,transparent);border-color:var(--dsw-alias-border-l2,#dadbdd);color:inherit}button[aria-pressed=true],.solid,.grid button[aria-pressed=true]{background:var(--dsw-alias-label-primary,#141517);color:var(--dsw-alias-settings-card-fill,#fff);border-color:var(--dsw-alias-label-primary,#141517)}small,.muted,h2,.info,#steps{color:var(--dsw-alias-label-secondary,#66696f)}.current{color:var(--dsw-alias-label-primary,#000);border-color:currentColor}.grid{grid-template-columns:repeat(auto-fit,minmax(82px,1fr))}.tools,.spin{border-color:var(--dsw-alias-border-l2,#dadbdd)}.transport select{min-width:110px}.transport button{flex-shrink:0}#stage.light{color:#161719} @container(min-width:920px){main{grid-template-columns:minmax(0,1fr) 300px;gap:22px}}\n</style><main><section>\n<div id=\"stage\"><canvas id=\"stars\"></canvas><canvas id=\"pet\" width=\"300\" height=\"240\" aria-label=\"点击或拖动桌宠\" tabindex=\"0\"></canvas><div class=\"badge\"><span><i></i>实时绘制</span><span id=\"counter\"></span></div><div id=\"caption\" aria-live=\"polite\"><strong id=\"label\"></strong><div id=\"hint\"></div></div></div>\n<nav><button id=\"night\" aria-pressed=\"true\">深空</button><button id=\"day\">浅色桌面</button><button id=\"rotate\" aria-pressed=\"true\">拖动旋转</button><button id=\"home\">复位</button><select id=\"size\" aria-label=\"桌宠尺寸\"><option value=\"0\">放大观察</option><option>112 px</option><option>80 px</option><option>48 px</option></select></nav>\n<div class=\"spin\"><label>盘内流速 <input type=\"range\" min=\"0\" max=\"350\" step=\"10\" value=\"100\" id=\"flow\"><output id=\"flowValue\">1.0×</output></label><label>动作幅度 <input type=\"range\" min=\"0\" max=\"180\" step=\"10\" value=\"100\" id=\"range\"><output id=\"rangeValue\">1.0×</output></label><small id=\"angle\" title=\"俯仰 / 滚转\"></small></div>\n<div class=\"transport\"><select id=\"story\" aria-label=\"演示场景\"></select><button class=\"solid\" id=\"play\">播放整段</button><button id=\"pause\">暂停</button><button id=\"stop\">打断</button></div>\n<div class=\"track\"><div id=\"progress\"></div></div><div id=\"steps\"></div>\n<div class=\"tools\"><label>播放速度<select id=\"rate\"><option value=\".5\">0.5 ×</option><option value=\"1\" selected>1 ×</option><option value=\"1.5\">1.5 ×</option></select></label><label>光强<input type=\"range\" id=\"gain\" min=\"35\" max=\"145\" value=\"100\"></label><label><input type=\"checkbox\" id=\"reduce\">减少动效</label></div><div class=\"tools\"><label>主体大小 <input id=\"actualSize\" type=\"range\" min=\"65\" max=\"135\" step=\"5\" value=\"100\"><output id=\"actualSizeValue\">100%</output></label><button id=\"applyActual\">应用到桌面主体</button><span id=\"applyResult\" role=\"status\"></span></div></section>\n<aside><div class=\"line\"><h1>动作库</h1><button id=\"all\">依次预览 27 项</button></div><div id=\"library\"></div><p class=\"info\">点选动作可随时切换。上下翻面、左右滚转。方向键微调 5°，按住 Shift 调整 45°。切换至拖动移位可移动桌宠。演示中的听说节奏使用合成信号。</p></aside></main>";
const {Rig,clips,render}=KWLight,$=id=>root.getElementById(id),rig=new Rig('arrive'),pet=$('pet'),ctx=pet.getContext('2d'),stage=$('stage');
const hints=['翻过正面与背面，回到起始视角','沿视线转过整圈','纵翻与滚转同时进行','光盘从暗处展开','持续流动，等待指令','盘面随指针偏转','短促收束后展开','降低光强，停止流动','盘面抬起，恢复流动','根据声音强弱打开盘面','按语句节奏向外传递光纹','减速、反向，再接收新指令','偏转并停留，等待补充','光带放平，停止流动','加速流动，大幅摆动盘面','持续滚转，保持定向流动','抬高视角，沿外缘扫描','悬停，不代表已经同意','确认结果后发出单次光纹','两次轻微抬升','立即停止流动，等待回执','保持静止，尚未核实','向一侧偏转，保留错误提示','随拖动方向倾斜','缓冲一次后回到待命','缩小轮廓，让出工作区','收窄光带，进入休眠'];
const keys=Object.keys(clips),buttons={},stories={
 '自由翻转':'flip barrel tumble idle think act stop',
 '对话与改口':'arrive idle near listen think rethink listen unsure speak idle',
 '委托与核验':'listen think approve act verify done idle',
 '中途停止':'think act stop hold idle',
 '异常与重试':'act fail unsure think verify done idle',
 '桌面陪伴':'idle near tap lift land yield notice mute hide rest wake idle',
 '全部动作':keys.join(' ')
};
let sequence=[],index=-1,paused=false,drag=null,last=0,dirty=true,frame,stamp=0;
let manual=false,velocity=[0,0],pitch=0,roll=0;
const system=matchMedia('(prefers-reduced-motion: reduce)');const onReduced=()=>{$('reduce').checked=system.matches;$('reduce').disabled=system.matches;dirty=true};onReduced();system.addEventListener('change',onReduced);
const stars=$('stars'),sky=stars.getContext('2d');stars.width=1600;stars.height=960;
for(let i=0;i<2200;i++){sky.fillStyle='rgba(211,226,255,'+Math.random()*.43+')';sky.beginPath();sky.arc(Math.random()*1600,Math.random()*960,.15+Math.random()*.94,0,7);sky.fill()}
for(const group of new Set(keys.map(k=>clips[k][1]))){
 const h=document.createElement('h2'),grid=document.createElement('div');h.textContent=group;grid.className='grid';$('library').append(h,grid);
 for(const key of keys.filter(k=>clips[k][1]===group)){const b=document.createElement('button');b.textContent=clips[key][0];b.onclick=()=>choose(key);grid.append(b);buttons[key]=b}
}
for(const name of Object.keys(stories))$('story').add(new Option(name,name));
function select(key){
 rig.set(key);dirty=true;const n=keys.indexOf(key);
 $('label').textContent=clips[key][0];$('hint').textContent=hints[n];$('counter').textContent=String(n+1).padStart(2,'0')+'  /  '+keys.length;
 for(const k of keys)buttons[k].setAttribute('aria-pressed',k===key);
 $('steps').replaceChildren();
 sequence.forEach((k,i)=>{let b=document.createElement('button');b.textContent=clips[k][0];b.style='border:0;padding:0;border-radius:0';if(i===index)b.className='current';b.onclick=()=>{resetView();pause(false);index=i;select(k)};$('steps').append(b,i===sequence.length-1?'':'　›　')});
}
function pause(v){paused=v;$('pause').textContent=v?'继续':'暂停';last=0}
function resetView(){pitch=roll=0;velocity=[0,0];drag=null;manual=false;dirty=true}
function choose(key){resetView();index=-1;pause(false);select(key)}
function prepare(){sequence=stories[$('story').value].split(' ');choose('idle')}
function play(){resetView();pause(false);index=0;select(sequence[0])}
$('story').onchange=prepare;$('play').onclick=play;$('pause').onclick=()=>pause(!paused);$('stop').onclick=()=>choose('stop');
$('all').onclick=()=>{$('story').value='全部动作';prepare();play()};
$('night').onclick=$('day').onclick=e=>{const day=e.target.id==='day';stage.classList.toggle('light',day);$('night').setAttribute('aria-pressed',!day);$('day').setAttribute('aria-pressed',day)};
function center(){pet.style.left=pet.style.top='50%'}
$('home').onclick=()=>{center();choose('idle')};
let rotating=true;
$('rotate').onclick=()=>{rotating=!rotating;$('rotate').textContent=rotating?'拖动旋转':'拖动移位';$('rotate').setAttribute('aria-pressed',rotating);velocity=[0,0]};
for(const id of ['flow','range'])$(id).oninput=()=>{$(id+'Value').textContent=(Number($(id).value)/100).toFixed(1)+'×';dirty=true};
function free(){
 if(manual)return;
 const a=rig.p[0],r=rig.p[1];manual=true;index=-1;select('idle');
 pitch=a-.084;roll=r+.15;
 $('label').textContent='自由观察';$('hint').textContent='上下翻面，左右滚转，松手后惯性衰减';
}
const observer=new ResizeObserver(center);observer.observe(stage);
$('size').onchange=()=>{const n=parseInt($('size').value);pet.style.width=n?n+'px':'';center();dirty=true};
$('reduce').onchange=$('gain').oninput=()=>dirty=true;
pet.onpointerdown=e=>{const r=pet.getBoundingClientRect();pet.setPointerCapture(e.pointerId);velocity=[0,0];drag={at:e.timeStamp,px:e.clientX,py:e.clientY,x:e.clientX,y:e.clientY,left:r.x+r.width/2,top:r.y+r.height/2,moved:false}};
pet.onpointermove=e=>{
 const rect=stage.getBoundingClientRect();
 if(!drag){if(!paused&&!manual&&['idle','near'].includes(rig.key)&&index<0){let b=pet.getBoundingClientRect();rig.input.x=(e.clientX-b.left)/b.width*2-1;rig.input.y=(e.clientY-b.top)/b.height*2-1;if(rig.key==='idle')choose('near')}return}
 const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
 if(!drag.moved&&Math.hypot(dx,dy)>5){drag.moved=true;if(rotating)free();else{index=-1;manual=false;pitch=roll=0;pause(false);select('lift')}}
 if(!drag.moved)return;
 if(rotating){
  const mult=Math.PI*2/Math.max(190,Math.min(pet.clientWidth,390));
  const delta=[(e.clientY-drag.py)*mult,(e.clientX-drag.px)*mult],seconds=Math.max(.01,(e.timeStamp-drag.at)/1000);
  pitch+=delta[0];roll+=delta[1];
  velocity=delta.map((v,i)=>Math.min(10,Math.max(-10,.46*velocity[i]+.54*v/seconds)));
  Object.assign(drag,{px:e.clientX,py:e.clientY,at:e.timeStamp});dirty=true;return
 }
 const limit=(v,r,m)=>Math.max(r,Math.min(m-r,v));
 pet.style.left=limit(drag.left+dx-rect.x,pet.clientWidth*.49,rect.width)+'px';
 pet.style.top=limit(drag.top+dy-rect.y,pet.clientHeight*.49,rect.height)+'px';rig.input.dx=dx/138;rig.input.dy=dy/125
};
pet.onpointerleave=()=>{if(!drag&&rig.key==='near'&&index<0)choose('idle')};
pet.onpointerup=e=>{
 if(!drag)return;
 if(!drag.moved)choose(rotating?'flip':'tap');
 else if(!rotating)choose('land');
 else if(e.timeStamp-drag.at>85||paused||$('reduce').checked)velocity=[0,0];
 drag=null
};
pet.onpointercancel=()=>{drag=null;choose('idle')};
pet.onkeydown=e=>{if(e.key.startsWith('Arrow')){
 e.preventDefault();free();velocity=[0,0];const d=(e.shiftKey?45:5)*Math.PI/180;
 pitch+=(e.key==='ArrowDown'?d:e.key==='ArrowUp'?-d:0);
 roll+=(e.key==='ArrowRight'?d:e.key==='ArrowLeft'?-d:0);dirty=true;return
}if(e.key==='Enter'||e.key===' '){e.preventDefault();choose('tap')}};
let raf=0;function loop(now){
 raf=requestAnimationFrame(loop);if((paused&&!dirty)||document.hidden||!host.isConnected||!host.getClientRects().length){last=0;return;}
 if(!dirty&&now-stamp<1000/26)return;
 const dt=paused?0:Math.min(.14,(now-(last||now))/1000)*Number($('rate').value);last=stamp=now;
 const C=clips[rig.key],length=C[7]||2.35;
 if(rig.age>=length){
  if(index>=0){if(index+1<sequence.length)select(sequence[++index]);else{index=-1;select('idle')}}
  else if(C[8])select(C[8]);
 }
 const still=system.matches||$('reduce').checked;
 rig.input.gain=Number($('gain').value)/100;
 rig.input.range=Number($('range').value)/100;rig.input.flow=Number($('flow').value)/100;
 const p=rig.step(dt,still);
 if(manual){
  if(!drag&&!still){
   const damping=Math.exp(-dt*3.4);
   pitch+=velocity[0]*(1-damping)/3.4;roll+=velocity[1]*(1-damping)/3.4;
   velocity=velocity.map(v=>v*damping)
  }
  p.inc=.084+pitch;p.roll=-.15+roll;
 }
 $('angle').textContent=Math.round(p.inc*180/Math.PI)+'°  /  '+Math.round(p.roll*180/Math.PI)+'°';
 $('progress').style.width=(index>=0?(index+Math.min(1,rig.age/(clips[rig.key][7]||2.35)))/sequence.length:0)*100+'%';
 if(still&&!dirty)return;
 const w=still?540:pet.clientWidth<=112?180:300;
 if(!frame||frame.width!==w){pet.width=w;pet.height=w*.8;frame=ctx.createImageData(w,w*.8)}
 render(w,frame.height,p,frame.data);ctx.putImageData(frame,0,0);dirty=false
}
prepare();play();raf=requestAnimationFrame(loop);

      const initial=settings.current.value;
      $('flow').value=initial.flow;$('range').value=initial.range;$('rate').value=initial.rate===50?'.5':initial.rate===150?'1.5':'1';
      $('gain').value=initial.intensity;$('reduce').checked=system.matches||initial.reduce;
      $('actualSize').value=initial.size;
      for(const id of ['flow','range'])$(id).oninput();
      function sizePreview(){const n=Number($('actualSize').value);$('actualSizeValue').textContent=n+'%';pet.style.width='min('+Math.round(81*n/100)+'%, '+Math.round(360*n/100)+'px)';dirty=true}
      $('actualSize').oninput=sizePreview;sizePreview();dirty=true;
      $('applyActual').onclick=async e=>{if(!e.isTrusted||!settings.current.enabled)return;const button=$('applyActual');button.disabled=true;$('applyResult').textContent='正在保存';
        const value={size:Number($('actualSize').value),flow:Number($('flow').value),range:Number($('range').value),rate:Math.round(Number($('rate').value)*100),intensity:Number($('gain').value),reduce:system.matches?settings.current.value.reduce:$('reduce').checked};
        const ok=await settings.current.apply(value);$('applyResult').textContent=ok?'已保存到桌面主体':'保存未确认';button.disabled=false};
      return ()=>{cancelAnimationFrame(raf);observer.disconnect();system.removeEventListener('change',onReduced);root.replaceChildren()}
    }
    function MotionStudio(props){
      const host=React.useRef(null),settings=React.useRef(props);settings.current=props;
      React.useEffect(()=>mountMotionStudio(host.current,settings),[])
      return h('section',null,h('h3',{style:subtitleStyle},'视界 · 动作室'),h('p',{style:descriptionStyle},'预览并调整主体大小、光强、盘内流速、动作幅度和速度。点击应用同步至桌面；动作预览不会发出真实任务。'),h('div',{ref:host}))
    }
    // END GENERATED MOTION STUDIO
    function Page(props){
      const snapshot=props.useAppearance(value=>value)
      const [draft,setDraft]=React.useState(null)
      const [busy,setBusy]=React.useState(false)
      const [notice,setNotice]=React.useState("")
      const revision=snapshot?.revision
      const accepted=valid(snapshot?.value)?valueCopy(snapshot.value):null
      const selected=draft?.value??accepted
      const enabled=ready(snapshot)&&!busy
      const stale=draft!==null&&draft.revision!==revision
      const unavailable=snapshot?.status==="unavailable"?"当前外观设置不可用，暂不写入。":
        !accepted||snapshot?.status!=="ready"?"正在读取正式设置。":
        !snapshot.writable?"当前外观设置只读。":""
      const edit=(key,value)=>{
        if(!enabled||!selected||stale)return
        setDraft({revision,value:{...selected,[key]:value}});setNotice("")
      }
      const save=async(reset)=>{
        if(!enabled||stale||!reset&&draft===null)return
        setBusy(true);setNotice("")
        try{
          const result=reset?await props.resetAppearance(revision):await props.saveAppearance(draft.value,draft.revision)
          if(result===true){setDraft(null);setNotice(reset?"已核对恢复的默认外观偏好。":"已核对保存的外观偏好。")}
          else setNotice("保存未确认，请核对最新设置后再尝试。")
        }catch{setNotice("保存未确认，请核对最新设置后再尝试。")}finally{setBusy(false)}
      }
      const group=(id,label,children)=>h("section",{key:id},h("h3",{style:subtitleStyle},label),h("div",{style:cardStyle},children))
      const row=(id,label,detail,control,last=false)=>h("div",{key:id,style:last?{...rowStyle,borderBottom:"none"}:rowStyle},
        h("div",{style:{minWidth:0}},["translucency","intensity","size"].includes(id)?h("label",{htmlFor:"kouwen-"+id},label):h("span",null,label),h("div",{id:"kouwen-"+id+"-hint",style:descriptionStyle},detail)),control)
      const slider=(key,min,max)=>h("div",{style:{display:"flex",gap:10,alignItems:"center"}},
        h("input",{id:"kouwen-"+key,type:"range",min,max,step:5,value:selected?.[key]??defaults[key],disabled:!enabled||stale,
          onChange:e=>{if(e.nativeEvent.isTrusted)edit(key,e.currentTarget.valueAsNumber)}}),
        h("output",{style:{minWidth:42,textAlign:"right"}},String(selected?.[key]??defaults[key])+"%"))
      const toggle=(key,label)=>h(Switch,{label,describedBy:"kouwen-"+key+"-hint",checked:selected?.[key]??defaults[key],disabled:!enabled||stale,
        onChange:value=>edit(key,value)})
      return h("div",{style:sectionStyle},
        h("h2",{style:titleStyle},"叩问"),
        group("appearance","浮球外观",[
          row("size","主体大小","调整桌面黑洞大小，保存后实时同步，无需重启。",slider("size",65,135)),
          row("intensity","光场亮度","调整黑洞光带与粒子的亮度。",slider("intensity",35,145)),
          row("reduce","减少动效","减少动画和表情过渡，系统减少动效优先。",toggle("reduce","减少动效")),
          row("follow","靠近跟随","仅在黑洞附近响应鼠标。",toggle("follow","靠近跟随"),true)
        ]),
        group("interface","气泡与界面",[
          row("translucency","界面透明度","调整气泡和界面的透明感；主体黑洞保持透底。系统高对比度优先。",slider("translucency",0,100),true)
        ]),
        h("div",{style:{display:"flex",gap:8,flexWrap:"wrap",alignItems:"center"}},
          h(Button,{variant:"primary",disabled:!enabled||stale||draft===null,onClick:e=>{if(e.nativeEvent?.isTrusted)void save(false)}},"保存"),
          h(Button,{variant:"outline",disabled:!enabled||stale||!valid(snapshot?.base),onClick:e=>{if(e.nativeEvent?.isTrusted)void save(true)}},"恢复默认"),
          draft!==null&&h(Button,{disabled:busy,onClick:e=>{if(e.nativeEvent?.isTrusted)setDraft(null)}},"放弃修改")),
        h("p",{role:"status",style:descriptionStyle},stale?"设置已变化，请放弃旧修改并核对最新值。":unavailable||notice),
        h("p",{style:descriptionStyle},"修改外观后保存，叩问将在桌面同步调整。"),
        h(MotionStudio,{value:selected??defaults,enabled:enabled&&!stale,apply:async values=>{
          if(!enabled||stale||!selected)return false;setBusy(true);try{const ok=await props.saveAppearance({...selected,...values},revision);if(ok){setDraft(null);setNotice("动作参数已保存。")}return ok}catch{return false}finally{setBusy(false)}
        }})
      )
    }
    const module={exports:{}},exports=module.exports
    Object.defineProperty(exports,Symbol.toStringTag,{value:"Module"})
    exports.name="kouwen-appearance-settings"
    exports.inject=["slots","configForms"]
    exports.apply=function(ctx){
        const form=ctx.configForms.get(NS)
        const a=actions(form)
        ctx.effect(()=>ctx.configForms.whileServed([NS],()=>ctx.slots.inject("settings.section",()=>ctx.slots.register({
          name:"settings.section",id:"kouwen",order:21,label:()=>"叩问",
          inject:()=>({hooks:{appearance:form},saveAppearance:a.save,resetAppearance:a.reset})
        },Page))))
    }
    return module.exports
  }
})
