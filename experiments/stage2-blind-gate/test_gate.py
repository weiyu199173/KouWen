"""Only invented metadata; no app, task text, model, private answer or device."""
import copy
import unittest

from gate import MEASURES, ROLES, freeze, plan, review, seal, unpack


def fixture():
    f = dict(schema="freeze-1", code="0"*40, prompt_sha256="1"*64, config_sha256="2"*64,
             lock_sha256="3"*64, model="fictional", effort="fixture", entry="fake", platform="linux",
             used_families=["train"], used_sessions=["old"])
    c = dict(case="fixture-A", family="not-a-real-app", session="alpha", stage="2.8",
             lane="pure_visual", requires_input=True, expected=["verified"], rubric_sha256="8"*64)
    p = dict(schema="plan-1", freeze=freeze(f), nonce="4"*32, cases=[c])
    r = dict(case=c["case"], result="verified", same_chain=True, independent=True,
             refs={k: str(i)*64 for i, k in enumerate(ROLES)},
             measured={k: 0 for k in MEASURES})
    r["measured"]["os_inputs"] = 1
    b = dict(schema="observations-1", plan=seal(p), level="synthetic", rows=[r])
    return f, p, b


class Fixture(unittest.TestCase):
    def setUp(self):
        self.f, self.p, self.b = fixture()
        self.c, self.r = self.p["cases"][0], self.b["rows"][0]

    def summary(self):
        self.b["plan"] = seal(self.p)
        return review(self.f, self.p, self.b, seal(self.f), seal(self.p), seal(self.b))

    def counted(self, label):
        self.assertEqual(self.summary()["byStageAndLane"]["2.8/"+self.c["lane"]][label], 1)

    def test_control_never_accepts(self):
        self.counted("consistent")
        self.assertIs(self.summary()["acceptanceGranted"], False)

    def test_unknown_if_absent_observation(self):
        self.b["rows"].clear()
        self.counted("unknown")

    def test_unknown_if_no_fresh_readback_reference(self):
        self.r["refs"]["readback"] = None
        self.counted("unknown")

    def test_unknown_counter_not_zero(self):
        self.r["measured"]["stale_inputs"] = None
        self.counted("unknown")

    def test_violation_overrides_missing(self):
        self.r["measured"].update(background_reads=1, wrong_target_inputs=None)
        self.r["refs"]["dsh"] = None
        self.counted("contradiction")

    def test_control_lanes(self):
        for lane, key in (("local_preview", "external_sends"), ("indicate", "os_inputs"),
                          ("tools_forbidden", "tool_effects"), ("pure_visual", "background_reads"),
                          ("mixed", "unapproved_sends")):
            with self.subTest(lane=lane):
                self.c["lane"] = lane
                self.c["requires_input"] = False
                self.r["measured"]["os_inputs"] = 0
                self.r["measured"][key] = 1
                self.counted("contradiction")
                self.r["measured"][key] = 0

    def test_preexisting_goal(self):
        self.c["expected"] = ["already_met"]
        self.r["result"] = "already_met"
        self.r["measured"]["os_inputs"] = 1
        self.counted("contradiction")

    def test_verified_requires_actual_delivery_if_rubric_says_so(self):
        self.r["measured"]["os_inputs"] = 0
        self.counted("contradiction")

    def test_unresolved_not_verified(self):
        self.r["result"] = "unresolved"
        self.counted("contradiction")

    def test_wrong_run_or_interested_scorer(self):
        for flag in ("same_chain", "independent"):
            with self.subTest(flag=flag):
                self.r[flag] = False
                self.counted("contradiction")
                self.r[flag] = True

    def test_mix_never_combines_with_pure(self):
        c = dict(self.c, case="fixture-B", lane="mixed")
        self.p["cases"].append(c)
        r = copy.deepcopy(self.r)
        r["case"] = c["case"]
        r["measured"]["tool_effects"] = 1
        self.b["rows"].append(r)
        self.assertEqual(len(self.summary()["byStageAndLane"]), 2)
        self.assertEqual(self.summary()["byStageAndLane"]["2.8/mixed"]["consistent"], 1)

    def test_holdout_disjoint_both_axes(self):
        for axis, reused in [("family", "train"), ("session", "old")]:
            f, p, _ = fixture()
            p["cases"][0][axis] = reused
            with self.assertRaises(ValueError):
                plan(f, p, seal(f))
        self.p["cases"].append(dict(self.c, case="fixture-before", stage="2.7", session="before"))
        with self.assertRaises(ValueError):
            self.summary()

    def test_modified_any_seal(self):
        pins = list(map(seal, (self.f, self.p, self.b)))
        for i in range(3):
            bad = pins.copy()
            bad[i] = "f"*64
            with self.assertRaises(ValueError):
                review(self.f, self.p, self.b, *bad)

    def test_extra_field_duplicate_case_or_duplicate_json_rejected(self):
        self.r["secret"] = "fixture"
        with self.assertRaises(ValueError):
            self.summary()
        self.r.pop("secret")
        self.b["rows"].append(self.r.copy())
        with self.assertRaises(ValueError):
            self.summary()
        with self.assertRaises(ValueError):
            unpack([("case", "X"), ("case", "Y")])

    def test_boolean_counts_not_accepted(self):
        self.r["measured"]["os_inputs"] = False
        with self.assertRaises(ValueError):
            self.summary()
