"""One local visual checkpoint: CLI status plus an explicitly selected, local-only next item."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import os
import re
from desktop.control.readback import READBACK_NOTICES
import secrets
import sqlite3
import time

from desktop.assistant.session import Assistant
from desktop.assistant import visual_effects

QUERY = "查看看屏进度"
SAVE = "保存看屏下一项"
FORGET = "忘掉看屏进度"
_LIVE = {
    "open": "任务已启动，尚未记录模型请求。",
    "waiting_model": "准备请求或等待视觉模型回复。",
    "waiting_after_observation": "已看到新画面有变化，结果未核实；准备请求或等待模型重新判断。",
    "reviewing": "最后记录为准备或等待本机核对；这不能证明尚未投递。",
    "reading_back": "已向本机输入系统提交操作，待读回；应用结果未核实。",
}
_LIVE_SLOTS = ",".join("?" for _ in _LIVE)
_TERMINAL = {
    "no_change": "等待期间画面未变，未重复发送，任务尚未核实。",
    "user_verified": "当时用户对照画面核实了目标；这不是对当前画面的验证。",
    "stopped": "已停止，之前的输入可能已生效，结果未核实。",
    "interrupted": "本机已停止；之前提交的输入可能已生效，已发出的模型请求可能仍在远端处理。",
    "wait_expired": "本机等待已到时限，未采用这次回复；此前若提交了输入，结果仍未核实。已发出的请求可能仍在远端处理。",
    "stale": "画面或焦点已失效，结果未核实。",
    "needs_user": "需要用户澄清，结果未核实。",
    "unverified": "输入结果未核实，不应重复提交。",
    **READBACK_NOTICES,
    # Older receipts did not distinguish a changed window from unbound focus.
    "readback_scope_unverified": "已提交输入，无法确认读回归属。请先核实原窗口，勿重复操作。",
    "text_input_unavailable": "当前目标不支持本次短文本输入；本步未输入。",
    "stale_review": "核对前目标失效，未执行本次提议。",
    "input_outcome_unknown": "尝试发送输入，结果未知，请先检查原窗口，勿重复提交。",
    "limit": "已到步骤上限，结果未核实。",
}
_NEXT = "如需继续，请重新启动看屏任务、重新授权并观察当前画面。查看进度不会操作电脑。"
_NONE = "这个本机档案中没有主动保存的看屏进度。"
_CHANGED = "这条看屏进度已变更或暂无法核对，请重新查看。"


class UnresolvedVisualOwnership(ValueError):
    """A pre-existing receipt has no provable owner; leave it untouched."""
    def __init__(self):
        super().__init__("原看屏进度归属无法核实。没有覆盖原记录或启动新任务；请先备份档案并核对。")


def _has_column(db):
    return any(row[1] == "next_item" for row in db.execute("PRAGMA table_info(visual_checkpoint)"))


def _table(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


@dataclass(frozen=True, slots=True)
class _View:
    serial: int
    run: str           # immutable for this run; never rotate on user edits
    outcome: str
    link: tuple | None # (task ID, revision, project); independent runs have no project
    display: str       # rolls with an edit/forget, not admission or ownership


@dataclass(frozen=True, slots=True)
class _Stamp:
    identity: tuple
    project: str | None
    view: _View | None
    effects: tuple = ()
    requested: int | None = None


@dataclass(frozen=True, slots=True, eq=False, repr=False)
class _LinkedClaimIdentity:
    """Identity from an already committed claim; not a current grant."""
    app: object
    task: object
    run: str
    serial: int
    link: tuple


def _valid_link(link):
    task_id, revision, project = link
    return (type(task_id) is str and re.fullmatch(r"[0-9a-f]{32}", task_id) is not None
            and type(revision) is int and 1 <= revision < (1 << 53)
            and (project is None or (type(project) is str and re.fullmatch(r"[\w.-]{1,64}", project))))


def _view(db):
    """Read metadata only. An unprovable owner is never a standalone receipt."""
    if not _table(db, "visual_checkpoint"):
        return None
    row = db.execute("SELECT serial,nonce,outcome FROM visual_checkpoint WHERE slot=1").fetchone()
    if row is None:
        return None
    serial, run, outcome = row
    if type(serial) is not int or serial < 1 or not isinstance(run, str) or not run or not isinstance(outcome, str):
        return None
    has_claim = _table(db, "visual_delegation")
    claim = (db.execute("SELECT nonce,task_id,revision,project FROM visual_delegation WHERE slot=1").fetchone()
             if has_claim else None)
    link = None
    if claim is not None and claim[0] == run:
        link = claim[1:]
        if not _valid_link(link) or not re.fullmatch(r"[0-9a-f]{32}", run):
            return None

    if _table(db, "visual_view_owner"):
        # Old writers do not know this ledger. Do not infer or repair a
        # disagreement, even if the row has the same human-facing number.
        proof = db.execute("""SELECT serial,run,kind,task_id,revision,project,display
            FROM visual_view_owner WHERE slot=1""").fetchone()
        expected = (serial, run, "linked", *link) if link else (serial, run, "standalone", None, None, None)
        if (proof is None or proof[:-1] != expected or type(proof[-1]) is not str
                or not re.fullmatch(r"[0-9a-f]{32}", proof[-1])):
            return None
        display = proof[-1]
    else:
        # Old schema: an exact linked nonce proves its owner. Without a
        # claim table a legacy standalone is unscoped. With any unmatched
        # claim there is no way to distinguish a replaced independent run
        # from an orphaned linked note: leave it untouched and invisible.
        if has_claim and not link:
            return None
        display = run
    return _View(serial, run, outcome, link, display)


def no_submit_checkpoint_in(app,db,task):
    """Exact durable terminal zero-submit proof, NOT a native lease receipt.

    Only the original current linked writer/view can prove a refusal.
    Missing, replaced or ambiguous journal/owner state cannot be a zero.
    Caller supplies its own read or write transaction and task authority.
    """
    from . import delegation
    try:
        if (type(task) is not delegation.Delegation or task.backend_only or
                delegation._scope(app)!=(task.profile_path,task.profile_identity)):return False
        main=next((row[2] for row in db.execute("PRAGMA database_list") if row[1]=="main"),"")
        from pathlib import Path
        if not main or Path(main).resolve()!=app.path.resolve():return False
        if not _table(db,"visual_delegation") or not _table(db,"visual_view_owner") or not _table(db,"visual_input_hold"):return False
        view=_view(db)
        if (view is None or view.link!=(task.task_id,task.revision,task.project) or
                view.outcome not in ("stale_review","unverified") or not visual_effects.tracked(db,view.run)):return False
        rows=db.execute("""SELECT run,serial,task_id,revision,project,state,goal_verified
            FROM visual_input_receipt WHERE run=? OR task_id=?""",(view.run,task.task_id)).fetchall()
        if any(r!=(view.run,view.serial,task.task_id,task.revision,task.project,"not_sent",0) for r in rows):return False
        if db.execute("SELECT 1 FROM visual_input_hold WHERE run=? OR task_id=?",(view.run,task.task_id)).fetchone():return False
        return app._profile_file_current(app.path)
    except (OSError,ValueError,TypeError,sqlite3.Error):return False


def known_submitted_checkpoint_in(app,db,task,*,submitted_count=None):
    """Positive, completely tracked old known-submitted batch receipt.

    Input was submitted, NOT a verified goal. Keep its semantic hold and
    all prior receipts. Native physical cleanup/unbind must independently be
    confirmed by the original live worker; this predicate never grants it.
    """
    from . import delegation
    try:
        if (type(task) is not delegation.Delegation or task.backend_only or
                delegation._scope(app)!=(task.profile_path,task.profile_identity) or
                submitted_count is not None and (type(submitted_count) is not int or submitted_count<=0)):return False
        from pathlib import Path
        main=next((row[2] for row in db.execute("PRAGMA database_list") if row[1]=="main"),"")
        if not main or Path(main).resolve()!=app.path.resolve():return False
        if not all(_table(db,n) for n in ("visual_delegation","visual_view_owner","visual_input_hold")):return False
        view=_view(db)
        if (view is None or view.link!=(task.task_id,task.revision,task.project) or
                view.outcome not in ("stale_review","unverified") or not visual_effects.tracked(db,view.run)):return False
        rows=db.execute("""SELECT run,serial,task_id,revision,project,state,goal_verified
            FROM visual_input_receipt WHERE run=? OR task_id=?""",(view.run,task.task_id)).fetchall()
        ownership=(view.run,view.serial,task.task_id,task.revision,task.project)
        if not rows or any(r[:5]!=ownership or r[5] not in ("not_sent","submitted") or r[6]!=0 for r in rows):return False
        count=sum(r[5]=="submitted" for r in rows)
        if not count or submitted_count is not None and submitted_count!=count:return False
        hold=db.execute("SELECT task_id,revision,run FROM visual_input_hold WHERE run=? OR task_id=?",(view.run,task.task_id)).fetchall()
        return hold==[(task.task_id,task.revision,view.run)] and app._profile_file_current(app.path)
    except (OSError,ValueError,TypeError,sqlite3.Error):return False


def _stamp_in(db, identity, project, requested=None):
    view = _view(db)
    if view is not None and (view.link[2] if view.link else None) != project:
        view = None
    if requested is not None and view is not None and view.serial != requested:
        view = None
    return _Stamp(identity, project, view, visual_effects.receipts(db, project, requested), requested)


def _bind_view(db, serial, run, link):
    db.execute("""CREATE TABLE IF NOT EXISTS visual_view_owner(
        slot INTEGER PRIMARY KEY CHECK(slot=1), serial INTEGER NOT NULL, run TEXT NOT NULL, kind TEXT NOT NULL,
        task_id TEXT, revision INTEGER, project TEXT, display TEXT NOT NULL)""")
    owner = ("linked", *link) if link else ("standalone", None, None, None)
    display = secrets.token_hex(16)
    db.execute("INSERT OR REPLACE INTO visual_view_owner VALUES (1,?,?,?,?,?,?,?)",
               (serial, run, *owner, display))
    return display


def _visual_marker(app, nonce):
    if type(nonce) is not str or not re.fullmatch(r"[0-9a-f]{32}", nonce):
        raise ValueError("invalid local visual nonce")
    dev, ino = app._opened_file_id
    return app.path.parent / f".dsh-visual-stop-{dev:x}-{ino:x}-{nonce}"


def _latched(marker):
    try:
        marker.lstat()
    except FileNotFoundError:
        return False
    return True


def _owned_update(app, path, sql, parameters, *, guard=None, on_busy=None, after=None, linked_live=False):
    """Apply one bounded status update to the opened profile, or none."""
    if not app._profile_file_current(path):
        return False
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=0)) as db, db:
        try:
            db.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            if (on_busy is None or exc.sqlite_errorcode not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
                    or not app._profile_file_current(path)):
                raise
            return on_busy(db) and app._profile_file_current(path)
        if not app._profile_file_current(path) or (guard is not None and not guard(db)):
            return False
        changed = db.execute(sql, parameters).rowcount
        if changed == 1 and after is not None:
            after(db)
        if not app._profile_file_current(path) or (guard is not None and not guard(db)):
            db.rollback()  # Returning from 'with db' alone would commit the pending UPDATE.
            return False
        if linked_live:
            # We already own the writer. Let a brief snapshot reader finish
            # before COMMIT, never retry the operation or wait for a writer.
            db.execute("PRAGMA busy_timeout=20")
    return changed == 1 and app._profile_file_current(path)


def begin(profile_dir, *, dsh=False):
    # This callback receives no goal, model output, screenshot, action, coordinate or permit.
    app = Assistant(profile_dir / "state.sqlite3")
    return _begin(app, dsh=dsh)


def begin_linked(app, task):
    """Attach to one already confirmed task revision. Never select a successor."""
    from desktop.assistant import delegation
    if not delegation.responsive(app, task):
        raise ValueError("original host unavailable")
    return _begin(app, dsh=True, task=task)


def claimed_in(db, task):
    """Did this revision ever attach? Keep its opaque claim even if a standalone run replaces progress."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='visual_delegation'").fetchone():
        return False
    return db.execute("SELECT task_id,revision FROM visual_delegation WHERE slot=1").fetchone() == (
        task.task_id, task.revision)


