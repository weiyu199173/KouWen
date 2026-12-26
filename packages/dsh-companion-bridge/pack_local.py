"""Deterministic local npm-style archive. No install, publish or network."""
from pathlib import Path
import argparse,gzip,hashlib,io,json,tarfile

def main():
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--official-alpha2-candidate",action="store_true",
        help="Explicit separate alpha.2 P7 compatibility package; real Desktop pairing is not yet enabled")
    a=p.parse_args();root=Path(__file__).resolve().parent
    m=json.loads((root/"package.json").read_text())
    if a.official_alpha2_candidate:
        if (m["version"],m["engines"]["dsh"])!=("0.1.0-preview.7","0.4.0-alpha.1"):
            raise ValueError("unexpected alpha.1 release manifest")
        # Preserve the exact original alpha.1/P7 installable archive.
        # Alpha.2 shipped ASR provider code and apply fingerprint match it;
        # separate runtime admission remains a prerequisite, not a new scope.
        m["version"]="0.1.0-preview.7.alpha2.1"
        m["engines"]["dsh"]="0.4.0-alpha.2"
    names=["package.json",*m["files"]]
    a.output.mkdir(parents=True,exist_ok=True)
    out=a.output/("kouwen-dsh-companion-bridge-"+m["version"]+".tgz")
    if out.exists():raise SystemExit("Output already exists")
    with out.open("xb") as f,gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as z,tarfile.open(fileobj=z,mode="w",format=tarfile.USTAR_FORMAT) as t:
        for name in sorted(names):
            path=root/name
            if not path.is_file() or path.is_symlink() or "/" in name:raise ValueError("Unexpected package file")
            raw=path.read_bytes()
            if a.official_alpha2_candidate:
                if name=="package.json":
                    raw=(json.dumps(m,ensure_ascii=False,indent=2)+"\n").encode()
                elif name=="README.md":
                    raw=(b"# Official alpha.2 P7 compatibility candidate\n\n"
                         b"This local archive requires exactly DSH 0.4.0-alpha.2. "
                         b"It uses the original P7 one-shot text/voice contract, with the same "
                         b"ASR provider fingerprint. It is not an enabled real Desktop launch: "
                         b"the native launcher permits alpha.2 offline verification only. "
                         b"Do not replace an installed alpha.1 profile/package automatically; "
                         b"return to the original preview.7 archive for alpha.1. The alpha.1 "
                         b"instructions below are historical reference, not alpha.2 launch approval.\n\n"+raw)
            member=tarfile.TarInfo("package/"+name)
            member.size=len(raw);member.mode=0o644;member.uid=member.gid=0;member.mtime=0
            t.addfile(member,io.BytesIO(raw))
    print(out.name,hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=="__main__":main()
