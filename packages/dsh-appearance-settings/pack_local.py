"""Deterministic local npm-style archive. No install, publish or network."""
from pathlib import Path
import argparse,gzip,hashlib,io,json,tarfile

def main():
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--official-alpha2-candidate",action="store_true",
        help="Explicit separate alpha.2 software compatibility candidate; never install or replace alpha.1 automatically")
    a=p.parse_args();root=Path(__file__).resolve().parent
    m=json.loads((root/"package.json").read_text())
    if a.official_alpha2_candidate:
        # The exact same appearance plugin and original CAS/readback behavior
        # were exercised against separately pinned official alpha.2 packages.
        # Change only the candidate manifest, not alpha.1 source/default bytes.
        if (m["version"],m["engines"]["dsh"],m["peerDependencies"]["@deepseek-ai/schemastery"]) != (
                "0.1.0-preview.3","0.4.0-alpha.1","3.20.2-alpha.3"):
            raise ValueError("unexpected alpha.1 release manifest")
        m["version"]="0.1.0-preview.4"
        m["engines"]["dsh"]="0.4.0-alpha.2"
        m["peerDependencies"]["@deepseek-ai/schemastery"]="3.20.2-alpha.4"
    names=["package.json",*m["files"]]
    a.output.mkdir(parents=True,exist_ok=True)
    out=a.output/("kouwen-dsh-appearance-settings-"+m["version"]+".tgz")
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
                    raw=(b"# Official alpha.2 appearance compatibility candidate\n\n"
                         b"This local archive is preview.4; it requires exactly DSH 0.4.0-alpha.2 "
                         b"and Schemastery 3.20.2-alpha.4. The same four appearance settings, "
                         b"official Settings/ConfigForms CAS and native readback were tested "
                         b"against pinned published modules. Actual installed Desktop/GUI "
                         b"acceptance remains pending. Do not replace the existing alpha.1 "
                         b"installation or profile automatically. Before rollback choose the "
                         b"original preview.3 archive for alpha.1. The alpha.1 instructions "
                         b"below are historical reference, not commands for this candidate.\n\n"+raw)
            member=tarfile.TarInfo("package/"+name)
            member.size=len(raw);member.mode=0o644;member.uid=member.gid=0;member.mtime=0
            t.addfile(member,io.BytesIO(raw))
    print(out.name,hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=="__main__":main()
