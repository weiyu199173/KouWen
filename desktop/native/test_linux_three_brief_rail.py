"""Execute the actual injected native anchor script, owned DOM geometry only."""
import json,subprocess,unittest
from .linux_overlay import SCRIPT,validated_linux_layout

class HorizonBriefRail(unittest.TestCase):
    def test_real_pin_rail_avoids_ball_top_and_bottom_in_large_carrier(self):
        self.assert_rail("inferno")

    def test_final_horizon_pin_rail_avoids_enlarged_ball(self):
        self.assert_rail("horizon")

    def test_unified_horizon_without_legacy_plain_text_uses_same_pin_rail(self):
        self.assert_rail("unified")

    def assert_rail(self, renderer):
        pre=r'''
const posted=[],shift=[0,0], props={right:'14px',bottom:'10px'};
const dock={style:{setProperty(k,v){props[k]=v}}};
const track={id:'task-briefs',dataset:{},style:{items:{},getPropertyValue(k){return this.items[k]||''},setProperty(k,v){this.items[k]=v}}};
const orb={id:'summon',hidden:false,closest:()=>null,dataset:{},style:{setProperty(k,v){if(k==='transform'){const n=v.match(/-?[0-9.]+/g).map(Number);shift[0]=n[0];shift[1]=n[1]}}},addEventListener(){},getBoundingClientRect(){
  const r=props.right==='auto'?null:parseFloat(props.right),b=props.bottom==='auto'?null:parseFloat(props.bottom);
  const l=r===null?parseFloat(props.left):388-r-178,t=b===null?parseFloat(props.top):540-b-142;
  return {left:l+shift[0],top:t+shift[1],right:l+178+shift[0],bottom:t+142+shift[1]};
}};
const body={dataset:{plainRealText:'true'},style:{setProperty(){}}};
const cards=[0,1].map(i=>({id:'',hidden:false,closest:()=>null,getBoundingClientRect(){
  const z=track.style.items,l=parseFloat(z['--kw-brief-left']),top=parseFloat(z['--kw-brief-top']),
    height=parseFloat(z['--kw-brief-height']),w=parseFloat(z['--kw-brief-width']);
  if(!Number.isFinite(top))return {left:0,top:0,right:0,bottom:0};
  const t=body.dataset.kwY==='top'?top+i*48:top+height-40-i*48;
  return {left:l,top:t,right:l+w,bottom:t+40};
}}));
globalThis.window=globalThis;globalThis.innerWidth=388;globalThis.innerHeight=540;
globalThis.visualViewport={scale:1,addEventListener(){}};
globalThis.document={documentElement:{dataset:{orbPreview:'three'}},body,getElementById: id=>id==='summon'?orb:id==='dock'?dock:id==='task-briefs'?track:null,querySelectorAll:()=>cards};
globalThis.addEventListener=()=>{};globalThis.dispatchEvent=()=>{};globalThis.requestAnimationFrame=()=>1;globalThis.ResizeObserver=class{observe(){}};globalThis.MutationObserver=class{observe(){}};
globalThis.webkit={messageHandlers:{xukongOverlayLayout:{postMessage(s){posted.push(JSON.parse(s))}},xukongPetMove:{postMessage(){throw Error('Unexpected drag')}}}};
'''
        post=r'''
const results=[];
function sample(n,x,y,mx,my,rail,cx,cy){
  window.__kwNativeAnchor(n,x,y,mx,my,rail,cx,cy);
  const b=orb.getBoundingClientRect(),r=track.style.items;
  if(track.dataset.kwPinnedRail!=='true')throw Error('No actual pinned brief rail');
  const top=parseFloat(r['--kw-brief-top']),h=parseFloat(r['--kw-brief-height']);
  if(!(Number.isFinite(top)&&Number.isFinite(h)&&h>=0))throw Error('No measured rail bounds');
  if(y==='bottom'&&top+h>b.top-7.9||y==='top'&&top<b.bottom+7.9)throw Error('Brief crosses ball');
  if(top<8||top+h>532.01)throw Error('Outside carrier');
  results.push({orb:[b.left,b.top,b.right,b.bottom],top,h,height:track.dataset.kwPinnedHeight,layout:posted.at(-1)})
}
sample(1,'right','bottom',8,56,340,291,300);
sample(2,'left','top',8,100,200,160,235);
sample(3,'left','bottom',8,8,340,100,435);
console.log(JSON.stringify(results));
'''
        if renderer in ("horizon","unified","inferno"):
            pre=pre.replace("plainRealText:'true'","plainRealText:'true',renderer:'horizon'").replace("orbPreview:'three'","")
            if renderer=="inferno":pre=pre.replace("renderer:'horizon'","renderer:'horizon',kwOrbPalette:'inferno'")
            if renderer=="unified":pre=pre.replace("plainRealText:'true'","plainRealText:'false'")
        result=subprocess.run(['node','-e',pre+SCRIPT+post],capture_output=True,text=True,timeout=5)
        self.assertEqual(result.returncode,0,result.stderr)
        rows=json.loads(result.stdout)
        self.assertEqual(len(rows),3)
        for i,row in enumerate(rows,1):
            self.assertEqual(int(row["height"]),int(row["h"]))
            self.assertIsNotNone(validated_linux_layout(json.dumps(row["layout"]),i))
            areas=row["layout"]["areas"]
            self.assertEqual(len(areas),3)
            orb=areas[0]
            for card in areas[1:]:
                self.assertTrue(card[3]<=orb[1]-7.9 or card[1]>=orb[3]+7.9)
