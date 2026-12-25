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
  float rim=pow(edge,3.3);
  float left=smoothstep(-.12,.94,-p.x);
  float right=smoothstep(.35,1.,p.x);
  float top=smoothstep(.48,1.,p.y);
  vec3 color=vec3(.0012,.0009,.0015);
  // Slightly cooler, almost black center; a very subdued broad studio
  // reflection, without diffuse plastic opacity or any facial motifs.
  color+=vec3(.004,.003,.0047)*ellipse(p,vec2(-.28,.23),vec2(.72,.62),-.25);
  color+=vec3(.028,.012,.013)*ellipse(p,vec2(-.48,.51),vec2(.34,.215),.54);
  float mainLight=ellipse(p,vec2(-.44,.52),vec2(.245,.106),.54);
  float broadLight=ellipse(p,vec2(-.46,.52),vec2(.34,.19),.54);
  color+=vec3(.68,.55,.54)*mainLight + vec3(.055,.025,.029)*broadLight;
  // Tiny asymmetric copper-rose edge glints, never a complete bright outline.
  color+=rim*vec3(.20,.079,.055)*(left*.70+right*.24+top*.42);
  color+=pow(edge,8.)*vec3(.20,.085,.064)*(left*.53+top*.33+right*.18);
  float reflected=exp(-pow((p.y+.48+.10*p.x*p.x)/.013,2.));
  reflected*=(1.-smoothstep(.25,.81,abs(p.x)))*smoothstep(.18,.58,n.z);
  color+=vec3(.052,.018,.012)*reflected;
  gl_FragColor=vec4(color,1.);
  #include <colorspace_fragment>
}`;
const DISC_VERT = `
varying vec2 planeUV;
void main(){planeUV=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}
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
  float spin=a-time*.18;
  float warp=.011*sin(7.*spin+9.*r)+.006*sin(19.*spin-7.*r);
  float q=r+warp;
  // An optically thin fluid plane: three discrete fine filaments and
  // quieter radial wisps. No solid torus, hard bevel or thick gold band.
  float env=smoothstep(1.03,1.29,r)*(1.-smoothstep(2.39,2.57,r));
  float radial=exp(-pow((r-1.77)/.43,2.));
  float primary=.92*strand(q,1.39,.012)+.95*strand(q,1.78,.012)+.74*strand(q,2.18,.010);
  float secondary=.24*strand(q,1.23,.008)+.23*strand(q,1.58,.007)+.28*strand(q,1.95,.007)
        +.17*strand(q,2.34,.007);
  float wisps=(.30+.70*pow(.5+.5*sin(96.*q+4.*sin(5.*spin)+2.*sin(13.*a)),7.));
  float flow=.67+.19*sin(3.*spin+.6)+.10*sin(11.*spin+8.*r);
  float echo=wave*strand(r,2.32+.20*(1.-wave),.015)*(.28+.72*smoothstep(-.2,.85,-planeUV.x));
  float fil=clamp(primary*flow+secondary+wisps*radial*.12+echo,0.,1.);
  float alpha=env*(.045*radial+.78*fil)*energy;
  // Muted rose/champagne emission, translucent instead of saturated yellow.
  vec3 pale=vec3(.72,.45,.36),rose=vec3(.35,.125,.082);
  vec3 gold=mix(rose,pale,clamp(fil*.84+.08,0.,1.));
  gl_FragColor=vec4(gold,clamp(alpha,0.,.93));
  #include <colorspace_fragment>
}`;
const POINT_VERT = `
uniform float scale;
varying float dim;
attribute float shade;
void main(){dim=shade;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);gl_PointSize=scale*(.7+shade*1.05);}
`;
const POINT_FRAG = `
uniform float energy;
varying float dim;
void main(){float d=length(gl_PointCoord-.5)*2.;float f=1.-smoothstep(.2,1.,d);
  vec3 c=mix(vec3(.055,.025,.018),vec3(.65,.37,.25),dim);
  gl_FragColor=vec4(c,f*(.16+.40*dim)*energy);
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
  const diskGroup=new THREE.Group();diskGroup.position.y=-.12;diskGroup.rotation.set(-Math.PI*70/180,0,0);
  // Rotate the tilted plane in world screen space so right-hand side rises.
  const tilt=new THREE.Group();tilt.rotation.z=Math.PI*18/180;tilt.add(diskGroup);scene.add(tilt);
  const diskGeo=new THREE.PlaneGeometry(5.16,5.16,1,1);
  const diskMat=new THREE.ShaderMaterial({
    vertexShader:DISC_VERT,fragmentShader:DISC_FRAG,uniforms:{time:{value:0},energy:{value:.66},wave:{value:0}},
    transparent:true,depthTest:true,depthWrite:false,side:THREE.DoubleSide
  });
  const disk=new THREE.Mesh(diskGeo,diskMat);diskGroup.add(disk);
  let seed=0x5a172d1;
  const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
  const pos=[],shade=[];
  for(let i=0;i<56;i++){
    const a=random()*Math.PI*2,r=1.29+random()*1.20;
    pos.push(Math.cos(a)*r,Math.sin(a)*r,.003+(random()-.5)*.055);
    shade.push(random());
  }
  const moteGeo=new THREE.BufferGeometry();
  moteGeo.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
  moteGeo.setAttribute('shade',new THREE.Float32BufferAttribute(shade,1));
  const moteMat=new THREE.ShaderMaterial({vertexShader:POINT_VERT,fragmentShader:POINT_FRAG,
    uniforms:{scale:{value:1.35},energy:{value:.66}},transparent:true,depthWrite:false,depthTest:true});
  const motes=new THREE.Points(moteGeo,moteMat);diskGroup.add(motes);
  function update({seconds,state,intensity=1,reduced=false,ratio=1}){
    const t=reduced?0:seconds;
    const pulse=(1-Math.cos(t*2*Math.PI/(state==='listening'?2.8:5.4)))*.5;
    const next=state==='listening'?1.04+.16*pulse:state==='active'?.91+.12*pulse:
      state==='quiet'?.48:state==='settled'?.78:.60+.12*pulse;
    diskMat.uniforms.time.value=t;
    diskMat.uniforms.energy.value=clamp(next*intensity,.24,1.18);
    diskMat.uniforms.wave.value=state==='listening'&&!reduced?Math.pow((1-Math.cos(t*2.4))*.5,5)*.30:0;
    diskGroup.scale.setScalar(state==='listening'?1+.026*pulse:state==='active'?1+.012*pulse:1);
    motes.rotation.z=t*(state==='active'?.12:.045);
    moteMat.uniforms.scale.value=clamp(ratio,1,1.5)*1.25;
    moteMat.uniforms.energy.value=diskMat.uniforms.energy.value;
  }
  return {scene,camera,update,dispose(){
    ballGeo.dispose();ballMat.dispose();diskGeo.dispose();diskMat.dispose();moteGeo.dispose();moteMat.dispose();
  }};
}
