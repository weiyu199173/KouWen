"""Read specific tracked manifests only. Never probes the machine or installs anything."""
import base64
import binascii
import json
from pathlib import Path
import re

CORE = ("@deepseek-ai/dsh", "@deepseek-ai/dsh-sdk-client")
PIN = "0.3.0-rc.4"
PLATFORMS = {"windows": ("PySide6", "win32"), "macos": ("pyobjc-framework-WebKit", "darwin")}


def _locked(metadata, lock, name):
    pkgs = lock.get("packages", {})
    if not isinstance(pkgs, dict) or lock.get("lockfileVersion") != 3:
        return False
    row, root = pkgs.get("node_modules/" + name), pkgs.get("")
    if not isinstance(row, dict) or not isinstance(root, dict):
        return False
    a, b = metadata.get("dependencies", {}), root.get("dependencies", {})
    if not (isinstance(a, dict) and isinstance(b, dict)
            and a.get(name) == b.get(name) == row.get("version") == PIN):
        return False
    sri = row.get("integrity")
    if not isinstance(sri, str) or not sri.startswith("sha512-"):
        return False
    try:
        return len(base64.b64decode(sri[7:], validate=True)) == 64
    except (ValueError, binascii.Error):
        return False


def inspect(metadata, lock, native_requirements, platform):
    """A manifest consistency result only. A release cannot pass this function."""
    package, marker = PLATFORMS[platform]
    declarations = [ln.strip() for ln in native_requirements.splitlines()
                    if ln.strip() and not ln.lstrip().startswith("#")
                    and re.match(re.escape(package) + r"(?=[<>=!~;\s]|$)", ln.strip(), re.I)
                    and ("sys_platform" in ln and marker in ln)]
    # Even a direct == requirement would not prove all wheel hashes are locked.
    pins = [name for name in CORE if _locked(metadata, lock, name)]
    return {
        "platform": platform, "coreLockRowsAgree": pins,
        "missingOrInconsistentCoreRows": [name for name in CORE if name not in pins],
        "nativeShellDeclarations": declarations,
        "limits": ["metadata only; no artifact bytes, transitive-lock or signature verification",
                   "no clean native device, installer, migration, rollback or R7 run"],
        "openEvidence": [
            "native wheel lock, full runtime/asset/helper inventory and licenses",
            "staged platform + architecture dependency inspection",
            "signed archive/installer + OS trust verification",
            "interrupted data migration, credentials isolation and rollback",
            "clean install and portable start without global Node/Python",
            "per-platform R7 and explicit publication approval",
        ],
        "releaseApproved": False,
    }


def inspect_checkout(root):
    pkg = root / "packages" / "xk-agent"
    spec = json.loads((pkg / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((pkg / "package-lock.json").read_text(encoding="utf-8"))
    req = (root / "desktop/native/requirements.txt").read_text(encoding="utf-8")
    return [inspect(spec, lock, req, p) for p in PLATFORMS]


if __name__ == "__main__":
    print(json.dumps(inspect_checkout(Path(__file__).resolve().parents[3]),
                     ensure_ascii=False, indent=2))
