"""Static candidate ABI inspection; never executes the ELF or changes its loader."""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
from .glibc_check import check as check_glibc

SYMBOL = re.compile(
    r"^\s*\d+:\s+[\da-f]+\s+\d+\s+\S+\s+(GLOBAL|WEAK)\s+"
    r"(DEFAULT|PROTECTED)\s+(\S+)\s+(\S+)$"
)
# Optional version-index suffix from readelf e.g. symbol@GLIBC_2.2.5 (2).
VERSION_INDEX = re.compile(r"\s+\(\d+\)$")

def pw_symbols(output: str, *, undefined: bool) -> set[str]:
    names = set()
    for line in output.splitlines():
        m = SYMBOL.match(VERSION_INDEX.sub("", line))
        if not m or (m.group(3) == "UND") != undefined:
            continue
        name = m.group(4)
        if name.startswith(("pw_", "spa_")):
            names.add(name)
    return names

def readelf(path: Path, flag: str) -> str:
    return subprocess.check_output(["readelf", "--wide", flag, str(path)], text=True)

def verify(candidate: Path, runtime: Path) -> tuple[set[str], set[str]]:
    for p in (candidate, runtime):
        with p.open("rb") as f:
            if f.read(4) != b"\x7fELF":
                raise ValueError(f"Not ELF: {p.name}")
        if "Advanced Micro Devices X86-64" not in readelf(p, "--file-header"):
            raise ValueError(f"Not expected x86-64 architecture: {p.name}")
    if "Shared library: [libpipewire-0.3.so.0]" not in readelf(candidate, "--dynamic"):
        raise ValueError("Candidate does not dynamically link the expected PipeWire SONAME")
    if "Library soname: [libpipewire-0.3.so.0]" not in readelf(runtime, "--dynamic"):
        raise ValueError("Runtime is not the expected PipeWire SONAME")
    required = pw_symbols(readelf(candidate, "--dyn-syms"), undefined=True)
    supplied = pw_symbols(readelf(runtime, "--dyn-syms"), undefined=False)
    if not required or not supplied:
        raise ValueError("Missing PipeWire symbol evidence")
    # PipeWire names are presently unversioned; do not strip future versions
    # and accidentally treat a different export-version ABI as compatible.
    if any("@" in name for name in required | supplied):
        raise ValueError("Unexpected symbol versions require version-aware inspection")
    missing = required - supplied
    print(f"PipeWire linked symbols: {len(required)}, matching exports: {len(required)-len(missing)}, missing: {len(missing)}")
    print(f"Runtime: {runtime.name}, sha256={hashlib.sha256(runtime.read_bytes()).hexdigest()}")
    for name in sorted(missing):
        print(f"Missing: {name}")
    return required, missing

def main():
    p = argparse.ArgumentParser()
    p.add_argument("candidate", type=Path); p.add_argument("runtime", type=Path)
    args = p.parse_args()
    _, missing = verify(args.candidate, args.runtime)
    check_glibc(args.candidate)
    if missing:
        raise SystemExit(1)
    print("Static symbol and GLIBC requirements passed; actual Ubuntu loading and desktop execution remain unverified.")

if __name__ == "__main__":
    main()
