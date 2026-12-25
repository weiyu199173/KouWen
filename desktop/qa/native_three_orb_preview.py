"""Explicit read-only visual study on the original native GTK pet.

No official Desktop, model, user profile/history, audio, screen or input
executor. The ordinary Host and its assets are unmodified. Only the
QA handler serves the verified, offline Three.js preview or Canvas2D A/B.
"""
import argparse
import hashlib
import io
import json
import stat
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from desktop.assistant import Assistant
from desktop.host import WEB, Host, Handler, make_server, serve_native
from desktop.native.linux_overlay import prepare_startup


VENDOR_ROOT = WEB / "three-r180"
ARCHIVE_BYTES=7750248
ARCHIVE_SHA512="a3eab2700319ae1f93b04d351aa594c5420a47500bd12f29abbcc3918390c3c1aa7d7f1bf15a022985281db8625f98feee1afc5ecb870d553afa09102502a0f7"
ASSET_LOCK={
    "three.module.min.js":(338908,"e2b5ee6bccd38fd6d8a2428546b83c5f2426d84b152ef82be8055556e3b40eb6"),
    "three.core.min.js":(381124,"61ba0df005b05991361d040d8ff670e1aadfd0ce7aeebd1fdb0725957a8957de"),
    "LICENSE":(1081,"bfe119ea4fd413f5f7ca3fcd63adb0c4a073ed39daa2fe7d3e6b769e21272601"),
}
PREVIEW_ASSETS={f"/{name}":(name,kind) for name,kind in (
    ("orb-preview-metrics.js","text/javascript"),("three-orb-glass-sample.js","text/javascript"),("three-orb-preview.css","text/css"),
    ("three-orb-preview.mjs","text/javascript"),("three-orb-scene.mjs","text/javascript"),
    ("three-orb-controls.mjs","text/javascript"))}
METRIC_FIELDS={"schema","status","renderer","webgl2","draws","callbacks","elapsedMs","stage"}


def verified_offline_modules(archive):
    """A caller supplies only the exact official npm tarball. No fetch or
    install scripts, no unpacking other files or following archive links."""
    p=Path(archive)
    st=p.lstat()
    if not p.is_absolute() or p.resolve()!=p or not stat.S_ISREG(st.st_mode) or st.st_size!=ARCHIVE_BYTES:
        raise ValueError("Require exact official Three.js archive")
    with p.open("rb") as f:
        data=f.read(ARCHIVE_BYTES+1)
    if len(data)!=ARCHIVE_BYTES or hashlib.sha512(data).hexdigest()!=ARCHIVE_SHA512:
        raise ValueError("Official Three.js hash mismatch")
    result={}
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz") as t:
        for name,(size,sha) in ASSET_LOCK.items():
            member=t.getmember("package/build/"+name if name.endswith(".js") else "package/"+name)
            if not member.isfile() or member.issym() or member.islnk() or member.size!=size:raise ValueError("Invalid package member")
            raw=t.extractfile(member).read(size+1)
            if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("Package member mismatch")
            if name.endswith(".js"):result["/three-r180/"+name]=raw
            elif (VENDOR_ROOT/name).read_bytes()!=raw:raise ValueError("Upstream license mismatch")
    return result


class OrbVisualHost(Host):
    def __init__(self,assistant):
        super().__init__(assistant)
        self.command_count=0
    def snapshot(self,*,native=False):
        state=super().snapshot(native=native)
        # Presentation chooses the original compact controls, but no actual
        # entitlement is exposed, no synthetic task/result/id is created.
        state.update(phase="idle",dshTextOnly=True,dshTextReceiver="deepseek",
                     officialTextPreview={"available":False},officialWorkbench={"available":False},
                     detail="仅外观预览；所有真实命令关闭。")
        return state
    def command(self,payload):raise AssertionError("Read-only visual preview")


