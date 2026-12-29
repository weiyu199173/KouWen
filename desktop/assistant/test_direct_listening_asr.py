"""Real direct ASR transport and sealed source lifecycle, on owned TLS only.

No real media, external API, DSH, account state or user's credentials.
The installed RC.1 provider accepts {text, duration_ms?}; fixtures assert
actual official multipart schema and original ordered final PCM.
"""
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch
import wave

from . import Assistant
from . import direct_listening_asr as direct
from .ordinary_audio_consent import activated_listening_direct, fixture_listening_approval
from .persistent_interaction_consent import NativeInteractionConsent
from desktop.qa.test_persistent_interaction_consent import scope_for
from desktop.voice.continuous import ContinuousSpeechSource
from desktop.voice.test_continuous import Driver, wait


KEY = "synthetic-only-not-an-api-key"


class Receiver(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        srv = self.server
        try:
            assert self.path == direct.PATH
            assert self.headers["Authorization"] == "Bearer " + KEY
            assert self.headers["Host"] == direct.HOST
            kind, boundary = self.headers["Content-Type"].split("; boundary=")
            assert kind == "multipart/form-data"
            assert boundary.startswith("kouwen-speech-")
            length = int(self.headers["Content-Length"])
            assert 44 < length <= direct.MAX_PCM + 1024
            body = self.rfile.read(length)
            begin = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="recording.wav"\r\n'
                     'Content-Type: audio/wav\r\n\r\n').encode("ascii")
            end = f"\r\n--{boundary}--\r\n".encode("ascii")
            assert body.startswith(begin) and body.endswith(end)
            wav = body[len(begin):-len(end)]
            with wave.open(BytesIO(wav), "rb") as stream:
                assert (stream.getframerate(), stream.getnchannels(), stream.getsampwidth()) == (16000, 1, 2)
                pcm = stream.readframes(stream.getnframes())
                assert len(pcm) == len(wav) - 44 and len(pcm) % 960 == 0
            srv.posts.append(pcm)
            code, response, held, headers = srv.respond(len(srv.posts), len(pcm) // 960)
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.send_header("Connection", "close")
            for name, value in headers:
                self.send_header(name, value)
            self.end_headers()
            if held:
                self.wfile.write(response[:1]);self.wfile.flush()
                srv.reading.set()
                srv.release.wait(5)
            else:
                self.wfile.write(response)
        except OSError:
            pass
        except Exception:
            srv.invalid += 1
        finally:
            self.close_connection = True


class Schema(unittest.TestCase):
    def test_rc1_recognized_schema_and_literal_text(self):
        for obj in ({"text": "你好"}, {"text": "你好", "duration_ms": 990},
                    {"text": "你好", "duration_ms": 93.5, "request_id": "metadata"}):
            self.assertEqual(direct._parse(json.dumps(obj).encode(), KEY), "你好")
        # Optional duration is not the old fixture's required billing receipt.
        for obj in ({"text": " "}, {"text": ""}, {"text": "bad\ntext"}, {"text": KEY},
                    {"text": "x"*2001}, {"text": "好", "duration_ms": True},
                    {"text": "好", "duration_ms": -1}, {"text": "好", "duration_ms": None},
                    {"text": "好", "duration_ms": "90"}, {"text": "好", "error": {}}, {"content": "好"}):
            self.assertIsNone(direct._parse(json.dumps(obj).encode(), KEY))
        for body in (b'{"text":"one","text":"two"}', b'{"text":"ok","duration_ms":NaN}',
                     b'{}', b'\xff', b'x'*(direct.MAX_RESPONSE+1)):
            self.assertIsNone(direct._parse(body, KEY))

    def test_fixed_nonsecret_recipient_and_unapproved_fixture(self):
        r = direct.direct_recipient()
        self.assertEqual((r.provider, r.endpoint), ("deepseek-direct-asr", "https://api.deepseek.com/v1/tools/asr"))
        self.assertEqual(r, direct.direct_recipient())
        owner = object()
        with self.assertRaises(ValueError):
            direct.DirectListeningAsrAccess(fixture_listening_approval(owner), owner, KEY)


@unittest.skipUnless(shutil.which("openssl"), "owned TLS fixture requires openssl")
class ActualDirectListening(unittest.TestCase):
    c_trial=None

    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        cert, key = root / "cert", root / "tls-key"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=api.deepseek.com", "-addext", "subjectAltName=DNS:api.deepseek.com",
                        "-keyout", str(key), "-out", str(cert)], capture_output=True, check=True, timeout=10)
        self.server = srv = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), Receiver))
        cert_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        cert_context.load_cert_chain(cert, key)
        srv.socket = cert_context.wrap_socket(srv.socket, server_side=True)
        srv.posts, srv.invalid = [], 0
        srv.reading, srv.release = Event(), Event()
        srv.respond = lambda n, frames: (200, json.dumps(
            {"text": "你好" if n == 1 else "第二句",
             **({"duration_ms": frames*30} if n != 1 else {})}).encode(), False, [])
        thread = Thread(target=srv.serve_forever, args=(.03,), daemon=True)
        thread.start()
        self.addCleanup(lambda:(srv.release.set(), srv.shutdown(), thread.join(2)))
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cafile=str(cert))
        self.enterContext(patch.object(direct, "_tls_context", return_value=context))
        self.resolves = []
        def resolve(host, port, *, type):
            self.resolves.append((host, port, type))
            assert (host, port, type) == (direct.HOST, direct.PORT, socket.SOCK_STREAM)
            # An owned certificate and address, never the public network.
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", srv.server_port))]
        self.resolver = resolve
        self.enterContext(patch.object(direct.socket, "getaddrinfo", side_effect=resolve))
        self.enterContext(patch.dict(os.environ, {"HTTPS_PROXY": "http://127.0.0.1:1", "ALL_PROXY": "http://127.0.0.1:1"}))
        self.owner = object()
        if self.c_trial is None:
            self.scope = replace(scope_for(), audio_receiver=direct.direct_recipient())
        else:
            # Actual desktop guide/launcher direct receiver construction
            # and exact C1 schema5; only the local OS/Gate is a fixture.
            from .direct_native_launcher import direct_voice_scope
            self.scope = direct_voice_scope("selected-display","c"*64,"Synthetic selected display",c_trial=self.c_trial)
        app = Assistant(root / "profile.sqlite3")
        activated = []
        def retire(a):
            self.released = a
            if hasattr(self, "source"):
                self.source.stop();self.asr.retire()
            return True
        self.released = None
        self.c = NativeInteractionConsent(app, self.owner, selected=lambda:self.scope,ready=lambda _:True,
            os_permission=lambda _:True,start=lambda a:activated.append(a) or True,
            retire=retire,released=lambda a:self.released is a)
        self.addCleanup(self.c.shutdown)
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope", return_value=True))
        self.assertTrue(self.c.enable(self.owner))
        self.activation = activated[-1]
        self.approval = activated_listening_direct(self.owner, self.activation,c_trial=self.c_trial)
        if self.c_trial is not None:
            self.assertEqual(self.scope.c_trial,self.c_trial)
            self.assertEqual(self.scope.input,"selected-display")
            self.assertEqual(json.loads(self.scope.canonical())["schema"],5)
            self.assertTrue(self.c.store.matches(self.c.store.observe(),self.scope))
            self.assertTrue(self.activation.authority_current())
            with self.assertRaises(ValueError):activated_listening_direct(self.owner,self.activation)
        self.asr = direct.DirectListeningAsrAccess(self.approval, self.owner, KEY)
        self.assertTrue(self.asr.provider_ready())
        self.addCleanup(self.asr.retire)
        self.segments, self.replays, self.finals = [], [], []
        actual = direct.DirectListeningAsrAccess.__call__
        def track(asr, segment, current):
            self.segments.append(segment)
            false_segment = replace(segment)
            self.assertIsNone(actual(asr, false_segment, current)) # no actual sealed identity
            # Even a second valid-looking adapter bound to the same
            # approved scope may not spend this source's sealed segment.
            if asr.provider_ready():
                other = direct.DirectListeningAsrAccess(self.approval, self.owner, KEY)
                self.assertIsNone(actual(other, segment, current));other.retire()
            result = actual(asr, segment, current)
            self.replays.append(actual(asr, segment, current))
            return result
        self.enterContext(patch.object(direct.DirectListeningAsrAccess, "__call__", track))
        lease = self.approval.next_source(self.owner)
        self.driver = Driver(self, ordered=True)
        self.source = ContinuousSpeechSource(decode=None, read_mode="ordered_pcm", chat_only=True, diagnostics=True,
            listening_fixture=(lease, self.owner, self.asr), on_open=lambda token,_deadline:self.source.attend(token), on_onset=lambda *_:True,
            on_retire=lambda *_:True, on_final=self._final)
        self.addCleanup(lambda:(self.source.stop(),self.source.join(3)))

    def _final(self, r):
        if not r.claim(self.owner):
            return False
        self.finals.append(r)
        self.assertFalse(r.claim(self.owner))
        return True

    def open(self):
        self.assertIsNotNone(self.source.start(authorized=True, seconds=None))
        self.assertTrue(wait(lambda:self.source._scope is not None), self.source.reason)
        for _ in range(34):
            self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:self.source.diagnostic_view()["quietGatePasses"] == 1))

    def say(self, value=3500):
        self.driver.utterance(value, voiced=10, quiet=33)

    def test_two_complete_segments_literal_text_single_upload_and_silence(self):
        self.assertRaises(ValueError, direct.DirectListeningAsrAccess, self.approval, object(), KEY)
        self.assertRaises(ValueError, direct.DirectListeningAsrAccess, self.approval, self.owner, "")
        self.assertEqual(self.server.posts, [])
        self.open()
        self.assertEqual(self.server.posts, [])
        self.say()
        self.assertTrue(wait(lambda:len(self.finals)==1, 3))
        self.say(5100)
        self.assertTrue(wait(lambda:len(self.finals)==2, 3))
        self.assertEqual([r.text for r in self.finals], ["你好", "第二句"])
        self.assertEqual(self.server.posts, [s.pcm for s in self.segments])
        self.assertEqual(self.replays, [None, None])
        self.assertEqual(self.server.invalid, 0)
        self.assertEqual(len(self.resolves), 2)
        self.assertEqual([r.ordinal for r in self.finals], [s.ordinal for s in self.segments])
        self.assertTrue(all(r.source is self.source and r.generation==self.activation.generation for r in self.finals))
        self.assertIsNone(self.source._listening._transport)
        counts=self.asr.diagnostic_snapshot()
        self.assertEqual((counts["postAttempt"],counts["postWritten"],counts["http200"],counts["responseAccepted"]),(2,2,2,2))

    def test_safe_http_failure_categories_and_recovery_without_retries(self):
        from .continuous_listening import _activation_observation
        # Response bodies deliberately contain fake private content. Failure
        # info must never carry it into the source, screen or diagnostic.
        statuses=(401,402,403,429,503,500,200)
        self.server.respond=lambda n,_:(statuses[n-1],
            b'{"text":"valid final"}' if statuses[n-1]==200 else b'{"error":"PRIVATE ERROR TEXT"}',False,[])
        self.open()
        for index,status in enumerate(statuses,1):
            self.say(3500+index*90)
            self.assertTrue(wait(lambda:len(self.replays)==index,3))
            expected="asr_http5xx" if status==500 else "asr_http"+str(status)
            if status!=200:
                self.assertTrue(wait(lambda:self.source._stream_issue==expected,3))
                self.assertEqual(self.finals,[])
                self.assertIsNone(self.asr.failure_issue(replace(self.segments[-1])))
            else:
                self.assertTrue(wait(lambda:len(self.finals)==1,3))
                self.assertIsNone(self.source._stream_issue)
            self.assertEqual(len(self.server.posts),index)  # never automatic retry
            self.assertTrue(self.source.current(self.source._token))
        row=_activation_observation(self.source)
        counts=row["directAsr"]
        for k in ("dnsResolved","tcpConnected","tlsConnected","postAttempt","postWritten","responseHeaders"):
            self.assertEqual(counts[k],len(statuses),k)
        for k in ("http401","http402","http403","http429","http503","httpOther5xx","http200","responseAccepted"):
            self.assertEqual(counts[k],1,k)
        self.assertEqual(row["accepted"],1)
        self.assertEqual(row["lastIssue"],{})
        self.assertNotIn("PRIVATE",json.dumps(row))
        self.assertNotIn(KEY,json.dumps(row))
        self.assertEqual(self.server.invalid,0)

    def test_no_follow_redirect_or_retry_or_malformed_as_transcript(self):
        replies = [(302,b'{}',False,[("Location","https://example.invalid/asr")]),
                   (503,b'{"text":"untrusted"}',False,[]),
                   (200,b'{"text":"ok","duration_ms":"bad"}',False,[]),
                   (200,b'x'*(direct.MAX_RESPONSE+1),False,[]),
                   (200,b'{"text":"final valid"}',False,[])]
        self.server.respond = lambda n, _: replies[n-1]
        self.open()
        for i in range(1,6):
            self.say()
            self.assertTrue(wait(lambda:len(self.replays)==i,3))
            self.assertEqual(len(self.server.posts),i)
            if i<5:self.assertEqual(self.finals,[])
        self.assertTrue(wait(lambda:len(self.finals)==1))
        self.assertEqual(self.finals[0].text,"final valid")
        self.assertEqual(self.replays,[None]*5)

    def test_mute_while_waiting_for_response_withdraws_and_releases(self):
        self.server.respond = lambda *_:(200,b'{"text":"late answer"}',True,[])
        self.open();self.say()
        self.assertTrue(self.server.reading.wait(3))
        self.source.stop("temporary_mute")
        self.assertTrue(self.source.join(2))
        self.assertTrue(self.source.release_known)
        self.assertEqual((len(self.server.posts),self.finals),(1,[]))
        self.assertIsNone(self.source._listening._transport)
        self.server.release.set()
        self.assertEqual(self.replays,[None])

    def test_bounded_dns_even_if_os_resolver_stalls(self):
        held, release = Event(), Event()
        def stall(*args, **kwargs):
            held.set();release.wait(3)
            return self.resolver(*args, **kwargs)
        self.enterContext(patch.object(direct.socket,"getaddrinfo",side_effect=stall))
        self.enterContext(patch.object(direct,"TIMEOUT",.15))
        self.addCleanup(release.set)
        self.open();self.say()
        self.assertTrue(held.wait(2))
        self.assertTrue(wait(lambda:self.replays==[None],1.5))
        self.assertEqual(self.server.posts,[])
        self.assertEqual(self.finals,[])
        release.set()


