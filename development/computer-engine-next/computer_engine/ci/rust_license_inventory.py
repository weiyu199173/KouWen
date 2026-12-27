"""Prepare a private notice tree from exact Cargo metadata and verified crate archives.

No source distribution or runtime binaries. Cookie-factory's exact upstream
MIT notice is a supplied file from its crate VCS commit, checked independently.
"""
from __future__ import annotations
import argparse, hashlib, json, re, tarfile, tomllib
from pathlib import Path, PurePosixPath

NOTICE = re.compile(r"(?i)^(?:licen[cs]e|copying|notice|unlicense|copyright|authors)(?:[._-].*|$)")
COOKIE_COMMIT = "d36b805dbd7dd65f2df947235c5bcc573afe2c76"
COOKIE_BLOB = "d9e66dc90589bbf32cdf66d1431c03434d65bdf3"
def sha(b): return hashlib.sha256(b).hexdigest()
def main():
    p=argparse.ArgumentParser()
    for arg in ("metadata","lock","registry_cache","freefall_license","cookie_license","rust_toolchain_docs","dest"):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    doc=json.loads(a.metadata.read_text()); nodes={x["id"]:x for x in doc["resolve"]["nodes"]}
    pkgs={x["id"]:x for x in doc["packages"]}; root=doc["resolve"]["root"]
    assert pkgs[root]["name"]=="freefall-linux"
    assert {"gio-apps","pipewire"} <= set(nodes[root]["features"])
    lock=tomllib.loads(a.lock.read_text())
    locked={(x["name"],x["version"],x.get("source")):x for x in lock["package"]}
    def closure(kinds):
        seen=set()
        def walk(uid):
            if uid in seen:return
            seen.add(uid)
            for d in nodes[uid]["deps"]:
                if any((x["kind"] or "normal") in kinds for x in d["dep_kinds"]):walk(d["pkg"])
        walk(root)
        return seen
    runtime=closure({"normal"})
    total=closure({"normal","build"})
    dest=a.dest
    if dest.exists():raise FileExistsError(dest)
    dest.mkdir(parents=True)
    def put(rel,data,files):
        rel=PurePosixPath(rel)
        assert not rel.is_absolute() and ".." not in rel.parts
        target=dest.joinpath(*rel.parts); target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
        files.append({"path":str(rel),"sha256":sha(data),"size":len(data)})
    rows=[]; all_notice_files=[]
    cookie=a.cookie_license.read_bytes()
    assert hashlib.sha1(f"blob {len(cookie)}\0".encode()+cookie).hexdigest()==COOKIE_BLOB
    freefall=a.freefall_license.read_bytes()
    assert sha(freefall)=="88609e5af51d7179633b2f967375596b4d99dc9f3c58d713d3be57b23ba9d9ad"
    put("notices/freefall-0.3.1/LICENSE",freefall,all_notice_files)
    for uid in sorted(total,key=lambda x:(pkgs[x]["name"],pkgs[x]["version"])):
        x=pkgs[uid]; name,ver,source=x["name"],x["version"],x["source"]
        entry=locked[(name,ver,source)]; files=[]
        row={"name":name,"version":ver,"source":source or "Freefall staged workspace",
             "license_expression":x["license"],"normal_dependency_closure":uid in runtime,
             "note":"May be a build-time proc macro; closure membership is not proof of static linkage.",
             "features":sorted(nodes[uid]["features"]),"notices":files}
        if source:
            assert source.startswith("registry+")
            slug=f"{name}-{ver}"
            arc=a.registry_cache/(slug+".crate")
            actual=sha(arc.read_bytes()); assert actual==entry["checksum"],slug
            row["cargo_lock_checksum_sha256"]=actual
            with tarfile.open(arc,"r:gz") as t:
                members={}
                for f in t:
                    if not f.isfile():continue
                    parts=PurePosixPath(f.name).parts
                    assert parts[0]==slug and ".." not in parts
                    rel=PurePosixPath(*parts[1:])
                    members[str(rel)]=f
                for rel,f in sorted(members.items()):
                    if NOTICE.match(PurePosixPath(rel).name) or rel==x.get("license_file"):
                        put(f"notices/crates/{slug}/{rel}",t.extractfile(f).read(),files)
                if name=="jpeg-encoder" and ver=="0.6.1":
                    d=t.extractfile(members["src/fdct.rs"]).read()
                    delim=b" * This file contains a slower but more accurate integer implementation of the"
                    assert d.count(delim)==1 and d.startswith(b"/*")
                    # Preserve only exact embedded license/comment text, not software code.
                    put(f"notices/crates/{slug}/IJG-LICENSE-PREAMBLE.txt",d.split(delim)[0],files)
                    d=t.extractfile(members["src/avx2/fdct.rs"]).read()
                    assert d.startswith(b"/*") and b"*/" in d
                    put(f"notices/crates/{slug}/IJG-AVX2-COPYRIGHT.txt",d.split(b"*/")[0]+b"*/\n",files)
                if name=="cookie-factory" and ver=="0.3.3":
                    vcs=json.loads(t.extractfile(members[".cargo_vcs_info.json"]).read())
                    assert vcs["git"]["sha1"]==COOKIE_COMMIT
                    assert not files,"Check published notice before using upstream fallback"
                    put(f"notices/crates/{slug}/MIT-from-exact-vcs-commit.txt",cookie,files)
                    row["notice_provenance"]={"repo":"rust-bakery/cookie-factory","commit":COOKIE_COMMIT,
                        "path":"LICENSES/MIT.txt","git_blob_sha1":COOKIE_BLOB}
            assert files,slug
        else:
            assert name.startswith("freefall-") and ver=="0.3.1"
            files.extend(x for x in all_notice_files if x["path"]=="notices/freefall-0.3.1/LICENSE")
            row["source_commit"]="9c899c04a16f013cac4e5ec325580dcf4c4253e4"
        rows.append(row)
        if source:all_notice_files.extend(files)
    rust_docs=a.rust_toolchain_docs
    put("notices/rust-1.98.1/COPYRIGHT-library.html",(rust_docs/"COPYRIGHT-library.html").read_bytes(),all_notice_files)
    for f in sorted((rust_docs/"licenses").glob("*.txt")):
        put(f"notices/rust-1.98.1/licenses/{f.name}",f.read_bytes(),all_notice_files)
    notice="""KouWen computer engine Linux development candidate — Third-party notices

This software is based in part on the work of the Independent JPEG Group.

See the accompanying crate-specific notices and SBOM/manifest. Freefall is
MIT-licensed and the five staged workspace crate notices refer to its original
repository license. Rust standard library copyright and license texts are
included. The Cargo normal/build dependency closure is conservative; listed
build dependencies and proc macros do not necessarily link into the ELF.
System GIO/GLib/GObject, PipeWire, GCC runtime and glibc are dynamically linked,
not bundled or replaced by this notice tree. Python wheels retain the original
dist-info notices separately. No public binary release, installer signing or
real-user desktop acceptance is implied.
"""
    put("NOTICE.txt",notice.encode(),all_notice_files)
    manifest={"schema":1,"artifact":"freefall-linux development binary","target":"x86_64-unknown-linux-gnu",
        "features":["gio-apps","pipewire"],"cargo_lock_sha256":sha(a.lock.read_bytes()),
        "rust_toolchain":"1.98.1-x86_64-unknown-linux-gnu",
        "root_pkg":"freefall-linux@0.3.1","normal_closure_count":len(runtime),
        "normal_build_closure_count":len(total),"packages":rows,"notice_files":all_notice_files}
    (dest/"rust-license-manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    sbom={"bomFormat":"CycloneDX","specVersion":"1.5","version":1,
        "metadata":{"component":{"type":"application","name":"freefall-linux","version":"0.3.1"}},
        "components":[{"type":"library","name":x["name"],"version":x["version"],
            "purl":f"pkg:cargo/{x['name']}@{x['version']}",
            "licenses":[{"expression":x["license_expression"]}]} for x in rows],
        "properties":[{"name":"kouwen:scope","value":"conservative exact Cargo Linux normal/build closure; not linked-code proof"},
            {"name":"kouwen:cargo-lock-sha256","value":manifest["cargo_lock_sha256"]}]}
    # Normalize legacy Cargo slash notation in SPDX expressions.
    for x in sbom["components"]:
        expr=x["licenses"][0]["expression"]
        x["licenses"][0]["expression"]=expr.replace("Apache-2.0/MIT","Apache-2.0 OR MIT").replace("MIT/Apache-2.0","MIT OR Apache-2.0")
    (dest/"rust-sbom.cdx.json").write_text(json.dumps(sbom,ensure_ascii=False,indent=2)+"\n")
    shutil_path=dest/"Cargo.lock";shutil_path.write_bytes(a.lock.read_bytes())
    print(f"normal closure {len(runtime)}; normal/build closure {len(total)}; verified registry archives {sum(x.get('cargo_lock_checksum_sha256') is not None for x in rows)}")
    print(f"notice files {len(all_notice_files)}; Cargo.lock SHA256 {manifest['cargo_lock_sha256']}")
    print(dest)
if __name__=="__main__":main()
