"""Use the real Host and fixed native witness fixture; do not initialize Qt or devices."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from ..native import qa_preflight
from .qt_owned_evidence import OwnedPreviewEvidence
from .test_qt_candidate_preview import Source, host
from . import qt_source as qa


ARGS=["--confirm-source-only","--two-window-preview","--evidence-json"]


def do_round(core, evidence, *, voice):
    a,b = Source(core,"a"*36,"fixed-a"),Source(core,"b"*36,"fixed-b")
    assert a.finish(a.start("atlas","atlas-lake"))
    first=core.snapshot()
    assert first["orderPreview"]["candidateId"] == "QA-ATLAS-01"
    evidence.observe(first,core.timeline)
    if voice:
        core.timeline.record(1,"voice","decoded",order_cue="cancel")
        withdrawn=core.snapshot()
        assert "orderPreview" not in withdrawn
        assert withdrawn["orderPreviewScope"] == first["orderPreviewScope"]
        evidence.observe(withdrawn,core.timeline)
    held = a.start("atlas","atlas-bridge")
    assert held[1] is not None
    assert qa._stop_owned_preview_scope(core,first["orderPreviewScope"],evidence) == {}
    evidence.observe(core.snapshot(),core.timeline)
    assert b.finish(b.start("seeds","seeds-salt"))
    assert not a.finish(held)
    done=core.snapshot()
    assert done["taskId"] is None and done["receipt"] is None
    evidence.observe(done,core.timeline)
    return a,b,first


class OwnedEvidence(TestCase):
    def test_exact_host_round_exports_only_fixed_milestones(self):
        for voice in (False,True):
            with self.subTest(voice=voice):
                core=host()
                clock=iter([20_000_000, 31_000_000, 42_000_000, 53_000_000, 64_000_000])
                evidence=OwnedPreviewEvidence(voice_requested=voice,clock=lambda: next(clock))
                a,b,state=do_round(core,evidence,voice=voice)
                report=evidence.report()
                self.assertTrue(report.pop("readOnlySequenceObserved"))
                self.assertFalse(report.pop("nativeReleaseQualified"))
                self.assertFalse(report.pop("effectsEnabled"))
                self.assertEqual(report.pop("missing"),[])
                self.assertFalse(report.pop("retiredAReappeared"))
                self.assertEqual(report.pop("voiceRequested"),voice)
                self.assertEqual(report.pop("kind"),"owned-qt-read-only-sequence")
                log=report.pop("observed")
                self.assertEqual(log,[{"kind":tag,"elapsedMs":11*i} for i,tag in enumerate(
                    ["qa-atlas-01-visible"]+(["voice-cancel-cue"] if voice else [])+
                    ["a-stop-acknowledged","a-scope-absent","qa-seeds-01-new-source-visible"])])
                self.assertEqual(report,{})
                output=json.dumps(evidence.report())
                for private in (a.bound.window,b.bound.window,a.generation,b.generation,a.widget.title,
                                "orderPreviewScope","revision","body","record","path","title","text"):
                    self.assertNotIn(private,output)

    def test_old_cue_and_gaps_never_become_evidence(self):
        core=host()
        probe=OwnedPreviewEvidence(voice_requested=True)
        a,b=Source(core,"a"*36,"fixed-a"),Source(core,"b"*36,"fixed-b")
        core.timeline.record(1,"voice","decoded",order_cue="cancel")
        assert a.finish(a.start("atlas","atlas-lake"))
        scope=core.snapshot()["orderPreviewScope"]
        probe.observe(core.snapshot(),core.timeline)
        core.timeline.record(1,"host","note")
        # An unrelated new event may leave that already-old voice cursor intact.
        probe.observe(core.snapshot(),core.timeline)
        self.assertEqual(core.order_preview_command({"kind":"stop","scope":scope}),{})
        assert b.finish(b.start("seeds","seeds-salt"))
        probe.observe(core.snapshot(),core.timeline)  # No actual sample in the gap.
        self.assertEqual(probe.report()["missing"],[
            "voice-cancel-cue","a-stop-acknowledged","a-scope-absent","qa-seeds-01-new-source-visible"])
        self.assertFalse(probe.report()["readOnlySequenceObserved"])

    def test_reappeared_old_a_and_non_native_payloads_do_not_pass(self):
        core=host()
        probe=OwnedPreviewEvidence(voice_requested=False)
        bogus={"orderPreviewScope":9, "orderPreview":{"source":"builtin_order_demo",
               "candidateId":"QA-ATLAS-01","revision":9,"reason":"confirmed_owned_read","raw":"not-an-output"}}
        probe.observe(bogus,core.timeline)
        self.assertEqual(probe.report()["observed"],[])
        a,b,first=do_round(core,probe,voice=False)
        probe.observe(first,core.timeline)  # Precise old scope/record replay in the harness.
        self.assertTrue(probe.report()["retiredAReappeared"])
        self.assertFalse(probe.report()["readOnlySequenceObserved"])
        self.assertNotIn("not-an-output",json.dumps(probe.report()))

    def test_cancel_after_actual_stop_is_too_late_for_voice_evidence(self):
        core=host()
        m=OwnedPreviewEvidence(voice_requested=True)
        a,b=Source(core,"a"*36,"fixed-a"),Source(core,"b"*36,"fixed-b")
        self.assertTrue(a.finish(a.start("atlas","atlas-lake")))
        first=core.snapshot()
        m.observe(first,core.timeline)
        self.assertEqual(qa._stop_owned_preview_scope(core,first["orderPreviewScope"],m),{})
        core.timeline.record(1,"voice","decoded",order_cue="cancel")
        m.observe(core.snapshot(),core.timeline)
        self.assertTrue(b.finish(b.start("seeds","seeds-salt")))
        m.observe(core.snapshot(),core.timeline)
        self.assertEqual(m.report()["missing"],["voice-cancel-cue"])
        self.assertFalse(m.report()["readOnlySequenceObserved"])

    def test_absence_does_not_fabricate_manual_stop_and_stale_receipt_is_denied(self):
        core=host()
        evidence=OwnedPreviewEvidence(voice_requested=False)
        a,b=Source(core,"a"*36,"fixed-a"),Source(core,"b"*36,"fixed-b")
        self.assertTrue(a.finish(a.start("atlas","atlas-lake")))
        first=core.snapshot()
        evidence.observe(first,core.timeline)
        scope=first["orderPreviewScope"]
        evidence.stop_receipt(scope+1,{})  # A different scope.
        evidence.stop_receipt(scope,{"ok":True})  # Not the actual close receipt.
        a.diagnostic.invalidate()
        evidence.observe(core.snapshot(),core.timeline)
        self.assertIsNone(qa._stop_owned_preview_scope(core,scope,evidence))
        self.assertTrue(b.finish(b.start("seeds","seeds-salt")))
        evidence.observe(core.snapshot(),core.timeline)
        self.assertEqual(evidence.report()["missing"],["a-stop-acknowledged"])
        self.assertFalse(evidence.report()["readOnlySequenceObserved"])

    def test_unauthorized_cli_does_not_initialize_gui_or_emit_evidence(self):
        with (patch.object(qa_preflight,"bind_owned_preview_console",return_value=None),
              patch.object(qa,"_runtime") as runtime, redirect_stdout(StringIO()) as out,
              redirect_stderr(StringIO()) as err):
            self.assertEqual(qa.main(ARGS),2)
            runtime.assert_not_called()
            self.assertEqual(out.getvalue(),"")
            self.assertIn("NOT RUN",err.getvalue())
            for args in (ARGS+["--preflight"],["--confirm-source-only","--dataset","atlas","--evidence-json"]):
                with self.assertRaises(SystemExit):
                    qa.main(args)
            runtime.assert_not_called()

    def test_real_cli_wire_one_report_per_round_and_incomplete_status(self):
        for complete in (False,True):
            with self.subTest(complete=complete):
                shared=[]
                def owned(qt,dataset,row,**opts):
                    shared.append((opts["_preview_host"],opts["_evidence"]))
                    opts["emit"]({"forbidden-test-raw":"should-never-log"})
                    return SimpleNamespace(_qa_refs=(Mock(),),close=Mock(),deleteLater=Mock())

                def run():
                    self.assertEqual(len(shared),2)
                    core,monitor=shared[0]
                    self.assertIs(shared[1][0],core)
                    self.assertIs(shared[1][1],monitor)
                    if complete:
                        do_round(core,monitor,voice=False)
                    return 0

                app=SimpleNamespace(platformName=lambda: "windows",exec=run)
                qt=(Mock(),SimpleNamespace(QApplication=Mock(return_value=app)), object(),object())
                with(patch.dict(qa.os.environ,{},clear=True),
                     patch.object(qa_preflight,"bind_owned_preview_console",return_value=lambda: True),
                     patch.object(qa,"_runtime",return_value=qt),patch.object(qa,"_register_scheme"),
                     patch.object(qa,"_create_window",side_effect=owned),redirect_stdout(StringIO()) as out):
                    self.assertEqual(qa.main(ARGS),0 if complete else 4)
                lines=out.getvalue().splitlines()
                self.assertEqual(len(lines),1)
                self.assertNotIn("should-never-log",lines[0])
                self.assertEqual(json.loads(lines[0])["readOnlySequenceObserved"],complete)
