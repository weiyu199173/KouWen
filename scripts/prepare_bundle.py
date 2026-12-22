#!/usr/bin/env python3
"""Copy built, trusted binaries into an offline distribution and record hashes."""
import argparse
import hashlib
import os
import re
import shutil
from pathlib import Path

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True, type=Path)
    ap.add_argument("--engine", required=True, type=Path)
    ap.add_argument("--engine-license", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--model", type=Path)
    ap.add_argument("--model-license", type=Path)
    ap.add_argument("--model-sha256")
    a = ap.parse_args()
    if any([a.model, a.model_license, a.model_sha256]) and not all([a.model, a.model_license, a.model_sha256]):
        ap.error("a supplied model requires both license and SHA-256")
    if a.model:
        if not re.fullmatch("[a-f0-9]{64}", a.model_sha256) or digest(a.model) != a.model_sha256:
            ap.error("model SHA-256 mismatch")
        with a.model.open("rb") as f:
            if f.read(4) != b"GGUF":
                ap.error("invalid GGUF magic")
    files = [a.app, a.engine, a.engine_license]
    if a.model:
        files += [a.model, a.model_license]
    if not all(p.is_file() and not p.is_symlink() for p in files):
        ap.error("inputs must all be regular files")
    root = Path(__file__).resolve().parent.parent
    a.out.mkdir(parents=True, exist_ok=False)
    (a.out / "runtime").mkdir()
    (a.out / "models").mkdir()
    (a.out / "licenses").mkdir()
    windows = a.app.suffix.lower() == ".exe"
    engine_name = "llama-server.exe" if windows else "llama-server"
    app_name = "void.exe" if windows else "void"
    pairs = [(a.app, app_name), (a.engine, "runtime/"+engine_name),
             (a.engine_license, "licenses/llama.cpp.txt"),
             (root/"docs"/"使用说明.md", "使用说明.md"),
             (root/"docs"/"THIRD-PARTY.md", "第三方说明.md")]
    if a.model:
        pairs += [(a.model, "models/model.gguf"), (a.model_license, "licenses/model.txt")]
    pairs += [(root/"packaging"/("Start.cmd" if windows else "Start.command"), "Start.cmd" if windows else "Start.command")]
    for source, out in pairs:
        stock = a.out / out
        shutil.copyfile(source, stock)
        if out in {app_name, "runtime/"+engine_name, "Start.command"} and os.name!="nt":
            stock.chmod(0o755)
    (a.out / "SHA256SUMS").write_text("".join(f"{digest(a.out / name)}  {name}\n" for _, name in pairs), encoding="utf-8")
    print("Built",a.out,"with a verified model" if a.model else "without weights; supply models/model.gguf offline")

if __name__ == "__main__":
    main()
