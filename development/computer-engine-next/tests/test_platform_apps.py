import unittest
from computer_engine.platform.apps import App,Window,View,Status,open_app
from computer_engine.platform.linux import LinuxApps,UnavailableWindows
A=App('edge','edge.exe');W=Window('42:100:123','Edge')
class Fake:
    def __init__(self,*views,activation=True,launch=True):
        self.views=list(views);self.activation=activation;self.launch_ok=launch;self.calls=[];self.t=0.
    def resolve(self,key):return A if key==A.key else None
    def observe(self,a):
        self.calls.append('observe');return self.views.pop(0) if len(self.views)>1 else self.views[0]
    def activate(self,a,w):self.calls.append('activate');return self.activation
    def launch(self,a):self.calls.append('launch');return self.launch_ok
    def clock(self):return self.t
    def sleep(self,s):self.t+=s
    def run(self,key='edge'):return open_app(self,key,timeout=.2,clock=self.clock,sleep=self.sleep)
class AppsTests(unittest.TestCase):
    def test_already_active(self):
        f=Fake(View((W,),W.token,True));self.assertTrue(f.run().verified);self.assertEqual(f.calls,['observe'])
    def test_reuse(self):
        f=Fake(View((W,),None,True),View((W,),W.token,True));self.assertTrue(f.run().verified);self.assertEqual(f.calls,['observe','activate','observe'])
    def test_activation_denied(self):
        f=Fake(View((W,),None,True),activation=False);self.assertEqual(f.run().status,Status.REFUSED);self.assertNotIn('launch',f.calls)
    def test_launch_observed(self):
        f=Fake(View((),None,True),View((W,),W.token,True));self.assertEqual(f.run().status,Status.LAUNCHED);self.assertEqual(f.calls.count('launch'),1)
    def test_incomplete_launch_once(self):
        f=Fake(View((),None,False));r=f.run();self.assertEqual(r.status,Status.UNKNOWN);self.assertEqual(f.calls.count('launch'),1);self.assertIn('submitted',r.detail)
    def test_unobserved_no_retry_new_command(self):
        f=Fake(View((),None,True));self.assertFalse(f.run().verified);self.assertEqual(f.calls.count('launch'),1);f.views=[View((W,),W.token,True)];self.assertTrue(f.run().verified)
    def test_arbitrary_unregistered(self):
        f=Fake(View((),None,True));self.assertEqual(f.run('arbitrary --cmd').status,Status.UNAVAILABLE);self.assertEqual(f.calls,[])
    def test_wrong_window(self):
        other=Window('7:99:456');f=Fake(View((W,),None,True),View((other,),other.token,True));self.assertFalse(f.run().verified);self.assertEqual(f.calls.count('activate'),1)
    def test_gio_unique_name_and_id(self):
        class Info:
            def get_id(self):return 'edge.desktop'
            def get_name(self):return 'Microsoft Edge'
            def get_display_name(self):return 'Microsoft Edge'
            def should_show(self):return True
            def launch(self,*args):self.launched=True;return True
        info=Info()
        class Other(Info):
            def get_id(self):return 'other.desktop'
        class G:
            class AppInfo:
                items=[info]
                @classmethod
                def get_all(cls):return cls.items
        p=LinuxApps(UnavailableWindows(),gio=G)
        self.assertEqual(p.resolve(' ＭＩＣＲＯＳＯＦＴ　ＥＤＧＥ '),App('edge.desktop','edge.desktop'))
        self.assertEqual(open_app(p,'edge.desktop',timeout=0).status,Status.UNKNOWN);self.assertTrue(info.launched)
        G.AppInfo.items.append(Other());self.assertIsNone(p.resolve('Microsoft Edge'));self.assertEqual(p.resolve('edge.desktop'),App('edge.desktop','edge.desktop'))
if __name__=='__main__':unittest.main()
