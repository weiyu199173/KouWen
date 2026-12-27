"""The actual Root progress text; no native actor or device is started."""
import os
import sys
import threading
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from .independent_root import IndependentRootOwner, _RootWork
from .root_intent import RootIntent, RootProposal
from desktop.dsh_visual.original_rust_portal import OriginalRustPortalCapability


class RootPortalConsentHint(TestCase):
    def setUp(self):
        self.owner=object.__new__(IndependentRootOwner)
        self.owner.host=SimpleNamespace(lock=threading.RLock(),detail='')
        self.owner.visual=object.__new__(OriginalRustPortalCapability)
        self.enterContext(patch.object(self.owner,'_work_current_locked',return_value=True))
        self.enterContext(patch.dict(os.environ,{'XDG_CURRENT_DESKTOP':'ubuntu:GNOME'}))
        self.enterContext(patch.object(sys,'platform','linux'))
        self.intent=RootIntent('a'*24,'fictional desktop objective',visual=True,observe_only_available=True)

    def work(self,observe_only=False):
        return _RootWork(None,None,RootProposal(self.intent,'visual',goal=self.intent.text,observe_only=observe_only),'visual',None)

    def hint(self,work):
        self.assertTrue(self.owner._progress(work,'os_consent'))
        self.assertEqual(work.stage,'os_consent')
        self.assertEqual(work.detail,self.owner.host.detail)
        return work.detail

    def test_actual_original_gnome_drive_includes_remote_interaction_switch(self):
        self.assertEqual(self.hint(self.work()),'选中屏幕，打开允许远程交互，再点共享。')

    def test_actual_original_guide_does_not_ask_to_enable_interaction(self):
        self.assertEqual(self.hint(self.work(True)),'选中屏幕，再点共享。')

    def test_other_desktops_platforms_and_legacy_use_existing_hint(self):
        old='请在系统窗口允许屏幕和键鼠共享。'
        with patch.dict(os.environ,{'XDG_CURRENT_DESKTOP':'KDE'}):
            self.assertEqual(self.hint(self.work()),old)
        with patch.object(sys,'platform','darwin'):
            self.assertEqual(self.hint(self.work()),old)
        self.owner.visual=SimpleNamespace()
        self.assertEqual(self.hint(self.work()),old)

    def test_stale_progress_and_other_real_stages_still_unchanged(self):
        w=self.work()
        self.assertFalse(self.owner._progress(w,'os_consent','unexpected'))
        self.assertEqual(w.stage,'starting')
        self.assertTrue(self.owner._progress(w,'waiting_model'))
        self.assertEqual(w.detail,'正在理解当前桌面…')
        self.owner._work_current_locked.return_value=False
        self.assertFalse(self.owner._progress(w,'os_consent'))
        self.assertEqual(w.stage,'waiting_model')
