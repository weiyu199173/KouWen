"""Xieyue: offline inventory and version comparison for explicitly chosen source."""
import argparse
import ast
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import hashlib
import itertools
import json
import os
from pathlib import Path
import stat


MAX_FILE = 128 * 1024
MAX_TOTAL = 4 * 1024 * 1024
MAX_FILES = 160
MAX_ENTRIES = 1200
MAX_DEPTH = 12
SCHEMA = 2
CONTENT_EVIDENCE_FORMAT = "xieyue-source-content-v1"
_TYPE_ALIAS = getattr(ast, "TypeAlias", ())


class AnalysisError(ValueError):
    """Public error codes never contain filesystem paths or source text."""


@dataclass(frozen=True)
class Evidence:
    path: str
    sha256: str
    size: int
    public_symbols: tuple[str, ...]
    public_call_shapes: tuple[tuple[str, tuple[tuple[str, str], ...]], ...]
    parse: str


@dataclass(frozen=True)
class Snapshot:
    schema: int
    tree_sha256: str
    files: tuple[Evidence, ...]


def _supported():
    return (os.name == "posix" and os.open in os.supports_dir_fd
            and os.scandir in os.supports_fd and hasattr(os, "O_NOFOLLOW")
            and hasattr(os, "O_DIRECTORY"))


