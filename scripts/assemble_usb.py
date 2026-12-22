#!/usr/bin/env python3
"""Build one USB kit: a shared model and independently verified platform bundles."""
import argparse
import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
PLATFORMS=("macos-intel","macos-apple-silicon","windows-x64","linux-x64")

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def unpack(src,dst):
    if any(p.is_symlink() for p in src.rglob("*")):
        raise ValueError("symlinks are unsupported in portable engine artifacts")
    packed=list(src.glob("*.tar.gz"))+list(src.glob("*.zip"))
    if len(packed)>1:
        raise ValueError(f"expected one platform archive: {src}")
    if packed and zipfile.is_zipfile(packed[0]):
        with zipfile.ZipFile(packed[0]) as z:
            if any(not Path(i.filename).is_relative_to(".") or ".." in Path(i.filename).parts or
                   (i.external_attr>>16)&0o170000==0o120000 for i in z.infolist()):
                raise ValueError("unsupported zip member")
            z.extractall(dst)
    elif packed:
        shutil.unpack_archive(packed[0],dst,filter="data")
    else:
        shutil.copytree(src,dst)
    if not (dst/"SHA256SUMS").is_file():
        nested=list(dst.iterdir())
        if len(nested)==1 and nested[0].is_dir() and (nested[0]/"SHA256SUMS").is_file():
            temp=dst.with_suffix(".unwrap")
            nested[0].rename(temp)
            dst.rmdir()
            temp.rename(dst)
    if any(p.is_symlink() for p in dst.rglob("*")):
        raise ValueError("unpacked portable artifact contains a link")
    manifest=dst/"SHA256SUMS"
    verified=set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest,name=line.split("  ",1)
        path=dst/name
        if not path.resolve().is_relative_to(dst.resolve()) or not path.is_file() or sha(path)!=digest:
            raise ValueError(f"invalid platform artifact hash: {dst.name}/{name}")
        verified.add(path)
    if any(p not in verified and p!=manifest for p in dst.rglob("*") if p.is_file()):
        raise ValueError(f"unexpected unverified file in {dst.name}")
    if dst.name=="windows-x64":
        wanted=[dst/"void.exe",dst/"runtime"/"llama-server.exe"]
    else:
        wanted=[dst/"void",dst/"runtime"/"llama-server"]
    for path in wanted:
        if path not in verified:
            raise ValueError(f"missing portable binary in {dst.name}")
        path.chmod(0o755)

def launcher(top, platform):
    if platform=="windows-x64":
        p=top/"Windows-Start.cmd"
        p.write_bytes(b'@echo off\r\nsetlocal\r\n"%~dp0platforms\\windows-x64\\void.exe" -model "%~dp0models\\model.gguf"\r\nif errorlevel 1 pause\r\n')
    else:
        label={"macos-intel":"Mac-Intel.command","macos-apple-silicon":"Mac-Apple-Silicon.command","linux-x64":"Linux-Start.sh"}[platform]
        p=top/label
        p.write_text(
            '#!/bin/sh\nset -eu\nROOT="$(cd "$(dirname "$0")" && pwd -P)"\n'
            f'exec "$ROOT/platforms/{platform}/void" -model "$ROOT/models/model.gguf"\n',
            encoding="utf-8")
        p.chmod(0o755)

def low_load_launchers(top):
    """Add opt-in shortcuts; keep regular shortcuts and model bytes unchanged."""
    low = top / "Low-Load"
    low.mkdir()
    for target,name in (("macos-intel","Mac-Intel.command"),
                        ("macos-apple-silicon","Mac-Apple-Silicon.command")):
        p=low/name
        p.write_bytes((
            '#!/bin/sh\nset -eu\n'
            'case "$0" in */*) here=${0%/*} ;; *) here=. ;; esac\n'
            'case "$here" in /*) ;; *) here=./$here ;; esac\n'
            'CDPATH=\ncd -P "$here/.."\nROOT=$PWD\n'
            f'APP="$ROOT/platforms/{target}/void"\n'
            'MODEL="$ROOT/models/model.gguf"\n'
            'if [ ! -f "$APP" ] || [ ! -x "$APP" ] || [ ! -f "$MODEL" ] || [ ! -r "$MODEL" ]; then\n'
            '  printf "%s\\n" "[Void] Missing or inaccessible app/model. Extract the entire USB kit to an approved location." >&2\n'
            '  exit 1\nfi\n'
            'printf "%s\\n" "[Void] Offline low-load trial: context 1024; compute threads 2."\n'
            'exec "$APP" -mode offline -model "$MODEL" -ctx 1024 -threads 2\n'
        ).encode("utf-8"))
        p.chmod(0o755)
    p=low/"Windows-Start.cmd"
    lines=(
        '@echo off',
        'setlocal DisableDelayedExpansion',
        'set "ERRORLEVEL="',
        r'set "APP=%~dp0..\platforms\windows-x64\void.exe"',
        r'set "MODEL=%~dp0..\models\model.gguf"',
        'if not exist "%APP%" goto layoutError',
        'if not exist "%MODEL%" goto layoutError',
        'echo [Void] Offline low-load trial: context 1024; compute threads 2.',
        '"%APP%" -mode offline -model "%MODEL%" -ctx 1024 -threads 2',
        'set "VOID_RC=%ERRORLEVEL%"',
        'if not "%VOID_RC%"=="0" pause',
        'exit /b %VOID_RC%',
        ':layoutError',
        'echo [Void] Missing or inaccessible app/model. Extract the entire USB kit to an approved location. 1>&2',
        'pause',
        'exit /b 1',
        '',
    )
    p.write_bytes("\r\n".join(lines).encode("ascii"))