def preview_controls(source):
    """Exact, QA-only affordance changes. Production pet.js is untouched.

    Original DOM compatibility ids remain but the absent workbench shortcut
    is always hidden, disabled and out of the native hit regions. The
    visual keyboard accepts local typing only, never a model submission.
    """
    def replace_one(before,after):
        nonlocal source
        if source.count(before)!=1:raise ValueError("Unexpected original preview controls")
        source=source.replace(before,after,1)

    replace_one("officialTextPreview===false?'本轮试验已使用':'输入内容':","'输入内容':")
    replace_one("本轮仅可直接提交一条文字给已登录的官方 DSH，最多1024输出 token（不是费用硬上限）；不录音、不看屏、不操作电脑。",
                "仅外观预览，发送未开启。")
    # Keep the actual production quickbar's existing wrapper and two
    # control identities. The read-only snapshot does not own any actual
    # capture or task; ensure even an impossible UI event cannot dispatch
    # a Host command. The server separately refuses all command POSTs.
    replace_one("    $('pet-keyboard').hidden=!shortcuts||localRecognition||naturalRecognition&&!plainVoiceMode;",
                "    $('pet-keyboard').hidden=!shortcuts;")
    replace_one("    $('voice').hidden=plainRealMode?!shortcuts&&!micSafety:!shortcuts&&!voiceActive&&!dockVoice;",
                "    $('voice').hidden=!shortcuts;")
    replace_one("    if(quickbar)quickbar.dataset.open=String(plainRealMode&&(!$('pet-keyboard').hidden||!$('voice').hidden));",
                "    if(quickbar){quickbar.dataset.open=String(shortcuts);quickbar.hidden=!shortcuts;"
                "quickbar.setAttribute('aria-hidden',String(!shortcuts));}")
    replace_one("    $('pet-tasks').hidden=localRecognition||plainRealMode||!shortcuts&&!queuedBriefs&&!stopVisible;",
                "    $('pet-tasks').hidden=true;$('pet-tasks').disabled=true;")
    replace_one("    $('stop').hidden=!stopVisible;",
                "    $('stop').hidden=true;$('stop').disabled=true;")
    replace_one("    const tasks=$('pet-tasks');",
                "    const tasks=$('pet-tasks');tasks.setAttribute('aria-hidden','true');")
    replace_one("    put('pet-task-count',plainRealMode?'':(queuedBriefs?('任务 '+queuedBriefs):'任务'));",
                "    put('pet-task-count','');$('voice').disabled=true;")
    replace_one("  $('stop').onclick=stop;","  $('stop').onclick=()=>{};")
    start="  micButton.onclick=e=>{"
    end="  function requestVoiceCapture() {"
    if source.count(start)!=1 or source.count(end)!=1:raise ValueError("Unexpected mic shortcut")
    i,j=source.index(start),source.index(end)
    if j<=i:raise ValueError("Unexpected mic shortcut")
    source=source[:i]+"  micButton.onclick=()=>{};\n"+source[j:]
    # Actual A's plain task path already returns without legacy notices.
    # Fail closed on every command even if another old UI node is invoked.
    start="  function command(kind,extra={},hostAck=null) {"
    end="  function mockCommand(kind,id) {"
    if source.count(start)!=1 or source.count(end)!=1:raise ValueError("Unexpected command entry")
    i,j=source.index(start),source.index(end)
    if j<=i:raise ValueError("Unexpected command entry")
    source=source[:i]+"  function command(kind,extra={},hostAck=null){return false;}\n"+source[j:]
    return source

