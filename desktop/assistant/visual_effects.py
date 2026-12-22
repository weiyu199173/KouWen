"""Minimal local action facts. No goal, content, device token, coordinates or permit."""
from contextlib import closing
import sqlite3
from desktop.control.effect_boundary import PendingPreviousInput

LABELS = {
    "legacy_unknown": "旧格式只有阶段，无法证明是否投递、多少笔或何时发生；请先核实原应用，勿重发",
    "intent": "可能已投递，回执缺失，结果未知；先核实，勿重发",
    "unknown": "可能已部分投递，结果未知；先核实，勿重发",
    "submitted": "已提交本机输入系统，不代表应用完成，勿重发",
    "not_sent": "在投递前已拦下",
}


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS visual_input_receipt(
        run TEXT NOT NULL, step INTEGER NOT NULL, serial INTEGER NOT NULL,
        task_id TEXT, revision INTEGER, project TEXT, state TEXT NOT NULL,
        goal_verified INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(run,step))""")
    db.execute("""CREATE TABLE IF NOT EXISTS visual_input_writer(
        slot INTEGER PRIMARY KEY CHECK(slot=1), run TEXT NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS visual_input_project ON visual_input_receipt(project,serial,step)")
    # This opaque veto is not a record of what happened and is never queried as
    # evidence. Forgetting a displayed receipt must not re-enable a past effect.
    db.execute("""CREATE TABLE IF NOT EXISTS visual_input_hold(
        task_id TEXT PRIMARY KEY NOT NULL, revision INTEGER NOT NULL, run TEXT NOT NULL)""")


def available(db):
    return db.execute("""SELECT 1 FROM sqlite_master WHERE type='table'
                         AND name='visual_input_receipt'""").fetchone() is not None


def tracked(db, run):
    return (available(db) and db.execute("""SELECT 1 FROM sqlite_master WHERE type='table'
                AND name='visual_input_writer'""").fetchone() is not None and
            db.execute("SELECT run FROM visual_input_writer WHERE slot=1").fetchone() == (run,))


def receipts(db, project, requested=None):
    if not available(db):
        return ()
    if requested is not None:
        return tuple(db.execute("""SELECT run,serial,step,task_id,revision,state,goal_verified
            FROM visual_input_receipt WHERE project IS ? AND serial=? ORDER BY step DESC""", (project,requested)))
    return tuple(db.execute("""SELECT run,serial,step,task_id,revision,state,goal_verified
        FROM visual_input_receipt WHERE project IS ? ORDER BY serial DESC,step DESC LIMIT 24""", (project,)))


def describe(rows, requested=None):
    if not rows:
        return ""
    lines = ([f"本项目第 {requested} 轮的本机动作回执（只读）："] if requested is not None else
             ["本项目最近 24 笔以内的本机动作回执（只读）；更早的可输入「查看看屏进度 编号」："])
    for _, serial, step, task, rev, state, verified in rows:
        label = LABELS.get(state)
        if label is None:
            raise ValueError("unknown input receipt")
        scoped = f" · 委托 {task[:8]} 修订 {rev}" if task else ""
        number = f"#{step}" if step else "旧阶段"
        lines.append(f"第 {serial} 轮 {number}{scoped}：{label}" +
                     ("；当时用户另行核实了整轮目标，不等于逐笔效果已证实。" if verified else "。"))
    return "\n" + "\n".join(lines)


class Journal:
    def __init__(self, app, path, run, serial, link, live):
        self.app, self.path, self.run, self.serial = app, path, run, serial
        self.link, self.live, self.step = link, live, 0

    def reserve(self):
        self.step += 1
        step = self.step
        app, path, run = self.app, self.path, self.run
        task, revision, project = self.link or (None, None, None)
        def open_db():
            return sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=0)
        # The transaction ends before the driver's independent authority fence.
        # A busy/missing/replaced profile or ambiguous prior submission vetoes
        # delivery; a crash after commit leaves intent, never a replay command.
        with closing(open_db()) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            if not app._profile_file_current(path) or not self.live(db):
                return None
            if db.execute("""SELECT 1 FROM visual_input_receipt WHERE run=?
                             AND state IN ('intent','unknown') LIMIT 1""", (run,)).fetchone():
                raise PendingPreviousInput()
            if task is not None:
                hold = db.execute("SELECT run FROM visual_input_hold WHERE task_id=?", (task,)).fetchone()
                if hold is not None and hold != (run,):
                    raise PendingPreviousInput()
                db.execute("INSERT OR IGNORE INTO visual_input_hold VALUES(?,?,?)", (task,revision,run))
            db.execute("""INSERT INTO visual_input_receipt(run,step,serial,task_id,revision,project,state)
                          VALUES(?,?,?,?,?,?,'intent')""", (run,step,self.serial,task,revision,project))
            if not app._profile_file_current(path) or not self.live(db):
                raise ValueError("input owner changed")
        closed = False
        def finish(state):
            nonlocal closed
            if closed or state not in ("not_sent", "unknown", "submitted"):
                raise ValueError("retired input receipt")
            closed = True
            if not app._profile_file_current(path):
                raise ValueError("input profile changed")
            with closing(open_db()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                if not app._profile_file_current(path):
                    raise ValueError("input profile changed")
                changed = db.execute("""UPDATE visual_input_receipt SET state=? WHERE run=? AND step=?
                    AND task_id IS ? AND revision IS ? AND project IS ? AND state='intent'""",
                    (state,run,step,task,revision,project)).rowcount
                if changed != 1 or not app._profile_file_current(path):
                    raise ValueError("retired input receipt")
                if state == "not_sent" and not db.execute("""SELECT 1 FROM visual_input_receipt WHERE run=?
                        AND state!='not_sent' LIMIT 1""", (run,)).fetchone():
                    db.execute("DELETE FROM visual_input_hold WHERE task_id=? AND run=?", (task,run))
        return finish
