"""Original Mini TTS cleaning and physical playback interruption contract. Silent fake process only.
Source tests/test_display_tts_asr.py:246-255,303-324.
"""
import sys,threading,time,unittest
from unittest.mock import patch
from skydive_agent.audio.tts import LocalDesktopTTSPlayer,clean_tts_text,contains_cjk
class MiniTtsContract(unittest.TestCase):
 def test_clean_speech_keeps_human_words_and_removes_markup(self):
  raw='这是 **副屏** 上的 `README.md` 链接 [文档](https://example.com/docs) ```python\nprint(1)\n```！'
  s=clean_tts_text(raw);self.assertNotIn('```',s);self.assertNotIn('https://',s)
  self.assertIn('副屏',s);self.assertIn('README.md',s);self.assertIn('文档',s)
  self.assertEqual(clean_tts_text('"你好！我是 MiniSkydive～"<tool_call>'),'你好！我是 MiniSkydive～')
  self.assertTrue(contains_cjk(s));self.assertFalse(contains_cjk('Hello secondary monitor'))
 def test_stopping_native_player_cancels_completion_callback(self):
  p=LocalDesktopTTSPlayer();self.addCleanup(p.stop);done=threading.Event()
  # The subprocess sleeps silently, never invokes a TTS system or audio device.
  with patch.object(LocalDesktopTTSPlayer,'_build_native_command',staticmethod(lambda text,*,rate,voice:[sys.executable,'-c','import time;time.sleep(10)'])):
   self.assertTrue(p.speak_native('静音夹具',rate=1.,on_done=done.set));self.assertTrue(p.is_speaking)
   t=time.perf_counter();p.stop();self.assertFalse(p.is_speaking);self.assertLess(time.perf_counter()-t,.2)
   self.assertFalse(done.wait(.05))