def preview_assets(renderer,archive=None,warmup=0,sample=0,glass_sample=False,palette="warm",optical_edge=True,motion_demo=False,quality="balanced",surface="original"):
    if renderer not in {"three","canvas2d"} or type(glass_sample) is not bool:raise ValueError("Unknown renderer")
    if type(surface) is not str or surface not in {"original","smooth"} or renderer!="three" and surface!="original":
        raise ValueError("Named surface is Three preview only")
    if type(quality) is not str or quality not in {"balanced","high"} or renderer!="three" and quality!="balanced":
        raise ValueError("Named quality is Three preview only")
    if type(motion_demo) is not bool or motion_demo and renderer!="three":
        raise ValueError("Motion demo requires explicit read-only Three")
    if type(palette) is not str or palette not in {"warm","cold"} or renderer!="three" and palette!="warm":
        raise ValueError("Named palette is Three preview only")
    if type(optical_edge) is not bool or renderer!="three" and not optical_edge:
        raise ValueError("Local optical edge is Three preview only")
    if (type(warmup) is not int or type(sample) is not int or
        not ((warmup==sample==0) or (5<=warmup<=180 and 5<=sample<=180))):raise ValueError("Invalid sample")
    if (renderer=="three")!=(archive is not None):raise ValueError("Explicit archive required only for Three")
    vendor=verified_offline_modules(archive) if renderer=="three" else {}
    html=(WEB/"index.html").read_text()
    marker='<script defer src="layered-orb.js"></script>'
    if html.count(marker)!=1 or html.count('<html lang="zh-CN">')!=1:raise ValueError("Unexpected original desktop page")
    # In the Three-only response the classic metrics/startup script owns
    # one dynamic import. The old SVG is hidden in the parsed markup,
    # BEFORE the module can finish loading or produce its first frame.
    loader='' if renderer=="three" else marker
    if renderer=="three":
        old='<svg class="orb-fallback" aria-hidden="true"'
        if html.count(old)!=1:raise ValueError("Unexpected original fallback")
        html=html.replace(old,'<svg class="orb-fallback" hidden aria-hidden="true"')
    # Use the actual official typed/voice quickbar already in the
    # HTML. Require its exact two original children and one wrapper; no
    # injection of a parallel bar or a second pair of buttons.
    bar='<div id="pet-quickbar" data-open="false">'
    end='</div><button id="pet-tasks"'
    if html.count('id="pet-quickbar"')!=1 or html.count(bar)!=1 or html.count(end)!=1:
        raise ValueError("Unexpected original quickbar")
    before,tail=html.split(bar)
    section=tail.split(end)[0]
    if (not section.lstrip().startswith('<button id="pet-keyboard"') or
        section.count('<button ' )!=2 or section.count('<button id="voice"')!=1):
        raise ValueError("Unexpected original quickbar children")
    html=html.replace(bar,'<div id="pet-quickbar" data-open="false" hidden aria-hidden="true">',1)
    extra='<script defer src="/three-orb-glass-sample.js"></script>' if glass_sample else ''
    html=html.replace(marker,'<link rel="stylesheet" href="/three-orb-preview.css"><script defer src="/orb-preview-metrics.js"></script>'+loader+extra)
    look=f' data-orb-palette="{palette}" data-orb-optical-edge="{str(optical_edge).lower()}"' if renderer=="three" else ''
    if quality=="high":look+=' data-orb-quality="high"'
    if surface=="smooth":look+=' data-orb-surface="smooth"'
    if motion_demo:
        look+=' data-orb-motion-demo="true"'
        stamp='<span id="small-label" aria-hidden="true">虚空叩问</span>'
        if html.count(stamp)!=1:raise ValueError("Missing original orb status")
        html=html.replace(stamp,stamp+'<span id="orb-motion-demo-label" role="status">演示 · 准备</span>',1)
    html=html.replace('<html lang="zh-CN">',f'<html lang="zh-CN" data-orb-preview="{renderer}" data-orb-warm="{warmup}" data-orb-sample="{sample}"{look}>')
    # Only THIS QA response adds counters to the actual original 2D code.
    # No counter or asset route is exposed in production Host.
    layer=(WEB/"layered-orb.js").read_text()
    stem="function paint(t){"
    end=" setOrbData('referencePose',key);"
    if layer.count(stem)!=1 or layer.count(end)!=1:raise ValueError("Unexpected original layer")
    layer=layer.replace(stem,stem+"\n window.__kwOrbPreviewMetrics?.callback();").replace(end,end+"\n window.__kwOrbPreviewMetrics?.layerDraw();")
    resources={"/":(html.encode(),"text/html"),"/layered-orb.js":(layer.encode(),"text/javascript"),
               "/pet.js":(preview_controls((WEB/"pet.js").read_text()).encode(),"text/javascript")}
    for url,(name,kind) in PREVIEW_ASSETS.items():
        if name=="three-orb-glass-sample.js" and not glass_sample:continue
        if renderer=="canvas2d" and name.startswith("three-orb-") and name.endswith(".mjs"):continue
        resources[url]=((WEB/name).read_bytes(),kind)
    if renderer=="three":
        # Exact B source; reachable only from the explicit visual preview,
        # not the production Host or ordinary original artwork.
        resources["/orb-motion-contract.mjs"]=((WEB.parent/"experiments"/"orb-motion-contract.mjs").read_bytes(),"text/javascript")
    resources.update({url:(raw,"text/javascript") for url,raw in vendor.items()})
    return resources