def _begin(app, *, dsh, task=None):
    from desktop.assistant import delegation
    path = app.path
    nonce = secrets.token_hex(16)
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=0)) as db, db:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        if not app._profile_file_current(path) or (task is not None and not delegation.current_in(app, db, task)):
            raise ValueError("profile or delegation changed")
        if (_table(db, "visual_checkpoint") and
                db.execute("SELECT 1 FROM visual_checkpoint WHERE slot=1").fetchone() and _view(db) is None):
            raise UnresolvedVisualOwnership()
        # Migrate only a demonstrably owned legacy row. The old pre/post
        # callback cannot prove absence of an effect (even at "reviewing").
        prior = _view(db)
        tracked = prior is not None and visual_effects.tracked(db, prior.run)
        visual_effects.setup(db)
        if prior is not None and not tracked and prior.outcome != "user_verified":
            prior_task, prior_rev, prior_project = prior.link or (None, None, None)
            if prior.outcome != "forgotten":
                db.execute("""INSERT OR IGNORE INTO visual_input_receipt(run,step,serial,task_id,revision,project,state)
                              VALUES(?,0,?,?,?,?, 'legacy_unknown')""",
                           (prior.run,prior.serial,prior_task,prior_rev,prior_project))
            # A forgotten linked legacy run has no trustworthy zero-post fact.
            # Retain only the opaque veto, never restore a user-deleted receipt.
            if prior_task is not None:
                db.execute("INSERT OR IGNORE INTO visual_input_hold VALUES(?,?,?)",
                           (prior_task,prior_rev,prior.run))
        if task is not None and claimed_in(db, task):
            raise ValueError("visual revision has already been attached; do not replay")
        db.execute("""CREATE TABLE IF NOT EXISTS visual_checkpoint(
            slot INTEGER PRIMARY KEY CHECK(slot=1), serial INTEGER NOT NULL,
            nonce TEXT NOT NULL, outcome TEXT NOT NULL, next_item TEXT)""")
        if not _has_column(db):
            db.execute("ALTER TABLE visual_checkpoint ADD COLUMN next_item TEXT")
        db.execute("""INSERT INTO visual_checkpoint(slot,serial,nonce,outcome) VALUES(1,1,?,'open')
            ON CONFLICT(slot) DO UPDATE SET serial=serial+1,nonce=excluded.nonce,outcome='open',next_item=NULL""",(nonce,))

        if dsh:
            db.execute("""CREATE TABLE IF NOT EXISTS dsh_visual_veto(
                slot INTEGER PRIMARY KEY CHECK(slot=1), nonce TEXT NOT NULL, requested INTEGER NOT NULL)""")
            db.execute("INSERT OR REPLACE INTO dsh_visual_veto VALUES(1,?,0)", (nonce,))
        if task is not None:
            # Task references only. No raw speech, goal, pixels, input or reusable permit.
            db.execute("""CREATE TABLE IF NOT EXISTS visual_delegation(
                slot INTEGER PRIMARY KEY CHECK(slot=1), nonce TEXT NOT NULL,
                task_id TEXT NOT NULL, revision INTEGER NOT NULL, project TEXT)""")
            db.execute("INSERT OR REPLACE INTO visual_delegation VALUES(1,?,?,?,?)",
                       (nonce, task.task_id, task.revision, task.project))
        link = (task.task_id, task.revision, task.project) if task is not None else None
        serial = db.execute("SELECT serial FROM visual_checkpoint WHERE slot=1").fetchone()[0]
        _bind_view(db, serial, nonce, link)
        db.execute("INSERT OR REPLACE INTO visual_input_writer VALUES(1,?)", (nonce,))
        if task is not None:
            db.execute("PRAGMA busy_timeout=20")  # linked metadata commit only
        if not app._profile_file_current(path):
            raise ValueError("profile changed")  # roll back checkpoint, claim and view together

    marker = _visual_marker(app, nonce) if task is not None else None

    def owned(db):
        view = _view(db)
        return (view is not None and view.serial == serial and view.run == nonce and view.link == link
                and view.outcome != "forgotten")

    def selected(db):
        return (owned(db) and (marker is None or not _latched(marker))
                and (not dsh or db.execute("SELECT requested FROM dsh_visual_veto WHERE slot=1 AND nonce=?", (nonce,)).fetchone() == (0,))
                and (task is None or delegation.current_in(app, db, task)))

    def running(db):
        return selected(db) and db.execute(
            f"SELECT 1 FROM visual_checkpoint WHERE slot=1 AND nonce=? AND outcome IN ({_LIVE_SLOTS})",
            (nonce, *_LIVE)).fetchone() == (1,)

    @contextmanager
    def effect_gate():
        # Serialize only the actual device submission against pause/revise/revoke.
        # Never wait for another writer and never hold this fence while awaiting the
        # model, capturing the screen or asking the user. No consent is conferred.
        db = None
        admitted = False
        try:
            try:
                db = sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=0)
                db.execute("BEGIN IMMEDIATE")
                admitted = app._profile_file_current(path) and running(db)
            except (OSError, ValueError, sqlite3.Error):
                pass
            yield admitted
        finally:
            if db is not None:
                db.close()  # read-only checks in this transaction

    journal = visual_effects.Journal(app, path, nonce, serial, link, running)
    def reserve():
        finish = journal.reserve()
        if finish is not None and task is not None:
            if not delegation.responsive(app, task):
                finish("not_sent")
                return None
            # A long native ready()/display-server delay after the one-shot
            # owner reply also vetoes the old proposal. Initial full handshake
            # remains outside all device/SQLite gates.
            until = time.monotonic_ns() + 200_000_000
            def within():
                return time.monotonic_ns() < until and delegation.current(app, task) and time.monotonic_ns() < until
            def final_ack():
                # Last check AFTER expensive platform readiness, not an old
                # heartbeat. The answering Host uses a nonblocking lock and
                # read-only metadata. Do not wait on HTTP, UI, stop or SDK.
                nonlocal until
                from . import host_life
                started = time.monotonic_ns()
                if not within():return False
                # The original physical-only binding has no business Host
                # row or dsh_host_life entry. Demand a fresh response from the
                # exact current actual Root/Freefall native owner instead.
                # Keep all existing final native time and profile fences.
                confirmed=(delegation.confirm_native_session(app,task,final=True)
                           if task.native_only is True else host_life.challenge(app,task,final=True))
                if not confirmed:return False
                # Scheduling or a slow last foreground sample must not turn
                # a positive short response into a reusable dispatch window.
                until = min(until, started + int(host_life.FINAL_SECONDS * 1e9),
                            time.monotonic_ns() + 20_000_000)
                return within()
            finish.owner_current, finish.owner_confirm = within, final_ack
            finish.owner_deadline_ns = lambda: until  # exact existing aperture, never extended
        return finish
    effect_gate.reserve = reserve

    if task is not None:
        claim_identity = _LinkedClaimIdentity(app, task, nonce, serial, link)

        def linked_identity(expected_app, expected_task):
            # No additional journal transaction. This is the exact identity
            # returned by the existing committed begin, never a live proof.
            return claim_identity if expected_app is app and expected_task is task else None

        effect_gate.linked_identity = linked_identity

        def matches_linked_stamp(expected_app, expected_task, stamp, *, active):
            """Fresh read-only proof from this exact linked fence, never reserve.

            A presentation snapshot is not admission. Recheck the original
            nonce/serial/owner, live stop veto and complete observed checkpoint
            in one bounded read. Terminal matching is for retirement only,
            not an active task or successful effect.
            """
            if (expected_app is not app or expected_task is not task
                    or type(active) is not bool or type(stamp) is not _Stamp
                    or stamp.project != task.project or stamp.view is None
                    or stamp.view.run != nonce or stamp.view.serial != serial
                    or stamp.view.link != link):
                return False
            try:
                with _read_tx(app, path) as (db, identity):
                    if _stamp_in(db, identity, task.project, stamp.requested) != stamp:
                        return False
                    if not (running(db) if active else owned(db) and stamp.view.outcome in _TERMINAL):
                        return False
                # A concurrent linked stop may latch while a SQLite writer
                # owns the slot. The read-only proof must see this veto too.
                return (app._profile_file_current(path)
                        and (not active or not _latched(marker) and not delegation._marked(task)))
            except (OSError, ValueError, sqlite3.Error):
                return False
        effect_gate.matches_linked_stamp = matches_linked_stamp

    def revoked():
        # A backup restored at the same path may retain the same run nonce.
        if not app._profile_file_current(path):
            return True
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=0)) as db:
            db.execute("BEGIN")
            valid = selected(db) if task is None else running(db)
        return not valid or not app._profile_file_current(path)

    if task is not None and task.native_only is True:
        def native_lifetime_current(expected_app,expected_task):
            # Only the exact original run's own local Stop marker. The
            # actual protected frame and input gates still use revoked().
            if expected_app is not app or expected_task is not task:return False
            try:return not _latched(marker) and delegation.native_lifetime_current(app,task)
            except (OSError,ValueError):return False
        revoked.native_lifetime_current=native_lifetime_current

    def record(outcome, *, live=False):
        allowed = _LIVE if live else _TERMINAL
        if type(outcome) is not str or outcome not in allowed or outcome == "open":
            raise ValueError("unknown visual status")
        # A checkpoint is best effort. Never wait for another profile writer
        # in the foreground capture, review or stop path.
        sql = f"""UPDATE visual_checkpoint SET outcome=?
            WHERE slot=1 AND nonce=? AND outcome IN ({_LIVE_SLOTS})"""
        # No old approval or cached heartbeat can publish human-verified
        # success for a disappeared/frozen owner. Do not hold the writer
        # while waiting for the owner to acknowledge this inspection.
        answer_current = (outcome != "user_verified" or task is None or delegation.responsive(app, task))
        def recordable(db):
            if not answer_current:
                return False
            if not (selected(db) if task is not None or (dsh and outcome == "user_verified") else owned(db)):
                return False
            return (outcome != "user_verified" or not db.execute(
                "SELECT 1 FROM visual_input_receipt WHERE run=? AND state IN ('intent','unknown') LIMIT 1",
                (nonce,)).fetchone())
        def verified_goal(db):
            db.execute("UPDATE visual_input_receipt SET goal_verified=1 WHERE run=?", (nonce,))
            db.execute("DELETE FROM visual_input_hold WHERE run=?", (nonce,))
        ok = _owned_update(app, path, sql, (outcome, nonce, *_LIVE), guard=recordable,
                           after=verified_goal if outcome == "user_verified" else None,
                           linked_live=task is not None and live)
        if not ok and task is not None and not live:
            # An input may already have crossed the local commit gate. Never turn
            # stale success into a verified outcome; only retire our own old nonce.
            _owned_update(app, path, sql, ("interrupted", nonce, *_LIVE), guard=lambda db: owned(db) and (not selected(db) or not answer_current))
        return ok

    record.input_fence = effect_gate
    if task is not None:
        return record, revoked, effect_gate
    return (record, revoked) if dsh else record


