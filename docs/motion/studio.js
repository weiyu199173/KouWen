const {Rig,clips,render}=KWLight,$=id=>document.getElementById(id),rig=new Rig('arrive'),pet=$('pet'),ctx=pet.getContext('2d'),stage=$('stage');
const hints=['翻过正面与背面，回到起始视角','沿视线转过整圈','纵翻与滚转同时进行','光盘从暗处展开','持续流动，等待指令','盘面随指针偏转','短促收束后展开','降低光强，停止流动','盘面抬起，恢复流动','根据声音强弱打开盘面','按语句节奏向外传递光纹','减速、反向，再接收新指令','偏转并停留，等待补充','光带放平，停止流动','加速流动，大幅摆动盘面','持续滚转，保持定向流动','抬高视角，沿外缘扫描','悬停，不代表已经同意','确认结果后发出单次光纹','两次轻微抬升','立即停止流动，等待回执','保持静止，尚未核实','向一侧偏转，保留错误提示','随拖动方向倾斜','缓冲一次后回到待命','缩小轮廓，让出工作区','收窄光带，进入休眠'];
const keys=Object.keys(clips),buttons={},stories={
 '自由翻转':'flip barrel tumble idle think act stop',
 '对话与改口':'arrive idle near listen think rethink listen unsure speak idle',
 '委托与核验':'listen think approve act verify done idle',
 '中途停止':'think act stop hold idle',
 '异常与重试':'act fail unsure think verify done idle',
 '桌面陪伴':'idle near tap lift land yield notice mute hide rest wake idle',
 '全部动作':keys.join(' ')
};
let sequence=[],index=-1,paused=false,drag=null,last=0,dirty=true,frame,stamp=0;
let manual=false,velocity=[0,0],pitch=0,roll=0;
const system=matchMedia('(prefers-reduced-motion: reduce)');$('reduce').checked=system.matches;system.onchange=()=>{$('reduce').checked=system.matches;dirty=true};
const stars=$('stars'),sky=stars.getContext('2d');stars.width=1600;stars.height=960;
for(let i=0;i<2200;i++){sky.fillStyle='rgba(211,226,255,'+Math.random()*.43+')';sky.beginPath();sky.arc(Math.random()*1600,Math.random()*960,.15+Math.random()*.94,0,7);sky.fill()}
for(const group of new Set(keys.map(k=>clips[k][1]))){
 const h=document.createElement('h2'),grid=document.createElement('div');h.textContent=group;grid.className='grid';$('library').append(h,grid);
 for(const key of keys.filter(k=>clips[k][1]===group)){const b=document.createElement('button');b.textContent=clips[key][0];b.onclick=()=>choose(key);grid.append(b);buttons[key]=b}
}
for(const name of Object.keys(stories))$('story').add(new Option(name,name));
function select(key){
 rig.set(key);dirty=true;const n=keys.indexOf(key);
 $('label').textContent=clips[key][0];$('hint').textContent=hints[n];$('counter').textContent=String(n+1).padStart(2,'0')+'  /  '+keys.length;
 for(const k of keys)buttons[k].setAttribute('aria-pressed',k===key);
 $('steps').replaceChildren();
 sequence.forEach((k,i)=>{let b=document.createElement('button');b.textContent=clips[k][0];b.style='border:0;padding:0;border-radius:0';if(i===index)b.className='current';b.onclick=()=>{resetView();pause(false);index=i;select(k)};$('steps').append(b,i===sequence.length-1?'':'　›　')});
}
function pause(v){paused=v;$('pause').textContent=v?'继续':'暂停';last=0}
function resetView(){pitch=roll=0;velocity=[0,0];drag=null;manual=false;dirty=true}
function choose(key){resetView();index=-1;pause(false);select(key)}
function prepare(){sequence=stories[$('story').value].split(' ');choose('idle')}
function play(){resetView();pause(false);index=0;select(sequence[0])}
$('story').onchange=prepare;$('play').onclick=play;$('pause').onclick=()=>pause(!paused);$('stop').onclick=()=>choose('stop');
$('all').onclick=()=>{$('story').value='全部动作';prepare();play()};
$('night').onclick=$('day').onclick=e=>{const day=e.target.id==='day';stage.classList.toggle('light',day);$('night').setAttribute('aria-pressed',!day);$('day').setAttribute('aria-pressed',day)};
function center(){pet.style.left=pet.style.top='50%'}
$('home').onclick=()=>{center();choose('idle')};
let rotating=true;
$('rotate').onclick=()=>{rotating=!rotating;$('rotate').textContent=rotating?'拖动旋转':'拖动移位';$('rotate').setAttribute('aria-pressed',rotating);velocity=[0,0]};
for(const id of ['flow','range'])$(id).oninput=()=>{$(id+'Value').textContent=(Number($(id).value)/100).toFixed(1)+'×';dirty=true};
function free(){
 if(manual)return;
 const a=rig.p[0],r=rig.p[1];manual=true;index=-1;select('idle');
 pitch=a-.084;roll=r+.15;
 $('label').textContent='自由观察';$('hint').textContent='上下翻面，左右滚转，松手后惯性衰减';
}
window.onresize=center;
$('size').onchange=()=>{const n=parseInt($('size').value);pet.style.width=n?n+'px':'';center();dirty=true};
$('reduce').onchange=$('gain').oninput=()=>dirty=true;
pet.onpointerdown=e=>{const r=pet.getBoundingClientRect();pet.setPointerCapture(e.pointerId);velocity=[0,0];drag={at:e.timeStamp,px:e.clientX,py:e.clientY,x:e.clientX,y:e.clientY,left:r.x+r.width/2,top:r.y+r.height/2,moved:false}};
pet.onpointermove=e=>{
 const rect=stage.getBoundingClientRect();
 if(!drag){if(!paused&&!manual&&['idle','near'].includes(rig.key)&&index<0){let b=pet.getBoundingClientRect();rig.input.x=(e.clientX-b.left)/b.width*2-1;rig.input.y=(e.clientY-b.top)/b.height*2-1;if(rig.key==='idle')choose('near')}return}
 const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
 if(!drag.moved&&Math.hypot(dx,dy)>5){drag.moved=true;if(rotating)free();else{index=-1;manual=false;pitch=roll=0;pause(false);select('lift')}}
 if(!drag.moved)return;
 if(rotating){
  const mult=Math.PI*2/Math.max(190,Math.min(pet.clientWidth,390));
  const delta=[(e.clientY-drag.py)*mult,(e.clientX-drag.px)*mult],seconds=Math.max(.01,(e.timeStamp-drag.at)/1000);
  pitch+=delta[0];roll+=delta[1];
  velocity=delta.map((v,i)=>Math.min(10,Math.max(-10,.46*velocity[i]+.54*v/seconds)));
  Object.assign(drag,{px:e.clientX,py:e.clientY,at:e.timeStamp});dirty=true;return
 }
 const limit=(v,r,m)=>Math.max(r,Math.min(m-r,v));
 pet.style.left=limit(drag.left+dx-rect.x,pet.clientWidth*.49,rect.width)+'px';
 pet.style.top=limit(drag.top+dy-rect.y,pet.clientHeight*.49,rect.height)+'px';rig.input.dx=dx/138;rig.input.dy=dy/125
};
pet.onpointerleave=()=>{if(!drag&&rig.key==='near'&&index<0)choose('idle')};
pet.onpointerup=e=>{
 if(!drag)return;
 if(!drag.moved)choose(rotating?'flip':'tap');
 else if(!rotating)choose('land');
 else if(e.timeStamp-drag.at>85||paused||$('reduce').checked)velocity=[0,0];
 drag=null
};
pet.onpointercancel=()=>{drag=null;choose('idle')};
pet.onkeydown=e=>{if(e.key.startsWith('Arrow')){
 e.preventDefault();free();velocity=[0,0];const d=(e.shiftKey?45:5)*Math.PI/180;
 pitch+=(e.key==='ArrowDown'?d:e.key==='ArrowUp'?-d:0);
 roll+=(e.key==='ArrowRight'?d:e.key==='ArrowLeft'?-d:0);dirty=true;return
}if(e.key==='Enter'||e.key===' '){e.preventDefault();choose('tap')}};
function loop(now){
 requestAnimationFrame(loop);if((paused&&!dirty)||document.hidden)return;
 if(!dirty&&now-stamp<1000/26)return;
 const dt=paused?0:Math.min(.14,(now-(last||now))/1000)*Number($('rate').value);last=stamp=now;
 const C=clips[rig.key],length=C[7]||2.35;
 if(rig.age>=length){
  if(index>=0){if(index+1<sequence.length)select(sequence[++index]);else{index=-1;select('idle')}}
  else if(C[8])select(C[8]);
 }
 const still=$('reduce').checked;
 rig.input.gain=Number($('gain').value)/100;
 rig.input.range=Number($('range').value)/100;rig.input.flow=Number($('flow').value)/100;
 const p=rig.step(dt,still);
 if(manual){
  if(!drag&&!still){
   const damping=Math.exp(-dt*3.4);
   pitch+=velocity[0]*(1-damping)/3.4;roll+=velocity[1]*(1-damping)/3.4;
   velocity=velocity.map(v=>v*damping)
  }
  p.inc=.084+pitch;p.roll=-.15+roll;
 }
 $('angle').textContent=Math.round(p.inc*180/Math.PI)+'°  /  '+Math.round(p.roll*180/Math.PI)+'°';
 $('progress').style.width=(index>=0?(index+Math.min(1,rig.age/(clips[rig.key][7]||2.35)))/sequence.length:0)*100+'%';
 if(still&&!dirty)return;
 const w=still?540:pet.clientWidth<=112?180:300;
 if(!frame||frame.width!==w){pet.width=w;pet.height=w*.8;frame=ctx.createImageData(w,w*.8)}
 render(w,frame.height,p,frame.data);ctx.putImageData(frame,0,0);dirty=false
}
prepare();play();requestAnimationFrame(loop);
