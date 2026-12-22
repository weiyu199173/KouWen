"""Controller contracts only: local recognizer and PCM source are test doubles."""
import struct
import threading
import time
import unittest

from .kws_policy import AcousticWake

from .controller import (
    VoiceController, Utterances, FRAME_SAMPLES, SILENT_END, FOLLOW_SILENT_END, MAX_FRAMES,
)

LOUD = struct.pack("<h", 600) * FRAME_SAMPLES
QUIET = bytes(FRAME_SAMPLES * 2)

class Mic:
    def __init__(self, *utterances):
        self.frames = iter(LOUD if flag else QUIET for sequence in utterances for flag in sequence)
        self.stop = threading.Event()
        self.closed = threading.Event()
    def read_chunk(self, timeout):
        chunk = next(self.frames, None)
        if chunk is None:
            self.stop.wait(min(timeout,.012))
        return chunk
    def request_stop(self):
        self.stop.set()
    def close(self):
        self.closed.set()
        self.stop.set()

def long_utterance():
    return [True] * 20 + [False] * (FOLLOW_SILENT_END + 4)

def wait(fn):
    limit = time.monotonic() + 2
    while time.monotonic() < limit:
        if fn():
            return
        time.sleep(.01)
    raise AssertionError("no state change")

class VoiceTests(unittest.TestCase):
    def test_oversize_never_decodes_until_silence(self):
        u = Utterances()
        self.assertTrue(all(u.feed(LOUD) is None for _ in range(280)))
        self.assertTrue(all(u.feed(QUIET) is None for _ in range(22)))
        results = [p for flag in long_utterance() if (p:=u.feed(LOUD if flag else QUIET))]
        self.assertEqual(len(results), 1)
        self.assertGreaterEqual(len(results[0]), 16000)

    def test_wake_and_followup_only(self):
        sent = []
        answers = iter(["没叫醒的句子","你好虚空","打开计算器","叩问帮我，算 37×24"])
        mic = Mic(*([long_utterance()] * 4))
        v = VoiceController(lambda _: mic, lambda _: next(answers), lambda s: (sent.append(s) or True), lambda: False)
        self.assertEqual(v.view()["stage"],"off")
        v.toggle()
        try:
            wait(lambda: len(sent) == 2)
            self.assertEqual(sent,["打开计算器","算 37×24"])
        finally:
            v.mute().join(2)
        self.assertTrue(mic.closed.is_set())
        self.assertFalse(v.view()["active"])

    def test_voice_hints_distinguish_drafts_from_a_request_to_stop(self):
        cases = (
            ("你好虚空，查明天的提醒", True, "已生成听写草稿。可点「填入听写」，核对后手动发送。", "draft"),
            ("你好虚空，查明天的提醒", False, "没有生成听写草稿。请先单独说「你好虚空」，再重试。", "draft"),
            ("你好虚空，停止", True, "已发出停止请求，请查看任务回执。", "stop"),
            ("你好虚空，停止", False, "没有发出停止请求，请查看任务状态。", "stop"),
        )
        for spoken, accepted, hint, route in cases:
            with self.subTest(route=route, accepted=accepted):
                answers = iter(("你好虚空","停止") if route == "stop" else (spoken,))
                mic, seen = Mic(*([long_utterance()] * (2 if route == "stop" else 1))), []
                v = VoiceController(lambda _: mic, lambda _: next(answers),
                                    lambda _: seen.append("draft") or accepted,
                                    lambda: seen.append("stop") or accepted)
                v.toggle()
                try:
                    wait(lambda: seen and v.view()["hint"] == hint)
                    self.assertEqual(seen, [route])
                    self.assertEqual(v.view()["stage"], "wake")
                finally:
                    v.mute().join(2)

    def test_standby_first_wake_and_stop_never_call_stop_with_or_without_acoustic(self):
        for configured in (False, True):
            with self.subTest(configured=configured):
                heard, drafts, stops = [], [], []
                mic = Mic(long_utterance())
                def decode(_):
                    heard.append(True)
                    return "你好虚空，停止！"
                detect = (lambda pcm:AcousticWake("你好虚空",.10,.55,len(pcm)/32000)) if configured else None
                v = VoiceController(lambda _:mic,decode,drafts.append,lambda:stops.append(True),detect_wake=detect)
                v.toggle()
                try:
                    wait(lambda:bool(heard) and "先单独说唤醒词" in v.view()["hint"])
                    self.assertEqual((v.view()["stage"],drafts,stops),("wake",[],[]))
                finally:
                    v.mute().join(2)

    def test_quoted_or_negated_complete_phrases_stay_editable_with_markup_literal(self):
        for text in ("我说的是“停止”这两个字", "停止，但不要停", "解释<b>停止</b>的意思"):
            with self.subTest(text=text):
                mic=Mic(long_utterance(),long_utterance())
                answers=iter(("你好虚空",text))
                sent,stops=[],[]
                v=VoiceController(lambda _:mic,lambda _:next(answers),
                                  lambda draft:sent.append(draft) or True,lambda:stops.append(True))
                v.toggle()
                try:
                    wait(lambda:bool(sent))
                    self.assertEqual((sent,stops),([text],[]))
                finally:
                    v.mute().join(2)

    def test_mute_drops_even_inflight_decode(self):
        started, release = threading.Event(), threading.Event()
        mic = Mic(long_utterance())
        commands = []
        def decode(_):
            started.set()
            if not release.wait(2):
                raise RuntimeError()
            return "你好叩问，算 2+3"
        v = VoiceController(lambda _: mic, decode, commands.append, lambda: False)
        v.toggle()
        try:
            self.assertTrue(started.wait(2))
            t=v.mute()
            self.assertFalse(v.view()["active"])
        finally:
            release.set()
            v.mute().join(2)
        self.assertEqual(commands,[])
        self.assertTrue(mic.closed.is_set())

    def test_acoustic_gate_does_not_decode_ambient_miss(self):
        detector_seen, no_decode = threading.Event(), []
        mic = Mic(long_utterance())
        def detect(_):
            detector_seen.set()
            return None
        v = VoiceController(lambda _: mic, no_decode.append, self.fail, self.fail, detect_wake=detect)
        v.toggle()
        try:
            self.assertTrue(detector_seen.wait(2))
            wait(lambda: v.view()["stage"] == "wake")
            self.assertEqual(no_decode, [])
        finally:
            v.mute().join(2)

    def test_acoustic_miss_never_falls_back_to_generic_transcription(self):
        mic = Mic(long_utterance())
        started, keep = threading.Event(), []
        def detect(_):
            started.set()
            return None
        v = VoiceController(lambda _: mic, lambda _: "你好叩问，打开计算器", keep.append, self.fail, detect_wake=detect)
        v.toggle()
        try:
            self.assertTrue(started.wait(2))
            wait(lambda: v.view()["stage"] == "wake")
            self.assertEqual(keep, [])
        finally:
            v.mute().join(2)

    def test_followup_started_in_time_survives_pause_and_slow_decode(self):
        clock = [0.0]
        sent, decoded = [], []
        seq = long_utterance()
        # Starts just before the wait expires. A short pause does not
        # finish the utterance, and its final words plus decode come late.
        reply = [True] * 7 + [False] * 10 + [True] * 7 + [False] * (FOLLOW_SILENT_END + 3)
        class TimedMic(Mic):
            def __init__(self):
                super().__init__()
                self.timeline = iter([(0.03 * i, v) for i, v in enumerate(seq)] +
                                     [(9.35 + 0.03 * i, v) for i, v in enumerate(reply)])
            def read_chunk(self, timeout):
                entry = next(self.timeline, None)
                if entry is None:
                    return super().read_chunk(timeout)
                clock[0], voiced = entry
                return LOUD if voiced else QUIET
        mic = TimedMic()
        def decode(pcm):
            decoded.append(pcm)
            if len(decoded) == 1:
                return "你好叩问"
            clock[0] += 3.0
            return "算三十七乘二十四，不要取整"
        v = VoiceController(lambda _: mic, decode, lambda s: (sent.append(s) or True),
                            self.fail, clock=lambda: clock[0])
        v.toggle()
        try:
            wait(lambda: len(sent) == 1)
            self.assertEqual(sent, ["算三十七乘二十四，不要取整"])
            self.assertGreaterEqual(decoded[1].count(LOUD), 14)
            self.assertEqual(len(decoded), 2)
        finally:
            v.mute().join(2)

    def test_late_unwoken_speech_does_not_become_followup(self):
        clock = [0.0]
        sent, answers = [], iter(["你好叩问", "没有唤醒词的对话", "你好叩问，算 2+3"])
        chunks = [(t, flag) for t in (0.0, 20.0, 30.0) for flag in long_utterance()]
        class TimedMic(Mic):
            def __init__(self):
                super().__init__()
                self.timeline = iter(chunks)
            def read_chunk(self, timeout):
                entry = next(self.timeline, None)
                if entry is None:
                    return super().read_chunk(timeout)
                clock[0], voiced = entry
                return LOUD if voiced else QUIET
        mic = TimedMic()
        v = VoiceController(lambda _: mic, lambda _: next(answers),
                            lambda s: (sent.append(s) or True), self.fail, clock=lambda: clock[0])
        v.toggle()
        try:
            wait(lambda: len(sent) == 1)
            self.assertEqual(sent, ["算 2+3"])
        finally:
            v.mute().join(2)

    def test_fresh_followup_is_armed_before_listening_state(self):
        armed = threading.Event()
        sent = []
        class ArmMic(Mic):
            def arm_followup(self):
                armed.set()
        mic = ArmMic(long_utterance(), long_utterance())
        replies = iter(("你好虚空", "打开计算器"))
        def decode(_):
            answer = next(replies)
            if answer == "打开计算器":
                self.assertTrue(armed.is_set())
            return answer
        v = VoiceController(lambda _: mic, decode, lambda s: (sent.append(s) or True), self.fail)
        v.toggle()
        try:
            wait(lambda: len(sent) == 1)
            self.assertEqual(sent, ["打开计算器"])
        finally:
            v.mute().join(2)

    def test_followup_internal_pause_keeps_full_command_not_prefix(self):
        delivered, heard = [], []
        # A 660 ms pause after a clause, not two independent instructions.
        frames = [True]*8 + [False]*22 + [True]*9 + [False]*34
        mic = Mic(long_utterance(), frames)
        def decode(pcm):
            heard.append(pcm)
            if len(heard) == 1:
                return "你好虚空"
            return {8:"请明早",9:"九点核对星图"}.get(pcm.count(LOUD), "请明早九点核对星图")
        voice = VoiceController(lambda _: mic, decode,
                                lambda text: (delivered.append(text) or True), self.fail)
        voice.toggle()
        try:
            wait(lambda: bool(delivered))
            self.assertEqual(delivered, ["请明早九点核对星图"])
            self.assertEqual(len(heard), 2)
            complete = LOUD*8 + QUIET*22 + LOUD*9 + QUIET*SILENT_END
            self.assertTrue(heard[1].endswith(complete))
            self.assertIn(heard[1][:-len(complete)], tuple(QUIET*i for i in range(6)))
        finally:
            voice.mute().join(2)

    def test_exact_stop_only_on_confirmed_end_never_a_negated_prefix(self):
        for has_suffix in (False,True):
            with self.subTest(negated_suffix=has_suffix):
                drafts, stopped, heard = [], [], []
                middle = [False]*22 + [True]*8 if has_suffix else []
                mic = Mic(long_utterance(), [True]*8 + middle + [False]*34)
                def decode(pcm):
                    heard.append(pcm)
                    if len(heard) == 1:
                        return "你好叩问"
                    return "停止，但不要停" if pcm.count(LOUD) == 16 else "停止"
                voice = VoiceController(lambda _: mic, decode,
                                        lambda text: (drafts.append(text) or True),
                                        lambda: (stopped.append(True) or True))
                voice.toggle()
                try:
                    wait(lambda: bool(stopped or drafts))
                    if has_suffix:
                        self.assertEqual(stopped, [])
                        self.assertEqual(drafts, ["停止，但不要停"])
                    else:
                        self.assertEqual(stopped, [True])
                        self.assertEqual(drafts, [])
                    self.assertEqual(len(heard), 2)
                finally:
                    voice.mute().join(2)

    def test_ambiguous_acoustic_followup_cannot_stop_or_gain_trust_from_asr_only(self):
        for rearm in (False,True):
            with self.subTest(asr_only_rearm=rearm):
                answers = ["你好揣问"] + (["你好叩问"] if rearm else []) + ["立即停止"]
                mic = Mic(*[long_utterance() for _ in answers])
                decoded, detected, stopped, drafts = [], [], [], []
                def detect(pcm):
                    detected.append(pcm)
                    return AcousticWake("你好叩问", .10, .55, len(pcm)/32000)
                def decode(_):
                    value = answers[len(decoded)]
                    decoded.append(value)
                    return value
                voice = VoiceController(lambda _:mic,decode,
                                        lambda text:(drafts.append(text) or True),
                                        lambda:(stopped.append(True) or True),
                                        detect_wake=detect)
                voice.toggle()
                try:
                    wait(lambda: len(decoded) == len(answers) and voice.view()["stage"]=="wake")
                    self.assertEqual(len(detected),1)
                    self.assertFalse(stopped)
                    self.assertFalse(drafts)
                    self.assertIn("没有发出语音停止请求",voice.view()["hint"])
                finally:
                    voice.mute().join(2)

    def test_weak_followup_keeps_editable_draft_and_later_strict_wake_can_stop(self):
        heard = iter(("你好揣问","写一条测试笔记","你好叩问","立即停止"))
        mic = Mic(*[long_utterance() for _ in range(4)])
        drafts, stops = [], []
        voice=VoiceController(lambda _:mic,lambda _:next(heard),
                              lambda text:(drafts.append(text) or True),
                              lambda:(stops.append(True) or True),
                              detect_wake=lambda pcm:AcousticWake("你好叩问",.10,.55,len(pcm)/32000))
        voice.toggle()
        try:
            wait(lambda:bool(stops))
            self.assertEqual(drafts,["写一条测试笔记"])
            self.assertEqual(stops,[True])
        finally:
            voice.mute().join(2)

    def test_followup_wait_keeps_original_hard_clip_and_output_limits(self):
        u = Utterances(followup=True)
        # A long uninterrupted turn produces neither a prefix nor a staged fragment.
        for _ in range(MAX_FRAMES * 4):
            self.assertIsNone(u.feed(LOUD))
            self.assertLessEqual(len(u.frames), MAX_FRAMES)
        for _ in range(FOLLOW_SILENT_END - 1):
            self.assertIsNone(u.feed(QUIET))
            self.assertTrue(u.discard)
        self.assertIsNone(u.feed(QUIET))
        self.assertFalse(u.discard)
        # The normal silence budget still counts against transmitted PCM.
        # Additional settling silence can be held but never handed to ASR.
        for _ in range(MAX_FRAMES - SILENT_END):
            self.assertIsNone(u.feed(LOUD))
        for _ in range(FOLLOW_SILENT_END - 1):
            self.assertIsNone(u.feed(QUIET))
            self.assertLessEqual(len(u.frames), MAX_FRAMES + FOLLOW_SILENT_END - SILENT_END)
        self.assertEqual(u.feed(QUIET), LOUD*(MAX_FRAMES-SILENT_END) + QUIET*SILENT_END)

    def test_pre_wake_silence_threshold_stays_unmodified(self):
        u=Utterances()
        for _ in range(8):
            self.assertIsNone(u.feed(LOUD))
        for _ in range(SILENT_END - 1):
            self.assertIsNone(u.feed(QUIET))
        self.assertEqual(u.feed(QUIET), LOUD*8 + QUIET*SILENT_END)
