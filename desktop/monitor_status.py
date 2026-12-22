"""A local, read-only snapshot of the external watch's persisted scheduler state."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
import os
import sqlite3
import stat
import sys

from desktop.observation_ledger import _read, _run
from desktop.scheduler import Scheduler


MONITOR_CLOSE_NOTE = ("关闭桌宠不会向独立监看发出停止命令，也不会取消独立简报。"
                      "监看是否仍在运行、末段简报是否生成，需另行核对。")


def _files(profile, *paths):
    # Never follow aliases or consume a non-regular file as a database. Keep
    # the filesystem identities so a replaced path invalidates the result.
    if profile.resolve(strict=True) != profile or not profile.is_dir():
        raise ValueError("not the selected profile")
    output = [profile.stat()]
    for path in paths:
        meta = path.lstat()
        if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1:
            raise ValueError("not a private database")
        output.append(meta)
    if any(s.st_uid != os.getuid() or s.st_mode & 0o077 for s in output):
        raise PermissionError("not a private profile")
    return tuple((s.st_dev, s.st_ino, s.st_uid, s.st_mode) for s in output)


@dataclass(frozen=True)
class MonitorTarget:
    path: Path
    plan: Path
    files: tuple
    project: str
    run: str
    task_id: str
    source: str
    start: int
    end: int
    revision: int
    status: str


def stop_confirmed_target(target, *, guards, operation_id, now):
    """Use the originally verified local file and logical scope; never initialize a database."""
    def check_files():
        if target.files != _files(target.path.parent, target.path, target.plan):
            raise ValueError("monitor profile changed")

    @contextmanager
    def gate():
        # The verified rollback-journal reader blocks a competing *commit*
        # without waiting for a writer that only holds its reservation.
        check_files()
        with closing(sqlite3.connect(target.path.as_uri() + "?mode=ro", uri=True, timeout=.05)) as db:
            db.execute("BEGIN")
            source, kind, start, end, *_ = _run(db, target.project, target.run)
            # Read first to acquire the shared lock before checking the
            # journaling mode. WAL readers don't prevent concurrent commits.
            if db.execute("PRAGMA journal_mode").fetchone() != ("delete",):
                raise ValueError("monitor stop requires a private rollback-journal ledger")
            if (source, kind, start, end) != (target.source, "screen-ocr", target.start, target.end):
                raise ValueError("monitor scope changed")
            with guards():
                check_files()
                yield check_files
        # No writes to the ledger. Release the read lock after scheduler commit.

    check_files()
    receipt = Scheduler.stop_screen_monitor(target.plan, project_id=target.project,
        run_id=target.run, task_id=target.task_id, source_id=target.source, start=target.start,
        end=target.end, expected_revision=target.revision, operation_id=operation_id,
        now=now, guard=gate)
    check_files()  # Do not claim the receipt belongs to a rebound profile.
    return receipt



def pet_monitor_status(path, project, run, task_id, *, now, include_target=False):
    if sys.platform != "linux":
        return {"kind":"unavailable", "text":"独立监看状态查询目前仅核验 Linux 本机私有档案。"}
    path = Path(path).absolute()
    # Validate the run token against the ledger before using it as a filename.
    def read(db):
        source, kind, start, end, *_ = _run(db, project, run)
        if kind != "screen-ocr" or path.name != "state.sqlite3":
            raise ValueError("not the selected watch")
        plan = path.parent / f"watch-{run}.sqlite3"
        files = _files(path.parent, path, plan)
        view = Scheduler.read_monitor_status(plan, project_id=project, run_id=run,
            task_id=task_id, source_id=source, start=start, end=end, now=now, with_drain=True)
        if files != _files(path.parent, path, plan):
            raise ValueError("profile changed")
        state, revision, drained = view
        return MonitorTarget(path, plan, files, project, run, task_id, source,
                             start, end, revision, state), drained

    try:
        before = _files(path.parent, path)
        target, drained = _read(path, read)
        if before != _files(path.parent, path):
            raise ValueError("profile changed")
    except (OSError, RuntimeError, ValueError, TypeError, sqlite3.Error):
        return {"kind":"unavailable", "text":"无法在当前私有档案中核对这项监看调度，状态未知。本次未改变监看。"}
    label = {
        "active": "监看调度已启用；不能据此判断进程正在采屏",
        "paused": "暂停请求已由调度器确认",
        "stopped": "停止请求已由调度器确认",
        "expired": "已超过登记的监看截止时间",
    }[target.status]
    processing = ("本轮同一工作进程已确认监看处理排空。" if drained else "本轮监看处理是否排空未核实。")
    result = {"kind":"monitor_status",
            "text":f"{project} / {run} · 监看调度快照（版本 {target.revision}）：{label}。"
                   + processing + "工作进程与采屏资源是否已释放未核实。本次只读，没有发出控制命令。\n"
                   + MONITOR_CLOSE_NOTE}
    if include_target and target.status in ("active", "paused"):
        result["_monitor_target"] = target
    return result
