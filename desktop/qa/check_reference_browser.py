"""Optional Chromium evidence via the original pet; no real device or model."""
from unittest import TestCase, mock
from desktop.dsh_visual import pet_scope, test_pet_scope
from . import check_scope_browser as pet_browser


class PassiveReferenceBrowser(TestCase):
    setup_app=test_pet_scope.PetScope.setup_app
    counters=pet_browser.BrowserScope.counters

    def test_only_explicit_local_capture_yields_an_ephemeral_frame_reference(self):
        self.modes=frozenset({'local'})
        test_pet_scope.PetScope.setUp(self)
        records=[]
        original=pet_scope.shot
        def observe(frame):
            w=self.host._pet_preview.attempt.scope.references
            records.append((w,w.ordinal,w.view(w.origin,2,41).status))
            return original(frame)
        with mock.patch.object(pet_scope,'shot',side_effect=observe):
            pet_browser.BrowserScope.run_scope(self,'local')
        (w,n,status),=records
        self.assertEqual((n,status),(1,'speech_missing'))
        self.assertEqual(w.view(w.origin,2,41).status,'unavailable')
        self.assertEqual(self.counters(),(1,0,0,0))
