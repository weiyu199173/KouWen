"""No-device synthetic verification of the one receipt-only replay seam."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,os,sqlite3,unittest
from desktop.qa.native_official_reply_visual_replay import observed_reply,_EVENTS
from desktop.assistant import Assistant
from desktop.qa.native_official_reply_visual_replay import ReadOnlyReplyVisualHost


class ReplyVisualReplayTest(unittest.TestCase):
    def backup(self,directory,events=_EVENTS,*,extra=False):
        p=Path(directory)/"only-backup.sqlite3"
        with sqlite3.connect(p) as db:
            db.execute("""CREATE TABLE observed_dsh_turn(task_id TEXT,revision INTEGER,turn INTEGER,
                text_events TEXT,kind TEXT,receiver TEXT,status TEXT,team_state TEXT,team_source TEXT)""")
            values=("a"*32,1,1,json.dumps(events),"text","deepseek","reply",None,None)
            db.execute("INSERT INTO observed_dsh_turn VALUES(?,?,?,?,?,?,?,?,?)",values)
            if extra:db.execute("INSERT INTO observed_dsh_turn VALUES(?,?,?,?,?,?,?,?,?)",
                               ("b"*32,*values[1:]))
        os.chmod(p,0o600)
        return p

    def test_exact_observed_row_and_visible_detail_only_no_command(self):
        with TemporaryDirectory() as t:
            p=self.backup(t);before=p.read_bytes()
            replay=observed_reply(p,"DSH 文字建议 · 合成可见答复。")
            self.assertEqual(replay["dshTextTurn"]["status"],"reply")
            self.assertEqual(replay["dshTextTurn"]["events"][-1],{"sequence":6,"stage":"reply"})
            core=ReadOnlyReplyVisualHost(Assistant(Path(t)/"dummy.sqlite3"),replay)
            self.assertFalse(core.snapshot()["receiptCurrent"])
            self.assertTrue(core.snapshot()["officialReplyVisualReplay"])
            with self.assertRaises(AssertionError):core.command({"kind":"text","text":"synthetic"})
            self.assertEqual(p.read_bytes(),before);core.begin_shutdown()

    def test_reject_other_stage_or_ambiguous_record_or_no_original_text(self):
        for events,extra in [(["accepted","reply"],False),(_EVENTS,True)]:
            with TemporaryDirectory() as t:
                p=self.backup(t,events,extra=extra)
                with self.assertRaises(ValueError):observed_reply(p,"DSH 文字建议 · 合成答复。")
        with TemporaryDirectory() as t:
            p=self.backup(t)
            with self.assertRaises(ValueError):observed_reply(p,"自行构造的答复")
            os.chmod(p,0o644)
            with self.assertRaises(ValueError):observed_reply(p,"DSH 文字建议 · 合成答复。")


if __name__=="__main__":unittest.main()
