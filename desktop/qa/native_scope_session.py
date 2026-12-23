"""Original native pet with real foreground metadata and isolated visual effects.

Run only on a single-display fictional desktop. No actual pixels, input, service,
persistent profile or credential. Closing the native window stops the session.
"""
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import time

from PIL import Image, ImageDraw

from desktop.assistant import Assistant
from desktop.dsh_visual.native import ForegroundScreen
from desktop.dsh_visual.pet_scope import Platform, ScopeAccess
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.dsh_visual.test_pet_scope import Receiver
from desktop.host import Host, make_server, serve_native, _prepare_native
from desktop.test_dsh_delegation_flow import Gateway


class _Discard:
    """Receiver test protocol still needs the transient body, never retain it here."""
    def append(self, value):
        pass


class Observations:
    """Independent fixture effects only. No host reads, disk or payloads."""
    def __init__(self):
        self._lock = threading.Lock()
        self._effects = dict(synthetic_frames=0, files=0, messages=0,
                             other_posts=0, simulated_steps=0)
        self._marks = {}
        self._timers = []

    def effect(self, key):
        with self._lock:
            self._effects[key] += 1

    def snapshot(self):
        with self._lock:
            return self._effects.copy()

    def boundary(self, name, before):
        # Label only the first accepted cancel and the runner/shutdown boundary.
        # Launcher instructions restrict each session to one task/test.
        with self._lock:
            if name in self._marks:
                return
            moment = time.monotonic()
            row = self._marks[name] = dict(before=before, after=self._effects.copy())
            def sample():
                with self._lock:
                    row['observed_after_ms'] = int((time.monotonic() - moment) * 1000)
                    row['later'] = self._effects.copy()
            timer = threading.Timer(2., sample)
            self._timers.append(timer)
            timer.start()

    def settle(self):
        with self._lock:
            timers = list(self._timers)
        for timer in timers:
            timer.join()

    def report(self):
        # Called after all sampled windows; no identifiers or request material.
        with self._lock:
            return dict(totals=self._effects.copy(), boundaries=self._marks.copy())


class _Receiver(Receiver):
    def do_POST(self):
        key = {'/v1/files':'files', '/v1/messages':'messages'}.get(self.path, 'other_posts')
        self.server.observations.effect(key)  # received, not necessarily successful
        if key == 'other_posts':
            self.send_error(404)
            return
        super().do_POST()


class _SyntheticDevice:
    """Retain only the identity sampler. No forwarding of other driver methods."""
    def __init__(self, surface, counts):
        self.surface = surface
        self.counts = counts

    def grab(self, target):
        if not 0 < target.width * target.height <= 16_000_000:
            raise ValueError('unsupported test geometry')
        self.counts.effect('synthetic_frames')
        image = Image.new('RGB', (target.width, target.height), '#ffffff')
        ImageDraw.Draw(image).text((8, 8), 'SIMULATION / NO SCREEN PIXELS', fill='#000000')
        return image

    def ready(self, target, point):
        return self.surface() == target

    def send(self, target, point, key):
        if key != 'Tab' or point is not None:
            raise ValueError('unexpected fixture proposal')
        self.counts.effect('simulated_steps')


class _FixtureScreen(ForegroundScreen):
    def __init__(self, native, counts):
        self.native = native
        super().__init__(_SyntheticDevice(native.backend.surface, counts))

    def close(self):
        try:
            super().close()
        finally:
            self.native.close()


def _session_platform(port, counts):
    platform = Platform()
    platform.destination = LoopbackReceiver(port)
    platform.open = lambda: _FixtureScreen(Platform.open(platform), counts)
    return platform


@contextmanager
def session():
    counts = Observations()
    with TemporaryDirectory() as directory, ThreadingHTTPServer(('127.0.0.1', 0), _Receiver) as api:
        api.seen = api.calls = api.files = _Discard()
        api.observations = counts
        api.file_status, api.hold = 200, False
        api.answer = lambda _: json.dumps(dict(action='key', key='Tab', evidence='合成图',
                                               expected='仅模拟投递，不会操作电脑'))
        platform = _session_platform(api.server_port, counts)
        access = ScopeAccess(platform, frozenset({'local', 'send', 'input'}))
        app = Assistant(Path(directory) / 'state.sqlite3')
        core = Host(app, dsh=Gateway(), dsh_project_name='隔离验收-合成图及模拟输入', scope_access=access)
        original = core._pet_preview.command
        def observed_command(host, payload):
            if payload.get('kind') != 'dsh_preview_cancel':
                return original(host, payload)
            before = counts.snapshot()
            result = original(host, payload)
            if result is not None:
                counts.boundary('accepted_cancel', before)
            return result
        core._pet_preview.command = observed_command
        worker = threading.Thread(target=api.serve_forever, daemon=True)
        worker.start()
        try:
            with make_server(core) as server:
                yield server, counts
        finally:
            counts.settle()  # receiver still live during the observation window
            api.shutdown()
            worker.join()


def main():
    if sys.platform not in ('win32', 'darwin'):
        print('未验证。此入口需要 Windows 11 或 macOS 原生桌面。')
        return 2
    run = _prepare_native()
    print('仅用虚构测试窗口。每次只测一项、开一个新任务；按原页提示切窗。只核对真实窗口身份，画面和输入均为模拟。')
    with session() as (server, counts):
        before_shutdown = None
        def runner(srv):
            nonlocal before_shutdown
            try:
                return run(srv)
            finally:
                before_shutdown = counts.snapshot()
        try:
            serve_native(server, runner)
        finally:
            if before_shutdown is not None:
                counts.boundary('runner_return_host_shutdown', before_shutdown)
    print(json.dumps(counts.report(), sort_keys=True))
    print('仅记录模拟次数，不判定真实设备通过。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