def request_stop(app, serial, *, project=None):
    """Stop only the displayed project's numbered run; None is not a wildcard."""
    if type(serial) is not int or not 0 < serial < (1 << 63):
        return False
    path = app.path
    def project_ok(db):
        view = _view(db)
        return (view is not None and view.serial == serial and view.outcome in _LIVE
                and (view.link[2] if view.link else None) == project and _table(db, "dsh_visual_veto"))

    def busy_linked_stop(db):
        # The in-flight driver's writer fence must not let a second proposal
        # through after an explicit stop. Prove the exact *live* linked nonce
        # with a non-waiting read; a wrong number never stops its successor.
        db.execute("BEGIN")
        if not project_ok(db) or not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='visual_delegation'").fetchone():
            return False
        row = db.execute(f"""SELECT c.nonce FROM visual_checkpoint c JOIN visual_delegation a
            ON c.slot=a.slot AND c.nonce=a.nonce JOIN dsh_visual_veto v ON c.slot=v.slot AND c.nonce=v.nonce
            WHERE c.slot=1 AND c.serial=? AND c.outcome IN ({_LIVE_SLOTS})""", (serial, *_LIVE)).fetchone()
        if not row or not app._profile_file_current(path):
            return False
        marker = _visual_marker(app, row[0])
        try:
            fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
        except FileExistsError:
            return _latched(marker)
        os.close(fd)
        return True

    def latch_native_stop(db):
        # The old numbered Stop entry can still address an exact current
        # native run. Its ordinary successful DB write must also latch the
        # same immediate local veto as the legacy busy-stop path.
        from . import delegation
        owner=getattr(app,"_native_session_owner",None)
        task=getattr(owner,"task",None);view=_view(db)
        if (type(task) is delegation.Delegation and task.native_only is True
                and delegation._own_native(app,task) is owner and view is not None
                and view.serial==serial and view.link==(task.task_id,task.revision,task.project)):
            marker=_visual_marker(app,view.run)
            try:fd=os.open(marker,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            except FileExistsError:return
            os.close(fd)
    return _owned_update(app, path, f"""UPDATE dsh_visual_veto SET requested=1
        WHERE slot=1 AND nonce=(SELECT nonce FROM visual_checkpoint
            WHERE slot=1 AND serial=? AND outcome IN ({_LIVE_SLOTS}))""", (serial, *_LIVE), guard=project_ok, on_busy=busy_linked_stop, after=latch_native_stop)


def _scope(app, path):
    if app.path != path or path.is_symlink() or path.parent.is_symlink() or not app._profile_file_current(path):
        raise ValueError("profile changed")
    return app._file_id(path)


@contextmanager
def _read_tx(app, path):
    identity = _scope(app, path)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=0)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if _scope(app, path) != identity:
            raise ValueError("profile changed")
        yield db, identity
        if _scope(app, path) != identity:
            raise ValueError("profile changed")


