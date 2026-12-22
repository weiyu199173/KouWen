"""Isolated Linux signal tests. No desktop, credentials, external network or GUI."""
import contextlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import select
import signal
import subprocess
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch

from desktop.control import cli, loop
from desktop.control.model import ProviderError
from desktop.control.request_wait import WaitDeadline, WaitUnavailable, wait_for_final


def fixture_cli(port, ttl, connect_fd=None):
    """Exercise the public CLI with only the capture/confirmation/lease as doubles."""
    captures, reviews, inputs = [], [], []
    class Screen:
        def capture(self):
            captures.append(1)
            self.frame = loop.Frame(b"owned-synthetic", 12, 12, 1, time.monotonic()-30+ttl)
            return self.frame
        def apply(self, *_):
            inputs.append(1)
            return False
        def close(self):
            pass
    # Preserve the actual loopback socket for HTTP. Only the CLI lease is doubled.
    class LocalLease:
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def bind(self, *_): pass
    class LeaseModule:
        AF_UNIX = 1
        @staticmethod
        def socket(_): return LocalLease()
    def stalled_connect(_connection):
        # Failed connect seam before DNS/socket creation, never contacts a server.
        os.write(connect_fd, b"R")
        signal.pause()
    connect = (patch("http.client.HTTPConnection.connect", stalled_connect) if connect_fd is not None
               else contextlib.nullcontext())
    before = threading.active_count()
    with patch.dict(os.environ, {"DISPLAY":":0"}, clear=True), \
            patch.object(cli, "X11", Screen), patch.object(cli, "socket", LeaseModule), \
            patch.object(cli, "review", side_effect=lambda *_: reviews.append(1)), connect, \
            patch("builtins.input", return_value="fictional goal"), patch.object(cli.time, "sleep"):
        rc = cli.main(["--steps","2","--local-port",str(port),"--model","fixture","--send-screen"])
    print(json.dumps([rc, len(captures), len(reviews), len(inputs), before,
                      threading.active_count(), signal.getitimer(signal.ITIMER_REAL),
                      signal.getsignal(signal.SIGINT) is signal.default_int_handler,
                      signal.getsignal(signal.SIGALRM) == signal.SIG_DFL]))


def isolated_checks():
    """Running in a fresh interpreter keeps real process signals away from the test runner."""
    event = threading.Event()
    frame = loop.Frame(b"fixture", 12, 12, 1, time.monotonic())
    def call(fn, f=frame):
        return wait_for_final(fn, "fictional", f, (), event)
    oldmask = signal.pthread_sigmask(signal.SIG_BLOCK, ())
    def clean():
        assert signal.getsignal(signal.SIGALRM) == signal.SIG_DFL
        assert signal.getsignal(signal.SIGINT) is signal.default_int_handler
        assert signal.getitimer(signal.ITIMER_REAL) == (0, 0)
        assert signal.pthread_sigmask(signal.SIG_BLOCK, ()) == oldmask
        assert not signal.sigpending()
    checks = unittest.TestCase()
    for error in [None, ProviderError(503), ValueError(), TimeoutError(), KeyboardInterrupt()]:
        event.clear()
        def stub(*_):
            if error is not None: raise error
            return "one final"
        if error is None:
            checks.assertEqual(call(stub), "one final")
        else:
            with checks.assertRaises(type(error)): call(stub)
        clean()
    for sig in (signal.SIGINT, signal.SIGALRM):
        for late in ("valid", "{", ProviderError(503), TimeoutError()):
            event.clear()
            def race(*_):
                try:
                    signal.raise_signal(sig)
                except BaseException:
                    # A late final or cleanup error cannot replace the local retirement.
                    if isinstance(late, Exception): raise late
                    return late
            with checks.assertRaises(KeyboardInterrupt if sig==signal.SIGINT else WaitDeadline):
                call(race)
            checks.assertTrue(event.is_set())
            second = Mock()
            with checks.assertRaises(KeyboardInterrupt): call(second)
            second.assert_not_called()
            clean()
    for first, second in [(signal.SIGINT, signal.SIGALRM), (signal.SIGALRM, signal.SIGINT)]:
        event.clear()
        def both(*_):
            try:
                signal.raise_signal(first)
            except BaseException:
                # The first callback masked both signals until cleanup.
                signal.raise_signal(second)
                return "{"
        with checks.assertRaises(KeyboardInterrupt): call(both)
        checks.assertTrue(event.is_set())
        clean()
    event.clear()
    never = Mock()
    stale = loop.Frame(b"fixture",12,12,1,time.monotonic()-31)
    with checks.assertRaises(WaitDeadline): call(never, stale)
    event.clear()
    for sig in (signal.SIGINT, signal.SIGALRM):
        old = signal.signal(sig, signal.SIG_IGN)
        try:
            with checks.assertRaises(WaitUnavailable): call(never)
            checks.assertEqual(signal.getsignal(sig), signal.SIG_IGN)
        finally:
            signal.signal(sig, old)
        old = signal.pthread_sigmask(signal.SIG_BLOCK, {sig})
        try:
            with checks.assertRaises(WaitUnavailable): call(never)
            checks.assertIn(sig, signal.pthread_sigmask(signal.SIG_BLOCK, ()))
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)
    signal.setitimer(signal.ITIMER_REAL, 60, 3)
    try:
        with checks.assertRaises(WaitUnavailable): call(never)
        countdown, repeat = signal.getitimer(signal.ITIMER_REAL)
        checks.assertTrue(50 < countdown <= 60)
        checks.assertEqual(repeat, 3)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    def other_thread():
        try: call(never)
        except WaitUnavailable: seen.append(True)
    seen = []
    who = threading.Thread(target=other_thread)
    who.start(); who.join(2)
    checks.assertEqual(seen, [True])
    ready, end = threading.Event(), threading.Event()
    peer = threading.Thread(target=lambda: (ready.set(), end.wait(2)))
    peer.start()
    try:
        checks.assertTrue(ready.wait(1))
        with checks.assertRaises(WaitUnavailable): call(never)
    finally:
        end.set(); peer.join(2)
    arms = []
    def inspect_budget(*_):
        arms.append(signal.getitimer(signal.ITIMER_REAL)[0])
        return "within budget"
    checks.assertEqual(call(inspect_budget), "within budget")
    checks.assertTrue(19 < arms[0] <= 20)
    clean()
    def nested(*_):
        with checks.assertRaises(WaitUnavailable): call(never)
        return "outer"
    checks.assertEqual(call(nested), "outer")
    never.assert_not_called()
    clean()


