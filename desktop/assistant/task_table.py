"""Transactional schema modernization of original private task tables.

No authority follows from a migration. Preserve all existing column values
in the same SQLite transaction; never adopt an old owner or delete user
history. Old slot remains a nullable unique compatibility selection pointer.
"""
import re

_NAME=re.compile(r"[a-z][a-z0-9_]*\Z")

def _safe(names):
    if any(type(n) is not str or _NAME.fullmatch(n) is None for n in names):
        raise ValueError("internal task schema identifier")

def _key(info):
    return tuple(r[1] for r in sorted((r for r in info if r[5]),key=lambda r:r[5]))

def ensure_keyed(db,name,columns,create_sql,*,primary=("task_id",),unique=(("slot",),)):
    """Caller owns the exact original private-profile write transaction.

    DDL/copy/verification form one atomic transaction. A failed copy, unknown
    schema or later caller failure rolls back to the original table. There
    is no shadow authority and no destructive down-migration of native rows.
    """
    _safe((name,*columns,*primary,*(x for u in unique for x in u)))
    if not db.in_transaction:raise ValueError("original task transaction required")
    info=db.execute(f"PRAGMA table_info({name})").fetchall()
    if not info:
        db.execute(create_sql)
        info=db.execute(f"PRAGMA table_info({name})").fetchall()
    if tuple(r[1] for r in info)!=tuple(columns):raise ValueError("unknown task table columns")
    if _key(info)==("slot",):
        # Known legacy single slot. Preserve every old value, including
        # inactive/unknown metadata. Do not touch unrelated history tables.
        previous=name+"__slot_migration_old"
        if db.execute("SELECT 1 FROM sqlite_master WHERE name=?",(previous,)).fetchone():
            raise ValueError("unexpected migration state")
        cols=",".join(columns)
        rows=db.execute(f"SELECT {cols} FROM {name}").fetchall()
        if len(rows)>1 or any(row[0]!=1 for row in rows):raise ValueError("unknown legacy task slot")
        db.execute(f"ALTER TABLE {name} RENAME TO {previous}")
        db.execute(create_sql)
        db.execute(f"INSERT INTO {name} ({cols}) SELECT {cols} FROM {previous}")
        if db.execute(f"SELECT {cols} FROM {name}").fetchall()!=rows:
            raise ValueError("task schema copy mismatch")
        # Only the exact transaction-local, verified duplicate is retired.
        db.execute(f"DROP TABLE {previous}")
        info=db.execute(f"PRAGMA table_info({name})").fetchall()
    if tuple(r[1] for r in info)!=tuple(columns) or _key(info)!=tuple(primary):
        raise ValueError("unknown keyed task schema")
    indexes=[]
    for row in db.execute(f"PRAGMA index_list({name})"):
        if row[2]!=1 or row[4]!=0:continue
        index=row[1]
        _safe((index,))
        indexes.append(tuple(x[2] for x in db.execute(f"PRAGMA index_info({index})")))
    if any(tuple(u) not in indexes for u in unique):
        raise ValueError("missing exact task uniqueness")
