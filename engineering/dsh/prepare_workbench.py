"""Prepare non-running KouWen DSH VIS workbench/plugin assets. No install or launch."""
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import zipfile

RUN_ID = 52120153548
ARTIFACT_ID = 17980339282
ZIP_BYTES = 409978587
ZIP_SHA256 = "283bd3f012070ac360b7ec6689f77720919738d31ed05e7c32d8b7be1a6cc92b"
CI_SOURCE = "5658cd03a71c9cd04973b8d6794b8ec0c8e2e52c"
UPSTREAM = "a27af8b2726eccfcbdbffc1c79b5100248bb81bc"
VIS_PATCH = "b706c4bdf35b741cc4c1401d419ee723e2796ee18428baa9e34bd9e41500c1a6"
BUILD_ID = "kouwen-rc1-vis-linux-x64-run52120153548"
PRODUCT = "0.4.0-rc.1"
AUX = {"BUILD-SOURCE.txt", "SHA256SUMS", "SHA512SUMS"}
MAX_IMAGE_BYTES = 600 * 1024 * 1024
PLUGINS = {
    "dsh-ordinary": ("@kouwen/dsh-ordinary", "0.1.0-preview.11-navigation.1.rc1.1"),
    "dsh-appearance-settings": ("@kouwen/dsh-appearance-settings", "0.1.0-preview.4-rc1.1"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path, alg):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, alg).hexdigest()


def regular(path):
    return not path.is_symlink() and path.is_file()


def check_zip(zip_path, dest, *, _zip_bytes=ZIP_BYTES, _zip_sha256=ZIP_SHA256):
    """CLI uses only module constants; test doubles may exercise tiny local archives."""
    require(regular(zip_path), "Expected ordinary artifact ZIP")
    require(zip_path.stat().st_size == _zip_bytes, "ZIP byte length mismatch")
    require(digest(zip_path, "sha256") == _zip_sha256, "ZIP SHA256 mismatch")
    with zipfile.ZipFile(zip_path) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        require(len(infos) == 4 and len(set(names)) == 4 and AUX <= set(names),
                "Expected exactly one AppImage and three unique receipt files")
        image, = set(names) - AUX
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*-unsigned\.AppImage", image),
                "Invalid unsigned AppImage filename")
        for info in infos:
            require(not info.is_dir() and info.flag_bits & 1 == 0 and
                    stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG),
                    "Non-regular or encrypted member")
            limit = MAX_IMAGE_BYTES if info.filename == image else 4096
            require(0 < info.file_size <= limit, "Unexpected uncompressed size")
        source = {}
        for line in z.read("BUILD-SOURCE.txt").decode("ascii").splitlines():
            require(line.count("=") == 1, "Malformed build receipt")
            key, value = line.split("=")
            require(key not in source, "Duplicate build field")
            source[key] = value
        require(set(source) == {"upstream", "vis_patch_sha256", "local_candidate_commit", "product", "mode"} and
                source["upstream"] == UPSTREAM and source["vis_patch_sha256"] == VIS_PATCH and
                re.fullmatch("[0-9a-f]{40}", source["local_candidate_commit"]) and
                source["product"] == PRODUCT and source["mode"] == "unsigned-local-engineering",
                "Unexpected fixed build provenance")
        hashes = {}
        for alg, chars in (("sha256", 64), ("sha512", 128)):
            raw = z.read(alg.upper() + "SUMS").decode("ascii")
            match = re.fullmatch(fr"([0-9a-f]{{{chars}}}) [ *]{re.escape(image)}\n?", raw)
            require(match, "Checksum receipt is not one exact AppImage")
            hashes[alg] = match.group(1)
        dest.mkdir(mode=0o700)
        p = dest / image
        h256, h512, count = hashlib.sha256(), hashlib.sha512(), 0
        with z.open(image) as src, p.open("xb") as out:
            while chunk := src.read(1024 * 1024):
                count += len(chunk)
                require(count <= MAX_IMAGE_BYTES, "Unexpected streamed image size")
                h256.update(chunk)
                h512.update(chunk)
                out.write(chunk)
        require(count == z.getinfo(image).file_size and
                h256.hexdigest() == hashes["sha256"] and h512.hexdigest() == hashes["sha512"],
                "Independent AppImage digest mismatch")
        p.chmod(0o755)  # installs bytes, never invokes it
        for name in sorted(AUX):
            (dest / name).write_bytes(z.read(name))
    return {
        "schema": 1, "identity": BUILD_ID, "kind": "kouwen-self-built-unsigned-dsh",
        "platform": "linux-x64", "run_id": RUN_ID, "artifact_id": ARTIFACT_ID,
        "ci_source": CI_SOURCE, "artifact_zip_bytes": _zip_bytes, "artifact_zip_sha256": _zip_sha256,
        **source, "appimage": {"path": "workbench/" + image, "bytes": count, **hashes},
        "official_appimage": False, "desktop_pet_runtime_integrated": False, "executed": False,
    }


