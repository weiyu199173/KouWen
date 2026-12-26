"""Original Host, actual local SQLite/receipt/owned group, fictional peer.
The official Peer/Session and Client API boundary is separately tested in
official-navigation-fixture.mjs. No actual desktop launch, audio or model.
"""
import json,os,subprocess,sys,time,threading,unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from . import Assistant,task_history
from .official_desktop_navigation import capture_desktop_profile
from .official_desktop_link import _mac,_json
from .official_ordinary_link import OfficialOrdinaryLink
from .test_official_ordinary_link import OrdinaryPeer,OrdinaryListener
from desktop.qa.native_official_companion_text import CompanionHost

class TitlePeer(OrdinaryPeer):
    def frame(self,value):
        if value['kind']=='ordinary-answer':value['sessionTitle']='Fictional official task'
        return super().frame(value)

class TitleListener(OrdinaryListener):
    def accept(self):
        self.peer=TitlePeer(json.loads((self.root/'ordinary-grant.json').read_bytes()),self.serial,self.mode)
        return self.peer,None

class OfficialOrdinaryNavigation(unittest.TestCase):
    def test_complete_current_exact_title_and_click(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);pair=root/'pair';pair.mkdir(mode=0o700)
            home=root/'official';(home/'profiles'/'desktop').mkdir(parents=True)
            p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'],start_new_session=True)
            try:
                profile=capture_desktop_profile(home)
                self.assertIsNotNone(profile)
                app=Assistant(root/'state.sqlite3')
                link=OfficialOrdinaryLink(pair,'a'*64,p)
                host=CompanionHost(app,dsh=link,dsh_text_only=True,plain_keyboard=True,dsh_project_name='fictional',
                    canonical_workbench=True,official_nav_profile=profile)
                ls=[]
                def listener(*_):
                    l=TitleListener(pair,len(ls)+1,'reply');ls.append(l);return l
                try:
                    with patch.object(link,'available',return_value=True),patch.object(link,'_same_peer',side_effect=lambda x:x is ls[-1].peer and not x.closed.is_set()),patch('desktop.assistant.official_ordinary_link.socket.socket',side_effect=listener):
                        self.assertTrue(host.command({'kind':'text','text':'Fictional original goal'}))
                        until=time.monotonic()+4
                        while time.monotonic()<until:
                            with host.lock:
                                if host._local_reply is None and host.phase=='done':break
                            time.sleep(.01)
                        else:self.fail('No real Host completion')
                        view=host.snapshot(native=True)
                        n=view['officialTaskNavigation'];self.assertEqual(n['title'],'Fictional official task');self.assertFalse(n['available'])
                        self.assertNotIn(ls[-1].peer.sid,json.dumps(view))
                        until=int(time.time()*1000)+3500
                        ready={'kind':'ordinary-navigation-ready','expiresAtMs':until,'proof':_mac(link.secret,['kouwen-ordinary-navigation-ready-v1',pair.name,until])}
                        f=pair/'ordinary-navigation-ready.json';f.write_bytes(_json(ready));f.chmod(0o600)
                        n=host.snapshot(native=True)['officialTaskNavigation'];self.assertTrue(n['available'])
                        cmd=dict(kind='official_task_open',**{k:n[k] for k in ('taskId','revision','turn')})
                        self.assertFalse(host.command(dict(cmd,sessionId=ls[-1].peer.sid)))
                        self.assertFalse(host.command(dict(cmd,turn=n['turn']+1)))
                        def reply():
                            deadline=time.monotonic()+3
                            while time.monotonic()<deadline:
                                try:g=json.loads((pair/'ordinary-navigation-grant.json').read_bytes());break
                                except (OSError,ValueError):time.sleep(.01)
                            else:return
                            self.assertEqual(g['taskId'],n['taskId']);self.assertNotIn('sessionId',g)
                            nonce=g['nonce'];state={'kind':'ordinary-navigation-result','nonce':nonce,'status':'opened',
                                'proof':_mac(link.secret,['kouwen-ordinary-navigation-result-v1',nonce,'opened'])}
                            path=pair/('ordinary-navigation-result-'+nonce+'.json');path.write_bytes(_json(state));path.chmod(0o600)
                        t=threading.Thread(target=reply);t.start()
                        with patch('desktop.qa.native_official_companion_text._open_canonical_workbench',return_value=True) as focus:
                            self.assertTrue(host.command(cmd));focus.assert_called_once()
                        t.join(4);self.assertFalse(t.is_alive())
                        self.assertFalse((pair/'ordinary-navigation-grant.json').exists())
                        # Old epoch must never resurrect or authorize navigation.
                        task_history.forget(app,'fictional')
                        self.assertNotIn('officialTaskNavigation',host.snapshot(native=True))
                        self.assertFalse(host.command(cmd))
                finally:host.begin_shutdown();link.close()
            finally:p.terminate();p.wait(timeout=4)
