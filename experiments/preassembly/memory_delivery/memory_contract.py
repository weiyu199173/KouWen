"""Read-only presentation and compare-and-swap plans; no persistence or I/O."""
from dataclasses import dataclass
import re
import unicodedata

from desktop.assistant.visual_effects import LABELS, describe


class Refused(ValueError):
    """Stale, missing, ambiguous, unsupported, or cross-scope evidence."""


def positive(n):
    return type(n) is int and 0 < n < 2**53


@dataclass(frozen=True)
class Key:
    # Trusted host supplies these; never reconstruct them from model prose.
    profile: str
    project: str
    task: str
    revision: int
    run: str
    serial: int
    step: int

    def __post_init__(self):
        if (not all(type(x) is str and 0 < len(x) <= 64 for x in (self.profile, self.project))
            or not all(type(x) is str and re.fullmatch(r"[0-9a-f]{32}", x)
                       for x in (self.task, self.run))
            or not all(positive(i) for i in (self.revision, self.serial, self.step))):
            raise Refused("not an explicitly linked, scoped receipt")


@dataclass(frozen=True)
class HostSlice:
    """Output of a host-authorized read; NOT a bearer credential or inbound JSON."""
    profile: str
    project: str
    active_task: str
    active_revision: int
    rows: tuple  # Existing visual_effects.receipts(db, project, serial) layout.
    read_only_slot: bool = False  # Host has a free, explicitly selected query lane.


def _scope(view, key):
    if (view.profile, view.project, view.active_task, view.active_revision) != (
        key.profile, key.project, key.task, key.revision
    ) or not positive(view.active_revision):
        raise Refused("host scope or task revision changed")


def receipt(view, key):
    _scope(view, key)
    matches = [r for r in view.rows if isinstance(r, tuple) and len(r) == 7
               and r[:5] == (key.run, key.serial, key.step, key.task, key.revision)]
    if len(matches) != 1:
        raise Refused("missing or ambiguous receipt")
    row = matches[0]
    if (not all(positive(row[i]) for i in (1, 2, 4)) or type(row[5]) is not str
        or row[5] not in LABELS or type(row[6]) is not int or row[6] not in (0, 1)):
        raise Refused("unsupported host receipt")
    return row


@dataclass(frozen=True)
class Memory:
    """One opaque reference, one optional human annotation; never a replay grant."""
    key: Key
    version: int = 0
    state: str = "new"
    annotation: str = ""

    def __post_init__(self):
        if (type(self.version) is not int or not 0 <= self.version < 2**53
            or self.state not in ("new", "saved", "forgotten")
            or ((self.version == 0) != (self.state == "new"))
            or type(self.annotation) is not str or len(self.annotation) > 240
            or (self.state != "saved" and self.annotation)
            or any(unicodedata.category(c).startswith("C") for c in self.annotation)):
            raise Refused("invalid memory record")


def review_token(view, key):
    """Opaque-in-host comparison value (never serialize to model/UI as a grant)."""
    return (key, receipt(view, key))


def plan_user_edit(view, old, *, expected_version, operation, annotation="", reviewed=None):
    """Host calls ONLY after an actual user-approved operation on this exact key.
    Caller must recheck scope, authority and expected_version atomically at write.
    Never expose this function as a model tool or accept external authorization flags.
    """
    if (view.profile, view.project) != (old.key.profile, old.key.project):
        raise Refused("wrong profile/project")
    if type(expected_version) is not int or expected_version != old.version:
        raise Refused("stale memory version")
    if old.state == "forgotten":
        raise Refused("retired identity; no resurrection")
    if operation == "forget" and old.state == "saved" and annotation == "":
        # Permit erasure even after the source has expired or disappeared.
        return Memory(old.key, old.version + 1, "forgotten")
    if review_token(view, old.key) != reviewed:
        raise Refused("receipt changed since the host preview")
    required = {"save": "new", "correct": "saved"}
    if operation not in required or old.state != required[operation]:
        raise Refused("invalid lifecycle transition")
    if operation == "save" and annotation != "":
        raise Refused("save only a source link, never a provider transcript")
    if operation == "correct" and (type(annotation) is not str or not annotation.strip()):
        raise Refused("correction needs a user annotation")
    return Memory(old.key, old.version + 1, "saved", annotation)


def commit_user_edit(tx, key, **edit):
    """Only an authenticated user-command handler may call this port.
    tx belongs to the host's already-open scoped transaction. Its CAS must
    also fence profile replacement/epoch changes before commit, or roll back.
    A missing or forgotten live record is never reconstructed from backup.
    """
    old = tx.memory_for(key)
    if not isinstance(old, Memory) or old.key != key:
        raise Refused("host has not established this row")
    new = plan_user_edit(tx.view_for(key), old, **edit)
    if tx.compare_and_swap(old, new) is not True:
        raise Refused("host rejected stale commit")
    return new


def cache_current(authority, cached):
    """For an index or restored copy: current live owner/row REQUIRED; no adoption."""
    return (isinstance(authority, Memory) and authority.state == "saved"
            and authority == cached)


def pet_query(view, authority):
    """Existing pet readOnlyQuery('visual_progress') receives no input/retry control.
    'done' denotes query completion; receiptCurrent=False is deliberate. Only use
    on explicit query in the existing host UI lane, never over an active control.
    """
    if view.read_only_slot is not True:
        return None  # Never overwrite active operation, approval, or stop presentation.
    if not isinstance(authority, Memory) or authority.state != "saved":
        detail = "没有可展示的已保存记忆。"
    else:
        try:
            row = receipt(view, authority.key)
        except Refused:
            detail = "本次范围内没有可核实的来源。"
        else:
            detail = describe((row,), requested=authority.key.serial).strip()
            if authority.annotation:
                detail += "\n用户补充（非效果证据）：" + authority.annotation
    return {"phase": "done", "taskId": None, "receiptCurrent": False,
            "replySource": "visual_progress", "detail": detail}
