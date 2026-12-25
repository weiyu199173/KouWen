// Read-only desktop visual adapter for the exact original MIT shader.
// No DSH plugin, UI, session access or input/capture operations.
import {VERT,FRAG,GARGANTUA} from './dsh-blackhole-mit/shaders.mjs';
import {localGpuClass} from './three-orb-controls.mjs';
const RADIUS=31/139;
export function originalViewport(compact){return compact?{width:132,height:104,dpr:1}:{width:176,height:139,dpr:1};}
export function originalFrameInterval(active,reduced){return reduced?0:active?42:56;}
// Use the original Gargantua look and ORIGINAL manual path. The existing
// uFollowPosition mix is fixed to a known local center instead of a pointer.
// Fix area to the target silhouette radius using the source's own formula.
// A tiny black constant texture satisfies the original background sampler;
// with uSky=0 there is no sky plane, screenshot or background sampling.
export function originalUniforms(width,height,t){
  const p=GARGANTUA, aspect=width/height, area=Math.PI*RADIUS*RADIUS/aspect;
  return {uResolution:[width,height],uTime:t,uWall:0,uLastActivity:0,uLevel:1,uMode:2,
    uBackground:0,uFollowPos:[.5,.47],uFollowWeight:1,uHoleRadius:.08,uLensDepth:13,
    uStarGain:p.starGain,uDiskInner:p.diskInner,uDiskOuter:p.diskOuter,uDiskIncl:p.diskIncl,
    uDiskRoll:p.diskRoll,uDiskGain:p.diskGain,uDiskOpacity:p.diskOpacity,uDiskTemp:p.diskTemp,
    uDopplerMix:p.dopplerMix,uDiskBeam:p.diskBeam,uDiskSpeed:p.diskSpeed,uDiskWind:p.diskWind,
    uDiskContrast:p.diskContrast,uExposure:p.exposure,uDriftSpeed:1,uWorkArea:-.18,uDilationMin:.2,
    uTokenAreaMin:area,uTokenAreaMax:area,uTokenHomeX:.5,uTokenHomeY:.47,uTokenEase:1,
    uTokenReach:1,uTokenCalm:.04,uTokenRush:1.1,uHoleOpacity:1,uSkyOpacity:0,uSky:0,uRot:.2*t,uSteps:48};
}
export function initializeOriginalBlackholePreview(metrics,restoreLayer){
  const orb=document.getElementById('summon'),canvas=document.getElementById('reference-canvas');
  const motion=matchMedia('(prefers-reduced-motion: reduce)'),contrast=matchMedia('(forced-colors: active)');
  let gl=null,prog=null,vao=null,tex=null,uniforms=null;
  let attempted=false,retired=false,pageAway=false,timer=0,raf=0,last=-Infinity,first=true,interactUntil=0,size='',clock=0;
  const reduce=()=>motion.matches||document.body.dataset.appearanceReduce==='true';
  const drawable=()=>!retired&&!document.hidden&&!pageAway&&!contrast.matches&&document.body.dataset.positioned!=='true';
  function stop(){if(timer)clearTimeout(timer);if(raf)cancelAnimationFrame(raf);timer=raf=0;}
  function release(){
    stop();
    try{if(gl&&prog)gl.deleteProgram(prog);if(gl&&vao)gl.deleteVertexArray(vao);if(gl&&tex)gl.deleteTexture(tex);}catch{}
    try{gl?.getExtension('WEBGL_lose_context')?.loseContext();}catch{}
    gl=prog=vao=tex=uniforms=null;
  }
  function fallback(kind){if(retired)return;retired=true;release();restoreLayer(kind);}
  function shader(kind,src){
    const sh=gl.createShader(kind);if(!sh)throw Error('shader');
    gl.shaderSource(sh,src);gl.compileShader(sh);
    if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS)){gl.deleteShader(sh);throw Error('shader');}
    return sh;
  }
  function setUniform(name,value){
    const at=uniforms[name];if(at==null)return;
    if(Array.isArray(value))gl.uniform2f(at,...value);
    else if(name==='uMode'||name==='uSteps'||name==='uBackground')gl.uniform1i(at,value);
    else gl.uniform1f(at,value);
  }
  function active(now){
    const body=document.body.dataset;
    return orb.dataset.drag==='dragging'||now<interactUntil||body.phase==='thinking'||
      body.phase==='acting'||body.phase==='listening'||body.voiceAttention==='listening';
  }
  function schedule(immediate=false){
    if(!drawable()||!prog)return;
    if(immediate&&timer){clearTimeout(timer);timer=0;}
    if(timer||raf)return;
    const now=performance.now(),step=originalFrameInterval(active(now),reduce());
    if(!immediate&&!step)return;
    const delay=Math.max(0,last+Math.max(16,step)-now);
    if(delay<=1)raf=requestAnimationFrame(draw);
    else timer=setTimeout(()=>{timer=0;if(drawable())raf=requestAnimationFrame(draw);},delay);
  }
  function draw(t){
    raf=0;metrics?.callback();
    if(!drawable()||!prog)return;
    try{
      const {width,height}=originalViewport(innerHeight<=350),key=width+':'+height;
      // Time advances only with actual draws; after hiding, avoid a
      // giant animation step. Reduced-motion presents an original still.
      if(Number.isFinite(last)&&!reduce())clock+=Math.min(.10,Math.max(0,(t-last)/1000));
      const seconds=reduce()?0:clock;
      if(size!==key){canvas.width=width;canvas.height=height;gl.viewport(0,0,width,height);
        for(const [name,value] of Object.entries(originalUniforms(width,height,seconds)))setUniform(name,value);size=key;}
      else{setUniform('uTime',seconds);setUniform('uRot',.2*seconds);}
      gl.drawArrays(gl.TRIANGLES,0,3);
      if(gl.isContextLost()||(first&&gl.getError()!==gl.NO_ERROR))throw Error('render');
    }catch{fallback('unknown');return;}
    last=t;first=false;canvas.hidden=false;
    const key=orb.dataset.visualPose||'calm';if(orb.dataset.referencePose!==key)orb.dataset.referencePose=key;
    metrics?.threeDraw();schedule();
  }
  function start(){
    if(retired||attempted||prog||!drawable())return;
    attempted=true;let vs=null,fs=null;
    try{
      gl=canvas.getContext('webgl2',{alpha:true,premultipliedAlpha:true,antialias:false,depth:false,
        stencil:false,preserveDrawingBuffer:false,powerPreference:'low-power',failIfMajorPerformanceCaveat:true});
      if(!gl){fallback('unknown');return;}
      const kind=localGpuClass(gl);if(kind!=='hardware'){fallback(kind);return;}
      canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();fallback('unknown');},{once:true});
      vs=shader(gl.VERTEX_SHADER,VERT);fs=shader(gl.FRAGMENT_SHADER,FRAG);
      prog=gl.createProgram();if(!prog)throw Error('program');
      gl.attachShader(prog,vs);gl.attachShader(prog,fs);gl.linkProgram(prog);
      if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error('link');
      gl.deleteShader(vs);vs=null;gl.deleteShader(fs);fs=null;gl.useProgram(prog);
      vao=gl.createVertexArray();if(!vao)throw Error('vertex array');gl.bindVertexArray(vao);
      tex=gl.createTexture();if(!tex)throw Error('texture');gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,tex);
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([0,0,0,0]));
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
      uniforms=Object.fromEntries(Object.keys(originalUniforms(176,139,0)).map(n=>[n,gl.getUniformLocation(prog,n)]));
      schedule(true);
    }catch{try{if(gl&&vs)gl.deleteShader(vs);if(gl&&fs)gl.deleteShader(fs);}catch{}fallback('unknown');}
  }
  function change(){
    if(retired)return;
    if(contrast.matches){fallback('unknown');return;}
    if(!drawable()){
      stop();last=-Infinity;
      if(document.body.dataset.positioned==='true'){canvas.hidden=true;delete orb.dataset.referencePose;}
      return;
    }
    if(!prog){start();return;}schedule(true);
  }
  try{
    if(!orb||!canvas||!metrics){fallback('unknown');return;}
    new MutationObserver(change).observe(document.body,{attributes:true,attributeFilter:['data-phase','data-voice-attention','data-positioned','data-appearance-reduce']});
    new MutationObserver(change).observe(orb,{attributes:true,attributeFilter:['data-visual-pose','data-drag']});
    orb.addEventListener('click',e=>{if(e.isTrusted){interactUntil=performance.now()+700;schedule(true);}});
    for(const m of [motion,contrast])m.addEventListener('change',change);
    window.addEventListener('resize',change,{passive:true});
    document.addEventListener('visibilitychange',change);
    window.addEventListener('pagehide',()=>{pageAway=true;stop();last=-Infinity;});
    window.addEventListener('pageshow',()=>{pageAway=false;change();});
    if(contrast.matches)fallback('unknown');else start();
  }catch{fallback('unknown');}
}
