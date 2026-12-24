"""Original Host config/selection/Stop + inert risk fact; only mock native owner.

No physical native gesture, real parent permission, screen/mic/input, API or
SDK traffic. Tests deliberately cannot activate a device from a fact.
"""
from dataclasses import replace
import pickle
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import Mock,patch

from desktop.assistant import Assistant
from desktop.assistant import native_parent_risk as risk
from desktop.dsh_visual.pet_scope import Platform,ScopeAccess
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.host import Host
from desktop.test_dsh_delegation_flow import Gateway


class ParentRiskConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.dir=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(self.dir/"fictional.sqlite3")
        self.gateway=Gateway()
        self.platform=Platform()
        self.platform.destination=LoopbackReceiver(17043)
        self.platform.open=Mock(side_effect=AssertionError("no source open"))
        self.platform.screen_lease=Mock(side_effect=AssertionError("no source lease"))
        self.host=Host(self.app,dsh=self.gateway,dsh_project_name="fictional",
                       scope_access=ScopeAccess(self.platform,frozenset({"local","input"})))
        self.addCleanup(self.host.begin_shutdown)
        self.model=self.enterContext(patch.object(LoopbackReceiver,"model",side_effect=AssertionError("no provider")))
        self.now=101.
        self.enterContext(patch.object(risk,"monotonic",side_effect=lambda:self.now))
        self.native=risk.NativeRiskOwner(object(),object(),object(),"虚构自有工作区")
        self.live=self.native
        self.shown=None
        self.slot=self.new_slot()
        self.addCleanup(self.no_devices)

    def no_devices(self):
        self.platform.open.assert_not_called()
        self.platform.screen_lease.assert_not_called()
        self.model.assert_not_called()

    def new_slot(self):
        return risk.ParentRiskConfirmation(self.host,self.native,
                    read_owner=lambda:self.live,read_displayed=lambda:self.shown)

    def prepare(self,slot=None):
        return (slot or self.slot).prepare(self.native,cap_until=450.,confirm_until=120.)

    def confirm(self,slot=None):
        slot=slot or self.slot
        offer=self.prepare(slot)
        self.assertIsNotNone(offer)
        self.shown=offer
        fact=slot.confirm_from_native_gesture(self.native,offer)
        self.assertIsNotNone(fact)
        return fact

    def test_only_exact_displayed_native_offer_yields_fact_without_grant(self):
        offer=self.prepare()
        self.assertIsNotNone(offer)
        self.assertEqual((offer.project,offer.owner.label,offer.cap_until),("fictional","虚构自有工作区",450.))
        self.assertEqual(offer.recipient_label,self.platform.destination.label)
        self.assertEqual(offer.recipient_paths,self.platform.destination.paths)
        self.assertEqual(offer.purpose,"voice_computer_control")
        self.assertEqual(len(offer.disclosure),4)
        self.assertIsNone(self.slot.read_current(self.native,risk.ConfirmedRiskFact(offer)))
        self.assertIsNone(self.prepare())
        self.shown=offer
        self.assertIsNone(self.slot.confirm_from_native_gesture(self.native,replace(offer)))
        self.assertIsNone(self.slot.confirm_from_native_gesture(replace(self.native),offer))
        self.assertIsNone(self.slot.confirm_from_native_gesture(self.native,{"kind":"confirm"}))
        result=[]
        thread=threading.Thread(target=lambda:result.append(self.slot.confirm_from_native_gesture(self.native,offer)))
        thread.start();thread.join(2)
        self.assertEqual(result,[None])
        fact=self.slot.confirm_from_native_gesture(self.native,offer)
        self.assertIsNotNone(fact)
        self.assertIs(fact.offer,offer)
        self.shown=None  # risk dialog disappears, same native owner remains
        self.assertIs(self.slot.read_current(self.native,fact),fact)
        self.assertIsNone(self.slot.read_current(self.native,replace(fact)))
        self.assertIsNone(self.slot.confirm_from_native_gesture(self.native,offer))
        self.assertIsNone(self.prepare())
        # No new Host HTTP command, no original scope or voice operation.
        self.assertFalse(self.host.command({"kind":"parent_risk_confirm","offerId":"f"*32}))
        self.assertFalse(self.host.command({"kind":"voice_capture","enabled":True,"captureRevision":1}))
        self.assertIsNone(self.host._pet_preview.attempt)
        self.assertIsNone(self.host.voice)
        self.assertEqual(self.gateway.calls,[])
        for private in (self.native,offer,fact):
            with self.assertRaises(TypeError):pickle.dumps(private)

    def test_not_shown_or_uncertain_native_dialog_poisons_once(self):
        for invalid in ("absent","copy","error"):
            with self.subTest(invalid=invalid):
                slot=self.new_slot()
                offer=self.prepare(slot)
                self.shown=replace(offer) if invalid=="copy" else None
                if invalid=="error":slot._read_displayed=Mock(side_effect=RuntimeError)
                self.assertIsNone(slot.confirm_from_native_gesture(self.native,offer))
                self.assertTrue(slot.withdrawn)
                self.shown=offer
                self.assertIsNone(slot.confirm_from_native_gesture(self.native,offer))
                self.assertIsNone(self.prepare(slot))

    def test_decline_and_late_old_offer_never_open_new_slot(self):
        old=self.prepare()
        self.shown=old
        self.assertTrue(self.slot.decline(self.native,old))
        self.assertTrue(self.slot.withdrawn)
        self.assertIsNone(self.slot.confirm_from_native_gesture(self.native,old))
        other=self.new_slot()
        fresh=self.prepare(other)
        self.assertIsNone(other.confirm_from_native_gesture(self.native,old))
        self.shown=fresh
        self.assertIsNotNone(other.confirm_from_native_gesture(self.native,fresh))

    def test_explicit_finite_choice_and_expiry_no_extension(self):
        for cap,until in ((None,120.),(True,120.),(float("inf"),120.),(float("nan"),120.),
                          (10**400,120.),(119.,120.),(450.,101.)):
            self.assertIsNone(self.slot.prepare(self.native,cap_until=cap,confirm_until=until))
        offer=self.prepare()
        self.shown=offer
        self.now=120.
        self.assertIsNone(self.slot.confirm_from_native_gesture(self.native,offer))
        self.assertTrue(self.slot.withdrawn)
        self.now=101.
        slot=self.new_slot()
        fact=self.confirm(slot)
        self.now=450.
        self.assertIsNone(slot.read_current(self.native,fact))
        self.assertTrue(slot.withdrawn)
        self.now=101.
        self.assertIsNone(slot.read_current(self.native,fact))

    def test_actual_project_roundtrip_retires_confirmed_fact(self):
        fact=self.confirm()
        selection=self.host._visual_selection
        self.host.dsh_project="another-fictional"
        self.host.dsh_project="fictional"
        self.assertIsNot(self.host._visual_selection,selection)
        self.assertIsNone(self.slot.read_current(self.native,fact))
        self.assertTrue(self.slot.withdrawn)

    def test_original_profile_file_incarnation_replacement_or_symlink_retires_fact(self):
        path=self.app.path
        prior=self.dir/"prior-fictional.sqlite3"
        replacement=self.dir/"replacement-fictional.sqlite3"
        # An entirely separate fictional profile, not a user's data.
        Assistant(replacement)
        for change in ("replacement","symlink"):
            with self.subTest(change=change):
                slot=self.new_slot()
                fact=self.confirm(slot)
                path.rename(prior)
                try:
                    if change=="replacement":replacement.rename(path)
                    else:path.symlink_to(prior)
                    self.assertIsNone(slot.read_current(self.native,fact))
                    self.assertTrue(slot.withdrawn)
                finally:
                    if change=="replacement":path.rename(replacement)
                    else:path.unlink()
                    prior.rename(path)
                self.assertIsNone(slot.read_current(self.native,fact))

    def test_actual_receiver_replace_even_equal_and_capability_narrow(self):
        for mutation in ("equal_receiver","ceiling"):
            with self.subTest(mutation=mutation):
                slot=self.new_slot()
                offer=self.prepare(slot)
                self.shown=offer
                old_receiver=self.platform.destination
                old_modes=self.host._pet_preview.modes
                if mutation=="equal_receiver":self.platform.destination=LoopbackReceiver(old_receiver.port)
                else:self.host._pet_preview.modes=frozenset({"local"})
                try:
                    self.assertIsNone(slot.confirm_from_native_gesture(self.native,offer))
                    self.assertTrue(slot.withdrawn)
                finally:
                    self.platform.destination=old_receiver
                    self.host._pet_preview.modes=old_modes
                self.assertIsNone(slot.confirm_from_native_gesture(self.native,offer))

    def test_native_generation_change_and_owner_read_exception(self):
        offer=self.prepare()
        self.shown=offer
        self.live=replace(self.native,generation=object())
        self.assertIsNone(self.slot.confirm_from_native_gesture(self.native,offer))
        self.assertTrue(self.slot.withdrawn)
        self.live=self.native
        slot=self.new_slot()
        fact=self.confirm(slot)
        slot._read_owner=Mock(side_effect=RuntimeError)
        self.assertIsNone(slot.read_current(self.native,fact))
        self.assertTrue(slot.withdrawn)

    def test_cross_thread_withdraw_does_not_wait_for_host_and_blocks_late_confirm(self):
        offer=self.prepare()
        self.shown=offer
        with self.host.lock:
            worker=threading.Thread(target=self.slot.withdraw)
            worker.start();worker.join(1)
            self.assertFalse(worker.is_alive())
        self.assertTrue(self.slot.withdrawn)
        self.assertIsNone(self.slot.confirm_from_native_gesture(self.native,offer))
        self.assertIsNone(self.prepare())

    def test_withdraw_during_actual_display_witness_fails_closed(self):
        offer=self.prepare()
        self.shown=offer
        def witness():
            worker=threading.Thread(target=self.slot.withdraw)
            worker.start();worker.join(1)
            self.assertFalse(worker.is_alive())
            return offer
        self.slot._read_displayed=witness
        self.assertIsNone(self.slot.confirm_from_native_gesture(self.native,offer))
        self.assertTrue(self.slot.withdrawn)

    def test_text_only_or_unconfigured_original_lane_cannot_prepare(self):
        old=self.host._pet_preview._platform
        for change in ("text","no_platform"):
            self.host._dsh_text_only=change=="text"
            self.host._pet_preview._platform=None if change=="no_platform" else old
            try:self.assertIsNone(self.prepare(self.new_slot()))
            finally:
                self.host._dsh_text_only=False
                self.host._pet_preview._platform=old

    def test_original_task_stop_is_distinct_from_risk_fact_withdrawal(self):
        fact=self.confirm()
        with self.host.lock:
            self.assertTrue(self.host._ask_dsh_locked("虚构目标",source="voice",fresh=True))
        until=time.monotonic()+3.
        while time.monotonic()<until:
            with self.host.lock:
                if self.host.phase=="done":break
            time.sleep(.01)
        with self.host.lock:
            self.assertEqual(self.host.phase,"done")
            task=self.host._dsh_task
        self.assertTrue(self.host.command({"kind":"dsh_stop","taskId":task.task_id,"revision":task.revision}))
        # This is the original software Stop, not a native physical action or
        # an actual parent-controlled task. The separate fact is unchanged.
        self.assertIs(self.slot.read_current(self.native,fact),fact)
        self.assertFalse(self.slot.withdrawn)
        self.assertEqual(len(self.gateway.calls),1)  # in-process fake Gateway
        self.slot.withdraw()
        self.assertIsNone(self.slot.read_current(self.native,fact))
