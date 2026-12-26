"""Private, explicit official DSH memory-command adapter over the original notes.

No model, new archive, alternate memory database, schema or default path.
The owner chooses an existing original Assistant profile; a replaced, missing,
non-private or unproved file is never created or silently rebound.
"""
from __future__ import annotations

from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3
import stat
import sys
import unicodedata

from .session import (
    Assistant, _memory_list_version, _memory_view_meta, _memory_body_fits, _MEMORY_WIRE_LIMIT,
    _note_meta_row,
)

_MAX_INPUT = _MEMORY_WIRE_LIMIT
_MAX_ID = 999_999_999


def _identity(path: Path):
    if (os.name != "posix" or not path.is_absolute() or path.name != "state.sqlite3"
            or path.resolve(strict=True) != path):
        raise ValueError("unproved selected profile")
    directory, file = path.parent.lstat(), path.lstat()
    if (not stat.S_ISDIR(directory.st_mode) or not stat.S_ISREG(file.st_mode)
            or directory.st_uid != os.getuid() or file.st_uid != os.getuid()
            or directory.st_mode & 0o077 or file.st_mode & 0o077 or file.st_nlink != 1):
        raise ValueError("unproved selected profile")
    return file.st_dev, file.st_ino


class ExistingMemoryAssistant(Assistant):
    """Use original Assistant.handle and its transaction/CAS without migration."""

    def __init__(self, path: Path, identity: tuple[int, int], *, _root_gate=None):
        self.path = path
        self._opened_file_id = identity
        self.local_model = self.external_model = None
        if _root_gate is not None and not callable(_root_gate):
            raise ValueError("invalid original owner gate")
        self._root_gate = _root_gate
        self._check()
        # Inspect the expected existing schema read-only. No constructor DDL or
        # creation, no unrelated notes/history/credentials read.
        with self._read() as db:
            tables = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"notes", "recent", "chat_epoch", "results", "result_guard", "reminders"} <= tables:
                raise ValueError("not an existing original profile")

    def _check(self):
        if _identity(self.path) != self._opened_file_id:
            raise ValueError("selected profile changed")

    @contextmanager
    def _read(self, *, observe=False):
        self._check()
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=ro", uri=True, timeout=0 if self._root_gate else .6)) as db:
            self._check()
            db.execute("BEGIN")
            if observe and self._root_gate is not None and self._root_gate(db,"read") is not True:
                raise ValueError("retired root memory read")
            yield db
            if observe and self._root_gate is not None and self._root_gate(db,"read") is not True:
                raise ValueError("retired root memory read")
            self._check()

    @contextmanager
    def _db(self, *, expected_path=None):
        if expected_path is not None and expected_path != self.path:
            raise ValueError("selected profile changed")
        self._check()
        # Existing database only; SQLite holds its opened file for this
        # transaction. A detected replacement rolls back before publication.
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw", uri=True, timeout=0 if self._root_gate else .6)) as db:
            self._check()
            db.execute("PRAGMA secure_delete=ON")
            with db:
                yield db
                if self._root_gate is not None and self._root_gate(db,"write_commit") is not True:
                    raise ValueError("retired root memory commit")
                self._check()
        self._check()

    def query(self, *, query=None, note_id=None, reveal=False):
        # A request returns the minimum matching information, not recent
        # dialogue, task history or other memory classes. The stable list
        # version is the original single read transaction's CAS witness.
        with self._read(observe=True) as db:
            epoch=db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()[0]
            ids=[];count=0;selected=None;invalid=False
            needle=query.casefold() if note_id is None and type(query) is str else None
            if note_id is None and needle is None:return {"status":"unavailable"}
            def rows():
                nonlocal count,selected,invalid
                for i,body in db.execute("SELECT id,body FROM notes ORDER BY id"):
                    if type(i) is not int or not 1<=i<=_MAX_ID or type(body) is not str or "\0" in body:
                        invalid=True
                    elif i==note_id if note_id is not None else needle in body.casefold():
                        count+=1
                        if len(ids)<5:ids.append(i)
                        if count==1 and reveal:selected=(i,body)
                        else:selected=None
                    yield i,body
            version=_memory_list_version(epoch,rows())
            if invalid:return {"status":"unavailable"}
            result={"status":"found" if count else "missing","ids":ids,"matches":count,
                    "stamp":[version[0],version[1].hex()]}
            if reveal and count==1 and selected is not None:
                i,body=selected
                stored=_note_meta_row(db,i)
                meta=_memory_view_meta(*stored) if stored is not None else None
                # Explicit selected recall returns the entire stored fact
                # when it fits this same local frame. Old huge records are
                # visibly clipped only for transport; never altered on disk.
                shown=body
                if not _memory_body_fits(body):
                    lo,hi=0,min(len(body),_MEMORY_WIRE_LIMIT)
                    while lo<hi:
                        mid=(lo+hi+1)//2
                        if _memory_body_fits(body[:mid]):lo=mid
                        else:hi=mid-1
                    shown=body[:lo]
                result["fact"]={"id":i,"text":shown,"truncated":len(shown)<len(body),
                    "source":None if meta is None else meta[2]}
        self._check()
        return result

    def mutate(self, op, *, body=None, note_id=None, stamp=None):
        # All mutations still go through the original grammar, transaction,
        # metadata, duplicate handling and memory-epoch invalidation.
        if op=="remember":
            command="记住："+body
        elif op=="correct":
            command=f"把第 {note_id} 条记忆改成："+body
        else:
            command=f"删除记忆{note_id}"
        r=self.handle(command,allow_cloud=False,_confirmed_memory_list=stamp,
            _memory_gate=(lambda db:self._root_gate(db,"write")) if self._root_gate is not None else None)
        self._check()
        if r.get("kind")=="stale":return {"status":"stale"}
        if op=="forget":
            if r.get("kind")=="forgotten":
                if r.get("text")=="已删除这条记忆。":return {"status":"deleted","id":note_id}
                return {"status":"missing"}
        if r.get("kind")=="memory":
            i=r.get("id")
            if type(i) is int and 1<=i<=_MAX_ID:
                if op=="correct" and i!=note_id:return {"status":"unknown"}
                return {"status":"unchanged" if "没有改动" in r.get("text","") else "saved","id":i}
            if op=="remember" and r.get("text")=="这件事已经记在这里。":
                return {"status":"unchanged"}
        # Never forward unbounded text, private records, exceptions or data paths.
        return {"status":"rejected"}


