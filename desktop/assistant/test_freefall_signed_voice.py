"""Actual sole native Capture and CompanionHost, original STT + signed receipt.

The existing Unix peer fixture stands for the original official Node transport;
the original DeepSeekTranscription really performs numeric loopback HTTP, but
no microphone, outside HTTP/model, screen or native keyboard is opened.
"""
import hashlib,importlib,socket,threading,time,unittest
from importlib.util import find_spec
from unittest.mock import patch
if find_spec('freefall') is None:raise unittest.SkipTest('locked original Freefall runtime not installed')

from . import test_official_ordinary_voice as voice_fixture
from . import test_official_ordinary_voice_host as host_fixture
from . import test_active_dsh_voice_stop as active_fixture
from .official_ordinary_voice import OrdinaryVoiceController
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.voice.test_continuous import wait


def _own_unix_fixture(case,real_socket,real_import):
    # Existing fixtures replace the global socket constructor. The original
    # provider's actual HTTP/asyncio must retain the real socket class; scope
    # the fake signed AF_UNIX listener to its two original modules instead.
    from . import official_ordinary_voice,official_ordinary_link
    from desktop.voice import mic
    old=socket.socket;old_import=importlib.import_module
    class Proxy:
        def __getattr__(self,name):return getattr(socket,name)
    proxy=Proxy();proxy.socket=old
    case.enterContext(patch.object(socket,'socket',new=real_socket))
    case.enterContext(patch.object(official_ordinary_voice,'socket',new=proxy))
    case.enterContext(patch.object(official_ordinary_link,'socket',new=proxy))
    import_proxy=Proxy();import_proxy.import_module=old_import
    case.enterContext(patch.object(importlib,'import_module',new=real_import))
    case.enterContext(patch.object(mic,'importlib',new=import_proxy))


class OriginalFreefallVoiceTest(voice_fixture.OrdinaryVoiceTest):
    def make(self):
        real_socket=socket.socket;real_import=importlib.import_module
        with patch.object(voice_fixture,'OrdinaryVoiceController',
                side_effect=lambda *a,**kw:OrdinaryVoiceController(*a,**kw,original_freefall_asr=True)):
            c,d=super().make()
        _own_unix_fixture(self,real_socket,real_import)
        self.assertTrue(c._original_freefall_asr)
        return c,d

    def test_original_cleaning_does_not_forge_raw_signed_receipt(self):
        c,d=self.make();self.open(c,d)
        self.speech_text='[coughing]';self.say(d)
        self.assertTrue(wait(lambda:len(self.uploads)==1))
        end=time.monotonic()+2
        while time.monotonic()<end:
            d.push(d.frame(0));time.sleep(.02)
            if c._source._ordinary_live_job is None:break
        self.assertEqual(self.accepted,[])
        self.speech_text='[coughing] 虚构请求'
        self.say(d,3600)
        self.assertTrue(wait(lambda:len(self.accepted)==1))
        self.assertEqual(self.accepted[0].text,self.speech_text)
        self.assertEqual(self.accepted[0].reference['goalHash'],hashlib.sha256(self.speech_text.encode()).hexdigest())
        self.assertEqual(len(self.uploads),2)
        self.assertEqual(d.device.names().count('open'),1)

    def test_short_pause_remains_one_native_utterance_one_original_asr(self):
        c,d=self.make();self.open(c,d)
        for _ in range(10):d.push(d.frame(3500))
        for _ in range(7):d.push(d.frame(0))
        for _ in range(10):d.push(d.frame(3700))
        for _ in range(52):d.push(d.frame(0))
        self.assertTrue(wait(lambda:len(self.accepted)==1))
        self.assertEqual(len(self.uploads),1)
        self.assertEqual(d.device.names().count('open'),1)

    def test_independent_stop_retires_held_speech_preserves_single_mic(self):
        c,d=self.make();self.open(c,d);self.hold=threading.Event()
        self.say(d);self.assertTrue(wait(lambda:len(self.uploads)==1))
        c.task_stopped(confirmed=False,preserve_dialogue=True)
        self.hold.set()
        end=time.monotonic()+2
        while time.monotonic()<end:
            d.push(d.frame(0));time.sleep(.02)
            if c._source._ordinary_live_job is None and c._source._reset_quiet is False:break
        self.assertEqual(self.accepted,[])
        for _ in range(35):d.push(d.frame(0))
        self.say(d,3700)
        self.assertTrue(wait(lambda:len(self.accepted)==1))
        self.assertEqual(len(self.uploads),2)
        self.assertEqual(d.device.names().count('open'),1)


class OriginalFreefallVoiceHostTest(host_fixture.VoiceHost):
    def setUp(self):
        real_socket=socket.socket;real_import=importlib.import_module;bind=CompanionHost.bind_ordinary_voice
        def with_original(host,*args,**kwargs):
            return bind(host,*args,**kwargs,original_freefall_asr=True)
        with patch.object(CompanionHost,'bind_ordinary_voice',with_original):
            host_fixture.VoiceHost.setUp(self)
        _own_unix_fixture(self,real_socket,real_import)
        self.assertTrue(self.c._original_freefall_asr)

class OriginalFreefallActiveVoiceStopTest(active_fixture.ActiveDshVoiceStop):
    setUp=OriginalFreefallVoiceHostTest.setUp
