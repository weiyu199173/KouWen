"""Prepare pinned software-fixture stages. Never starts desktop or model services."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = ROOT / "upstream"
LOCK = ROOT / "computer_engine/speech/upstream-lock.json"
LICENSE_SHA256 = {
    "freefall": "88609e5af51d7179633b2f967375596b4d99dc9f3c58d713d3be57b23ba9d9ad",
    "miniskydive": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
}

def git(path: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()

def verify_sources() -> None:
    pinned = json.loads(LOCK.read_text(encoding="utf-8"))
    for name in LICENSE_SHA256:
        source = UPSTREAM / name
        if git(source, "rev-parse", "HEAD") != pinned[name]["commit"]:
            raise ValueError(f"{name}: wrong upstream SHA")
        if git(source, "status", "--porcelain", "--untracked-files=no"):
            raise ValueError(f"{name}: altered tracked files")
        digest = hashlib.sha256((source/"LICENSE").read_bytes()).hexdigest()
        if digest != LICENSE_SHA256[name]:
            raise ValueError(f"{name}: license hash mismatch")

def fixture_requirements(dest: Path) -> None:
    verify_sources()
    cfg = tomllib.loads((UPSTREAM/"freefall/pyproject.toml").read_text(encoding="utf-8"))
    deps = list(cfg["project"]["dependencies"])
    # No microphones, ASR models, or provider services are needed by these fixtures.
    numpy = next(x for x in cfg["project"]["optional-dependencies"]["local-stt"] if x.startswith("numpy=="))
    deps += [numpy, "socksio==1.0.0", "PyYAML==6.0.3"]
    if any("==" not in x for x in deps):
        raise ValueError("unlocked fixture dependency")
    if dest.exists():
        raise FileExistsError(dest)
    dest.write_text("\n".join(deps)+"\n", encoding="utf-8")

def run_python(stage: Path) -> None:
    verify_sources()
    from computer_engine.runtime.prepare_engine import prepare
    prepare(stage)
    env = dict(os.environ)
    # The tests substitute the original model/ASR and use synthetic frames.
    # Do not inherit arbitrary provider credentials from the CI environment.
    for key in list(env):
        if key.endswith(("_API_KEY", "_ACCESS_TOKEN")):
            env.pop(key)
    env["PYTHONPATH"] = os.pathsep.join(map(str, (stage/"src", UPSTREAM/"freefall/src", UPSTREAM/"miniskydive/src", ROOT, ROOT.parents[1])))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                   cwd=ROOT, env=env, check=True)
    verify_sources()

def native_stage(dest: Path, target: str) -> None:
    verify_sources()
    if dest.exists():
        raise FileExistsError(dest)
    if target == "linux":
        from computer_engine.native.linux.prepare_owner_stage import prepare
        prepare(dest)
    elif target == "windows":
        subprocess.run([sys.executable, str(ROOT/"computer_engine/native/windows/prepare_owner_stage.py"), str(dest)], check=True)
        subprocess.run([sys.executable, str(ROOT/"computer_engine/native/common/patch_owner_client.py"),
                        str(dest/"upstream/freefall/clients/core")], check=True)
        subprocess.run([sys.executable, str(ROOT/"computer_engine/native/windows/prepare_gui_stage.py"), str(dest)], check=True)
    else:
        target_src = dest/"upstream/freefall"
        for p in ("app", "protocol"):
            shutil.copytree(UPSTREAM/"freefall"/p, target_src/p,
                            ignore=shutil.ignore_patterns("target", "__pycache__"))
        for p in ("LICENSE", "README.md"):
            shutil.copy2(UPSTREAM/"freefall"/p, target_src/p)
        patch = str(ROOT/"patches/freefall-native-reviewed.patch")
        subprocess.run(["git", "apply", "--check", "--include=app/**", patch], cwd=target_src, check=True)
        subprocess.run(["git", "apply", "--include=app/**", patch], cwd=target_src, check=True)
        from computer_engine.native.macos.prepare_owner_stage import prepare
        prepare(target_src)
    verify_sources()

def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("verify")
    req = sub.add_parser("requirements"); req.add_argument("dest", type=Path)
    py = sub.add_parser("python"); py.add_argument("dest", type=Path)
    native = sub.add_parser("native"); native.add_argument("target", choices=["linux","windows","macos"]); native.add_argument("dest", type=Path)
    args = parser.parse_args()
    if args.command=="verify": verify_sources()
    elif args.command=="requirements": fixture_requirements(args.dest.resolve())
    elif args.command=="python": run_python(args.dest.resolve())
    else: native_stage(args.dest.resolve(), args.target)

if __name__=="__main__": main()