def fixed_metric(payload,stage,quality="balanced"):
    keys=METRIC_FIELDS|({"qualityEffective"} if quality=="high" else set())
    if type(payload) is not dict or set(payload)!=keys or payload["stage"]!=stage:return None
    if (type(payload["schema"]) is not int or payload["schema"]!=1 or
        type(payload["status"]) is not str or payload["status"] not in {"loading","ready","fallback"} or
        type(payload["renderer"]) is not str or payload["renderer"] not in {"none","canvas2d","hardware","software","unknown"} or type(payload["webgl2"]) is not bool):return None
    if payload["status"]=="ready":
        if (payload["renderer"],payload["webgl2"]) not in {("canvas2d",False),("hardware",True)}:return None
    elif payload["status"]=="loading":
        if payload["renderer"]!="none" or payload["webgl2"] is not False:return None
    elif payload["renderer"] not in {"software","unknown"} or payload["webgl2"] is not False:return None
    if any(type(payload[k]) is not int or not 0<=payload[k]<=limit for k,limit in
        (("draws",10000000),("callbacks",10000000),("elapsedMs",3600000))):return None
    if payload["draws"]>payload["callbacks"]:return None
    if quality=="high":
        if payload["status"]=="ready" and payload["renderer"]!="hardware":return None
        expected={"high","balanced"} if payload["status"]=="ready" else {"unknown"}
        if type(payload["qualityEffective"]) is not str or payload["qualityEffective"] not in expected:return None
    return {k:payload[k] for k in sorted(keys)}


class PreviewHandler(Handler):
    def do_GET(self):
        if self.right_host() and self.path in self.server.orb_resources:
            data,kind=self.server.orb_resources[self.path]
            return self.reply(200,data,kind)
        # No other renderer resources are exposed accidentally via default list.
        return super().do_GET()
    def do_POST(self):
        if self.path!="/api/qa-orb-metrics":
            self.server.core.command_count+=1
            return self.reply(409,{"ok":False})
        if (not self.right_host() or not self.authorized() or self.headers.get("Origin")!=self.server.origin
            or not self.server.orb_measure):return self.reply(404,{"ok":False})
        try:
            n=int(self.headers.get("Content-Length",""))
            if not 0<n<=512 or self.headers.get_content_type()!="application/json":raise ValueError()
            self.connection.settimeout(2)
            data=self.rfile.read(n)
            if len(data)!=n:raise ValueError()
            from desktop.host import _unique_json_command
            payload=json.loads(data,object_pairs_hook=_unique_json_command)
        except (ValueError,TimeoutError):return self.reply(400,{"ok":False})
        with self.server.orb_lock:
            old=self.server.orb_metrics
            if len(old)>=2:return self.reply(409,{"ok":False})
            quality=getattr(self.server,"orb_quality","balanced")
            item=fixed_metric(payload,"baseline" if not old else "final",quality)
            if item is None or old and (any(item[k]<old[0][k] for k in ("draws","callbacks","elapsedMs"))
                    or quality=="high" and old[0]["qualityEffective"]=="balanced" and item["qualityEffective"]=="high"):
                return self.reply(409,{"ok":False})
            old.append(item)
            print(json.dumps({"kind":"orb_metrics",**item},separators=(",",":")),flush=True)
        return self.reply(200,{"ok":True})


