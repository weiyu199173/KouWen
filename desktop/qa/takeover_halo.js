/* Local, synthetic takeover-effect material. No desktop pixels, screen API,
 * model, media, control state or input. All texture pixels are generated here.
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
  function over(p,i,r,g,b,a){
    a=clamp(a);if(a<.001)return;
    const before=p[i+3]/255,keep=before*(1-a),next=a+keep;
    p[i]=(r*a+p[i]*keep)/next;p[i+1]=(g*a+p[i+1]*keep)/next;
    p[i+2]=(b*a+p[i+2]*keep)/next;p[i+3]=next*255;
  }
  function splat(l,x,y,rx,ry,r,g,b,a,mask){
    for(let iy=Math.max(0,Math.floor(y-3*ry));iy<=Math.min(l.height-1,Math.ceil(y+3*ry));iy++){
      const fy=bell(iy+.5-y,ry);
      for(let ix=Math.max(0,Math.floor(x-3*rx));ix<=Math.min(l.width-1,Math.ceil(x+3*rx));ix++){
        if(mask&&!mask(ix+.5,iy+.5))continue;
        over(l.pixels,(iy*l.width+ix)*4,r,g,b,a*fy*bell(ix+.5-x,rx));
      }
    }
  }
  // One depth field for each side, with asymmetric travelling tidal knots.
  // Paired shadow and caustic highlights describe the curvature of an
  // invented translucent material rather than attempting backdrop capture.
  function edgeTexture(length,d,t,seed,well=null){
    const w=Math.min(580,Math.max(120,Math.ceil(length/2.8))), l=layer(w,d),p=l.pixels;
    const lensA=fract(.19+seed*.27+t*.029),lensB=fract(.69+seed*.17-t*.018);
    const lensC=fract(.94+seed*.23+t*.012),ratio=w/length;
    const knots=[{u:lensA,a:Math.min(154,length*.21),b:d*.92,offset:d*.31,energy:1},
      {u:lensB,a:Math.min(114,length*.16),b:d*.78,offset:d*.23,energy:.79}];
    for(let x=0;x<w;x++){
      const u=(x+.5)/w, q=u*7+seed*3.7;
      const n=noise(q+t*.14,seed*7), fine=noise(q*2.7-t*.23,seed*3+6);
      const k1=bell(circ(u,lensA),.065),k2=.83*bell(circ(u,lensB),.092),k3=.57*bell(circ(u,lensC),.044);
      const lens=clamp(k1+k2+k3);
      const bend=Math.sin(u*19-t*.56+seed*2.1), curl=Math.sin(u*33+t*.74+seed);
      // Shallow elsewhere; 3D-looking local lobes reach farther inward but
      // stay entirely inside the narrow edge texture.
      // On the top side only, the two shoulders feed into the recessed status well.
      const px=u*length,shoulder=well?Math.min(Math.abs(px-well.x),Math.abs(px-well.x-well.width)):length;
      const inlet=well?bell(shoulder,34):0;
      const crest=d*clamp(.24+.16*n+.12*bend+.37*lens+.06*curl+.13*inlet,.14,.91);
      const lower=crest*(.57+.12*fine), thin=crest*(.94+.028*curl);
      const shimmer=clamp(.13+.42*lens+.33*fine+.14*bend), glints=sstep(.48,.87,noise(q*5+t*.25,seed+2)+.29*lens);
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
        const feed=bell(v-feedDepth,1.4+.8*inlet)*inlet*(.15+.45*glints);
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
    // Tiny elongated embers and black droplets drifting in the lens depth.
    // Their count is fixed; no dense confetti or flashing white border.
    for(let n=0;n<4;n++){
      const k=knots[n%2],flow=fract(t*(.076+.015*n)+seed*.17+n*.225);
      const u=fract(k.u+(flow-.5)*k.a*2/length);
      let x=u*w,y=d*(.27+.33*Math.sin(Math.PI*flow))+.8*Math.sin(t+n);
      if(well&&n>1){
        const side=n===2?-1:1,gate=side<0?well.x:well.x+well.width;
        x=(gate+side*(65-73*flow*flow))*ratio;
        y=d*(.25+.48*flow*flow);
      }
      const fade=.3+.67*Math.sin(Math.PI*flow)**.55, stretch=8+16*flow;
      if(n===1){splat(l,x,y,Math.max(.65,6*ratio),1.3,12,14,17,.57)}
      else{
        splat(l,x-stretch*.43*ratio,y,Math.max(.8,stretch*ratio),1.8,222,180,124,.23*fade);
        splat(l,x,y,Math.max(.65,5.3*ratio),.73,255,241,213,.91*fade);
      }
    }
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
  function badgeTexture(b,t){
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
      const horizon=light[face]*(.05+.72*hot+.50*inlet)*breaks;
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
    // The inlet is formed by the upper edge itself. Embers follow the
    // sides downward, curve around the lower chamfer, and disappear into
    // its dark seam. They do not pass over text or form a new icon.
    const rim=(x,y)=>{
      const d=plateDistance(x,y,w,h,cut)[0];
      return d>1&&d<11&&(x<58||x>w-58);
    };
    for(let n=0;n<6;n++){
      const u=fract(t*(.20+.018*(n%3))+n/6),side=n%2===0?-1:1;
      const travel=Math.min(1,u/.87),fall=Math.max(0,(u-.87)/.13);
      const path=travel*(.37+.63*travel),corner=sstep(.74,1,path);
      const y=3+(h-8)*path-2*corner;
      const depth=16*sstep(0,h*.45,y)+5.2+20*corner+fall*4;
      const x=side<0?depth:w-depth;
      const a=.76*Math.sin(Math.PI*u)**.55*(1-fall),radius=.68+.65*(1-u);
      splat(l,x-side*1.2,y-3,1.5*radius,4.0*radius,230,191,143,a*.27,rim);
      splat(l,x,y,.78*radius,2.0*radius,n===2?18:255,n===2?20:239,n===2?23:210,a,rim);
    }
    return l;
  }
  function materials(w,h,time=0,phase='acting',reduced=false){
    if(typeof phase!=='string'||!Object.hasOwn(PHASES,phase)||typeof reduced!=='boolean'||
       !Number.isFinite(time)||time<0)throw new TypeError('invalid demo frame');
    const g=geometry(w,h),t=reduced?0:time%100000;
    const edges=[
      {x:0,y:0,angle:0,length:w,texture:edgeTexture(w,g.edge,t,.31,g.badge)},
      {x:w,y:0,angle:90,length:h,texture:edgeTexture(h,g.edge,t,1.17)},
      {x:w,y:h,angle:180,length:w,texture:edgeTexture(w,g.edge,t,2.13)},
      {x:0,y:h,angle:270,length:h,texture:edgeTexture(h,g.edge,t,3.05)}
    ];
    return {...g,edges,plate:badgeTexture(g.badge,t),phase};
  }
  // Reusable Canvas buffers for the native WebKit path. Only the four
  // generated edge strips and badge are painted; there is no backdrop.
  const surfaces=new WeakMap();
  function paintFrame(canvas,w,h,time,phase='acting',reduced=false,dpr=1){
    const m=materials(w,h,time,phase,reduced), scale=clamp(dpr||1,1,2);
    const iw=Math.round(w*scale),ih=Math.round(h*scale);
    if(canvas.width!==iw)canvas.width=iw;if(canvas.height!==ih)canvas.height=ih;
    const ctx=canvas.getContext('2d',{alpha:true});
    if(!ctx)throw new Error('alpha Canvas unavailable');
    ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,iw,ih);ctx.setTransform(scale,0,0,scale,0,0);
    let pool=surfaces.get(canvas);
    if(!pool){pool=Array.from({length:5},()=>canvas.ownerDocument.createElement('canvas'));surfaces.set(canvas,pool);}
    function drawMaterial(tex,x,y,angle,dw,dh,i){
      const c=pool[i];if(c.width!==tex.width)c.width=tex.width;if(c.height!==tex.height)c.height=tex.height;
      const tctx=c.getContext('2d');tctx.putImageData(new ImageData(tex.pixels,tex.width,tex.height),0,0);
      ctx.save();ctx.translate(x,y);ctx.rotate(angle*Math.PI/180);
      ctx.imageSmoothingEnabled=true;ctx.drawImage(c,0,0,dw,dh);ctx.restore();
    }
    m.edges.forEach((e,i)=>drawMaterial(e.texture,e.x,e.y,e.angle,e.length,m.edge,i));
    drawMaterial(m.plate,m.badge.x,m.badge.y,0,m.badge.width,m.badge.height,4);
    const tx=m.badge.x+m.badge.width/2;
    ctx.textBaseline='alphabetic';ctx.textAlign='center';ctx.fillStyle='#fff1db';
    ctx.font='700 20px "Noto Sans CJK SC","Microsoft YaHei",sans-serif';
    ctx.fillText(PHASES[phase],tx,m.badge.y+33);
    ctx.fillStyle='#ecd6ac';
    ctx.font='600 12px "Noto Sans CJK SC","Microsoft YaHei",sans-serif';
    ctx.fillText('效果演示 · 未接管',tx,m.badge.y+55);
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
    const m=materials(w,h,time,phase,reduced), img=(tex,ww,hh)=>'<image width="'+ww+'" height="'+hh+'" preserveAspectRatio="none" xlink:href="data:image/png;base64,'+b64(png(tex))+'"/>';
    let s='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 '+w+' '+h+'" width="'+w+'" height="'+h+'" role="img" aria-label="接管视觉效果演示，未授权、未接管">';
    for(const e of m.edges)s+='<g transform="translate('+e.x+' '+e.y+') rotate('+e.angle+')">'+img(e.texture,e.length,m.edge)+'</g>';
    const b=m.badge,tx=b.x+b.width/2;
    s+='<g transform="translate('+b.x+' '+b.y+')">'+img(m.plate,b.width,b.height)+'</g>';
    s+='<text text-anchor="middle" x="'+tx+'" y="'+(b.y+33)+'" font-family="Noto Sans CJK SC,Microsoft YaHei,sans-serif" font-size="20" font-weight="700" fill="#fff1db">'+PHASES[phase]+'</text>';
    s+='<text text-anchor="middle" x="'+tx+'" y="'+(b.y+55)+'" font-family="Noto Sans CJK SC,Microsoft YaHei,sans-serif" font-size="12" font-weight="600" fill="#ecd6ac">效果演示 · 未接管</text>';
    return s+'</svg>';
  }
  const api=Object.freeze({geometry,materials,renderFrame,paintFrame,PHASES});
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.XukongTakeoverHaloDemo=api;
})(globalThis);
