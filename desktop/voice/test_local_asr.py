import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
import wave

from .local_asr import (ASRError, LocalASR, MAX_AUDIO_BYTES, MIN_AUDIO_BYTES,
                        _check_pcm, _local_file, _visible_transcript)

class LocalASRUnitTests(unittest.TestCase):
    def test_format_blocks_bad_and_excess_payloads(self):
        for wrong in (None,"a",memoryview(b"\0"*MIN_AUDIO_BYTES),bytearray(MIN_AUDIO_BYTES),
                      b"",b"a"*(MIN_AUDIO_BYTES-2),b"\0"*(MAX_AUDIO_BYTES+2),b"b"*(MIN_AUDIO_BYTES+1),
                      b"RIFF\1\2\3\4WAVE"+b"\0"*MIN_AUDIO_BYTES):
            with self.assertRaises(ASRError):_check_pcm(wrong)
        for n in (MIN_AUDIO_BYTES,MAX_AUDIO_BYTES):_check_pcm(b"\0"*n)

    def test_verification_files_not_inferred_from_name(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            f=d/"model.int8.onnx"; f.write_bytes(b"known")
            digest=hashlib.sha256(b"known").hexdigest()
            self.assertEqual(_local_file(f,5,digest),str(f))
            for size,sha in ((7,digest),(5,"0"*64)):
                with self.assertRaises(ASRError):_local_file(f,size,sha)
            with self.assertRaises(ASRError):LocalASR(d).validate()
            self.assertEqual(f.read_bytes(),b"known")

    def test_missing_model_fail_closed_or_busy(self):
        with tempfile.TemporaryDirectory() as d:
            a=LocalASR(Path(d)/"does-not-exist")
            with self.assertRaises(ASRError):a.decode_pcm16(b"\0"*MIN_AUDIO_BYTES)
            self.assertFalse(a._lock.locked())
            a._lock.acquire()
            try:
                with self.assertRaisesRegex(ASRError,"正在处理"):a.decode_pcm16(b"\0"*MIN_AUDIO_BYTES)
            finally:a._lock.release()
            self.assertEqual(list(Path(d).iterdir()),[])

    def test_finalize_only_editable_plain_text(self):
        self.assertEqual(_visible_transcript(" 打开计算器 "),"打开计算器")
        self.assertEqual(_visible_transcript(""),"")
        for wrong in (None,"大"*321,"我要\x00停止","马上\u202e停止","现在\r\n停止"):
            with self.assertRaises(ASRError):_visible_transcript(wrong)

@unittest.skipUnless(os.environ.get("XK_ASR_FIXTURES"),"set XK_ASR_FIXTURES to pinned synthetic corpus parent")
class RealASRTest(unittest.TestCase):
    def test_pinned_wavs(self):
        root=Path(os.environ["XK_ASR_FIXTURES"])
        manifest=root/"corpus"/"manifest.json"
        # Tests only the exact project-generated benign/synthetic WAVs. No clips from users.
        self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(),
                         "e13ab375ec6f88836aa9edacef29bea0680b5d4a08d907cec1ab1659b987ec44")
        a=LocalASR(root/"asr-model")
        t=time.monotonic();a.validate();init=time.monotonic()-t
        source_expected={"direct_now_a":"现在停止","negated_a":"不要现在停止",
                         "quoted_a":"请在原文中查找现在停止这四个字",
                         "ordinary_a":"现在几点了","silence":"","noise":""}
        cases=json.loads(manifest.read_text(encoding="utf-8"))["samples"]
        rows=[]
        for c in cases:
            id=c["id"]
            if id not in source_expected:continue
            path=root/"corpus"/c["file"]
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),c["sha256"])
            with wave.open(str(path),"rb") as f:
                self.assertEqual((f.getframerate(),f.getsampwidth(),f.getnchannels(),f.getcomptype()),(16000,2,1,"NONE"))
                pcm=f.readframes(f.getnframes())
                self.assertEqual(len(pcm),2*c["frames"])
            t=time.monotonic()
            observed=a.decode_pcm16(pcm)
            rows.append((id,observed,round((time.monotonic()-t)*1000,2)))
            self.assertEqual(observed,source_expected[id])
        self.assertEqual(len(rows),len(source_expected))
        print(json.dumps({"source":"frozen synthetic fixtures, no microphone","init_ms":round(init*1000,2),
                          "observed_transcript_and_ms":rows},ensure_ascii=False))

if __name__=="__main__":unittest.main()
