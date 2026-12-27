import unittest

from computer_engine.runtime.presentation_binding import PresentationBinding
from computer_engine.speech.pipeline import SpeechStart, SpeechEnd, Transcript, Cancel, TtsState


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.b = PresentationBinding()
        self.b.begin('owner', 0)
        self.b.microphone('owner','mic1',opened=True,now=2)

    def send(self,event,epoch='mic1'):
        return self.b.speech('owner',epoch,event)

    def test_actual_vad_end_returns_idle_for_open_quiet_mic(self):
        self.assertTrue(self.send(SpeechStart('u',4)))
        self.assertEqual(self.b.frame(4).motion.clip,'listen')
        self.assertTrue(self.send(Transcript('u',1,'打开',False,4.1)))
        self.assertTrue(self.send(SpeechEnd('u',5)))
        self.assertEqual(self.b.frame(5).motion.clip,'idle')
        self.assertTrue(self.send(Transcript('u',2,'打开浏览器',True,6)))
        self.assertEqual(self.b.frame(6).view.transcript,'打开浏览器')
        self.assertTrue(self.b.frame(6).view.transcript_final)

    def test_late_ended_or_final_does_not_overwrite_new_turn(self):
        self.send(SpeechStart('old',4)); self.send(SpeechStart('new',5))
        self.assertFalse(self.send(SpeechEnd('old',6)))
        self.assertFalse(self.send(Transcript('old',2,'旧句',True,6)))
        self.assertTrue(self.send(Transcript('new',1,'新句',False,6)))
        self.assertEqual(self.b.frame(6).view.transcript,'新句')
        self.assertEqual(self.b.frame(6).motion.clip,'listen')

    def test_true_mic_restart_ignores_old_epoch(self):
        self.b.microphone('owner','mic1',opened=False,now=4)
        self.b.microphone('owner','mic2',opened=True,now=5)
        self.assertFalse(self.send(SpeechStart('old',6)))
        self.assertFalse(self.b.microphone('owner','mic1',opened=False,now=6))
        self.assertTrue(self.send(SpeechStart('new',7),'mic2'))
        self.assertEqual(self.b.frame(7).motion.clip,'listen')

    def test_playback_cancel_request_is_not_audio_stopped(self):
        self.assertTrue(self.b.playback_state('owner',TtsState(True,5)))
        self.assertEqual(self.b.frame(5).motion.clip,'speak')
        self.assertFalse(self.send(Cancel('u','playback','barge_in',5.1)))
        self.assertTrue(self.b.frame(5.1).view.model_speaking)
        self.b.playback_state('owner',TtsState(False,6))
        self.assertEqual(self.b.frame(6).motion.clip,'idle')

    def test_real_task_has_priority_over_speech_animation(self):
        self.send(SpeechStart('u',4))
        self.b.native_event('owner','computer.label.updated',{'label':'Working'})
        self.assertEqual(self.b.frame(5,companion_visible=False).motion.clip,'act')
        self.assertEqual(self.b.frame(5,companion_visible=False).view.indicator,'capsule')
        self.b.native_stop('owner','stopping','s1',6)
        self.assertEqual(self.b.frame(6).motion.clip,'stop')
        self.b.native_stop('owner','released','s1',7)
        self.assertEqual(self.b.frame(7).motion.clip,'idle')

    def test_generation_change_rejects_old_event(self):
        self.b.begin('new-owner',4)
        self.assertFalse(self.b.playback_state('owner',TtsState(True,5)))
        self.assertFalse(self.b.native_event('owner','say',{'text':'旧句'}))
        self.assertFalse(self.b.close('owner'))


if __name__=='__main__':unittest.main()
