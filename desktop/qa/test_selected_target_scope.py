"""Actual original NativeFirstApplication capability binding, synthetic local gate.
No device, external provider, credential or renderer permission.
"""
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from desktop.assistant.persistent_interaction_consent import InteractionReceiver,InteractionScope
from desktop.assistant.native_first_application import NativeFirstApplication,NativeFirstCapability
from desktop.assistant.official_desktop_speech import OfficialListeningAsrAccess

class SelectedTargetScope(TestCase):
    def setUp(self):
        self.audio=InteractionReceiver("synthetic-asr","https://asr.example.invalid/audio","1"*64)
        self.model=InteractionReceiver("deepseek-direct","https://api.deepseek.com/chat/completions","2"*64)
        self.cap=NativeFirstCapability(object(),4,self.model,"deepseek:deepseek-flash","selected-display",
            "selected-display",True,600,target_signature="a"*64,target_label="本机显示器A")
        self.receipt={"source":"x11","target_signature":"a"*64,"review":{"target_signature":"a"*64}}
        self.app=object.__new__(NativeFirstApplication)
        self.app.generation=4;self.app._capability=lambda:self.cap;self.app._cap_current=lambda c:c is self.cap
        self.app._closing=False;self.app.gateway=object();self.app.host=SimpleNamespace(_closing=False,dsh=self.app.gateway,_visual_selection=None)
        self.app.pipe=SimpleNamespace(direct_evidence=self.receipt)
        self.enterContext(patch.object(OfficialListeningAsrAccess,"native_recipient",return_value=self.audio))
    def test_actual_scope_propagates_exact_selected_display_and_display_only_label(self):
        expected=InteractionScope(self.audio,self.model,"selected-display","selected-display",
            target_signature="a"*64,target_label="本机显示器A")
        self.assertEqual(self.app.selected(),expected)
        self.assertEqual(self.app.selected().target_label,"本机显示器A")
        self.assertFalse("本机显示器A" in self.app.selected().canonical())
    def test_no_legacy_downgrade_or_mismatched_gate_target(self):
        self.app.pipe.direct_evidence={**self.receipt,"target_signature":"b"*64}
        self.assertIsNone(self.app.selected())
        self.app.pipe.direct_evidence={**self.receipt,"review":{"target_signature":"b"*64}}
        self.assertIsNone(self.app.selected())
        self.app.pipe.direct_evidence=None
        self.assertIsNone(self.app.selected())
        self.app.pipe.direct_evidence=self.receipt
        self.cap=replace(self.cap,target_signature=None,target_label=None)
        self.assertIsNone(self.app.selected()) # actual X11 Gate cannot become old range-only scope
        self.app.pipe.direct_evidence={"source":"wayland","target_signature":None,"review":{"target_signature":None}}
        self.assertEqual(self.app.selected().target_signature,None)
