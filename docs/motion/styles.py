from pathlib import Path as P
import shutil,re,base64,subprocess,gi
gi.require_version('GdkPixbuf','2.0')
from gi.repository import GdkPixbuf as G,GLib
p=P('KouWen/desktop/pet/web/window-glass.css')
s=p.read_text().split('/* Horizon light */')[0]
t=s[s.index('/* Echo.'):].replace('/* Echo.', '/* Day.').replace('body[data-skin=echo]','body[data-skin=echo][data-renderer=horizon]')
for a,b in {'#fafafa':'#19191c','#111112f5':'#fffffff7','#111112':'#fff','#1b1b1d':'#f6f6f7','#444447':'#d6d7db','#454548':'#d6d7db','#bcbcc1':'#64656a','#f4f4f5':'#19191c','#070708':'#ffffff','#aaaab0':'#606168','#ffcd82':'#854509','16 16 17':'250 250 251','10 10 11':'254 254 255','color-scheme:dark':'color-scheme:light','#03080c26':'#03080c14','calc(.80 + .2':'calc(.86 + .14'}.items():t=t.replace(a,b)
t=t.replace('background:#854509!important;color:#fff','background:#ffda9d!important;color:#151515')
t+='''\n@media (forced-colors:none){
body[data-renderer=horizon] #panel :is(#phase-name,.eyebrow){color:#214cd2!important}
body[data-renderer=horizon] #panel .appearance-rail button:hover .pearl-cabochon{background:white!important}
body[data-renderer=horizon] #panel .appearance-slider{accent-color:#164bdd}
body[data-renderer=horizon] #panel #approve:hover{color:#111!important}
body[data-renderer=horizon] #panel :is(#detail,#message){font-size:14px}
}
'''
p.write_text(s+'/* Horizon light */\n@media (prefers-color-scheme:light){\n'+t+'}\n')
p=P('KouWen/site/index.html');s=p.read_text()
if 'Horizon stage' not in s:s=s.replace('</style>','''/* Horizon stage */
@media (forced-colors:none){
.hero{background:#050609;isolation:isolate;overflow:hidden;position:relative}
.hero::before{content:"";position:absolute;inset:0;z-index:-1;background:url(assets/lensing.webp) 50% 50%/contain no-repeat;width:79%;left:34%;mask-image:linear-gradient(90deg,transparent,#000 13% 93%,transparent),linear-gradient(transparent,#000 22% 78%,transparent);mask-composite:intersect}
#experience{background:#f6f6f5;width:100%;padding-inline:6.5%;color:#131415}
#experience .section-copy :is(h2,p,li,.eyebrow){color:#161719}
#experience .quiet-list span{color:#164bdd;background:#fff;border-color:#d4d5da}
#experience .demo-shell{filter:none}
#experience .demo-shell :is(.demo-window,.computer-preview,.computer-content,.computer-bar,.mock-composer,.target-card,.window-bar,.assistant-bubble,.mock-order,.user-bubble,.mock-draft,.mock-authorize,.demo-controls button){background:white;color:#19191b;border-color:#dededf;box-shadow:none}
#experience .demo-shell :is(span,small,strong,p,div,button){color:#27282a}
#experience .demo-shell :is(.order-flag,.order-radio,.demo-orb-state,.mock-send,.target-state){background:#f2f3f7;color:#292a2d;border-color:#ddd}
#experience .demo-shell .demo-controls button[aria-pressed=true],#experience .demo-shell .demo-controls button[aria-pressed=true] span{background:#161719;color:white}
#experience .demo-shell .assistant-bubble #demo-response{color:#111}
#experience .demo-shell[data-step=point] #demo-order-a,#experience .demo-shell:is([data-step=change],[data-step=confirm]) #demo-order-b{background:#f4f7ff;border-color:#4163d8}
#experience .demo-shell[data-step=confirm] .mock-authorize{background:#ffe2bd;border-color:#f2c697}
#experience .demo-window{border-radius:17px}
#experience .demo-note{color:#57585c}
#experience .demo-shell .cursor-badge{color:#fff}
#experience .demo-shell .voice-wave i,#experience .demo-shell .voice-status-dot{background:#164bdd}
}
@media(max-width:800px){.hero::before{width:100%;height:clamp(296px,75vw,530px);top:58px;left:0;background-size:115% auto}}
</style>''')
p.write_text(s)
shutil.copy('Horizon/deep.webp','KouWen/site/assets/lensing.webp')
shutil.copy('Horizon/pose4.webp','KouWen/site/assets/core.webp')
for key,pose in [('listen','listening'),('unsure','confused'),('act','focused'),('idle','idle')]:
 b=subprocess.check_output(['node','-e',f"let {{render,Rig}}=require('./Motion/model.js').KWLight;process.stdout.write(Buffer.from(render(380,300,new Rig('{key}').step(.02,true))))"])
 img=G.Pixbuf.new_from_bytes(GLib.Bytes.new(b),G.Colorspace.RGB,True,8,380,300,1520)
 dest=P('KouWen/site/assets/black-hole-'+pose+'.png') if key!='idle' else P('KouWen/docs/media/black-hole.png')
 img.savev(str(dest),'png',[],[])
 uri='data:image/png;base64,'+base64.b64encode(dest.read_bytes()).decode()
 for svg in [P('KouWen/docs/echo/'+pose+'.svg')]+([P('KouWen/docs/media/event-horizon.svg'),P('KouWen/site/assets/idle.svg')] if key=='idle' else []):
  svg.write_text(re.sub('data:image/png;base64,[^"]+',uri,svg.read_text()))
