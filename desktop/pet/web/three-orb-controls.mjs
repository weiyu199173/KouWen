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
  return interacting||state==='active'||state==='listening'?34:84;
}
export function rasterBudget(compact,dpr){
  const width=compact?112:184,height=Math.round(width*300/380);
  const pixelRatio=Number.isFinite(dpr)?Math.min(1.5,Math.max(1,dpr)):1;
  return {width,height,pixelRatio};
}
