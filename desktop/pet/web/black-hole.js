/* 虚空叩问 · 事件视界 / Event Horizon. Local visual projection only.
   A perspective ray intersects an opaque sphere and a tilted accretion annulus.
   Their depths decide each pixel's visibility. The thin deflected image is an
   artist's approximation, not a gravitational-lensing simulation. No libraries,
   textures, input handling, host bridge, network or model calls. */
(() => {
  'use strict';
  const canvas = document.getElementById('blackhole-canvas');
  const summon = document.getElementById('summon');
  if (!canvas || !summon || !summon.contains(canvas)) return;
  const fallback = summon.querySelector('.orb-fallback, svg');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const reduced=()=>motion.matches||document.body.dataset.appearanceReduce==='true';
  const follows=()=>document.body.dataset.appearanceFollow!=='false';
  const intensity=()=>{
    const n=Number(document.body.dataset.appearanceIntensity||'100');
    return Number.isFinite(n)?Math.max(.35,Math.min(1.45,n/100)):1;
  };
  const contrast = matchMedia('(forced-colors: active)');
  const phases = ['idle','listening','thinking','awaiting_approval','acting','stopping','paused','done','error'];
  let gl, gpu, lost = false, failed = false, pageAway = false, visible = true;
  let timer = 0, raf = 0, accumulated = 0, last = 0;
  let phaseStart=0, nearStart=0, closeness=0;
  let lastPose=-1, oldPose=0, poseStart=0, lastPhase=-1;
  const opticsStage=canvas.hasAttribute('data-optics-stage');
  let goalX=0,goalY=0,followX=0,followY=0,aim=null;
  const neutral=()=>{aim=null;goalX=0;goalY=0;closeness=0;nearStart=0;};
  const FACE=Object.freeze({
    calm:0, happy:7, focused:4, shy:12, confused:3, satisfied:13,
    busy:2, close:14, listening:1, speaking:9, sleep:10,
    stopping:5, unconfirmed:6, error:8
  });
  const protectedPoses=new Set(['awaiting_approval','acting','stopping','paused','error']);
  const protectedFaces=Object.freeze({awaiting_approval:'confused',acting:'focused',stopping:'stopping',paused:'unconfirmed',error:'error'});
  const clamp=(n,min,max)=>Math.min(max,Math.max(min,n));
  const valid=n=>Number.isFinite(n);
  function appearance({phase='idle', started=0, now=0, nearFor=0, closeness=0, speaking=false, reduced=false, tabHidden=false}={}){
    if(protectedPoses.has(phase))return protectedFaces[phase];
    if(phase==='thinking')return 'busy';
    if(phase==='listening')return 'listening';
    if(speaking===true&&(phase==='idle'||phase==='done'))return 'speaking';
    if(phase==='done')return reduced|| now-started>=820?'satisfied':'happy';
    if(phase!=='idle'||tabHidden||reduced)return 'calm';
    if(closeness>.60&&nearFor>=570)return 'close';
    if(closeness>.73&&nearFor>=120)return 'shy';
    if(now-started>=43000&&closeness===0)return 'sleep';
    return 'calm';
  }
  function proximity({x,y,left,top,width,height,reduced=false}){
    if(reduced||![x,y,left,top,width,height].every(valid)||width<1||height<1)
      return {x:0,y:0,strength:0};
    const r=Math.max(24,Math.min(width,height)*.75);
    const a=(x-left-width*.5)/r,b=(top+height*.5-y)/r,d=Math.hypot(a,b);
    const strength=clamp(1.38-d,0,1);
    return {x:clamp(a,-1,1)*strength,y:clamp(b,-1,1)*strength,strength};
  }
  const vert = `
    attribute vec2 xy;
    void main() { gl_Position = vec4(xy, 0.0, 1.0); }
  `;
  const frag = `
    #ifdef GL_FRAGMENT_PRECISION_HIGH
    precision highp float;
    #else
    precision mediump float;
    #endif
    uniform vec2 size;
    uniform float time, phase, still, pose, priorPose, joint, stageMode, lensed;
    uniform vec2 gaze;
    uniform float studio, intensity;
    const float R = 0.563;
    // All intermediate layers use premultiplied color to avoid dark margins
    // over light desktops. The context also presents premultiplied output.
    vec4 over(vec4 b, vec3 col, float a) {
      a = clamp(a, 0.0, 1.0); return vec4(col*a + b.rgb*(1.0-a), a+b.a*(1.0-a));
    }
    float sg(float x){return clamp(x,0.0,1.0);}
    float noiseSeed(vec2 v){return fract(sin(dot(v,vec2(127.1,311.7)))*43758.5453);}
    vec3 starBackdrop(vec2 q, float aa){
      vec3 outc=mix(vec3(.012,.015,.026),vec3(.035,.033,.050),exp(-dot(q,q)*.54));
      // A subtle, fixed reference field makes the distortion inspectable.
      float track=q.y-.19*q.x;
      float stripe=exp(-17.0*abs(track-.20))+.75*exp(-22.0*abs(track+.32));
      outc+=stripe*vec3(.063,.043,.089);
      vec2 grid=q*67.0, cell=floor(grid), f=fract(grid);
      float value=noiseSeed(cell);
      vec2 center=.22+.56*vec2(noiseSeed(cell+244.1),noiseSeed(cell-141.6));
      float d=length(f-center);
      float st=(1.-smoothstep(.047,.092+aa*12.,d))*step(.963,value);
      outc+=st*mix(vec3(.72,.67,.61),vec3(.56,.66,.86),noiseSeed(cell+92.));
      return outc;
    }
    float bell(float x, float w) {return exp(-min(x*x/(w*w),18.0));}
    float line(vec2 p, vec2 a, vec2 b){
      vec2 e=b-a; return length(p-a-e*clamp(dot(p-a,e)/max(dot(e,e),.0001),0.0,1.0));
    }
    float paint(float d, float w, float aa){return 1.0-smoothstep(w,w+aa,d);}
    bool kit(float s){
      return s==0.||s==2.||s==3.||s==4.||s==7.||s==12.||s==13.||s==14.;
    }
    vec2 kitLocal(vec2 p,float s){
      vec2 f=p-vec2(.033*gaze.x,.093+.024*gaze.y);
      float j=s==12.?-.10:s==3.?-.053:.018;
      return mat2(cos(j),-sin(j),sin(j),cos(j))*f;
    }
    float kitInk(vec2 p,float s,float aa){
      vec2 f=kitLocal(p,s);
      float a=max(.006,aa*.55);
      vec2 e=vec2(abs(f.x)-.152,f.y-.046);
      float eye=paint(length(e*vec2(1.37,.91)),s==4.?.052:.047,a);
      float span=1.-smoothstep(.051,.059+a,abs(e.x));
      if(s==7.||s==2.||s==13.){
        float smile=.019-7.9*e.x*e.x;
        float slant=s==2.&&f.x>0.?.13*e.x:0.;
        eye=paint(abs(e.y-(s==7.?smile:-smile+slant)),.009,a)*span;
      }
      if(s==12.||s==3.){
        float angle=min(line(e,vec2(-.032,.023),vec2(.039,.002)),
                        line(e,vec2(.039,.002),vec2(-.032,-.024)));
        if(s==12.||f.x<0.)eye=paint(angle,.010,a);
        else{
          float arc=abs(length(e-vec2(-.004,.015))-.039);
          float tip=paint(arc,.010,a)*max(smoothstep(-.004,.010,e.y),
                      smoothstep(.010,.029,e.x)*smoothstep(-.004,.014,e.y+.015));
          eye=max(tip,max(paint(line(e,vec2(.028,-.001),vec2(-.001,-.025)),.008,a),
                     paint(length(e-vec2(-.002,-.055)),.010,a)));
        }
      }
      float w=s==0.?.060:s==3.? .054:.071;
      float mx=clamp(f.x,-w,w);
      float bow=s==12.||s==13.?.023:s==2.?.009:.002;
      float mQ=mx/w; float ly=-.103+bow*mQ*mQ;
      float mouth=paint(length(vec2(f.x-mx,f.y-ly)),.010,a);
      if(s==7.||s==14.){
        float m=s==7.?.104:.088;
        float u=sg(abs(f.x)/m);
        float upper=-.078+.020*u*u;
        float lower=-.154+.095*u*u;
        mouth=smoothstep(lower-a,lower,f.y)*(1.-smoothstep(upper,upper+a,f.y))
              *(1.-smoothstep(m-a,m+a,abs(f.x)));
      }
      return max(eye,mouth);
    }
    float kitTongue(vec2 p,float s,float aa){
      if(s!=7.&&s!=14.)return 0.;
      vec2 f=kitLocal(p,s);
      float r=s==7.? .087:.073;
      float lower=1.-smoothstep(-.120,-.096,f.y);
      return kitInk(p,s,aa)*lower*(1.-smoothstep(r-aa,r+aa,abs(f.x)));
    }
    float motionBand(float s){
      if(s==2.||s==4.||s==12.||s==14.)return s==14.?1.:s==2.?.74:.62;
      if(s==7.)return .35;
      if(s==1.||s==9.)return .29;
      return 0.;
    }
    float sparks(float r,float a,float t,float aa){
      float light=0.;
      for(int j=0;j<3;++j){
        float k=float(j), bins=22.+6.*k;
        float u=(a-t*(.39-.06*k))*bins/6.2831853;
        float cell=mod(floor(u),bins);
        float h=noiseSeed(vec2(cell,18.4+k));
        float spread=.765+.139*k+.086*noiseSeed(vec2(cell,27.31+k));
        float az=(fract(u)-.5)*6.2831853*spread/bins;
        float dotSize=.0065+.010*h;
        float rad=length(vec2(r-spread,az*.68));
        light=max(light,(1.-smoothstep(dotSize,dotSize+aa*.64,rad))
                        *smoothstep(.649,.91,h)*(.66+.34*sin(t*.87+h*28.)));
      }
      return light;
    }
    float faceInk(vec2 p,float state,float t,float aa){
      if(kit(state))return kitInk(p,state,aa);
      vec2 f=p-vec2(.030*gaze.x,.104+.026*gaze.y);
      float lean=state==2.?.128:state==3.?-.12:state==10.?-.065:.038;
      f=mat2(cos(lean),-sin(lean),sin(lean),cos(lean))*f;
      float b=still>.5?1.:1.-.86*bell(mod(t+3.,6.15)-.32,.105);
      float wink=still>.5?0.:bell(mod(t+2.,12.9)-.36,.30);
      float eyeSide=sign(f.x);
      vec2 e=vec2(abs(f.x)-.151,f.y-.045);
      float k=state==1.?1.18:state==4.?.70:state==8.?.73:1.;
      float eye=paint(length(vec2(e.x*1.41,e.y*.84/max(.19,k*b))),.044,aa*.60);
      float extent=1.-smoothstep(.043,.063,abs(e.x));
      float closed=paint(abs(e.y-(.052-11.*e.x*e.x)),.009,aa*.64)*extent;
      float droop=paint(abs(e.y-(-.024+8.5*e.x*e.x)),.008,aa*.62)*extent;
      if(state==7.)eye=closed;
      if(state==11.){
        float d=abs(length(vec2(e.x,e.y-.018))-.062);
        if(eyeSide<0.)eye=paint(d,.006,aa*.64)*(1.-smoothstep(-.015,.002,e.y));
        else{
          float a=atan(e.y,e.x)+.13;
          float radial=.013+.089*pow(abs(cos(2.*a)),6.);
          eye=1.-smoothstep(radial,radial+aa*.56,length(e*vec2(.86,1.03)));
        }
      }
      if(state==6.||state==10.)eye=droop;
      if(state==5.)eye=paint(abs(e.y-.002),.012,aa*.57)*extent;
      if(state==2.&&eyeSide>0.)eye=.87*droop;
      if(state==0.&&eyeSide<0.)eye=mix(eye,droop,smoothstep(.34,.75,wink));
      if(state==0.&&eyeSide>0.){
        float star=(paint(length(vec2(e.x*.66,e.y*2.85)),.036,aa*.78)
                   +paint(length(vec2(e.x*2.85,e.y*.66)),.036,aa*.78))*.87;
        eye=mix(eye,star,smoothstep(.42,.75,wink));
      }
      if(state==3.&&eyeSide>0.){
        float arc=abs(length(e-vec2(0.,.020))-.037);
        eye=max(paint(arc,.008,aa*.60)*smoothstep(-.010,.014,e.y),
             max(paint(line(e,vec2(.033,.019),vec2(0.,-.026)),.007,aa*.56),
                 paint(length(e-vec2(0.,-.054)),.010,aa*.61)));
      }
      float q=clamp(f.x/.061,-1.,1.);
      float width=.060, mid=-.072+.026*q*q;
      if(state==3.||state==8.)mid=-.057-.023*q*q;
      if(state==2.||state==4.||state==5.)mid=-.064+.007*q;
      if(state==11.)mid=-.057+.018*q*q+.015*q;
      float mouth=paint(length(vec2(f.x-clamp(f.x,-width,width),f.y-mid)),state==11.?.0055:.009,aa*.65);
      if(state==7.){
        float uu=clamp(f.x/.090,-1.,1.);
        float low=-.098+.058*uu*uu, high=-.047+.008*uu*uu;
        mouth=smoothstep(low-aa*.6,low,f.y)*(1.-smoothstep(high,high+aa*.60,f.y))
              *(1.-smoothstep(.079,.090,abs(f.x)));
      }
      if(state==9.){
        // Restrained speaking loop; no audio samples are requested by the art layer.
        float cadence=still>.5?.54:.55+.22*sin(11.*t)+.17*sin(17.*t+.8);
        mouth=paint(length(vec2(f.x*.82,(f.y+.066)/max(.39,cadence))),.042,aa*.58);
      }
      if(state==10.||state==6.)mouth=paint(length(f-vec2(0.,-.072)),state==10.?.010:.016,aa*.65);
      float brow=0.;
      if(state==4.||state==8.){
        vec2 q1=vec2(abs(f.x),f.y);
        brow=paint(line(q1,vec2(.091,.104),vec2(.212,state==8.?.134:.142)),.009,aa*.55)*.91;
      }
      return clamp(max(max(eye,mouth),brow),0.,1.);
    }
    void main() {
      // Keep the old 128:112 avatar framing at any CSS size.
      float span=mix(2.34,mix(3.29,1.86,studio),stageMode);
      float aa =span/min(size.x,size.y*1.142857);
      vec2 screen=(gl_FragCoord.xy-.5*size)*aa;
      vec2 center=gaze*vec2(.052,.042)+vec2(0.,.056*studio);
      vec2 p=screen-center;
      float t=time;
      vec3 cam=vec3(0.,0.,4.8);
      vec3 ray=normalize(vec3(p,-cam.z));
      float rho=length(p), theta=atan(p.y,p.x);
      vec3 pearl=vec3(1.,.948,.764);
      float sR=R*cam.z/sqrt(cam.z*cam.z-R*R);
      vec4 c=vec4(0.);
      if(stageMode>.5){
        // This wholly owned backdrop is the only source for the visual lens.
        // The white studio is for the original reference, the stars for proof.
        float dist2=dot(p,p);
        float taper=1.-smoothstep(.65,1.585,sqrt(dist2));
        float bend=.217*taper/(dist2+.070)*lensed;
        vec3 bg=starBackdrop(screen-p*bend,aa);
        if(studio>.5){
          float wash=exp(-dot(screen*vec2(.7,1.5),screen*vec2(.7,1.5)));
          bg=mix(vec3(.953,.947,.959),vec3(.997,.994,1.),wash);
          float shade=exp(-pow((p.x+.017)/.51,2.)-pow((p.y+.75)/.052,2.));
          float coreShade=exp(-pow((p.x+.017)/.32,2.)-pow((p.y+.76)/.022,2.));
          bg=mix(bg,vec3(.54,.47,.49),shade*.23);
          bg=mix(bg,vec3(.62,.47,.36),coreShade*.17);
        }
        c=vec4(bg,1.);
      }
      float active=mix(motionBand(priorPose),motionBand(pose),joint);
      float halo=bell(rho-sR,.064)*mix(.056,.024,studio);
      c=over(c,vec3(.75,.61,.39),halo*intensity);
      float pa=.220+.020*gaze.x;
      float inc=.342+.026*gaze.y;
      vec3 ux=vec3(cos(pa),sin(pa),0.);
      vec3 uy=vec3(sin(pa)*inc,-cos(pa)*inc,sqrt(1.-inc*inc));
      vec3 axial=cross(ux,uy);
      float rayPlane=dot(ray,axial); float planeT=abs(rayPlane)>.001?-dot(cam,axial)/rayPlane:-1.;
      vec3 hit=cam+ray*clamp(planeT,-1.,12.);
      vec2 disk=vec2(dot(hit,ux),dot(hit,uy));
      float r=length(disk); float a=abs(disk.x)<.000001?1.5707963*sign(disk.y):atan(disk.y,disk.x);
      float B=dot(cam,ray), disc=B*B-dot(cam,cam)+R*R;
      float sphereT=disc>0.?-B-sqrt(max(disc,0.)):32.;
      float sphere=1.-smoothstep(sR-aa*.55,sR+aa*.55,rho);
      vec3 n=normalize(cam+ray*max(sphereT,0.01));
      float light=sg(dot(n,normalize(vec3(-.70,.55,.55))));
      float soft=pow(light,12.);
      float edge=pow(1.-sg(dot(n,-ray)),3.);
      vec3 shell=mix(vec3(.036,.039,.045),vec3(.103,.108,.119),light);
      shell+=vec3(.129,.134,.145)*soft;
      shell+=edge*mix(vec3(.13,.138,.151),vec3(.38,.276,.130),
                      sg((-.24-n.y)*.92))*.52;
      float bounce=bell(n.y+.34,.136)*sg(.18+.52*n.z+.66*n.x);
      shell+=bounce*vec3(.051,.033,.016);
      c=over(c,shell,sphere);
      vec2 crown=p-vec2(-.017-.033*gaze.x,sR*.888);
      crown=mat2(1.,.09,-.09,1.)*crown;
      vec2 crownUv=crown/vec2(.223,.059);
      float cd=length(crownUv);
      float cap=1.-smoothstep(.985,1.+min(.33,aa/.065),cd);
      float metal=sg(.51+.38*crownUv.y-.15*crownUv.x);
      vec3 crownGold=mix(vec3(.48,.292,.116),vec3(.975,.776,.415),metal);
      float crownLight=bell(crownUv.y-.29+.17*crownUv.x,.38);
      crownGold=mix(crownGold,vec3(1.,.924,.699),crownLight*.69);
      crownGold=mix(crownGold,pearl,bell(cd-.91,.093)*sg(.41+.23*crownUv.y));
      c=over(c,crownGold,cap);
      float front=(planeT>0.&&planeT<sphereT)?1.:0.;
      float occ=mix(1.,front,sphere)*(planeT>0.&&planeT<=12.?1.:0.);
      float warp=active*(.014*sin(6.*a-1.9*t)+.010*sin(11.*a+1.24*t));
      float rr=r-warp;
      float w=max(aa*.60,.0044);
      float inner=.711-.023*active, outer=.964+.045*active;
      float ring=smoothstep(inner-w,inner+w,rr)*(1.-smoothstep(outer-w,outer+w,rr));
      float u=sg((rr-inner)/(outer-inner));
      float shine=sg(.60+.31*cos(a-2.22)+.09*cos(2.*a+.35));
      float polish=.29+.40*shine+.20*sin(2.6*u+.68);
      vec3 bronze=vec3(.60,.415,.184);
      vec3 metalGold=mix(bronze,vec3(.975,.829,.520),polish);
      metalGold=mix(metalGold,pearl,sg((.16+.53*shine)*bell(u-.29,.30)));
      float bevel=bell(rr-inner-.008,max(.011,w*.91))*.44
                  +bell(rr-outer+.013,max(.011,w*.86))*(.28+.33*shine);
      metalGold=mix(metalGold,pearl,sg(bevel));
      if(active>.04){
        float flow=a-.40*t;
        float warp2=.016*sin(7.*flow+13.*r)+.011*sin(12.*flow-9.*r);
        float flux=.5+.5*sin(93.*(r+warp2)+2.1*sin(5.*flow)+1.4*sin(11.*flow));
        float coherent=.4+.6*bell(r-(.833+.033*sin(5.*flow)),.146);
        float resolved=1.-smoothstep(.77,2.6,aa*61./inc);
        float hot=sg((.12+.32*flux*resolved+.35*shine)*active);
        metalGold=mix(metalGold,mix(vec3(.75,.64,.53),pearl,hot+.28),
                     coherent*active*.78);
        float flint=bell(r-(.794+.027*sin(5.*flow)+.014*sin(12.*flow)),
                         max(.008,aa*.52))*(.34+.66*shine);
        float caustic=bell(r-(.918+.029*sin(7.*flow+.5)),max(.009,aa*.57));
        metalGold=mix(metalGold,vec3(.70,.52,.31),caustic*active*.21);
        metalGold=mix(metalGold,pearl,flint*active*.46);
        float spill=bell(r-.892,.18)*occ*active*.109;
        c=over(c,vec3(1.,.779,.436),spill*intensity);
      }
      c=over(c,clamp(metalGold*(.66+.34*intensity),0.,1.),ring*occ);
      if(active>.41){
        float particle=sparks(r,a,t,aa)*occ*smoothstep(.40,.79,active);
        c=over(c,vec3(.82,.553,.246),particle*.95*intensity);
        c=over(c,vec3(1.,.929,.747),particle*particle*.79*intensity);
      }
      float face=mix(faceInk(p,priorPose,t,aa),faceInk(p,pose,t,aa),joint)*sphere;
      float tongue=mix(kitTongue(p,priorPose,aa),kitTongue(p,pose,aa),joint)*sphere;
      float bodyFace=(1.-.76*front*ring);
      float kitStyle=mix(kit(priorPose)?1.:0.,kit(pose)?1.:0.,joint);
      c=over(c,mix(vec3(1.,.72,.365),vec3(.51,.30,.095),kitStyle),
                face*bodyFace*mix(.52,.62,kitStyle));
      c=over(c,mix(vec3(1.,.956,.80),vec3(1.,.924,.690),kitStyle),
                face*bodyFace*mix(.91,.98,kitStyle));
      c=over(c,vec3(.995,.631,.406),tongue*bodyFace*.83);
      if(pose==1.) {
        vec2 q=p-vec2(.58,.15); float d=length(q);
        float mask=smoothstep(.25,.72,q.x/max(d,.001));
        float wave=bell(d-.124,max(.004,aa*.47))+.55*bell(d-.187,max(.004,aa*.44));
        c=over(c,pearl,wave*mask*.57);
      }
      gl_FragColor=c;
    }`;
  function compile(type, source) {
    const s = gl.createShader(type);
    if (!s) throw Error('shader');
    gl.shaderSource(s,source); gl.compileShader(s);
    if (!gl.getShaderParameter(s,gl.COMPILE_STATUS)) { gl.deleteShader(s); throw Error('shader'); }
    return s;
  }
  function prepare() {
    gl = canvas.getContext('webgl',{alpha:true,depth:false,stencil:false,antialias:false,
      premultipliedAlpha:true,preserveDrawingBuffer:false,powerPreference:'low-power'});
    if (!gl) throw Error('unavailable');
    let vs, fs, program, buffer;
    try {
      vs=compile(gl.VERTEX_SHADER,vert); fs=compile(gl.FRAGMENT_SHADER,frag);
      program=gl.createProgram(); gl.attachShader(program,vs); gl.attachShader(program,fs); gl.linkProgram(program);
      if (!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error('link');
      buffer=gl.createBuffer(); if (!buffer) throw Error('buffer');
      gl.useProgram(program); gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
      const xy=gl.getAttribLocation(program,'xy');
      gl.enableVertexAttribArray(xy); gl.vertexAttribPointer(xy,2,gl.FLOAT,false,0,0);
      gpu={program,buffer,size:gl.getUniformLocation(program,'size'),time:gl.getUniformLocation(program,'time'),
        phase:gl.getUniformLocation(program,'phase'),still:gl.getUniformLocation(program,'still'),
        pose:gl.getUniformLocation(program,'pose'),prior:gl.getUniformLocation(program,'priorPose'),
        joint:gl.getUniformLocation(program,'joint'),stageMode:gl.getUniformLocation(program,'stageMode'),
        lensed:gl.getUniformLocation(program,'lensed'),gaze:gl.getUniformLocation(program,'gaze'),studio:gl.getUniformLocation(program,'studio'),intensity:gl.getUniformLocation(program,'intensity'),fresh:true};
    } catch(e) {
      if (buffer) gl.deleteBuffer(buffer); if (program) gl.deleteProgram(program); throw e;
    } finally { if (vs) gl.deleteShader(vs); if (fs) gl.deleteShader(fs); }
  }
  function stop() { if(timer) clearTimeout(timer); if(raf) cancelAnimationFrame(raf); timer=raf=last=0; }
  function hide() { canvas.hidden=true; delete summon.dataset.orbReady; }
  function canDraw(){return !failed && !lost && !pageAway && !document.hidden && visible && !contrast.matches &&
    document.body.dataset.renderer!=='horizon' &&
    document.body.dataset.positioned!=='true' && summon.isConnected;}
  // The ordinary approved plate renderer supplies the visible pixels.
  // Reuse the exact appearance/proximity policy without running an unseen
  // second shader. Only the explicitly marked optics surface may use GL.
  function poseAt(now){
    const taskPhase=document.body.dataset.phase;
    const attention=['idle','done','listening'].includes(taskPhase)?document.body.dataset.voiceAttention:'';
    let phase=phases.indexOf(attention==='listening'?'listening':attention==='standby'?'idle':taskPhase);
    if(phase<0)phase=0;
    if(phase!==lastPhase){lastPhase=phase;phaseStart=now;}
    const speaking=document.body.dataset.speechPose==='live' && (phase===0||phase===7);
    const look=attention==='standby'&&!speaking?'calm':appearance({phase:phases[phase],started:phaseStart,now,
      nearFor:now-nearStart,closeness,speaking,reduced:reduced(),tabHidden:document.hidden});
    if(summon.dataset.visualPose!==look)summon.dataset.visualPose=look;
    return {phase,look,attention,speaking};
  }
  function poseOnly(now){
    const {phase,look,attention,speaking}=poseAt(now);
    if(!canvas.hidden)canvas.hidden=true;
    if(summon.dataset.orbReady!==undefined)delete summon.dataset.orbReady;
    // Between meaningful boundaries the look does not change. Do not wake
    // the ordinary main thread repeatedly for a pose that is already known.
    if(reduced())return;
    let next=Infinity;
    if(phase===7&&!speaking&&look==='happy')next=phaseStart+820;
    if(phase===0&&!speaking&&attention!=='standby'){
      const nearFor=now-nearStart;
      if(closeness>.73&&nearFor<120)next=nearStart+120;
      else if(closeness>.60&&nearFor<570)next=nearStart+570;
      else if(closeness===0&&look==='calm')next=phaseStart+43000;
    }
    if(Number.isFinite(next)&&next>now)timer=setTimeout(()=>{
      timer=0;if(canDraw())raf=requestAnimationFrame(render);
    },next-now);
  }
  function wakePose(){
    if(opticsStage||!canDraw())return;
    if(timer){clearTimeout(timer);timer=0;}
    if(!raf)raf=requestAnimationFrame(render);
  }
  function render(now){
    raf=0;
    if(!canDraw())return;
    if(!opticsStage){poseOnly(now);return;}
    try {
      if (!gpu) prepare();
      // Use the original SVG's CSS layout box: animated transforms must never
      // resize the backing store. Same frame occupies the compact 53x47 pet.
      const w=(fallback && fallback.clientWidth)||summon.clientWidth;
      const h=(fallback && fallback.clientHeight)||w*.875;
      if (!w || !h) { hide(); return; }
      const d=Math.min(window.devicePixelRatio||1,2,(opticsStage?1120:384)/Math.max(w,h));
      const W=Math.max(1,Math.round(w*d)),H=Math.max(1,Math.round(h*d));
      if(canvas.width!==W || canvas.height!==H){canvas.width=W;canvas.height=H;}
      const dt=last?Math.min(Math.max(now-last,0),115):18;
      if(!reduced() && last) accumulated+=dt/1000;
      last=now;
      if(reduced()){followX=followY=0;}else{
        const ease=1-Math.exp(-dt/100);
        followX+=(goalX-followX)*ease;followY+=(goalY-followY)*ease;
      }
      const {phase,look}=poseAt(now);
      const preview=opticsStage&&['wink','sleep'].includes(canvas.dataset.previewPose);
      const next=preview?(canvas.dataset.previewPose==='wink'?11:10):FACE[look];
      if(next!==lastPose){oldPose=lastPose<0?next:lastPose;lastPose=next;poseStart=accumulated;}
      const joint=reduced()?1:Math.min(1,(accumulated-poseStart)/.20);
      const blend=joint*joint*(3-2*joint);
      gl.viewport(0,0,W,H);
      gl.uniform2f(gpu.size,W,H); gl.uniform1f(gpu.time,reduced()?0:accumulated%1845);
      gl.uniform1f(gpu.phase,phase); gl.uniform1f(gpu.still,reduced()?1:0);
      gl.uniform1f(gpu.pose,next); gl.uniform1f(gpu.prior,oldPose); gl.uniform1f(gpu.joint,blend);
      gl.uniform1f(gpu.stageMode,opticsStage?1:0);
      gl.uniform1f(gpu.studio,opticsStage&&canvas.dataset.backdrop==='pearl'?1:0);
      gl.uniform1f(gpu.lensed,opticsStage&&canvas.dataset.refraction==='on'?1:0);
      gl.uniform2f(gpu.gaze,followX,followY); gl.uniform1f(gpu.intensity,intensity());
      gl.drawArrays(gl.TRIANGLES,0,3);
      if (gpu.fresh) {
        if(gl.getError()!==gl.NO_ERROR || gl.isContextLost()) throw Error('first draw');
        gpu.fresh=false;
      }
      canvas.hidden=false; if(summon.dataset.orbReady!=='true')summon.dataset.orbReady='true';
      // Throttle actual wakeups, not only drawing, when the pet is still.
      if(!reduced() && ((phase!==5 && phase!==6)||joint<1)) timer=setTimeout(()=>{
        timer=0;if(canDraw()) raf=requestAnimationFrame(render);
      },look==='sleep'?245:phase===0?64:48);
    } catch(_) { stop(); hide(); if (!gl || !gl.isContextLost()) failed=true; }
  }
  function update(){
    stop();
    if (reduced()||!follows()||document.hidden||document.body.dataset.positioned==='true'){neutral();followX=followY=0;}
    if (contrast.matches || document.body.dataset.positioned==='true' || lost) hide();
    if(canDraw()) raf=requestAnimationFrame(render);
  }
  function onMedia(mq){if(mq.addEventListener)mq.addEventListener('change',update);else mq.addListener(update);}
  onMedia(motion); onMedia(contrast);
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true;gpu=null;stop();hide();});
  canvas.addEventListener('webglcontextrestored',()=>{lost=false;failed=false;update();});
  // The local preview opt-in tracks only motion events inside this document.
  // In the app window this can receive only events delivered by its own surface.
  document.addEventListener('pointermove',event=>{
    if(event.pointerType!=='mouse'||!canDraw()||reduced()||!follows()){neutral();wakePose();return;}
    const plate=document.getElementById('reference-canvas');
    const box=(opticsStage?canvas:plate&&!plate.hidden?plate:summon).getBoundingClientRect();
    const f=opticsStage?.59:1;
    const near=proximity({x:event.clientX,y:event.clientY,left:box.left+(1-f)*box.width/2,
      top:box.top+(1-f)*box.height/2,width:box.width*f,height:box.height*f});
    if(!near.strength){if(aim){neutral();wakePose();}return;}
    if(!aim||near.strength>.60&&closeness<=.60)nearStart=performance.now();
    aim=true;closeness=near.strength;
    goalX=near.x;goalY=near.y;wakePose();
  },{passive:true});
  document.documentElement.addEventListener('pointerleave',()=>{neutral();wakePose();},{passive:true});
  window.addEventListener('blur',()=>{neutral();wakePose();});
  document.addEventListener('visibilitychange',update);
  if(opticsStage)new MutationObserver(update).observe(canvas,{attributes:true,attributeFilter:['data-refraction','data-backdrop','data-preview-pose']});
  window.addEventListener('pagehide',()=>{pageAway=true;stop();});
  window.addEventListener('pageshow',()=>{pageAway=false;update();});
  window.addEventListener('resize',update,{passive:true});
  new MutationObserver(update).observe(document.body,{attributes:true,attributeFilter:['data-phase','data-voice-attention','data-positioned','data-speech-pose','data-appearance-reduce','data-appearance-follow','data-appearance-intensity']});
  if(window.ResizeObserver){const rz=new ResizeObserver(update);rz.observe(summon);if(fallback)rz.observe(fallback);}
  if(window.IntersectionObserver)new IntersectionObserver(records=>{
    visible=records[records.length-1].isIntersecting;update();
  }).observe(summon);
  update();
})();
