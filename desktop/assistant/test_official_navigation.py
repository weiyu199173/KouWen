"""Original Host and real fictional SQLite; synthetic private carrier.
Cloud forbids Unix bind; the transport/real peer are NOT tested here.
"""
import json,tempfile,time,threading,unittest
from pathlib import Path
from unittest.mock import patch
from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac,_json
from desktop.assistant.official_navigation import current_official_navigation
from desktop.qa.native_official_companion_text import CompanionHost


class SyntheticPeer:
    def __init__(self,root,fail):
        self.root=root;self.fail=fail;self.buffer=[];self.finished=threading.Event()
        self.closed=False;self.grant=None;self.accepted=False;self.terminal=False

    def _frame(self,**kw):
        return _json({**{k:self.grant[k] for k in ('taskId','revision','requestId')},**kw})+b'\n'
    def settimeout(self,timeout):pass
    def recv(self,size):
        if self.grant is None:
            self.grant=json.loads((self.root/'grant.json').read_bytes())
            g=self.grant
            return self._frame(kind='ready',nonce=g['nonce'],
                proof=_mac('a'*64,['kouwen-ready-v2',g['nonce'],g['taskId'],g['revision'],g['requestId']]),protocol='kouwen-text-v2')
        if self.buffer:return self.buffer.pop(0)
        if self.closed:return b''
        if self.finished.wait(.1) and not self.terminal:
            self.terminal=True
            sid='session-'+'c'*32
            if self.fail:return self._frame(kind='unconfirmed',sessionId=sid,actualTerminal=False)
            self.buffer.append(self._frame(kind='answer',sessionId=sid,text='synthetic answer',
                               actualTerminal=True,queueIdleKnown=True,modelPosts=1))
            return self._frame(kind='progress',sessionId=sid,stage='model_step')
        from socket import timeout
        raise timeout()
    def sendall(self,b):
        r=json.loads(b)
        assert r['goal']=='synthetic navigation fact' and r['requestId']==self.grant['requestId']
        sid='session-'+'c'*32
        self.buffer += [self._frame(kind='session',sessionId=sid),
                        self._frame(kind='progress',sessionId=sid,stage='input_accepted')]
        self.accepted=True
    def shutdown(self,how):self.closed=True;self.finished.set()
    def close(self):self.closed=True;self.finished.set()


class SyntheticListener:
    def __init__(self,peer):self.peer=peer
    def bind(self,p):Path(p).touch()
    def listen(self,backlog):pass
    def settimeout(self,timeout):pass
    def accept(self):return self.peer,None
    def close(self):pass
    def shutdown(self,how):pass


class OfficialNavigationTest(unittest.TestCase):
    def run_case(self,fail):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'pair';root.mkdir(mode=0o700)
            peer=SyntheticPeer(root,fail);proc=object()
            # Only the original OS transport and its peer/leader proof are
            # substituted. Host, SQLite, HMAC, grant and receipt parsing run.
            with patch('desktop.assistant.official_desktop_link.socket.socket',return_value=SyntheticListener(peer)), \
                patch.object(OfficialDesktopLink,'_same_peer',lambda _self,p:p is peer), \
                patch.object(DshGateway,'_natural_leader_exited',lambda p:p is not proc):
                link=OfficialDesktopLink(root,'a'*64,proc,fixture=True)
                host=CompanionHost(Assistant(Path(tmp)/'profile.sqlite3'),dsh=link,dsh_text_only=True)
                try:
                    self.assertTrue(host.command({'kind':'text','text':'DSH synthetic navigation fact'}))
                    until=time.monotonic()+5
                    while time.monotonic()<until:
                        with host.lock:
                            brief=host._native_text_brief
                            if brief is not None and 'sdk_received' in brief[3]:break
                        time.sleep(.01)
                    with host.lock:
                        self.assertIsNotNone(brief);self.assertIn('sdk_received',brief[3])
                        task,turn,serial,_=brief;selection=host._visual_selection
                    self.assertIsNone(current_official_navigation(host,task,turn,serial,selection))
                    receipt=current_official_navigation(host,task,turn,serial,selection,fixture_only=True)
                    self.assertIsNotNone(receipt);self.assertEqual(receipt.session_id,'session-'+'c'*32)
                    self.assertIsNone(current_official_navigation(host,task,turn,serial+1,selection,fixture_only=True))
                    self.assertIsNone(current_official_navigation(host,task,turn,serial,object(),fixture_only=True))
                    self.assertIsNone(current_official_navigation(host,object(),turn,serial,selection,fixture_only=True))
                    self.assertIsNone(link._read_navigation_receipt(task.task_id,task.revision,'9'*24))
                    peer.finished.set()
                    while time.monotonic()<until and host.phase not in ('done','error'):time.sleep(.01)
                    self.assertEqual(host.phase,'error' if fail else 'done')
                    result=current_official_navigation(host,task,turn,serial,selection,fixture_only=True)
                    if fail:self.assertIsNone(result)
                    else:
                        self.assertIs(result,receipt);self.assertEqual(link.model_posts,1)
                        self.assertFalse(link.reserve())
                        link.reset_task(task.task_id,task.revision)
                        self.assertIsNone(current_official_navigation(host,task,turn,serial,selection,fixture_only=True))
                finally:
                    peer.finished.set();host.begin_shutdown()
    def test_original_completion_keeps_only_correspondence(self):self.run_case(False)
    def test_original_failure_retires_correspondence(self):self.run_case(True)

if __name__=='__main__':unittest.main()