class ActualC1DirectListening(ActualDirectListening):
    from .native_c_trial import C_TRIAL_KEYBOARD_SCROLL as c_trial


class DirectAsrParserCategoryTests(unittest.TestCase):
    def test_http200_json_failure_categories_do_not_export_body_or_weaken_acceptance(self):
        for payload,category in (
            (b'not-json',"responseJsonMalformed"),
            (b'{"text":"one","text":"two"}',"responseJsonMalformed"),
            (b'{"error":"synthetic private"}',"responseJsonError"),
            (b'{"duration_ms":-1,"text":"ok"}',"responseJsonDuration"),
            (b'{"text":3}',"responseJsonSchema"),
            (b'{"text":" "}',"responseTextEmpty"),
            (json.dumps({"text":"x"*2001}).encode(),"responseTextTooLong"),
            (json.dumps({"text":"line\nline"}).encode(),"responseTextControl"),
            (json.dumps({"text":KEY}).encode(),"responseTextSecret")):
            counts=[]
            self.assertIsNone(direct._parse(payload,KEY,counts.append))
            self.assertEqual(counts,[category])
            self.assertIn(category,direct.ASR_DIAGNOSTICS)
        counts=[]
        self.assertEqual(direct._parse(json.dumps({"text":"你好"}).encode(),KEY,counts.append),"你好")
        self.assertFalse(counts)
