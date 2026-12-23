"""2.5 private-window QA. Ordinary unit runs do not access any X display.

Explicit native cases FAIL on missing provenance/SDK, rather than counting
a skipped or substituted device as a successful native test.
"""
from contextlib import nullcontext
from dataclasses import replace
from email import policy
from email.parser import BytesParser
import io
import json
import os
from http.server import ThreadingHTTPServer
import sqlite3
import threading
import time
import unittest

from PIL import Image
from desktop.control.loop import InputOutcomeUnknown, run
from desktop.control.readback import shows_after_dispatch
from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.pet_scope import BoundScreen, Platform, ScopeAccess
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from .owned_window_readback import OwnedBoundary, Witness

ACTION = dict(action='click', x=45, y=45, evidence='fictional button', expected='marker changes')
DONE = dict(action='done', evidence='fictional marker changed', expected='human confirms in this test')


class _Fake:
    """Pure contract substitute. Never counted as native evidence."""
    def __init__(self):
        self.witness = Witness(Surface(5,80,50,1,42,1),(40,40))
        self.reads = self.attempts = 0
        self.changed = False
        self.during_grab = lambda: None
        self.failure = False

    def sample(self):
        return self.witness

    def pixels(self):
        self.reads += 1
        self.during_grab()
        return Image.new('RGB',(80,50),'green' if self.changed else 'red')

    def click(self, witness, point):
        self.attempts += 1
        if self.failure:
            raise OSError('synthetic unknown receipt')
        self.changed = True


def _bound(source, *, live=lambda:True, input_enabled=True):
    return BoundScreen(source.open(), source.initial.surface, live, input_enabled,
                       lambda:True, lambda:True, lambda:None)


class Boundary(unittest.TestCase):
    def setUp(self):
        self.native = _Fake()
        self.source = OwnedBoundary(self.native)
        self.screen = _bound(self.source)

    def test_original_frame_consumed_and_new_capture_same_owner(self):
        old=self.screen.capture()
        self.assertTrue(self.screen.apply(old,ACTION,lambda:False))
        ended=time.monotonic()
        new=self.screen.capture()
        self.assertNotEqual(new.png,old.png)
        self.assertEqual(new.target_scope,old.target_scope)
        self.assertTrue(shows_after_dispatch(new,ended,time.monotonic()))
        self.assertFalse(self.screen.apply(old,ACTION,lambda:False))
        self.assertEqual(self.native.attempts,1)

    def test_no_authority_key_and_revocation_never_send(self):
        a=_bound(self.source,input_enabled=False)
        frame=a.capture()
        self.assertFalse(a.apply(frame,ACTION,lambda:False))
        self.assertEqual(self.native.attempts,0)
        frame=self.screen.capture()
        self.assertFalse(self.screen.apply(frame,dict(action='key',key='Tab'),lambda:False))
        frame=self.screen.capture()
        self.assertFalse(self.screen.apply(frame,ACTION,lambda:True))
        self.assertEqual(self.native.attempts,0)

    def test_observed_move_and_return_permanently_retires(self):
        original=self.native.witness
        self.native.witness=replace(original,origin=(41,40))
        with self.assertRaises(PermissionError):
            self.screen.capture()
        self.native.witness=original
        with self.assertRaises(PermissionError):
            self.screen.capture()
        self.assertEqual((self.native.reads,self.native.attempts),(0,0))

    def test_target_changes_during_grab_no_frame(self):
        self.native.during_grab=lambda:setattr(self.native,'witness',
             replace(self.native.witness,surface=replace(self.native.witness.surface,generation=2)))
        with self.assertRaises(PermissionError):
            self.screen.capture()
        self.assertIsNone(self.screen.frame)
        self.assertEqual(self.native.attempts,0)

    def test_transport_never_connects_without_private_provenance(self):
        from unittest.mock import patch
        from .owned_xvfb_window import Window
        with patch('desktop.qa.owned_xvfb_window.require_private_xvfb', side_effect=PermissionError), \
                patch('desktop.qa.owned_xvfb_window.C.CDLL') as connect, self.assertRaises(PermissionError):
            Window()
        connect.assert_not_called()

    def test_unknown_is_not_retried_even_after_new_frame(self):
        old=self.screen.capture()
        self.native.failure=True
        with self.assertRaises(InputOutcomeUnknown):
            self.screen.apply(old,ACTION,lambda:False)
        with self.assertRaises(PermissionError):
            self.screen.capture()
        self.assertEqual(self.native.attempts,1)


