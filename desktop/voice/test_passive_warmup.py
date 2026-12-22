"""Production Host/Controller/Capture, loopback JSON, virtual time/driver."""
import http.client
import json
from threading import Event, Lock, Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop import host
from . import local_asr, mic
from .test_controller import wait
from .test_mic import Abort, PortAudio
from .test_passive_session_expiry import AFTER, BEFORE, END, VirtualClock


class PassiveWarmupTests(unittest.TestCase):
    def setUp(self):
        self.clock, self.driver = VirtualClock(), PortAudio()
        self.release, self.entered = Event(), Event()
        self.model_check = lambda: None
        self.enterContext(patch.object(mic, "time", self.clock))
        self.enterContext(patch.object(host, "time", self.clock))
        self.slot = self.enterContext(patch.object(mic.Capture, "_active", Lock()))
        self.enterContext(patch.object(mic.importlib, "import_module", return_value=self.driver))

        def validate():
            self.model_check()

        def no_decode(_):
            self.fail("no audio should reach the decoder")

        self.core = host.Host(SimpleNamespace(due=list), executor=lambda *_a, **_kw: self.fail("no actions"))
        decoder = SimpleNamespace(validate=validate, decode_pcm16=no_decode)
        with patch.object(local_asr, "LocalASR", return_value=decoder):
            self.core.configure_voice("fixture-only")
        self.core.voice._clock = self.clock.monotonic
        self.server = self.enterContext(host.make_server(self.core))
        worker = Thread(target=self.server.serve_forever, kwargs={"poll_interval":.01}, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.stop_worker)

    def stop_worker(self):
        self.release.set()
        worker = self.core.mute_voice()
        if worker is not None:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        self.assertIsNone(self.core.task)
        self.assertIsNone(self.core._voice_draft)

    def request(self, command=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=2)
        try:
            headers = {"X-Xukong-Key":self.server.token,"Origin":self.server.origin}
            if command is None:
                connection.request("GET","/api/state",headers=headers)
            else:
                headers["Content-Type"] = "application/json"
                connection.request("POST","/api/command",body=json.dumps(command),headers=headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def activate(self, enabled=True, expected=200, revision=None):
        if revision is None:
            revision = self.core.voice.view()["captureRevision"]
        status, reply = self.request({"kind":"voice_capture","enabled":enabled,"captureRevision":revision})
        self.assertEqual((status,reply["ok"]),(expected,expected==200))
        return revision

    def stage(self):
        return self.core.voice.view()["stage"]

    def test_system_open_returning_at_original_deadline_never_starts_capture(self):
        self.assertEqual(self.driver.names(), [])
        self.driver.open_hook = lambda: self.clock.advance_to(END)
        self.activate()
        wait(lambda: self.stage() != "starting")
        self.assertEqual(self.driver.names().count("start"),0)
        self.assertEqual(self.stage(),"expired")
        self.assertEqual(self.driver.names().count("close"),1)
        self.assertFalse(self.slot.locked())

    def test_late_model_validation_does_not_touch_the_device(self):
        self.model_check = lambda: self.clock.advance_to(AFTER)
        self.activate()
        wait(lambda: self.stage() != "starting")
        self.assertEqual(self.driver.names(),[])
        self.assertEqual(self.stage(),"expired")
        self.assertFalse(self.slot.locked())

    def test_open_within_budget_never_renews_original_capture_end(self):
        self.driver.open_hook = lambda: self.clock.advance_to(BEFORE)
        self.activate()
        wait(lambda: self.stage() == "wake")
        self.clock.advance_to(END)
        wait(lambda: self.stage() == "expired")
        self.assertEqual(self.driver.names().count("start"),1)
        self.assertEqual(self.driver.names().count("close"),1)
        self.assertFalse(self.slot.locked())

    def test_start_call_that_returns_at_cutoff_rejects_its_late_callback(self):
        dropped = []
        def on_start():
            self.clock.advance_to(END)
            try:
                self.driver.feed()
            except Abort:
                dropped.append(True)
        self.driver.start_hook = on_start
        self.activate()
        wait(lambda: self.stage() != "starting")
        self.assertEqual(self.stage(),"expired")
        self.assertEqual(dropped,[True])
        self.assertEqual(self.driver.names().count("start"),1)
        self.assertEqual(self.driver.names().count("close"),1)
        self.assertFalse(self.slot.locked())

    def hold_device_open(self):
        def held():
            self.entered.set()
            if not self.release.wait(3):
                raise RuntimeError("fixture did not release driver")
        self.driver.open_hook = held
        id_a = self.activate()
        self.assertTrue(self.entered.wait(2))
        return id_a

    def test_hung_permission_cannot_be_reported_closed_manual_stop_stays_available(self):
        id_a = self.hold_device_open()
        self.clock.advance_to(END)
        status, waiting = self.request()
        self.assertEqual(status,200)
        self.assertTrue(waiting["voice"]["active"])
        self.assertEqual(waiting["voice"]["stage"],"starting")
        self.assertIn("已到时限",waiting["voice"]["hint"])
        self.assertNotIn("已关闭",waiting["voice"]["hint"])
        self.activate(False)
        self.assertEqual(self.stage(),"releasing")
        self.activate(expected=409)
        worker = self.core.voice._thread
        self.release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(self.stage(),"off")
        self.assertEqual(self.driver.names().count("start"),0)
        self.assertEqual(self.driver.names().count("close"),1)
        self.driver.open_hook = None
        self.activate(revision=id_a,expected=409)
        self.activate()
        wait(lambda: self.stage() == "wake")
        self.assertEqual(self.driver.names().count("start"),1)

    def test_late_handle_with_bad_close_has_unknown_release_and_blocks_reopen(self):
        self.driver.fail_close = True
        self.driver.open_hook = lambda: self.clock.advance_to(END)
        self.activate()
        wait(lambda: self.stage() != "starting")
        self.assertEqual(self.stage(),"release_unknown")
        self.assertEqual(self.driver.names().count("start"),0)
        self.assertEqual(self.driver.names().count("close"),1)
        self.assertTrue(self.slot.locked())
        self.activate(expected=409)
        self.assertEqual(self.driver.names().count("open"),1)
