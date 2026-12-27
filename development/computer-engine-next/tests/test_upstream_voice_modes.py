"""Recovered Freefall CLI early intent vs desktop held-talk tests. No real devices/models."""
import asyncio,json,unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock,patch
from computer_engine.runtime.session import ComputerSession
from freefall.audio import VoicePipeline
from freefall.decide import Answer
from freefall.decide.fake import FakeDecider
from freefall.config import Config
from freefall.server.session import HEADER
PCM=b'\x00\x20'*480;QUIET=bytes(960)
class CountingSTT:
 name='fake:voice-fixture'
 def __init__(self):self.calls=[]
 async def transcribe(self,pcm,rate):self.calls.append((len(pcm),rate));return 'search for jev'
class OriginalVoiceModes(unittest.IsolatedAsyncioTestCase):
 async def native(self,mode='on'):
  s=ComputerSession(Config(provider='fake',decider='fake',stt='fake',stt_early=mode,log_sessions=False));s.start=AsyncMock();s.emit=AsyncMock();self.addAsyncCleanup(s.close);return s
 def send(self,s,chunks):
  for seq,chunk in enumerate(chunks,1):s.media(HEADER.pack(2,seq*.02,seq)+chunk)
 async def release(self,s):
  await s.receive(json.dumps({'type':'input.audio.end','data':{}}))
  if s.transcription is not None:await asyncio.wait_for(s.transcription,1)
 async def test_desktop_early_transcript_waits_for_release(self):
  s=await self.native();stt=CountingSTT()
  with patch('freefall.server.session.make_stt',return_value=stt):
   self.send(s,[PCM]*30+[QUIET]*20);await asyncio.sleep(0);self.assertEqual(len(stt.calls),1)
   self.assertIsNone(s.transcription);self.assertIsNone(s.job);self.assertFalse(s.tasks.list());s.start.assert_not_awaited()
   await self.release(s);s.start.assert_awaited_once_with('search for jev',user=True);self.assertEqual(len(stt.calls),1)
 async def test_desktop_new_speech_after_pause_replaces_old_snapshot(self):
  s=await self.native();stt=CountingSTT()
  with patch('freefall.server.session.make_stt',return_value=stt):
   chunks=[PCM]*30+[QUIET]*20;self.send(s,chunks);await asyncio.sleep(0);self.assertEqual(len(stt.calls),1)
   self.send(s,[PCM]*20);await self.release(s);self.assertEqual(len(stt.calls),2);self.assertEqual(stt.calls[-1],((len(chunks)+20)*960,24000));s.start.assert_awaited_once()
 async def test_desktop_default_cloud_early_does_not_duplicate_transcription(self):
  s=await self.native('auto');stt=CountingSTT()
  with patch('freefall.server.session.make_stt',return_value=stt):
   chunks=[PCM]*30+[QUIET]*20;self.send(s,chunks);await asyncio.sleep(0);self.assertFalse(stt.calls);await self.release(s);self.assertEqual(stt.calls,[(len(chunks)*960,24000)])
 async def test_original_cli_partial_intent_precedes_final(self):
  fired=asyncio.Event();seen=[];stt=SimpleNamespace(transcribe=AsyncMock(side_effect=['search for jev','search for jev in the browser please']))
  async def chunks():
   yield b'\x40\x1f'*1440,16000;yield b'\x40\x1f'*1440,16000
   await fired.wait();yield bytes(16000),16000
  def intent(text):seen.append(('intent',text));fired.set()
  pipe=VoicePipeline(stt,FakeDecider({'addressed_to_agent':.95,'intent_complete':.9}),partial_every_s=0,min_words_for_intent=1,on_intent=intent,on_final=lambda t:seen.append(('final',t)))
  await asyncio.wait_for(pipe.run(chunks()),2);self.assertEqual(seen,[('intent','search for jev'),('final','search for jev in the browser please')])
 async def test_partial_without_both_judgments_cannot_start_early(self):
  pipe=VoicePipeline(CountingSTT(),SimpleNamespace(decide=AsyncMock(return_value=[Answer('intent_complete','predicate',probability=.95)])))
  p,_=await pipe._addressed('search for jev',partial=True);self.assertIsNone(p)