def marker(image):
    from .owned_xvfb_window import MARK
    x,y,w,h=MARK
    return image.convert('RGB').getpixel((x+w//2,y+h//2))


def frame_marker(frame):
    with Image.open(io.BytesIO(frame.png),formats=('PNG',)) as image:
        return marker(image)


@unittest.skipUnless(os.environ.get('KW_OWNED_XVFB_QA') == '1',
                     'explicit private Xvfb native QA not requested')
class ActualWindow(unittest.TestCase):
    def window(self, **kwargs):
        from .owned_xvfb_window import Window
        return self.enterContext(Window(**kwargs))

    def test_actual_pixels_native_events_and_fresh_readback(self):
        from .owned_xvfb_window import BEFORE,AFTER
        native=self.window()
        source=OwnedBoundary(native)
        screen=_bound(source)
        before=screen.capture()
        self.assertEqual(frame_marker(before),tuple(BEFORE.to_bytes(3,'big')))
        self.assertTrue(screen.apply(before,ACTION,lambda:False))
        ended=time.monotonic()
        after=screen.capture()
        self.assertEqual(frame_marker(after),tuple(AFTER.to_bytes(3,'big')))
        self.assertTrue(shows_after_dispatch(after,ended,time.monotonic()))
        self.assertEqual(before.target_scope,after.target_scope)
        self.assertFalse(screen.apply(before,ACTION,lambda:False))
        self.assertEqual((native.posts,native.presses,native.releases,native.clicks),(1,1,1,1))
        print('actual private-window boundary: before/red, one native press/release, after/green, no replay')

    def test_no_change_is_unverified_and_does_not_send_again(self):
        native=self.window(unchanged=True)
        screen=_bound(OwnedBoundary(native))
        calls=[]
        def decide(_goal,frame,history):
            calls.append((frame_marker(frame),len(history)))
            return json.dumps(ACTION)
        outcome=run('fictional button',screen,decide,lambda _:True,lambda:False,steps=2)
        self.assertEqual(outcome,'unverified')
        self.assertEqual(len(calls),1)
        self.assertEqual((native.posts,native.clicks),(1,1))
        print('actual private-window boundary: submitted, unchanged readback, unverified; no second decision/input')

    def test_focus_away_and_return_does_not_revive_original(self):
        native=self.window()
        source=OwnedBoundary(native)
        screen=_bound(source)
        frame=screen.capture()
        native.switch_away_and_back()
        with self.assertRaises(PermissionError):
            screen.apply(frame,ACTION,lambda:False)
        with self.assertRaises(PermissionError):
            screen.capture()
        self.assertEqual((native.grabs,native.posts,native.clicks),(1,0,0))
        print('actual private-window boundary: native FocusOut retired old frame permanently, zero replacement grab/input')


# Reuse the original private Host command/challenge and official SDK test receiver.
from desktop.dsh_visual import test_pet_scope as _pet_scope
from desktop.assistant.test_dsh import SDK


@unittest.skipUnless(os.environ.get('KW_OWNED_XVFB_HOST') == '1',
                     'explicit Host + locked local SDK private-Xvfb QA not requested')
class ActualHost(unittest.TestCase):
    setup_app = _pet_scope.PetScope.setup_app
    bind = _pet_scope.PetScope.bind
    call = _pet_scope.PetScope.call
    wait = _pet_scope.PetScope.wait
    prepared = _pet_scope.PetScope.prepared
    watching = _pet_scope.PetScope.watching
    wait_for_terminal = _pet_scope.PetScope.wait_for_terminal

    def counters(self):
        return self.native.grabs,len(self.api.seen),self.native.posts

    def setUp(self):
        self.assertTrue(SDK.is_dir(),'locked local SDK required, not substituted')
        from .owned_xvfb_window import Window
        self.native=self.enterContext(Window())
        self.source=OwnedBoundary(self.native)
        self.api=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),_pet_scope.Receiver))
        self.api.seen=[];self.api.calls=[];self.api.files=[];self.api.file_status=200
        self.api.hold=False
        self.markers=[]
        def answer(_):
            # Receiver-side decoded pixel witness, not the adapter's report.
            raw=self.api.files[-1]
            boundary=raw.split(b'\r\n',1)[0][2:]
            mime=b'Content-Type: multipart/form-data; boundary='+boundary+b'\r\n\r\n'
            parts=BytesParser(policy=policy.default).parsebytes(mime+raw).iter_parts()
            part=next(p for p in parts if p.get_filename())
            with Image.open(io.BytesIO(part.get_payload(decode=True))) as im:
                self.markers.append(marker(im))
            from .owned_xvfb_window import BEFORE,AFTER
            if self.markers[-1] == tuple(BEFORE.to_bytes(3,'big')):
                return json.dumps(ACTION)
            if self.markers[-1] == tuple(AFTER.to_bytes(3,'big')):
                return json.dumps(DONE)
            return json.dumps(dict(action='ask',evidence='unexpected fictional pixels',expected='stop'))
        self.api.answer=answer
        serving=threading.Thread(target=self.api.serve_forever,daemon=True)
        serving.start()
        self.addCleanup(serving.join,2)
        self.addCleanup(self.api.shutdown)
        p=Platform()
        p.focus_delay=0
        p.open=self.source.open
        p.screen_lease=nullcontext
        p.destination=LoopbackReceiver(self.api.server_port)
        self.setup_app(ScopeAccess(p,frozenset({'local','send','input'})))
        self.addCleanup(lambda: print('actual host independent counters at test exit',
                                      self.counters(),self.native.presses,self.native.releases,
                                      self.native.clicks,len(self.markers),flush=True))

    def test_actual_host_grant_step_sdk_readback_and_no_duplicate_input(self):
        from .owned_xvfb_window import BEFORE,AFTER
        self.bind()
        token=self.prepared('input')
        self.watching()
        self.assertEqual(self.call('dsh_scope_grant',scopeId=token),{})
        self.wait(lambda:self.host._pet_preview.attempt.scope.phase=='step')
        self.assertEqual(self.native.posts,0)
        scope=self.call('dsh_scope_read',scopeId=token)['permissionScope']
        self.assertEqual(scope['action']['action'],'click')
        owned_scope=self.host._pet_preview.attempt.scope
        self.assertEqual(self.call('dsh_scope_step',scopeId=token,actionId=scope['actionId'],accept=True),{})
        # The old step remains visible briefly while its acknowledged action retires.
        # Wait for the NEW exact scope proof, not merely the old phase string.
        self.wait(lambda:(self.host._pet_preview.attempt.scope is owned_scope
                          and owned_scope.phase=='step' and owned_scope.action_proof
                          and owned_scope.action_proof != scope['actionId']
                          and owned_scope.action and owned_scope.action['action']=='done'))
        scope2=self.call('dsh_scope_read',scopeId=token)['permissionScope']
        self.assertEqual(scope2['action']['action'],'done')
        self.assertNotEqual(scope2['actionId'],scope['actionId'])
        self.assertEqual(self.call('dsh_scope_step',scopeId=token,actionId=scope2['actionId'],accept=True),{})
        self.wait_for_terminal('finished')
        self.assertEqual(self.markers,[tuple(BEFORE.to_bytes(3,'big')),tuple(AFTER.to_bytes(3,'big'))])
        self.assertEqual([path for path,_ in self.api.seen],
                         ['/v1/files','/v1/messages','/v1/files','/v1/messages'])
        self.assertEqual((self.native.posts,self.native.presses,self.native.releases,self.native.clicks),(1,1,1,1))
        self.assertEqual(self.host._pet_preview.attempt.scope.outcome,'user_verified')
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute('SELECT state FROM visual_input_receipt').fetchall(),[('submitted',)])
        print('actual original Host private gate + locked SDK loopback + native input + independent after pixels: 2 Files/2 Messages, one submit, separate final confirmation; ledger submitted')
