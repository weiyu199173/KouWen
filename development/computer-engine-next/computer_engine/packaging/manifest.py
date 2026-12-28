"""Offline package candidate check. Never installs or accesses a desktop."""
from __future__ import annotations
import hashlib
from pathlib import Path, PurePosixPath
import re
from typing import Mapping

UPSTREAM = {
    "freefall": ("9c899c04a16f013cac4e5ec325580dcf4c4253e4", "MIT"),
    "miniskydive": ("ea8252910bd03098c0fe0563aabea74e0f2f65fd", "Apache-2.0"),
}
LICENSE_SHA256 = {
    "freefall": "88609e5af51d7179633b2f967375596b4d99dc9f3c58d713d3be57b23ba9d9ad",
    "miniskydive": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
}
TARGETS = {"linux-x86_64", "windows-x64", "macos-arm64"}
HEX = re.compile(r"[0-9a-f]{64}\Z")

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()

def _relative(name: str) -> PurePosixPath:
    if not isinstance(name, str):
        raise ValueError("artifact path not a string")
    p = PurePosixPath(name)
    if not name or "\\" in name or ":" in name or p.is_absolute() or not p.parts or ".." in p.parts or p.as_posix() != name:
        raise ValueError(f"non-canonical artifact path: {name!r}")
    return p

def _reject_retired_offline_payload(name: str, candidate: Path):
    """The new computer-engine bundle is never a legacy Go/USB model bundle.

    Keep the independent old packaging tools, manifests and frozen releases
    unchanged. ONNX, VAD and general numerical dependencies are not GGUF.
    """
    leaf=PurePosixPath(name).name.casefold()
    if (leaf.endswith(".gguf") or leaf in {"llama-server","llama-server.exe","llama-cli","llama-cli.exe","void","void.exe"}
            or leaf=="llama.dll" or leaf.startswith(("libllama.so","libllama.dylib","libllama.dll"))):
        raise ValueError("retired offline LLM/Go payload in native candidate")
    # Even an accidentally renamed GGUF blob must not enter the current
    # candidate; a cheap header read avoids hashing gigabytes first.
    with candidate.open("rb") as f:
        if f.read(4)==b"GGUF":raise ValueError("retired GGUF payload in native candidate")


def verify_bundle(root: Path, manifest: Mapping) -> dict:
    """Reject a changed, extra or missing payload; inspect no running process."""
    if manifest.get("schema") != 1 or manifest.get("target") not in TARGETS:
        raise ValueError("unsupported manifest schema or platform")
    if manifest.get("evidence") != "artifact-only":
        raise ValueError("manifest cannot certify installation or real desktop control")
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("stage must be a directory")
    upstream = manifest.get("upstream")
    if not isinstance(upstream, dict) or set(upstream) != set(UPSTREAM):
        raise ValueError("upstream provenance incomplete")
    licenses = {}
    for name, (commit, license_id) in UPSTREAM.items():
        source = upstream[name]
        if not isinstance(source, dict) or source.get("commit") != commit or source.get("license") != license_id:
            raise ValueError(f"wrong upstream lock or license: {name}")
        license_path = str(_relative(source.get("license_path", "")))
        if not license_path.startswith("licenses/") or license_path in licenses:
            raise ValueError("invalid or duplicate upstream license path")
        licenses[license_path] = LICENSE_SHA256[name]
    entries = manifest.get("files")
    if not isinstance(entries, list) or not entries:
        raise ValueError("missing artifact files")
    names, folded = set(), set()
    total = 0
    for row in entries:
        if not isinstance(row, dict):
            raise ValueError("invalid file row")
        name = str(_relative(row.get("path", "")))
        if name in names or name.casefold() in folded:
            raise ValueError(f"duplicate or case-colliding path: {name}")
        names.add(name)
        folded.add(name.casefold())
        candidate = root
        for part in PurePosixPath(name).parts:
            candidate /= part
            if candidate.is_symlink():
                raise ValueError(f"symlink in artifact path: {name}")
        if not candidate.is_file():
            raise ValueError(f"missing artifact: {name}")
        _reject_retired_offline_payload(name,candidate)
        digest, size = row.get("sha256"), row.get("bytes")
        if not isinstance(digest, str) or not HEX.fullmatch(digest) or type(size) is not int or size < 0:
            raise ValueError(f"invalid file metadata: {name}")
        if candidate.stat().st_size != size or sha256(candidate) != digest:
            raise ValueError(f"artifact integrity mismatch: {name}")
        if name in licenses and digest != licenses[name]:
            raise ValueError(f"upstream license text mismatch: {name}")
        total += size
    if not set(licenses) <= names:
        raise ValueError("upstream license file missing from manifest")
    actual = set()
    for candidate in root.rglob("*"):
        if candidate.is_symlink():
            raise ValueError(f"symlink in staging tree: {candidate.relative_to(root)}")
        if candidate.is_file():
            actual.add(candidate.relative_to(root).as_posix())
        elif not candidate.is_dir():
            raise ValueError(f"special file in staging tree: {candidate.relative_to(root)}")
    if names != actual:
        raise ValueError("manifest does not match complete staging file tree")
    return {"ok": True, "target": manifest["target"], "files": len(names), "bytes": total,
            "artifact_integrity": "verified", "real_desktop_acceptance": "not-tested"}


def create_manifest(root: Path, target: str) -> dict:
    """Create and self-check an inventory of an already staged candidate.

    Staging must include the two original LICENSE texts in licenses/. This
    function neither copies artifacts nor installs packages.
    """
    if target not in TARGETS:
        raise ValueError("unsupported target")
    root = root.resolve(strict=True)
    upstream = {
        name: {"commit": commit, "license": license_id, "license_path": f"licenses/{name}.txt"}
        for name, (commit, license_id) in UPSTREAM.items()
    }
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"symlink in staging tree: {path.relative_to(root)}")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError(f"special file in staging tree: {path.relative_to(root)}")
        name=path.relative_to(root).as_posix()
        _reject_retired_offline_payload(name,path)
        files.append({"path": name, "sha256": sha256(path),
                      "bytes": path.stat().st_size})
    result = {"schema": 1, "target": target, "evidence": "artifact-only",
              "upstream": upstream, "files": files}
    verify_bundle(root, result)
    return result
