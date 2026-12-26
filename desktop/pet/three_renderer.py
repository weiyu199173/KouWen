"""Local renderer assets only, no task, audio or execution authority.

The read-only preview and explicit paired P7 renderer share the same
official hash-pinned modules. They deliberately do NOT share controls
or a command handler. Ordinary Host routes stay unchanged.
"""
import hashlib
import io
import stat
import tarfile
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from desktop.host import WEB, Handler

VENDOR_ROOT = WEB / "three-r180"
ARCHIVE_BYTES=7750248
ARCHIVE_SHA512="a3eab2700319ae1f93b04d351aa594c5420a47500bd12f29abbcc3918390c3c1aa7d7f1bf15a022985281db8625f98feee1afc5ecb870d553afa09102502a0f7"
ASSET_LOCK={
    "three.module.min.js":(338908,"e2b5ee6bccd38fd6d8a2428546b83c5f2426d84b152ef82be8055556e3b40eb6"),
    "three.core.min.js":(381124,"61ba0df005b05991361d040d8ff670e1aadfd0ce7aeebd1fdb0725957a8957de"),
    "LICENSE":(1081,"bfe119ea4fd413f5f7ca3fcd63adb0c4a073ed39daa2fe7d3e6b769e21272601"),
}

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


# These paths are static code/assets; no user data or command route.
_RENDERER_FILES={
    "/three-orb-size.css":("three-orb-size.css","text/css"),
    "/orb-preview-metrics.js":("orb-preview-metrics.js","text/javascript"),
    "/three-orb-preview.mjs":("three-orb-preview.mjs","text/javascript"),
    "/three-orb-controls.mjs":("three-orb-controls.mjs","text/javascript"),
    "/three-orb-scene.mjs":("three-orb-scene.mjs","text/javascript"),
}


_PAIRED_PATHS=frozenset({"/","/orb-motion-contract.mjs","/three-r180/three.module.min.js",
    "/three-r180/three.core.min.js",*_RENDERER_FILES})
_PREPARED=object()


@dataclass(frozen=True,slots=True)
class PairedThreeAssets:
    resources: MappingProxyType
    _proof: object


def paired_three_ready(plan):
    # A static asset plan is not a capability for other GET routes, even
    # if a future internal caller accidentally supplies its own mapping.
    return (type(plan) is PairedThreeAssets and plan._proof is _PREPARED
            and type(plan.resources) is MappingProxyType and set(plan.resources)==_PAIRED_PATHS)


def prepare_paired_three_assets(archive, *, quality="balanced"):
    """Prepared before the owner-authorized original P7 process starts.

    Use exactly the selected warm 8db renderer, not the read-only preview's
    fake state, disabled controls, mock commands, other palette or demos.
    The normal production HTML changes only the single renderer startup.
    """
    if quality not in ("balanced","high"):
        raise ValueError("Unknown local Three quality")
    vendor=verified_offline_modules(archive)
    html=(WEB/"index.html").read_text(encoding="utf-8")
    root='<html lang="zh-CN">'
    marker='<script defer src="layered-orb.js"></script>'
    fallback='<svg class="orb-fallback" aria-hidden="true"'
    if (html.count(root)!=1 or html.count(marker)!=1 or html.count(fallback)!=1
            or 'data-orb-preview=' in html or 'data-orb-motion-demo=' in html):
        raise ValueError("Unexpected original P7 renderer entry")
    # High is an explicit local launch choice; balanced retains its exact
    # original markup and the ordinary WebP page remains untouched.
    quality_attr=' data-orb-quality="high"' if quality=="high" else ''
    html=html.replace(root,'<html lang="zh-CN" data-orb-preview="three" data-orb-runtime="paired" data-orb-palette="warm" data-orb-optical-edge="true"'+quality_attr+'>',1)
    html=html.replace(fallback,'<svg class="orb-fallback" hidden aria-hidden="true"',1)
    html=html.replace(marker,'<link rel="stylesheet" href="/three-orb-size.css"><script defer src="/orb-preview-metrics.js"></script>',1)
    resources={"/":(html.encode("utf-8"),"text/html")}
    resources.update({url:((WEB/name).read_bytes(),kind) for url,(name,kind) in _RENDERER_FILES.items()})
    resources["/orb-motion-contract.mjs"]=((WEB.parent/"experiments"/"orb-motion-contract.mjs").read_bytes(),"text/javascript")
    resources.update({url:(data,"text/javascript") for url,data in vendor.items()})
    if any(not data for data,_ in resources.values()):
        raise ValueError("Empty paired renderer resource")
    return PairedThreeAssets(MappingProxyType(resources),_PREPARED)


class PairedThreeHandler(Handler):
    """Exact additional static GET assets, original authenticated POST all."""
    def do_GET(self):
        plan=getattr(self.server,"paired_three_assets",None)
        if paired_three_ready(plan) and self.right_host() and self.path in _PAIRED_PATHS:
            data,kind=plan.resources[self.path]
            return self.reply(200,data,kind)
        return super().do_GET()
