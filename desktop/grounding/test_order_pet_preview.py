"""Scope/ordering tests against the real local Host/HTTP handler; fictional only."""
from contextlib import contextmanager
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
import unittest

from desktop.assistant import Assistant
from desktop.grounding.order_pet_preview import OrderPetPreview
from desktop.host import Host, make_server


SAMPLE = {"layout": 1, "x": .4, "y": .2, "rows": [[1, 0, 0, 1, .5], [2, 0, .5, 1, 1]]}


def no_native(*_, **__):
    raise AssertionError("fictional test must never execute system actions")


@contextmanager
def serve(enabled=True, *, plan_fixture=None, enable_draft=False):
    with TemporaryDirectory() as root:
        core = Host(Assistant(Path(root) / "fictional.sqlite3"), no_native, draft_executor=no_native,
                    timeline=enabled, plan_fixture=plan_fixture, enable_draft=enable_draft)
        with make_server(core) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                yield core, server
            finally:
                server.shutdown()
                worker.join(2)


def channel(server):
    client = build_opener(ProxyHandler({}))

    def request(route, data=None, *, authed=True, origin=None):
        headers = {}
        if authed:
            headers["X-Xukong-Key"] = server.token
        if data is not None:
            headers.update(Origin=origin or server.origin, **{"Content-Type": "application/json"})
        q = Request(server.origin + route, data=json.dumps(data).encode() if data is not None else None,
                    headers=headers)
        try:
            with client.open(q, timeout=3) as rsp:
                return rsp.status, json.load(rsp)
        except HTTPError as rsp:
            with rsp:
                return rsp.status, json.load(rsp)
    return request


