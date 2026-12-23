/* Preserve V5 local, synthetic takeover-effect material from 35ab9058.
 * No desktop pixels, screen API, model, media or input. The native trusted
 * owner passes only a presentation; this painter cannot create authority.
 * All texture pixels are generated here.
 * The native QA painter and reproducible SVG keyframes share the same math.
 */
(function(root){
  'use strict';
  const PHASES=Object.freeze({acting:'叩问接管',listening:'叩问聆听',paused:'叩问暂停',waiting:'叩问等待确认'});
  const clamp=(n,a=0,b=1)=>Math.max(a,Math.min(b,n));
  const mix=(a,b,t)=>a+(b-a)*t;
  const sstep=(a,b,x)=>{let u=clamp((x-a)/(b-a));return u*u*(3-2*u)};
  const fract=x=>x-Math.floor(x);
  const GAUSS=Float32Array.from({length:321},(_,i)=>Math.exp(-.5*(i/64)**2));
  const bell=(x,s)=>GAUSS[Math.min(320,Math.round(Math.abs(x/s)*64))];
  // Deterministic texture; integer-seeded, coherent, no personal source.
  let prng=0x6c07be19;
  const NOISE=Float32Array.from({length:128*128},()=>{
    prng^=prng<<13;prng^=prng>>>17;prng^=prng<<5;return (prng>>>0)/4294967295
  });
  function noise(x,y){
    const ix=Math.floor(x),iy=Math.floor(y),xx=x-ix,yy=y-iy;
    const u=xx*xx*(3-2*xx),v=yy*yy*(3-2*yy);
    const a=(iy&127)*128,b=((iy+1)&127)*128,k=ix&127,l=(ix+1)&127;
    return mix(mix(NOISE[a+k],NOISE[a+l],u),mix(NOISE[b+k],NOISE[b+l],u),v);
  }
  const circ=(u,p)=>Math.min(Math.abs(u-p),1-Math.abs(u-p));
  function geometry(w,h){
    if(!Number.isInteger(w)||!Number.isInteger(h)||w<360||h<220||w>8192||h>8192)
      throw new RangeError('demo dimensions outside supported range');
    const edge=clamp(Math.round(Math.min(w,h)*.054),24,58);
    const width=Math.min(286,w-36),height=76;
    return {w,h,edge,badge:{x:Math.round((w-width)/2),y:0,width,height,cut:16}};
  }
  const layer=(w,h)=>({width:w,height:h,pixels:new Uint8ClampedArray(w*h*4)});

  // One synthetic gravity field: both arms run from the bottom midpoint,
  // round a corner, up the corresponding side and through the top inlet
  // to the actual recessed lip. No particle disappears/restarts at a side
  // boundary. Only the source/sink ends fade invisibly.
  const FLOW_RATE=1.7;
  const P=(x,y)=>({x,y});
  function makeArm(g,side){
    const d=g.edge*.28,r=Math.min(17,g.edge*.40),gate=g.badge.x;
    const feedX=Math.max(d+r,gate-Math.min(335,gate*.86));
    const entryY=g.edge*.66,endY=g.badge.height-8;
    const points=[], lengths=[];let length=0;
    const point=(x,y)=>{
      const p=P(side<0?x:g.w-x,y),prev=points.at(-1);
      if(prev)length+=Math.hypot(p.x-prev.x,p.y-prev.y);
      points.push(p);lengths.push(length);
    };
    const curve=(x0,y0,x1,y1,x2,y2,x3,y3,n)=>{
      for(let i=1;i<=n;i++){
        const q=i/n,z=1-q;
        point(z**3*x0+3*z*z*q*x1+3*z*q*q*x2+q**3*x3,
              z**3*y0+3*z*z*q*y1+3*z*q*q*y2+q**3*y3);
      }
    };
    point(g.w/2,g.h-d);point(d+r,g.h-d);
    curve(d+r,g.h-d,d+r*.45,g.h-d,d,g.h-d-r*.45,d,g.h-d-r,10);
    point(d,d+r);
    curve(d,d+r,d,d+r*.45,d+r*.45,d,d+r,d,10);
    point(feedX,d);
    const feeder=length;
    // The two converging streams curl toward the open shoulders. The
    // very same sampled curve then continues *inside* the black well.
    const span=gate-feedX;
    curve(feedX,d,feedX+span*.49,d,gate-span*.16,entryY-5,gate,entryY,28);
    const mouth=length;
    curve(gate,entryY,gate+26,entryY+4,gate+42,endY-28,gate+32,endY-12,24);
    curve(gate+32,endY-12,gate+36,endY+1,gate+59,endY+1,gate+76,endY,18);
    const sink=length;
    return {side,points,lengths,feeder,mouth,sink};
  }
  function armAt(arm,s){
    s=clamp(s,0,arm.sink);
    let lo=0,hi=arm.lengths.length-1;
    while(hi-lo>1){const mid=(lo+hi)>>1;if(arm.lengths[mid]<=s)lo=mid;else hi=mid}
    const a=arm.points[lo],b=arm.points[hi],q=clamp((s-arm.lengths[lo])/Math.max(.0001,arm.lengths[hi]-arm.lengths[lo]));
    return P(mix(a.x,b.x,q),mix(a.y,b.y,q));
  }
  // Wave crests propagate along the shared arms at the same phase as the
  // inlet; reflections are localized and never flash the entire border.
  const waveAt=(s,t)=>clamp(.80*bell(circ(fract((s-63*t)/176),0),.105)+
    .32*bell(circ(fract((s-63*t)/176),.32),.17));
  function flowPlan(g,time,preparedArms){
    const t=time*FLOW_RATE,arms=preparedArms||[makeArm(g,-1),makeArm(g,1)],particles=[];
    for(const arm of arms){
      for(let i=0;i<6;i++){
        // A real continuous path distance and smoothly differentiated local
        // speed. Recycling happens only at an invisible source/sink.
        // Four carriers travel the full perimeter arm. Two additional
        // carriers use the *same arm* from its nearby top approach, so
        // the mouth is continuously fed even on a large display.
        const start=i>=4?arm.feeder:0,span=arm.sink-start;
        const q=fract(t*(52+5*i)/span+(i>=4?(i-4)/2:i/4)+(arm.side>0?.075:0));
        const u=.70*q+.30*q*q, s=start+u*span;
        const point=armAt(arm,s);
        const alpha=sstep(0,.04,q)*(1-sstep(mix(arm.mouth,arm.sink,.21),arm.sink,s))*(.58+.42*waveAt(s,t));
        particles.push({arm,start,s,point,alpha,dark:i===2,stretch:9+23*u});
      }
    }
    return {t,arms,particles};
  }
  function edgeDistance(g,i,u){
    // Position measured from the common bottom source towards the well.
    // Exact continuity at all four adjacent strip edges (the rounded particle
    // path above differs by a few pixels only in the corner fillets).
    if(i===0)return g.w/2+g.h+Math.min(u,1-u)*g.w;
    if(i===1)return g.w/2+(1-u)*g.h;
    if(i===2)return Math.abs(u-.5)*g.w;
    return g.w/2+u*g.h;
  }
  // One depth field for each side, with asymmetric travelling tidal knots.
  // Paired shadow and caustic highlights describe the curvature of an
  // invented translucent material rather than attempting backdrop capture.
  function edgeTexture(length,d,t,seed,well=null,g,index){
    const w=Math.min(580,Math.max(120,Math.ceil(length/2.8))), l=layer(w,d),p=l.pixels;
    const direction=index===1?-1:1;
    const lensA=fract(.19+seed*.27+direction*t*.029),lensB=fract(.69+seed*.17-direction*t*.018);
    const lensC=fract(.94+seed*.23+t*.012),ratio=w/length;
    const knots=[{u:lensA,a:Math.min(154,length*.21),b:d*.92,offset:d*.31,energy:1},
      {u:lensB,a:Math.min(114,length*.16),b:d*.78,offset:d*.23,energy:.79}];
    for(let x=0;x<w;x++){
      const u=(x+.5)/w, q=u*7+seed*3.7;
      const tidal=waveAt(edgeDistance(g,index,u),t);
      const n=noise(q+t*.14,seed*7), fine=noise(q*2.7-t*.23,seed*3+6);
      const k1=bell(circ(u,lensA),.065),k2=.83*bell(circ(u,lensB),.092),k3=.57*bell(circ(u,lensC),.044);
      const lens=clamp(k1+k2+k3);
      const bend=Math.sin(u*19-t*.56+seed*2.1), curl=Math.sin(u*33+t*.74+seed);
      // Shallow elsewhere; 3D-looking local lobes reach farther inward but
      // stay entirely inside the narrow edge texture.
      // On the top side only, the two shoulders feed into the recessed status well.
      const px=u*length,shoulder=well?Math.min(Math.abs(px-well.x),Math.abs(px-well.x-well.width)):length;
      const inlet=well?bell(shoulder,34):0;
      const crest=d*clamp(.24+.16*n+.12*bend+.37*lens+.06*curl+.13*inlet+.064*tidal,.14,.91);
      const lower=crest*(.57+.12*fine), thin=crest*(.94+.028*curl);
      const shimmer=clamp(.11+.42*lens+.30*fine+.14*bend+.16*tidal), glints=sstep(.48,.87,noise(q*5+t*.25,seed+2)+.29*lens);
      const warp=(n-.5)*5+curl*.8;
      // Each event-horizon arc has an out-of-view gravitational center.
      // Only its asymmetric, torn crescent and energy tail enter the narrow
      // translucent strip; long quiet stretches never become gold lines.
      const arcs=knots.map(k=>{
        const dx=((u-k.u+.5+1)%1-.5)*length;
        const qx=dx/k.a,hot=bell(qx-.46,.23)+.64*bell(qx+.57,.18);
        return {...k,qx,hot};
      }).filter(k=>Math.abs(k.qx)<1.52);
      for(let y=0;y<d;y++){
        const v=y+.5;
        // Fresnel-like rim light is concentrated at warped surface ridges,
        // not an evenly glowing screen rectangle. The broad shadow fades
        // into actual transparent pixels beyond its organic crest.
        const fall=1-sstep(crest*.70,Math.min(d,crest+5),v);
        if(fall<=0&&v>crest+5&&!arcs.length)continue;
        const grain=noise(q*5.6+v*.17,seed*4+v*.47-t*.22);
        let shadow=.34*fall*(.32+.55*lens)+.14*bell(v-lower,3.7)*(grain*.48+.5);
        let surface=bell(v-thin,1.2+.48*fine)*(.025+.06*shimmer+.12*glints)*(.3+.7*lens);
        const causticA=bell(v-(lower+3+warp*.22),2.8)*(.015+.13*shimmer)*(.58+.42*Math.sin(q*2+v*.38+t));
        const causticB=bell(v-(crest*.38+warp*.18),1.9)*(.018+.10*lens)*(.50+.50*grain);
        // An irregular, inward-bending inlet filament bridges the edge field
        // and the dark notch. It never samples a desktop or a background.
        const feedDepth=d*(.23+.52*inlet)+1.0*curl;
        const feed=bell(v-feedDepth,1.4+.8*inlet)*inlet*(.11+.34*glints+.15*tidal);
        let coreLight=0,bloom=0;
        for(const k of arcs){
          const localY=(v+k.offset+warp*.44)/k.b,r=Math.sqrt(k.qx*k.qx+localY*localY);
          const dist=(r-1)*k.b;
          const torn=.22+.78*sstep(.23,.81,grain*.48+fine*.35+k.hot*.24);
          const high=clamp(.15+.76*k.hot+.28*glints);
          // Dense near-side emission with a hot white spine, champagne-gold
          // surrounding bloom, thinner secondary arcs and an absorbing core.
          const thick=bell(dist,2.7+1.8*high)*(.17+.47*high)*k.energy;
          const spine=bell(dist-(grain-.5)*.9,.92)*high*torn*k.energy;
          const secondary=bell(dist-4.5,1.0)*(.16+.26*high)*torn*k.energy;
          const tertiary=bell(dist+5.7,1.3)*(.09+.20*high)*torn*k.energy;
          bloom+=thick+secondary+tertiary+bell(dist,7.8)*(.08+.12*high)*k.energy;
          coreLight+=spine*.82;
          shadow+= (1-sstep(.63,1.01,r))*.57*k.energy*(.65+.35*grain);
          shadow+=bell(dist+3.1,2.25)*.19*k.energy;
        }
        const fade=1-sstep(d*.83,d,v);
        const warmth=clamp(surface+causticA+causticB+feed+bloom+coreLight,0,.94)*fade;
        const dark=clamp(shadow,0,.84)*fade;
        const a=warmth+dark*(1-warmth);
        if(a<.003)continue;
        const peak=clamp(surface*2.1+glints*.10+coreLight*1.78), wet=grain*.10;
        // The original 19-layer pet material uses graphite and pale champagne.
        const gr=224+peak*31,gg=184+peak*62,gb=135+peak*90;
        const keep=dark*(1-warmth),i=(y*w+x)*4;
        p[i]=(warmth*gr+keep*(13+grain*17))/a;
        p[i+1]=(warmth*gg+keep*(16+wet*50))/a;
        p[i+2]=(warmth*gb+keep*(18+grain*18))/a;
        p[i+3]=a*255;
      }
    }
    // All moving embers are drawn by the shared continuous arm path.
    return l;
  }
  // Signed distances to the three sides and the two lower chamfers of an
  // open-top notch. There is intentionally no upper boundary or top frame.
function plateDistance(x,y,w,h,cut){
    // Open directly to the top of the display. The lower corners taper
    // into the dark interior rather than drawing a raised outer frame.
    const flare=16*sstep(0,h*.45,y);
    let d=h-y,face=2,q=w-x-flare;
    if(q<d){d=q;face=1}
    q=x-flare;if(q<d){d=q;face=3}
    q=(w-x+h-y-cut-16)*.70710678;if(q<d){d=q;face=6}
    q=(x+h-y-cut-16)*.70710678;if(q<d){d=q;face=7}
    return [d,face];
  }
  function badgeTexture(b,t,field){
    const w=b.width,h=b.height,l=layer(w,h),p=l.pixels;
    const cut=b.cut,light=[0,.62,.10,.82,0,0,.19,.24];
    // Source palette: nine opaque face layers cluster around
    // #131618 / #282c30 / #5c5b5e; nine disk layers and wave around
    // #d2a363 / #ecc996 / #fbddb0. Use those families, not source pixels.
    // There is no emblem, miniature orb, disk or reserved icon area.
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const [d,face]=plateDistance(x+.5,y+.5,w,h,cut);
      if(d<-.65)continue;
      const u=x/w,v=y/h,grain=noise(x*.26,y*.27),sw=noise(x*.026+t*.065,y*.054);
      const polish=bell(y-(6+u*18+4*Math.sin(u*5)),10)*(.85-.35*u);
      const mirror=bell(u-.27,.36)*bell(v-.08,.27);
      const vein=bell(Math.sin(u*17+v*8+sw*2+grain*.12),.17)*.6;
      const deep=bell(u-.5,.40)*bell(v-.57,.54);
      const baseR=14+7*(1-v)+15*polish+3*vein+18*mirror-6*deep;
      const baseG=17+7*(1-v)+16*polish+3*vein+16*mirror-6*deep;
      const baseB=19+8*(1-v)+18*polish+4*vein+17*mirror-6*deep;
      // More illumination at the inlet near the top sides; a sparse
      // broken return on the lower inside rim, never a complete outline.
      const hot=clamp(.66*bell(u-.06,.16)+.58*bell(u-.93,.12)+.13*bell(u-.42,.13));
      const inlet=face===2?0:.9*bell(v-.12,.25);
      const breaks=.28+.72*sstep(.28,.80,noise(u*13+v*12+face,sw+2));
      const arm=field.arms[u<.5?0:1];
      const linked=waveAt(mix(arm.mouth,arm.sink,v),field.t);
      const horizon=light[face]*(.05+.72*hot+.50*inlet+.17*linked)*breaks;
      // Carved cavity: dark outer lip, recessed slope, broken inner
      // return light and a second dark falloff into the well. No outer
      // bevel glint, drop shadow or self-contained raised plate.
      const lip=bell(d-1.35,1.65)*.83;
      const inner=bell(d-4.65,1.55)*(.025+.84*horizon);
      const spill=bell(d-7.8,3.0)*.16*horizon;
      const glint=bell(d-5.1,.61)*hot*.66*light[face]*sstep(.32,.78,noise(u*52+v*13+face,2+t*.13));
      const gold=clamp(inner*.86+spill+glint)*(0.63+.37*noise(u*11+v*4+face,5+t*.08));
      const shadow=clamp(lip+bell(d-10,2.6)*.40+(1-horizon)*bell(d-3,2.7)*.25,0,.91);
      const a=sstep(-.65,4.4,d)*(.97-.05*polish),i=(y*w+x)*4;
      p[i]=mix(baseR*(1-shadow),210+45*horizon,gold);
      p[i+1]=mix(baseG*(1-shadow),163+74*horizon,gold);
      p[i+2]=mix(baseB*(1-shadow),99+111*horizon,gold);
      p[i+3]=a*255;
    }
    // Only the two shared arm paths add moving inlet trails and particles.
    return l;
  }

  // High quality textures are generated ONCE per geometry, rather than
  // performing the old per-frame nested noise, distance and caustic loops.
  // Each texture is bounded and periodic near its seam so subpixel scrolling
  // never jumps. The only per-frame work is a few clipped bitmap transforms
  // and sparse vector traces from the shared synthetic flow field.
  function periodic(tex){
    const {width:w,height:h,pixels:p}=tex,copy=p.slice(),margin=Math.max(6,Math.round(w*.088));
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const weight=sstep(0,margin,Math.min(x+.5,w-x-.5));
      if(weight===1)continue;
      const i=(y*w+x)*4,j=(y*w+(x+Math.floor(w/2))%w)*4;
      const a=copy[i+3]*weight,b=copy[j+3]*(1-weight),alpha=a+b;
      p[i+3]=alpha;
      for(let c=0;c<3;c++)p[i+c]=alpha>0?(copy[i+c]*a+copy[j+c]*b)/alpha:0;
    }
    return tex;
  }
  // Stretched optical field for the whole well face, NOT a badge icon.
  // It has material-depth dark troughs and broad reflected graphite/gold
  // swirls; two cached layers rotate continuously on the same scene clock.
  // Nothing is a capture/backdrop. Shape clips them to the recessed opening,
  // and drawing beneath the text keeps the title stable and legible.
  function swirlTexture(seed){
    const side=192,l=layer(side,side),p=l.pixels;
    for(let y=0;y<side;y++)for(let x=0;x<side;x++){
      const dx=(x+.5-side*.5)/(side*.5),dy=(y+.5-side*.5)/(side*.5);
      const r=Math.hypot(dx,dy),a=Math.atan2(dy,dx),n=noise(dx*8+17*seed,dy*7+8);
      const bend=a*2+r*(6.8+seed*.38)+(n-.5)*.72;
      const sweep=Math.sin(bend),farside=.47+.53*Math.cos(a+seed);
      const body=1-sstep(.84,1.0,r),near=.54+.46*sstep(.13,.72,r);
      const broad=bell(sweep,.42)*(.35+.64*farside)*near;
      const spine=bell(sweep-.27,.16)*(.38+.52*n)*near;
      const shadow=bell(Math.sin(bend+1.04),.55)*(.45+.55*n);
      const lit=clamp((.50*broad+.23*spine)*body,0,.58);
      const dark=clamp(.38*shadow*body,0,.6),alpha=lit+dark*(1-lit);
      if(alpha<.003)continue;
      const gold=.21+.48*spine;
      const i=(y*side+x)*4,keep=dark*(1-lit);
      p[i]=(lit*mix(117,207,gold)+keep*10)/alpha;
      p[i+1]=(lit*mix(123,182,gold)+keep*13)/alpha;
      p[i+2]=(lit*mix(130,142,gold)+keep*16)/alpha;
      p[i+3]=alpha*255;
    }
    return l;
  }

  // A tiny cached, volumetric, asymmetric caustic knot. The centre is a
  // pale champagne-white peak, broad gold penumbra and long fading tail.
  // Transformed along actual shared-arm tangents; not flat light bars.
  function glowTexture(){
    const w=96,h=32,l=layer(w,h),p=l.pixels;
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const u=(x+.5)/w,v=(y+.5-h*.5)/(h*.5),n=noise(u*13+32,v*7+5);
      const tail=bell(u-.63,.27)*bell(v,.40)*(.5+.5*n);
      const halo=bell(u-.70,.20)*bell(v,.25);
      const hot=bell(u-.78,.125)*bell(v+.055*Math.sin(u*13),.105);
      const fall=sstep(0,.12,u)*(1-sstep(.91,1,u))*(1-sstep(.78,1,Math.abs(v)));
      const a=clamp((.29*tail+.42*halo+.81*hot)*fall),peak=clamp(hot);
      const i=(y*w+x)*4;p[i]=236+19*peak;p[i+1]=198+49*peak;p[i+2]=148+82*peak;p[i+3]=255*a;
    }
    return l;
  }

  const banks=new Map();
  let bankBuilds=0;
  function materialBank(g){
    const key=g.w+'x'+g.h;
    if(banks.has(key)){const old=banks.get(key);banks.delete(key);banks.set(key,old);return old}
    const arms=[makeArm(g,-1),makeArm(g,1)],field=flowPlan(g,1.15,arms);
    const edges=[
      {x:0,y:0,angle:0,length:g.w,texture:periodic(edgeTexture(g.w,g.edge,1.7,.31,null,g,0))},
      {x:g.w,y:0,angle:90,length:g.h,texture:periodic(edgeTexture(g.h,g.edge,2.6,1.17,null,g,1))},
      {x:g.w,y:g.h,angle:180,length:g.w,texture:periodic(edgeTexture(g.w,g.edge,3.9,2.13,null,g,2))},
      {x:0,y:g.h,angle:270,length:g.h,texture:periodic(edgeTexture(g.h,g.edge,.86,3.05,null,g,3))}
    ];
    const plate=badgeTexture(g.badge,0,field),swirls=[swirlTexture(.36),swirlTexture(1.13)];
    const textures=[...edges.map(e=>e.texture),plate,...swirls,glowTexture()];
    const result={key,edges,plate,swirls,textures,arms};
    banks.set(key,result);bankBuilds++;
    if(banks.size>2)banks.delete(banks.keys().next().value);
    return result;
  }
  function trace(arm,from,to,n){
    const start=clamp(from,0,arm.sink),end=clamp(to,0,arm.sink),points=[];
    for(let k=0;k<=n;k++)points.push(armAt(arm,mix(start,end,k/n)));
    return points;
  }
  function flowMarks(field){
    const strokes=[],dots=[],sprites=[];
    const stroke=(points,width,color,alpha)=>{
      if(alpha>.003)strokes.push({points,width,color,alpha});
    };
    function knot(arm,at,width,height,alpha){
      if(alpha<.003)return;
      const p=armAt(arm,at),first=armAt(arm,at-2),last=armAt(arm,at+2);
      const angle=Math.atan2(last.y-first.y,last.x-first.x)*180/Math.PI;
      sprites.push({point:p,angle,width,height,alpha});
    }
    for(const arm of field.arms){
      const path=trace(arm,arm.feeder,arm.sink,30);
      stroke(path,8,'#50493f',.10);
      stroke(path,2.6,'#caa872',.07);
      // The same crest distance continues past the shoulder and rotates
      // under the dark well's face; no isolated glow around a border box.
      const front=fract(field.t*63/176)*176;
      let at=front+Math.floor((arm.feeder-front)/176)*176;
      for(;at<arm.sink+46;at+=176){
        if(at+44<arm.feeder)continue;
        const q=clamp((at-arm.feeder)/(arm.sink-arm.feeder));
        const alpha=sstep(0,.13,q)*(1-sstep(.94,1,q));
        if(alpha<=.002)continue;
        const crush=bell(at-arm.mouth,42);
        // Three softly overlapping cached knots, curved on the same
        // path, with asymmetric smooth ends instead of outlined dashes.
        for(let k=-1;k<=1;k++){
          const s=at+k*12;
          if(s<arm.feeder||s>arm.sink)continue;
          knot(arm,s,(k===0?34:28)+12*crush,9+3*crush,alpha*(k===0?.95:.53));
        }
      }
    }
    for(const a of field.particles){
      if(a.dark){dots.push({point:a.point,r:1.5,color:'#101317',alpha:a.alpha*.65});continue}
      const tail=trace(a.arm,Math.max(a.start,a.s-a.stretch),a.s,6);
      stroke(tail,2.5,'#d5aa72',a.alpha*.12);
      knot(a.arm,a.s,Math.max(15,a.stretch*.95),5,a.alpha*.86);
      dots.push({point:a.point,r:2.3,color:'#e5ce9e',alpha:a.alpha*.29});
      dots.push({point:a.point,r:.95,color:'#fff1d6',alpha:a.alpha*.90});
    }
    return {strokes,dots,sprites};
  }
  function badgePolygon(b){
    // Same aperture profile as plateDistance, sampled at side/corner
    // boundaries. It never creates a rectangular backing outside the well.
    const left=[];
    for(let y=0;y<=b.height;y+=2){
      const flare=16*sstep(0,b.height*.45,y);
      const x=Math.max(flare,b.cut+16-(b.height-y));
      left.push(P(b.x+x,b.y+y));
    }
    const right=left.slice().reverse().map(p=>P(2*b.x+b.width-p.x,p.y));
    return left.concat(right).reverse();
  }
  function validateFrame(time,phase,reduced){
    if(typeof phase!=='string'||!Object.hasOwn(PHASES,phase)||typeof reduced!=='boolean'||
       !Number.isFinite(time)||time<0)throw new TypeError('invalid demo frame');
  }
  function scene(w,h,time=0,phase='acting',reduced=false,bank=null){
    validateFrame(time,phase,reduced);
    const g=geometry(w,h),b=bank||materialBank(g);
    const field=flowPlan(g,reduced?0:time%100000,b.arms),t=field.t;
    const specs=b.edges.map((e,i)=>{
      const base=(35+5*i)*t+14*Math.sin(t*.68+.8*i),pace=1.02+.035*Math.sin(t*.94+i);
      // Two top half-flows converge into the well. The join is beneath its
      // open mouth; sides/bottom have continuous wrap and different velocities.
      const segment=(from,to,dir)=>({from,to,shift:fract(dir*base/e.length)*e.length,
        echo:fract(dir*(base*.73+e.length*.26)/e.length)*e.length,pace});
      const segments=i===0?[segment(0,e.length/2,1),segment(e.length/2,e.length,-1)]:
        [segment(0,e.length,i===1?-1:1)];
      return {...e,index:i,segments};
    });
    const link=(waveAt(field.arms[0].mouth,t)+waveAt(field.arms[1].mouth,t))/2;
    const swirls=[
      {texture:5,angle:35+t*27,alpha:.86+.06*link,sx:1.22,sy:1.15,dx:8*Math.sin(t*.78),dy:3*Math.cos(t*.88)},
      {texture:6,angle:-24-t*18,alpha:.42+.10*link,sx:1.54,sy:1.06,dx:-10*Math.sin(t*.59),dy:4*Math.sin(t*.73)}
    ];
    return {...g,edges:specs,plate:b.plate,phase,bank:b,field,swirls,marks:flowMarks(field),polygon:badgePolygon(g.badge)};
  }
  const materials=scene;
  const surfaces=new WeakMap();
  function prepareFrame(canvas,w,h,dpr=1){
    // The visible surface is not touched. The paired launcher can warm the
    // synthetic source textures before its common monotonic start.
    const g=geometry(w,h),key=w+'x'+h,old=surfaces.get(canvas);
    if(old&&old.bank.key===key)return old.bank.textures.length;
    const bank=materialBank(g),pool=bank.textures.map(tex=>{
      const c=canvas.ownerDocument.createElement('canvas');c.width=tex.width;c.height=tex.height;
      const ctx=c.getContext('2d');if(!ctx)throw Error('texture Canvas unavailable');
      ctx.putImageData(new ImageData(tex.pixels,tex.width,tex.height),0,0);return c
    });
    surfaces.set(canvas,{bank,pool,last:null});
    return pool.length;
  }
  const pointPath=(ctx,points,close=false)=>{
    ctx.beginPath();points.forEach((p,i)=>(i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y)));
    if(close)ctx.closePath();
  };
  function addPolygon(ctx,points){
    points.forEach((p,i)=>(i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y)));ctx.closePath();
  }
  function regionRect(g){
    return [[0,0,g.w,g.edge],[0,g.h-g.edge,g.w,g.edge],[0,0,g.edge,g.h],
      [g.w-g.edge,0,g.edge,g.h]];
  }
  // The original concave well is unchanged. These two small controls
  // live *inside* it; the native owner (not this painter) admits input.
  const LIVE_PHASES=Object.freeze({
    acting:['叩问接管','正在操作'],listening:['叩问聆听','操控会话有效'],
    paused:['叩问暂停','操作已暂停'],waiting:['叩问等待确认','等待确认']
  });
  const MIC_LABELS=Object.freeze({
    recording:'临时静音',muted:'恢复麦克风',muting:'正在静音',resuming:'正在恢复',unknown:'释放未核实'
  });
  function controlsLayout(w,h){
    const b=geometry(w,h).badge;
    return {mic:[b.x+9,18,b.x+88,58,6],stop:[b.x+b.width-74,18,b.x+b.width-9,58,6]};
  }
  function livePresentation(p){
    if(!p||Object.getPrototypeOf(p)!==Object.prototype||
       Object.keys(p).sort().join(',')!=='left_enabled,mic,phase,revision'||
       !Number.isSafeInteger(p.revision)||p.revision<=0||
       !Object.hasOwn(LIVE_PHASES,p.phase)||!Object.hasOwn(MIC_LABELS,p.mic)||
       typeof p.left_enabled!=='boolean'||
       p.left_enabled!==['recording','muted'].includes(p.mic))
      throw new TypeError('invalid native control presentation');
    return p;
  }
  function controlPath(ctx,r){
    const [l,t,x,b,rad]=r;
    ctx.beginPath();ctx.moveTo(l+rad,t);ctx.lineTo(x-rad,t);
    ctx.quadraticCurveTo(x,t,x,t+rad);ctx.lineTo(x,b-rad);
    ctx.quadraticCurveTo(x,b,x-rad,b);ctx.lineTo(l+rad,b);
    ctx.quadraticCurveTo(l,b,l,b-rad);ctx.lineTo(l,t+rad);
    ctx.quadraticCurveTo(l,t,l+rad,t);ctx.closePath();
  }
  function drawLiveControls(ctx,g,p){
    const b=g.badge,tx=b.x+b.width/2,rects=controlsLayout(g.w,g.h);
    ctx.save();ctx.globalAlpha=1;ctx.textBaseline='alphabetic';ctx.textAlign='center';
    // Restrained inner-recess controls, no separate floating box or icon.
    const label=([l,t,r,bb,rad],text,enabled,strong)=>{
      ctx.save();controlPath(ctx,[l,t,r,bb,rad]);
      ctx.fillStyle=strong?'rgba(9,8,12,.70)':'rgba(9,8,12,.46)';ctx.fill();
      ctx.strokeStyle=enabled?(strong?'rgba(236,214,172,.64)':'rgba(236,214,172,.34)'):'rgba(236,214,172,.18)';
      ctx.lineWidth=.8;ctx.stroke();
      ctx.fillStyle=enabled?'#fff1db':'rgba(236,214,172,.55)';
      ctx.font=(strong?'700 13px ':'600 12px ')+'"Noto Sans CJK SC","Microsoft YaHei",sans-serif';
      ctx.fillText(text,(l+r)/2,t+25);ctx.restore();
    };
    label(rects.mic,MIC_LABELS[p.mic],p.left_enabled,false);
    label(rects.stop,'停止操作',true,true);
    ctx.fillStyle='#fff1db';ctx.font='700 16px "Noto Sans CJK SC","Microsoft YaHei",sans-serif';
    ctx.fillText(LIVE_PHASES[p.phase][0],tx,b.y+33);
    ctx.fillStyle='#ecd6ac';ctx.font='600 11px "Noto Sans CJK SC","Microsoft YaHei",sans-serif';
    ctx.fillText(LIVE_PHASES[p.phase][1],tx,b.y+53);
    ctx.restore();
  }
  function paintAuthorizedFrame(canvas,w,h,time,presentation,reduced=false,dpr=1){
    const p=livePresentation(presentation);
    return paintFrame(canvas,w,h,time,p.phase,reduced,dpr,p);
  }
  function paintFrame(canvas,w,h,time,phase='acting',reduced=false,dpr=1,presentation=null){
    validateFrame(time,phase,reduced);
    prepareFrame(canvas,w,h,dpr);
    const state=surfaces.get(canvas),m=scene(w,h,time,phase,reduced,state.bank),scale=clamp(dpr||1,1,2);
    const iw=Math.round(w*scale),ih=Math.round(h*scale),ctx=canvas.getContext('2d',{alpha:true});
    if(!ctx)throw Error('alpha Canvas unavailable');
    if(canvas.width!==iw)canvas.width=iw;if(canvas.height!==ih)canvas.height=ih;
    ctx.setTransform(scale,0,0,scale,0,0);ctx.globalAlpha=1;ctx.imageSmoothingEnabled=true;
    const key=w+'x'+h+'@'+scale;
    if(state.last!==key){ctx.clearRect(0,0,w,h);state.last=key}
    else{
      // Clear only the old/new dirty edge and well area; the untouched
      // central region remains truly transparent without a full raster copy.
      for(const [x,y,ww,hh] of regionRect(m))ctx.clearRect(x-2,y-2,ww+4,hh+4);
      const b=m.badge;ctx.clearRect(b.x-2,b.y-2,b.width+4,b.height+4);
    }
    for(const e of m.edges){
      ctx.save();ctx.translate(e.x,e.y);ctx.rotate(e.angle*Math.PI/180);
      for(const seg of e.segments){
        ctx.save();ctx.beginPath();ctx.rect(seg.from,0,seg.to-seg.from,m.edge);ctx.clip();
        ctx.globalAlpha=.94;
        const buf=state.pool[e.index],dd=m.edge;
        ctx.drawImage(buf,seg.shift-e.length,0,e.length,dd);ctx.drawImage(buf,seg.shift,0,e.length,dd);
        ctx.globalAlpha=.18;
        // The second, smaller-depth reflection moves at a distinct speed.
        ctx.drawImage(buf,seg.echo-e.length,0,e.length,dd*.67*seg.pace);
        ctx.drawImage(buf,seg.echo,0,e.length,dd*.67*seg.pace);
        ctx.restore();
      }
      ctx.restore();
    }
    const b=m.badge;
    ctx.globalAlpha=1;ctx.drawImage(state.pool[4],b.x,b.y,b.width,b.height);
    // Entire well has visibly turning subsurface light and shadow, clipped
    // inside the carved notch. No independent sphere or logo is drawn.
    ctx.save();pointPath(ctx,m.polygon,true);ctx.clip();
    for(const spin of m.swirls){
      ctx.save();ctx.globalAlpha=spin.alpha;ctx.translate(b.x+b.width/2+spin.dx,b.y+b.height/2+spin.dy);
      ctx.scale(b.width*.5*spin.sx,b.height*.5*spin.sy);ctx.rotate(spin.angle*Math.PI/180);
      ctx.drawImage(state.pool[spin.texture],-1,-1,2,2);ctx.restore();
    }
    ctx.restore();
    // Use the same paths and clips as offline proof. All marks are limited
    // to the four narrow strips or the carved notch, never the screen centre.
    ctx.save();ctx.globalAlpha=1;ctx.beginPath();
    for(const r of regionRect(m))ctx.rect(...r);
    addPolygon(ctx,m.polygon);ctx.clip();
    ctx.lineCap='round';ctx.lineJoin='round';
    for(const a of m.marks.strokes){
      pointPath(ctx,a.points);ctx.globalAlpha=a.alpha;ctx.strokeStyle=a.color;ctx.lineWidth=a.width;ctx.stroke();
    }
    for(const a of m.marks.sprites){
      ctx.save();ctx.translate(a.point.x,a.point.y);ctx.rotate(a.angle*Math.PI/180);ctx.globalAlpha=a.alpha;
      ctx.drawImage(state.pool[7],-a.width*.66,-a.height/2,a.width,a.height);ctx.restore();
    }
    for(const a of m.marks.dots){
      ctx.beginPath();ctx.arc(a.point.x,a.point.y,a.r,0,2*Math.PI);ctx.globalAlpha=a.alpha;ctx.fillStyle=a.color;ctx.fill();
    }
    ctx.restore();
    if(presentation!==null){
      drawLiveControls(ctx,m,livePresentation(presentation));
      return;
    }
    const tx=b.x+b.width/2;
    ctx.globalAlpha=1;ctx.textBaseline='alphabetic';ctx.textAlign='center';ctx.fillStyle='#fff1db';
    ctx.font='700 20px "Noto Sans CJK SC","Microsoft YaHei",sans-serif';
    ctx.fillText(PHASES[phase],tx,b.y+33);
    ctx.fillStyle='#ecd6ac';
    ctx.font='600 12px "Noto Sans CJK SC","Microsoft YaHei",sans-serif';
    ctx.fillText('效果演示 · 未接管',tx,b.y+55);
  }

  // Reproducible offline keyframes: wrap the *same* procedurally generated
  // raster textures in PNG. Native animation never encodes PNGs.
  const TABLE=Uint32Array.from({length:256},(_,i)=>{let x=i;for(let k=0;k<8;k++)x=(x&1)?0xedb88320^(x>>>1):x>>>1;return x>>>0});
  function concat(chunks){
    const out=new Uint8Array(chunks.reduce((n,c)=>n+c.length,0));let at=0;
    for(const c of chunks){out.set(c,at);at+=c.length}return out;
  }
  const u32=n=>Uint8Array.of(n>>>24,n>>>16,n>>>8,n);
  function chunk(type,data){
    const tag=Uint8Array.from(type,c=>c.charCodeAt(0)),body=concat([tag,data]);let crc=0xffffffff;
    for(const b of body)crc=TABLE[(crc^b)&255]^(crc>>>8);
    return concat([u32(data.length),body,u32((crc^0xffffffff)>>>0)]);
  }
  function png(tex){
    const {width:w,height:h,pixels}=tex,raw=new Uint8Array(h*(w*4+1));
    for(let y=0;y<h;y++)raw.set(pixels.subarray(y*w*4,(y+1)*w*4),y*(w*4+1)+1);
    const blocks=[Uint8Array.of(0x78,0x01)];
    let a=1,b=0;
    for(let i=0;i<raw.length;i+=65535){
      const seg=raw.subarray(i,i+65535),n=seg.length;
      blocks.push(Uint8Array.of(i+n===raw.length?1:0,n&255,n>>>8,(~n)&255,(~n)>>>8&255),seg);
      for(const v of seg){a=(a+v)%65521;b=(b+a)%65521}
    }
    blocks.push(u32((b<<16)|a));
    return concat([Uint8Array.of(137,80,78,71,13,10,26,10),
      chunk('IHDR',concat([u32(w),u32(h),Uint8Array.of(8,6,0,0,0)])),
      chunk('IDAT',concat(blocks)),chunk('IEND',new Uint8Array())]);
  }
  function b64(bytes){
    if(typeof Buffer!=='undefined')return Buffer.from(bytes).toString('base64');
    let v='';for(let i=0;i<bytes.length;i+=8192)v+=String.fromCharCode(...bytes.subarray(i,i+8192));
    return btoa(v);
  }

  function renderFrame(w,h,time=0,phase='acting',reduced=false){
    const m=scene(w,h,time,phase,reduced),b=m.badge;
    const f=n=>Number(n.toFixed(4));
    const pts=points=>points.map(p=>f(p.x)+','+f(p.y)).join(' ');
    const rect=(x,y,ww,hh)=>'<rect x="'+f(x)+'" y="'+f(y)+'" width="'+f(ww)+'" height="'+f(hh)+'"/>';
    const use=(i,x,y,ww,hh,opacity=1)=>'<use xlink:href="#tex'+i+'" opacity="'+f(opacity)+'" transform="translate('+f(x)+' '+f(y)+') scale('+f(ww)+' '+f(hh)+')"/>';
    let s='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 '+w+' '+h+'" width="'+w+'" height="'+h+'" role="img" aria-label="接管视觉效果演示，未授权、未接管"><defs>';
    m.bank.textures.forEach((tex,i)=>{s+='<image id="tex'+i+'" width="1" height="1" preserveAspectRatio="none" xlink:href="data:image/png;base64,'+b64(png(tex))+'"/>'});
    const poly='<polygon points="'+pts(m.polygon)+'"/>';
    s+='<clipPath id="wellclip">'+poly+'</clipPath><clipPath id="allclip">'+regionRect(m).map(r=>rect(...r)).join('')+poly+'</clipPath>';
    for(const e of m.edges)e.segments.forEach((seg,j)=>{s+='<clipPath id="s'+e.index+'-'+j+'">'+rect(seg.from,0,seg.to-seg.from,m.edge)+'</clipPath>'});
    s+='</defs>';
    for(const e of m.edges){
      s+='<g transform="translate('+e.x+' '+e.y+') rotate('+e.angle+')">';
      e.segments.forEach((seg,j)=>{
        s+='<g clip-path="url(#s'+e.index+'-'+j+')">';
        s+=use(e.index,seg.shift-e.length,0,e.length,m.edge,.94)+use(e.index,seg.shift,0,e.length,m.edge,.94);
        s+=use(e.index,seg.echo-e.length,0,e.length,m.edge*.67*seg.pace,.18)+use(e.index,seg.echo,0,e.length,m.edge*.67*seg.pace,.18);
        s+='</g>';
      });s+='</g>';
    }
    s+=use(4,b.x,b.y,b.width,b.height);
    s+='<g clip-path="url(#wellclip)">';
    for(const spin of m.swirls){
      s+='<g opacity="'+f(spin.alpha)+'" transform="translate('+f(b.x+b.width/2+spin.dx)+' '+f(b.y+b.height/2+spin.dy)+') scale('+f(b.width*.5*spin.sx)+' '+f(b.height*.5*spin.sy)+') rotate('+f(spin.angle)+')">'+use(spin.texture,-1,-1,2,2)+'</g>';
    }
    s+='</g><g clip-path="url(#allclip)" fill="none" stroke-linejoin="round" stroke-linecap="round">';
    for(const a of m.marks.strokes)s+='<polyline points="'+pts(a.points)+'" stroke="'+a.color+'" stroke-width="'+f(a.width)+'" opacity="'+f(a.alpha)+'"/>';
    for(const a of m.marks.sprites)s+='<g transform="translate('+f(a.point.x)+' '+f(a.point.y)+') rotate('+f(a.angle)+')">'+use(7,-a.width*.66,-a.height/2,a.width,a.height,a.alpha)+'</g>';
    for(const a of m.marks.dots)s+='<circle cx="'+f(a.point.x)+'" cy="'+f(a.point.y)+'" r="'+f(a.r)+'" fill="'+a.color+'" opacity="'+f(a.alpha)+'"/>';
    s+='</g>';
    const tx=b.x+b.width/2;
    s+='<text text-anchor="middle" x="'+tx+'" y="'+(b.y+33)+'" font-family="Noto Sans CJK SC,Microsoft YaHei,sans-serif" font-size="20" font-weight="700" fill="#fff1db">'+PHASES[phase]+'</text>';
    s+='<text text-anchor="middle" x="'+tx+'" y="'+(b.y+55)+'" font-family="Noto Sans CJK SC,Microsoft YaHei,sans-serif" font-size="12" font-weight="600" fill="#ecd6ac">效果演示 · 未接管</text>';
    return s+'</svg>';
  }
  const cacheStats=()=>({banks:banks.size,bankBuilds});
  const api=Object.freeze({geometry,materials,scene,prepareFrame,renderFrame,paintFrame,paintAuthorizedFrame,controlsLayout,LIVE_PHASES,MIC_LABELS,PHASES,flowPlan,armAt,waveAt,edgeDistance,FLOW_RATE,cacheStats});
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.XukongTakeoverHaloMaterial=api;
})(globalThis);
