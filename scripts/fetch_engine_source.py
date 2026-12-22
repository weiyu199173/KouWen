#!/usr/bin/env python3
"""Acquire the exact build-time engine source; never runs during app startup."""
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

commit = "15f00d21603db490f0a563b12e85080ae44a91d6"
digest = "1fca3cc943cbf0d30880f05b260a131850fab5827b3d1e35d36ceb493f0aa9fb"
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=False)
with tempfile.TemporaryDirectory() as temp:
    archive = Path(temp)/"upstream.tar.gz"
    with urlopen("https://codeload.github.com/ggml-org/llama.cpp/tar.gz/"+commit, timeout=45) as src, archive.open("wb") as dest:
        shutil.copyfileobj(src,dest)
    with archive.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=digest:
            raise ValueError("upstream source checksum mismatch")
    shutil.unpack_archive(archive, temp, filter="data")
    unpacked=Path(temp)/("llama.cpp-"+commit)
    for item in unpacked.iterdir(): shutil.move(item, out/item.name)
print("Verified upstream:",commit)
