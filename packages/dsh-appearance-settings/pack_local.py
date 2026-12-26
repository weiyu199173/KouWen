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
    if a.official_alpha2_candidate and a.official_rc1_candidate:p.error("Choose one exact official version")
    m=json.loads((root/"package.json").read_text())
    # This source is now an explicit alpha.2 candidate. Existing flag is
    # accepted as the same local pack operation, not a manifest substitution.
    if (m["version"],m["engines"]["dsh"],m["peerDependencies"]["@deepseek-ai/schemastery"]) != (
            "0.1.0-preview.5","0.4.0-alpha.2","3.20.2-alpha.4"):
        raise ValueError("unexpected locked alpha.2 release manifest")
    # The historic manifest stays the exact alpha2 archive. RC1 gets a
    # distinct package identity and exact engine declaration, never a range.
    if (m.get("version"),m.get("engines"))!=('0.1.0-preview.5',{"dsh":"0.4.0-alpha.2"}):
        raise ValueError("unexpected original official release manifest")
    candidate_manifest=None
    if a.official_rc1_candidate:
        m["version"]='0.1.0-preview.6-rc1.1';m["engines"]={"dsh":"0.4.0-rc.1"}
        if m.get("peerDependencies")!={"@deepseek-ai/schemastery":"3.20.2-alpha.4"}:raise ValueError("unexpected alpha2 schema peer")
        m["peerDependencies"]={"@deepseek-ai/schemastery":"3.21.0"}
        candidate_manifest=(json.dumps(m,ensure_ascii=False,indent=2)+"\n").encode("utf-8")
    names=["package.json",*m["files"]]
    a.output.mkdir(parents=True,exist_ok=True)
    out=a.output/("kouwen-dsh-appearance-settings-"+m["version"]+".tgz")
    if out.exists():raise SystemExit("Output already exists")
    with out.open("xb") as f,gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as z,tarfile.open(fileobj=z,mode="w",format=tarfile.USTAR_FORMAT) as t:
        for name in sorted(names):
            path=root/name
            if not path.is_file() or path.is_symlink() or "/" in name:raise ValueError("Unexpected package file")
            raw=candidate_manifest if name=="package.json" and candidate_manifest is not None else path.read_bytes()
            member=tarfile.TarInfo("package/"+name)
            member.size=len(raw);member.mode=0o644;member.uid=member.gid=0;member.mtime=0
            t.addfile(member,io.BytesIO(raw))
    print(out.name,hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=="__main__":main()
