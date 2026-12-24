"""Official address/authorization plan under explicitly substituted owned TLS.

The native confirmation and source proof are synthetic test witnesses, never
a real person, real microphone, provider, or credential. The sole official
HTTPSConnection symbol is replaced before any attempted connection and every
connection actually terminates at a separately owned 127 TLS receiver.
"""
from http.client import HTTPSConnection as OwnedHTTPSConnection
from http.server import BaseHTTPRequestHandler
import shutil
from threading import Thread
import time
import unittest
from unittest.mock import patch

from . import test_ordinary_asr_wire as local
from .ordinary_audio_consent import OrdinaryAudioApproval,_NATIVE_MINT,fixture_approval
from .ordinary_asr import FixtureRequest,_request
from .ordinary_asr_official import OfficialAsrAccess,OFFICIAL_HOST,OFFICIAL_PORT
from .test_ordinary_audio_consent import synthetic_source,fake_snapshot
from .test_ordinary_asr import audio,inspect,reply

# Deliberately synthetic, not an account/API credential.
SYNTHETIC="unit-test-official-placeholder-not-a-credential"


class OfficialReceiver(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(self,*_):pass
    def do_POST(self):
        self.server.calls+=1
        try:
            assert self.path=="/v1/tools/asr"
            assert self.headers["Authorization"]=="Bearer "+SYNTHETIC
            # Only the known synthetic auth header differs from canonical
            # fixture body/header; verify original multipart WAV bytes.
            headers=(("Authorization","Bearer offline-fixture-asr"),
                     ("Content-Type",self.headers["Content-Type"]),
                     ("Content-Length",self.headers["Content-Length"]))
            request=FixtureRequest("POST",self.path,headers,self.rfile.read(int(self.headers["Content-Length"])))
            pcm=inspect(request);self.server.received.append(pcm)
            self.server.respond(self,len(pcm)//960)
        except OSError:pass
        except Exception:
            self.server.rejected+=1
            try:self.send_error(409)
            except OSError:pass
        finally:self.close_connection=True


@unittest.skipUnless(shutil.which("openssl"),"owned TLS fixture requires openssl")
class OfficialSkeleton(unittest.TestCase):
    def prepare(self,*,preview=False,real=True,respond=None,profile="short"):
        self.owner=object()
        self.a=(OrdinaryAudioApproval(_NATIVE_MINT,self.owner,SYNTHETIC,prefix_allowed=preview,profile=profile)
                if real else fixture_approval(self.owner,prefix_allowed=preview,profile=profile))
        self.dsh=self.a.make_dsh_access(self.owner) if real else None
        if self.dsh is not None:self.addCleanup(self.dsh.retire_batch)
        self.source,self.proof,self.current_proof,self.current_snapshot=synthetic_source(self,self.a,self.owner)
        self.assertTrue(self.a.reserve_source(self.owner,self.source))
        self.grant=self.a.bind_capture(self.owner,self.proof);self.assertIsNotNone(self.grant)
        if respond is None:
            def respond(h,n):
                raw=reply("owned-"+str(h.server.calls),n,
                    "写一个" if preview and h.server.calls==1 else "写一个日落短剧").body
                local.response(h,n,body=raw)
        # Actual transport is *only* this privately created TLS receiver.
        with patch.object(local,"ASRReceiver",OfficialReceiver):
            local.LoopbackASRWire.server(self,respond)
        self.plans=[]
        def connect(host,port,*,timeout,context):
            self.assertEqual((host,port),(OFFICIAL_HOST,OFFICIAL_PORT))
            self.assertTrue(context.check_hostname)
            self.assertEqual(int(context.verify_mode),2)
            self.plans.append((host,port))
            return OwnedHTTPSConnection("127.0.0.1",self.srv.server_port,timeout=timeout,context=self.ctx)
        self.enterContext(patch("desktop.assistant.ordinary_asr_official.HTTPSConnection",side_effect=connect))

    def access(self):
        a=OfficialAsrAccess(self.a,self.owner,self.grant)
        self.addCleanup(a.revoke,self.owner)
        return a

    def test_fixture_and_unbound_or_wrong_owner_have_no_official_connection(self):
        self.prepare(real=False)
        with self.assertRaises(ValueError):self.access()
        self.assertEqual(self.plans,[]);self.assertEqual(self.srv.calls,0)
        self.prepare(real=True)
        with self.assertRaises(ValueError):OfficialAsrAccess(self.a,object(),self.grant)
        with self.assertRaises(ValueError):OfficialAsrAccess(self.a,self.owner,None)
        self.assertEqual(self.plans,[]);self.assertEqual(self.srv.calls,0)

    def test_unbound_or_retired_original_dsh_cap_refuses_real_asr(self):
        self.prepare(real=True)
        self.dsh.retire_batch()
        with self.assertRaises(ValueError):self.access()
        self.assertEqual(self.plans,[]);self.assertEqual(self.srv.calls,0)

    def test_fixed_official_plan_same_key_exact_snapshot_one_candidate(self):
        self.prepare(preview=True)
        a=self.access()
        self.assertEqual(self.plans,[])
        self.assertTrue(self.a.dsh_current(self.owner,self.dsh))
        self.assertIsNone(self.a.take_key(self.owner,"dsh"))
        self.assertIsNone(self.a.take_key(self.owner,"asr"))
        self.assertIsNone(a.post(object(),_request(audio(40)),before_send=lambda:True,
                                receipt_current=lambda:True,deadline=time.monotonic()+5))
        self.assertEqual(self.srv.calls,0)
        p=fake_snapshot(self.proof,34,complete=False);self.current_snapshot[0]=p
        interim=a.send_snapshot(self.owner,p)
        self.assertTrue(a.caption_current(self.owner,interim));self.assertIsNone(a.take_final(self.owner))
        f=fake_snapshot(self.proof,45);self.current_snapshot[0]=f
        self.assertFalse(a.caption_current(self.owner,interim))
        self.assertIsNone(a.send_snapshot(self.owner,f))
        final=a.take_final(self.owner);self.assertTrue(final.final)
        self.assertTrue(a.candidate_current(self.owner,final));self.assertIsNone(a.take_final(self.owner))
        self.assertEqual(self.plans,[(OFFICIAL_HOST,443)]*2)
        self.assertEqual(self.srv.received,[p.pcm,f.pcm]);self.assertEqual(self.srv.rejected,0)
        self.assertEqual((a.report()["attempts"],a.report()["validated"],a.report()["roundedUploadSeconds"]),(2,2,4))
        self.assertTrue(a.report()["drained"])
        self.assertNotIn(SYNTHETIC,repr(a.report()))

    def test_prefix_superseded_after_tls_before_post_keeps_exact_final_allowance(self):
        self.prepare(preview=True);a=self.access()
        prefix=fake_snapshot(self.proof,34,complete=False);final=fake_snapshot(self.proof,45)
        self.current_snapshot[0]=prefix
        original=OwnedHTTPSConnection.connect
        def after_tls(conn):
            original(conn);self.current_snapshot[0]=final
        with patch.object(OwnedHTTPSConnection,"connect",after_tls):
            self.assertIsNone(a.send_snapshot(self.owner,prefix))
        before=a.report()
        self.assertEqual((before["attempts"],before["postAttempts"],self.srv.calls),(1,0,0))
        self.assertFalse(before["retired"]);self.assertTrue(before["drained"])
        self.assertEqual(before["skippedPrefixBeforePost"],1)
        self.assertIsNone(a.send_snapshot(self.owner,final));candidate=a.take_final(self.owner)
        self.assertIsNotNone(candidate);self.assertTrue(candidate.final)
        self.assertEqual((a.report()["attempts"],a.report()["validated"],a.report()["postAttempts"]),(2,1,1))
        self.assertEqual(self.srv.received,[final.pcm])

    def test_prefix_actual_post_failure_cannot_be_disguised_as_local_supersession(self):
        final_box=[]
        def fail_after_post(h,n):
            self.current_snapshot[0]=final_box[0]
            local.response(h,n,status=503)
        self.prepare(preview=True,respond=fail_after_post);a=self.access()
        prefix=fake_snapshot(self.proof,34,complete=False)
        final=fake_snapshot(self.proof,45);final_box.append(final)
        self.current_snapshot[0]=prefix
        self.assertIsNone(a.send_snapshot(self.owner,prefix))
        self.assertTrue(a.report()["retired"])
        self.assertIsNone(a.send_snapshot(self.owner,final));self.assertIsNone(a.take_final(self.owner))
        self.assertEqual((a.report()["attempts"],a.report()["postAttempts"],self.srv.calls),(1,1,1))
        self.assertEqual((a.report()["lastHttpStatus"],a.report()["failureReason"]),(503,"provider_rejected"))

    def test_short_veto_then_full_revoke_retires_idle_credential(self):
        self.prepare();a=self.access()
        self.assertTrue(self.a.veto(self.owner))
        self.assertFalse(self.a.is_current(self.owner))
        self.assertIsNotNone(a._key) # local latch does not call transport under Host lock
        self.assertFalse(self.a.revoke(self.owner)) # already vetoed, cleanup still runs
        self.assertIsNone(a._key);self.assertTrue(a.report()["retired"])
        self.assertEqual(self.plans,[])

    def test_source_approval_revocation_clears_idle_transport_without_request(self):
        self.prepare();a=self.access()
        self.assertEqual(a._key,SYNTHETIC)
        self.assertTrue(self.a.revoke(self.owner))
        self.assertIsNone(a._key);self.assertTrue(a.report()["retired"])
        f=fake_snapshot(self.proof);self.current_snapshot[0]=f
        self.assertIsNone(a.send_snapshot(self.owner,f));self.assertEqual(self.plans,[])
        self.assertEqual(self.srv.calls,0)

    def test_actual_long_profile_wire_exact_666_final_and_34_prefix_cap(self):
        self.prepare(preview=True,profile="long");a=self.access()
        p=fake_snapshot(self.proof,34,complete=False);self.current_snapshot[0]=p
        c=a.send_snapshot(self.owner,p);self.assertTrue(a.caption_current(self.owner,c))
        f=fake_snapshot(self.proof,666);self.current_snapshot[0]=f
        self.assertIsNone(a.send_snapshot(self.owner,f));candidate=a.take_final(self.owner)
        self.assertTrue(candidate.final);self.assertTrue(a.candidate_current(self.owner,candidate))
        self.assertEqual(self.srv.received,[p.pcm,f.pcm])
        self.assertEqual((a.report()["attempts"],a.report()["validated"],a.report()["uploadFrames"],
                          a.report()["roundedUploadSeconds"],a.report()["postAttempts"]),(2,2,700,22,2))
        self.assertIsNone(a.take_final(self.owner));self.assertIsNone(a.send_snapshot(self.owner,f))

    def test_oversized_old_short_or_long_snapshot_never_connects(self):
        for profile,n in (("short",666),("long",667)):
            self.prepare(profile=profile);a=self.access()
            f=fake_snapshot(self.proof,n);self.current_snapshot[0]=f
            self.assertIsNone(a.send_snapshot(self.owner,f))
            self.assertEqual(self.plans,[]);self.assertEqual(self.srv.calls,0)

    def test_known_revocation_while_owned_response_held_no_candidate(self):
        self.prepare(respond=lambda h,n:local.response(h,n,partial=True));a=self.access()
        f=fake_snapshot(self.proof);self.current_snapshot[0]=f
        worker=Thread(target=lambda:a.send_snapshot(self.owner,f),daemon=True);worker.start()
        self.assertTrue(self.srv.held.wait(1));self.assertTrue(self.a.revoke(self.owner))
        worker.join(.8);self.assertFalse(worker.is_alive())
        self.srv.release.set()
        self.assertIsNone(a.take_final(self.owner))
        self.assertEqual((a.report()["attempts"],a.report()["validated"],self.srv.calls),(1,0,1))
        self.assertTrue(a.report()["retired"])

    def test_normalized_actual_key_echo_denied_in_mock_official_response(self):
        def respond(h,n):
            raw=reply("owned",n,text=SYNTHETIC).body.replace(SYNTHETIC.encode(),b"\\u0075"+SYNTHETIC.encode()[1:])
            self.assertNotIn(SYNTHETIC.encode(),raw)
            local.response(h,n,body=raw)
        self.prepare(respond=respond);a=self.access()
        f=fake_snapshot(self.proof);self.current_snapshot[0]=f
        self.assertIsNone(a.send_snapshot(self.owner,f));self.assertIsNone(a.take_final(self.owner))
        self.assertEqual((a.report()["attempts"],a.report()["validated"],self.srv.calls),(1,0,1))
        self.assertTrue(a.report()["retired"]);self.assertIsNone(a._key)
