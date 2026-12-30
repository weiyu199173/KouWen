"""Installed C3 activation regression gate, never a real-device test.

Run with the candidate interpreter: /path/to/venv/bin/python -I -B
desktop/qa/run_c3_activation_gate.py. All tests use explicit synthetic
driver, model, and original native owner fixtures. No API key is used.
"""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HOST = (
    "desktop.qa.test_activated_listening_wire.ActivatedWire.test_private_native_open_two_signed_finals_mute_new_generation_without_review",
    "desktop.qa.test_activated_listening_wire.ActivatedWire.test_direct_reader_mutex_contention_does_not_retire_capture_or_reauthorize",
    "desktop.qa.test_activated_listening_wire.ActivatedWire.test_native_revoke_closes_inflight_signed_socket_and_no_late_host_input",
    "desktop.qa.test_activated_listening_wire.ActivatedWire.test_actual_os_scope_change_blocks_active_capture_no_new_review_when_restored",
    "desktop.voice.test_mic.Scope.test_direct_callback_startup_floor_and_real_overflow_remain_fail_closed",
    "desktop.qa.test_c3_cloud_wait_host.CloudWaitHost.test_audio_reader_contention_during_exact_c_claim_does_not_revoke_or_block_new_goal",
    "desktop.qa.test_c3_cloud_wait_host.CloudWaitHost.test_keyboard_model_pause_and_voice_control_same_keyboard_goal",
    "desktop.qa.test_native_c3_goal_host.GoalHost.test_capture_failure_in_native_claim_gap_does_not_orphan_new_goal_model_admission",
    "desktop.qa.test_native_c3_goal_host.GoalHost.test_sealed_voice_cloud_pause_continue_then_end_preserves_open_mic",
)
NATIVE_NAMES = (
    "test_host_missed_first_claim_no_post_known_stop_new_generation_works",
    "test_host_missed_claim_unknown_stop_no_post_later_positive_held_allows_new",
    "test_no_prior_missing_old_action_ack_can_recover_without_replaying",
    "test_no_prior_rejected_cleanup_allows_new_cloud_but_not_physical_input",
    "test_same_voice_generation_unknown_no_prior_cannot_cleanup_or_resume",
    "test_positive_held_mid_cleanup_cannot_overtake_release_worker",
)

def main():
    if not sys.flags.isolated or sys.prefix == sys.base_prefix:
        raise RuntimeError("run with the intended isolated candidate venv (-I); never a source-only interpreter")
    import freefall, computer_engine
    prefix = Path(sys.prefix).resolve()
    if not all(Path(m.__file__).resolve().is_relative_to(prefix) for m in (freefall, computer_engine)):
        raise RuntimeError("wrong installed original engine package")
    root = Path(__file__).resolve().parents[2]
    development = root / "development/computer-engine-next"
    # Make only fixtures importable, not the adjacent development package,
    # so a passing source-tree test cannot conceal a stale installed wheel.
    with tempfile.TemporaryDirectory(prefix="kouwen-c3-activation-gate-") as d:
        tmp = Path(d)
        shutil.copytree(development / "tests", tmp / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        sys.path[:0] = [str(tmp), str(root)]
        from tests import test_c3_orphan_release as orphan
        classes = [c for c in vars(orphan).values() if isinstance(c, type)
                   and c.__module__ == orphan.__name__ and issubclass(c, unittest.TestCase)
                   and all(hasattr(c, name) for name in NATIVE_NAMES)]
        if len(classes) != 1:
            raise RuntimeError("exact native orphan recovery fixture not found")
        names = [*HOST, *(f"{orphan.__name__}.{classes[0].__name__}.{name}" for name in NATIVE_NAMES)]
        suite = unittest.defaultTestLoader.loadTestsFromNames(names)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        return 0 if result.wasSuccessful() and result.testsRun == len(names) else 1

if __name__ == "__main__":
    sys.exit(main())
