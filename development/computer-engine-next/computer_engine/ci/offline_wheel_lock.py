"""Read-only offline wheelhouse verification for a fixed SHA256 requirements lock.

No download, installation, private application entry, network/model/device use,
profile discovery or credential processing. A successful check reports the
ordinary pip command for a human-selected compatible Python environment.
Uses the public ``packaging`` library for PEP 508 markers/PEP 427 wheel tags.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from dataclasses import dataclass
from packaging.requirements import Requirement
from packaging.tags import sys_tags
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

HASH = re.compile(r"--hash=sha256:([0-9a-f]{64})(?=\s|$)")
@dataclass(frozen=True)
class Pin:
    name: str
    version: Version
    hashes: frozenset[str]
    active: bool


def sha256(path: Path) -> str:
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def logical_lines(text: str):
    pending = ''
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if '#' in line or '\x00' in line:
            raise ValueError('inline comment or invalid byte in lock')
        if line.endswith('\\'):
            pending += line[:-1].strip() + ' '
            continue
        yield pending + line
        pending = ''
    if pending:
        raise ValueError('unfinished lock continuation')


def read_pins(path: Path) -> list[Pin]:
    pins = []
    for line in logical_lines(path.read_text(encoding='utf-8')):
        first = HASH.search(line)
        if first is None:
            raise ValueError('each requirement must have SHA256 hashes')
        req = Requirement(line[:first.start()].strip())
        tail = line[first.start():]
        hashes = frozenset(HASH.findall(tail))
        if not hashes or HASH.sub('', tail).strip():
            raise ValueError('unexpected option in SHA256 lock')
        specs = list(req.specifier)
        if req.url is not None or req.extras or len(specs) != 1 or specs[0].operator != '==' or '*' in specs[0].version:
            raise ValueError('only exact, non-URL package versions are allowed')
        pins.append(Pin(canonicalize_name(req.name), Version(specs[0].version), hashes,
                        req.marker is None or req.marker.evaluate()))
    if not pins:
        raise ValueError('empty lock')
    active = {}
    for pin in pins:
        if pin.active:
            if pin.name in active:
                raise ValueError('duplicate active requirement: ' + pin.name)
            active[pin.name] = pin
    return pins


def verify(lock: Path, wheelhouse: Path, *, inventory_only: bool = False) -> dict:
    lock, wheelhouse = Path(lock), Path(wheelhouse)
    if lock.is_symlink() or wheelhouse.is_symlink() or not lock.is_file() or not wheelhouse.is_dir():
        raise ValueError('regular local lock and wheelhouse required')
    pins = read_pins(lock)
    expected = {}
    active = {}
    for pin in pins:
        expected.setdefault((pin.name, pin.version), set()).update(pin.hashes)
        if pin.active:
            active[pin.name] = pin
    supported = set(sys_tags())
    verified = []
    satisfied = set()
    seen = set()
    for wheel in sorted(wheelhouse.iterdir()):
        if wheel.is_symlink() or not wheel.is_file() or wheel.suffix != '.whl':
            raise ValueError('wheelhouse must contain only regular local wheel files')
        name, version, _, tags = parse_wheel_filename(wheel.name)
        digest = sha256(wheel)
        if digest not in expected.get((name, version), set()):
            raise ValueError('wheel is not represented by this exact pin and SHA256: ' + wheel.name)
        if wheel.name in seen:
            raise ValueError('duplicate wheel filename')
        seen.add(wheel.name)
        selected = active.get(name)
        compatible = bool(supported.intersection(tags))
        if (selected is not None and version == selected.version and digest in selected.hashes and compatible):
            satisfied.add(name)
        verified.append({'filename': wheel.name, 'sha256': digest, 'bytes': wheel.stat().st_size,
                         'compatible_here': compatible})
    if not verified:
        raise ValueError('empty wheelhouse')
    missing = sorted(set(active) - satisfied)
    if missing and not inventory_only:
        raise ValueError('missing compatible locked wheels for current interpreter: ' + ', '.join(missing))
    report = {'lock_sha256': sha256(lock), 'wheel_count': len(verified),
              'active_requirements': len(active), 'missing_compatible_here': missing,
              'inventory_only': inventory_only, 'files': verified}
    # An inventory-only success is not an install readiness claim. The helper
    # never invokes pip; installation remains a separate explicit operation.
    if not inventory_only:
        report['offline_install_argv'] = [sys.executable, '-I', '-m', 'pip', '--isolated', 'install',
            '--disable-pip-version-check', '--no-index', '--only-binary=:all:', '--no-deps',
            '--no-cache-dir', '--require-hashes', '--find-links', str(wheelhouse.resolve()), '-r', str(lock.resolve())]
    return report


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('lock', type=Path)
    p.add_argument('wheelhouse', type=Path)
    p.add_argument('--inventory-only', action='store_true', help='verify file hashes without claiming this interpreter has a complete compatible set')
    a = p.parse_args(argv)
    try:
        print(json.dumps(verify(a.lock, a.wheelhouse, inventory_only=a.inventory_only), indent=2, sort_keys=True))
    except (OSError, ValueError) as error:
        p.error(str(error))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
