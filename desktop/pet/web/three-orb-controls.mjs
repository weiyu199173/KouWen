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
export function frameBudget(state,interacting,reduced){
  if(reduced)return 0;
  return interacting||state==='active'||state==='listening'?34:50;
}
export function rasterBudget(compact,dpr){
  const width=compact?152:220,height=Math.round(width*300/380);
  const pixelRatio=Number.isFinite(dpr)?Math.min(1.5,Math.max(1,dpr)):1;
  return {width,height,pixelRatio};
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
  standby:[18,76,1.5,1,.79,.12,0],
  listening:[10,69,1.8,1.026,1.02,.11,0],
  waiting:[21,78,1.56,1,.89,.07,0],
  thinking:[28,81,2.1,1.005,.98,.10,4.6],
  acting:[8,67,2.45,1.012,1.10,.08,0],
  complete:[18,76,1.5,1,.84,.05,0],
  stopping:[18,76,.52,1,.68,.03,0],
  stopped:[18,76,.46,1,.63,.03,0],
  failed:[18,76,.42,1,.59,.03,0],
  uncertain:[18,76,.58,1,.68,.03,0],
};
export function createOrbMotionAnimator(){
  let pose=poses.standby.slice(),phase=0,inwardPhase=0,last=null,transition=-1,completion=-1,mode='uncertain',acceptedMode='uncertain',accent=0;
  function advance(seconds,fact,reduced=false){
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
    const desired=poses[mode];
    const blend=reduced?1:1-Math.exp(-dt*5.5);
    pose=pose.map((v,i)=>v+(desired[i]-v)*blend);
    if(!reduced){phase+=pose[2]*dt;inwardPhase+=pose[6]*dt;}
    // Reduced-motion freezes the current phase; resuming never jumps.
    const strength=!reduced&&accent>0?Math.sin(Math.PI*(1-accent/.9))*.21:0;
    accent=reduced?0:Math.max(0,accent-dt);
    const pulse=reduced?0:(1-Math.cos(now*2*Math.PI/(mode==='listening'?2.8:5.4)))*.5;
    return {mode,roll:pose[0]*Math.PI/180,inclination:pose[1]*Math.PI/180,
      phase,inwardPhase,scale:1+(pose[3]-1)*pulse,energy:pose[4]+pose[5]*pulse+strength,
      wave:mode==='listening'&&!reduced?Math.pow((1-Math.cos(now*2.4))*.5,5)*.30:0,
      completionAccent:strength};
  }
  return Object.freeze({advance});
}


// Explicit read-only visual demonstration only. Never send any of
// these authored stages to the original Host, reducer or command bus.
// The visible stage label is part of the demo, not a real task fact.
const demoStages=[['standby','待命'],['listening','聆听'],['thinking','思考'],['acting','执行'],['complete','完成'],['stopped','停止']];
export function createOrbMotionDemo(){
  let last=null,elapsed=0;
  return Object.freeze({advance(seconds,reduced=false){
    const now=Number.isFinite(seconds)&&seconds>=0?seconds:(last??0);
    if(last!==null&&!reduced)elapsed+=Math.min(.12,Math.max(0,now-last));
    last=now;
    const serial=Math.floor(elapsed/3.2),index=serial%demoStages.length,cycle=Math.floor(serial/demoStages.length);
    const [mode,label]=demoStages[index];
    return Object.freeze({fact:Object.freeze({mode,transition:serial+1,completion:cycle+(index>=4?1:0)}),
      label:'演示 · '+label});
  }});
}
