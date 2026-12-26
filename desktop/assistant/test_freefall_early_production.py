"""Original Freefall VAD/early on actual native fixture PCM and signed peer.

All waveforms, transcripts, grants and peers are fictional. No real device
or outside provider. The original upstream multipart path really runs.
"""
import hashlib,importlib,json,socket,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from importlib.util import find_spec
if find_spec('freefall') is None:raise unittest.SkipTest('original runtime not installed')
from . import test_official_ordinary_voice as original
from .test_freefall_signed_voice import _own_unix_fixture
from .official_ordinary_voice import OrdinaryVoiceController
from .official_desktop_link import _mac,_json
from desktop.voice.test_continuous import wait

class EarlyPeer(original.Peer):
    def __init__(self,link,case,hold,stem):
        self.g=json.loads((link.root/(stem+'-grant.json')).read_bytes())
        self.link,self.case,self.hold=link,case,hold;self.closed=False
        g=self.g
        self.reply=_json(dict(kind='speech-ready',nonce=g['nonce'],requestId=g['requestId'],protocol='kouwen-speech-v1',
            proof=_mac(link.secret,['kouwen-speech-ready-v1',g['nonce'],g['requestId'],g['epoch'],g['ordinal'],g['audioHash']])))+b'\n'
        self.stem=stem
    def sendall(self,wav):
        self.case.stems.append(self.stem)
        super().sendall(wav)
        if self.case.bad:self.reply=b'{}\n'

class EarlyListener(original.Listener):
    def bind(self,path):
        self.stem=Path(path).stem
        super().bind(path)
    def accept(self):return EarlyPeer(self.link,self.case,self.case.hold,self.stem),None

class ProductionEarly(unittest.TestCase):
    open=original.OrdinaryVoiceTest.open
    say=original.OrdinaryVoiceTest.say
    def setUp(self):
        real_socket=socket.socket;real_import=importlib.import_module
        self.stems=[];self.bad=False
        with patch.object(original,'Listener',EarlyListener),patch.object(original,'OrdinaryVoiceController',
              side_effect=lambda *a,**kw:OrdinaryVoiceController(*a,**kw,
                  original_freefall_asr=True,original_freefall_early='on',**getattr(self,'intent_callbacks',{}))):
            self.c,self.d=original.OrdinaryVoiceTest.make(self)
        # The synthetic socket factory looks up the fixture module's
        # Listener at call time; keep only this exact replacement active.
        self.enterContext(patch.object(original,'Listener',EarlyListener))
        _own_unix_fixture(self,real_socket,real_import)
        self.enterContext(patch.object(self.link,'_same_peer',lambda p:type(p) is EarlyPeer))
        p=self.link.root/'speech-preview-status.json'
        p.write_bytes(_json(dict(kind='speech-preview-status',ready=True,
            proof=_mac(self.link.secret,['kouwen-speech-preview-status-v1',True]))));p.chmod(0o600)
        self.open(self.c,self.d)
    def frames(self,n,value):
        for _ in range(n):self.d.push(self.d.frame(value))
    def first_pause(self):
        self.frames(10,3500);self.frames(9,0)
        self.assertTrue(wait(lambda:len(self.uploads)==1))
        self.assertEqual(self.stems,['speech-preview'])
        self.assertEqual(self.accepted,[])
        self.assertFalse((self.link.root/'speech-preview-seal.json').exists())
    def complete(self):
        self.frames(16,0)
        self.assertTrue(wait(lambda:len(self.accepted)==1))
        p=self.link.root/'speech-preview-seal.json';r=json.loads(p.read_bytes())
        mac=r.pop('mac')
        self.assertEqual(mac,_mac(self.link.secret,['kouwen-speech-preview-seal-v2',*r.values()]))
        self.assertEqual(r['kind'],'speech-preview-seal-v2')
        self.assertEqual(r['audioHash'],self.uploads[-1]['audioHash'])
        self.assertEqual(r['frames'],self.uploads[-1]['frames'])
        self.assertGreater(r['finalFrames'],r['frames'])
        self.assertNotEqual(r['audioHash'],r['finalAudioHash'])
        self.assertEqual(self.accepted[0].reference['requestId'],self.uploads[-1]['requestId'])
        self.assertEqual(self.d.device.names().count('open'),1)
    def test_original_pause_preview_before_seal_once(self):
        self.first_pause();self.complete();self.assertEqual(len(self.uploads),1)
    def test_original_continued_speech_new_wave_same_ordinal(self):
        self.first_pause()
        self.frames(10,1800);self.frames(9,0)
        self.assertTrue(wait(lambda:len(self.uploads)==2))
        self.assertEqual(self.accepted,[])
        self.assertEqual(self.stems,['speech-preview','speech-preview'])
        a,b=self.uploads
        self.assertEqual((a['epoch'],a['ordinal']),(b['epoch'],b['ordinal']))
        self.assertGreater(b['frames'],a['frames']);self.assertNotEqual(a['audioHash'],b['audioHash'])
        self.complete();self.assertEqual(len(self.uploads),2)
    def test_unknown_early_result_not_billed_again_at_quiet_seal(self):
        self.bad=True;self.first_pause();self.frames(20,0)
        self.assertTrue(wait(lambda:self.c.capture_view()['ordinaryStage']=='asr_unconfirmed'))
        self.assertEqual(len(self.uploads),1);self.assertEqual(self.accepted,[])
        self.assertFalse((self.link.root/'speech-preview-seal.json').exists())
    def test_mute_retires_held_early_and_no_final_promotion(self):
        self.hold=threading.Event();self.first_pause()
        self.assertTrue(self.c.request_capture(False,self.c.capture_view()['captureRevision']))
        self.hold.set()
        self.assertTrue(self.c.join(2));self.assertTrue(self.c._source.release_known)
        self.assertEqual(len(self.uploads),1);self.assertEqual(self.accepted,[])
        self.assertFalse((self.link.root/'speech-preview-seal.json').exists())

class OriginalVADLimits(unittest.TestCase):
    def test_actual_original_120_second_cap_rejects_truncated_suffix(self):
        from types import SimpleNamespace
        from desktop.voice.freefall_ordinary_segment import OriginalOrdinarySegment
        from desktop.voice.ordinary_live import ORDINARY_CLOUD_MAX_FRAMES
        import struct
        segment=OriginalOrdinarySegment()
        voice=SimpleNamespace(pcm=struct.pack('<h',3000)*480)
        quiet=SimpleNamespace(pcm=bytes(960))
        result=None
        for _ in range(ORDINARY_CLOUD_MAX_FRAMES):
            result=segment.feed(voice,segment.level(voice))
        self.assertEqual(result,('too_long',None));self.assertTrue(segment.discard)
        segment.finish()
        for _ in range(20):
            self.assertIsNone(segment.feed(voice,segment.level(voice)))
            self.assertFalse(segment.started)
        for _ in range(17):self.assertIsNone(segment.feed(quiet,segment.level(quiet)))
        self.assertFalse(segment.discard)
        for _ in range(3):self.assertIsNone(segment.feed(voice,segment.level(voice)))
        self.assertTrue(segment.started)
