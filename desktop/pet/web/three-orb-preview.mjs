// Explicit local renderer for read-only QA or paired P7. Ordinary HTML never imports this module.
// If the verified hardware context cannot be used, release it before
// starting the original WebP/Canvas renderer on a fresh canvas, not both.
import {makeOrbScene} from './three-orb-scene.mjs';
import {localGpuClass,frameBudget,rasterBudget,readOrbMotion,motionFrameState,createOrbMotionDemo,localOrbHover,createQualityGuard} from './three-orb-controls.mjs';
export function initializeThreeOrbPreview(metrics,restoreLayer){
const orb=document.getElementById('summon');
const canvas=document.getElementById('reference-canvas');
const qualityGuard=createQualityGuard(document.documentElement.dataset.orbQuality==='high'?'high':'balanced');
let quality=qualityGuard.current();
const demoRequested=document.documentElement.dataset.orbMotionDemo==='true';
const demoLabel=demoRequested?document.getElementById('orb-motion-demo-label'):null;
const demo=demoLabel?createOrbMotionDemo():null;
let demoFact=null,hover=null;
const motion=matchMedia('(prefers-reduced-motion: reduce)'),contrast=matchMedia('(forced-colors: active)');
let gl=null,renderer=null,scene=null,attempted=false,retired=false,initializing=false,pageAway=false;
let timer=0,raf=0,last=-Infinity,interactUntil=0,first=true,lastSize='';
const reduce=()=>motion.matches||document.body.dataset.appearanceReduce==='true';
const follows=()=>document.body.dataset.appearanceFollow!=='false';
const drawable=()=>!retired&&!document.hidden&&!pageAway&&!contrast.matches&&
  document.body.dataset.positioned!=='true';
function stop(){
  if(timer)clearTimeout(timer);
  if(raf)cancelAnimationFrame(raf);
  timer=raf=0;qualityGuard.reset();
}
function release(){
  stop();
  try{scene?.dispose();}catch{}
  try{renderer?.dispose();}catch{}
  try{gl?.getExtension('WEBGL_lose_context')?.loseContext();}catch{}
  gl=renderer=scene=null;
}
function fallback(kind){
  if(retired)return;
  retired=true;release();
  // Bootstrap may show the old art only after this renderer has
  // permanently retired. It replaces the original WebGL canvas.
  restoreLayer(kind);
}
function schedule(immediate=false){
  if(!drawable()||!renderer)return;
  if(immediate&&timer){clearTimeout(timer);timer=0;}
  if(raf||timer)return;
  const now=performance.now(),body=document.body.dataset,state=motionFrameState(demo?demoFact?.mode||'standby':readOrbMotion(body).mode);
  const active=orb.dataset.drag==='dragging'||follows()&&hover?.active===true||now<interactUntil;
  const step=frameBudget(state,active,reduce(),quality);
  if(!immediate&&!step)return;
  const delay=immediate?Math.max(0,last+Math.max(16,step)-now):Math.max(0,last+step-now);
  if(delay<=1)raf=requestAnimationFrame(draw);
  else timer=setTimeout(()=>{timer=0;if(drawable())raf=requestAnimationFrame(draw);},delay);
}
function draw(t){
  raf=0;metrics?.callback();
  if(!drawable()||!renderer)return;
  const body=document.body.dataset;
  if(demo){
    const frame=demo.advance(t/1000,reduce());
    demoFact=frame.fact;
    if(demoLabel.textContent!==frame.label)demoLabel.textContent=frame.label;
  }
  const fact=demo?demoFact:readOrbMotion(body);
  const state=motionFrameState(fact.mode);
  const active=orb.dataset.drag==='dragging'||follows()&&hover?.active===true||t<interactUntil;
  const budget=frameBudget(state,active,reduce(),quality);
  const effective=qualityGuard.observe(t,budget,!reduce());
  if(effective!==quality){quality=effective;metrics?.quality?.(quality);}
  const {width,height,pixelRatio}=rasterBudget(innerHeight<=350,devicePixelRatio,quality);
  const size=width+':'+height+':'+pixelRatio,resized=size!==lastSize;
  const input=Number(body.appearanceIntensity||100)/100;
  const intensity=Number.isFinite(input)?Math.min(1.45,Math.max(.35,input)):1;
  try{
    // A larger allocation may itself fail. Retire the sole WebGL owner
    // just as for a draw failure; do not leave the original orb blank.
    if(resized){renderer.setPixelRatio(pixelRatio);renderer.setSize(width,height,false);lastSize=size;}
    scene.update({seconds:t/1000,state,motion:fact,hover:orb.dataset.drag==='dragging'||!follows()?null:hover,intensity,reduced:reduce(),ratio:pixelRatio});
    renderer.render(scene.scene,scene.camera);
    if(gl.isContextLost()||((first||resized)&&gl.getError()!==gl.NO_ERROR))throw Error('render');
  }catch{fallback('unknown');return;}
  last=t;first=false;canvas.hidden=false;
  // Original readiness/geometry/CSS and task look, never a new permission.
  const key=orb.dataset.visualPose||'calm';if(orb.dataset.referencePose!==key)orb.dataset.referencePose=key;
  metrics?.threeDraw();schedule();
}
async function start(){
  if(retired||initializing||renderer||attempted||!drawable())return;
  attempted=true;initializing=true;
  try{
    gl=canvas.getContext('webgl2',{alpha:true,depth:true,stencil:false,antialias:true,
      premultipliedAlpha:true,preserveDrawingBuffer:false,powerPreference:'low-power',
      failIfMajorPerformanceCaveat:true});
    if(!gl){fallback('unknown');return;}
    const kind=localGpuClass(gl);
    if(kind!=='hardware'){fallback(kind);return;}
    canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();fallback('unknown');},{once:true});
    const THREE=await import('/three-r180/three.module.min.js');
    if(retired)return;
    renderer=new THREE.WebGLRenderer({canvas,context:gl,alpha:true,antialias:true});
    renderer.setClearColor(0x000000,0);renderer.outputColorSpace=THREE.SRGBColorSpace;
    renderer.shadowMap.enabled=false;
    scene=makeOrbScene(THREE,document.documentElement.dataset.orbPalette,document.documentElement.dataset.orbOpticalEdge!=='false');schedule(true);
  }catch{fallback('unknown');}finally{initializing=false;}
}
function change(){
  if(retired)return;
  if(contrast.matches){fallback('unknown');return;}
  if(!drawable()){
    hover=null;stop();
    if(contrast.matches||document.body.dataset.positioned==='true'){canvas.hidden=true;delete orb.dataset.referencePose;}
    return;
  }
  if(orb.dataset.drag==='dragging'||!follows())hover=null;
  if(!renderer){void start();return;}
  schedule(true);
}
try{
if(orb&&canvas&&metrics&&(!demoRequested||demo)){
  new MutationObserver(change).observe(document.body,{attributes:true,attributeFilter:['data-orb-motion','data-orb-motion-transition','data-orb-motion-completion','data-positioned','data-appearance-reduce','data-appearance-intensity','data-appearance-follow']});
  new MutationObserver(change).observe(orb,{attributes:true,attributeFilter:['data-visual-pose','data-drag']});
  orb.addEventListener('click',e=>{if(e.isTrusted){interactUntil=performance.now()+700;schedule(true);}});
  // The only proximity hint is a trusted mouse entering/moving within
  // this already hit-testable native orb. Never sample outside, alter
  // the hit shape, consume events or add a new animation loop.
  const track=e=>{
    if(e.isTrusted!==true||e.isPrimary===false||e.pointerType!=='mouse')return;
    if(!follows()){if(hover){hover=null;schedule(true);}return;}
    const was=hover?.active===true;
    const captured=typeof orb.hasPointerCapture==='function'&&orb.hasPointerCapture(e.pointerId);
    hover=localOrbHover(orb.getBoundingClientRect(),e,orb.dataset.drag==='dragging'||captured);
    if(Boolean(hover)!==was)schedule(true);
  };
  const leave=e=>{if(e.isTrusted&&hover){hover=null;schedule(true);}};
  orb.addEventListener('pointerenter',track,{passive:true});
  orb.addEventListener('pointermove',track,{passive:true});
  orb.addEventListener('pointerleave',leave,{passive:true});
  orb.addEventListener('pointercancel',leave,{passive:true});
  window.addEventListener('blur',()=>{if(hover){hover=null;schedule(true);}});

  for(const m of [motion,contrast])m.addEventListener('change',change);
  window.addEventListener('resize',change,{passive:true});
  document.addEventListener('visibilitychange',change);
  window.addEventListener('pagehide',()=>{pageAway=true;hover=null;stop();});
  window.addEventListener('pageshow',()=>{pageAway=false;change();});
  if(contrast.matches)fallback('unknown');else void start();
}else fallback('unknown');
}catch{fallback('unknown');}
}
