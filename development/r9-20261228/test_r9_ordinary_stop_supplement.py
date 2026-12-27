import unittest,time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from desktop.assistant import Assistant
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.test_official_ordinary_link import OrdinaryListener
from desktop.qa.native_official_companion_text import CompanionHost

class R9Controls(unittest.TestCase):
    def make(self,first='hold'):
        root=Path(self.enterContext(TemporaryDirectory()))
        link=OfficialOrdinaryLink(root,'a'*64,object(),fixture=True)
        h=CompanionHost(Assistant(root/'state.sqlite3'),dsh=link,dsh_text_only=True,plain_keyboard=True,dsh_project_name='fictional')
        self.addCleanup(link.close);self.addCleanup(h.begin_shutdown)
        ls=[]
        def listener(*_):
            l=OrdinaryListener(root,len(ls)+1,first if not ls else 'reply');ls.append(l);return l
        self.enterContext(patch.object(link,'available',return_value=True))
        self.enterContext(patch.object(link,'_same_peer',side_effect=lambda p:p is ls[-1].peer and not p.closed.is_set()))
        self.enterContext(patch('desktop.assistant.official_ordinary_link.socket.socket',side_effect=listener))
        return h,link,ls
    def wait(self,p):
        end=time.monotonic()+4
        while time.monotonic()<end:
            if p():return
            time.sleep(.01)
        self.fail('fixture did not settle')
    def test_typed_stop_is_no_model_post_and_continue_same_session(self):
        h,link,ls=self.make()
        self.assertTrue(h.command({'kind':'text','text':'虚构原始任务'}))
        self.wait(lambda:link._accepted_session is not None)
        sid=ls[0].peer.sid
        self.assertTrue(h.command({'kind':'text','text':'停止任务。'}))
        self.wait(lambda:h._local_reply is None and link.can_accept())
        self.assertEqual(len(ls),1)
        self.assertTrue(h.command({'kind':'text','text':'继续'}))
        self.wait(lambda:h._local_reply is None and h.phase=='done')
        self.assertEqual(len(ls),2)
        self.assertEqual(ls[1].peer.arm['sessionId'],sid)
        self.assertEqual(ls[1].peer.goal,'继续')
    def test_pending_supplement_stays_same_session(self):
        h,link,ls=self.make()
        self.assertTrue(h.command({'kind':'text','text':'虚构原始任务'}))
        self.wait(lambda:link._accepted_session is not None)
        sid=ls[0].peer.sid;tid=ls[0].peer.arm['taskId']
        self.assertTrue(h.command({'kind':'text','text':'补充一下：虚构条件'}))
        self.assertEqual(len(ls),1)
        peer=ls[0].peer
        peer.frame(dict(kind='ordinary-answer',**peer.base,sessionId=sid,text='fictional complete',actualTerminal=True,queueIdleKnown=True))
        self.wait(lambda:len(ls)==2 and h._local_reply is None and h.phase=='done')
        self.assertEqual(ls[1].peer.arm['sessionId'],sid)
        self.assertEqual(ls[1].peer.arm['taskId'],tid)
        self.assertEqual(ls[1].peer.goal,'补充一下：虚构条件')
    def test_unknown_prior_result_does_not_resend_or_create_supplement(self):
        h,link,ls=self.make('disconnect')
        self.assertTrue(h.command({'kind':'text','text':'虚构原始任务'}))
        self.wait(lambda:h._local_reply is None and h.phase=='error')
        h.command({'kind':'text','text':'补充一下：虚构条件'})
        time.sleep(.1)
        self.assertEqual(len(ls),1)
        self.assertIsNone(h._local_reply)
if __name__=='__main__':unittest.main()