@unittest.skipUnless(sys.platform == "linux", "Linux foreground CLI signal ownership")
class LocalWaitTests(unittest.TestCase):
    def test_guard_races_ownership_and_restoration(self):
        p = subprocess.run([sys.executable,"-B","-m","desktop.control.test_request_wait", "checks"],
                           capture_output=True,text=True, encoding="utf-8",timeout=6)
        self.assertEqual(p.returncode, 0, p.stderr)

    @contextlib.contextmanager
    def serving(self, mode, ttl):
        requests, chunks = [], []
        started, release = threading.Event(), threading.Event()
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, self.headers.get("Authorization"),
                                 body["model"], body["messages"][1]["content"][1]["image_url"]["url"]))
                started.set()
                if mode=="hang":
                    release.wait(5); return
                if mode=="503":
                    self.send_response(503); self.end_headers(); return
                self.send_response(200); self.end_headers()
                while not release.wait(.025):
                    try:
                        self.wfile.write(b" "); self.wfile.flush(); chunks.append(1)
                    except OSError:
                        return
        with HTTPServer(("127.0.0.1",0), Handler) as server:
            server.timeout = .1
            def serve():
                while not release.is_set(): server.handle_request()
            worker = threading.Thread(target=serve)
            worker.start()
            p = None
            try:
                p = subprocess.Popen([sys.executable,"-B","-u","-m","desktop.control.test_request_wait","cli",
                                      str(server.server_port),str(ttl)], stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE,text=True, encoding="utf-8")
                self.assertTrue(started.wait(3), "the synthetic HTTP request must arrive")
                yield p, chunks
            finally:
                release.set()
                if p is not None:
                    if p.poll() is None: p.kill()
                    p.communicate(timeout=2)
                worker.join(2)
                self.assertFalse(worker.is_alive())
            self.assertEqual(requests, [("/v1/chat/completions",None,"fixture",
                                         "data:image/png;base64,b3duZWQtc3ludGhldGlj")])

    def verify(self, p, code):
        out, err = p.communicate(timeout=3)
        self.assertEqual(p.returncode, 0, err)
        self.assertEqual(json.loads(out.splitlines()[-1]), [code,1,0,0,1,1,[0,0],True,True])
        self.assertNotIn("请求 1", out)
        return out, err

    def test_slow_body_cannot_extend_remaining_frame_life(self):
        with self.serving("trickle", .55) as (p,chunks):
            _, err = self.verify(p, 2)
            self.assertIn("本机等待时限", err)
            self.assertGreater(len(chunks), 2)

    def test_ctrl_c_while_waiting_for_response_headers(self):
        with self.serving("hang", 29) as (p,_):
            p.send_signal(signal.SIGINT)
            out, err = self.verify(p, 130)
            self.assertIn("已发出的请求可能仍在远端处理", out)
            self.assertEqual(err, "")

    def test_stop_while_connection_factory_is_waiting(self):
        # Use a synthetic near-expiry frame to bound the test even if signalling fails.
        read_fd, write_fd = os.pipe()
        try:
            with subprocess.Popen([sys.executable,"-B","-u","-m","desktop.control.test_request_wait",
                                  "connect","1","2.5",str(write_fd)], pass_fds=(write_fd,),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8") as p:
                try:
                    self.assertEqual(select.select([read_fd], [], [], 3)[0], [read_fd])
                    self.assertEqual(os.read(read_fd, 1), b"R")
                    p.send_signal(signal.SIGINT)
                    self.verify(p, 130)
                finally:
                    if p.poll() is None: p.kill()
                    p.communicate(timeout=2)
        finally:
            os.close(read_fd); os.close(write_fd)

    def test_current_failed_service_is_reported_without_retry(self):
        with self.serving("503", 29) as (p,_):
            _, err = self.verify(p, 2)
            self.assertIn("HTTP 503", err)


if __name__ == "__main__":
    if sys.argv[1] == "checks":
        isolated_checks()
    elif sys.argv[1] in ("cli", "connect"):
        fixture_cli(int(sys.argv[2]),float(sys.argv[3]),
                    int(sys.argv[4]) if sys.argv[1]=="connect" else None)
