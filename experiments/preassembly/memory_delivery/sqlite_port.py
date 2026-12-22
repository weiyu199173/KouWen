"""Experimental port for an ALREADY OPEN host transaction; no DB/file opener."""
from pathlib import Path

from desktop.assistant import delegation, dsh_project, visual_effects
from memory_contract import (HostSlice, Key, Memory, Refused, cache_current,
                             commit_user_edit, pet_query, receipt)

COLS = ("profile", "project", "task", "revision", "run", "serial", "step")
KEY = " AND ".join(x+"=?" for x in COLS)
TABLE = "x_b5_memory"
META = "x_b5_schema"


def args(k):
    return tuple(getattr(k, name) for name in COLS)


def profile_id(app):
    # Host-local witness, not stable across restore/new device and never a grant.
    return ":".join(format(i, "x") for i in app._opened_file_id)


def _require_tx(db):
    if not db.in_transaction:
        raise Refused("caller must begin a host transaction")


def _tables(db):
    return {r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name IN (?,?)", (TABLE, META))}


def _version(db):
    owned = _tables(db)
    if not owned:
        return 0
    if owned != {TABLE, META}:
        raise Refused("partial experiment schema")
    version = tuple(db.execute("SELECT version FROM x_b5_schema WHERE slot=1"))
    if version not in (((1,),), ((2,),)):
        raise Refused("unknown experiment schema")
    version = version[0][0]
    info = tuple(db.execute("PRAGMA table_info(x_b5_memory)"))
    expected = COLS + ("version", "state") + (("annotation",) if version == 2 else ())
    if tuple(r[1] for r in info) != expected or tuple(r[5] for r in info[:7]) != tuple(range(1,8)):
        raise Refused("unexpected experiment layout")
    return version


def migrate(db, target=2):
    """Adjacent transactional migrations ONLY for this experiment's own tables.
    Never touches user_version, replays records, or migrates a live product DB.
    """
    _require_tx(db)
    db.execute("SAVEPOINT x_b5_migration")
    try:
        _migrate(db, target)
    except BaseException:
        db.execute("ROLLBACK TO x_b5_migration")
        db.execute("RELEASE x_b5_migration")
        raise
    db.execute("RELEASE x_b5_migration")


def _migrate(db, target):
    version = _version(db)
    if type(target) is not int or target not in (1, 2) or target < version:
        raise Refused("unsupported migration")
    if version == 0:
        db.execute("CREATE TABLE x_b5_schema(slot INTEGER PRIMARY KEY CHECK(slot=1),version INTEGER NOT NULL)")
        db.execute("""CREATE TABLE x_b5_memory(
            profile TEXT NOT NULL, project TEXT NOT NULL, task TEXT NOT NULL, revision INTEGER NOT NULL,
            run TEXT NOT NULL, serial INTEGER NOT NULL, step INTEGER NOT NULL,
            version INTEGER NOT NULL CHECK(version>=0 AND version<9007199254740992),
            state TEXT NOT NULL CHECK((version=0 AND state='new') OR
                (version>0 AND state IN ('saved','forgotten'))),
            PRIMARY KEY(profile,project,task,revision,run,serial,step)) WITHOUT ROWID""")
        db.execute("INSERT INTO x_b5_schema VALUES(1,1)")
        version = 1
    if version == 1 and target == 2:
        db.execute("""ALTER TABLE x_b5_memory ADD COLUMN annotation TEXT NOT NULL DEFAULT ''
            CHECK(length(annotation)<=240 AND (state='saved' OR annotation=''))""")
        db.execute("UPDATE x_b5_schema SET version=2 WHERE slot=1 AND version=1")
    if _version(db) != target:
        raise Refused("migration did not reach its target")


class HostTx:
    """A host-only adapter. Operation identity and selected project are not user parameters.
    The authenticated command handler must run BEGIN IMMEDIATE, edit, recheck, then commit.
    No model callback, credential, tool, backup-import or autonomous-write entry point.
    """
    def __init__(self, db, app, selected_project, selected_task=None):
        _require_tx(db)
        if _version(db) != 2:
            raise Refused("experiment schema missing")
        self.db, self.app = db, app
        self.project = dsh_project.validate(selected_project)
        self.task = selected_task
        self.profile = profile_id(app)
        self.path = app.path
        self.check_profile()

    def check_profile(self):
        _require_tx(self.db)
        actual = next((r[2] for r in self.db.execute("PRAGMA database_list") if r[1] == "main"), "")
        if (not actual or self.app.path != self.path or self.path.is_symlink()
                or self.path.parent.is_symlink() or Path(actual).resolve() != self.path.resolve()
                or self.profile != profile_id(self.app) or not self.app._profile_file_current(self.path)):
            raise Refused("profile instance changed")

    def bound(self, key):
        self.check_profile()
        if (key.profile, key.project) != (self.profile, self.project):
            raise Refused("cross-profile/project memory")

    def memory_for(self, key):
        self.bound(key)
        row = self.db.execute("SELECT version,state,annotation FROM x_b5_memory WHERE "+KEY,
                              args(key)).fetchone()
        return Memory(key, *row) if row is not None else None

    def view_for(self, key, *, query_slot=False):
        self.bound(key)
        t = self.task
        if (t is None or t.project != key.project or (t.task_id,t.revision) != (key.task,key.revision)
                or not delegation.current_in(self.app, self.db, t)):
            return HostSlice(self.profile,self.project,"",0,(),query_slot)
        rows = visual_effects.receipts(self.db, self.project, key.serial)
        return HostSlice(self.profile,self.project,t.task_id,t.revision,rows,query_slot)

    def compare_and_swap(self, old, new):
        self.bound(old.key)
        if new.key != old.key or new.version != old.version + 1:
            raise Refused("invalid candidate identity")
        if new.state != "forgotten":
            receipt(self.view_for(old.key), old.key)
        changed = self.db.execute("UPDATE x_b5_memory SET version=?,state=?,annotation=? WHERE "
            +KEY+" AND version=? AND state=? AND annotation=?",
            (new.version,new.state,new.annotation,*args(old.key),old.version,old.state,old.annotation))
        return changed.rowcount == 1

    def edit(self, key, **command):
        """Undo partial registration even if a caller catches a refused command."""
        _require_tx(self.db)
        self.db.execute("SAVEPOINT x_b5_one_edit")
        try:
            new = self._edit(key, command)
        except BaseException:
            self.db.execute("ROLLBACK TO x_b5_one_edit")
            self.db.execute("RELEASE x_b5_one_edit")
            raise
        self.db.execute("RELEASE x_b5_one_edit")
        return new

    def _edit(self, key, command):
        self.bound(key)
        if command.get("operation") == "save":
            receipt(self.view_for(key), key)
            # Never REPLACE. A retired identity cannot be enrolled a second time.
            self.db.execute("INSERT INTO x_b5_memory VALUES(?,?,?,?,?,?,?,0,'new','') "
                            "ON CONFLICT(profile,project,task,revision,run,serial,step) DO NOTHING",
                            args(key))
        new = commit_user_edit(self, key, **command)
        self.recheck(key, command)
        return new

    def recheck(self, key, command):
        """Call immediately before host commit. A model-facing DTO must not supply command."""
        self.bound(key)
        if command.get("operation") != "forget":
            seen = (key, receipt(self.view_for(key), key))
            if seen != command.get("reviewed"):
                raise Refused("authority/evidence changed before commit")

    def cached_projection(self, cached, *, query_slot=False):
        """A stale cached record can never become the live row; no writes here."""
        live = self.memory_for(cached.key)
        if not cache_current(live, cached):
            return None
        return pet_query(self.view_for(cached.key, query_slot=query_slot), live)
