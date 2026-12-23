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
    const width=Math.min(360,w-36),height=76;
    return {w,h,edge,badge:{x:Math.round((w-width)/2),y:8,width,height,cut:13}};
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
  function edgeTexture(length,d,t,seed){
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
      const crest=d*clamp(.24+.16*n+.12*bend+.37*lens+.06*curl,.14,.91);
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
        let coreLight=0,bloom=0;
        for(const k of arcs){
          const localY=(v+k.offset+warp*.44)/k.b,r=Math.sqrt(k.qx*k.qx+localY*localY);
          const dist=(r-1)*k.b;
          const torn=.22+.78*sstep(.23,.81,grain*.48+fine*.35+k.hot*.24);
          const high=clamp(.15+.76*k.hot+.28*glints);
          // Dense near-side emission with a hot white spine, orange/gold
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
        const warmth=clamp(surface+causticA+causticB+bloom+coreLight,0,.94)*fade;
        const dark=clamp(shadow,0,.84)*fade;
        const a=warmth+dark*(1-warmth);
        if(a<.003)continue;
        const peak=clamp(surface*2.1+glints*.10+coreLight*1.78), wet=grain*.10;
        const gr=181+peak*74,gg=108+peak*137,gb=45+peak*165;
        const keep=dark*(1-warmth),i=(y*w+x)*4;
        p[i]=(warmth*gr+keep*(11+grain*18))/a;
        p[i+1]=(warmth*gg+keep*(8+wet*50))/a;
        p[i+2]=(warmth*gb+keep*(15+grain*19))/a;
        p[i+3]=a*255;
      }
    }
    // Tiny elongated embers and black droplets drifting in the lens depth.
    // Their count is fixed; no dense confetti or flashing white border.
    for(let n=0;n<4;n++){
      const k=knots[n%2],flow=fract(t*(.076+.015*n)+seed*.17+n*.225);
      const u=fract(k.u+(flow-.5)*k.a*2/length);
      const x=u*w,y=d*(.27+.33*Math.sin(Math.PI*flow))+.8*Math.sin(t+n);
      const fade=.3+.67*Math.sin(Math.PI*flow)**.55, stretch=8+16*flow;
      if(n===1){splat(l,x,y,Math.max(.65,6*ratio),1.3,5,3,9,.57)}
      else{
        splat(l,x-stretch*.43*ratio,y,Math.max(.8,stretch*ratio),1.8,211,113,35,.23*fade);
        splat(l,x,y,Math.max(.65,5.3*ratio),.73,255,239,189,.91*fade);
      }
    }
    return l;
  }
  // Signed inside distances for the eight chamfered faces of a dark,
  // solid-seeming glass plate. Positive is inside the polygon.
  function plateDistance(x,y,w,h,cut){
    let d=y,face=0,q=w-x;
    if(q<d){d=q;face=1}q=h-y;if(q<d){d=q;face=2}
    q=x;if(q<d){d=q;face=3}
    q=(x+y-cut)*.70710678;if(q<d){d=q;face=4}
    q=(w-x+y-cut)*.70710678;if(q<d){d=q;face=5}
    q=(w-x+h-y-cut)*.70710678;if(q<d){d=q;face=6}
    q=(x+h-y-cut)*.70710678;if(q<d){d=q;face=7}
    return [d,face];
  }
  function badgeTexture(b,t){
    const w=b.width,h=b.height,l=layer(w,h),p=l.pixels,cx=45,cy=h*.5;
    const cut=b.cut,light=[1,.38,.12,.65,.94,.82,.23,.31];
    const mask=(x,y)=>plateDistance(x,y,w,h,cut)[0]>.5;
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const [d,face]=plateDistance(x+.5,y+.5,w,h,cut);
      if(d<-.65)continue;
      const u=x/w,v=y/h,grain=noise(x*.26,y*.27), sw=noise(x*.026+t*.065,y*.054);
      const polish=bell(y-(8+u*17+4*Math.sin(u*5)),6.8)*(.91-.44*u);
      const cool=bell(y-h*.24,16)*(.56+.44*noise(u*5+.3,v*3+.5));
      const mirror=bell(u-.29,.32)*bell(v-.09,.27);
      const vein=bell(Math.sin(u*17+v*8+sw*2+grain*.12),.17)*.6;
      const baseR=7+9*(1-v)+16*polish+4*vein+6*cool+23*mirror;
      const baseG=6+7*(1-v)+14*polish+2*vein+5*cool+15*mirror;
      const baseB=13+9*(1-v)+20*polish+4*vein+14*cool+35*mirror;
      const hot=bell(u-.17,.12)+.72*bell(u-.91,.07);
      const horizon=light[face]*(.08+.92*hot);
      // The near chamfer face reflects a broken gold-white sheen; the
      // far face is black glass of visible thickness and a recessed seam.
      const outer=bell(d-.94,.68)*(.06+.94*horizon);
      const bevel=bell(d-3.1,1.7)*(.055+.55*horizon);
      const seam=bell(d-6.3,1.4)*.62*(1-horizon*.48);
      const glint=bell(d-3.3,.55)*hot*.55*light[face]*sstep(.32,.78,noise(u*50+face,2+t*.11));
      const gold=clamp(outer*.78+bevel*.64+glint)*(0.62+.38*noise(u*11+face,5+t*.08));
      const shadow=clamp(seam+bell(d-2.7,1.7)*.4*(1-horizon),0,.85);
      const a=clamp(d+.65,0,1)*(.97-.07*polish),i=(y*w+x)*4;
      p[i]=mix(baseR*(1-shadow),195+60*horizon,gold);
      p[i+1]=mix(baseG*(1-shadow),123+120*horizon,gold);
      p[i+2]=mix(baseB*(1-shadow),47+151*horizon,gold);
      p[i+3]=a*255;
      const xx=x+.5-cx,yy=y+.5-cy,rad=Math.sqrt(xx*xx+yy*yy);
      if(rad>35||d<4)continue;
      // Obsidian sphere with a soft violet mirror highlight. The tilted,
      // thick, multi-band accretion disk has a rear half occluded by the
      // sphere and a bright near half crossing its foreground.
      const rx=xx*.91-yy*.414,ry=xx*.414+yy*.91;
      const sy=ry/.37,ring=Math.sqrt(rx*rx+sy*sy),angle=Math.atan2(sy,rx);
      const fluid=noise(angle*3.8+t*.22,ring*.33+4);
      const lobe=clamp(.55+.38*Math.cos(angle+.54)+.19*fluid);
      const hotArc=bell(Math.sin(angle+.43),.20)*.55+bell(Math.sin(angle+1.7),.12)*.2;
      const disk=bell(ring-22,3.3)*(.45+.45*fluid);
      const bands=bell(ring-18.3,1.06)*.62+bell(ring-22.9,.96)*.76+
        bell(ring-27.0,.75)*.64+bell(ring-30.2,1.13)*.17;
      const corona=bell(rad-19,8.0)*.20+bell(ring-26,6.7)*.15;
      over(p,i,177,88,30,corona);
      if(rad<16.2){
        const core=sstep(16.2,15.2,rad);
        const spec=bell(xx+5.7,3.7)*bell(yy+6.3,5.2);
        const soft=bell(xx+8.5,8.4)*bell(yy+6,9.8);
        const dim=bell(xx-8,3)*bell(yy+5,4.6);
        over(p,i,5+55*soft+115*spec+23*dim,4+35*soft+90*spec+14*dim,
          10+61*soft+117*spec+27*dim,.99*core);
        const silhouette=bell(rad-15.4,.72)*(.13+.76*clamp((-yy+xx*.31)/16));
        over(p,i,254,197,107,silhouette);
      }
      if(rad>15.6||ry>1.1){
        const front=ry>0?1:.53;
        over(p,i,165+58*lobe,76+72*lobe,25+30*lobe,clamp((disk*.76+bands*.48)*front));
        over(p,i,255,210+29*lobe,127+66*lobe,clamp(bands*(.66+.45*hotArc)*lobe*front));
        over(p,i,255,248,217,clamp(bell(ring-22.9,.67)*hotArc*lobe*front));
      }
    }
    // Motion along beveled top/bottom rim, then spiralling into the core.
    // Readable text is in the middle, so these never run over its glyphs.
    for(let n=0;n<9;n++){
      const u=fract(t*.23+n/9),top=n%2!==0,edgeY=top?3.8:h-3.8;
      const start=w*(.25+.69*((n*5%9)/8)),travel=Math.min(1,u/.72),fall=Math.max(0,(u-.72)/.28);
      let x,y;
      if(u<.72){x=mix(start,cx+23,travel*travel);y=edgeY+(top?1:-1)*Math.sin(travel*Math.PI)*1.5}
      else{
        const theta=(top?-1:1)*(1.5+fall*3.8),r=23*(1-fall);
        x=cx+r*Math.cos(theta);y=cy+r*.58*Math.sin(theta);
      }
      const a=.63*Math.sin(Math.PI*u)**.6;
      const radius=.7+.65*(1-u);
      splat(l,x+2,y,4.8*radius,1.9*radius,214,113,36,a*.26,mask);
      splat(l,x,y,2.0*radius,.62*radius,n===2?24:255,n===2?17:236,n===2?25:180,a,mask);
    }
    return l;
  }
  function materials(w,h,time=0,phase='acting',reduced=false){
    if(typeof phase!=='string'||!Object.hasOwn(PHASES,phase)||typeof reduced!=='boolean'||
       !Number.isFinite(time)||time<0)throw new TypeError('invalid demo frame');
    const g=geometry(w,h),t=reduced?0:time%100000;
    const edges=[
      {x:0,y:0,angle:0,length:w,texture:edgeTexture(w,g.edge,t,.31)},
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
    const tx=m.badge.x+93;
    ctx.textBaseline='alphabetic';ctx.fillStyle='#fff1d9';
    ctx.font='700 20px "Noto Sans CJK SC","Microsoft YaHei",sans-serif';
    ctx.fillText(PHASES[phase],tx,m.badge.y+33);
    ctx.fillStyle='#f5ce92';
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
    const b=m.badge,tx=b.x+93;
    s+='<g transform="translate('+b.x+' '+b.y+')">'+img(m.plate,b.width,b.height)+'</g>';
    s+='<text x="'+tx+'" y="'+(b.y+33)+'" font-family="Noto Sans CJK SC,Microsoft YaHei,sans-serif" font-size="20" font-weight="700" fill="#fff1d9">'+PHASES[phase]+'</text>';
    s+='<text x="'+tx+'" y="'+(b.y+55)+'" font-family="Noto Sans CJK SC,Microsoft YaHei,sans-serif" font-size="12" font-weight="600" fill="#f5ce92">效果演示 · 未接管</text>';
    return s+'</svg>';
  }
  const api=Object.freeze({geometry,materials,renderFrame,paintFrame,PHASES});
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.XukongTakeoverHaloDemo=api;
})(globalThis);
