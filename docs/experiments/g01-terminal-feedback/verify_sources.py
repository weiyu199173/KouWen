"""Check exact exported product sources and the isolated candidate; does not run them."""
from hashlib import sha1
from pathlib import Path
import stat

ROOT = Path(__file__).absolute().parent
EXPECTED_COUNT = 40
CANDIDATE = "c63c958f9c9605b29c2898444470839887d9b1a4"

def raw_regular(path):
    for p in (path, *path.parents):
        if p.is_symlink():
            raise ValueError(f"symlink not allowed: {p}")
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError(f"regular file expected: {path}")
    return path.read_bytes()

def git_blob(raw):
    return sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()

def main():
    lines=raw_regular(ROOT/"source-blobs.txt").decode().splitlines()
    pins={}
    for line in lines:
        sha,name=line.split("  ",1)
        p=Path(name)
        if name in pins or p.is_absolute() or ".." in p.parts:
            raise ValueError(f"duplicate or invalid pin path: {name}")
        pins[name]=sha
    actual={str(p.relative_to(ROOT/"source")) for p in (ROOT/"source").rglob("*") if not p.is_dir()}
    if len(pins)!=EXPECTED_COUNT or actual!=set(pins):
        raise ValueError("wrong pinned source inventory")
    for name,sha in pins.items():
        if git_blob(raw_regular(ROOT/"source"/name))!=sha:
            raise ValueError(f"wrong source blob: {name}")
    if git_blob(raw_regular(ROOT/"candidate/desktop/pet/web/order-demo.js"))!=CANDIDATE:
        raise ValueError("wrong candidate blob")
    print(f"verified {len(pins)} pinned main inputs and one candidate")

if __name__=="__main__":
    main()
