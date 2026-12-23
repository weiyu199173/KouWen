"""Private view of the existing V5 material. No URL, command or device bridge.

The native owner may load this only into its own ephemeral about:blank
WebView, with navigation/new windows/media/downloads denied. All pixels are
generated locally. Blank until the native gate gives an actual presentation.
The only page message is an exact paint acknowledgement/failure; input intent
comes from owned native Gtk primary events, not JavaScript or HTTP.
"""
import json
from pathlib import Path

from .takeover_controls import PHASES,MICROPHONES


_SCRIPT = r"""
(() => {
  'use strict';
  const canvas=document.getElementById('halo');
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  const ready=webkit.messageHandlers.takeoverPaint;
  let state=null,scheduled=0,last='',changed=true;
  function clear(){
    if(scheduled)cancelAnimationFrame(scheduled);
    scheduled=0;last='';changed=true;
    const ctx=canvas.getContext('2d');if(ctx)ctx.clearRect(0,0,canvas.width,canvas.height);
  }
  function schedule(){
    if(state&&!scheduled&&!document.hidden)scheduled=requestAnimationFrame(paint);
  }
  function paint(now){
    scheduled=0;
    if(!state||document.hidden){clear();return}
    const width=innerWidth,height=innerHeight,scale=devicePixelRatio;
    const key=state.revision+':'+width+':'+height+':'+scale+':'+motion.matches;
    try{
      if(!motion.matches||changed||key!==last){
        XukongTakeoverHaloMaterial.paintAuthorizedFrame(
          canvas,width,height,now/1000,state,motion.matches,scale);
        changed=false;
      }
      if(key!==last){
        last=key;
        ready.postMessage(JSON.stringify({revision:state.revision,width,height,scale}));
      }
    }catch(_){
      state=null;clear();ready.postMessage('render-failed');return;
    }
    if(!motion.matches)schedule();
  }
  Object.defineProperty(window,'setNativeTakeoverPresentation',{
    value(p){
      if(p===null){state=null;clear();return}
      // Painter validates exact finite labels; no page-provided IDs/actions.
      state=p;changed=true;schedule();
    },writable:false,configurable:false
  });
  addEventListener('resize',()=>{changed=true;schedule()});
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden){clear();if(state)ready.postMessage('render-hidden')}else{changed=true;schedule()}
  });
  motion.addEventListener?.('change',()=>{changed=true;schedule()});
})();
"""


def html():
    material=Path(__file__).with_name("takeover_halo_material.js").read_text(encoding="utf-8")
    if "</script" in material.lower():raise ValueError("invalid local takeover material")
    return ("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; "
            "script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; "
            "base-uri 'none'; form-action 'none'\">"
            "<title>叩问 · 原生操控状态</title>"
            "<style>html,body,#halo{margin:0;width:100%;height:100%;background:transparent;"
            "overflow:hidden;pointer-events:none}canvas{display:block;width:100%;height:100%}</style>"
            "<body><canvas id='halo' role='img' aria-label='叩问操控状态'></canvas><script>"+material+
            "\n"+_SCRIPT+"</script></body></html>")


def stage_script(presentation):
    """Only finite, closed projection labels; no task/session ID or web command."""
    if presentation is not None:
        if (type(presentation) is not dict or set(presentation)!={"revision","phase","mic","left_enabled"}
                or type(presentation["revision"]) is not int or not 0<presentation["revision"]<2**53
                or type(presentation["phase"]) is not str or presentation["phase"] not in PHASES
                or type(presentation["mic"]) is not str or presentation["mic"] not in MICROPHONES
                or type(presentation["left_enabled"]) is not bool
                or presentation["left_enabled"]!=(presentation["mic"] in ("recording","muted"))):
            raise ValueError("invalid native presentation")
    return "window.setNativeTakeoverPresentation("+json.dumps(presentation,ensure_ascii=True)+")"


def render_ack(message):
    # Native caller separately requires same own view/about:blank/loaded,
    # current workarea/scale/unlocked/no focus, and actual Host snapshot.
    if type(message) is not str or len(message)>160:return None
    if message in ("render-failed","render-hidden"):return message
    try:
        data=json.loads(message)
        if (type(data) is not dict or set(data)!={"revision","width","height","scale"}
                or any(type(data[k]) is not int for k in data)
                or not 0<data["revision"]<2**53
                or not 640<=data["width"]<=8192 or not 360<=data["height"]<=8192
                or not 1<=data["scale"]<=4):return None
        return data["revision"],data["width"],data["height"],data["scale"]
    except (TypeError,ValueError):return None
