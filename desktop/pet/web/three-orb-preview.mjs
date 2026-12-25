// Explicit preview-only renderer. Ordinary HTML never imports this module.
// If the verified hardware context cannot be used, release it before
// starting the original WebP/Canvas renderer on a fresh canvas, not both.
import {makeOrbScene,orbVisualState} from './three-orb-scene.mjs';
import {localGpuClass,frameBudget,rasterBudget} from './three-orb-controls.mjs';
const metrics=window.__kwOrbPreviewMetrics;
const orb=document.getElementById('summon');
let canvas=document.getElementById('reference-canvas');
const motion=matchMedia('(prefers-reduced-motion: reduce)'),contrast=matchMedia('(forced-colors: active)');
let gl=null,renderer=null,scene=null,attempted=false,retired=false,initializing=false,pageAway=false;
let timer=0,raf=0,last=-Infinity,interactUntil=0,first=true,lastSize='';
const reduce=()=>motion.matches||document.body.dataset.appearanceReduce==='true';
const drawable=()=>!retired&&!document.hidden&&!pageAway&&!contrast.matches&&
  document.body.dataset.positioned!=='true';
function stop(){
  if(timer)clearTimeout(timer);
  if(raf)cancelAnimationFrame(raf);
  timer=raf=0;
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
  metrics?.fallback(kind);
  delete orb.dataset.referencePose;
  // One canvas cannot safely switch from WebGL2 to 2D after a failed
  // context creation. Remove that surface before the original layer loads.
  const fresh=canvas.cloneNode(false);fresh.hidden=true;
  canvas.replaceWith(fresh);canvas=fresh;
  const script=document.createElement('script');script.src='/layered-orb.js';
  document.head.appendChild(script);
}
function schedule(immediate=false){
  if(!drawable()||!renderer)return;
  if(immediate&&timer){clearTimeout(timer);timer=0;}
  if(raf||timer)return;
  const now=performance.now(),body=document.body.dataset,state=orbVisualState(body.phase,body.voiceAttention);
  const active=orb.dataset.drag==='dragging'||now<interactUntil;
  const step=frameBudget(state,active,reduce());
  if(!immediate&&!step)return;
  const delay=immediate?Math.max(0,last+Math.max(16,step)-now):Math.max(0,last+step-now);
  if(delay<=1)raf=requestAnimationFrame(draw);
  else timer=setTimeout(()=>{timer=0;if(drawable())raf=requestAnimationFrame(draw);},delay);
}
function draw(t){
  raf=0;metrics?.callback();
  if(!drawable()||!renderer)return;
  const body=document.body.dataset,state=orbVisualState(body.phase,body.voiceAttention);
  const {width,height,pixelRatio}=rasterBudget(innerHeight<=350,devicePixelRatio);
  const size=width+':'+height+':'+pixelRatio;
  if(size!==lastSize){renderer.setPixelRatio(pixelRatio);renderer.setSize(width,height,false);lastSize=size;}
  const input=Number(body.appearanceIntensity||100)/100;
  const intensity=Number.isFinite(input)?Math.min(1.45,Math.max(.35,input)):1;
  try{
    scene.update({seconds:t/1000,state,intensity,reduced:reduce(),ratio:pixelRatio});
    renderer.render(scene.scene,scene.camera);
    if(gl.isContextLost()||(first&&gl.getError()!==gl.NO_ERROR))throw Error('render');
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
    scene=makeOrbScene(THREE);schedule(true);
  }catch{fallback('unknown');}finally{initializing=false;}
}
function change(){
  if(retired)return;
  if(contrast.matches){fallback('unknown');return;}
  if(!drawable()){
    stop();
    if(contrast.matches||document.body.dataset.positioned==='true'){canvas.hidden=true;delete orb.dataset.referencePose;}
    return;
  }
  if(!renderer){void start();return;}
  schedule(true);
}
if(orb&&canvas&&metrics){
  new MutationObserver(change).observe(document.body,{attributes:true,attributeFilter:['data-phase','data-voice-attention','data-positioned','data-appearance-reduce','data-appearance-intensity']});
  new MutationObserver(change).observe(orb,{attributes:true,attributeFilter:['data-visual-pose','data-drag']});
  orb.addEventListener('click',e=>{if(e.isTrusted){interactUntil=performance.now()+700;schedule(true);}});
  for(const m of [motion,contrast])m.addEventListener('change',change);
  window.addEventListener('resize',change,{passive:true});
  document.addEventListener('visibilitychange',change);
  window.addEventListener('pagehide',()=>{pageAway=true;stop();});
  window.addEventListener('pageshow',()=>{pageAway=false;change();});
  if(contrast.matches)fallback('unknown');else void start();
}else if(orb&&canvas)fallback('unknown');
