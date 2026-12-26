"""Extract only the exact shipped alpha.2 CommandRuntime test dependency closure.

Input is the static app.asar from the already verified public official artifact.
No App startup, profile, installer or external request. Output a new temporary
directory, with verified module JS/manifest files and pins for the native
command software fixture. Keep original speech/wire extractor unchanged.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import struct

from desktop.qa.prepare_official_alpha2_modules import ASAR_SIZE, ASAR_SHA256, BUILD

LOCK = Path(__file__).resolve().parents[2] / "packages/dsh-memory-commands/test/official-alpha2-artifact-lock.json"


def prepare(asar, output):
    if not asar.is_absolute() or asar.resolve(strict=True) != asar or not output.is_absolute() or output.exists() or output.parent.resolve(strict=True) != output.parent:
        raise ValueError("exact public input and new private output required")
    lock = json.loads(LOCK.read_text())
    assert (lock["asarSize"], lock["asarSha256"], lock["desktopBuild"]) == (ASAR_SIZE, ASAR_SHA256, BUILD)
    wanted = lock["commandRuntimePackages"]
    before = asar.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size != ASAR_SIZE:
        raise ValueError("wrong ASAR file")
    files = []
    total = 0
    with os.fdopen(os.open(asar, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as source:
        actual = os.fstat(source.fileno())
        if (actual.st_dev, actual.st_ino, actual.st_size) != (before.st_dev, before.st_ino, ASAR_SIZE) or hashlib.file_digest(source, "sha256").hexdigest() != ASAR_SHA256:
            raise ValueError("wrong complete public ASAR digest")
        source.seek(0)
        a, b, c, j = struct.unpack("<IIII", source.read(16))
        if a != 4 or b != c + 4 or not 4 <= c - j <= 7 or j >= 10_000_000:
            raise ValueError("unexpected ASAR format")
        header = json.loads(source.read(j))
        base = 8 + b

        def node(key):
            entry = header
            for part in key.split("/"):
                entry = entry["files"][part]
            return entry

        def read(entry):
            size, offset = entry["size"], int(entry["offset"])
            if entry.get("unpacked") or "link" in entry or not 0 <= offset or not 0 <= size <= 4_000_000 or base + offset + size > ASAR_SIZE:
                raise ValueError("unexpected ASAR member")
            source.seek(base + offset)
            value = source.read(size)
            i = entry["integrity"]
            if len(value) != size or i["algorithm"] != "SHA256" or hashlib.sha256(value).hexdigest() != i["hash"]:
                raise ValueError("invalid public module integrity")
            return value

        manifest = json.loads(read(node("package.json")))
        if (manifest["name"], manifest["version"], manifest["dshBuildCommit"], manifest["dshBuildDirty"]) != (
                "@deepseek-ai/dsh-desktop", "0.4.0-alpha.2", BUILD, False):
            raise ValueError("wrong official build")

        def walk(entry, relative, name):
            nonlocal total
            if "files" in entry:
                for key, child in entry["files"].items():
                    if key in (".", "..") or "/" in key or "\\" in key:
                        raise ValueError("unexpected member")
                    walk(child, relative / key, name)
                return
            if relative.name != "package.json" and relative.suffix not in (".js", ".mjs", ".cjs", ".json"):
                return
            if len(relative.parts) > 1 and relative.parts[0] in ("src", "test", "tests", "locale"):
                return
            if entry.get("unpacked") or "link" in entry:
                return
            data = read(entry)
            total += len(data)
            if total > 12_000_000:
                raise ValueError("fixture exceeds fixed artifact bound")
            files.append((Path(name) / relative, data))

        for name, pin in wanted.items():
            root = "dsh/node_modules/" + name
            p = json.loads(read(node(root + "/package.json")))
            if (p["name"], p["version"]) != (name, pin["version"]) or p.get("main") != "lib/index.js":
                raise ValueError("wrong official package")
            if hashlib.sha256(read(node(root + "/lib/index.js"))).hexdigest() != pin["sha256"]:
                raise ValueError("wrong actual main module")
            walk(node(root), Path("."), name)
    output.mkdir(mode=0o700)
    for relative, data in files:
        dest = output / "node_modules" / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(data)
    (output / "pins.json").write_text(json.dumps(wanted, indent=2) + "\n")
    print(json.dumps({"verifiedOfficialAlpha2": True, "packages": len(wanted), "files": len(files), "external": 0}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app_asar", type=Path)
    parser.add_argument("new_fixture_directory", type=Path)
    args = parser.parse_args()
    prepare(args.app_asar, args.new_fixture_directory)
