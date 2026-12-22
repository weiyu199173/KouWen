import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from .local_asr import MIN_AUDIO_BYTES
from .local_kws import AcousticWake, FILES, KWSError, LocalKWS, UNITS, _keyword_file, _observed, _read_native_event
from .wake import WAKE_PHRASES

class LocalKWSPureTests(unittest.TestCase):
    def test_fixed_exact_allowlist_and_configuration(self):
        self.assertEqual(tuple(UNITS),WAKE_PHRASES)
        self.assertNotIn("虚空叩问",UNITS)
        self.assertNotIn("你好扣问",UNITS)
        with tempfile.TemporaryDirectory() as tmp:
            vocab=Path(tmp)/"tokens.txt"
            items=sorted({u for phrase in UNITS.values() for u in phrase})
            vocab.write_text("".join(f"{t} {i}\n" for i,t in enumerate(items)),encoding="utf-8")
            self.assertTrue(_keyword_file(vocab).endswith("kws_phrases.txt"))
            vocab.write_text(f"{items[0]} 0\n",encoding="utf-8")
            with self.assertRaises(KWSError):_keyword_file(vocab)
    def test_actual_timestamps_are_required_not_guessed(self):
        phrase=WAKE_PHRASES[0]; units=UNITS[phrase]
        ts=[.12,.18,.24,.31,.38,.45,.50,.68]
        self.assertEqual(_observed(phrase,units,ts,1.2),AcousticWake(phrase,.12,.68,1.2))
        for bad in ([],ts[:7],[0]*8,[float("nan")]+ts[1:],[.2,.1]+ts[2:],ts[:-1]+[1.25],[-.1]+ts[1:],[".12"]+ts[1:]):
            self.assertIsNone(_observed(phrase,units,bad,1.2))
        self.assertIsNone(_observed("你好扣问",units,ts,1.2))
        self.assertIsNone(_observed(phrase,UNITS[WAKE_PHRASES[1]],ts,1.2))
    def test_one_consuming_native_read_keeps_keyword_tokens_and_times(self):
        phrase=WAKE_PHRASES[0]
        event=Mock(keyword=phrase,tokens=UNITS[phrase],timestamps=[.1,.2,.3,.4,.5,.6,.7,.8])
        spotter=Mock(spec=["keyword_spotter"])
        spotter.keyword_spotter.get_result.side_effect=[event,Mock(keyword="")]
        stream=object()
        self.assertEqual(_read_native_event(spotter,stream,1.2),(True,AcousticWake(phrase,.1,.8,1.2)))
        spotter.keyword_spotter.get_result.assert_called_once_with(stream)
        self.assertEqual(_read_native_event(spotter,stream,1.2),(False,None))

    def test_missing_wrong_and_busy_model_fail_closed_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            detector=LocalKWS(path)
            for pcm in (None,"string",bytes(3),bytes(600000)):
                with self.assertRaises(KWSError):detector.find_pcm16(pcm)
            with self.assertRaises(KWSError):detector.validate()
            with self.assertRaises(KWSError):detector.find_pcm16(bytes(MIN_AUDIO_BYTES))
            name=FILES["encoder"][0]
            path.joinpath(name).write_bytes(b"fake")
            with self.assertRaises(KWSError):detector.validate()
            detector._lock.acquire()
            try:
                with self.assertRaisesRegex(KWSError,"正在处理"):
                    detector.find_pcm16(bytes(MIN_AUDIO_BYTES))
            finally:detector._lock.release()
            self.assertEqual(list(path.iterdir()),[path/name])

@unittest.skipUnless(os.environ.get("XK_KWS_MODEL_DIR"),"set XK_KWS_MODEL_DIR to pinned official files")
class LocalKWSModelTests(unittest.TestCase):
    def test_load_official_and_ignore_empty_or_noise(self):
        a=LocalKWS(os.environ["XK_KWS_MODEL_DIR"])
        a.validate()
        self.assertIsNone(a.find_pcm16(bytes(MIN_AUDIO_BYTES*2)))
        # Deterministic extremely soft periodic input is not a keyword; non-zero
        # fixture exercises the actual C++ model path, rather than silent shortcut.
        signal=(b"\2\0\0\0\xfe\xff\0\0"*4000)
        self.assertEqual(len(signal),MIN_AUDIO_BYTES*2)
        self.assertIsNone(a.find_pcm16(signal))

if __name__=="__main__":unittest.main()
