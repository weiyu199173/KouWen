#!/usr/bin/env python3
"""Check platform binaries, run an offline CPU completion and preserve Unix modes."""
import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener, urlopen

# This 19 MB CI-only fixture is NOT part of the portable kit.
URL = "https://huggingface.co/ggml-org/models/resolve/main/tinyllamas/stories15M-q4_0.gguf"
SHA = "66967fbece6dbe97886593fdbb73589584927e29119ec31f08090732d1861739"


def output(*command):
    return subprocess.check_output(command, text=True, errors="replace")


def audit(key, app, engine):
    if key.startswith("macos-"):
        expected = {"macos-intel": "x86_64", "macos-apple-silicon": "arm64"}[key]
        for path in (app, engine):
            arch = output("lipo", "-archs", path).strip()
            loads = output("otool", "-l", path).split("Load command ")
            versions = []
            for load in loads:
                if re.search(r"(?m)^\s*cmd LC_BUILD_VERSION\s*$", load):
                    field = "minos"  # 'version' here would be the linker version!
                elif re.search(r"(?m)^\s*cmd LC_VERSION_MIN_MACOSX\s*$", load):
                    field = "version"
                else:
                    continue
                versions.extend(re.findall(rf"(?m)^\s*{field}\s+([0-9.]+)\s*$", load))
            # LC_BUILD_VERSION (or LC_VERSION_MIN_MACOSX for older linkers).
            if arch != expected or not versions or any(tuple(map(int, v.split(".")[:2])) > (12, 0) for v in versions):
                raise RuntimeError(f"{path}: wrong architecture or minimum OS: {arch} {versions}")
            deps = output("otool", "-L", path).splitlines()[1:]
            print(path, arch, versions, deps)
            if any(not line.strip().startswith(("/usr/lib/", "/System/Library/")) for line in deps):
                raise RuntimeError("Non-system dylib in portable binary")
    elif key == "windows-x64":
        vswhere = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
        vs = output(vswhere, "-latest", "-products", "*", "-requires",
                    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath").strip()
        dumpbin = sorted(Path(vs).glob("VC/Tools/MSVC/*/bin/Hostx64/x64/dumpbin.exe"))[-1]
        for path in (app, engine):
            deps = output(dumpbin, "/dependents", path)
            print(deps)
            if re.search(r"(?im)^\s*(msvcp\d|vcruntime|vcomp|lib(?:crypto|ssl|omp|stdc|gcc)|ggml|llama).*\.dll\s*$", deps):
                raise RuntimeError("Non-system DLL in portable binary")
    elif key == "linux-x64":
        deps = output("ldd", engine)
        print(deps)
        if re.search(r"not found|lib(ggml|llama|gomp|omp|ssl|crypto)", deps):
            raise RuntimeError("Missing or nonportable Linux dependency")
    else:
        raise ValueError("unknown platform")
    subprocess.run([app, "-h"], check=True, timeout=20)
    subprocess.run([engine, "--version"], check=True, timeout=20)


def smoke(engine, fixture):
    with tempfile.TemporaryDirectory(prefix="USB 空间 ") as d:
        model = Path(d) / "model.gguf"
        if fixture:
            shutil.copyfile(fixture, model)
        else:
            for attempt in range(3):
                try:
                    with urlopen(URL, timeout=60) as response, model.open("wb") as f:
                        shutil.copyfileobj(response, f)
                    break
                except (URLError, OSError):
                    if attempt == 2:
                        raise
                    time.sleep(2 ** attempt)
        with model.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != SHA:
                raise RuntimeError("Wrong CI test model")
        secret = secrets.token_hex(32)
        keyfile = Path(d) / "key"
        keyfile.write_text(secret + "\n", encoding="ascii")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        local = build_opener(ProxyHandler({}))
        base = f"http://127.0.0.1:{port}"
        headers = {"Authorization": "Bearer " + secret, "Content-Type": "application/json"}
        cmd = [engine, "--host", "127.0.0.1", "--port", str(port), "--model", model,
               "--alias", "void-local", "--offline", "--threads", "2", "--n-gpu-layers", "0",
               "--ctx-size", "128", "--parallel", "1", "--no-webui", "--reasoning", "off",
               "--api-key-file", keyfile]
        proc = subprocess.Popen(cmd, cwd=engine.parent)
        try:
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f"llama-server exited: {proc.returncode}")
                try:
                    with local.open(Request(base + "/v1/models", headers=headers), timeout=2) as response:
                        if json.load(response).get("data"):
                            break
                except (URLError, OSError):
                    time.sleep(.2)
            else:
                raise RuntimeError("Model not ready")
            payload = json.dumps(dict(prompt="Once upon a time", n_predict=12, temperature=0, stream=False)).encode()
            with local.open(Request(base + "/completion", payload, headers), timeout=30) as response:
                result = json.load(response)
            if not result.get("content", "").strip() or result.get("tokens_predicted", 0) < 1:
                raise RuntimeError("No completion tokens")
            print("PASS: offline CPU completion,", result["tokens_predicted"], "tokens")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def archive_bundle(root):
    # upload-artifact normalizes executable bits. Preserve them inside a tar.
    target = Path(root.name + ".tar.gz")
    with tarfile.open(target, "w:gz") as archive:
        for item in sorted(root.iterdir()):
            archive.add(item, arcname=item.name)
    with tarfile.open(target) as archive:
        for name in ("Start.command", "void", "runtime/llama-server"):
            member = archive.getmember(name)
            if not member.isfile() or not member.mode & 0o111:
                raise RuntimeError(f"{name}: executable bit missing")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--fixture", type=Path, help="supply the same SHA-pinned model locally")
    args = parser.parse_args()
    root = args.bundle.resolve()
    ext = ".exe" if os.name == "nt" else ""
    app, engine = root / ("void" + ext), root / "runtime" / ("llama-server" + ext)
    audit(root.name, app, engine)
    smoke(engine, args.fixture)
    if os.name != "nt":
        archive_bundle(root)
