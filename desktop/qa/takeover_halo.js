/* Explicit local takeover-effect demonstration. Pure, synthetic SVG:
 * no desktop pixels, network, media, model, input or application state.
 * A separate, reviewed real-session adapter is deliberately not implemented.
 */
(function(root){
  'use strict';
  const PHASES=Object.freeze({
    acting:'叩问接管',listening:'叩问聆听',paused:'叩问暂停',waiting:'叩问等待确认'
  });
  const palette=Object.freeze({ink:'#0d0b12',plum:'#211a2b',bronze:'#936733',
    gold:'#d9ad68',pearl:'#fff1d9',glint:'#ffda9d'});
  const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
  const f=n=>Number(n.toFixed(2));
  const wave=(u,t,seed)=>{
    // Broad travelling lenses with a slower breathing contour and a
    // shorter ripple pair. Neighbouring ribbons bend coherently.
    const drift=((.12+seed*.23+t*.046)%1+1)%1;
    const d=Math.min(Math.abs(u-drift),1-Math.abs(u-drift));
    return .45+.24*Math.sin(u*Math.PI*3.4+t*.72+seed)+
      .13*Math.sin(u*Math.PI*8.3-t*.42+seed*2.2)+.22*Math.exp(-((d/.10)**2));
  };
  function geometry(w,h){
    if(!Number.isFinite(w)||!Number.isFinite(h)||w<360||h<220||w>8192||h>8192)
      throw new RangeError('demonstration dimensions outside supported range');
    const edge=clamp(Math.round(Math.min(w,h)*.045),22,46);
    const width=Math.min(334,w-48),height=60;
    return {w,h,edge,badge:{x:(w-width)/2,y:8,width,height,cut:11}};
  }
  // Gradually curved local displacements, not deformed desktop pixels.
  function coords(len,depth,t,seed,bias,ripple){
    const n=clamp(Math.ceil(len/34),18,82);
    return Array.from({length:n+1},(_,i)=>{
      const u=i/n;
      const y=depth*clamp(bias+ripple*(wave(u,t,seed)-.5),.04,.97);
      return [f(u*len),f(y)];
    });
  }
  const pt=p=>p.join(' ');
  function line(points){
    let d='M '+pt(points[0]);
    for(let i=1;i<points.length-1;i++){
      const a=points[i],b=points[i+1];d+=' Q '+pt(a)+' '+pt([f((a[0]+b[0])/2),f((a[1]+b[1])/2)]);
    }
    return d+' L '+pt(points[points.length-1]);
  }
  function strip(len,depth,t,seed,transform){
    const p=(base,amp,shift=0)=>coords(len,depth,t+shift,seed,base,amp);
    const outer=p(.66,.70), dark=p(.40,.64,.28);
    let s='<g transform="'+transform+'">';
    // The paired dark/light ribbons create a liquid-lens illusion without
    // asking for a framebuffer, backdrop filter or desktop screenshot.
    s+='<path d="'+line(outer)+' L '+f(len)+' 0 L 0 0 Z" fill="url(#edgeShade)"/>';
    s+='<path d="'+line(dark)+' L '+f(len)+' 0 L 0 0 Z" fill="url(#edgeDark)"/>';
    for(const [base,amp,shift,color,opacity,width] of [
      [.12,.20,.00,palette.bronze,.43,1.15],
      [.29,.60,.16,palette.ink,.38,3.2],
      [.34,.60,.16,palette.glint,.72,1.5],
      [.46,.70,.27,palette.ink,.40,3.4],
      [.51,.70,.27,palette.gold,.62,1.65],
      [.68,.63,.44,palette.pearl,.33,.95],
      [.76,.58,.52,palette.bronze,.20,.85]
    ]){
      s+='<path d="'+line(p(base,amp,shift))+'" fill="none" stroke="'+color+
        '" stroke-opacity="'+opacity+'" stroke-width="'+width+'" stroke-linecap="round"/>';
    }
    // A few small particles travel along each edge. Black companions give
    // readable contrast on both light and dark underlying desktops.
    for(let i=0;i<3;i++){
      const u=((.13+seed*.137+i*.31+t*(.032+.005*i))%1+1)%1;
      const x=f(u*len),y=f(depth*(.28+.22*wave(u,t,seed+i*.8)));
      const r=f(i===1?1.6:1.15+.35*Math.sin(t*.9+i+seed));
      s+='<ellipse cx="'+x+'" cy="'+y+'" rx="'+f(r*1.9)+'" ry="'+r+'" fill="'+
        (i===1?palette.ink:palette.gold)+'" fill-opacity="'+(i===1?.39:.66)+'"/>';
    }
    return s+'</g>';
  }
  function chamfer(x,y,w,h,c){
    return [x+c,y,x+w-c,y,x+w,y+c,x+w,y+h-c,x+w-c,y+h,x+c,y+h,x,y+h-c,x,y+c].map(f)
      .reduce((a,n,i)=>a+(i%2?',':' ')+n,'').trim();
  }
  const bez=(a,b,c,d,u)=>((1-u)**3*a+3*(1-u)**2*u*b+3*(1-u)*u*u*c+u**3*d);
  function badge(b,t,phase){
    const {x,y,width:w,height:h,cut}=b, cx=x+34,cy=y+h/2;
    const poly=chamfer(x,y,w,h,cut), inner=chamfer(x+2,y+2,w-4,h-4,cut-2);
    let s='<g id="takeover-badge">';
    s+='<polygon points="'+poly+'" fill="url(#badgeBody)" stroke="url(#badgeGold)" stroke-width="1.4"/>';
    s+='<polygon points="'+inner+'" fill="none" stroke="#d9ad68" stroke-opacity=".16" stroke-width=".8"/>';
    s+='<g clip-path="url(#badgeClip)">';
    // Particle tracks touch the chamfered rim, then sink into the black core.
    // They are intentionally sparse and never pass across the readable title.
    for(let i=0;i<9;i++){
      const u=((t*.29+i/9)%1+1)%1, top=i%2===0;
      const edgeY=y+(top?2:h-2), start=x+w*(.24+.70*((i*5%9)/8));
      const part=Math.min(1,u/.68),sink=Math.max(0,(u-.68)/.32);
      const px=u<.68?bez(start,x+w*.35,cx+41,cx+25,part):bez(cx+25,cx+16,cx-6,cx,sink);
      const py=u<.68?edgeY+(top?1:-1)*Math.sin(part*Math.PI)*3:
        bez(edgeY,edgeY,cy+(top?-13:13),cy,sink);
      const size=.55+1.15*(1-u),opacity=.68*Math.sin(Math.PI*u)**.5;
      s+='<circle cx="'+f(px)+'" cy="'+f(py)+'" r="'+f(size)+'" fill="'+
        (i===2||i===6?palette.ink:palette.glint)+'" fill-opacity="'+f(Math.max(.03,opacity))+'"/>';
    }
    s+='<circle cx="'+f(cx)+'" cy="'+f(cy)+'" r="22" fill="url(#vortexGlow)"/>';
    s+='<ellipse cx="'+f(cx)+'" cy="'+f(cy)+'" rx="18.5" ry="7.3" transform="rotate(-19 '+f(cx)+' '+f(cy)+')" fill="none" stroke="'+palette.gold+'" stroke-opacity=".64" stroke-width="1.15"/>';
    s+='<circle cx="'+f(cx)+'" cy="'+f(cy)+'" r="10.5" fill="'+palette.ink+'" stroke="'+palette.bronze+'" stroke-opacity=".62" stroke-width=".9"/>';
    s+='<path d="M '+f(cx-16)+' '+f(cy+5)+' Q '+f(cx+2)+' '+f(cy+18)+' '+f(cx+16)+' '+f(cy-5)+'" fill="none" stroke="'+palette.glint+'" stroke-opacity=".85" stroke-width="1.35"/>';
    s+='</g>';
    const tx=f(x+66);
    s+='<text x="'+tx+'" y="'+f(y+27)+'" font-family="Noto Sans CJK SC,Microsoft YaHei,sans-serif" font-size="19" font-weight="700" letter-spacing="1.25" fill="'+palette.pearl+'">'+PHASES[phase]+'</text>';
    // Never display an unqualified claim that the application has control.
    s+='<text x="'+tx+'" y="'+f(y+45)+'" font-family="Noto Sans CJK SC,Microsoft YaHei,sans-serif" font-size="12" font-weight="600" letter-spacing=".6" fill="'+palette.glint+'">效果演示 · 未接管</text>';
    return s+'</g>';
  }
  function renderFrame(w,h,time=0,phase='acting',reduced=false){
    if(typeof phase!=='string'||!Object.hasOwn(PHASES,phase)||typeof reduced!=='boolean'||
       !Number.isFinite(time)||time<0)throw new TypeError('invalid demo frame');
    const g=geometry(w,h),d=g.edge,b=g.badge,t=reduced?0:time%100000;
    const cuts=chamfer(b.x,b.y,b.width,b.height,b.cut);
    let s='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+f(w)+' '+f(h)+'" width="'+f(w)+'" height="'+f(h)+'" role="img" aria-label="接管视觉效果演示，未授权、未接管">';
    s+='<defs>'+
      '<clipPath id="edgeClip"><path d="M0 0H'+w+'V'+d+'H0Z M0 '+(h-d)+'H'+w+'V'+h+'H0Z M0 0H'+d+'V'+h+'H0Z M'+(w-d)+' 0H'+w+'V'+h+'H'+(w-d)+'Z"/></clipPath>'+
      '<clipPath id="badgeClip"><polygon points="'+cuts+'"/></clipPath>'+
      '<linearGradient id="edgeShade" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="'+d+'"><stop stop-color="'+palette.plum+'" stop-opacity=".48"/><stop offset=".47" stop-color="'+palette.ink+'" stop-opacity=".19"/><stop offset="1" stop-color="'+palette.ink+'" stop-opacity="0"/></linearGradient>'+
      '<linearGradient id="edgeDark" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="'+d+'"><stop stop-color="'+palette.ink+'" stop-opacity=".35"/><stop offset="1" stop-color="'+palette.bronze+'" stop-opacity=".04"/></linearGradient>'+
      '<linearGradient id="badgeBody" x2="100%" y2="100%"><stop stop-color="'+palette.ink+'" stop-opacity=".96"/><stop offset=".48" stop-color="'+palette.plum+'" stop-opacity=".91"/><stop offset="1" stop-color="'+palette.ink+'" stop-opacity=".9"/></linearGradient>'+
      '<linearGradient id="badgeGold" x2="100%" y2="8%"><stop stop-color="'+palette.bronze+'"/><stop offset=".25" stop-color="'+palette.glint+'"/><stop offset=".62" stop-color="'+palette.gold+'"/><stop offset="1" stop-color="'+palette.bronze+'"/></linearGradient>'+
      '<radialGradient id="vortexGlow"><stop stop-color="'+palette.ink+'" stop-opacity=".85"/><stop offset=".55" stop-color="'+palette.bronze+'" stop-opacity=".24"/><stop offset="1" stop-color="'+palette.gold+'" stop-opacity="0"/></radialGradient>'+
      '</defs>';
    // Pixel coverage is bounded to four narrow strips and one small badge,
    // with no painted background at all in the rest of the viewport.
    s+='<g clip-path="url(#edgeClip)" pointer-events="none">';
    s+=strip(w,d,t,.31,'translate(0 0)');
    s+=strip(h,d,t,1.17,'translate('+w+' 0) rotate(90)');
    s+=strip(w,d,t,2.13,'translate('+w+' '+h+') rotate(180)');
    s+=strip(h,d,t,3.05,'translate(0 '+h+') rotate(270)');
    s+='</g>'+badge(b,t,phase)+'</svg>';
    return s;
  }
  const api=Object.freeze({geometry,renderFrame,PHASES});
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.XukongTakeoverHaloDemo=api;
})(globalThis);
