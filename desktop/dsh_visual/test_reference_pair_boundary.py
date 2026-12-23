"""Loopback receiver counters on the unchanged, single-picture product relay."""
import base64
import io
import json
import time
import unittest
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from PIL import Image
from .scope_relay import BOTH, FILES, MESSAGES, Destination, VisualRelay


class SinglePicture(unittest.TestCase):
    def setUp(self):
        self.seen = []
        seen = self.seen
        class Sink(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_POST(self):
                self.rfile.read(int(self.headers['Content-Length']))
                seen.append(self.path)
                reply = b'{}'
                self.send_response(404 if self.path == FILES else 200)
                self.send_header('Content-Length', str(len(reply)))
                self.end_headers()
                self.wfile.write(reply)
        sink = ThreadingHTTPServer(('127.0.0.1', 0), Sink)
        thread = Thread(target=sink.serve_forever, kwargs={'poll_interval': .02}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 1)
        self.addCleanup(sink.server_close)
        self.addCleanup(sink.shutdown)
        self.current, pixels = self.png('blue')
        self.older, _ = self.png('red')
        dest = Destination(sink.server_port, BOTH, (8, 8), sha256(pixels).hexdigest(),
                           sha256(self.current).hexdigest(), '用户目标\n合成指认',
                           time.monotonic()+20, ('fixture', 1))
        self.live = True
        self.relay = self.enterContext(VisualRelay(dest, 'offline-fixture-upstream', lambda *_: self.live))

    @staticmethod
    def png(color):
        image = Image.new('RGBA', (8, 8), color)
        out = io.BytesIO()
        image.save(out, 'PNG')
        return out.getvalue(), image.tobytes()

    def post(self, path, data, mime):
        conn = HTTPConnection('127.0.0.1', self.relay.port, timeout=2)
        try:
            conn.request('POST', path, data, {'x-api-key':self.relay.secret, 'Content-Type':mime})
            res = conn.getresponse()
            res.read()
            return res.status
        finally: conn.close()

    def upload(self, png):
        parts = [
            b'Content-Disposition: form-data; name="expires_after[anchor]"\r\n\r\ncreated_at',
            b'Content-Disposition: form-data; name="expires_after[seconds]"\r\n\r\n604800',
            b'Content-Disposition: form-data; name="file"; filename="fixture.png"\r\nContent-Type: image/png\r\n\r\n'+png,
        ]
        return self.post(FILES, b'--x\r\n'+b'\r\n--x\r\n'.join(parts)+b'\r\n--x--\r\n', 'multipart/form-data; boundary=x')

    def message(self, *images):
        def block(image):
            return {'type':'image','source':{'type':'base64','media_type':'image/png','data':base64.b64encode(image).decode()}}
        blocks = [{'type':'text','text':self.relay.dest.authorized_text}, *map(block, images)]
        packet = {'model':'deepseek-flash','stream':True,'messages':[{'role':'user','content':blocks}]}
        return self.post(MESSAGES, json.dumps(packet).encode(), 'application/json')

    def test_old_picture_is_not_the_approved_current_picture(self):
        self.assertEqual(self.upload(self.older), 403)
        self.assertEqual(self.seen, [])

    def test_approved_current_picture_cannot_carry_or_upload_a_second(self):
        self.assertEqual(self.upload(self.current), 404)  # permitted, receiver elected inline
        self.assertEqual(self.seen, [FILES])
        self.assertEqual(self.upload(self.older), 403)
        self.assertEqual(self.message(self.older, self.current), 403)
        self.assertEqual(self.message(self.current, self.older), 403)
        self.assertEqual(self.message(self.older), 403)
        self.assertEqual(self.seen, [FILES])
        # A separate positive fixture is covered by the ordinary one-image SDK integration.
        # Do not reinterpret the prior upload as if nothing reached the receiver.

    def test_revocation_before_upload_or_between_upload_and_messages(self):
        self.live = False
        self.assertEqual(self.upload(self.current), 403)
        self.assertEqual(self.seen, [])
        # Start a different scope, not permission revival on the old relay.
        other = self.enterContext(VisualRelay(self.relay.dest, 'offline-fixture-upstream', lambda *_: self.live))
        self.relay = other
        self.live = True
        self.assertEqual(self.upload(self.current), 404)
        self.live = False
        self.assertEqual(self.message(self.current), 403)
        self.assertEqual(self.seen, [FILES])

class MissingDecision(unittest.TestCase):
    def test_provider_unavailable_cannot_fall_back_to_an_input(self):
        from unittest.mock import Mock
        from desktop.control.loop import Frame, run
        fixture, _ = SinglePicture.png('blue')
        screen, confirm = Mock(), Mock()
        screen.capture.return_value = Frame(fixture, 8, 8, 42, time.monotonic())
        decide = Mock(side_effect=ConnectionError('fixture provider unavailable'))
        with self.assertRaises(ConnectionError):
            run('虚构指认', screen, decide, confirm, lambda:False)
        decide.assert_called_once()
        confirm.assert_not_called()
        screen.apply.assert_not_called()
