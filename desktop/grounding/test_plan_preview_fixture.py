"""Real Host on loopback; only the planning stream and fictional coordinates are doubled."""
from threading import Event, Thread
import sys
import unittest

from desktop.grounding.plan_preview_fixture import canned_stream
from desktop.grounding.test_order_pet_preview import channel, serve, SAMPLE
from desktop.voice.test_controller import wait

PATH = "/api/order-preview"


def publish(req, lease=None, seq=1, y=.2, after_prepare=None):
    if lease is None:
        lease = req(PATH, {"kind": "open"})[1]["lease"]
    prepared = req(PATH, {"kind": "prepare", "lease": lease, "seq": seq, "sample": {**SAMPLE, "y": y}})[1]
    if after_prepare:
        after_prepare()
    status, ack = req(PATH, {"kind": "commit", "lease": lease, "seq": seq, "proposal": prepared["proposal"]})
    revision = req("/api/state")[1]["orderPreview"]["revision"]
    assert status == 200 and ack == {"revision": revision}
    return lease, revision


def diagnostics(req):
    return req("/api/timeline")[1].get("orderPlanFixture")


class PlanPreviewTests(unittest.TestCase):
    def test_default_off_and_exact_lease_then_fragmented_success(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled), serve(plan_fixture=canned_stream if enabled else None) as (core, server):
                req = channel(server)
                lease, revision = publish(req)
                action = {"kind": "plan_start", "lease": lease, "revision": revision}
                self.assertEqual(req(PATH, action, authed=False)[0], 404)
                self.assertEqual(req(PATH, {**action,"lease":"z"*43})[0], 409)
                self.assertEqual(req(PATH, {**action,"revision":revision+1})[0], 409)
                self.assertEqual(req(PATH, {**action,"candidateId":"B-025"})[0], 400)
                self.assertEqual(req(PATH, action)[0], 200 if enabled else 409)
                got = diagnostics(req)
                if enabled:
                    self.assertEqual(got["status"],"complete")
                    self.assertEqual(got["steps"], ["recheck_indicator","present_readonly_summary"])
                    self.assertEqual(req(PATH, action)[0], 409, "one attempt for this evidence")
                    self.assertEqual(req(PATH, {**action,"kind":"plan_cancel"})[0], 200)
                    self.assertNotIn("steps",diagnostics(req))
                else:
                    self.assertIsNone(got)
                self.assertIsNone(core.task)
                self.assertIsNone(core.snapshot()["receipt"])

    def test_fresh_planner_B_requires_current_voice_fence_and_survives_old_terminal(self):
        with serve(plan_fixture=canned_stream) as (core, server):
            req = channel(server)
            lease, rev_a = publish(req)
            start_a = {"kind": "plan_start", "lease": lease, "revision": rev_a}
            self.assertEqual(req(PATH, start_a)[0], 200)
            self.assertEqual(diagnostics(req)["candidateId"], "A-017")
            core.timeline.record(1, "voice", "speech")
            core.timeline.record(1, "voice", "decoded", order_cue="cancel")
            self.assertEqual(diagnostics(req), {})
            self.assertEqual(req(PATH, start_a)[0], 409)
            body = {"lease": lease, "seq": 2}
            sample = {**SAMPLE, "y": .7}
            self.assertEqual(req(PATH, {"kind": "prepare", **body, "sample": sample})[0], 409)
            body["seenSeq"] = core.timeline.order_cursor()[0]
            prepared = req(PATH, {"kind": "prepare", **body, "sample": sample})[1]
            self.assertEqual(req(PATH, {"kind": "commit", **body, "proposal": prepared["proposal"]})[0], 200)
            got = diagnostics(req)
            self.assertEqual(got["candidateId"], "B-025")
            start_b = {**start_a, "revision": got["revision"]}
            self.assertEqual(req(PATH, start_b)[0], 200)
            core.timeline.record(1, "voice", "decoded", order_cue="cancel")
            self.assertEqual(diagnostics(req)["status"], "complete")
            self.assertEqual(diagnostics(req)["candidateId"], "B-025")
            self.assertIsNone(core.task)
            self.assertIsNone(core.snapshot()["receipt"])

    def test_cancel_arriving_before_start_seals_exact_live_evidence(self):
        requests = []
        def stream(proof, stop):
            requests.append(proof.candidate)
            return canned_stream(proof, stop)
        with serve(plan_fixture=stream) as (core,server):
            req = channel(server)
            lease, rev = publish(req)
            action = {"kind":"plan_start","lease":lease,"revision":rev}
            self.assertEqual(req(PATH,{**action,"kind":"plan_cancel","lease":"z"*43})[0],409)
            self.assertEqual(req(PATH,{**action,"kind":"plan_cancel","revision":rev+1})[0],409)
            self.assertEqual(req(PATH,{**action,"kind":"plan_cancel"})[0],200)
            self.assertEqual(diagnostics(req)["status"],"cancelled")
            self.assertEqual(req(PATH,action)[0],409)
            self.assertEqual(requests,[])
            _, replacement = publish(req,lease,seq=2,y=.7)
            self.assertEqual(req(PATH,{**action,"kind":"plan_cancel"})[0],409)
            self.assertTrue(diagnostics(req)["ready"])
            self.assertEqual(req(PATH,{**action,"revision":replacement})[0],200)
            self.assertEqual(requests,["B-025"])
            self.assertIsNone(core.task)

    def test_no_prefix_terminal_or_foreign_content(self):
        cases = (
            lambda c: c[:-1],                     # incomplete final NDJSON line
            lambda c: c[:-2],                      # clean EOF without end
            lambda c: c[:2] + c[:2] + c[2:],       # duplicate step
            lambda c: c + c[-2:],                 # duplicate end
            lambda c: [b'{"version":1,"version":1}\n'],   # duplicate JSON key
            lambda c: c[:1] + [c[1].replace(b'A-017',b'X-121')] + c[2:],
            lambda c: c[:1] + [c[1].replace(b'recheck_indicator',b'write_file')] + c[2:],
            lambda c: [b'X'*2049],
        )
        for mutate in cases:
            stream = lambda proof, stop: mutate(list(canned_stream(proof, stop)))
            with serve(plan_fixture=stream) as (core,server):
                req=channel(server)
                lease, revision = publish(req)
                self.assertEqual(req(PATH,{"kind":"plan_start","lease":lease,"revision":revision})[0],200)
                state=diagnostics(req)
                self.assertEqual(state["status"],"unavailable")
                self.assertNotIn("steps",state)
                self.assertIsNone(core.task)

    def test_waiting_prefix_is_hidden_and_late_finish_cannot_publish(self):
        for trigger in ("cancel","voice","replace","lease","timeout"):
            entered, release = Event(), Event()
            observed = []
            def stream(proof, stop):
                chunks=list(canned_stream(proof, stop))
                yield from chunks[:2]
                entered.set()
                assert release.wait(3)
                yield from chunks[2:]
            with self.subTest(trigger=trigger), serve(plan_fixture=stream) as (core, server):
                req = channel(server)
                lease, revision = publish(req)
                action = {"kind":"plan_start","lease":lease,"revision":revision}
                worker=Thread(target=lambda:observed.append(channel(server)(PATH,action)[0]))
                worker.start()
                try:
                    self.assertTrue(entered.wait(1))
                    state=diagnostics(req)
                    self.assertEqual(state["status"],"waiting")
                    self.assertNotIn("steps",state)
                    if trigger=="cancel":
                        self.assertEqual(req(PATH,{**action,"kind":"plan_cancel"})[0],200)
                    elif trigger=="voice":
                        core.timeline.record(1,"voice","preview")
                    elif trigger=="replace":
                        _, next_revision=publish(req,lease,seq=2,y=.7)
                        self.assertGreater(next_revision,revision)
                    elif trigger=="lease":
                        self.assertEqual(req(PATH,{"kind":"close","lease":lease})[0],200)
                    else:
                        wait(lambda: diagnostics(req).get("status")=="cancelled")
                    self.assertNotIn("steps",diagnostics(req))
                finally:
                    release.set()
                    worker.join(2)
                    self.assertFalse(worker.is_alive())
                self.assertEqual(observed,[409])
                if trigger=="replace":
                    live=diagnostics(req)
                    self.assertEqual(live["candidateId"],"B-025")
                    self.assertTrue(live["ready"])
                    self.assertEqual(req(PATH,{**action,"kind":"plan_cancel"})[0],409)
                    self.assertEqual(req(PATH,{**action,"revision":next_revision})[0],200)
                    self.assertEqual(diagnostics(req)["status"],"complete")
                    self.assertEqual(req(PATH,{**action,"kind":"plan_cancel","revision":next_revision})[0],200)
                self.assertNotIn("steps",diagnostics(req))
                self.assertIsNone(core.task)


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixture"]:
        import json
        with serve(plan_fixture=canned_stream) as (_, server):
            print(json.dumps({"origin":server.origin,"key":server.token}),flush=True)
            sys.stdin.read()
    else:
        unittest.main()
