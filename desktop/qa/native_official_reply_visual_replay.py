"""Read-only visual replay of one already-observed real ordinary text reply.

The original alive Host holds the actual answer in memory, not in its
metadata SQLite. Require the owner's separately authorized, exact currently
visible reply on stdin, plus a private complete backup of that one paired
temporary SQLite. Never read a DSH profile, Key, other history or send a
message; no actual model, microphone, screen, executor or DSH created.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
from tempfile import TemporaryDirectory

from desktop.assistant import Assistant
from desktop.host import Host, make_server, serve_native
from desktop.qa.pet_brief_native_fixture import ReadOnlyFixtureHandler
from desktop.native.linux_overlay import prepare_startup

_EVENTS=["accepted","handoff","sdk_received","model_step","text_formed","reply"]
_PREFIX="DSH 文字建议 · "
_TASK_ID=re.compile(r"[a-f0-9]{32}\Z")


def observed_reply(backup:Path, visible_detail:str):
    """Verify the fixed original receipt metadata; not a new result."""
    p=Path(backup)
    if not p.is_absolute() or p.resolve()!=p or p.is_symlink():raise ValueError("Only exact private backup")
    st=p.stat()
    if (not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or
            stat.S_IMODE(st.st_mode)&0o077 or st.st_size>16*1024*1024):
        raise ValueError("Only exact private backup")
    if (not isinstance(visible_detail,str) or not visible_detail.startswith(_PREFIX)
            or not visible_detail[len(_PREFIX):].strip() or len(visible_detail.encode("utf-8"))>16384):
        raise ValueError("Require original currently visible reply, not a constructed answer")
    # A complete sqlite backup is a single standalone snapshot. Immutable
    # read-only mode never opens someone's official profile or rewrites it.
    with sqlite3.connect(p.as_uri()+"?mode=ro&immutable=1",uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        rows=db.execute("""SELECT task_id,revision,turn,text_events FROM observed_dsh_turn
            WHERE kind='text' AND receiver='deepseek' AND status='reply'
              AND team_state IS NULL AND team_source IS NULL LIMIT 2""").fetchall()
    if len(rows)!=1:raise ValueError("Require exactly one original observed reply")
    task_id,revision,turn,events=rows[0]
    if not _TASK_ID.fullmatch(str(task_id)) or type(revision) is not int or revision!=1 or type(turn) is not int or turn!=1:
        raise ValueError("Require original one-shot paired receipt")
    if json.loads(events)!=_EVENTS:raise ValueError("Require complete actual original stage sequence")
    return {
        "phase":"done","taskId":None,"receiptCurrent":False,
        "replySource":"dsh_text_reply","detail":visible_detail,
        "dshTextOnly":True,"dshTextReceiver":"deepseek","dshPreview":None,
        "dshTask":{"taskId":task_id,"revision":revision,"paused":False},
        "dshTextTurn":{"taskId":task_id,"revision":revision,"turn":turn,
            "status":"reply","events":[{"sequence":i+1,"stage":stage} for i,stage in enumerate(_EVENTS)]},
        "officialReplyVisualReplay":True,
    }


class ReadOnlyReplyVisualHost(Host):
    def __init__(self,assistant,state):
        super().__init__(assistant)
        self.replay=state
        self.command_count=0

    def snapshot(self,*,native=False):
        state=super().snapshot(native=native)
        state.update(self.replay)
        return state

    def command(self,payload):
        raise AssertionError("Visual replay cannot dispatch")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--backup",required=True,type=Path)
    p.add_argument("--confirmed-current-visible-result",action="store_true")
    args=p.parse_args()
    if not args.confirmed_current_visible_result:return 2
    try:
        text=sys.stdin.read(16385).rstrip("\r\n")
        state=observed_reply(args.backup,text)
    except (OSError,ValueError,sqlite3.Error,UnicodeError):
        print("未取得唯一已确认原结果；不展示、不重发。",file=sys.stderr)
        return 2
    runner=prepare_startup()
    with TemporaryDirectory(prefix="kouwen-read-only-observed-reply-") as tmp:
        core=ReadOnlyReplyVisualHost(Assistant(Path(tmp)/"visual.sqlite3"),state)
        with make_server(core) as server:
            server.RequestHandlerClass=ReadOnlyFixtureHandler
            print("本轮真实结果只读预览，所有真实命令拒绝。",flush=True)
            serve_native(server,runner)
        print(json.dumps({"visualReplay":True,"commandsRefused":core.command_count,
                          "model":0,"screen":0,"voice":0,"inputExecutor":0},separators=(",",":")))
    return 0


if __name__=="__main__":raise SystemExit(main())
