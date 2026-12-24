"""Independent old writer aliases: no inherited provenance."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import closing
import sqlite3, unittest
from desktop.assistant.session import Assistant

CLOCK="desktop.assistant.session.time_ns"
TABLE="note_explicit_meta"
def metadata(app):
    with app._db() as db:
        return db.execute("SELECT note_id,created_at_ms,last_at_ms,last_source,recorded_revision FROM note_explicit_meta ORDER BY note_id").fetchall()

class LegacyRowAliases(unittest.TestCase):
    def test_alias_aba_and_old_replace_retire_exact_affected_provenance(self):
        for alias in ("rowid","_rowid_","oid"):
            with self.subTest(alias=alias),TemporaryDirectory() as temp:
                app=Assistant(Path(temp)/"fiction.sqlite3")
                for i in (1,2,3):
                    with patch(CLOCK,return_value=(1760000000000+i)*1_000_000):
                        self.assertEqual(app.handle(f"记住：虚构事实{i}")["kind"],"memory")
                unaffected=(3,1760000000003,1760000000003,"explicit_local_save",1)
                # An old independent two-column writer has no meta knowledge.
                # ABA-style ID reuse across different notes must not inherit a
                # previous note's creation source/time or revision chain.
                with closing(sqlite3.connect(app.path)) as db,db:
                    db.execute("PRAGMA recursive_triggers=OFF")
                    db.execute(f"UPDATE notes SET {alias}=11 WHERE id=1")
                    db.execute(f"UPDATE notes SET {alias}=1 WHERE id=2")
                    db.execute("UPDATE notes SET body=body WHERE id=3")
                with patch(CLOCK,return_value=1760000000010*1_000_000):
                    self.assertEqual(app.handle("把第1条记忆改成：独立明确更正")["kind"],"memory")
                expected=[(1,None,1760000000010,"explicit_local_correction",1),unaffected]
                self.assertEqual(metadata(app),expected)
                # Updating rowid with OR REPLACE can delete a different PK
                # and must retire both affected chains, keeping no orphans.
                with closing(sqlite3.connect(app.path)) as db,db:
                    db.execute(f"UPDATE OR REPLACE notes SET {alias}=3 WHERE id=1")
                self.assertEqual(metadata(app),[])
                with app._db() as db:
                    self.assertEqual(db.execute("SELECT id FROM notes ORDER BY id").fetchall(),[(3,),(11,)])

if __name__=="__main__":
    unittest.main()
