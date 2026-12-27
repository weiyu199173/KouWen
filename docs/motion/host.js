// Read-only projection. Never infer permissions, microphone input or a receipt.
(()=>{
 const body=document.body,orb=document.getElementById('summon'),canvas=document.getElementById('reference-canvas');
 if(!orb||!canvas||body.dataset.renderer!=='horizon')return;
 const {Rig,clips,render}=window.KWLight,rig=new Rig('arrive'),ctx=canvas.getContext('2d');
 const reduced=matchMedia('(prefers-reduced-motion: reduce)'),contrast=matchMedia('(forced-colors: active)');
 const graph=document.getElementById('appearance-motion-curve')?.querySelector('polyline'),history=[];
 const detail=document.getElementById('detail'),reminder=document.getElementById('reminder');
 const map={listening:'listen',thinking:'think',acting:'act',awaiting_approval:'approve',stopping:'stop',paused:'hold',error:'fail'};
 let timer=0,raf=0,prev=0,frame,hover=false,extra='arrive',last='';
 function state(){
  const b=body.dataset,phase=b.phase||'idle';
  if(Object.hasOwn(map,phase))return map[phase];
  if(phase!=='idle'&&phase!=='done')return 'hold';
  if(b.voiceAttention==='listening')return 'listen';
  if(b.speechPose==='live')return 'speak';
  if(phase==='done'&&detail?.dataset.verifiedResult==='true')return 'done';
  if(orb.dataset.drag==='dragging')return 'lift';
  if(reminder&&!reminder.hidden)return 'notice';
  return 'idle';
 }
 function clear(){clearTimeout(timer);cancelAnimationFrame(raf);timer=raf=0}
 function request(){clear();if(!document.hidden)raf=requestAnimationFrame(draw)}
 function draw(now){
  if(document.hidden)return;
  if(contrast.matches||body.dataset.positioned==='true'){canvas.hidden=true;delete orb.dataset.referencePose;prev=0;return}
  const src=state(),still=reduced.matches||body.dataset.appearanceReduce==='true';
  if(src!==last){
   if(last==='lift'&&src==='idle')extra='land';else if(last||src!=='idle')extra='';
   rig.set(src==='idle'&&extra?extra:src);last=src;
  }
  const c=clips[rig.key];
  if(c[8]&&(still&&src==='idle'||!still&&rig.age>=c[7])){rig.set(c[8]);extra=''}
  if(src==='idle'&&!extra){
   const key=hover&&body.dataset.appearanceFollow!=='false'&&!still?'near':'idle';
   if(key!==rig.key)rig.set(key)
  }
  const dt=prev?Math.min(.2,(now-prev)/1000):.04;prev=now;
  rig.input.gain=Math.max(.35,Math.min(1.45,Number(body.dataset.appearanceIntensity||100)/100));
  const pose=rig.step(dt,still);
  const w=orb.clientWidth>140?240:orb.clientWidth>72?160:110;
  if(!frame||frame.width!==w){canvas.width=w;canvas.height=w*.8;frame=ctx.createImageData(w,w*.8)}
  render(w,frame.height,pose,frame.data);ctx.putImageData(frame,0,0);
  if(graph&&graph.getClientRects().length){
   history.push((39-Math.min(1,Math.abs(Math.sin(pose.inc)))*34).toFixed(1));
   if(history.length>31)history.shift();
   graph.setAttribute('points',history.map((y,i)=>(190-(history.length-i-1)*6)+','+y).join(' '));
  }
  if(canvas.hidden)canvas.hidden=false;
  if(orb.dataset.referencePose!==rig.key)orb.dataset.referencePose=rig.key;
  if(orb.dataset.visualPose!==rig.key)orb.dataset.visualPose=rig.key;
  if(still||(['hold','stop'].includes(src)&&rig.age>.8))return;
  const fps=rig.key==='idle'&&rig.age>1.5?14:rig.key==='approve'?10:24;
  timer=setTimeout(request,Math.max(0,1000/fps-(performance.now()-now)-8));
 }
 orb.addEventListener('pointerenter',()=>{hover=true;request()});
 orb.addEventListener('pointerleave',()=>{hover=false;request()});
 orb.addEventListener('pointermove',event=>{
  const r=orb.getBoundingClientRect();rig.input.x=2*(event.clientX-r.left)/Math.max(1,r.width)-1;
  rig.input.y=2*(event.clientY-r.top)/Math.max(1,r.height)-1;rig.input.dx=event.movementX*.041||0;rig.input.dy=event.movementY*.041||0
 });
 orb.addEventListener('click',()=>{if(state()==='idle'&&rig.key!=='land'){extra='flip';rig.set(extra);request()}});
 for(const [node,attrs] of [[body,['data-phase','data-positioned','data-voice-attention','data-speech-pose','data-appearance-reduce','data-appearance-intensity','data-appearance-follow']],[orb,['data-drag']],[detail,['data-verified-result']],[reminder,['hidden']]]){
  if(node)new MutationObserver(request).observe(node,{attributes:true,attributeFilter:attrs})
 }
 for(const m of [contrast,reduced])m.addEventListener('change',request);
 document.addEventListener('visibilitychange',request);
 window.addEventListener('pagehide',clear);window.addEventListener('pageshow',request);request();
})();