def configure_preview(server,renderer,archive=None,warmup=0,sample=0,palette="warm",optical_edge=True,quality="balanced",surface="original"):
    server.orb_resources=preview_assets(renderer,archive,warmup,sample,palette=palette,optical_edge=optical_edge,quality=quality,surface=surface)
    server.orb_quality=quality
    server.orb_lock=Lock()
    server.orb_metrics=[]
    server.orb_measure=bool(warmup and sample)
    server.RequestHandlerClass=PreviewHandler


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirmed-read-only-orb-preview",action="store_true")
    p.add_argument("--renderer",required=True,choices=("canvas2d","three"))
    p.add_argument("--three-archive",type=Path)
    p.add_argument("--palette",choices=("warm","cold"),default="warm",help="Three-only color palette; Canvas2D fallback retains original artwork")
    p.add_argument("--optical-edge",action=argparse.BooleanOptionalAction,default=True,
                   help="Three-only subtle local disc-light effect, not actual desktop refraction")
    p.add_argument("--surface",choices=("original","smooth"),default="original",help="Opt-in derivative-filtered fine disc texture; does not increase raster or frame budget")
    p.add_argument("--quality",choices=("balanced","high"),default="balanced",help="Opt-in internal Three raster 1.5x; sustained slow draw cadence may return to balanced")
    p.add_argument("--warmup-seconds",type=int,default=0)
    p.add_argument("--sample-seconds",type=int,default=0)
    p.add_argument("--hit-diagnostics",action="store_true",help="90-second own-window fixed count-only hit diagnostic; no screen or coordinates")
    p.add_argument("--hit-diagnostics-redraw",action="store_true",help="A/B one own queue_draw per changed input raster, diagnostic only")
    p.add_argument("--motion-demo",action="store_true",help="Explicit visual-only authored animation sequence; no tasks, source or operation")
    p.add_argument("--glass-sample",action="store_true",help="Show one clearly labeled local material sample, not a task")
    args=p.parse_args()
    if (not args.confirmed_read_only_orb_preview or
        (args.renderer=="three")!=(args.three_archive is not None) or
        args.hit_diagnostics_redraw and not args.hit_diagnostics):return 2
    try:
        # Verify all bytes before native GUI startup. No network or real
        # profiles even when the explicit flag or upstream asset is invalid.
        assets=preview_assets(args.renderer,args.three_archive,args.warmup_seconds,args.sample_seconds,args.glass_sample,args.palette,args.optical_edge,args.motion_demo,args.quality,args.surface)
        runner=prepare_startup()
    except (OSError,ValueError,RuntimeError,tarfile.TarError,KeyError):
        print("原生外观预览无法安全开启；未启设备或真实任务。",file=sys.stderr)
        return 2
    with TemporaryDirectory(prefix="kw-native-orb-visual-") as tmp:
        host=OrbVisualHost(Assistant(Path(tmp)/"fiction.sqlite3"))
        with make_server(host) as server:
            server.orb_resources=assets;server.orb_lock=Lock();server.orb_metrics=[];server.orb_quality=args.quality
            server.orb_measure=bool(args.warmup_seconds and args.sample_seconds)
            server.RequestHandlerClass=PreviewHandler
            if args.hit_diagnostics:
                from desktop.native.orb_hit_diagnostics import HitDiagnostics
                server.orb_hit_diagnostics=HitDiagnostics(args.hit_diagnostics_redraw)
            print("独立动画演示：仅程序化样态、无真实任务或语音，右键退出。" if args.motion_demo else
                  "独立原生外观预览：所有真实命令关闭，右键退出。",flush=True)
            serve_native(server,runner)
        print(json.dumps({"kind":"orb_closed","commandsRefused":host.command_count,"model":0,"voice":0,"screen":0,"inputExecutor":0},separators=(",",":")),flush=True)
    return 0


if __name__=="__main__":raise SystemExit(main())
