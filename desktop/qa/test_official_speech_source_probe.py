"""Owned actual-source to official SpeechToText contract, never a live launcher.

Uses the existing fake-only approval, original PCM reader and automatic hard
endpoint. It creates a canonical WAV in private memory for the separately
hash-verified official ASR modules. No real microphone, Key, account, task
or official model request. The original Host/official session bridge remains
a separate, intentionally unconnected acceptance boundary.
"""
from dataclasses import replace
from io import BytesIO
from pathlib import Path
import json,os,shutil,subprocess,time,unittest,wave,secrets
from tempfile import TemporaryDirectory

from desktop.assistant.ordinary_audio_consent import (
    OrdinaryAudioApproval,OrdinaryCaptureGrant,DirectAudioSnapshot,desktop_fixture_approval)
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.voice.continuous import ContinuousSpeechSource
from desktop.voice.test_continuous import Driver,wait

_NODE_PROBE=Path(__file__).with_name("official_speech_provider_probe.mjs")
_FIXTURE_TEXT="请用一句话形容水面上的月光。"

def fixture_wave(approval,owner,grant,snapshot):
    """Fixture-only exact sealed source receipt, not arbitrary raw bytes.

    The future actual canonical WAV encoder can use this exact format; a
    real keyless voice grant and its official recipient are separately needed.
    """
    if (type(approval) is not OrdinaryAudioApproval or approval.real is not False
            or approval.official_desktop is not True or approval._key is not None
            or not approval.desktop_current(owner,approval._desktop_link)
            or type(grant) is not OrdinaryCaptureGrant or type(snapshot) is not DirectAudioSnapshot
            or snapshot.complete is not True or not approval.snapshot_current(owner,grant,snapshot)):
        return None
    pcm=snapshot.pcm;frames=snapshot.last_sequence-snapshot.first_sequence+1
    if (type(pcm) is not bytes or type(frames) is not int or not 0<frames<=approval.max_segment_frames
            or len(pcm)!=frames*960):return None
    with BytesIO() as buffer:
        with wave.open(buffer,"wb") as writer:
            writer.setnchannels(1);writer.setsampwidth(2);writer.setframerate(16000)
            writer.writeframes(pcm)
        wav=buffer.getvalue()
    if len(wav)!=44+len(pcm) or wav[44:]!=pcm or not approval.snapshot_current(owner,grant,snapshot):
        return None
    return wav


