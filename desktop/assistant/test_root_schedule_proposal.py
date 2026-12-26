import unittest
from .root_intent import RootIntent

class Proposal(unittest.TestCase):
    def test_only_explicitly_commissioned_clock_can_offer_schedule_not_authority(self):
        text='{"kind":"schedule","title":"虚构标题","goal":"虚构任务","at":"2030-12-26T08:00:00.000Z"}'
        old=RootIntent("a"*24,"虚构明天任务")
        self.assertIsNone(old.parse(text))
        self.assertNotIn("schedule",old.wire()["payload"])
        now=("2030-12-25T08:00:00.000Z","Asia/Shanghai")
        new=RootIntent("b"*24,"虚构明天任务",schedule_clock=now)
        p=new.parse(text)
        self.assertEqual(p.kind,"schedule");self.assertIs(p.origin,new)
        self.assertEqual(p.at,"2030-12-26T08:00:00.000Z")
        self.assertIsNone(new.parse(text.replace("2030-12-26","2030-12-24")))
        self.assertIsNone(new.parse(text[:-1]+',"sessionId":"foreign"}'))
        self.assertEqual(new.wire()["payload"]["schedule"],{"nowUtc":now[0],"timeZone":now[1]})
