"""Opt-in local visual monitor for a fixed, visible bulletin layout."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid

from desktop.assistant import Assistant
from desktop.observation_ledger import (Scope, _read, _report, note_unavailable_sample,
                                        observe, prepare_summary, register)
from desktop.scheduler import ClockMovedBackwards, Scheduler
from desktop.screen_drain import WorkerDrain

ZONE = timezone(timedelta(hours=8))
PERIOD = 7200

# OCR already has a 4s timeout. Bound the whole capture/recognition span
# separately, including suspend and clock steps before or after OCR.
_CAPTURE_MAX_SECONDS = 8
_WALL_TICK_SLACK = 2  # Integer UTC quantization plus small local clock slews.


def _capture_elapsed():
    if hasattr(time, "CLOCK_BOOTTIME"):
        return time.clock_gettime(time.CLOCK_BOOTTIME)
    return time.monotonic()


class _CaptureClock:
    def __init__(self, stamp):
        self.stamp = stamp
        self.entered = _capture_elapsed()

    def _check(self, stamp, *, max_elapsed=None):
        elapsed = _capture_elapsed() - self.entered
        wall = stamp - self.stamp
        return (elapsed >= 0 and (max_elapsed is None or elapsed < max_elapsed)
                and wall >= 0 and abs(wall - elapsed) < _WALL_TICK_SLACK)

    def current(self, stamp):
        return self._check(stamp, max_elapsed=_CAPTURE_MAX_SECONDS)

    def corroborates(self, stamp):
        return self._check(stamp)


def parse(text, source, now):
    """Reject the entire frame on a missing marker, bad field or partial row."""
    lines = text.strip().splitlines()
    if not 2 <= len(lines) <= 33 or lines[0].strip() != source:
        raise ValueError("unexpected screen")
    events = []
    for line in lines[1:]:
        event, rev, day, clock, lat, lon, mag, depth = line.split()
        if not (re.fullmatch(r"[0-9]{1,16}", event) and re.fullmatch(r"[1-9][0-9]{0,5}", rev)
                and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}", day+" "+clock)):
            raise ValueError("bad row")
        stamp = int(datetime.fromisoformat(day+"T"+clock).replace(tzinfo=ZONE).timestamp())
        if not 0 <= stamp <= now:
            raise ValueError("invalid event time")
        for field, low, high in ((lat, -90, 90), (lon, -180, 180), (mag, -5, 15), (depth, 0, 1000)):
            if not re.fullmatch(r"-?[0-9]{1,4}\.[0-9]{1,6}", field) or not low <= float(field) <= high:
                raise ValueError("bad number")
        events.append((event, int(rev), stamp, float(mag), float(lat), float(lon), float(depth)))
    return events


def recognize(image, *, may_start=None):
    data = io.BytesIO()
    image.convert("L").save(data, format="PNG")
    png = data.getvalue()
    if may_start is not None and not may_start():
        return None
    # This is a last check, not an atomic launch or an in-flight cancel. Never
    # hold the scheduler lock while the local child process is running.
    output = subprocess.run(["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"],
                            input=png, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            check=True, timeout=4)
    return output.stdout.decode("utf-8")


class Watch:
    def __init__(self, profile, project, run, source, start, duration, center, radius, interval, *, worker_drain=False):
        self.previous = None
        self.scope = Scope(project, run, source, "screen-ocr")
        self.start, self.end = start, start + duration
        if not (1 <= duration <= 86400 and (duration <= PERIOD or duration % PERIOD == 0) and 1 <= interval <= 60):
            raise ValueError("invalid duration or interval")
        self.agent = Assistant(profile / "state.sqlite3")
        self.path = profile / f"watch-{run}.sqlite3"
        # A previous run must never silently resume screen capture.
        self.path.touch(mode=0o600, exist_ok=False)
        self.scheduler = Scheduler(self.path, project_id=project, run_id=run)
        with self.agent._db() as db:
            db.execute("BEGIN IMMEDIATE")
            register(db, self.scope, start, self.end, *center, radius)
        self._drain = WorkerDrain() if worker_drain is True and sys.platform == "linux" else None
        if self._drain is None:
            self.monitor = self.scheduler.create(kind="monitor", sources=[source], now=start,
                                                 period=interval, expires=self.end)
        else:
            self.monitor = self.scheduler._create(kind="monitor", sources=[source], now=start,
                period=interval, expires=self.end, worker_digest=self._drain.digest)
        # Give the last report a grace period, without extending capture.
        self.summary = self.scheduler.create(kind="summary", sources=[source], now=start,
                                             period=PERIOD, expires=self.end+60,
                                             first_due=min(start+PERIOD, self.end))

    def step(self, grab, clock):
        worker = self._drain
        if worker is None:
            return self._step(grab, clock)
        if not worker.is_owner():
            raise RuntimeError("the inherited watch cannot take over its worker")
        with worker.lock:
            output = self._step(grab, clock, capture_disabled=worker.retired)
            # Not a finally/exit hook: exceptions and abruptly lost workers
            # never attest that their synchronous processing was drained.
            worker.after_step(self.scheduler, self.monitor["taskId"], int(clock()))
            return output

    def _step(self, grab, clock, *, capture_disabled=False):
        now = int(clock())
        plans = {p["taskId"]: p for p in self.scheduler.snapshot(now=now)}
        monitor = plans[self.monitor["taskId"]]
        summary = plans[self.summary["taskId"]]
        if capture_disabled and monitor["status"] != "stopped":
            # A retired worker must not progress a restored older snapshot.
            return []
        due = monitor["nextDue"]
        capture = not capture_disabled and due is not None and due <= now < self.end
        summary_due = summary["nextDue"] is not None and summary["nextDue"] <= now
        if not capture and not summary_due:
            return []
        evidence, events, signature = [], [], None
        eligible, checked = capture, now
        timeline = _CaptureClock(now) if capture else None
        stale_time = False

        def monitor_is_current():
            nonlocal checked, stale_time
            checked = int(clock())
            stale_time = not timeline.current(checked)
            if not now <= checked < self.end or stale_time:
                return False
            try:
                live, = self.scheduler.snapshot(now=checked, task_id=monitor["taskId"])
            except ValueError as exc:
                # A bad scheduler identity is not an ordinary unavailable frame.
                raise RuntimeError("cannot revalidate screen monitor scope") from exc
            return (live["status"] == "active" and live["taskRevision"] == monitor["taskRevision"]
                    and live["nextDue"] == due)

        if capture:
            try:
                image = grab()
                # Retire captures under a previous revision without interrupting
                # the independent summary, including pause/resume mid-capture.
                eligible = monitor_is_current()
                if eligible and image is not None:
                    signature = (monitor["taskRevision"], image.size, image.mode,
                                 hashlib.sha256(image.tobytes()).digest())
                    if signature != self.previous:
                        eligible = monitor_is_current()
                        if eligible:
                            text = recognize(image, may_start=monitor_is_current)
                            eligible = text is not None and monitor_is_current()
                            if eligible:
                                events = parse(text, self.scope.source_id, now)
            except (ValueError, OSError, subprocess.SubprocessError):
                signature = None
            finally:
                image = None
        finished = int(clock()) if eligible or not capture else checked
        if finished < now:
            return []
        if timeline is not None and (stale_time or not timeline.current(finished)):
            eligible = False
            self.previous = None
            # A long pause corroborated by elapsed time can bring a new
            # summary due. A wall-only jump cannot manufacture a new due slot;
            # use the initial instant for work that was already due.
            if not timeline.corroborates(finished):
                finished = now
            summary_due = summary["nextDue"] is not None and summary["nextDue"] <= finished
        eligible = eligible and finished < self.end
        if not eligible and not summary_due:
            return []
        if eligible:
            evidence.append(dict(projectId=self.scope.project_id, runId=self.scope.run_id,
                                 sourceId=self.scope.source_id, sourceKind="screen-ocr",
                                 evidenceId=uuid.uuid4().hex, observedAt=now,
                                 state="visible" if signature else "unavailable"))
        # Admission is checked under the existing short tick transaction; even
        # a control right after the read-only checks cannot publish stale
        # observation metadata in either lane. Never re-stamp captured evidence.
        try:
            if eligible:
                results = self.scheduler.tick(run_id=self.scope.run_id, now=now, observations=evidence,
                                              monitor_fence=(monitor["taskId"], monitor["taskRevision"], due))
            else:
                results = self.scheduler.tick(run_id=self.scope.run_id, now=finished, monitors=0)
        except ClockMovedBackwards:
            if not any(p["taskRevision"] != plans[p["taskId"]]["taskRevision"]
                       for p in self.scheduler.snapshot(now=finished) if p["taskId"] in plans):
                raise
            if not summary_due:
                return []
            # A later control may advance the shared clock during capture/OCR.
            # Try only the already-due summary against the actual time, once.
            try:
                results = self.scheduler.tick(run_id=self.scope.run_id, now=int(clock()), monitors=0)
            except ClockMovedBackwards:
                return []
        output = []
        for result in results:
            key = result["taskId"]
            if key not in (monitor["taskId"], summary["taskId"]):
                continue
            if plans[key]["taskRevision"] != result["taskRevision"]:
                continue
            if key == monitor["taskId"]:
                added, nearby = 0, []
                if events and result["status"] == "sources_visible":
                    projected, value = self._project_current(
                        result, monitor["expires"], clock,
                        lambda db, _: self._project_events(db, events, finished))
                    if not projected:
                        continue
                    added, nearby = value
                elif result["status"] == "sources_unavailable":
                    projected, _ = self._project_current(
                        result, monitor["expires"], clock,
                        lambda db, _: note_unavailable_sample(db, self.scope, now))
                    if not projected:
                        # A busy profile may lose a diagnostic. A concurrent stop
                        # must still fence the outgoing sample.
                        with self.scheduler.current_result(result, now=int(clock())) as current:
                            if not current:
                                continue
                else:
                    with self.scheduler.current_result(result, now=int(clock())) as current:
                        if not current:
                            continue
                self.previous = signature
                output.append(dict(state=result["status"], candidatesAdded=added, nearbyCandidates=nearby,
                                   skipped=result["skippedWindows"], at=now))
            else:
                segment = (result["due"] - self.start + PERIOD - 1) // PERIOD
                projected, report = self._project_current(
                    result, summary["expires"], clock,
                    lambda db, at: prepare_summary(db, self.scope, segment, at))
                if not projected:
                    continue
                if report is not None:
                    output.append(report)
            if key == summary["taskId"] and result["skippedWindows"]:
                self._prepare_skipped_local(result, segment, summary["expires"], clock)
        return output

    def _prepare_skipped_local(self, result, segment, expires, clock):
        # Catch up only the active deadlines coalesced by THIS tick. Never fill an
        # earlier crash hole or a paused interval. At most 11 old reports per run.
        first = max(1, segment - result["skippedWindows"])
        deadline = time.monotonic() + .20
        def out_of_budget():
            return time.monotonic() >= deadline

        for missed in range(first, segment):
            if out_of_budget():
                return
            checked = int(clock())
            try:
                with self.scheduler.current_result(result, now=checked) as current:
                    if not current or out_of_budget():
                        return
                    with self.agent._db() as db:
                        db.execute("PRAGMA busy_timeout=0")
                        db.set_progress_handler(out_of_budget, 500)
                        db.execute("BEGIN IMMEDIATE")
                        prepared = int(clock())
                        if not checked <= prepared < expires:
                            return
                        # Never forward these local rebuilds to the output consumer:
                        # it could type a duplicate/out-of-date row into another app.
                        prepare_summary(db, self.scope, missed, prepared, keep_late_counts=True)
                        if out_of_budget() or not prepared <= int(clock()) < expires:
                            db.rollback()
                            return
            except sqlite3.OperationalError as exc:
                # Losing the opportunistic writer slot/budget leaves the missing
                # checkpoint unknown. It cannot discard the CURRENT report.
                code = getattr(exc, "sqlite_errorcode", 0) & 0xff
                if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) or (
                        code == sqlite3.SQLITE_INTERRUPT and out_of_budget()):
                    return
                raise

    def _project_events(self, db, events, reviewed):
        added, changed, nearby = 0, set(), []
        for event in events:
            if self.start <= event[2] < self.end and observe(db, self.scope, *event, reviewed):
                added += 1
                changed.add(event[0])
        for segment in sorted({(e[2]-self.start)//PERIOD+1 for e in events
                               if e[0] in changed and self.start <= e[2] < self.end}):
            report = _report(db, self.scope.project_id, self.scope.run_id, segment)
            nearby.extend(e for e in report["nearby"] if e["eventId"] in changed)
        return added, nearby

    def _project_current(self, result, expires, clock, project):
        # Both databases retain scheduler -> profile order. Never wait for a
        # competing SQLite profile lock while holding the Stop/control lock.
        deadline = time.monotonic() + .20
        while True:
            checked = int(clock())
            with self.scheduler.current_result(result, now=checked) as current:
                if not current:
                    return False, None
                try:
                    with self.agent._db() as db:
                        # Applies to writer acquisition AND to commit when a reader
                        # prevents the profile lock from upgrading.
                        db.execute("PRAGMA busy_timeout=0")
                        db.execute("BEGIN IMMEDIATE")
                        at = int(clock())
                        if not checked <= at < expires:
                            return False, None
                        value = project(db, at)
                        if not at <= int(clock()) < expires:
                            db.rollback()
                            return False, None
                    return True, value
                except sqlite3.OperationalError as exc:
                    if (getattr(exc, "sqlite_errorcode", 0) & 0xff) not in (
                            sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                        raise
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                # No events or checkpoint were admitted. Do not advance the
                # change-detection cache or re-stamp pixels on a later tick.
                return False, None
            # Drop both locks, including the scheduler guard, before a bounded
            # wait. A retry must retest task revision, expiry and result identity.
            time.sleep(min(.010, remaining))
            if time.monotonic() >= deadline:
                return False, None


def _linux_new_run_profile(profile, project, run):
    """Check existing scope without creating a profile before the first grab."""
    state = profile / "state.sqlite3"
    if profile.is_symlink() or state.is_symlink():
        raise ValueError("not a private profile")
    if profile.exists():
        stat = profile.stat()
        if not profile.is_dir() or stat.st_uid != os.getuid() or stat.st_mode & 0o077:
            raise ValueError("not a private profile")
    if os.path.lexists(profile / f"watch-{run}.sqlite3"):
        raise ValueError("monitor already exists")
    if state.exists():
        def scope_check(db):
            tables = {row[0] for row in db.execute("""SELECT name FROM sqlite_master
                         WHERE type='table' AND name IN ('observation_project','observation_runs','observation_retired_runs')""")}
            if "observation_project" in tables:
                binding = db.execute("SELECT project FROM observation_project WHERE singleton=1").fetchone()
                if binding is not None and binding != (project,):
                    raise ValueError("wrong observation project")
            for table in ("observation_runs", "observation_retired_runs"):
                if table in tables and db.execute(f"SELECT 1 FROM {table} WHERE run=?", (run,)).fetchone():
                    raise ValueError("not a new run")
        _read(state, scope_check)


def _linux_capture_configuration():
    # Read only advertised configuration. Do not start a portal, connect to a
    # display, test a real window, or ask for authorization during preflight.
    missing = []
    display = None
    if sys.platform != "linux":
        missing.append("linux-required")
    else:
        if os.environ.get("WAYLAND_DISPLAY") or os.environ.get("XDG_SESSION_TYPE", "").casefold() == "wayland":
            missing.append("linux-wayland-unsupported")
        else:
            display = os.environ.get("DISPLAY")
            if not display:
                missing.append("linux-display-absent")
            elif not re.fullmatch(r"(?:unix)?:[0-9]{1,5}(?:\.[0-9]{1,3})?", display):
                missing.append("linux-nonlocal-display")
        try:
            from PIL import features
            if not features.check_feature("xcb"):
                missing.append("pillow-xcb-unavailable")
        except (ImportError, OSError, ValueError):
            missing.append("pillow-xcb-unavailable")
        if not shutil.which("tesseract"):
            missing.append("tesseract-unavailable")
    return (dict(kind="screen-watch-linux-preflight", backend="x11-visible-region",
                 configurationReady=not missing, captureValidated=False,
                 nativeWindowIdentityObserved=False, missing=missing),
            display if not missing else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true", help="Linux configuration check; no capture or run")
    parser.add_argument("--profile", type=Path)
    for name in ("project", "run", "source"):
        parser.add_argument("--"+name)
    parser.add_argument("--center", nargs=2, type=float)
    parser.add_argument("--radius", type=float)
    parser.add_argument("--box", nargs=4, type=int)
    parser.add_argument("--hours", type=int, choices=[1, *range(2, 25, 2)])
    parser.add_argument("--interval", type=int, default=3)
    parser.add_argument("--worker-drain-evidence", action="store_true",
                        help="Linux 工程选项：为新监看保留同一工作进程的处理排空凭据")
    args = parser.parse_args()
    if args.preflight:
        config, _ = _linux_capture_configuration()
        print(json.dumps(config))
        return 0 if config["configurationReady"] else 2
    required = ("profile", "project", "run", "source", "center", "radius", "box", "hours")
    unset = [f"--{name}" for name in required if getattr(args, name) is None]
    if unset:
        parser.error("monitoring requires " + ", ".join(unset))
    left, top, right, bottom = args.box
    if not (0 < right-left <= 4096 and 0 < bottom-top <= 2160):
        parser.error("invalid pixel rectangle")
    box = tuple(args.box)
    if sys.platform == "linux":
        config, display = _linux_capture_configuration()
        if display is None:
            parser.exit(2, "未开始 Linux 屏幕监看：" + "、".join(config["missing"]) + "。请运行 --preflight。\n")
        try:
            Scope(args.project, args.run, args.source, "screen-ocr")
        except ValueError as exc:
            parser.error(str(exc))
        lat, lon = args.center
        if not (-90 <= lat <= 90 and -180 <= lon <= 180 and 0 < args.radius <= 20040 and 1 <= args.interval <= 60):
            parser.error("invalid center, radius or interval")
        try:
            _linux_new_run_profile(args.profile, args.project, args.run)
        except (sqlite3.Error, OSError, ValueError):
            parser.error("Linux 监看需要私有档案、匹配项目和一个新的任务编号。")
        from PIL import ImageGrab
        # An explicit X11 address disables the fallback to screenshot tools.
        def grab():
            return ImageGrab.grab(bbox=box, xdisplay=display)
        try:
            probe = grab()
            probe.close()
        except OSError:
            parser.exit(2, "无法读取配置的本地 X11 可见区域；未创建监看任务。\n")
    else:
        if not shutil.which("tesseract"):
            parser.error("install Tesseract with English language data")
        from PIL import ImageGrab
        def grab():
            return ImageGrab.grab(bbox=box)
    watch = Watch(args.profile, args.project, args.run, args.source, int(time.time()),
                  args.hours*3600, args.center, args.radius, args.interval, worker_drain=args.worker_drain_evidence)
    print(json.dumps(dict(monitor=watch.monitor, summary=watch.summary)), flush=True)
    while True:
        for update in watch.step(grab, time.time):
            print(json.dumps(update, ensure_ascii=False), flush=True)
        if time.time() >= watch.end:
            # A capture straddling expiry was discarded. Flush the report only.
            for update in watch.step(None, time.time):
                print(json.dumps(update, ensure_ascii=False), flush=True)
            break
        time.sleep(0.5)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        pass
