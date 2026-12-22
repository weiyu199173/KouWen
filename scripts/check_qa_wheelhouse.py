#!/usr/bin/env python3
"""Read-only inventory of wheels named and pinned in the source QA locks."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCKS = (ROOT / "desktop/native/requirements-qa.lock",
         ROOT / "desktop/voice/requirements-qa.lock")
TARGETS = {"windows-x64": ("win32", "win_amd64"),
           "macos14-intel": ("darwin", "x86_64"),
           "macos14-arm64": ("darwin", "arm64")}
WHEEL = re.compile(r"([A-Za-z0-9_.]+)-([A-Za-z0-9_.]+)-([a-z0-9.]+)-([a-z0-9]+)-([a-z0-9_.]+)\.whl")
PIN = re.compile(r'([A-Za-z0-9_.-]+)==([A-Za-z0-9_.]+)\s*;\s*(.+)\s+\\')
SHA = re.compile(r"--hash=sha256:([a-f0-9]{64})(?:\s+\\)?")
NATIVE_MARKER = re.compile(r'sys_platform == "(win32|darwin)"')
# Guard the audited lock shape; this is not a general PEP 508 evaluator.
VOICE_MARKER = (
    'implementation_name == "cpython" and python_version == "3.12" and '
    '((sys_platform == "win32" and (platform_machine == "AMD64" or platform_machine == "x86_64")) or '
    '(sys_platform == "darwin" and (platform_machine == "x86_64" or platform_machine == "arm64")))'
)
PLACEHOLDER = 0x400 | 0x1000 | 0x40000 | 0x400000  # Windows reparse/offline/recall.


def name_key(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def platform_matches(tags, target):
    os_name, arch = TARGETS[target]
    for tag in tags.split("."):
        if tag == "any" or (os_name == "win32" and tag == arch):
            return True
        mac = re.fullmatch(r"macosx_([0-9]+)_([0-9]+)_(x86_64|arm64|universal2)", tag)
        if (os_name == "darwin" and mac and mac[3] in (arch, "universal2")
                and (int(mac[1]), int(mac[2])) <= (14, 0)):
            return True
    return False


def locked_wheels(path, target):
    """The repository locks pair consecutive exact wheel comments with hash lines.

    This intentionally accepts only the repository's narrow lock format,
    not arbitrary pip input. Refuse ambiguous or incomplete entries.
    """
    wheels, comments = {}, []
    lines = iter(path.read_text(encoding="utf-8").splitlines())
    for line in lines:
        line = line.strip()
        if line.startswith("#"):
            comment = line[1:].strip()
            if comment.endswith(".whl"):
                comments.append(comment)
            continue
        if not line or line in ("--only-binary=:all:", "--require-hashes"):
            continue
        pin = PIN.fullmatch(line)
        if not pin or not comments:
            raise ValueError("expected a pinned wheel block")
        marker = pin[3].strip()
        native = NATIVE_MARKER.fullmatch(marker)
        if native:
            platforms = (native[1],)
        elif marker == VOICE_MARKER:
            platforms = ("win32", "darwin")
        else:
            raise ValueError("unknown target marker")
        matches = []
        for index, filename in enumerate(comments):
            wheel = WHEEL.fullmatch(filename)
            hash_line = next(lines, "").strip()
            digest = SHA.fullmatch(hash_line)
            if (not wheel or not digest or hash_line.endswith("\\") != (index < len(comments) - 1)
                    or name_key(wheel[1]) != name_key(pin[1]) or wheel[2] != pin[2]):
                raise ValueError("invalid wheel/hash block")
            if (wheel[3], wheel[4]) not in (("cp312", "cp312"), ("cp39", "abi3"), ("py3", "none"),
                                            ("py2.py3", "none")):
                raise ValueError("unexpected Python ABI")
            if platform_matches(wheel[5], target):
                matches.append((filename, digest[1]))
        if TARGETS[target][0] in platforms:
            key = name_key(pin[1])
            if len(matches) != 1 or key in wheels:
                raise ValueError("ambiguous or missing wheel")
            wheels[key] = matches[0]
        comments.clear()
    if comments or not wheels:
        raise ValueError("incomplete lock")
    return wheels


def resident(info):
    return not (getattr(info, "st_file_attributes", 0) & PLACEHOLDER)


def verify(folder, wheels):
    if not stat.S_ISDIR((info := folder.lstat()).st_mode) or not resident(info):
        raise OSError("wheelhouse must be a local directory")
    results = {"verified": [], "missing": [], "unreadable": [], "hashMismatch": []}
    for name, expected in wheels:
        path = folder / name
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or not resident(info):
                results["unreadable"].append(name)
                continue
            with path.open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
        except FileNotFoundError:
            results["missing"].append(name)
        except OSError:
            results["unreadable"].append(name)
        else:
            results["verified" if actual == expected else "hashMismatch"].append(name)
    return results


def main():
    parser = argparse.ArgumentParser(description="离线核对源码 QA wheelhouse。不会安装或运行任何组件。")
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--wheelhouse", type=Path, required=True)
    parser.add_argument("--with-voice", action="store_true", help="同时核对可选语音锁")
    args = parser.parse_args()
    try:
        expected = {}
        for path in LOCKS[:2 if args.with_voice else 1]:
            entries = locked_wheels(path, args.target)
            if expected.keys() & entries.keys():
                raise ValueError("package duplicated across locks")
            expected.update(entries)
    except (OSError, ValueError):
        parser.exit(2, "无法读取适用于目标的 QA 锁文件。\n")
    try:
        result = verify(args.wheelhouse, expected.values())
    except OSError:
        parser.exit(2, "wheelhouse 必须是可读取的本地目录。\n")
    print(json.dumps({"kind": "source-qa-wheelhouse", "target": args.target, "voice": args.with_voice,
                      "expectedCount": len(expected), **result}))
    return int(len(result["verified"]) != len(expected))


if __name__ == "__main__":
    raise SystemExit(main())
