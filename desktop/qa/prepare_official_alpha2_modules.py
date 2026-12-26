"""Reproduce the exact alpha.2 shipped-JS speech/wire fixture, without app startup.

Input is the app.asar statically extracted from the full verified official
AppImage. This verifies its full file hash, build manifest, and every selected
file's own ASAR integrity. No archive executable/import/install/network.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import struct

ASAR_SIZE=248470492
ASAR_SHA256="70b4c178e1e265dca5d389ae1d21aac2e2ed63b06580a358116b6994a5dfc1ec"
BUILD="fcc13654bc7cc293358c690b2f45f8d74c023849"
NAMES=tuple("@deepseek-ai/"+name for name in (
    "cordis","cosmokit","schemastery","cordis-plugin-loader",
    "dsh-experimental-speech-to-text","dsh-speech-to-text-deepseek","dsh-deepseek-auth",
    "dsh-util-values","dsh-timeout","dsh-credentials","dsh-error","dsh-launch-environment",
    "dsh-brand","dsh-deepseek-llm-api-extensions"))+("zod","node-addon-require-builtin")


def prepare(asar,output):
    if not asar.is_absolute() or asar.resolve(strict=True)!=asar:
        raise ValueError("exact absolute non-link ASAR required")
    if not output.is_absolute() or output.parent.resolve(strict=True)!=output.parent or output.exists():
        raise ValueError("new absolute private fixture directory required")
    before=asar.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size!=ASAR_SIZE:
        raise ValueError("wrong ASAR file")
    files=[]
    with os.fdopen(os.open(asar,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as source:
        actual=os.fstat(source.fileno())
        if ((actual.st_dev,actual.st_ino,actual.st_size)!=(before.st_dev,before.st_ino,ASAR_SIZE)
                or not stat.S_ISREG(actual.st_mode)
                or hashlib.file_digest(source,"sha256").hexdigest()!=ASAR_SHA256):
            raise ValueError("wrong complete official ASAR digest")
        source.seek(0)
        a,b,c,j=struct.unpack("<IIII",source.read(16))
        if a!=4 or b!=c+4 or not 4<=c-j<=7 or j>=10_000_000:
            raise ValueError("unexpected ASAR format")
        header=json.loads(source.read(j));base=8+b

        def node(key):
            entry=header
            for part in key.split("/"):entry=entry["files"][part]
            return entry

        def read(entry):
            size=entry["size"];offset=int(entry["offset"])
            if (entry.get("unpacked") or "link" in entry or not 0<=offset
                    or not 0<=size or size>4_000_000 or base+offset+size>ASAR_SIZE):
                raise ValueError("unexpected ASAR file boundary")
            source.seek(base+offset);data=source.read(size);integrity=entry["integrity"]
            if (len(data)!=size or integrity["algorithm"]!="SHA256"
                    or hashlib.sha256(data).hexdigest()!=integrity["hash"]):
                raise ValueError("invalid ASAR file integrity")
            return data

        manifest=json.loads(read(node("package.json")))
        if (manifest["name"],manifest["version"],manifest["dshBuildCommit"],manifest["dshBuildDirty"])!=(
                "@deepseek-ai/dsh-desktop","0.4.0-alpha.2",BUILD,False):
            raise ValueError("wrong official build")
        total=0

        def walk(entry,relative,name):
            nonlocal total
            if "files" in entry:
                for key,child in entry["files"].items():
                    if key in (".","..") or "/" in key or "\\" in key:
                        raise ValueError("unexpected ASAR member")
                    walk(child,relative/key,name)
                return
            if relative.name!="package.json" and relative.suffix not in (".js",".mjs",".cjs",".json"):
                return
            if len(relative.parts)>1 and relative.parts[0] in ("src","test","tests","locale"):
                return
            if entry.get("unpacked") or "link" in entry:return
            data=read(entry);total+=len(data)
            if total>16_000_000:raise ValueError("fixture too large")
            files.append((Path(name)/relative,data))

        for name in NAMES:walk(node("dsh/node_modules/"+name),Path("."),name)
    if len(files)!=301 or total!=2655947:
        raise ValueError("unexpected exact fixture contents")
    output.mkdir(mode=0o700)
    modules=output/"node_modules"
    for relative,data in files:
        dest=modules/relative
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open("xb") as stream:stream.write(data)
    print("Verified official alpha.2 ASAR/build; extracted 16 JS/manifest packages (301 files); no App/installation.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("app_asar",type=Path)
    p.add_argument("new_fixture_directory",type=Path)
    args=p.parse_args()
    prepare(args.app_asar,args.new_fixture_directory)
