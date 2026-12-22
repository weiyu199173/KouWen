"""Published drafts and a later passive input fault are separate facts."""
import threading
import unittest
from unittest.mock import Mock, patch

from desktop.host import Host
from . import local_asr, mic
from .controller import FOLLOW_SILENT_END, SILENT_END
from .test_controller import LOUD, QUIET, wait
from .test_mic import Abort, PortAudio


class PassiveFaultDraftState(unittest.TestCase):
    first = "在系统编辑器写未保存草稿：请核对第一条会议纪要。"
    second = "在系统编辑器写未保存草稿：请核对第二条会议纪要。"

    def replay(self, failure, *, keep_previous=True):
        old_text,new_text=self.first,self.second
        entered,released=threading.Event(),threading.Event()
        device=PortAudio()
        attempted=Mock(side_effect=AssertionError("voice never executes a draft"))
        class Assistant:
            def due(self): return []
        class Decoder:
            n=0
            def validate(self): pass
            def decode_pcm16(self, _pcm):
                self.n += 1
                if self.n % 2==1:
                    return "你好虚空"
                if self.n==2 and keep_previous:
                    return old_text
                entered.set()
                if not released.wait(3):
                    raise RuntimeError("stand-in decoder timeout")
                return new_text

        host=Host(Assistant(),executor=attempted,draft_executor=attempted,enable_draft=True)
        decoder=Decoder()
        with patch.object(local_asr,"LocalASR",return_value=decoder):
            host.configure_voice("local-fixture",partials=False)
        voice=host.voice
        try:
            with patch.object(mic.importlib,"import_module",return_value=device):
                self.assertTrue(host.command({"kind":"voice_capture","enabled":True,"captureRevision":0}))
                wait(lambda:voice.view()["stage"]=="wake")
            capture=voice._capture
            def utterance(start, silence):
                for i,frame in enumerate([LOUD]*8+[QUIET]*silence):
                    with capture._cond:
                        device.feed(frame,adc=start+i*.03)
                    wait(lambda:not capture._queue)
            def arm(start):
                utterance(start,SILENT_END)
                wait(lambda:voice.view()["stage"]=="instruction")
            old=None
            if keep_previous:
                arm(28.)
                utterance(31.,FOLLOW_SILENT_END)
                wait(lambda:host._voice_draft is not None and voice.view()["stage"]=="wake")
                old=host.snapshot()["voiceDraft"]
                self.assertEqual(old["text"],old_text)
                device.time=35.
            if failure!="idle-disconnect":
                arm(34. if keep_previous else 28.)
                utterance(36. if keep_previous else 31.,FOLLOW_SILENT_END)
                self.assertTrue(entered.wait(1))
            if failure=="overflow":
                with capture._cond, self.assertRaises(Abort):
                    device.feed(QUIET,status=True,adc=38.)
            elif failure:
                device.cfg["finished_callback"]()
            released.set()
            if failure:
                wait(lambda:voice.view()["stage"]=="error")
            else:
                wait(lambda:host._voice_draft is not None and host._voice_draft["id"]!=old["id"]
                     and voice.view()["stage"]=="wake")
            view=host.snapshot()
            self.assertIsNone(view["taskId"])
            self.assertEqual(view["phase"],"idle")
            attempted.assert_not_called()
            if failure:
                self.assertEqual(view["voiceDraft"],old)
                self.assertFalse(view["voice"]["active"])
                self.assertNotIn("partial",view["voice"])
                self.assertNotIn(new_text,str(view))
                self.assertEqual(device.names().count("close"),1)
            else:
                self.assertEqual(view["voiceDraft"]["text"],new_text)
                self.assertEqual(device.names().count("close"),0)
            self.assertEqual(device.names().count("open"),1)
            return view
        finally:
            released.set()
            worker=voice.mute()
            if worker is not None:
                worker.join(2)
                self.assertFalse(worker.is_alive())

    def test_overflow_during_second_decode_explains_the_retained_draft(self):
        status=self.replay("overflow")["voice"]["hint"]
        self.assertIn("语音输入中断，听写已停止。",status)
        self.assertIn("如有已生成的草稿，可核对后手动发送。",status)

    def test_device_finishes_during_second_decode_keeps_the_old_draft_only(self):
        status=self.replay("disconnect")["voice"]["hint"]
        self.assertIn("麦克风输入不可用，听写已停止。",status)
        self.assertIn("如有已生成的草稿，可核对后手动发送。",status)

    def test_standby_disconnect_after_good_draft_does_not_report_failed_decode(self):
        status=self.replay("idle-disconnect")["voice"]["hint"]
        self.assertNotIn("未能打开麦克风或完成识别",status)
        self.assertIn("请重新开启麦克风。",status)

    def test_device_finishes_during_first_decode_invents_no_draft(self):
        self.replay("disconnect",keep_previous=False)

    def test_second_healthy_sentence_replaces_the_old_draft_without_starting_work(self):
        self.replay(None)