def pack_plugins(source, dest):
    """Reuse the user's existing deterministic packers; no plugin install."""
    dest.mkdir(mode=0o700)
    rows = []
    for leaf, (name, version) in PLUGINS.items():
        root = source / "packages" / leaf
        manifest = json.loads((root / "package.json").read_text())
        require(manifest.get("name") == name and manifest.get("version") == version and
                manifest.get("engines", {}).get("dsh") == PRODUCT, "Unexpected plugin manifest")
        if leaf == "dsh-appearance-settings":
            require(manifest.get("peerDependencies", {}).get("@deepseek-ai/schemastery") == "3.21.0",
                    "Unexpected appearance peer")
        packer = root / "pack_local.py"
        require(regular(packer), "Missing existing packer")
        subprocess.run(["python3", "-B", str(packer), str(dest)], check=True)
        p = dest / f"kouwen-{leaf}-{version}.tgz"
        require(regular(p), "Missing expected plugin archive")
        with tarfile.open(p, "r:gz") as t:
            members = t.getmembers()
            require(all(m.isfile() and m.name.startswith("package/") and
                        len(m.name.split("/")) == 2 and m.name.split("/")[1] not in ("", ".", "..")
                        for m in members) and len({m.name for m in members}) == len(members),
                    "Unexpected plugin archive entries")
            packaged = json.load(t.extractfile("package/package.json"))
            require(packaged == manifest, "Packaged manifest mismatch")
        rows.append({"path": "plugins/" + p.name, "package": name, "version": version,
                     "bytes": p.stat().st_size, "sha256": digest(p, "sha256"), "sha512": digest(p, "sha512")})
    require(len(list(dest.iterdir())) == len(PLUGINS), "Unexpected extra plugin archives")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-zip", type=pathlib.Path, required=True)
    parser.add_argument("--plugin-source", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    output = args.output.absolute()
    require(not output.exists() and not output.is_symlink() and output.parent.is_dir() and
            output.parent.resolve() == output.parent, "Use fresh, ordinary output path")
    source = args.plugin_source.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".dsh-prep-") as t:
        staging = pathlib.Path(t) / "stage"
        staging.mkdir(mode=0o700)
        lock = check_zip(args.artifact_zip, staging / "workbench")
        lock["plugins"] = pack_plugins(source, staging / "plugins")
        (staging / "candidate-manifest.json").write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")
        (staging / "INSTALL-README.txt").write_text(
            "KouWen DSH rc.1 VIS unsigned workbench + two plugins preparation.\n"
            "No installed application, account, microphone, screen or input was opened.\n"
            "A later authorized installer can copy these files to a fresh versioned directory, "
            "e.g. ~/.local/share/kouwen/" + BUILD_ID + "/.\n"
            "Initialize this exact DSH Desktop profile once and normally exit; configure "
            "a model through its own UI. Use this build's bundled rc.1 CLI and same DSH_HOME/XDG "
            "for official profile plugin add --offline --ignore-scripts. Do not create another profile.\n"
            "This is not the upstream AppImage and must never pass under its official SHA. "
            "The paired launcher and final Horizon runtime are not included or approved by this artifact.\n"
        )
        os.rename(staging, output)
    print(json.dumps(lock, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
