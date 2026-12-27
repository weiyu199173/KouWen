from pathlib import Path
import re,json
here=Path(__file__).resolve().parent
motion=here.parents[1]/'docs'/'motion'
client=here/'client.js'
html=(motion/'index.html').read_text()
model=(motion/'model.js').read_text()
studio=(motion/'studio.js').read_text()
def replace_once(s,old,new):
    assert s.count(old)==1, old
    return s.replace(old,new)
style=re.search(r'<style>(.*?)</style>',html,re.S).group(1)
markup=re.search(r'(<main>.*?</main>)',html,re.S).group(1)
assert '<script' not in markup and len(re.findall(r'id="[^\"]+"',markup))>20
style=replace_once(style,'body{margin:0;background:#f6f6f5;color:#161719;font:14px/1.6 Arial,"Noto Sans CJK SC",sans-serif}',':host{display:block;min-width:0;color:var(--dsw-alias-label-primary,#161719);font:inherit;font-size:14px;line-height:1.6;container-type:inline-size}')
style+='''\nmain{width:100%;margin:0;padding:12px 0;grid-template-columns:1fr;gap:14px}#stage{height:clamp(220px,50vh,420px)}#pet{width:min(81%,360px)}button,select,.grid button,#story{background:var(--dsw-alias-settings-card-fill,transparent);border-color:var(--dsw-alias-border-l2,#dadbdd);color:inherit}button[aria-pressed=true],.solid,.grid button[aria-pressed=true]{background:var(--dsw-alias-label-primary,#141517);color:var(--dsw-alias-settings-card-fill,#fff);border-color:var(--dsw-alias-label-primary,#141517)}small,.muted,h2,.info,#steps{color:var(--dsw-alias-label-secondary,#66696f)}.current{color:var(--dsw-alias-label-primary,#000);border-color:currentColor}.grid{grid-template-columns:repeat(auto-fit,minmax(82px,1fr))}.tools,.spin{border-color:var(--dsw-alias-border-l2,#dadbdd)}.transport select{min-width:110px}.transport button{flex-shrink:0}#stage.light{color:#161719} @container(min-width:920px){main{grid-template-columns:minmax(0,1fr) 300px;gap:22px}}\n'''
model=replace_once(model,"})(typeof module==='object'?module.exports:window);","})(optics);")
studio=replace_once(studio,'$=id=>document.getElementById(id)','$=id=>root.getElementById(id)')
studio=replace_once(studio,"const system=matchMedia('(prefers-reduced-motion: reduce)');$('reduce').checked=system.matches;system.onchange=()=>{$('reduce').checked=system.matches;dirty=true};","const system=matchMedia('(prefers-reduced-motion: reduce)');const onReduced=()=>{$('reduce').checked=system.matches;$('reduce').disabled=system.matches;dirty=true};onReduced();system.addEventListener('change',onReduced);")
studio=replace_once(studio,'window.onresize=center;','const observer=new ResizeObserver(center);observer.observe(stage);')
studio=replace_once(studio,'function loop(now){','let raf=0;function loop(now){')
assert studio.count('requestAnimationFrame(loop)')==2
studio=studio.replace('requestAnimationFrame(loop)','raf=requestAnimationFrame(loop)')
studio=replace_once(studio,'if((paused&&!dirty)||document.hidden)return;','if((paused&&!dirty)||document.hidden||!host.isConnected||!host.getClientRects().length){last=0;return;}')
studio=replace_once(studio,"const still=$('reduce').checked;","const still=system.matches||$('reduce').checked;")
# Appearance controls in the embedded studio save the same official visual config.
markup=replace_once(markup,'min="45" max="140"','min="35" max="145"')
markup=replace_once(markup,'</section>','<div class="tools"><label>主体大小 <input id="actualSize" type="range" min="65" max="135" step="5" value="100"><output id="actualSizeValue">100%</output></label><button id="applyActual">应用到桌面主体</button><span id="applyResult" role="status"></span></div></section>')
start='    // BEGIN GENERATED MOTION STUDIO\n'; end='    // END GENERATED MOTION STUDIO\n'
block=start+'''    function mountMotionStudio(host,settings){
      const root=host.shadowRoot||host.attachShadow({mode:'open'}),optics={};
'''+model+'\n      const KWLight=optics.KWLight;\n      root.innerHTML='+json.dumps('<style>'+style+'</style>'+markup,ensure_ascii=False)+';\n'+studio+'''
      const initial=settings.current.value;
      $('flow').value=initial.flow;$('range').value=initial.range;$('rate').value=initial.rate===50?'.5':initial.rate===150?'1.5':'1';
      $('gain').value=initial.intensity;$('reduce').checked=system.matches||initial.reduce;
      $('actualSize').value=initial.size;
      for(const id of ['flow','range'])$(id).oninput();
      function sizePreview(){const n=Number($('actualSize').value);$('actualSizeValue').textContent=n+'%';pet.style.width='min('+Math.round(81*n/100)+'%, '+Math.round(360*n/100)+'px)';dirty=true}
      $('actualSize').oninput=sizePreview;sizePreview();dirty=true;
      $('applyActual').onclick=async e=>{if(!e.isTrusted||!settings.current.enabled)return;const button=$('applyActual');button.disabled=true;$('applyResult').textContent='正在保存';
        const value={size:Number($('actualSize').value),flow:Number($('flow').value),range:Number($('range').value),rate:Math.round(Number($('rate').value)*100),intensity:Number($('gain').value),reduce:system.matches?settings.current.value.reduce:$('reduce').checked};
        const ok=await settings.current.apply(value);$('applyResult').textContent=ok?'已保存到桌面主体':'保存未确认';button.disabled=false};
      return ()=>{cancelAnimationFrame(raf);observer.disconnect();system.removeEventListener('change',onReduced);root.replaceChildren()}
    }
    function MotionStudio(props){
      const host=React.useRef(null),settings=React.useRef(props);settings.current=props;
      React.useEffect(()=>mountMotionStudio(host.current,settings),[])
      return h('section',null,h('h3',{style:subtitleStyle},'视界 · 动作室'),h('p',{style:descriptionStyle},'预览并调整主体大小、光强、盘内流速、动作幅度和速度。点击应用同步至桌面；动作预览不会发出真实任务。'),h('div',{ref:host}))
    }
'''+end
s=client.read_text()
if start in s:
    s=s[:s.index(start)]+block+s[s.index(end)+len(end):]
else:
    s=replace_once(s,'    function Page(props){',block+'    function Page(props){')
    s=replace_once(s,'h("p",{style:descriptionStyle},"此页只保存外观偏好。若浮球尚未同步，它会保留原外观；保存不代表已确认窗口变化。")','h("p",{style:descriptionStyle},"此页只保存外观偏好。若浮球尚未同步，它会保留原外观；保存不代表已确认窗口变化。"),\n        h(MotionStudio)')
client.write_text(s)

