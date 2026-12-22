"""Original pet/bridge (synthetic DOM and real loopback), Host and linked runner."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import subprocess
import threading
import time
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock,patch
from PIL import Image
from desktop.assistant import Assistant,delegation
from desktop.dsh_visual import VisualModel
from desktop.dsh_visual.native import ForegroundScreen,Surface
from desktop.host import Host,make_server
from desktop.test_dsh_delegation_flow import Gateway


class PetHandoff(unittest.TestCase):
    def setup_app(self, scope_access=None):
        self.tmp=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(self.tmp/'state.sqlite3')
        self.host=Host(self.app,dsh=Gateway(),dsh_project_name='fictional',scope_access=scope_access)
        self.addCleanup(self.host.begin_shutdown)
        self.server=self.enterContext(make_server(self.host))
        thread=threading.Thread(target=self.server.serve_forever,daemon=True);thread.start()
        self.addCleanup(thread.join,2);self.addCleanup(self.server.shutdown)

    def pages(self,expected,mode="normal"):
        expire=self.tmp/'expire-synthetic-offer'
        done=threading.Event()
        def advance():
            while not done.wait(.01):
                if expire.is_file():
                    with self.host.lock:
                        if self.host._pet_preview.attempt:self.host._pet_preview.attempt.deadline=time.monotonic()-1
                    return
        if mode in ("expiry", "permission-expiry"):
            monitor=threading.Thread(target=advance,daemon=True);monitor.start()
            self.addCleanup(monitor.join,1);self.addCleanup(done.set)

        opts=self.tmp/'loopback-connection'
        opts.write_text(json.dumps(dict(expected=expected,origin=self.server.origin,key=self.server.token,mode=mode,expire=str(expire))))
        opts.chmod(0o600)
        js=Path(__file__).resolve().parents[1]/'pet/tests/support/dsh_preview_pages.cjs'
        result=subprocess.run(['node',str(js),str(opts)],capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('two pages',result.stdout)
        self.assertEqual(len(self.host.dsh.calls),1) # the separate, synthetic initial text

    def fixture(self):
        io=Mock();io.surface.return_value=Surface(42,10,10,1,5);io.ready.return_value=True
        io.grab.side_effect=lambda _:Image.new('RGB',(10,10),'white')
        seen=[]
        @contextmanager
        def source():
            screen=ForegroundScreen(io)
            def model(stop, bound, check):
                seen.append(bound)
                m=VisualModel('offline-fixture',stop.is_set,task=bound,owner_check=check)
                def exchange(owner,req,content,admit,**kw):
                    self.assertTrue(admit());self.assertTrue(kw['before_write']())
                    self.assertEqual((kw['task_id'],kw['revision']),(bound.task_id,bound.revision))
                    return json.dumps(dict(action='key',key='Tab',expected='fixture',evidence='fixture'))
                m._exchange=exchange
                return m
            yield screen,model
        self.host._pet_preview._fixture_source=source
        return io,seen

    def test_original_ui_local_start_is_real_but_no_capability_or_visual_claim(self):
        self.setup_app()
        with patch('desktop.dsh_visual.__main__.open_screen',side_effect=AssertionError),patch('builtins.input',side_effect=AssertionError):
            self.pages('awaiting_permissions')
        self.assertTrue(delegation.allow_followup(self.app,self.host._dsh_task))
        with sqlite3.connect(self.app.path) as db:
            self.assertFalse(db.execute("SELECT * FROM sqlite_master WHERE name='visual_delegation'").fetchone())

    def test_current_page_can_cancel_while_accepted_start_response_is_still_in_flight(self):
        self.setup_app();self.pages('awaiting_permissions','pending-cancel')

    def test_expired_offer_clears_private_details_and_can_be_prepared_again(self):
        self.setup_app();self.pages('awaiting_permissions','expiry')

    def test_permission_wait_expires_without_capture_and_requires_fresh_review(self):
        self.setup_app()
        with patch('desktop.dsh_visual.__main__.open_screen') as capture:
            self.pages('awaiting_permissions', 'permission-expiry')
            capture.assert_not_called()
        self.assertTrue(delegation.allow_followup(self.app, self.host._dsh_task))

    def test_cancelled_permission_wait_can_be_reviewed_again(self):
        self.setup_app()
        self.pages('awaiting_permissions', 'permission-cancel')

    def test_same_ui_and_linked_runner_use_in_memory_screen_only_and_no_input(self):
        self.setup_app();device,seen=self.fixture()
        with patch('desktop.control.cli.review',side_effect=AssertionError('no terminal/Tk consent')),patch('builtins.input',side_effect=AssertionError):
            self.pages('previewed')
        self.assertEqual(seen,[self.host._dsh_task]);device.grab.assert_called()
        device.send.assert_not_called()
        self.assertFalse(delegation.allow_followup(self.app,self.host._dsh_task))
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute('SELECT task_id,revision FROM visual_delegation').fetchall(),
                             [(seen[0].task_id,seen[0].revision)])
            self.assertEqual(db.execute('SELECT count(*) FROM visual_input_receipt').fetchone(),(0,))

class LocalHandoffExpiry(unittest.TestCase):
    def test_cancel_during_host_challenge_does_not_even_open_injected_source(self):
        from desktop.dsh_visual.__main__ import Stop
        from desktop.dsh_visual.linked import run_linked
        stop=Stop();source=Mock(side_effect=AssertionError('late source'))
        task=Mock();task.goal=task.original_goal='test'
        with patch.object(delegation,'responsive',side_effect=lambda *_:stop.set() or True):
            self.assertEqual(run_linked(object(),task,stop,source,steps=1),'interrupted')
        source.assert_not_called()