class OfficialSpeechFixture(unittest.TestCase):
    def capture(self):
        # Explicit fake PortAudio. No actual microphone or decoder can start.
        driver=Driver(self,rate=44100,ordered=True);driver.device.time=0.
        owner=object();root=Path(self.enterContext(TemporaryDirectory()))
        link=OfficialDesktopLink(root,secrets.token_hex(32),object(),fixture=True,voice_preview=True)
        approval=desktop_fixture_approval(owner,link)
        self.assertTrue(approval.official_desktop);self.assertFalse(approval.real)
        self.assertIsNone(approval.take_key(owner,"asr"));self.assertIsNone(approval.take_key(owner,"dsh"))
        self.assertTrue(approval.desktop_current(owner,link));self.assertFalse(approval.native_current(owner))
        self.assertFalse(link.can_accept());self.assertFalse(link.reserve())
        with self.assertRaises(ValueError):desktop_fixture_approval(object(),link)
        events=[]
        def mark(kind):
            return lambda *args: events.append(kind) or True
        def opened(token,deadline):
            events.append("open")
            return source.attend(token)
        source=ContinuousSpeechSource(decode=None,read_mode="ordered_pcm",chat_only=True,
            diagnostics=True,ordinary_audio=(approval,owner,link),
            on_open=opened,on_onset=mark("onset"),on_final=mark("unexpected-local-final"),
            on_incomplete=mark("incomplete"),on_retire=mark("retire"))
        self.addCleanup(lambda:(source.stop(),source.join(3),approval.revoke(owner)))
        self.assertIsNone(source.start(authorized=False,seconds=60))
        self.assertEqual(driver.device.names(),[])
        self.assertIsNone(source.take_ordinary_audio_proof(owner))
        token=source.start(authorized=True,seconds=60,deadline=approval.deadline)
        self.assertIsNotNone(token);self.assertTrue(wait(lambda:"open" in events))
        self.assertEqual(source.diagnostic_view()["onsets"],0)
        def frames(values):
            for v in values:driver.push(driver.frame(v),missing=True)
        # Loud audio before the real initial quiet gate never forms a segment.
        frames([3400]*10);self.assertTrue(wait(lambda:driver.index==driver.scheduled))
        self.assertIsNone(source.take_ordinary_audio_proof(owner))
        self.assertEqual(source.diagnostic_view()["onsets"],0)
        frames([0]*34)
        proof=[]
        def prove():
            item=source.take_ordinary_audio_proof(owner)
            if item is not None:proof.append(item)
            return bool(proof)
        self.assertTrue(wait(prove));self.assertEqual(len(proof),1)
        grant=approval.bind_capture(owner,proof[0]);self.assertIsNotNone(grant)
        self.assertIsNone(source.take_ordinary_audio_snapshot(owner,proof[0]))
        # A natural pause longer than the old 0.9s, but below 1.5s,
        # stays within the very same utterance and produces no interim upload.
        frames([3100]*87+[0]*34);self.assertTrue(wait(lambda:driver.index==driver.scheduled))
        self.assertEqual(source.diagnostic_view()["segments"],0)
        self.assertIsNone(source.take_ordinary_audio_snapshot(owner,proof[0]))
        frames([3300]*84)
        self.assertTrue(wait(lambda:driver.index==driver.scheduled))
        for _ in range(53):
            if source.diagnostic_view()["consecutiveQuiet"]>=49:break
            before=source.diagnostic_view()["validFrames"]
            frames([0]);self.assertTrue(wait(lambda:source.diagnostic_view()["validFrames"]>before))
        self.assertEqual(source.diagnostic_view()["consecutiveQuiet"],49)
        self.assertFalse(source.diagnostic_view()["directFinalPublished"])
        frames([0])
        captured=[]
        def take():
            item=source.take_ordinary_audio_snapshot(owner,proof[0])
            if item is not None:captured.append(item)
            return bool(captured)
        self.assertTrue(wait(take));snapshot=captured[0]
        d=source.diagnostic_view()
        self.assertEqual((d["onsets"],d["segments"],d["hardFinalQuietFrames"],d["readerStage"]),(1,1,50,"direct_sealed"))
        self.assertTrue(snapshot.complete);self.assertEqual(source._decoder,None)
        self.assertNotIn("unexpected-local-final",events)
        self.assertIsNone(fixture_wave(approval,owner,grant,replace(snapshot)))
        data=fixture_wave(approval,owner,grant,snapshot)
        self.assertIsNotNone(data)
        with wave.open(BytesIO(data),"rb") as reader:
            self.assertEqual((reader.getnchannels(),reader.getsampwidth(),reader.getframerate()),(1,2,16000))
            self.assertEqual(reader.readframes(reader.getnframes()),snapshot.pcm)
        return approval,owner,grant,snapshot,source,data

    def test_original_auto_seal_canonical_wav_revocation_refuses_old_receipt(self):
        a,o,g,s,source,data=self.capture()
        self.assertGreater(len(data),44+960)
        source.stop();self.assertTrue(source.join(3));self.assertIs(source.release_known,True)
        self.assertIsNone(fixture_wave(a,o,g,s))

    def actual_official_round(self,mode):
        a,o,g,s,source,data=self.capture()
        modules=Path(os.environ["XK_VERIFIED_OFFICIAL_SPEECH_MODULES"])
        self.assertTrue(modules.is_absolute() and modules.resolve()==modules and modules.is_dir())
        node=shutil.which("node");self.assertIsNotNone(node)
        # One exact complete speech receipt per fresh source only. No
        # credential/profile/media/display environment or named audio file.
        self.assertTrue(a.snapshot_current(o,g,s))
        child=subprocess.run([node,str(_NODE_PROBE),str(modules),mode],input=data,
            env={"PATH":os.path.dirname(node)+os.pathsep+os.defpath},
            capture_output=True,timeout=15)
        self.assertEqual(child.returncode,0,child.stdout.decode("utf8",errors="replace"))
        result=json.loads(child.stdout)
        self.assertIs(result["actualOfficialService"],True)
        self.assertIs(result["actualOfficialProvider"],True)
        self.assertIs(result["actualArtifactCodeMatches"],True)
        denied=mode=="scoped_denied";complete=mode.endswith("complete")
        self.assertEqual((result["ownedConnections"],result["ownedPosts"],result["validated"],result["blocked"]),
                         (0,0,0,0) if denied else (1,1,1,0))
        self.assertEqual(result["frames"],len(s.pcm)//960)
        self.assertEqual((result["officialTaskSubmitted"],result["realProvider"],result["device"]),(0,0,0))
        self.assertEqual(result["scopedProvider"],mode.startswith("scoped_"))
        self.assertEqual(result["wrongRouteDenied"],denied)
        self.assertEqual(result["returned"],complete)
        self.assertEqual(result["transcript"],_FIXTURE_TEXT if complete else None)
        self.assertTrue(a.snapshot_current(o,g,s))
        source.stop();self.assertTrue(source.join(3));self.assertIs(source.release_known,True)
        self.assertIsNone(fixture_wave(a,o,g,s))

    @unittest.skipUnless(os.environ.get("XK_VERIFIED_OFFICIAL_SPEECH_MODULES"),"verified official module directory required")
    def test_actual_official_speech_service_owned_fixture_from_real_source_receipt(self):
        self.actual_official_round("complete")

    @unittest.skipUnless(os.environ.get("XK_VERIFIED_OFFICIAL_SPEECH_MODULES"),"verified official module directory required")
    def test_actual_official_speech_abort_discards_late_result_no_retry(self):
        self.actual_official_round("withdraw")

    @unittest.skipUnless(os.environ.get("XK_VERIFIED_OFFICIAL_SPEECH_MODULES"),"verified official module directory required")
    def test_scoped_original_provider_uses_fixed_api_key_route_and_leaves_normal_provider(self):
        self.actual_official_round("scoped_complete")

    @unittest.skipUnless(os.environ.get("XK_VERIFIED_OFFICIAL_SPEECH_MODULES"),"verified official module directory required")
    def test_scoped_original_provider_abort_retires_only_this_lease(self):
        self.actual_official_round("scoped_withdraw")

    @unittest.skipUnless(os.environ.get("XK_VERIFIED_OFFICIAL_SPEECH_MODULES"),"verified official module directory required")
    def test_scoped_original_provider_denies_changed_resolved_recipient_no_post(self):
        self.actual_official_round("scoped_denied")

if __name__=="__main__":unittest.main()
