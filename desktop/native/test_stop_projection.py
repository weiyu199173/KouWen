"""Stop UI copy must never upgrade request, cancel, race or missing receipt to success."""
import unittest
from .stop_projection import project_stop, windows_labels


def state(phase, status=None, **meta):
    receipt = {"taskId": "real-a", "status": status} | meta if status else None
    return {"phase": phase, "taskId": "real-a" if phase=="stopping" else None, "receipt": receipt, "receiptCurrent": bool(receipt)}

def voice(stage, active, **other):
    return {"available": True, "stage": stage, "active": active} | other


class StopProjectionTests(unittest.TestCase):
    def test_separates_attempt_confirmed_cancellation_and_late_finish(self):
        rows = [
            (state("stopping"), "pending", "停止中，等待回执"),
            (state("paused","stopped",stopConfirmed=True), "stopped", "已停止"),
            (state("paused","not-started"), "cancelled", "已取消，未开始"),
            (state("done","verified",stopRequested=True), "late", "已完成，停止未赶上"),
            (state("error","unverified",stopRequested=True), "unconfirmed", "未能确认停止"),
        ]
        for s, code, label in rows:
            with self.subTest(phase=s["phase"],code=code):
                self.assertEqual(project_stop(s)[:2],(code,label))

    def test_missing_wrong_or_unconfirmed_receipt_cannot_claim_stop(self):
        cases = [
            state("paused"), state("paused","stopped"),
            state("paused","stopped",stopConfirmed=False), state("paused","stopped",stopConfirmed=1),
            state("paused","stopped",stopConfirmed=True,taskId=""),
            state("paused","stopped",stopConfirmed=True) | {"taskId":"different"},
        ]
        for s in cases:
            with self.subTest(state=s):
                self.assertEqual(project_stop(s).code,"unconfirmed")
        self.assertIsNone(project_stop(state("done","verified")))


    def test_historical_receipt_cannot_label_new_conversation_or_error(self):
        old = state("done","verified",stopRequested=True)
        for phase, label in (("done","已完成"),("error","未完成")):
            newer = old | {"phase":phase,"receiptCurrent":False,"detail":"新的本地答复"}
            self.assertIsNone(project_stop(newer))
            self.assertEqual(windows_labels(newer,label)[0],label)
        old.pop("receiptCurrent")
        self.assertIsNone(project_stop(old))

    def test_tray_and_ball_do_not_mask_receipt_with_another_feature(self):
        for s in (state("stopping"), state("paused","stopped",stopConfirmed=True),
                  state("paused","not-started"),state("done","verified",stopRequested=True)):
            stopper=project_stop(s)
            s["reminder"]=True
            s["voice"]=voice("wake",True)
            title, chip, a11y, tip=windows_labels(s,"fallback",floating_ok=False)
            self.assertEqual((title,chip),(stopper.label,stopper.chip))
            self.assertIn("到点提醒",a11y)
            for phrase in (stopper.label,"麦克风","浮球不可用"):
                self.assertIn(phrase,tip)

    def test_unknown_transport_retains_distinct_label_and_running_affordance(self):
        self.assertEqual(windows_labels(state("error"),"未完成")[0],"状态未确认")
        status,chip,a11y,_=windows_labels(state("acting"),"执行中")
        self.assertEqual((status,chip),("执行中","停止任务"))
        self.assertIn("点击可请求停止",a11y)


class MicrophoneTooltipTests(unittest.TestCase):
    def tooltip(self, sample):
        return windows_labels(state("idle") | {"voice":sample},"待命")[3]

    def test_active_request_is_not_necessarily_live_microphone(self):
        for stage,label in {
            "starting":"麦克风开启待确认",
            "dictation_starting":"麦克风开启待确认",
            "wake":"麦克风已开启",
            "instruction":"麦克风已开启",
            "dictation":"麦克风已开启",
            "decoding":"正在识别语音",
            "dictation_decoding":"正在识别听写",
            "dictation_finishing":"正在结束听写",
        }.items():
            with self.subTest(stage=stage):
                self.assertEqual(self.tooltip(voice(stage,True)),f"虚空叩问 · 待命 · {label}")

    def test_release_pending_or_unknown_never_claims_open_or_closed(self):
        for stage,active,label in [
            ("releasing",False,"麦克风正在关闭"),
            ("release_unknown",True,"麦克风关闭未确认"),
            ("dictation_release_unknown",True,"麦克风关闭未确认"),
        ]:
            with self.subTest(stage=stage):
                self.assertEqual(self.tooltip(voice(stage,active)),f"虚空叩问 · 待命 · {label}")

    def test_only_explicit_current_off_receipt_can_say_closed(self):
        for v in [None,{},voice("off",False),voice("off",False,captureRevision=0,hint="麦克风已关闭。"),
                  voice("off",False,captureRevision=9,hint="其他提示"),
                  voice("off",False,available=False,captureRevision=9,hint="麦克风已关闭。"),
                  voice("expired",False),voice("error",False)]:
            with self.subTest(voice=v):
                self.assertEqual(self.tooltip(v),"虚空叩问 · 待命")
        self.assertEqual(self.tooltip(voice("off",False,captureRevision=9,hint="麦克风已关闭。")),
                         "虚空叩问 · 待命 · 麦克风已关闭")

    def test_malformed_snapshot_never_echoes_private_text_or_guesses_state(self):
        for v in [voice("wake",False),voice("wake",1),voice("wake",True,available=False),
                  voice("off",True),voice(["wake"],True),voice("虚构文本",True)]:
            with self.subTest(voice=v):
                self.assertEqual(self.tooltip(v),"虚空叩问 · 待命 · 麦克风状态未确认")


if __name__ == "__main__":
    unittest.main()


