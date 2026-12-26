"""Original Host/PCM/native pipe with fictional device/model/desktop.
The permission and mic lifetimes are independently exercised, no actual
mic, desktop, input, network or provider is opened.
"""
import time,unittest
from . import test_official_ordinary_voice_host as voice_fixture
from .test_independent_root_host import _Model
from desktop.dsh_visual import test_full_desktop as native_fixture
from desktop.native.linux_qa_pointer_release import QAPointerRelease

class IndependentMicPermission(unittest.TestCase):
    open=voice_fixture.VoiceHost.open
    def setUp(self):
        voice_fixture.VoiceHost.setUp(self)
        self.app=self.host.assistant;self.guard=QAPointerRelease(self.root)
        self.cap,self.opens,self.confirm,*_=native_fixture.NativeDesktopTest.construct(self)
        self.m=_Model()
        self.assertTrue(self.host.bind_independent_root(self.m,authorized=lambda:True,
            authorize_dsh=lambda *_:True,share_task=True,visual=self.cap))

    def pump(self,predicate,seconds=4):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if predicate():return True
            self.driver.push(self.driver.frame(0));time.sleep(.03)
        return predicate()

    def test_actual_mic_toggle_keeps_idle_desktop_grant_and_explicit_desktop_stop_keeps_mic(self):
        self.open()
        self.m.results.append(dict(kind="visual",goal="fictional device task"))
        self.assertTrue(self.host.command(dict(kind="text",text="fictional device request")))
        self.assertTrue(self.pump(lambda:self.host._local_reply is None and self.cap.permission_active()))
        self.assertEqual(self.opens,[1]);self.assertEqual(self.confirm,[1])
        worker=self.cap._worker;marker=self.cap._release_identity
        v=self.host.snapshot(native=True)["voice"]
        self.assertTrue(self.host.command(dict(kind="voice_capture",enabled=False,captureRevision=v["captureRevision"])))
        self.assertTrue(self.c.join(2));self.assertFalse(self.c.capture_view()["active"])
        self.assertTrue(self.cap.permission_active());self.assertIs(self.cap._worker,worker);self.assertTrue(self.guard.current(marker))
        self.open();self.assertTrue(self.cap.permission_active())
        self.assertEqual(self.opens,[1]);self.assertEqual(self.confirm,[1])
        # Explicit separate desktop Stop is not the mic toggle or a normal
        # Root task's completion, and must positively release its own grant.
        self.assertTrue(self.host.command({"kind":"independent_desktop_stop"}))
        self.assertTrue(self.pump(lambda:self.cap.join(0)))
        self.assertTrue(self.guard.absent());self.assertFalse(self.cap.permission_active())
        self.assertTrue(self.c.capture_view()["active"])
