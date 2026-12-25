// Pure local visual limits, no GPU identity leaves this function.
export function classifyRenderer(value){
  if(typeof value!=='string'||!value||value.length>512)return 'unknown';
  if(/swiftshader|llvmpipe|softpipe|lavapipe|swrast|software raster|software render|mesa offscreen|microsoft basic render|\bwarp\b/i.test(value))return 'software';
  if(/\b(Intel|NVIDIA|AMD|Radeon|Apple|Adreno|Mali|PowerVR|Broadcom|V3D|Panfrost|Rogue)\b/i.test(value))return 'hardware';
  return 'unknown';
}
export function localGpuClass(gl){
  try{
    const ext=gl.getExtension('WEBGL_debug_renderer_info');
    return ext?classifyRenderer(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)):'unknown';
  }catch{return 'unknown';}
}
export function frameBudget(state,interacting,reduced,quality='balanced'){
  if(reduced)return 0;
  const active=interacting||state==='active'||state==='listening';
  return quality==='high'?(active?1000/30:45):(active?34:50);
}
export function rasterBudget(compact,dpr,quality='balanced'){
  const base=compact?152:220,width=quality==='high'?Math.round(base*1.5):base,height=Math.round(width*300/380);
  const pixelRatio=Number.isFinite(dpr)?Math.min(1.5,Math.max(1,dpr)):1;
  return {width,height,pixelRatio};
}
// Explicit high-quality trial only. Sustained own visible draw gaps
// trigger one in-place raster demotion; no GPU load/monitor presentation
// claim, no extra renderer, timer, screen observation or upshift.
export function createQualityGuard(requested='balanced'){
  if(!['balanced','high'].includes(requested))throw Error('Unknown local quality');
  let effective=requested,last=null,previousBudget=null,slow=0;
  const reset=()=>{last=previousBudget=null;slow=0;};
  function observe(now,budget,continuous){
    if(effective!=='high'||!continuous||!Number.isFinite(now)||!Number.isFinite(budget)||budget<=0){
      reset();return effective;
    }
    if(last!==null&&previousBudget===budget){
      const elapsed=now-last;
      // A single suspension/delayed frame is never enough. Six
      // sustained slow intervals signal a poor own callback cadence.
      slow=elapsed>=Math.max(100,2.5*budget)?slow+1:Math.max(0,slow-1);
      if(slow>=6){effective='balanced';reset();return effective;}
    }else slow=0;
    last=now;previousBudget=budget;return effective;
  }
  return Object.freeze({current:()=>effective,observe,reset});
}