def main():
    arg=argparse.ArgumentParser()
    arg.add_argument("--artifacts",type=Path,required=True)
    arg.add_argument("--output",type=Path,required=True)
    arg.add_argument("--build-sha",required=True)
    arg.add_argument("--provenance",type=Path,help="verified release-lane provenance JSON")
    arg.add_argument("--model",type=Path,required=True)
    arg.add_argument("--model-license",type=Path,required=True)
    opt=arg.parse_args()
    if not re.fullmatch("[a-f0-9]{40}",opt.build_sha):
        arg.error("expected exact build SHA")
    if opt.output.exists() or opt.output.suffix!=".zip":
        arg.error("choose a new .zip path")
    model=json.loads((ROOT/"packaging/model-catalog.json").read_text(encoding="utf-8"))["light"]
    if opt.model.stat().st_size!=model["bytes"] or sha(opt.model)!=model["sha256"]:
        arg.error("the default model does not match its approved catalog entry")
    with opt.model.open("rb") as f:
        if f.read(4)!=b"GGUF":arg.error("missing GGUF magic")
    if not 0<opt.model_license.stat().st_size<65536 or sha(opt.model_license)!=model["license_sha256"]:
        arg.error("missing or invalid model license")
    release = {"platform_build_commit":opt.build_sha,"model":model,"platforms":PLATFORMS}
    if opt.provenance:
        provenance = json.loads(opt.provenance.read_text(encoding="utf-8"))
        if (provenance.get("schema") != "xukong-kouwen-usb-build-provenance-v1" or
            provenance.get("source_commit") != opt.build_sha or
            set(provenance.get("platforms", {})) != set(PLATFORMS)):
            arg.error("release provenance does not match exact platform build")
        release["build_provenance"] = provenance
    opt.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=opt.output.parent,prefix=".usb-") as d:
        temp=Path(d)
        base=temp/"Xukong-Kouwen-USB"
        for folder in ("platforms","models","licenses"):
            (base/folder).mkdir(parents=True,exist_ok=True)
        for platform in PLATFORMS:
            src=opt.artifacts/f"xukong-kouwen-{platform}-engineering"
            unpack(src,base/"platforms"/platform)
            launcher(base,platform)
        low_load_launchers(base)
        shutil.copyfile(opt.model,base/"models"/"model.gguf")
        shutil.copyfile(opt.model_license,base/"licenses"/"model.txt")
        shutil.copyfile(ROOT/"docs"/"BINARY-NOTICES.txt",base/"licenses"/"BINARY-NOTICES.txt")
        shutil.copyfile(ROOT/"docs"/"USB说明.md",base/"先读我.md")
        (base/"RELEASE.json").write_text(json.dumps(
            release, ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        files=sorted(x for x in base.rglob("*") if x.is_file())
        body="".join(f"{sha(x)}  {x.relative_to(base).as_posix()}\n" for x in files)
        (base/"SHA256SUMS").write_text(body,encoding="utf-8")
        archive=temp/opt.output.name
        with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            for item in [*files,base/"SHA256SUMS"]:
                z.write(item,item.relative_to(temp).as_posix(),compress_type=zipfile.ZIP_STORED if item.suffix==".gguf" else None)
        archive.rename(opt.output)
    print(opt.output,sha(opt.output),flush=True)

if __name__=="__main__": main()