@contextmanager
def _directory(root):
    if not _supported():
        raise AnalysisError("secure_walk_unsupported")
    path = Path(root).expanduser().absolute()
    if len(path.parts) < 2 or ".." in path.parts:
        raise AnalysisError("explicit_source_directory_required")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for part in path.parts[1:]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _regular_bytes(parent_fd, name):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(name, flags, dir_fd=parent_fd)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise AnalysisError("not_regular_source")
        if before.st_nlink != 1:
            raise AnalysisError("hardlink_not_allowed")
        if before.st_size > MAX_FILE:
            raise AnalysisError("source_file_budget")
        with os.fdopen(os.dup(fd), "rb") as f:
            chunks = f.read(MAX_FILE + 1)
        after = os.fstat(fd)
        if len(chunks) > MAX_FILE:
            raise AnalysisError("source_file_budget")
        if ((before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                != (after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                or after.st_size != len(chunks)):
            raise AnalysisError("source_changed_during_read")
        return chunks
    finally:
        os.close(fd)


def _direct_top_level_names(node):
    """Names syntactically written/deleted by this module-level statement only."""
    if isinstance(node, ast.Import):
        for item in node.names:
            yield item.asname or item.name.partition(".")[0]
        return
    if isinstance(node, ast.ImportFrom):
        for item in node.names:
            if item.name != "*":
                yield item.asname or item.name
        return
    if isinstance(node, (ast.Assign, ast.Delete)):
        targets = list(node.targets)
    elif isinstance(node, ast.AugAssign):
        targets = [node.target]
    elif isinstance(node, ast.AnnAssign) and node.value is not None:
        targets = [node.target]
    elif isinstance(node, _TYPE_ALIAS):
        targets = [node.name]
    else:
        return
    # Never walk values, attributes, subscripts, or compound statement bodies.
    while targets:
        target = targets.pop()
        if isinstance(target, ast.Name):
            yield target.id
        elif isinstance(target, (ast.Tuple, ast.List)):
            targets.extend(target.elts)
        elif isinstance(target, ast.Starred):
            targets.append(target.value)


def _public_symbols(source):
    try:
        tree = ast.parse(source, filename="<selected-source>")
    except (SyntaxError, ValueError, RecursionError):
        return (), (), "unparsed"
    names = []
    shapes = []
    bare_names = set()
    competing_names = set()
    kinds = ((ast.FunctionDef, "function"), (ast.AsyncFunctionDef, "async"), (ast.ClassDef, "class"))
    for node in tree.body:
        for kind, tag in kinds:
            if isinstance(node, kind) and not node.name.startswith("_"):
                symbol = tag + ":" + node.name
                names.append(symbol)
                bare_names.add(node.name)
                if tag != "class":
                    args = node.args
                    params = [("positional_only", x.arg) for x in args.posonlyargs]
                    params.extend(("positional_or_keyword", x.arg) for x in args.args)
                    if args.vararg:
                        params.append(("var_positional", args.vararg.arg))
                    params.extend(("keyword_only", x.arg) for x in args.kwonlyargs)
                    if args.kwarg:
                        params.append(("var_keyword", args.kwarg.arg))
                    shapes.append((symbol, tuple(params)))
                break
        else:
            competing_names.update(_direct_top_level_names(node))
    if len(bare_names) != len(names) or not bare_names.isdisjoint(competing_names):
        # Keep declaration and file evidence, but do not claim a comparable
        # interface when the same module name has a competing direct binding.
        return tuple(sorted(set(names))), (), "ambiguous_public_definitions"
    return tuple(sorted(set(names))), tuple(sorted(set(shapes))), "parsed"


@contextmanager
def _selected_directory(root, confirmed):
    if confirmed is not True:
        raise AnalysisError("source_access_not_confirmed")
    if not _supported():
        raise AnalysisError("secure_walk_unsupported")
    try:
        selected = Path(root).expanduser().absolute()
        with _directory(selected) as fd:
            _directory_identity(fd)
            yield selected, fd
    except AnalysisError:
        raise
    except (OSError, RuntimeError, TypeError, ValueError):
        raise AnalysisError("source_unreadable_or_unsafe") from None


def _directory_identity(fd):
    evidence = os.fstat(fd)
    if not stat.S_ISDIR(evidence.st_mode) or evidence.st_ino <= 0:
        raise AnalysisError("source_directory_identity_unavailable")
    return evidence


def _require_same_directory(selected, fd):
    """Reopen only for metadata; no source reads through the new descriptor."""
    try:
        with _directory(selected) as observed:
            if not os.path.samestat(_directory_identity(fd), _directory_identity(observed)):
                raise AnalysisError("source_directory_identity_changed")
    except OSError:
        raise AnalysisError("source_directory_identity_changed") from None


def _snapshot_opened(root_fd):
    files = []
    total_bytes = 0
    total_entries = 0

    def visit(fd, prefix, depth):
        nonlocal total_bytes, total_entries
        if depth > MAX_DEPTH:
            raise AnalysisError("source_depth_budget")
        with os.scandir(fd) as entries:
            listing = list(itertools.islice(entries, MAX_ENTRIES - total_entries + 1))
        total_entries += len(listing)
        if total_entries > MAX_ENTRIES:
            raise AnalysisError("source_entry_budget")
        for entry in sorted(listing, key=lambda value: value.name):
            name = entry.name
            if name.startswith(".") or name == "__pycache__":
                continue
            rel = prefix + name
            if entry.is_symlink():
                raise AnalysisError("symlink_not_allowed")
            if entry.is_dir(follow_symlinks=False):
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                try:
                    visit(child, rel + "/", depth + 1)
                finally:
                    os.close(child)
            elif name.endswith(".py"):
                if not entry.is_file(follow_symlinks=False):
                    raise AnalysisError("not_regular_source")
                if len(files) >= MAX_FILES:
                    raise AnalysisError("source_count_budget")
                raw = _regular_bytes(fd, name)
                total_bytes += len(raw)
                if total_bytes > MAX_TOTAL:
                    raise AnalysisError("source_total_budget")
                symbols, shapes, parsed = _public_symbols(raw)
                files.append(Evidence(rel, hashlib.sha256(raw).hexdigest(), len(raw), symbols, shapes, parsed))
    # Use an independent directory stream for each pass, anchored to the same
    # open selection. Its iteration offset must not affect later passes.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    stream_fd = os.open(".", flags, dir_fd=root_fd)
    try:
        visit(stream_fd, "", 0)
    finally:
        os.close(stream_fd)
    if not files:
        raise AnalysisError("no_supported_python_source")
    evidence = tuple(sorted(files, key=lambda e: e.path))
    payload = json.dumps([asdict(entry) for entry in evidence], sort_keys=True, separators=(",", ":"))
    return Snapshot(SCHEMA, hashlib.sha256(payload.encode()).hexdigest(), evidence)


def snapshot(root, *, confirmed=False):
    """Read ordinary .py files under exactly one selected directory identity."""
    with _selected_directory(root, confirmed) as (selected, fd):
        result = _snapshot_opened(fd)
        _require_same_directory(selected, fd)
        return result


def _content_evidence(evidence):
    # The existing tree digest includes parser diagnostics and extracted
    # declarations. This separate ID attests only to the included .py bytes
    # and relative paths and does not read any additional files.
    manifest = [[entry.path, entry.size, entry.sha256] for entry in evidence]
    payload = json.dumps([CONTENT_EVIDENCE_FORMAT, manifest], ensure_ascii=True,
                         separators=(",", ":"))
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def _reproduce_opened(selected, fd):
    _require_same_directory(selected, fd)
    before = _snapshot_opened(fd)
    _require_same_directory(selected, fd)
    after = _snapshot_opened(fd)
    _require_same_directory(selected, fd)
    if before != after:
        raise AnalysisError("source_snapshot_not_reproducible")
    return {"status": "same_static_observation", "runs": 2, "snapshot": asdict(before),
            "content_evidence": {"format": CONTENT_EVIDENCE_FORMAT,
                                 "tree": _content_evidence(before.files)}}


def reproduce(root, *, confirmed=False):
    with _selected_directory(root, confirmed) as (selected, fd):
        return _reproduce_opened(selected, fd)


def compare(before, after, *, confirmed=False):
    with _selected_directory(before, confirmed) as (before_path, before_fd):
        with _selected_directory(after, confirmed) as (after_path, after_fd):
            before_report = _reproduce_opened(before_path, before_fd)
            after_report = _reproduce_opened(after_path, after_fd)
            _require_same_directory(before_path, before_fd)
            _require_same_directory(after_path, after_fd)
    old, new = before_report["snapshot"], after_report["snapshot"]
    left = {e["path"]: e for e in old["files"]}
    right = {e["path"]: e for e in new["files"]}
    changed = []
    for path in sorted(left.keys() & right.keys()):
        if left[path] != right[path]:
            prev = set(left[path]["public_symbols"])
            now = set(right[path]["public_symbols"])
            comparability = left[path]["parse"] == right[path]["parse"] == "parsed"
            prev_shapes = set(left[path]["public_call_shapes"]) if comparability else set()
            now_shapes = set(right[path]["public_call_shapes"]) if comparability else set()
            changed.append({"path": path, "before_sha256": left[path]["sha256"],
                            "after_sha256": right[path]["sha256"],
                            "static_interfaces_comparable": comparability,
                            "added_public_symbols": sorted(now - prev) if comparability else None,
                            "removed_public_symbols": sorted(prev - now) if comparability else None,
                            "added_call_shapes": sorted(now_shapes - prev_shapes) if comparability else None,
                            "removed_call_shapes": sorted(prev_shapes - now_shapes) if comparability else None,
                            "before_parse": left[path]["parse"], "after_parse": right[path]["parse"]})
    status = "same_static_version" if old == new else "static_version_difference"
    return {"status": status, "before": old["tree_sha256"],
            "after": new["tree_sha256"], "added": sorted(right.keys() - left.keys()),
            "removed": sorted(left.keys() - right.keys()), "changed": changed,
            "repetitions_per_version": 2, "runtime_verified": False,
            "content_evidence": {"format": CONTENT_EVIDENCE_FORMAT,
                                 "before": before_report["content_evidence"]["tree"],
                                 "after": after_report["content_evidence"]["tree"]}}


def main():
    cli = argparse.ArgumentParser(description="邪月：已选本地 Python 源码的离线只读验收")
    cli.add_argument("--confirm-source-access", action="store_true",
                     help="确认已明确选择自有或获许可源码目录，并授权只读访问")
    modes = cli.add_subparsers(dest="mode", required=True)
    modes.add_parser("verify").add_argument("source")
    diff = modes.add_parser("compare")
    diff.add_argument("before")
    diff.add_argument("after")
    args = cli.parse_args()
    try:
        if args.mode == "verify":
            report = reproduce(args.source, confirmed=args.confirm_source_access)
        else:
            report = compare(args.before, args.after, confirmed=args.confirm_source_access)
    except AnalysisError as ex:
        print(json.dumps({"status": "not_verified", "reason": str(ex)}))
        return 2
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
