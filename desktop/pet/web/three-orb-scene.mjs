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
  float a=max(w,fwidth(x)*.69);
  return exp(-pow((x-r)/a,2.));
}
void main(){
  float r=length(planeUV)*2.57;
  float a=atan(planeUV.y,planeUV.x);
  // A continuous, differential-flow temperature field: the innermost
  // visible material is hottest and fastest. These slowly changing
  // ripples trace the azimuth of actual flowing light, not rotating rings.
  float f0=a-time*(.34+.50*(2.57-r));
  float f1=a-time*(.47+.86*(2.57-r));
  float q=r+.024*sin(5.*f0+7.*r)+.010*sin(17.*f1-8.*r);
  float env=smoothstep(1.005,1.13,r)*(1.-smoothstep(2.33,2.57,r));
  float heat=exp(-pow((r-1.28)/.43,2.));
  float belt=exp(-pow((r-1.67)/.62,2.));
  float shear=.5+.5*sin(89.*q+4.1*sin(3.*f0)+2.2*sin(12.*f1));
  float fine=.5+.5*sin(172.*q+8.*f1+2.1*sin(5.*f0+10.*r));
  float hotSpot=pow(.5+.5*sin(3.*f1+8.*r),5.);
  float sweep=.60+.40*pow(.5+.5*sin(2.*f0-8.*r),3.);
  // The hotter inner stream is a substantial luminous *band* with
  // near-white ridges, not isolated decoration. Outer dust cools rapidly.
  float hot=clamp(.97*strand(q,1.135,.056)+.83*strand(q,1.33,.078)
       +.67*strand(q,1.57,.069)+.42*strand(q,1.86,.045),0.,1.);
  float thin=.36*strand(q,1.99,.031)+.26*strand(q,2.21,.029)+.16*strand(q,2.39,.018);
  float plasma=clamp(hot*(.68+.31*sweep+.30*hotSpot)+thin+.22*pow(shear,5.)*belt,0.,1.);
  float echo=wave*strand(r,2.31+.20*(1.-wave),.025);
  float dense=clamp(.15+.57*heat+.26*belt+.13*shear*belt+.07*fine*belt,0.,1.);
  // Strong asymmetric light: a brighter ivory-white approaching side,
  // the other side warm amber. Artistic Doppler contrast, not relativity.
  float approach=.54+.46*smoothstep(-.85,.82,cos(a+.52));
  float alpha=env*(dense+.95*plasma+.15*hotSpot*heat+echo)*energy*(.81+.43*approach);
  vec3 ember=vec3(.64,.075,.012),amber=vec3(1.0,.28,.045);
  vec3 warm=vec3(1.0,.69,.29),whiteHot=mix(vec3(1.,.86,.58),vec3(1.,.98,.91),approach);
  vec3 color=mix(ember,amber,clamp(.44+.51*belt+.15*shear,0.,1.));
  color=mix(color,warm,clamp(.72*heat+.22*shear,0.,1.));
  color=mix(color,whiteHot,clamp(plasma*.93+heat*.44,0.,1.));
  gl_FragColor=vec4(color,clamp(alpha,0.,.99));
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
  // The near-circular upper/lower image is the same hot inner material,
  // artistically bent around the black silhouette. A continuous hot sheet
  // touches the shadow; farther out only translucent warm plasma remains.
  float a=lensUV.x*6.2831853,u=lensUV.y;
  float r=1.13+.70*u;
  float f0=a-time*(.34+.50*(2.57-r)),f1=a-time*(.47+.86*(2.57-r));
  float vertical=abs(sin(a)),upper=.75+.25*smoothstep(-.18,.3,sin(a));
  float junction=.73+.27*smoothstep(.04,.48,vertical);
  float approach=.54+.46*smoothstep(-.85,.82,cos(a+.52));
  float drift=.016*sin(5.*f0+7.*r)+.008*sin(17.*f1-8.*r);
  float x=u+drift;
  float incandescent=exp(-pow((x-.115)/.125,2.));
  float inner=exp(-pow((x-.25)/.30,2.));
  float halo=exp(-pow((x-.43)/.41,2.));
  float fine=.5+.5*sin(49.*x+4.*sin(3.*f0)+2.*sin(12.*f1));
  float spot=pow(.5+.5*sin(3.*f1+8.*r),5.);
  float taper=1.-smoothstep(.66,1.,u);
  float alpha=(.96*incandescent+.58*inner+.28*halo+.13*inner*fine+.19*spot*inner)*
                taper*junction*upper*(.80+.38*approach)*energy;
  vec3 ember=vec3(.74,.09,.015),warm=vec3(1.,.50,.14);
  vec3 whiteHot=mix(vec3(1.,.86,.58),vec3(1.,.98,.91),approach);
  vec3 color=mix(ember,warm,clamp(inner*.8+.24*fine,0.,1.));
  color=mix(color,whiteHot,clamp(incandescent*.98+inner*.28+.14*spot,0.,1.));
  gl_FragColor=vec4(color,clamp(alpha,0.,.99));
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
      const r=1.001+(.40+.17*Math.abs(Math.sin(a)))*k;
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
    lensMat.uniforms.time.value=t;lensMat.uniforms.energy.value=diskMat.uniforms.energy.value*.99;
    moteMat.uniforms.scale.value=clamp(ratio,1,1.5)*1.25;
    moteMat.uniforms.energy.value=diskMat.uniforms.energy.value;
  }
  return {scene,camera,update,dispose(){
    ballGeo.dispose();ballMat.dispose();lensGeo.dispose();lensMat.dispose();diskGeo.dispose();diskMat.dispose();moteGeo.dispose();moteMat.dispose();
  }};
}
