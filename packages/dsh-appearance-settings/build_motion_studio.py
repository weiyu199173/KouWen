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
start='    // BEGIN GENERATED MOTION STUDIO\n'; end='    // END GENERATED MOTION STUDIO\n'
block=start+'''    function mountMotionStudio(host){
      const root=host.shadowRoot||host.attachShadow({mode:'open'}),optics={};
'''+model+'\n      const KWLight=optics.KWLight;\n      root.innerHTML='+json.dumps('<style>'+style+'</style>'+markup,ensure_ascii=False)+';\n'+studio+'''
      return ()=>{cancelAnimationFrame(raf);observer.disconnect();system.removeEventListener('change',onReduced);root.replaceChildren()}
    }
    function MotionStudio(){
      const host=React.useRef(null)
      React.useEffect(()=>mountMotionStudio(host.current),[])
      return h('section',null,h('h3',{style:subtitleStyle},'视界 · 动作室'),h('p',{style:descriptionStyle},'完整原版动作预览，演示参数不会启动真实桌面操作。'),h('div',{ref:host}))
    }
'''+end
s=client.read_text()
if start in s:
    s=s[:s.index(start)]+block+s[s.index(end)+len(end):]
else:
    s=replace_once(s,'    function Page(props){',block+'    function Page(props){')
    anchor=re.search(r'h\("p",\{style:descriptionStyle\},"此页只保存外观偏好。[^"\n]+"\)',s)
    assert anchor, 'appearance paragraph not found'
    # Some historical releases already have following groups, others end here.
    end=anchor.end()
    if s[end:end+1]==',':
        s=s[:end+1]+'\n        h(MotionStudio),'+s[end+1:]
    else:
        s=s[:end]+',\n        h(MotionStudio)'+s[end:]
client.write_text(s)
