"""Deterministic local npm-style archive. No install, publish or network."""
from pathlib import Path
import argparse,gzip,hashlib,io,json,tarfile

def main():
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--official-alpha2-candidate",action="store_true",
        help="Explicit locked alpha.2 software candidate; same deterministic local archive, no installation")
    a=p.parse_args();root=Path(__file__).resolve().parent
    m=json.loads((root/"package.json").read_text())
    # This source is now an explicit alpha.2 candidate. Existing flag is
    # accepted as the same local pack operation, not a manifest substitution.
    if (m["version"],m["engines"]["dsh"],m["peerDependencies"]["@deepseek-ai/schemastery"]) != (
            "0.1.0-preview.5","0.4.0-alpha.2","3.20.2-alpha.4"):
        raise ValueError("unexpected locked alpha.2 release manifest")
    names=["package.json",*m["files"]]
    a.output.mkdir(parents=True,exist_ok=True)
    out=a.output/("kouwen-dsh-appearance-settings-"+m["version"]+".tgz")
    if out.exists():raise SystemExit("Output already exists")
    with out.open("xb") as f,gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as z,tarfile.open(fileobj=z,mode="w",format=tarfile.USTAR_FORMAT) as t:
        for name in sorted(names):
            path=root/name
            if not path.is_file() or path.is_symlink() or "/" in name:raise ValueError("Unexpected package file")
            raw=path.read_bytes()
            member=tarfile.TarInfo("package/"+name)
            member.size=len(raw);member.mode=0o644;member.uid=member.gid=0;member.mtime=0
            t.addfile(member,io.BytesIO(raw))
    print(out.name,hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=="__main__":main()