// Only these fixed local display facts leave the original authenticated
// Host observation reducer. Invalid/missing fields are quiet; DOM values
// are visual hints, never a new authority or proof of user action.
const modes=new Set(['standby','listening','waiting','thinking','acting','complete','stopping','stopped','failed','uncertain']);
const naturalNumber=n=>Number.isSafeInteger(n)&&n>=0;
export function readOrbMotion(dataset){
  const serial=k=>/^(0|[1-9]\d*)$/.test(dataset?.[k]||'')?Number(dataset[k]):NaN;
  const transition=serial('orbMotionTransition'),completion=serial('orbMotionCompletion');
  if(!modes.has(dataset?.orbMotion)||!naturalNumber(transition)||!naturalNumber(completion)||completion>transition)return {mode:'uncertain',transition:0,completion:0};
  return {mode:dataset.orbMotion,transition,completion};
}
export function motionFrameState(mode){
  return mode==='listening'?'listening':['thinking','acting'].includes(mode)?'active':'standby';
}
// Angle, inclination, time and light are shared by one optical system.
// Values are deliberately modest around the user's accepted idle appearance.
const poses={
  standby:[18,76,1.5,1,.79,.12,0,0,0],
  listening:[3,63,2.05,1.044,1.05,.13,0,0,.055],
  waiting:[22,79,1.68,1.008,.91,.08,0,.018,0],
  thinking:[34,84,2.55,1.015,1.06,.12,6.3,-.048,.025],
  acting:[-8,61,3.0,1.038,1.14,.10,0,.055,-.035],
  complete:[18,76,1.5,1,.84,.05,0,0,0],
  stopping:[22,82,.42,1,.68,.03,0,0,-.04],
  stopped:[26,84,.14,.99,.54,.02,0,0,-.04],
  failed:[18,76,.42,1,.59,.03,0,0,0],
  uncertain:[18,76,.58,1,.68,.03,0,0,0],
};
export function createOrbMotionAnimator(){
  let pose=poses.standby.slice(),phase=0,inwardPhase=0,last=null,transition=-1,completion=-1,mode='uncertain',acceptedMode='uncertain',accent=0,hoverX=0,hoverY=0,hoverAmount=0;
  // Seeded infrequent idle decisions: no per-frame random jitter,
  // extra timer, position recenter or repeated task-shaped pulse.
  let idleSeed=0x21c0a9e,idleLeft=2.6,idleDrift=[0,0,0,0,0,0];
  const random=()=>{idleSeed=(Math.imul(idleSeed,1664525)+1013904223)>>>0;return idleSeed/4294967296};
  const symmetric=range=>(2*random()-1)*range;

  function advance(seconds,fact,reduced=false,hover=null){
    const now=Number.isFinite(seconds)&&seconds>=0?seconds:(last??0);
    const dt=last===null?0:Math.min(.12,Math.max(0,now-last));
    last=now;
    const valid=fact&&modes.has(fact.mode)&&naturalNumber(fact.transition)&&naturalNumber(fact.completion)&&fact.completion<=fact.transition;
    const fresh=valid&&fact.transition>=transition&&fact.completion>=completion&&
      (fact.transition!==transition||fact.mode===acceptedMode&&fact.completion===completion);
    if(fresh){
      const known=transition>=0;
      if(known&&fact.mode==='complete'&&fact.completion>completion)accent=.9;
      transition=fact.transition;completion=fact.completion;mode=acceptedMode=fact.mode;
    }else mode='uncertain';
    if(mode!=='complete')accent=0;
    const desired=poses[mode].slice();
    if(mode==='standby'&&!reduced){
      idleLeft-=dt;
      if(idleLeft<=0){
        idleDrift=[symmetric(6.2),symmetric(4.2),symmetric(.28),symmetric(.038),symmetric(.038),symmetric(.035)];
        idleLeft=4.4+random()*4.8;
      }
      desired[0]+=idleDrift[0];desired[1]+=idleDrift[1];desired[2]+=idleDrift[2];
      desired[7]+=idleDrift[3];desired[8]+=idleDrift[4];desired[4]+=idleDrift[5];
    }
    const ease=({standby:1.45,listening:6.6,waiting:3.8,thinking:3.9,acting:8,complete:4.2,stopping:5.1,stopped:4.1})[mode]??5.5;
    const blend=reduced?1:1-Math.exp(-dt*ease);
    pose=pose.map((v,i)=>v+(desired[i]-v)*blend);
    // Only transient normalized coordinates supplied by the current
    // trusted mouse event on our OWN orb. No global polling or logging.
    const h=!reduced&&hover?.active===true&&Number.isFinite(hover.x)&&Number.isFinite(hover.y)&&
      Math.abs(hover.x)<=1&&Math.abs(hover.y)<=1;
    hoverX+=((h?hover.x:0)-hoverX)*blend;
    hoverY+=((h?hover.y:0)-hoverY)*blend;
    hoverAmount+=((h?1:0)-hoverAmount)*blend;
    if(!reduced){phase+=pose[2]*dt;inwardPhase+=pose[6]*dt;}
    // Reduced-motion freezes the current phase; resuming never jumps.
    const strength=!reduced&&accent>0?Math.sin(Math.PI*(1-accent/.9))*.30:0;
    accent=reduced?0:Math.max(0,accent-dt);
    const pulse=reduced?0:(1-Math.cos(now*2*Math.PI/(mode==='listening'?2.8:5.4)))*.5;
    // Offset in the scene, NOT the canvas/DOM/native anchor. Limit all
    // combined gesture/state drift to 0.09 world units (~2.8 logical px).
    const bound=v=>Math.max(-.09,Math.min(.09,v));
    const buoyancy=reduced?0:strength*.23;
    return {mode,roll:(pose[0]+4.5*hoverX*hoverAmount)*Math.PI/180,
      inclination:(pose[1]-2.8*Math.abs(hoverY)*hoverAmount)*Math.PI/180,
      offsetX:reduced?0:bound(pose[7]+.037*hoverX*hoverAmount),
      offsetY:reduced?0:bound(pose[8]-.037*hoverY*hoverAmount+buoyancy),
      phase,inwardPhase,scale:1+(pose[3]-1)*pulse,energy:pose[4]+pose[5]*pulse+strength+.05*hoverAmount,
      wave:mode==='listening'&&!reduced?Math.pow((1-Math.cos(now*2.4))*.5,5)*.30:0,
      completionAccent:strength};
  }
  return Object.freeze({advance});
}


// Explicit read-only visual demonstration only. Never send any of
// these authored stages to the original Host, reducer or command bus.
// The visible stage label is part of the demo, not a real task fact.
const demoStages=[['standby','待命',4.2],['listening','聆听',3.0],['thinking','思考',3.6],['acting','执行',2.8],['complete','完成',2.5],['stopped','停止',2.7]];
const demoCycleSeconds=demoStages.reduce((n,v)=>n+v[2],0);
export function createOrbMotionDemo(){
  let last=null,elapsed=0;
  return Object.freeze({advance(seconds,reduced=false){
    const now=Number.isFinite(seconds)&&seconds>=0?seconds:(last??0);
    if(last!==null&&!reduced)elapsed+=Math.min(.12,Math.max(0,now-last));
    last=now;
    const cycle=Math.floor(elapsed/demoCycleSeconds);
    let within=elapsed-cycle*demoCycleSeconds,index=0;
    while(index+1<demoStages.length&&within>=demoStages[index][2]){within-=demoStages[index][2];index++;}
    const [mode,label]=demoStages[index],serial=cycle*demoStages.length+index;
    return Object.freeze({fact:Object.freeze({mode,transition:serial+1,completion:cycle+(index>=4?1:0)}),
      label:'演示 · '+label});
  }});
}


// Call only from the existing own summon element's pointer listeners.
// Not a global proximity detector: outside this live DOM hit region no
// mouse coordinates are available, and no hit area is expanded.
export function localOrbHover(rect,event,dragging=false){
  if(dragging||!rect||event?.isTrusted!==true||event.isPrimary===false||event.pointerType!=='mouse')return null;
  const {left,top,right,bottom}=rect, x=event.clientX,y=event.clientY;
  if(![left,top,right,bottom,x,y].every(Number.isFinite)||right<=left||bottom<=top||
    x<left||x>right||y<top||y>bottom)return null;
  return {active:true,x:2*(x-left)/(right-left)-1,y:2*(y-top)/(bottom-top)-1};
}
