"""Deterministic local npm-style archive. No install, publish or network."""
from pathlib import Path
import argparse,gzip,hashlib,io,json,tarfile

def main():
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--official-alpha2-candidate",action="store_true",
        help="Explicit locked alpha.2 software candidate; same deterministic local archive, no installation")
    p.add_argument("--official-rc1-candidate",action="store_true",
        help="Build the separately versioned exact 0.4.0-rc.1 package; no install or runtime waiver")
    a=p.parse_args();root=Path(__file__).resolve().parent
    if not a.official_rc1_candidate or a.official_alpha2_candidate:p.error("Explicit RC1 candidate required; use the previous exact archive for rollback")
    m=json.loads((root/"package.json").read_text())
    if (m.get("version"),m.get("engines"),m.get("peerDependencies"))!=("0.1.0-preview.7-rc1.1",{"dsh":"0.4.0-rc.1"},{"@deepseek-ai/schemastery":"3.21.0"}):
        raise ValueError("unexpected exact RC1 system speech settings manifest")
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
