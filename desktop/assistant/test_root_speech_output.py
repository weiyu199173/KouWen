"""Original Root private pairing, synthetic settings and no playback/ASR."""
import json,os,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from .official_desktop_link import _mac
from .official_ordinary_link import OfficialOrdinaryLink
from .official_root_model import OfficialRootModelLink
from .root_speech_output import RootSpeechOutputLink

class FakeOutput:
    def __init__(self,*args):self.calls=[];self.last_pcm_metrics=None;self.succeeds=True;self.during=None
    def available(self):return self.succeeds
    def close(self):pass
    def run(self,r,t,current,stop,guard,**kw):
        assert current()
        self.calls.append((r,t))
        if self.during:self.during()
        return {'kind':'clarification-tts','status':'stream_ended' if current() and self.succeeds else 'withdrawn'}

class RootSpeechOutputTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();self.root.chmod(0o700)
        self.secret='a'*64
        self.model=OfficialRootModelLink(OfficialOrdinaryLink(self.root,self.secret,object(),fixture=True))
        p=patch.object(self.model,'available',return_value=True);p.start();self.addCleanup(p.stop)
        self.link=RootSpeechOutputLink(self.model,system_factory=FakeOutput,cloud_factory=FakeOutput)
        self.addCleanup(self.link.close)
    def prefs(self,mode='system',revision=1,age=0,bad=False):
        row=dict(kind='root-speech-preferences',revision=revision,mode=mode,voice='tide',systemVoice='default',rate=0,issuedMs=int(time.time()*1000)-age)
        row['proof']='b'*64 if bad else _mac(self.secret,['kouwen-root-speech-preferences-v1',self.root.name,revision,mode,'tide','default',0,row['issuedMs']])
        p=self.root/'root-speech-preferences.json';p.write_text(json.dumps(row));p.chmod(0o600)
    def invoke(self,r='1'*24):
        return self.link.run(r,'虚构确认',lambda:True,threading.Event(),object())['status']
    def test_system_default_and_explicit_cloud_only(self):
        self.assertFalse(self.link.available())
        self.prefs();self.assertTrue(self.link.available());self.assertEqual(self.invoke(),'stream_ended')
        self.assertEqual(len(self.link._system.calls),1);self.assertFalse(self.link._cloud.calls)
        self.prefs('cloud',2);self.assertEqual(self.invoke('2'*24),'stream_ended');self.assertEqual(len(self.link._cloud.calls),1)
        self.prefs('off',3);self.assertFalse(self.link.available());self.assertEqual(self.invoke('3'*24),'not_admitted')
        self.assertEqual(self.link._system.calls,[('1'*24,'虚构确认')])
    def test_invalid_or_stale_preference_and_system_failure_never_cloud(self):
        for args in ({'age':6000},{'bad':True}):
            self.prefs(**args);self.assertFalse(self.link.available());self.assertEqual(self.invoke(),'not_admitted')
        self.prefs();self.link._system.succeeds=False
        self.assertEqual(self.invoke(),'not_admitted');self.assertFalse(self.link._cloud.calls)
    def test_preference_change_aborts_exact_active_and_replay_denied(self):
        self.prefs();self.link._system.during=lambda:self.prefs('off',2)
        self.assertEqual(self.invoke(),'withdrawn')
        self.prefs('cloud',3)
        self.assertEqual(self.invoke(),'not_admitted');self.assertFalse(self.link._cloud.calls)