def _positive(v,maximum):
    return type(v) is int and 0<v<=maximum


def _body(v):
    return (type(v) is str and v==v.strip() and bool(v) and _memory_body_fits(v) and "\x00" not in v
            and any(unicodedata.category(c)[0] in "LNS" for c in v))


def _pairs(items):
    result={}
    for k,v in items:
        if k in result:raise ValueError("duplicate field")
        result[k]=v
    return result


def execute(request):
    """One local tool operation. Only a trusted owner-side transport calls it."""
    if type(request) is not dict or type(request.get("profile")) is not str:
        return {"status":"rejected"}
    identity=request.get("identity")
    if (type(identity) is not list or len(identity)!=2 or
        any(type(x) is not str or not x.isascii() or not x.isdecimal() or len(x)>24 for x in identity)):
        return {"status":"rejected"}
    ident=tuple(int(x) for x in identity)
    op=request.get("op")
    fixed={"profile","identity","op"}
    if op=="remember":
        extras={"body"}
        if not _body(request.get("body")):return {"status":"rejected"}
    elif op=="find":
        extras={"query","reveal"}
        q=request.get("query")
        if (type(q) is not str or q!=q.strip() or not 1<=len(q)<=100 or "\x00" in q
                or type(request.get("reveal")) is not bool):return {"status":"rejected"}
    elif op=="show":
        extras={"id"}
        if not _positive(request.get("id"),_MAX_ID):return {"status":"rejected"}
    elif op in ("correct","forget"):
        extras={"id","stamp"} | ({"body"} if op=="correct" else set())
        s=request.get("stamp")
        if (not _positive(request.get("id"),_MAX_ID) or type(s) is not list or len(s)!=2
                or type(s[0]) is not int or s[0]<0 or type(s[1]) is not str
                or len(s[1])!=64 or any(c not in "0123456789abcdef" for c in s[1])
                or op=="correct" and not _body(request.get("body"))):return {"status":"rejected"}
    else:return {"status":"rejected"}
    if set(request)!=fixed|extras:return {"status":"rejected"}
    try:
        app=ExistingMemoryAssistant(Path(request["profile"]),ident)
    except (OSError,ValueError,sqlite3.Error):
        return {"status":"unavailable"}
    try:
        if op=="find":return app.query(query=request["query"],reveal=request["reveal"])
        if op=="show":return app.query(note_id=request["id"],reveal=True)
        stamp=None if op=="remember" else (request["stamp"][0],bytes.fromhex(request["stamp"][1]))
        return app.mutate(op,body=request.get("body"),note_id=request.get("id"),stamp=stamp)
    except (OSError,ValueError,sqlite3.Error,OverflowError):
        # A previously entered mutation might already have committed. Do not
        # represent this as a known rejection or retry it automatically.
        return {"status":"unknown" if op in ("remember","correct","forget") else "unavailable"}


def main():
    try:
        data=sys.stdin.buffer.read(_MAX_INPUT+1)
        if len(data)>_MAX_INPUT:return 2
        request=json.loads(data,object_pairs_hook=_pairs)
        result=execute(request)
    except (UnicodeError,ValueError,TypeError,RecursionError):
        result={"status":"rejected"}
    # Use the actual UTF-8 wire rather than expanding non-ASCII note text
    # into six-byte escapes and silently exceeding the bounded reader.
    sys.stdout.buffer.write(json.dumps(result,ensure_ascii=False,separators=(",",":")).encode("utf-8")+b"\n")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