class PreviewHostTests(unittest.TestCase):
    @staticmethod
    def publish_draft_source(req, *, previous=None, seq=1, y=.2):
        route = "/api/order-preview"
        opened = previous or req(route, {"kind":"open"})[1]
        request = {"lease":opened["lease"], "seq":seq}
        prepared = req(route, {"kind":"prepare", "sample":{**SAMPLE, "y":y}, **request})[1]
        commit = req(route, {"kind":"commit", "proposal":prepared["proposal"], **request})
        assert commit[0] == 200
        return opened, {"kind":"draft_stage", "lease":opened["lease"], "revision":commit[1]["revision"],
                        "candidateId":"A-017" if y < .5 else "B-025", "seenSeq":0}

    def test_history_draft_explicit_scope_checked_and_no_task_created(self):
        route = "/api/order-preview"
        with serve(enable_draft=False) as (_,server):
            req=channel(server)
            _,a=self.publish_draft_source(req)
            self.assertEqual(req(route,a)[0],409)
            self.assertNotIn("orderDraftOffer",req("/api/state")[1])
        with serve(enable_draft=True) as (core,server):
            req=channel(server)
            opened,a=self.publish_draft_source(req)
            for changed in ({"candidateId":"B-025"},{"revision":a["revision"]+1},{"lease":"z"*43},
                            {"seenSeq":1}):
                self.assertEqual(req(route,{**a,**changed})[0],409)
            self.assertEqual(req(route,{**a,"text":"cannot supply text"})[0],400)
            self.assertEqual(req(route,a,authed=False)[0],404)
            self.assertEqual(req(route,a)[0],200)
            self.assertEqual(req(route,a)[0],409)
            offer=req("/api/state")[1]["orderDraftOffer"]
            self.assertEqual(offer["candidateId"],"A-017")
            self.assertLessEqual(offer["remainingMs"],12000)
            self.assertEqual(req(route,{"kind":"close","lease":opened["lease"]})[0],200)
            self.assertNotIn("orderPreview",req("/api/state")[1])
            take={"kind":"draft_take","id":offer["id"]}
            self.assertEqual(req(route,take)[0],200)
            self.assertEqual(req(route,take)[0],409)
            self.assertIsNone(req("/api/state")[1]["orderDraftOffer"])
            self.assertEqual(req(route,{"kind":"draft_proof","id":offer["id"]})[1]["candidateId"],"A-017")
            self.assertEqual(req(route,{"kind":"draft_discard","id":offer["id"]})[0],200)
            self.assertEqual(req(route,{"kind":"draft_proof","id":offer["id"]})[0],409)
            self.assertIsNone(core.task)
            self.assertIsNone(core.snapshot()["receipt"])

    def test_history_draft_rejected_and_superseded_on_fresh_selection_stop_and_expiry(self):
        route="/api/order-preview"
        with serve(enable_draft=True) as (core,server):
            req=channel(server)
            now=[100.0]
            core._order_preview._clock=lambda:now[0]
            opened,a=self.publish_draft_source(req)
            self.assertEqual(req(route,a)[0],200)
            old=req("/api/state")[1]["orderDraftOffer"]
            _,b=self.publish_draft_source(req,previous=opened,seq=2,y=.8)
            self.assertEqual(req(route,a)[0],409)
            self.assertEqual(req(route,{"kind":"draft_take","id":old["id"]})[0],409)
            self.assertEqual(req(route,b)[0],200)
            current=req("/api/state")[1]["orderDraftOffer"]
            self.assertEqual(req(route,{"kind":"stop","scope":opened["scope"]})[0],200)
            self.assertEqual(req(route,{"kind":"draft_take","id":current["id"]})[0],409)
            _,latest=self.publish_draft_source(req)
            now[0]+=2
            self.assertEqual(req(route,latest)[0],409)
            core.stop_current()
            opened,latest=self.publish_draft_source(req)
            self.assertEqual(req(route,latest)[0],200)
            new=req("/api/state")[1]["orderDraftOffer"]
            self.assertEqual(req(route,{"kind":"close","lease":opened["lease"]})[0],200)
            now[0]+=13
            self.assertEqual(req(route,{"kind":"draft_take","id":new["id"]})[0],409)
            self.assertIsNone(req("/api/state")[1]["orderDraftOffer"])

    def test_default_and_stateless_P_do_not_project_a_candidate(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled), serve(enabled) as (core, server):
                req = channel(server)
                status, value = req("/api/order-demo", SAMPLE)
                self.assertEqual(status, 200 if enabled else 404)
                if enabled:
                    self.assertEqual(value, {"layout": 1, "ids": [1]})
                self.assertNotIn("orderPreview", req("/api/state")[1])
                self.assertIsNone(core.snapshot()["taskId"])
                if not enabled:
                    self.assertEqual(req("/api/order-preview", {"kind": "open"})[0], 404)

    def test_one_lease_two_tab_AB_and_stale_proposals(self):
        with serve() as (core, server):
            a, b = channel(server), channel(server)
            path = "/api/order-preview"
            self.assertEqual(a(path, {"kind": "open"}, authed=False)[0], 404)
            self.assertEqual(a(path, {"kind": "open"}, origin="http://127.0.0.1:1")[0], 404)
            first = a(path, {"kind": "open"})[1]["lease"]
            self.assertEqual(b(path, {"kind": "open"})[0], 409)
            self.assertNotIn(first, json.dumps(a("/api/state")[1]))
            step = {"lease": first, "seq": 1}
            self.assertEqual(a(path, {"kind": "prepare", "sample": SAMPLE, "candidateId": "B-025", **step})[0], 400)
            before = a(path, {"kind": "prepare", "sample": SAMPLE, **step})[1]
            self.assertEqual(before["ids"], [1])
            self.assertNotIn("orderPreview", b("/api/state")[1], "only a committed proposal is visible")
            proposal = before["proposal"]
            self.assertEqual(b(path, {"kind": "commit", **step, "lease": "z"*43, "proposal": proposal})[0], 409)
            commit = {"kind": "commit", **step, "proposal": proposal}
            self.assertEqual(a(path, commit)[0], 200)
            view = b("/api/state")[1]["orderPreview"]
            self.assertEqual(set(view), {"candidateId", "reason", "source", "revision", "remainingMs"})
            self.assertEqual((view["candidateId"], view["reason"], view["source"]),
                             ("A-017", "single_demo_row", "builtin_order_demo"))
            self.assertGreater(view["remainingMs"], 0)
            self.assertLessEqual(view["remainingMs"], 1200)
            self.assertNotIn(proposal, json.dumps(b("/api/state")[1]))
            self.assertEqual(a(path, commit)[0], 409)
            self.assertEqual(a(path, {"kind": "clear", **step, "seq": 2})[0], 200)
            self.assertEqual(a(path, {"kind": "prepare", "sample": SAMPLE, **step})[0], 409)
            self.assertEqual(a(path, commit)[0], 409)
            self.assertNotIn("orderPreview", b("/api/state")[1])
            self.assertEqual(a(path, {"kind": "close", "lease": first})[0], 200)
            second = b(path, {"kind": "open"})[1]["lease"]
            self.assertNotEqual(second, first)
            self.assertEqual(a(path, {"kind": "close", "lease": first})[0], 409)
            new_step = {"lease": second, "seq": 1}
            newer = b(path, {"kind": "prepare", "sample": {**SAMPLE, "y": .7}, **new_step})[1]
            self.assertEqual(newer["ids"], [2])
            self.assertEqual(b(path, {"kind": "commit", **new_step, "proposal": newer["proposal"]})[0], 200)
            now = a("/api/state")[1]["orderPreview"]
            self.assertEqual(now["candidateId"], "B-025")
            self.assertGreater(now["revision"], view["revision"])
            self.assertIsNone(core.snapshot()["taskId"])
            self.assertIsNone(core.snapshot()["receipt"])

    def test_stale_turn_and_bad_cursor_do_not_clear_fresh_B(self):
        with serve() as (core, server):
            req = channel(server)
            path = "/api/order-preview"
            lease = req(path, {"kind": "open"})[1]["lease"]
            core.timeline.record(11, "voice", "decoded", order_cue="select")
            cursor = req("/api/timeline")[1]["events"][-1]["seq"]
            b = {"sample": {**SAMPLE, "y": .7}, "lease": lease, "kind": "prepare", "seq": 1,
                 "seenSeq": cursor}
            offer = req(path, b)[1]["proposal"]
            self.assertEqual(req(path, {"kind": "commit", "lease": lease, "seq": 1,
                                        "seenSeq": cursor, "proposal": offer})[0], 200)
            for revision, source, kind in [(10, "voice", "preview_discarded"),
                                          (11, "voice", "preview"), (11, "voice", "decoded"),
                                          (99, "host", "preview")]:
                core.timeline.record(revision, source, kind)
            for seen, status in [(0,409), (10000,409), (True,400), (-1,400)]:
                self.assertEqual(req(path, {**b, "seq": 100, "seenSeq": seen})[0], status)
            self.assertEqual(req("/api/state")[1]["orderPreview"]["candidateId"], "B-025")
            old = req(path, {**b, "seq": 2, "seenSeq": cursor})[1]["proposal"]
            core.timeline.record(12, "voice", "preview")
            # The older prepared proof cannot be revived even using the newest observed cursor.
            self.assertEqual(req(path, {"kind": "commit", "lease": lease, "seq": 2,
                                        "seenSeq": core.timeline.order_cursor()[1], "proposal": old})[0], 409)
            self.assertNotIn("orderPreview", req("/api/state")[1])
            self.assertIsNone(core.task)

    def test_preview_stop_is_scoped_and_does_not_stop_current_task(self):
        with serve() as (core, server):
            req = channel(server)
            path = "/api/order-preview"
            a = req(path, {"kind": "open"})[1]
            job = {"lease": a["lease"], "seq": 1}
            old = req(path, {"kind": "prepare", "sample": SAMPLE, **job})[1]
            self.assertEqual(req("/api/state")[1]["orderPreviewScope"], a["scope"])
            self.assertEqual(req("/api/timeline")[1]["orderPreviewScope"], a["scope"])
            self.assertTrue(core.command({"kind": "text", "text": "算 3+4"}))
            task_id = core.snapshot()["taskId"]
            stopped = {"kind": "stop", "scope": a["scope"]}
            self.assertEqual(req(path, stopped, authed=False)[0], 404)
            self.assertEqual(req(path, stopped)[0], 200)
            s = req("/api/state")[1]
            self.assertEqual((s["taskId"], s["phase"]), (task_id, "awaiting_approval"))
            self.assertIsNone(s["receipt"])
            self.assertIsNone(s["orderPreviewScope"])
            self.assertEqual(req(path, {"kind": "commit", "proposal": old["proposal"], **job})[0], 409)
            b = req(path, {"kind": "open"})[1]
            self.assertGreater(b["scope"], a["scope"])
            self.assertEqual(req(path, stopped)[0], 409)
            self.assertEqual(req("/api/state")[1]["orderPreviewScope"], b["scope"])
            self.assertTrue(core.stop(task_id))
            self.assertEqual(req("/api/state")[1]["receipt"]["status"], "not-started")
            self.assertIsNone(req("/api/timeline")[1]["orderPreviewScope"])

    def test_revoke_stop_shutdown_and_unknown_display_bound(self):
        tick = [1.]
        with serve() as (core, server):
            core._order_preview = OrderPetPreview(lambda: tick[0])
            req = channel(server)
            path = "/api/order-preview"
            owner = req(path, {"kind": "open"})[1]["lease"]
            step = {"lease": owner, "seq": 1}
            ambiguous = {**SAMPLE, "rows": [[1, 0, 0, 1, 1], [2, 0, 0, 1, 1]]}
            result = req(path, {"kind": "prepare", "sample": ambiguous, **step})[1]
            self.assertEqual(result["ids"], [1, 2])
            self.assertIsNone(result["proposal"])
            self.assertNotIn("orderPreview", req("/api/state")[1])
            step["seq"] += 1
            proof = req(path, {"kind": "prepare", "sample": SAMPLE, **step})[1]["proposal"]
            tick[0] += .81
            self.assertEqual(req(path, {"kind": "commit", **step, "proposal": proof})[0], 409)
            step["seq"] += 1
            proof = req(path, {"kind": "prepare", "sample": SAMPLE, **step})[1]["proposal"]
            self.assertEqual(req(path, {"kind": "commit", **step, "proposal": proof})[0], 200)
            tick[0] += 1.21
            self.assertNotIn("orderPreview", req("/api/state")[1])
            step["seq"] += 1
            proof = req(path, {"kind": "prepare", "sample": SAMPLE, **step})[1]["proposal"]
            self.assertFalse(core.stop_current(), "no task; preview revoke still takes effect")
            self.assertEqual(req(path, {"kind": "commit", **step, "proposal": proof})[0], 409)
            self.assertEqual(req(path, {"kind": "open"})[0], 200)
            tick[0] += 30.01
            self.assertEqual(req(path, {"kind": "open"})[0], 200)
            core.begin_shutdown()
            self.assertEqual(req(path, {"kind": "open"})[0], 409)
            self.assertNotIn("orderPreview", req("/api/state")[1])


    def test_rejected_old_controls_do_not_revoke_current_candidate(self):
        for kind in ("stop","deny"):
            with self.subTest(kind=kind), serve() as (core, server):
                req=channel(server)
                path="/api/order-preview"
                post="/api/command"
                self.assertEqual(req(post,{"kind":"text","text":"计算 1+2"})[0],200)
                old=req("/api/state")[1]["taskId"]
                self.assertEqual(req(post,{"kind":"deny","taskId":old})[0],200)
                self.assertEqual(req(post,{"kind":"text","text":"计算 3+4"})[0],200)
                new=req("/api/state")[1]["taskId"]
                self.assertNotEqual(old,new)
                owner=req(path,{"kind":"open"})[1]["lease"]
                step={"lease":owner,"seq":1}
                offered=req(path,{"kind":"prepare","sample":SAMPLE,**step})[1]["proposal"]
                self.assertEqual(req(path,{"kind":"commit","proposal":offered,**step})[0],200)
                before=req("/api/state")[1]
                self.assertEqual(before["orderPreview"]["candidateId"],"A-017")
                self.assertEqual(req(post,{"kind":kind,"taskId":old})[0],409)
                after=req("/api/state")[1]
                self.assertEqual(after["orderPreviewScope"],before["orderPreviewScope"])
                self.assertEqual(after["orderPreview"]["revision"],before["orderPreview"]["revision"])
                self.assertEqual(after["taskId"],new)
                self.assertEqual(req(post,{"kind":"stop","taskId":new})[0],200)
                stopped=req("/api/state")[1]
                self.assertEqual(stopped["receipt"]["status"],"not-started")
                self.assertIsNone(stopped["orderPreviewScope"])
                self.assertIsNone(core._worker)

    def test_old_deny_on_already_started_phase_has_no_preview_side_effect(self):
        with serve() as (core, server):
            req=channel(server)
            path="/api/order-preview"
            self.assertEqual(req("/api/command",{"kind":"text","text":"计算 1+2"})[0],200)
            task=req("/api/state")[1]["taskId"]
            # Stage the crossed phase without authorizing or starting an executor.
            with core.lock:
                core.phase="acting"
            owner=req(path,{"kind":"open"})[1]["lease"]
            scope=req("/api/state")[1]["orderPreviewScope"]
            step={"lease":owner,"seq":1}
            proof=req(path,{"kind":"prepare","sample":SAMPLE,**step})[1]["proposal"]
            self.assertEqual(req("/api/command",{"kind":"deny","taskId":task})[0],409)
            self.assertEqual(req("/api/state")[1]["orderPreviewScope"],scope)
            self.assertFalse(core.cancel.is_set())
            self.assertEqual(req(path,{"kind":"commit","proposal":proof,**step})[0],200)
            self.assertEqual(req("/api/command",{"kind":"stop","taskId":task})[0],200)
            self.assertTrue(core.cancel.is_set())
            self.assertIsNone(req("/api/state")[1]["orderPreviewScope"])
            self.assertIsNone(core._worker)

if __name__ == "__main__":
    if sys.argv[1:] in (["--fixture"], ["--draft-fixture"]):
        # Internal child-process bootstrap only. Never print this session URL
        # or key in a test report. Exit on EOF from the owned Node process.
        with serve(enable_draft=sys.argv[1:] == ["--draft-fixture"]) as (_, server):
            print(json.dumps({"origin": server.origin, "key": server.token}), flush=True)
            sys.stdin.read()
    else:
        unittest.main()
