"""Synthetic only: in-memory SQLite; no host object, profile path, SDK, or device."""
import base64
from dataclasses import replace
import sqlite3
import unittest

from desktop.assistant import visual_effects
from delivery_contract import CORE, PIN, inspect
from memory_contract import HostSlice, Key, Memory, Refused, cache_current, commit_user_edit, pet_query, plan_user_edit, review_token


class MemoryContract(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        visual_effects.setup(self.db)
        self.k = Key("fixture-profile", "fixture-project", "a"*32, 1, "b"*32, 1, 1)
        self.db.execute("INSERT INTO visual_input_receipt VALUES(?,?,?,?,?,?,?,?)",
                        (self.k.run, 1, 1, self.k.task, 1, self.k.project, "submitted", 0))
        self.db.execute("INSERT INTO visual_input_hold VALUES(?,?,?)", (self.k.task, 1, self.k.run))
        self.new = Memory(self.k)
        self.saved = plan_user_edit(self.view(), self.new, expected_version=0, operation="save", reviewed=review_token(self.view(), self.k))

    def view(self):
        k = self.k
        return HostSlice(k.profile, k.project, k.task, k.revision,
                         visual_effects.receipts(self.db, k.project, k.serial), read_only_slot=True)

    def edit(self, old, op, **kw):
        return plan_user_edit(self.view(), old, expected_version=old.version, operation=op,
                              reviewed=None if op == "forget" else review_token(self.view(), self.k), **kw)

    def test_submitted_is_not_application_verified(self):
        card = pet_query(self.view(), self.saved)
        self.assertIn("不代表应用完成", card["detail"])
        self.assertEqual(set(card), {"phase","taskId","receiptCurrent","replySource","detail"})
        self.assertIs(card["receiptCurrent"], False)
        self.assertIsNone(card["taskId"])
        self.assertEqual(card["replySource"], "visual_progress")

    def test_busy_or_unselected_read_only_lane_is_not_replaced(self):
        for flag in (False, None, 1):
            self.assertIsNone(pet_query(replace(self.view(), read_only_slot=flag), self.saved))

    def test_round_verification_does_not_promote_step(self):
        self.db.execute("UPDATE visual_input_receipt SET goal_verified=1")
        msg = pet_query(self.view(), self.saved)["detail"]
        self.assertIn("不等于逐笔效果已证实", msg)
        self.assertIn("不代表应用完成", msg)

    def test_all_local_states_retain_original_copy(self):
        for state in visual_effects.LABELS:
            with self.subTest(state=state):
                self.db.execute("UPDATE visual_input_receipt SET state=?", (state,))
                self.assertIn(visual_effects.LABELS[state], pet_query(self.view(), self.saved)["detail"])

    def test_cross_scope_old_revision_and_synthetic_turn_do_not_substitute(self):
        v = self.view()
        changes = [dict(profile="other"), dict(project="other"), dict(active_task="c"*32),
                   dict(active_revision=2), dict(active_revision=True), dict(rows=()),
                   dict(rows=v.rows + v.rows), dict(rows=(v.rows[0][:5]+("turn/end",1),)),
                   dict(rows=(v.rows[0][:5]+("submitted",True),)),
                   dict(rows=(("d"*32,)+v.rows[0][1:],))]
        for change in changes:
            with self.subTest(change=change):
                other = replace(v, **change)
                with self.assertRaises(Refused):
                    plan_user_edit(other, self.new, expected_version=0, operation="save")
                self.assertNotIn("本机输入系统", pet_query(other, self.saved)["detail"])

    def test_correction_leaves_source_untouched_and_invalidates_cache(self):
        amended = self.edit(self.saved, "correct", annotation="甲项目需复查。")
        self.assertFalse(cache_current(amended, self.saved))
        self.assertTrue(cache_current(amended, amended))
        card = pet_query(self.view(), amended)
        self.assertIn("用户补充（非效果证据）：甲项目需复查。", card["detail"])
        self.assertIn("不代表应用完成", card["detail"])
        self.assertEqual(self.view().rows[0][5:], ("submitted",0))

    def test_receipt_changed_after_preview(self):
        old_review = review_token(self.view(), self.k)
        self.db.execute("UPDATE visual_input_receipt SET goal_verified=1")
        with self.assertRaises(Refused):
            plan_user_edit(self.view(), self.new, expected_version=0, operation="save", reviewed=old_review)

    def test_real_save_uses_only_injected_host_port_and_loses_cas_race(self):
        class FakeHostTx:
            def __init__(tx):
                tx.current, tx.lost = self.new, False
            def view_for(tx, key):
                return self.view()
            def memory_for(tx, key):
                return tx.current
            def compare_and_swap(tx, old, new):
                if tx.lost or tx.current != old:
                    return False
                tx.current = new
                return True
        tx = FakeHostTx()
        r = commit_user_edit(tx, self.k, expected_version=0, operation="save",
                             reviewed=review_token(self.view(), self.k))
        self.assertEqual(r, tx.current)
        tx.lost = True
        with self.assertRaises(Refused):
            commit_user_edit(tx, self.k, expected_version=1, operation="forget")
        self.assertEqual(tx.current, r)

    def test_stale_expected_version_denies_write(self):
        for old in (0, False, None):
            with self.subTest(old=old), self.assertRaises(Refused):
                plan_user_edit(self.view(), self.saved, expected_version=old,
                               operation="correct", annotation="新内容")

    def test_forgetting_not_a_release_or_backup_restore(self):
        amended = self.edit(self.saved, "correct", annotation="不应重现")
        retired = self.edit(amended, "forget")
        self.assertEqual((retired.state, retired.annotation), ("forgotten", ""))
        self.assertNotIn("不应重现", pet_query(self.view(), retired)["detail"])
        self.assertFalse(cache_current(retired, amended))
        self.assertFalse(cache_current(None, amended))
        with self.assertRaises(Refused):
            self.edit(retired, "save")
        self.assertEqual(self.db.execute("SELECT count(*) FROM visual_input_hold").fetchone()[0], 1)

    def test_forget_missing_source_or_old_task_still_requires_record_owner(self):
        v = replace(self.view(), active_task="c"*32, active_revision=5, rows=())
        self.assertEqual(plan_user_edit(v, self.saved, expected_version=1,
                                        operation="forget").state, "forgotten")
        for field in ("profile", "project"):
            with self.subTest(field=field), self.assertRaises(Refused):
                plan_user_edit(replace(v, **{field:"other"}), self.saved,
                               expected_version=1, operation="forget")

    def test_no_transcript_or_control_text(self):
        with self.assertRaises(Refused):
            self.edit(self.new, "save", annotation="provider transcript")
        for text in ("", "x"*241, "a\nsecret", "abc\u202edef"):
            with self.subTest(text=text), self.assertRaises(Refused):
                self.edit(self.saved, "correct", annotation=text)

    def test_stale_projection_returns_no_private_annotation(self):
        amended = self.edit(self.saved, "correct", annotation="甲项目内容")
        card = pet_query(replace(self.view(), project="other"), amended)
        self.assertNotIn("甲项目内容", card["detail"])
        self.assertNotIn(self.k.run, card["detail"])


class DeliveryContract(unittest.TestCase):
    def setUp(self):
        self.deps = {s:PIN for s in CORE}
        self.metadata = {"dependencies":self.deps}
        sri = "sha512-" + base64.b64encode(bytes(64)).decode()
        self.pkgs = {"": {"dependencies": dict(self.deps)}}
        for name in CORE:
            self.pkgs["node_modules/"+name] = {"version":PIN, "integrity":sri}
        self.lock = {"lockfileVersion":3, "packages":self.pkgs}
        self.req = 'PySide6>=6.8,<6.9; sys_platform == "win32"\npyobjc-framework-WebKit>=10; sys_platform == "darwin"'

    def report(self, platform):
        return inspect(self.metadata, self.lock, self.req, platform)

    def test_per_platform_report_is_never_release_approval(self):
        for p, needle in (("windows","PySide6"), ("macos","pyobjc-framework")):
            with self.subTest(platform=p):
                out = self.report(p)
                self.assertEqual(out["coreLockRowsAgree"], list(CORE))
                self.assertEqual(len(out["nativeShellDeclarations"]), 1)
                self.assertIn(needle, out["nativeShellDeclarations"][0])
                self.assertFalse(out["releaseApproved"])
                self.assertTrue(out["openEvidence"])

    def test_mismatches_are_named(self):
        self.pkgs["node_modules/"+CORE[0]]["integrity"] = "sha512-YQ=="
        self.pkgs[""]["dependencies"][CORE[1]] = "latest"
        self.assertEqual(self.report("macos")["missingOrInconsistentCoreRows"], list(CORE))

    def test_missing_native_declaration_not_invented(self):
        self.req = ""
        self.assertEqual(self.report("windows")["nativeShellDeclarations"], [])

    def test_bad_lock_schema_not_accepted(self):
        self.lock["lockfileVersion"] = 2
        self.assertEqual(self.report("windows")["coreLockRowsAgree"], [])


if __name__ == "__main__":
    unittest.main()