def is_query(cmd):
    return cmd.startswith(QUERY)


def query_serial(cmd):
    match = re.fullmatch(QUERY + r"(?: ([1-9][0-9]{0,17}))?", cmd)
    if not match:
        raise ValueError("invalid visual query")
    return int(match[1]) if match[1] else None


def witness(app, path, *, project=None, requested=None):
    if requested is not None and (type(requested) is not int or not 0 < requested < 10**18):
        raise ValueError("invalid visual serial")
    with _read_tx(app, path) as (db, identity):
        return _stamp_in(db, identity, project, requested)


def with_current_view(app, path, stamp, project_view, *, project=None):
    """Short projection under the caller's Host lock, not a lease after return.

    Only rollback-journal DELETE mode pins the committed version here; reject
    other modes rather than changing the user's database configuration.
    """
    with _read_tx(app, path) as (db, identity):
        if (db.execute("PRAGMA journal_mode").fetchone() != ("delete",)
                or _stamp_in(db, identity, project, stamp.requested) != stamp or _scope(app, path) != identity):
            raise ValueError("visual checkpoint changed")
        return project_view()


def read(app, path, stamp=None, *, project=None):
    with _read_tx(app, path) as (db, identity):
        current = _stamp_in(db, identity, project, stamp.requested if stamp is not None else None)
        if stamp is not None and current != stamp:
            raise ValueError("visual checkpoint changed")
        view = current.view
        facts = visual_effects.describe(current.effects, current.requested)
        if view is None or view.outcome == "forgotten":
            if current.effects:
                return facts.lstrip()
            return _NONE
        if not visual_effects.tracked(db, view.run) and view.outcome not in ("forgotten", "user_verified"):
            facts = "\n旧版仅有阶段记录，不能确定是否或多少输入已投递；请先核对原应用，勿重发。" + facts
        # Select the private body only after proving ownership, in the same snapshot.
        item = (db.execute("SELECT next_item FROM visual_checkpoint WHERE slot=1").fetchone()[0]
                if _has_column(db) else None)
    serial, outcome, linked = view.serial, view.outcome, view.link
    if type(serial) is not int or serial < 1 or type(outcome) is not str:
        raise ValueError("unknown visual receipt")
    label = ""
    if linked is not None:
        task_id, revision, _ = linked
        if (type(task_id) is not str or not re.fullmatch("[0-9a-f]{32}", task_id)
                or type(revision) is not int or not 1 <= revision <= (1 << 53) - 1):
            raise ValueError("invalid visual delegation receipt")
        label = f"（DSH 委托 {task_id[:8]} · 修订 {revision}）"
    if outcome in _LIVE:
        # A linked record can come from either the pet or the CLI. It
        # records the delegation, not which UI is still open.
        stop_help = ("若从小黑洞发起，请在原核对页撤回本次许可；若从终端发起，请回原终端按 Ctrl+C。"
                     if linked is not None else "如需停止，请回原看屏终端按 Ctrl+C。")
        return (f"本机第 {serial} 次已记录的看屏任务{label}：尚无结束回执。"
                f"最后记录：{_LIVE[outcome]}这条记录不能确认任务仍在运行。"
                + stop_help + "此处只查询，不操作电脑。" + facts)
    if outcome not in _TERMINAL:
        raise ValueError("unknown visual receipt")
    saved = ("\n你录入的下一项（未执行、未核实）：" + item) if item is not None else ""
    help_text = f"\n可输入「{SAVE} {serial}：一句待办」保存或替换本机下一项；"
    return (f"本机第 {serial} 次已记录的看屏任务{label}：{_TERMINAL[outcome]}{saved}\n"
            f"{_NEXT}{help_text}输入「{FORGET} {serial}」可删除本条和下一项。新运行会替换阶段与下一项；最小动作回执保留在原项目，可按轮次忘掉。" + facts)


