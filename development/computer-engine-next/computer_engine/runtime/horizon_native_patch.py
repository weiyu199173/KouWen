"""Exact public Horizon r2 renderer integration, without rebuilding optics.

Consumes a verified local visual packet through data-orb-native-motion and
data-orb-native-active. The original DSH visual contract and all of its
dataset attributes are retained. This is a source-only, deterministic patch
to the public r2 snapshot; no Host/bridge/runtime permissions are touched.
"""
import hashlib

BASE_BLOB = '40cda175c618eb4833e2d8d9beaf0b1317851b12'

_PICK = '''// Compose the already projected native clip with the existing DSH lane.
// No task state is created here. Invalid/absent native data leaves DSH alone.
function selectNativeMotion(clip,active,dsh){
 if(!Object.hasOwn(clips,clip))return null;
 const busy=['listening','waiting','thinking','acting','stopping','approving','verifying','clarifying'].includes(dsh);
 // A real current native operation is never subordinated to a stale DSH
 // snapshot (especially 'uncertain'); DSH's own controls remain unchanged.
 if(active)return clip;
 if(busy||dsh==='complete'||dsh==='failed')return null;
 return clip;
}
// Only the existing trusted owner calls this display-only packet adapter.
function applyNativeMotion(body,packet){
 if(!body?.dataset||!packet||typeof packet.active!=='boolean')return false;
 if(packet.clip===null){delete body.dataset.orbNativeMotion;delete body.dataset.orbNativeActive;return true;}
 if(typeof packet.clip!=='string'||!Object.hasOwn(clips,packet.clip))return false;
 body.dataset.orbNativeMotion=packet.clip;
 body.dataset.orbNativeActive=String(packet.active);
 return true;
}
root.KWLight={Rig,clips,render,selectNativeMotion,applyNativeMotion};'''

def _replace(src, old, new):
    if src.count(old) != 1: raise ValueError('r2 source seam changed')
    return src.replace(old,new,1)

def rewrite(source):
    """Return patched source only for the exact original public blob."""
    raw=source.encode('utf-8')
    if hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()!=BASE_BLOB:
        raise ValueError('not the reviewed public Horizon r2 source')
    source=_replace(source,'root.KWLight={Rig,clips,render};',_PICK)
    source=_replace(source,"const {Rig,clips,render}=window.KWLight,rig=new Rig('arrive');",
       "const {Rig,clips,render,selectNativeMotion}=window.KWLight,rig=new Rig('arrive');")
    source=_replace(source,"if(pulse)return 'done';",
       "const native=selectNativeMotion(d.orbNativeMotion,d.orbNativeActive==='true',m);\n   if(native)return native;\n   if(pulse)return 'done';")
    source=_replace(source,"const src=visualState(),still=reduce.matches||body.dataset.appearanceReduce==='true';",
       "const src=visualState(),still=reduce.matches||body.dataset.appearanceReduce==='true';\n   const native=selectNativeMotion(body.dataset.orbNativeMotion,body.dataset.orbNativeActive==='true',body.dataset.orbMotion||'uncertain');")
    source=_replace(source,"if(voiceSeen&&voice.revision!==voiceSeen.revision&&src==='idle'&&!still){",
       "if(!native&&voiceSeen&&voice.revision!==voiceSeen.revision&&src==='idle'&&!still){")
    source=_replace(source,"if(voiceSeen&&voice.onsets>voiceSeen.onsets&&['act','think'].includes(src)&&!still){",
       "if(!native&&voiceSeen&&voice.onsets>voiceSeen.onsets&&['act','think'].includes(src)&&!still){")
    source=_replace(source,"'data-orb-motion','data-orb-motion-transition','data-orb-motion-completion',",
       "'data-orb-motion','data-orb-motion-transition','data-orb-motion-completion','data-orb-native-motion','data-orb-native-active',")
    return source
