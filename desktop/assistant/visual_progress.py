"""One local visual checkpoint: CLI status plus an explicitly selected, local-only next item."""
from contextlib import closing
import re
from desktop.control.readback import READBACK_NOTICES
import secrets
import sqlite3

from desktop.assistant.session import Assistant

QUERY = "查看看屏进度"
SAVE = "保存看屏下一项"
FORGET = "忘掉看屏进度"
_LIVE = {
    "open": "任务已启动，尚未记录模型请求。",
    "waiting_model": "准备请求或等待视觉模型回复。",
    "waiting_after_observation": "已看到新画面有变化，结果未核实；准备请求或等待模型重新判断。",
    "reviewing": "准备或等待本机核对，未执行当前提议。",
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


def _has_column(db):
    return any(row[1] == "next_item" for row in db.execute("PRAGMA table_info(visual_checkpoint)"))


def _row(db, *, body=False):
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='visual_checkpoint'").fetchone()
    if not exists:
        return None
    suffix = (",next_item" if _has_column(db) else ",NULL") if body else ""
    return db.execute("SELECT serial,nonce,outcome" + suffix + " FROM visual_checkpoint WHERE slot=1").fetchone()


def _owned_update(app, path, sql, parameters):
    """Apply one bounded status update to the opened profile, or none."""
    if not app._profile_file_current(path):
        return False
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=0)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if not app._profile_file_current(path):
            return False
        changed = db.execute(sql, parameters).rowcount
        if not app._profile_file_current(path):
            db.rollback()  # Returning from 'with db' alone would commit the pending UPDATE.
            return False
    return changed == 1 and app._profile_file_current(path)


def begin(profile_dir, *, dsh=False):
    # This callback receives no goal, model output, screenshot, action, coordinate or permit.
    app = Assistant(profile_dir / "state.sqlite3")
    path = app.path
    nonce = secrets.token_hex(16)
    with app._db(expected_path=path) as db:
        db.execute("BEGIN IMMEDIATE")
        if not app._profile_file_current(path):
            raise ValueError("profile changed")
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
        if not app._profile_file_current(path):
            raise ValueError("profile changed")  # roll back the new run, including its nonce

    def revoked():
        # A backup restored at the same path may retain the same run nonce.
        if not app._profile_file_current(path):
            return True
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=0)) as db:
            row = db.execute("""SELECT requested FROM visual_checkpoint c JOIN dsh_visual_veto v
                ON v.slot=c.slot AND v.nonce=c.nonce WHERE c.slot=1 AND c.nonce=?""", (nonce,)).fetchone()
        return row != (0,) or not app._profile_file_current(path)

    def record(outcome, *, live=False):
        allowed = _LIVE if live else _TERMINAL
        if type(outcome) is not str or outcome not in allowed or outcome == "open":
            raise ValueError("unknown visual status")
        # A checkpoint is best effort. Never wait for another profile writer
        # in the foreground capture, review or stop path.
        return _owned_update(app, path, f"""UPDATE visual_checkpoint SET outcome=?
            WHERE slot=1 AND nonce=? AND outcome IN ({_LIVE_SLOTS})""", (outcome, nonce, *_LIVE))

    return (record, revoked) if dsh else record


def request_stop(app, serial):
    """A local veto only. An old task number must never affect its successor."""
    path = app.path
    return _owned_update(app, path, f"""UPDATE dsh_visual_veto SET requested=1
        WHERE slot=1 AND nonce=(SELECT nonce FROM visual_checkpoint
            WHERE slot=1 AND serial=? AND outcome IN ({_LIVE_SLOTS}))""", (serial, *_LIVE))


def _scope(app, path):
    if app.path != path:
        raise ValueError("profile changed")
    return app._file_id(path)


def _get(app, path, *, body=False):
    identity = _scope(app, path)
    # Query must not create a database or a table and never waits behind a writer.
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=0)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        row = _row(db, body=body)
    if _scope(app, path) != identity:
        raise ValueError("profile changed")
    return identity, row


def witness(app, path):
    return _get(app, path)


def read(app, path, stamp=None):
    identity, row = _get(app, path, body=True)
    state = identity, row[:3] if row else None
    if stamp is not None and state != stamp:
        raise ValueError("visual checkpoint changed")
    if row is None or row[2] == "forgotten":
        return _NONE
    serial, _, outcome, item = row
    if type(serial) is not int or serial < 1 or type(outcome) is not str:
        raise ValueError("unknown visual receipt")
    if outcome in _LIVE:
        return (f"本机第 {serial} 次已记录的看屏任务：尚无结束回执。"
                f"最后记录：{_LIVE[outcome]}这条记录不能确认任务仍在运行。"
                "如需停止，请回原看屏终端按 Ctrl+C。此处只查询，不操作电脑。")
    if outcome not in _TERMINAL:
        raise ValueError("unknown visual receipt")
    saved = ("\n你录入的下一项（未执行、未核实）：" + item) if item is not None else ""
    help_text = f"\n可输入「{SAVE} {serial}：一句待办」保存或替换本机下一项；"
    return (f"本机第 {serial} 次已记录的看屏任务：{_TERMINAL[outcome]}{saved}\n"
            f"{_NEXT}{help_text}输入「{FORGET} {serial}」可删除本条和下一项。新运行会替换这条记录和下一项。")


def is_mutation(text):
    # Reserve the namespace to keep incomplete local requests out of chat/remote contexts.
    return text.lstrip().startswith((SAVE, FORGET))


def mutate(app, path, stamp, text, gate):
    # Exact, user-entered command after viewing this specific local record.
    s = text.strip()
    add = re.fullmatch(SAVE + r" ([1-9][0-9]{0,17})[：:]([^\r\n]+)", s)
    forget = re.fullmatch(FORGET + r" ([1-9][0-9]{0,17})", s)
    item = add[2].strip() if add else None
    if ((not add and not forget) or (add and (not 1 <= len(item) <= 120 or not item.isprintable()
                                             or item.endswith(("？", "?"))))):
        return "请查看进度后按明确格式输入编号和一句待办，或明确输入忘掉指令；没有修改。"
    serial = int((add or forget)[1])
    if stamp is None or stamp[1] is None or stamp[1][0] != serial or stamp[1][2] == "forgotten":
        return _CHANGED
    identity, expected = stamp
    if _scope(app, path) != identity:
        raise ValueError("profile changed")
    if expected[2] not in _LIVE and expected[2] not in _TERMINAL:
        return _CHANGED
    if add and expected[2] in _LIVE:
        return "这轮尚无结束回执，尚未保存下一项。"
    with app._db(expected_path=path) as db:
        # A short bound lets a routine concurrent dashboard read finish.
        # Never wait on the normal five-second profile budget at commit.
        db.execute("PRAGMA busy_timeout=35")
        db.execute("BEGIN IMMEDIATE")
        if _scope(app, path) != identity or _row(db) != expected:
            return _CHANGED
        with gate():
            if _scope(app, path) != identity:
                raise ValueError("profile changed")
            if not _has_column(db):
                db.execute("ALTER TABLE visual_checkpoint ADD COLUMN next_item TEXT")
            # Rotate the private witness so an older display cannot write or
            # republish prior content. No note update is allowed on open runs.
            db.execute("UPDATE visual_checkpoint SET outcome=?,next_item=?,nonce=? WHERE slot=1",
                       (expected[2] if add else "forgotten", item, secrets.token_hex(16)))
            db.commit()
    return ("已保存这条本机下一项。未执行、未核实；可重新查看进度。"
            if add else "已忘掉这条本机看屏进度和下一项。未重新执行任务。")
