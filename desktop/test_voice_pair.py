"""Reproduce a publication change between Host and Voice snapshot reads."""
import unittest
from desktop.host import Host


class VoicePairTests(unittest.TestCase):
    def test_replacement_during_snapshot_cannot_be_paired_with_old_draft(self):
        class Assistant:
            def due(self):
                return []

        host = Host(Assistant())
        host._store_voice_draft("旧草稿")

        class Voice:
            replace = True

            def try_draft_view(self):
                if self.replace:
                    self.replace = False
                    host._store_voice_draft("新草稿")
                return {"hint": "新状态"}, None, False, None

        host.voice = Voice()
        mixed = host.snapshot()
        self.assertNotIn("voiceDraft", mixed)
        self.assertNotIn("voice", mixed)
        fresh = host.snapshot()
        self.assertEqual(fresh["voiceDraft"]["text"], "新草稿")
        self.assertEqual(fresh["voice"]["hint"], "新状态")
