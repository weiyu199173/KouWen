import {createOrbMotionAnimator} from './three-orb-controls.mjs';
// Independent Three.js r180 visual study. No authority or external assets.
// Original geometry in true depth: one opaque black silhouette, one transparent
// tilted thin radial disc, and a very small set of softly glowing motes.
const VERT = `
varying vec3 viewNormal;
varying vec3 viewPos;
void main(){
  vec4 p=modelViewMatrix*vec4(position,1.0);
  viewPos=p.xyz;
  viewNormal=normalize(normalMatrix*normal);
  gl_Position=projectionMatrix*p;
}`;
const GLASS = `
void main(){gl_FragColor=vec4(0.,0.,0.,1.);
  #include <colorspace_fragment>
}`;
// Simple optically thicker interior / progressively thin outer sheet.
// Shared by the existing disc plane and motes, same physical axis.
// It is a bounded tapered fold, not a volumetric fluid or extra surface.
const DISC_BEND = `
float discHeight(vec2 p){
  float r=length(p);
  float inner=exp(-pow((r-1.23)/.48,2.))*(1.-smoothstep(1.75,2.52,r));
  float far=smoothstep(.02,1.,p.y),near=smoothstep(.02,1.,-p.y);
  return inner*(.55*far-.34*near);
}
`;
const DISC_VERT = `
varying vec2 planeUV;
${DISC_BEND}
void main(){
  planeUV=uv*2.-1.;
  vec3 p=position;
  p.z+=discHeight(p.xy);
  gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
}
`;
// Same material/flow for every image of the disc. Adapted limited
// differential orbit, wrapped streaks, radial temperature and Doppler
// expressions from MakkiShizu/dsh-blackhole dbe2e5a (MIT), incorporating
// s13k/ghostty-blackhole. Original helper text and license retained in
// dsh-blackhole-mit/LICENSE. No original full ray-tracer in this renderer.
const FLOW_PHASE = `
float orbitalRadius(float r){return mix(2.45,7.0,clamp((r-1.005)/1.565,0.,1.));}
float orbitalRate(float r){
  float rc=orbitalRadius(r),rin=2.2;
  float kep=pow(rin/rc,1.5);
  float gloc=sqrt(max(1.0-1.5/rc,0.02));
  // Keep the user's visibly flowing animation, not the original
  // demo's time dilation: one azimuth clock with radius-dependent rate.
  return .18+2.3*kep*gloc;
}
`;
const ACCRETION_FIELD = `
uniform float time;
uniform float energy;
uniform float wave;
uniform float inclination;
uniform float paletteMode;
uniform float inwardPhase;
${FLOW_PHASE}
float hash21(vec2 p) {
    p = fract(p * vec2(234.34, 435.345));
    p += dot(p, p + 34.23);
    return fract(p.x * p.y);
}

float vnoiseWrapY(vec2 p, float perY) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float y0 = mod(i.y, perY), y1 = mod(i.y + 1.0, perY);
    return mix(mix(hash21(vec2(i.x, y0)), hash21(vec2(i.x + 1.0, y0)), f.x),
               mix(hash21(vec2(i.x, y1)), hash21(vec2(i.x + 1.0, y1)), f.x),
               f.y);
}

vec3 blackbody(float T) {
    float t = clamp(T, 1500.0, 40000.0) / 100.0;
    float r = t <= 66.0 ? 1.0 : clamp(1.292936 * pow(t - 60.0, -0.1332047), 0.0, 1.0);
    float g = t <= 66.0 ? clamp(0.3900816 * log(t) - 0.6318414, 0.0, 1.0)
                        : clamp(1.1298909 * pow(t - 60.0, -0.0755148), 0.0, 1.0);
    float b = t >= 66.0 ? 1.0 : (t <= 19.0 ? 0.0 : clamp(0.5432068 * log(t - 10.0) - 1.1962540, 0.0, 1.0));
    return vec3(r, g, b);
}


float strand(float x,float r,float w){
  float a=max(w,fwidth(x)*.69);
  return exp(-pow((x-r)/a,2.));
}
struct DiscSample {vec3 color;float alpha;};
DiscSample sampleAccretion(float r,float a){
  // Both the direct plane and the bent image sample exactly this
  // physical azimuth/radius. The radial winding shapes the same phase,
  // rather than independently rotating the foreground and rear arc.
  float rc=orbitalRadius(r),rin=2.2;
  float f=a-time*orbitalRate(r);
  float turns=f/6.2831853;
  float swirl=rc*7.0*.12;
  float streaks=vnoiseWrapY(vec2(rc*2.8,turns*19.+swirl*3.),19.)*.65+
                vnoiseWrapY(vec2(rc*1.,turns*9.+swirl*1.5+7.),9.)*.35;
  float q=r+.024*sin(5.*f+7.*r)+.010*sin(17.*f-8.*r);
  float env=smoothstep(1.005,1.13,r)*(1.-smoothstep(2.33,2.57,r));
  float heat=exp(-pow((r-1.28)/.43,2.));
  float belt=exp(-pow((r-1.67)/.62,2.));
  // Same integrated radial phase for every image; a growing phase
  // during thinking moves these existing light contours inward.
  float shear=.5+.5*sin(89.*q+inwardPhase+4.1*sin(3.*f)+2.2*sin(12.*f));
  float fine=.5+.5*sin(172.*q+1.7*inwardPhase+8.*f+2.1*sin(5.*f+10.*r));
  float hotSpot=pow(.5+.5*sin(3.*f+8.*r),5.);
  float sweep=.60+.40*pow(.5+.5*sin(2.*f-8.*r),3.);
  float hot=clamp(.97*strand(q,1.135,.056)+.83*strand(q,1.33,.078)
       +.67*strand(q,1.57,.069)+.42*strand(q,1.86,.045),0.,1.);
  float thin=.36*strand(q,1.99,.031)+.26*strand(q,2.21,.029)+.16*strand(q,2.39,.018);
  float plasma=clamp(hot*(.68+.31*sweep+.30*hotSpot)+thin+.22*pow(shear,5.)*belt,0.,1.);
  float echo=wave*strand(r,2.31+.20*(1.-wave),.025);
  float dense=clamp(.15+.57*heat+.26*belt+.13*shear*belt+.07*fine*belt+.10*streaks*belt,0.,1.);
  // Approximate gas direction projected through the one actual
  // inclination. Same shift and temperature for direct and bent images;
  // unlike the full upstream geodesic shader this is not ray physics.
  float gloc=sqrt(max(1.0-1.5/rc,.02));
  float beta=clamp(inversesqrt(max(2.*(rc-1.),.2)),0.,.99);
  float g=gloc/max(1.+beta*sin(inclination)*cos(a),.05);
  g=mix(1.,g,.35);
  float xpr=max(1.-sqrt(rin/rc),0.);
  float tprof=pow(rin/rc,.75)*pow(xpr,.25)/.488;
  float approach=.54+.46*smoothstep(.76,1.22,g);
  float alpha=env*(dense+.95*plasma+.15*hotSpot*heat+echo)*energy*(.81+.43*approach);
  // Palette only: same thermal/approach coefficients, opacity and phase.
  // Gold keeps green proportionally high and blue low: on white the
  // translucent flame stays honey/amber instead of rose-pink. Cold maps
  // this SAME temperature field to cyan/blue rather than purple.
  bool cold=paletteMode>.5;
  vec3 thermal=blackbody(7400.*tprof*g);
  float tint=clamp(dot(thermal,vec3(.333333)),0.,1.);
  vec3 ember=cold?vec3(.012,.16,.52):vec3(.68,.22,.018);
  vec3 amber=cold?vec3(.035,.43,.95):vec3(1.,.48,.045);
  vec3 warm=cold?mix(vec3(.14,.58,1.),vec3(.33,.84,1.),tint)
                 :mix(vec3(1.,.71,.18),vec3(1.,.86,.36),tint);
  vec3 whiteHot=cold?mix(vec3(.61,.86,1.),vec3(.94,.99,1.),approach)
                     :mix(vec3(1.,.95,.72),vec3(1.,1.,.94),approach);
  vec3 color=mix(ember,amber,clamp(.44+.51*belt+.15*shear,0.,1.));
  color=mix(color,warm,clamp(.72*heat+.22*shear,0.,1.));
  color=mix(color,whiteHot,clamp(plasma*.93+heat*.44,0.,1.));
  // White desktop readability without reading the desktop: preserve the
  // inner white-hot light, but give the OUTER flowing warm material a
  // little real amber/copper depth between luminous strata. This follows
  // the same azimuthal/shearing field and falls away within existing r,
  // rather than making a dark outline, uniform ring or opaque backdrop.
  if(!cold){
    float outer=smoothstep(1.66,1.96,r)*(1.-smoothstep(2.39,2.57,r));
    float warmLane=outer*(.24+.76*pow(1.-shear,2.3))*(.65+.35*streaks);
    vec3 copper=mix(vec3(.18,.052,.007),vec3(.36,.139,.019),approach);
    color=mix(color,copper,clamp(.98*warmLane,0.,1.));
    alpha+=.39*warmLane*env*energy;
    // Gentle self shading of the SAME luminous substance, not a
    // desktop shadow: recess far-side layers and the innermost lip.
    // Keep foreground highlights and alpha/geometry untouched.
    float rear=smoothstep(.04,.95,sin(a));
    float lip=exp(-pow((r-1.075)/.15,2.));
    float groove=pow(1.-shear,3.)*belt;
    float depth=1.-(.22*rear*(.55+.45*belt)+.11*lip+.07*groove);
    color*=depth;
  }
  return DiscSample(color,clamp(alpha,0.,.99));
}
`;
const DISC_FRAG = `
varying vec2 planeUV;
${ACCRETION_FIELD}
void main(){
  float r=length(planeUV)*2.57,a=atan(planeUV.y,planeUV.x);
  DiscSample light=sampleAccretion(r,a);
  // Only a slight coverage lift in the near foreground; geometry,
  // orbital speed and the shared emission field remain unchanged.
  float nearPath=1.+.06*smoothstep(.05,.60,-sin(a));
  gl_FragColor=vec4(light.color,clamp(light.alpha*nearPath,0.,.99));
  #include <colorspace_fragment>
}`;
const LENS_VERT = `
varying vec2 lensUV;
uniform float inclination;
uniform float axisFit;
void main(){
  lensUV=uv;
  // Reproject the SAME azimuth/radius with the same current inclination
  // as the direct plane. The 76-degree original geometry at rest is
  // unchanged; no separate arc tilt or mesh rebuilding per transition.
  float a=uv.x*6.28318530718,minor=cos(inclination);
  float curve=minor+(1.-minor)*(.91+.09*abs(sin(a)));
  // Common carrier fit protects a steep roll from clipping. The black
  // horizon remains full size, so retain the same physically facing
  // inner light ridge instead of shrinking that ridge behind the
  // shadow. Its tail and all phases remain on the same fitted axis.
  float r=1.001/max(axisFit,.70)+(.40+.17*abs(sin(a)))*uv.y;
  vec3 p=vec3(cos(a)*r*1.045,sin(a)*r*curve,position.z);
  gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
}
`;
const LENS_FRAG = `
uniform float opticalEdge;
varying vec2 lensUV;
${ACCRETION_FIELD}
void main(){
  // This curved image maps its azimuth/radius to the SAME inner
  // annulus. Only path coverage falls off; no separate halo colour,
  // independent spin or independently inclined ring exists.
  float a=lensUV.x*6.2831853,u=lensUV.y;
  float r=1.13+.78*u;
  // An optional local optical hint in the outer, fading bent image:
  // perturb only the existing disc's own sampled material coordinate.
  // Nothing samples the actual desktop behind the transparent canvas.
  float edgeBand=smoothstep(.28,.42,u)*(1.-smoothstep(.60,.74,u));
  float phase=a-time*orbitalRate(r);
  float bend=clamp(opticalEdge,0.,1.)*edgeBand;
  DiscSample light=sampleAccretion(r+.052*bend*sin(5.*phase+12.*u),
                                  a+.043*bend*sin(3.*phase-8.*u));
  float vertical=abs(sin(a));
  // A SINGLE continuous bent-disc light image: one hot inner crest
  // with a monotonically fading transparent optical tail. No secondary
  // outer Gaussian peak or dark slit that makes another complete ring.
  // Retain the accepted warm image's precise main-ridge width and
  // brightness; only replace its separate outer peak/gap with a fade.
  float innerRidge=exp(-pow((u-.11)/.14,2.));
  float layering=clamp(.42+.60*innerRidge,0.,1.)*
                 (1.-smoothstep(.30,.76,u));
  float farAttenuation=.77+.23*smoothstep(-.18,.3,sin(a));
  float path=(.58+.42*smoothstep(.015,.47,vertical))*farAttenuation*
      (1.-smoothstep(.48,1.,u))*layering;
  // Only tint the already-covered, locally distorted light. This
  // adds NO standalone opacity or white/blue outer specular circle.
  float tint=bend*.055*pow(.5+.5*sin(3.*phase+1.9),4.);
  vec3 glancing=paletteMode>.5?vec3(.48,.82,1.):vec3(1.,.87,.43);
  vec3 color=mix(light.color,glancing,tint);
  gl_FragColor=vec4(color,light.alpha*path);
  #include <colorspace_fragment>
}`;
const POINT_VERT = `
uniform float scale;
uniform float time;
varying float dim;
varying float moteVisibility;
attribute float shade;
attribute float infall;
attribute float variation;
${FLOW_PHASE}
${DISC_BEND}
void main(){
  dim=clamp(shade*(.91+.18*variation),0.,1.);
  float radius=length(position.xy);
  float a=time*orbitalRate(radius)*mix(.87,1.13,variation),height=position.z;
  vec2 source=position.xy;
  moteVisibility=1.;
  // Reassign only five of the existing 72 motes. Uneven phase offsets
  // mean usually zero or one falling speck, occasionally two. It enters
  // at the existing outer disc radius, curves/accelerates inward then
  // fades before disappearing into the depth-tested black silhouette.
  // Off-cycle particles are fully transparent; no trail mesh/draw.
  if(infall>0.){
    float cycle=fract(time*.057+infall);
    float q=clamp(cycle/.185,0.,1.);
    float progress=q*(.28+.72*q);
    float r=mix(radius,.88,progress);
    source*=r/max(radius,.001);
    radius=r;
    a+=.85*q+1.85*q*q;
    height*=1.-q;
    moteVisibility=smoothstep(0.,.13,q)*(1.-smoothstep(.71,1.,q));
  }
  vec2 p=mat2(cos(a),sin(a),-sin(a),cos(a))*source;
  float bend=discHeight(p);
  gl_Position=projectionMatrix*modelViewMatrix*vec4(p,height+bend,1.0);
  gl_PointSize=scale*(.7+shade*1.65)*(.89+.22*variation);
}
`;
const POINT_FRAG = `
uniform float energy;
uniform float paletteMode;
varying float dim;
varying float moteVisibility;
void main(){float d=length(gl_PointCoord-.5)*2.;float f=1.-smoothstep(.2,1.,d);
  vec3 c=paletteMode>.5?mix(vec3(.009,.025,.06),vec3(.27,.69,1.),dim)
                        :mix(vec3(.04,.022,.004),vec3(.96,.72,.22),dim);
  gl_FragColor=vec4(c,f*(.19+.58*dim)*energy*moteVisibility);
  #include <colorspace_fragment>
}`;
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
// Original native 178x142 rounded hit region with 176x139 visual
// canvas. A 160px disc cannot stand vertically at full width. Fit the
// complete luminous system smoothly within a conservative inner capsule;
// the black event horizon, canvas, Gtk window and input geometry never
// shrink or move as a side effect. The capsule is the Minkowski sum of an
// 18px horizontal segment and an inscribed regular polygon. Its planes
// bound every pixel direction; leave spare room for the biggest mote.
const FIT_STEPS=24,FIT_RADIUS=68.5*Math.cos(Math.PI/FIT_STEPS);
const fitAxes=Array.from({length:FIT_STEPS},(_,i)=>{
  const a=i*2*Math.PI/FIT_STEPS;return [Math.cos(a),Math.sin(a)];
});
export function fitOpticalPose(roll,inclination,scale,offsetX=0,offsetY=0){
  const co=Math.cos(roll),si=Math.sin(roll),ci=Math.cos(inclination),sn=Math.sin(inclination);
  const xpx=176/5.62,ypx=139/4.42*.95,cx=offsetX*xpx,cy=(.13+offsetY)*139/4.42;
  let limit=scale;
  for(const [nx,ny] of fitAxes){
    const ap=xpx*nx*co+ypx*ny*si,bp=-xpx*nx*si+ypx*ny*co;
    const plane=Math.hypot(ap,bp*ci),depth=Math.abs(bp*sn);
    // Outer sheet and high particle support; inner fold is thick but
    // narrower. The facing bent-image radius is smaller than either.
    const support=Math.max(2.59*plane+.25*depth,2.1*plane+.77*depth,1.66*Math.hypot(nx*xpx,ny*ypx));
    const room=18*Math.abs(nx)+FIT_RADIUS-nx*cx-ny*cy;
    if(support>0)limit=Math.min(limit,room/support);
  }
  return Math.max(0,limit);
}
export function orbVisualState(phase,attention){
  if(attention==='standby'&&['idle','done','listening'].includes(phase))return 'standby';
  if(attention==='listening'&&['idle','done','listening'].includes(phase)||phase==='listening')return 'listening';
  if(phase==='thinking'||phase==='acting')return 'active';
  if(phase==='stopping'||phase==='error'||phase==='paused')return 'quiet';
  if(phase==='done')return 'settled';
  return 'standby';
}
export function makeOrbScene(THREE,palette='warm',opticalEdge=true){
  if(!['warm','cold'].includes(palette)||typeof opticalEdge!=='boolean')throw Error('Unknown preview appearance');
  const scene=new THREE.Scene(), camera=new THREE.OrthographicCamera(-2.81,2.81,2.21,-2.21,.1,20);
  camera.position.set(0,0,8);camera.lookAt(0,0,0);
  const ballGeo=new THREE.SphereGeometry(.99,64,48);
  const ballMat=new THREE.ShaderMaterial({vertexShader:VERT,fragmentShader:GLASS,depthWrite:true});
  const ball=new THREE.Mesh(ballGeo,ballMat);ball.position.y=.13;scene.add(ball);
  // Compress the ENTIRE optical projection by only 5% vertically,
  // about its existing shadow center. No separately flattened ring,
  // change of camera/layout/hit geometry or repositioning of the ball.
  const oblate=.95;
  scene.scale.y=oblate;
  scene.position.y=ball.position.y*(1-oblate);
  // One actual optical system. Both direct plane and curved image
  // originate from the same shadow center and the same world/roll axis.
  const roll=Math.PI*18/180,inclination=Math.PI*76/180;
  const axis=new THREE.Group();axis.position.copy(ball.position);axis.rotation.z=roll;scene.add(axis);
  const flowUniforms={time:{value:0},inwardPhase:{value:0},energy:{value:.8},wave:{value:0},inclination:{value:inclination},paletteMode:{value:palette==='cold'?1:0},opticalEdge:{value:opticalEdge?1:0},axisFit:{value:1}};
  const lensPos=[],lensUV=[],lensIndex=[],projectedMinor=Math.cos(inclination);
  for(let i=0;i<=96;i++){
    const t=i/96,a=Math.PI*2*t;
    for(let k=0;k<=1;k++){
      const curve=projectedMinor+(1.-projectedMinor)*(.91+.09*Math.abs(Math.sin(a)));
      const r=1.001+(.40+.17*Math.abs(Math.sin(a)))*k;
      // The direct plane's inclination projects its minor axis. This
      // bent image unfolds that SAME azimuth toward the silhouette;
      // both join the plane at its shared horizontal axis, not an
      // independently rotated decorative ellipse.
      lensPos.push(Math.cos(a)*r*1.045,Math.sin(a)*r*curve,0);
      lensUV.push(t,k);
    }
    if(i<96){const j=i*2;lensIndex.push(j,j+1,j+2,j+1,j+3,j+2);}
  }
  const lensGeo=new THREE.BufferGeometry();
  lensGeo.setAttribute('position',new THREE.Float32BufferAttribute(lensPos,3));
  lensGeo.setAttribute('uv',new THREE.Float32BufferAttribute(lensUV,2));
  lensGeo.setIndex(lensIndex);
  const lensMat=new THREE.ShaderMaterial({vertexShader:LENS_VERT,fragmentShader:LENS_FRAG,
    uniforms:flowUniforms,transparent:true,depthWrite:false,depthTest:true,side:THREE.DoubleSide});
  const lens=new THREE.Mesh(lensGeo,lensMat);lens.position.z=-.72;axis.add(lens);
  const diskGroup=new THREE.Group();diskGroup.rotation.set(-inclination,0,0);axis.add(diskGroup);
  const diskGeo=new THREE.PlaneGeometry(5.16,5.16,32,32);
  const diskMat=new THREE.ShaderMaterial({
    vertexShader:DISC_VERT,fragmentShader:DISC_FRAG,uniforms:flowUniforms,
    transparent:true,depthTest:true,depthWrite:false,side:THREE.DoubleSide
  });
  const disk=new THREE.Mesh(diskGeo,diskMat);diskGroup.add(disk);
  let seed=0x5a172d1;
  const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
  const pos=[],shade=[],infall=[],variation=[],offsets=[.04,.16,.36,.63,.84];
  for(let i=0;i<72;i++){
    const a=random()*Math.PI*2,r=1.29+random()*1.20;
    const z=.003+(random()-.5)*.055,brightness=random();
    const falling=i<offsets.length;
    const start=falling?2.32+.14*brightness:r;
    pos.push(Math.cos(a)*start,Math.sin(a)*start,falling?(i%2?-.19:.19):z);
    shade.push(falling?.72+.24*brightness:brightness);
    infall.push(falling?offsets[i]:0);
    // Per-particle variation does not consume the accepted position/
    // brightness RNG; preserve those existing 72 motes and five falls.
    variation.push(((i*37+11)%73)/72);
  }
  const moteGeo=new THREE.BufferGeometry();
  moteGeo.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
  moteGeo.setAttribute('shade',new THREE.Float32BufferAttribute(shade,1));
  moteGeo.setAttribute('infall',new THREE.Float32BufferAttribute(infall,1));
  moteGeo.setAttribute('variation',new THREE.Float32BufferAttribute(variation,1));
  const moteMat=new THREE.ShaderMaterial({vertexShader:POINT_VERT,fragmentShader:POINT_FRAG,
    uniforms:{scale:{value:1.35},energy:flowUniforms.energy,time:flowUniforms.time,paletteMode:flowUniforms.paletteMode},transparent:true,depthWrite:false,depthTest:true});
  const motes=new THREE.Points(moteGeo,moteMat);diskGroup.add(motes);
  const animator=createOrbMotionAnimator();
  function update({seconds,state,motion=null,hover=null,intensity=1,reduced=false,ratio=1}){
    const t=reduced?0:seconds;
    const pulse=(1-Math.cos(t*2*Math.PI/(state==='listening'?2.8:5.4)))*.5;
    const next=state==='listening'?1.12+.12*pulse:state==='active'?.99+.15*pulse:
      state==='quiet'?.61:state==='settled'?.88:.79+.12*pulse;
    // One faster clock for disc, lens and motes; frame/pulse budgets unchanged.
    const pose=motion?animator.advance(seconds,motion,reduced,hover):null;
    flowUniforms.time.value=pose?pose.phase:1.5*t;
    flowUniforms.inwardPhase.value=pose?pose.inwardPhase:0;
    flowUniforms.energy.value=clamp((pose?pose.energy:next)*intensity,.24,1.18);
    flowUniforms.wave.value=pose?pose.wave:state==='listening'&&!reduced?Math.pow((1-Math.cos(t*2.4))*.5,5)*.30:0;
    // Translate the entire visible optical system by only a few pixels
    // inside the existing shaped carrier. The sphere, disc and lens stay together.
    scene.position.x=pose?pose.offsetX:0;
    scene.position.y=ball.position.y*(1-oblate)+(pose?pose.offsetY:0);
    axis.rotation.z=pose?pose.roll:roll;
    flowUniforms.inclination.value=pose?pose.inclination:inclination;
    diskGroup.rotation.x=-flowUniforms.inclination.value;
    const requestedScale=pose?pose.scale:state==='listening'?1+.026*pulse:state==='active'?1+.012*pulse:1;
    // Same whole-axis fit for direct disc, bent image, and motes, not
    // a separate angular/sample warp or a larger transparent hit shape.
    const fit=fitOpticalPose(axis.rotation.z,flowUniforms.inclination.value,
      requestedScale,pose?pose.offsetX:0,pose?pose.offsetY:0);
    axis.scale.setScalar(fit);
    flowUniforms.axisFit.value=fit/requestedScale;
    moteMat.uniforms.scale.value=clamp(ratio,1,1.5)*1.25;
  }
  return {scene,camera,update,dispose(){
    ballGeo.dispose();ballMat.dispose();lensGeo.dispose();lensMat.dispose();diskGeo.dispose();diskMat.dispose();moteGeo.dispose();moteMat.dispose();
  }};
}
