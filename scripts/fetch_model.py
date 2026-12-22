#!/usr/bin/env python3
"""Run only at preparation time on a trusted connected machine."""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path
from urllib.request import urlopen

def fetch(url, out, limit):
    size = 0
    dig = hashlib.sha256()
    with urlopen(url, timeout=50) as src, out.open("wb") as dest:
        while chunk := src.read(2**20):
            size += len(chunk)
            if size > limit:
                raise ValueError("download exceeds catalog size")
            dig.update(chunk)
            dest.write(chunk)
    return size, dig.hexdigest()

def main():
    root = Path(__file__).resolve().parent.parent
    models = json.loads((root/"packaging/model-catalog.json").read_text(encoding="utf-8"))
    p = argparse.ArgumentParser()
    p.add_argument("profile", choices=models)
    p.add_argument("bundle", type=Path)
    a = p.parse_args()
    profile = models[a.profile]
    prefix = f'https://huggingface.co/{profile["repository"]}/resolve/{profile["revision"]}/'
    if not ((a.bundle/"void").is_file() or (a.bundle/"void.exe").is_file()):
        p.error("bundle directory must already contain void or void.exe")
    dirs = [a.bundle/"models",a.bundle/"licenses"]
    for d in dirs: d.mkdir(exist_ok=True)
    targets = [dirs[0]/"model.gguf",dirs[1]/"model.txt",dirs[0]/"model-source.json"]
    if any(f.exists() for f in targets):
        p.error("existing model or license found; use a fresh bundle to avoid overwriting it")
    print(f'Downloading {a.profile} ({profile["bytes"]/10**9:.2f} GB) from {profile["repository"]}…', flush=True)
    with tempfile.TemporaryDirectory(dir=dirs[0],prefix=".incoming-") as tmp:
        w, lic = Path(tmp)/"weight", Path(tmp)/"license"
        size, dig = fetch(prefix+profile["file"]+"?download=true",w,profile["bytes"])
        if (size,dig)!=(profile["bytes"],profile["sha256"]):
            raise ValueError("GGUF size or SHA-256 mismatch")
        with w.open("rb") as f:
            if f.read(4)!=b"GGUF": raise ValueError("missing GGUF header")
        lic_repo = profile.get("license_repository", profile["repository"])
        lic_revision = profile.get("license_revision", profile["revision"])
        lic_url = f"https://huggingface.co/{lic_repo}/resolve/{lic_revision}/LICENSE"
        lic_size, lic_digest = fetch(lic_url, lic, 65536)
        if not lic_size or lic_digest != profile["license_sha256"]:
            raise ValueError("model license is empty or differs from the pinned SHA-256")
        lic.rename(targets[1])
        targets[2].write_text(json.dumps(profile,ensure_ascii=False,indent=2)+"\n", encoding="utf-8")
        w.rename(targets[0])
    print("Verified",targets[0], profile["sha256"])

if __name__=="__main__": main()
