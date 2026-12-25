"""Paired provider readiness is a fixed local observation, not consent."""
import os,json,shutil,subprocess,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac

class OfficialVoiceProviderReady(unittest.TestCase):
    def test_exact_ready_or_denied_never_creates_task(self):
        for ready in (True,False):
            with self.subTest(ready=ready),TemporaryDirectory() as d:
                root=Path(d);secret='a'*64
                link=OfficialDesktopLink(root,secret,SimpleNamespace(pid=-1),fixture=True,voice_preview=True)
                data={'kind':'speech-provider-status','ready':ready,
                      'proof':_mac(secret,['kouwen-speech-provider-status-v1',ready])}
                marker=root/'speech-provider-status.json';marker.write_text(json.dumps(data));marker.chmod(0o600)
                self.assertIs(link.wait_voice_provider(.2),ready)
                self.assertFalse(link.used);self.assertFalse(link._speech_used)
                self.assertIsNone(link._voice_approval);self.assertIsNone(link._voice_task_ticket)
                link.reset();self.assertIsNone(link.wait_voice_provider(.2))

    def test_missing_modified_or_wrong_mode_unknown(self):
        with TemporaryDirectory() as d:
            root=Path(d);link=OfficialDesktopLink(root,'a'*64,SimpleNamespace(pid=-1),fixture=True,voice_preview=True)
            self.assertIsNone(link.wait_voice_provider(.01))
            p=root/'speech-provider-status.json'
            data={'kind':'speech-provider-status','ready':True,'proof':'b'*64}
            p.write_text(json.dumps(data));p.chmod(0o600)
            self.assertIsNone(link.wait_voice_provider(.1))
            data['proof']=_mac('a'*64,['kouwen-speech-provider-status-v1',True])
            p.write_text(json.dumps(data));p.chmod(0o644)
            self.assertIsNone(link.wait_voice_provider(.1))

    @unittest.skipUnless(shutil.which('node'),'public Node runtime required')
    def test_actual_js_atomic_ready_matches_original_python_pair(self):
        with TemporaryDirectory() as d:
            root=Path(d);secret='c'*64
            link=OfficialDesktopLink(root,secret,SimpleNamespace(pid=-1),fixture=True,voice_preview=True)
            module=Path(__file__).resolve().parents[2]/'packages/dsh-companion-bridge/speech-contract.mjs'
            code='import {publishSpeechProviderStatus} from '+json.dumps(module.as_uri())+'; publishSpeechProviderStatus(process.argv[1],process.argv[2],true)'
            subprocess.run([shutil.which('node'),'--input-type=module','-e',code,str(root),secret],
                env={'PATH':os.environ['PATH']},stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=4)
            self.assertIs(link.wait_voice_provider(.2),True)
            self.assertFalse((root/'speech-provider-status.tmp').exists())
            self.assertFalse(link.used);self.assertFalse(link._speech_used)
            self.assertIsNone(link._voice_approval)
