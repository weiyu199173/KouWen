"""Four cosmetic choices saved only beside the assistant's private local profile."""
import json
import os
import stat
import tempfile
from pathlib import Path

DEFAULT = {"panel": "light", "orb": "black", "size": None, "rate": None}


def normalize(value):
    if type(value) is not dict or set(value) != set(DEFAULT):
        return None
    if value["panel"] not in ("light", "dark") or value["orb"] not in ("black", "white", "silver", "inferno"):
        return None
    for key, lo, hi in (("size", 65, 135), ("rate", 50, 150)):
        n = value[key]
        if n is not None and (type(n) is not int or not lo <= n <= hi):
            return None
    return {key: value[key] for key in DEFAULT}


def _private(path):
    try:
        if not isinstance(path, Path) or not path.is_absolute() or path.name != "quick-appearance.json":
            return False
        parent = path.parent
        s = parent.lstat()
        return (parent.resolve(strict=True) == parent and stat.S_ISDIR(s.st_mode)
                and s.st_uid == os.getuid() and not s.st_mode & 0o077)
    except (OSError, ValueError, RuntimeError):
        return False


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate")
        result[key] = value
    return result


def read(path):
    if not _private(path):
        return None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return dict(DEFAULT)
    except OSError:
        return None
    try:
        s = os.fstat(fd)
        if (not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid()
                or stat.S_IMODE(s.st_mode) != 0o600 or s.st_nlink != 1 or not 0 < s.st_size <= 256):
            return None
        data = os.read(fd, 257)
        if len(data) != s.st_size:
            return None
        return normalize(json.loads(data, object_pairs_hook=_pairs)) if _private(path) else None
    except (OSError, ValueError, UnicodeError, TypeError):
        return None
    finally:
        os.close(fd)


def write(path, value):
    """Owner-selected cosmetics only; do not overwrite an unsafe or malformed file."""
    value = normalize(value)
    if value is None or read(path) is None:
        return False
    temp = None
    try:
        fd, name = tempfile.mkstemp(prefix=".quick-appearance-", dir=path.parent)
        temp = Path(name)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
        if not _private(path) or read(path) is None:
            return False
        os.replace(temp, path)
        return read(path) == value
    except (OSError, ValueError, TypeError):
        return False
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
