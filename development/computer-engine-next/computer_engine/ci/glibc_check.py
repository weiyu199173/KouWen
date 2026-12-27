"""Verify the actual development ELF's GLIBC version requirements, not ldd host version."""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
import re
import subprocess

CEILING = (2, 39)
def required_glibc(output: str) -> tuple[int, ...]:
    # Restrict to the ELF version *needs* section, not definitions.
    needs = output.partition("Version needs section ")[2]
    if not needs:
        raise ValueError("missing ELF version needs")
    names = re.findall(r"\bName:\s+(GLIBC_[^\s]+)", needs)
    if not names:
        raise ValueError("missing GLIBC requirements")
    versions = []
    for name in names:
        if name == "GLIBC_ABI_DT_RELR":
            # The upstream AppImage check observes the version need even
            # when there is no symbol: packed dynamic relocations require 2.36.
            version = (2, 36)
        elif re.fullmatch(r"GLIBC_\d+\.\d+(?:\.\d+)*", name):
            version = tuple(map(int, name.removeprefix("GLIBC_").split(".")))
        else:
            raise ValueError(f"unrecognized GLIBC requirement {name}")
        if version + (0,) * max(0, 3-len(version)) > CEILING + (0,):
            raise ValueError(f"GLIBC requirement exceeds 2.39: {name}")
        versions.append(version)
    return max(versions)

def check(binary: Path) -> None:
    with binary.open("rb") as f:
        if f.read(4) != b"\x7fELF":
            raise ValueError("not an ELF binary")
    output = subprocess.check_output(["readelf","--wide","--version-info",str(binary)], text=True)
    version = ".".join(map(str,required_glibc(output)))
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    print(f"development ELF: {binary.name}, GLIBC max={version}, bytes={binary.stat().st_size}, sha256={digest}")

def main():
    p=argparse.ArgumentParser();p.add_argument("binary",type=Path);check(p.parse_args().binary)
if __name__=="__main__": main()
