// Independent Three.js r180 visual study. No authority or external assets.
// Original geometry in true depth: one black glass sphere, one transparent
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
varying vec3 viewNormal;
varying vec3 viewPos;
float ellipse(vec2 p, vec2 center, vec2 radius,float angle){
  vec2 q=p-center;
  float s=sin(angle),c=cos(angle);
  q=mat2(c,-s,s,c)*q/radius;
  return exp(-dot(q,q)*2.2);
}
void main(){
  vec3 n=normalize(viewNormal),v=normalize(-viewPos);
  vec2 p=n.xy;
  float edge=1.-clamp(dot(n,v),0.,1.);
  float rim=pow(edge,5.8);
  float left=smoothstep(-.12,.94,-p.x);
  float right=smoothstep(.35,1.,p.x);
  float top=smoothstep(.48,1.,p.y);
  vec3 color=vec3(.0011,.00105,.00165);
  // Cool obsidian in the broad face; polished glass reflection rather than
  // a diffuse brown solid. The studio patch is a soft white-pink ellipse.
  color+=vec3(.004,.004,.006)*ellipse(p,vec2(-.22,.18),vec2(.72,.62),-.25);
  color+=vec3(.025,.019,.023)*ellipse(p,vec2(-.45,.52),vec2(.37,.22),.49);
  float mainLight=ellipse(p,vec2(-.43,.51),vec2(.24,.115),.49);
  float broadLight=ellipse(p,vec2(-.45,.52),vec2(.37,.19),.49);
  color+=vec3(.53,.44,.46)*mainLight+vec3(.040,.029,.035)*broadLight;
  // A tight, asymmetric copper-rose glint, not an inflated brown rim.
  color+=rim*vec3(.095,.034,.025)*(left*.55+right*.18+top*.37);
  color+=pow(edge,10.)*vec3(.23,.116,.093)*(left*.55+top*.42+right*.15);
  color+=vec3(.012,.009,.014)*ellipse(p,vec2(.70,.10),vec2(.15,.48),-.12);
  float reflected=exp(-pow((p.y+.49+.11*p.x*p.x)/.011,2.));
  reflected*=(1.-smoothstep(.22,.81,abs(p.x)))*smoothstep(.12,.53,n.z);
  color+=vec3(.038,.016,.010)*reflected;
  gl_FragColor=vec4(color,1.);
  #include <colorspace_fragment>
}`;
const DISC_VERT = `
varying vec2 planeUV;
void main(){
  planeUV=uv*2.-1.;
  vec3 p=position;
  // Art-directed vertical warp of the inner fluid. The rear material rises
  // toward the lensed image; the near material falls slightly below it.
  float r=length(p.xy);
  float inner=exp(-pow((r-1.34)/.62,2.));
  float far=smoothstep(.02,1.0,p.y),near=smoothstep(.02,1.0,-p.y);
  p.z+=inner*(.36*far-.22*near);
  gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
}
`;
const DISC_FRAG = `
uniform float time;
uniform float energy;
uniform float wave;
varying vec2 planeUV;
float strand(float x,float r,float w){
  float a=max(w,fwidth(x)*.78);
  return exp(-pow((x-r)/a,2.));
}
void main(){
  float r=length(planeUV)*2.57;
  float a=atan(planeUV.y,planeUV.x);
  // Differential angular flow: the inner material moves faster than
  // the outer filaments. All motion is an inexpensive shader phase.
  float f0=a-time*(.22+.36*(2.57-r));
  float f1=a-time*(.43+.66*(2.57-r));
  float warp=.023*sin(7.*f0+9.*r)+.011*sin(18.*f1-7.*r);
  float q=r+warp;
  float env=smoothstep(1.025,1.15,r)*(1.-smoothstep(2.42,2.58,r));
  float broad=exp(-pow((r-1.78)/.48,2.));
  float shear=.50+.50*sin(72.*q+5.2*sin(4.*f0)+2.3*sin(13.*f1));
  float turbulence=.5+.5*sin(147.*q+7.*f1+2.7*sin(9.*f0+10.*r));
  float spots=pow(.5+.5*sin(3.*f0+11.*r),5.);
  float peaks=pow(.5+.5*sin(7.*f1-15.*q),9.);
  // A wider *transparent* luminous belt under several separated narrow
  // white-gold streams. Gradients fade toward both radial edges.
  float stream=.55*strand(q,1.23,.025)+.84*strand(q,1.43,.036)+.75*strand(q,1.69,.032)
               +.92*strand(q,1.94,.036)+.58*strand(q,2.19,.028)+.34*strand(q,2.38,.018);
  float flow=.60+.27*sin(2.*f0+.65)+.16*sin(11.*f1+7.*r);
  float threads=stream*(flow+.35*spots+.25*peaks);
  // Two wider luminous ridges roll through the softer fluid. Their
  // highlights travel at different angular speeds rather than blinking
  // an entire rigid ring; the leading soft tails stay translucent.
  float spine1=strand(q,1.43,.062)*(.51+.49*pow(.5+.5*sin(2.*f0+.80),3.));
  float spine2=strand(q,1.94,.058)*(.47+.53*pow(.5+.5*sin(3.*f1-.87),3.));
  float spine=clamp(spine1+spine2,0.,1.);
  float fine=pow(shear,5.)*(.48+.52*turbulence);
  float echo=wave*strand(r,2.31+.20*(1.-wave),.025)*(.28+.72*smoothstep(-.2,.85,-planeUV.x));
  // Brightest narrow inner stream is not an opaque ring: the sphere
  // itself provides the black silhouette and clips this warped flow.
  float innerGlow=strand(q,1.135,.053)*(.68+.32*pow(.5+.5*sin(4.*f1),4.));
  float core=clamp(threads+fine*broad*.34+spine*.57+innerGlow*.86+echo,0.,1.);
  float diffuse=broad*(.22+.24*shear+.10*turbulence);
  float alpha=env*(.12+diffuse+.83*core)*energy;
  vec3 copper=vec3(.27,.079,.038),rose=vec3(.68,.245,.125);
  vec3 champagne=vec3(1.0,.86,.72);
  vec3 radiant=mix(copper,rose,clamp(.4*broad+.35*shear,0.,1.));
  radiant=mix(radiant,champagne,clamp(core*.90+.21*spots,0.,1.));
  gl_FragColor=vec4(radiant,clamp(alpha,0.,.95));
  #include <colorspace_fragment>
}`;
const LENS_VERT = `
varying vec2 lensUV;
void main(){lensUV=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}
`;
const LENS_FRAG = `
uniform float time;
uniform float energy;
varying vec2 lensUV;
void main(){
  // A bent image of the hot inner disc around BOTH sides of the black
  // silhouette, approximated artistically; not an independent planet halo.
  float a=lensUV.x*6.2831853,u=lensUV.y;
  float vertical=abs(sin(a)),upper=.57+.43*smoothstep(-.10,.22,sin(a));
  float junction=.43+.57*smoothstep(.02,.55,vertical);
  float flow=a-time*(.6+.8*(1.-u));
  float hot=.59+.41*pow(.5+.5*sin(flow*5.+u*7.),4.);
  float fill=exp(-pow((u-.40)/.36,2.));
  float photon=exp(-pow((u-(.14+.018*sin(7.*flow)))/.075,2.));
  float second=exp(-pow((u-(.43+.026*sin(6.*flow-u*7.)))/.10,2.));
  float outer=exp(-pow((u-.72)/.10,2.));
  float silk=clamp(photon*.98+second*.77+outer*.24,0.,1.);
  float alpha=(.19*fill+.89*silk)*junction*upper*hot*energy;
  vec3 color=mix(vec3(.43,.13,.067),vec3(1.0,.87,.69),clamp(photon+.84*second+.30*outer,0.,1.));
  gl_FragColor=vec4(color,clamp(alpha,0.,.95));
  #include <colorspace_fragment>
}`;
const POINT_VERT = `
uniform float scale;
uniform float time;
varying float dim;
attribute float shade;
void main(){
  dim=shade;
  float radius=length(position.xy);
  float a=time*(.08+.25*(2.57-radius));
  vec2 p=mat2(cos(a),sin(a),-sin(a),cos(a))*position.xy;
    float inner=exp(-pow((radius-1.34)/.62,2.));
  float bend=inner*(.36*smoothstep(.02,1.,p.y)-.22*smoothstep(.02,1.,-p.y));
  gl_Position=projectionMatrix*modelViewMatrix*vec4(p,position.z+bend,1.0);
  gl_PointSize=scale*(.7+shade*1.65);
}
`;
const POINT_FRAG = `
uniform float energy;
varying float dim;
void main(){float d=length(gl_PointCoord-.5)*2.;float f=1.-smoothstep(.2,1.,d);
  vec3 c=mix(vec3(.04,.018,.009),vec3(.93,.61,.37),dim);
  gl_FragColor=vec4(c,f*(.19+.58*dim)*energy);
  #include <colorspace_fragment>
}`;
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
export function orbVisualState(phase,attention){
  if(attention==='standby'&&['idle','done','listening'].includes(phase))return 'standby';
  if(attention==='listening'&&['idle','done','listening'].includes(phase)||phase==='listening')return 'listening';
  if(phase==='thinking'||phase==='acting')return 'active';
  if(phase==='stopping'||phase==='error'||phase==='paused')return 'quiet';
  if(phase==='done')return 'settled';
  return 'standby';
}
export function makeOrbScene(THREE){
  const scene=new THREE.Scene(), camera=new THREE.OrthographicCamera(-2.81,2.81,2.21,-2.21,.1,20);
  camera.position.set(0,0,8);camera.lookAt(0,0,0);
  const ballGeo=new THREE.SphereGeometry(.99,64,48);
  const ballMat=new THREE.ShaderMaterial({vertexShader:VERT,fragmentShader:GLASS,depthWrite:true});
  const ball=new THREE.Mesh(ballGeo,ballMat);ball.position.y=.13;scene.add(ball);
  const lensPos=[],lensUV=[],lensIndex=[];
  for(let i=0;i<=96;i++){
    const t=i/96,a=Math.PI*2*t;
    for(let k=0;k<=1;k++){
      const curve=.91+.09*Math.abs(Math.sin(a));
      const r=1.005+(.30+.12*Math.abs(Math.sin(a)))*k;
      // At the horizontal junctions the lensed streams approach the
      // bright inner plane. Broadest on the upper/lower silhouette.
      const x=Math.cos(a)*r*1.045,y=Math.sin(a)*r*curve;
      lensPos.push(Math.cos(Math.PI/10)*x-Math.sin(Math.PI/10)*y,
        .13+Math.sin(Math.PI/10)*x+Math.cos(Math.PI/10)*y,-.72);
      lensUV.push(t,k);
    }
    if(i<96){const j=i*2;lensIndex.push(j,j+1,j+2,j+1,j+3,j+2);}
  }
  const lensGeo=new THREE.BufferGeometry();
  lensGeo.setAttribute('position',new THREE.Float32BufferAttribute(lensPos,3));
  lensGeo.setAttribute('uv',new THREE.Float32BufferAttribute(lensUV,2));
  lensGeo.setIndex(lensIndex);
  const lensMat=new THREE.ShaderMaterial({vertexShader:LENS_VERT,fragmentShader:LENS_FRAG,
    uniforms:{time:{value:0},energy:{value:.8}},transparent:true,depthWrite:false,depthTest:true,side:THREE.DoubleSide});
  const lens=new THREE.Mesh(lensGeo,lensMat);scene.add(lens);
  const diskGroup=new THREE.Group();diskGroup.position.y=-.12;diskGroup.rotation.set(-Math.PI*76/180,0,0);
  // Rotate the tilted plane in world screen space so right-hand side rises.
  const tilt=new THREE.Group();tilt.rotation.z=Math.PI*18/180;tilt.add(diskGroup);scene.add(tilt);
  const diskGeo=new THREE.PlaneGeometry(5.16,5.16,32,32);
  const diskMat=new THREE.ShaderMaterial({
    vertexShader:DISC_VERT,fragmentShader:DISC_FRAG,uniforms:{time:{value:0},energy:{value:.66},wave:{value:0}},
    transparent:true,depthTest:true,depthWrite:false,side:THREE.DoubleSide
  });
  const disk=new THREE.Mesh(diskGeo,diskMat);diskGroup.add(disk);
  let seed=0x5a172d1;
  const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
  const pos=[],shade=[];
  for(let i=0;i<72;i++){
    const a=random()*Math.PI*2,r=1.29+random()*1.20;
    pos.push(Math.cos(a)*r,Math.sin(a)*r,.003+(random()-.5)*.055);
    shade.push(random());
  }
  const moteGeo=new THREE.BufferGeometry();
  moteGeo.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
  moteGeo.setAttribute('shade',new THREE.Float32BufferAttribute(shade,1));
  const moteMat=new THREE.ShaderMaterial({vertexShader:POINT_VERT,fragmentShader:POINT_FRAG,
    uniforms:{scale:{value:1.35},energy:{value:.66},time:{value:0}},transparent:true,depthWrite:false,depthTest:true});
  const motes=new THREE.Points(moteGeo,moteMat);diskGroup.add(motes);
  function update({seconds,state,intensity=1,reduced=false,ratio=1}){
    const t=reduced?0:seconds;
    const pulse=(1-Math.cos(t*2*Math.PI/(state==='listening'?2.8:5.4)))*.5;
    const next=state==='listening'?1.12+.12*pulse:state==='active'?.99+.15*pulse:
      state==='quiet'?.61:state==='settled'?.88:.79+.12*pulse;
    diskMat.uniforms.time.value=t;
    diskMat.uniforms.energy.value=clamp(next*intensity,.24,1.18);
    diskMat.uniforms.wave.value=state==='listening'&&!reduced?Math.pow((1-Math.cos(t*2.4))*.5,5)*.30:0;
    diskGroup.scale.setScalar(state==='listening'?1+.026*pulse:state==='active'?1+.012*pulse:1);
    moteMat.uniforms.time.value=t*(state==='active'?1.34:1);
    lensMat.uniforms.time.value=t;lensMat.uniforms.energy.value=diskMat.uniforms.energy.value*.90;
    moteMat.uniforms.scale.value=clamp(ratio,1,1.5)*1.25;
    moteMat.uniforms.energy.value=diskMat.uniforms.energy.value;
  }
  return {scene,camera,update,dispose(){
    ballGeo.dispose();ballMat.dispose();lensGeo.dispose();lensMat.dispose();diskGeo.dispose();diskMat.dispose();moteGeo.dispose();moteMat.dispose();
  }};
}
