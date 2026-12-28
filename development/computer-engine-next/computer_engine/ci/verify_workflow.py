"""Static policy for the tightly scoped development fixture candidate."""
from __future__ import annotations
import argparse
from pathlib import Path
import re
import yaml

PREFIX="development/computer-engine-next"
CHECKOUT="actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"
PYTHON="actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0"
UPSTREAM={
    "walidboulanouar/freefall":("9c899c04a16f013cac4e5ec325580dcf4c4253e4","freefall"),
    "MiG-NJU/MiniSkydive":("ea8252910bd03098c0fe0563aabea74e0f2f65fd","miniskydive"),
}

def verify(text: str) -> None:
    doc=yaml.load(text, Loader=yaml.BaseLoader)
    def need(cond: bool, msg: str) -> None:
        if not cond: raise ValueError(msg)
    need(isinstance(doc,dict),"workflow map required")
    triggers=doc.get("on",{})
    need(triggers=={
        "workflow_dispatch":{"inputs":{"platform":{
            "description":"Software fixture platform (one runner or all)",
            "required":"true","type":"choice","default":"all",
            "options":["all","ubuntu-24.04","windows-2025","macos-15"],
        }}},
        "push":{"branches":["dev/computer-engine-rewrite-20261228","dev/stage9-windows-hosted-review"],
                "paths":[".github/workflows/computer-engine-ci.yml"]},
    },"manual bounded choice plus exact development workflow-change trigger required")
    need(doc.get("permissions")=={"contents":"read"},"read-only token required")
    need(doc.get("env",{}).get("RUST_TOOLCHAIN")=="1.98.1","wrong native toolchain")
    jobs=doc.get("jobs",{})
    need(set(jobs)=={"fixtures"},"only software fixture job allowed")
    job=jobs["fixtures"]
    need(job.get("runs-on")=="${{ matrix.os }}","hosted matrix only")
    matrix=(""
        "${{ fromJSON((github.event_name == 'push' || inputs.platform == 'windows-2025') && '[\"windows-2025\"]' || "
        "inputs.platform == 'ubuntu-24.04' && '[\"ubuntu-24.04\"]' || "
        "inputs.platform == 'macos-15' && '[\"macos-15\"]' || "
        "'[\"ubuntu-24.04\",\"windows-2025\",\"macos-15\"]') }}"
    )
    need(job.get("strategy",{}).get("matrix",{}).get("os")==matrix,
         "Windows-only push or explicit bounded manual platform matrix required")
    need(0<int(job.get("timeout-minutes",0))<=60,"bounded runtime required")
    need(job.get("defaults",{}).get("run",{}).get("working-directory")==PREFIX,"incorrect project prefix")
    need("permissions" not in job and "environment" not in job,"job must not receive write permissions or release credentials")
    steps=job.get("steps",[])
    used=[step for step in steps if "uses" in step]
    need(len(used)==4 and [i["uses"] for i in used].count(CHECKOUT)==3 and [i["uses"] for i in used].count(PYTHON)==1,"exact action commit allowlist")
    seen=set()
    for step in used:
        opts=step.get("with",{})
        if step["uses"]==CHECKOUT:
            need(opts.get("persist-credentials")=="false","checkout must not persist token")
            repo=opts.get("repository")
            if repo:
                need(repo in UPSTREAM and repo not in seen,"unknown/duplicate upstream")
                sha,name=UPSTREAM[repo]
                need(opts.get("ref")==sha and opts.get("path")==f"{PREFIX}/upstream/{name}","upstream lock or path changed")
                seen.add(repo)
        else:
            need(opts.get("python-version")=="3.12","Python fixture version changed")
    need(seen==set(UPSTREAM),"missing exact source checkout")
    runs="\n".join(s.get("run","") for s in steps)
    for cmd in [
        "computer_engine.ci.prepare verify","computer_engine.ci.verify_workflow",
        "computer_engine.ci.prepare python","computer_engine.ci.prepare native linux",
        "computer_engine.ci.prepare native windows","computer_engine.ci.prepare native macos",
        "--test kouwen_owner_speech","--lib app_wire","--features owner-gui","--target x86_64-pc-windows-msvc",
        "-p freefall-linux --features gio-apps,pipewire","--locked --release","computer_engine.ci.glibc_check","swift build --package-path","swift test --package-path",
        "MicStreamerStopTests","DrawClientTests",
    ]: need(cmd in runs, f"missing fixture/build: {cmd}")
    # The unified owner contract must be exercised on the same prepared
    # Linux source, not just branch-local hand-patched or syntax-only builds.
    linux_steps=[s for s in steps if s.get("name")=="Linux build and same-owner memory-transport fixture"]
    need(len(linux_steps)==1 and linux_steps[0].get("if")=="runner.os == 'Linux'","native Linux scoped fixtures missing")
    linux_run=linux_steps[0].get("run","")
    for name in ("kouwen_frame_geometry","kouwen_selected_display","kouwen_native_command_clock",
                 "kouwen_release_receipt","kouwen_portal_acceptance_report","kouwen_native_inspect"):
        need("--test "+name in linux_run,f"missing unified owner software fixture: {name}")
    need("-p freefall-protocol --lib first_wire" in linux_run,"missing exact first wire V1/V2 fixture")
    speech_steps=[s for s in steps if s.get("name")=="Cross-interpreter local SSIP UNIX path fixture"]
    need(len(speech_steps)==1 and speech_steps[0].get("if")=="runner.os == 'Windows'"
         and speech_steps[0].get("run")=="python -m unittest discover -s tests -p 'test_system_voice_modules.py' -v",
         "Windows cross-interpreter SSIP regression is required before native fixtures")
    windows_steps=[s for s in steps if s.get("name")=="Windows same-owner staged MSVC native library, binary and fixture"]
    need(len(windows_steps)==1 and windows_steps[0].get("if")=="runner.os == 'Windows'",
         "exact Windows-only linked binary software fixture required")
    windows_run=windows_steps[0].get("run","")
    need('cargo +"$RUST_TOOLCHAIN" build --locked --target x86_64-pc-windows-msvc --manifest-path "$stage/computer_engine/native/windows/Cargo.toml" --features owner-gui --lib --bin kouwen-native-owner-windows' in windows_run,
         "explicit Windows native DLL and owner executable link required")
    need('python -m computer_engine.ci.windows_owner_entry "$stage/computer_engine/native/windows/target/x86_64-pc-windows-msvc/debug/kouwen-native-owner-windows.exe"' in windows_run,
         "missing actual Windows owner entry negative fixture")
    for marker in ["continue-on-error","secrets.","id-token:","pull_request","gh release","git push","upload-artifact","FREEFALL_LIVE_AX","FREEFALL_WINDOWS_E2E","KOUWEN_WINDOWS_E2E_CLIPBOARD","--live","--drive"]:
        need(marker not in text, f"forbidden trigger, credentials, publication or actual-desktop test option: {marker}")
    for line in runs.splitlines():
        if re.search(r"\bcargo\s+.*\b(test|build)\b",line):need("--locked" in line,"unlocked Cargo build/test")
    need("No real screen/Portal/keyboard/mouse/mic/hosted model use" in text,"acceptance scope missing")

def main() -> None:
    p=argparse.ArgumentParser();p.add_argument("workflow",type=Path);a=p.parse_args()
    verify(a.workflow.read_text(encoding="utf-8"))
    print("three-platform development software-fixture workflow static policy: PASS")

if __name__=="__main__": main()
