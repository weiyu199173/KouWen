"""Recovered offline voice adapter regression; Freefall test_voice_partial_cancel.py/test_session_audio_stop.py."""
import unittest
from computer_engine.runtime.voice import VoiceRuntime
from computer_engine.speech.pipeline import SpeechStart, SpeechEnd, Transcript, Cancel
class SessionSpy:
 def __init__(self):self.calls=[];self.current=17;self.answer=False;self.tripped=False
 def start_warming(self):self.calls.append(('warm',))
 async def answers_drive(self,text,source):self.calls.append(('clarify',text,source));return self.answer
 def guard_tripped(self):return self.tripped
 async def start(self,text,*,user):self.calls.append(('start',text,user));return text
 async def stop_task(self,task_id):self.calls.append(('stop',task_id))
 async def call(self,method):self.calls.append(('native',method))
 async def emit(self,kind,**data):self.calls.append(('event',kind,data))
def tx(id,revision,text,final=False):return Transcript(id,revision,text,final,float(revision))
class VoiceRuntimeRegression(unittest.IsolatedAsyncioTestCase):
 def setUp(self):
  self.session=SessionSpy();self.router=VoiceRuntime(self.session,clean_transcript=str.strip,is_stop=lambda t:t=='停止',cut_off_open=lambda t:t=='打开')
 async def test_final_only_and_stale_revisions(self):
  self.router.speech_start(SpeechStart('a',0));self.router.speech_start(SpeechStart('a',0))
  await self.router.transcript(tx('a',2,'打开浏览器'));await self.router.transcript(tx('a',1,'打开',True))
  self.assertEqual(self.session.calls,[('warm',)])
  self.router.speech_end(SpeechEnd('a',3))
  await self.router.transcript(tx('a',3,'打开浏览器',True));await self.router.transcript(tx('a',4,'重复指令',True))
  self.assertEqual(self.session.calls,[('warm',),('clarify','打开浏览器','voice'),('start','打开浏览器',True)])
 async def test_stop_and_second_utterance_are_independent(self):
  self.router.speech_start(SpeechStart('a',0));self.router.speech_start(SpeechStart('b',0))
  await self.router.transcript(tx('a',1,'停止',True));await self.router.transcript(tx('b',1,'打开设置',True))
  self.assertIn(('stop',17),self.session.calls);self.assertIn(('start','打开设置',True),self.session.calls)
 async def test_mic_cancel_keeps_late_final_out_and_next_turn_alive(self):
  self.router.speech_start(SpeechStart('old',0));await self.router.cancel(Cancel(None,'speech','mic disabled',1))
  await self.router.transcript(tx('old',2,'迟到的指令',True));self.router.speech_start(SpeechStart('new',2))
  await self.router.transcript(tx('new',3,'继续',True));self.assertNotIn(('start','迟到的指令',True),self.session.calls);self.assertIn(('start','继续',True),self.session.calls)
 async def test_correction_only_stops_its_selected_task(self):
  self.router.speech_start(SpeechStart('a',0));await self.router.transcript(tx('a',1,'改为打开设置',True),correction_of=8)
  self.assertEqual(self.session.calls[-2:],[('stop',8),('start','改为打开设置',True)]);self.assertNotIn(('stop',17),self.session.calls)
 async def test_clarification_is_not_second_task(self):
  self.session.answer=True;self.router.speech_start(SpeechStart('a',0));await self.router.transcript(tx('a',1,'三个小时',True))
  self.assertEqual(self.session.calls,[('warm',),('clarify','三个小时','voice')])
 async def test_playback_cancel_does_not_stop_task_and_task_cancel_does_not_stop_speech(self):
  self.router.speech_start(SpeechStart('a',0));await self.router.cancel(Cancel(None,'playback','interruption',1));await self.router.cancel(Cancel('8','task','user stop',2))
  await self.router.transcript(tx('a',3,'打开设置',True));self.assertIn(('stop',8),self.session.calls);self.assertIn(('start','打开设置',True),self.session.calls)
 async def test_actual_upstream_fullwidth_stop_survives_cleaning(self):
  from freefall.audio.utterance import is_stop,clean_transcript
  s=SessionSpy();r=VoiceRuntime(s,clean_transcript=clean_transcript,is_stop=is_stop,cut_off_open=lambda t:False)
  for i,phrase in enumerate(('（停止）','【停止】','停止','停下')):
   uid=str(i);r.speech_start(SpeechStart(uid,0));await r.transcript(tx(uid,1,phrase,True))
  self.assertEqual(s.calls.count(('stop',17)),4)
 async def test_actual_noise_and_task_text_do_not_cancel(self):
  from freefall.audio.utterance import is_stop,clean_transcript
  s=SessionSpy();r=VoiceRuntime(s,clean_transcript=clean_transcript,is_stop=is_stop,cut_off_open=lambda t:False)
  for i,phrase in enumerate(('[BLANK_AUDIO]','停止下载')):
   uid=str(i);r.speech_start(SpeechStart(uid,0));await r.transcript(tx(uid,1,phrase,True))
  self.assertNotIn(('stop',17),s.calls);self.assertIn(('start','停止下载',True),s.calls)
