"""Build the exact existing official memory bundle tar locally; no install/network."""
import argparse,gzip,hashlib,io,json,tarfile
from pathlib import Path

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("output",type=Path);a=p.parse_args()
    root=Path(__file__).resolve().parent
    m=json.loads((root/"package.json").read_bytes())
    allowed={"package.json","index.mjs","natural-tool.mjs","owner-connector.mjs","owner-memory-socket.mjs","cordis.patch.yml","README.md","LICENSE"}
    if m["name"]!="@kouwen/dsh-memory-commands" or m["version"]!="0.1.0-preview.3" or set(m["files"])|{"package.json"}!=allowed:
        raise ValueError("exact reviewed memory bundle required")
    a.output.mkdir(parents=True,exist_ok=True);out=a.output/"kouwen-dsh-memory-commands-0.1.0-preview.3.tgz"
    with out.open("xb") as stream,gzip.GzipFile(filename="",mode="wb",fileobj=stream,mtime=0) as z,tarfile.open(fileobj=z,mode="w",format=tarfile.USTAR_FORMAT) as archive:
        for name in sorted(allowed):
            f=root/name
            if not f.is_file() or f.is_symlink():raise ValueError("unexpected package member")
            data=f.read_bytes();member=tarfile.TarInfo("package/"+name);member.size=len(data);member.mode=0o644;member.uid=member.gid=0;member.mtime=0
            archive.addfile(member,io.BytesIO(data))
    print(out.name,hashlib.sha256(out.read_bytes()).hexdigest())
