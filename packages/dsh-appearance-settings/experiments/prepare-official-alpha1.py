"""Offline verifier/unpacker for the separate official-alpha1 settings test.

Only the ten named public archives, matched to exact registry SRI and version.
No package manager, install scripts, network, installed app or user profile.
"""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile

# Public fixed-version inputs. Three generic fixture JS dependencies select
# exact compatible versions; they are not a claim of the AppImage build lock.
PINS = {
    "@deepseek-ai/cordis": ("4.2.2-alpha.3", "sSjAVubo2gqPDszt521WYtiahBV1WZ9gbm3uxukouxOjCKaJBnlOAwF0x/Q5q7tgSXjvRhKF6RWQhPJUyLMDag=="),
    "@deepseek-ai/cosmokit": ("1.10.2-alpha.3", "1TTZYYiFA+nDKH7974poZbjcih2Lp2Slih5yQLY04z2ggbGVmpq9QOw/AFUdq50LjWylLKFD3+RtZs/Vg5fHAw=="),
    "@deepseek-ai/schemastery": ("3.20.2-alpha.3", "IBVUDQsfgRWxOloiqjEIvvD8buesGJMvzxmOg2G3eNFfUBhVsQIO7zAusRS0MC8PZdznIlnwae0WUh8FKrg/dA=="),
    "@deepseek-ai/cordis-plugin-loader": ("1.2.2-alpha.3", "NzMQ/gotd4niseER7XFDES4eKBVj0l8a6nP4tYW3rHMfVT5QEvjGrU4sryDQKm2MkGgvVoLGeC/VjPQ6Cbv7Gw=="),
    "@deepseek-ai/dsh-settings": ("0.4.0-alpha.1", "3GmeXkd34/pfmxW0zYj2lSzKBdBhlf6bLqaLIZ2WzAOCId+wNy58o/reFvW/HnKe6rkymo/0NJmvNhqwYTDbwA=="),
    "@deepseek-ai/dsh-client-ui-settings": ("0.4.0-alpha.1", "dLdrCIVcvBthm58c/cFf5WH+bN18WAWqKtyyGUbtTftlY31mN4l4XuSYd4/jz3si6pAC54PVS3fp6Ca5VjP+kQ=="),
    "@deepseek-ai/dsh-client-store": ("0.4.0-alpha.1", "LNspXUXRQtXd5rAnEaa0SRnkFdsLCntdFAWhLZWD2K485u6elSPGkF7NSAQK0YzYP8innz1m9NQDtP5k/NEO8A=="),
    "zustand": ("4.5.7", "CHOUy7mu3lbD6o6LJLfllpjkzhHXSBlX8B9+qPddUsIfeF5S/UZ5q0kmCsnRqT1UHFQZchNFDDzMbQsuesHWlw=="),
    "immer": ("10.1.1", "s2MPrmjovJcoMaHtx6K11Ra7oD05NT97w1IC5zpMkT6Atjr7H8LjaDd81iIxUYpMKSRRNMJE703M1Fhr/TctHw=="),
    "yaml": ("2.8.1", "lcYcMxX2PO9XMGvAJkJ3OsNMw+/7FKes7/hgerGUYWIoWu5j/+YQqcZr5JnPZWzOsEBgMbSbiSTn/dv/69Mkpw=="),
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives",type=Path,nargs="?")
    p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--list",action="store_true")
    args=p.parse_args()
    if args.list:
        for name,(version,sri) in PINS.items():
            leaf=name.rsplit("/",1)[-1]
            print(f"{leaf}.tgz https://registry.npmjs.org/{name}/-/{leaf}-{version}.tgz sha512-{sri}")
        return
    if args.archives is None or args.output is None:p.error("archives and new output required")
    # Verify every archive before writing the new fixture.
    inputs={}
    for name,(version,sri) in PINS.items():
        source=args.archives/(name.rsplit("/",1)[-1]+".tgz")
        if source.is_symlink() or not source.is_file():raise ValueError("expected named public archive")
        with source.open("rb") as stream:raw=stream.read(1_000_001)
        if not len(raw)<=1_000_000 or base64.b64encode(hashlib.sha512(raw).digest()).decode()!=sri:
            raise ValueError("public archive hash mismatch")
        inputs[name]=raw
    args.output.mkdir(mode=0o700) # never reuse an existing output
    for name,raw in inputs.items():
        root=args.output/"node_modules"/name
        root.mkdir(parents=True)
        with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as archive:
            members=archive.getmembers()
            if sum(m.size for m in members)>5_000_000:raise ValueError("unsafe public fixture size")
            pkg=json.load(archive.extractfile("package/package.json"))
            if (pkg["name"],pkg["version"])!=(name,PINS[name][0]):raise ValueError("package identity mismatch")
            seen=set()
            for member in members:
                if member.isdir():continue
                path=PurePosixPath(member.name)
                if (not member.isfile() or path.is_absolute() or path.parts[0]!="package"
                        or len(path.parts)<2 or ".." in path.parts or path in seen):
                    raise ValueError("unsafe member")
                seen.add(path)
                target=root.joinpath(*path.parts[1:])
                target.parent.mkdir(parents=True,exist_ok=True)
                with target.open("xb") as stream:stream.write(archive.extractfile(member).read())
    # Only project-authored plugin/test code, not a copied user profile.
    source=Path(__file__).resolve().parents[1]
    candidate=args.output/"candidate";candidate.mkdir()
    for name in ("index.mjs","appearance.mjs","appearance-file.mjs","client.js"):
        shutil.copyfile(source/name,candidate/name)
    shutil.copyfile(Path(__file__).with_name("official-alpha1-settings.mjs"),args.output/"official-alpha1-settings.mjs")
    print("Verified 10 public fixture archives; no package install or app startup.")


if __name__=="__main__":main()