def is_mutation(text):
    # Reserve the namespace to keep incomplete local requests out of chat/remote contexts.
    return text.lstrip().startswith((SAVE, FORGET))


def mutate(app, path, stamp, text, gate, *, project=None):
    # Exact, user-entered command after viewing this specific local record.
    s = text.strip()
    add = re.fullmatch(SAVE + r" ([1-9][0-9]{0,17})[：:]([^\r\n]+)", s)
    forget = re.fullmatch(FORGET + r" ([1-9][0-9]{0,17})", s)
    item = add[2].strip() if add else None
    if ((not add and not forget) or (add and (not 1 <= len(item) <= 120 or not item.isprintable()
                                             or item.endswith(("？", "?"))))):
        return "请查看进度后按明确格式输入编号和一句待办，或明确输入忘掉指令；没有修改。"
    serial = int((add or forget)[1])
    if (forget and isinstance(stamp, _Stamp) and stamp.project == project
            and (stamp.view is None or stamp.view.serial != serial)
            and any(row[1] == serial for row in stamp.effects)):
        with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=.035)) as db, db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            with gate():
                if _stamp_in(db, _scope(app, path), project, stamp.requested) != stamp:
                    return _CHANGED
                db.execute("DELETE FROM visual_input_receipt WHERE project IS ? AND serial=?", (project, serial))
                if _scope(app, path) != stamp.identity:
                    raise ValueError("profile changed")
                db.commit()
        return "已忘掉所选历史动作回执。未重发或恢复旧许可。"
    if (not isinstance(stamp, _Stamp) or stamp.project != project or stamp.view is None
            or stamp.view.serial != serial or stamp.view.outcome == "forgotten"):
        return _CHANGED
    expected = stamp.view
    if expected.outcome not in _LIVE and expected.outcome not in _TERMINAL:
        return _CHANGED
    if _scope(app, path) != stamp.identity:
        raise ValueError("profile changed")
    # Never recreate a deleted/replaced profile. Hold the Host gate until commit.
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=.035)) as db, db:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        if _stamp_in(db, _scope(app, path), project, stamp.requested) != stamp:
            return _CHANGED
        with gate():
            if _scope(app, path) != stamp.identity:
                raise ValueError("profile changed")
            if add and expected.outcome in _LIVE:
                return "这轮尚无结束回执，尚未保存下一项。"
            if not _has_column(db):
                db.execute("ALTER TABLE visual_checkpoint ADD COLUMN next_item TEXT")
            new_outcome = expected.outcome if add else "forgotten"
            changed = db.execute("UPDATE visual_checkpoint SET outcome=?,next_item=? WHERE slot=1 AND serial=? AND nonce=?",
                                 (new_outcome, item, serial, expected.run))
            if changed.rowcount != 1:
                raise ValueError("visual checkpoint changed")
            # For a proven legacy receipt, install provenance only on an
            # explicitly authorized write. Never replace the historical claim.
            if _table(db, "visual_view_owner"):
                display = secrets.token_hex(16)
                changed = db.execute("UPDATE visual_view_owner SET display=? WHERE slot=1 AND serial=? AND run=? AND display=?",
                                     (display, serial, expected.run, expected.display))
                if changed.rowcount != 1:
                    raise ValueError("visual checkpoint changed")
            else:
                display = _bind_view(db, serial, expected.run, expected.link)
            if forget and visual_effects.available(db):
                db.execute("DELETE FROM visual_input_receipt WHERE run=? AND project IS ?", (expected.run, project))
            saved = _View(serial, expected.run, new_outcome, expected.link, display)
            if _stamp_in(db, _scope(app, path), project, stamp.requested) != _Stamp(
                    stamp.identity, project, saved, visual_effects.receipts(db, project, stamp.requested), stamp.requested):
                raise ValueError("visual checkpoint changed")
            db.commit()
            if _scope(app, path) != stamp.identity:
                raise ValueError("profile changed")
    return ("已保存这条本机下一项。未执行、未核实；可重新查看进度。"
            if add else "已忘掉这条本机看屏进度和下一项。未重新执行任务。")
