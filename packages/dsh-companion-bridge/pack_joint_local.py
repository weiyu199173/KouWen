"""Explicit local archive of the separate joint carrier, no install/network."""
import argparse,gzip,hashlib,io,json,tarfile
from pathlib import Path

MANIFEST={
    "name":"@kouwen/dsh-joint-batch","version":"0.0.1-preview.2",
    "description":"Explicit original P7 text/voice and optional local memory batch in the same official Desktop",
    "type":"module","license":"MIT","engines":{"dsh":"0.4.0-alpha.1"},
    "exports":{".":"./joint-carrier.mjs","./cordis.patch.yml":"./cordis.patch.yml"},
    "files":["joint-carrier.mjs","contract.mjs","cordis.patch.yml","README.md","LICENSE"],
    "dsh":{"bundle":{"patch":"./cordis.patch.yml","platforms":["linux"]}}
}
PATCH="""# Separate candidate; original P7 preset/bundle remains selected.
- insert:
    - id: kouwen-joint-companion
      name: '@kouwen/dsh-joint-batch'
      config: {}
"""
README="""# Joint P7 batch carrier, local compatibility candidate

Requires the already selected, exact original P7 preview.7 package in the
same official Desktop 0.4.0-alpha.1. Does not create another workbench,
install a model or change the original preset. Normal Desktop launches without
all new private authenticated pairing fields are no-ops. A separate explicit
native joint launcher and scope are required. The optional explicit memory round
requires the exact loaded original owner-gated memory-commands preview.3 and
same chosen original private archive; it adds no model or old-memory access. Actual complete official
App/Unix/GUI/real-task verification remains pending. No automatic install.
"""

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("output",type=Path);a=p.parse_args()
    root=Path(__file__).resolve().parent
    old=json.loads((root/"package.json").read_text())
    if old["name"]!="@kouwen/dsh-companion-bridge" or old["version"]!="0.1.0-preview.7" or old["engines"]!={"dsh":"0.4.0-alpha.1"}:
        raise ValueError("requires original exact P7 version")
    a.output.mkdir(parents=True,exist_ok=True)
    out=a.output/"kouwen-dsh-joint-batch-0.0.1-preview.2.tgz"
    content={
        "package.json":(json.dumps(MANIFEST,ensure_ascii=False,indent=2)+"\n").encode(),
        "cordis.patch.yml":PATCH.encode(),"README.md":README.encode()
    }
    for name in ("joint-carrier.mjs","contract.mjs","LICENSE"):
        f=root/name
        if not f.is_file() or f.is_symlink():raise ValueError("unexpected source file")
        content[name]=f.read_bytes()
    assert set(content)==set(["package.json",*MANIFEST["files"]])
    with out.open("xb") as stream,gzip.GzipFile(filename="",mode="wb",fileobj=stream,mtime=0) as z,tarfile.open(fileobj=z,mode="w",format=tarfile.USTAR_FORMAT) as archive:
        for name,data in sorted(content.items()):
            member=tarfile.TarInfo("package/"+name);member.size=len(data);member.mode=0o644
            member.uid=member.gid=0;member.mtime=0;archive.addfile(member,io.BytesIO(data))
    print(out.name,hashlib.sha256(out.read_bytes()).hexdigest())
