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

from PIL import Image, ImageDraw

from desktop.assistant import Assistant
from desktop.dsh_visual.native import ForegroundScreen
from desktop.dsh_visual.pet_scope import Platform, ScopeAccess
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.dsh_visual.test_pet_scope import Receiver
from desktop.host import Host, make_server, serve_native, _prepare_native
from desktop.test_dsh_delegation_flow import Gateway


class _SyntheticDevice:
    """Retain only the identity sampler. No forwarding of other driver methods."""
    def __init__(self, surface, counts):
        self.surface = surface
        self.counts = counts

    def grab(self, target):
        if not 0 < target.width * target.height <= 16_000_000:
            raise ValueError('unsupported test geometry')
        self.counts['synthetic_frames'] += 1
        image = Image.new('RGB', (target.width, target.height), '#ffffff')
        ImageDraw.Draw(image).text((8, 8), 'SIMULATION / NO SCREEN PIXELS', fill='#000000')
        return image

    def ready(self, target, point):
        return self.surface() == target

    def send(self, target, point, key):
        if key != 'Tab' or point is not None:
            raise ValueError('unexpected fixture proposal')
        self.counts['simulated_steps'] += 1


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
    counts = dict(synthetic_frames=0, simulated_steps=0)
    with TemporaryDirectory() as directory, ThreadingHTTPServer(('127.0.0.1', 0), Receiver) as api:
        api.seen, api.calls, api.files = [], [], []
        api.file_status, api.hold = 200, False
        api.answer = lambda _: json.dumps(dict(action='key', key='Tab', evidence='合成图',
                                               expected='仅模拟投递，不会操作电脑'))
        platform = _session_platform(api.server_port, counts)
        access = ScopeAccess(platform, frozenset({'local', 'send', 'input'}))
        app = Assistant(Path(directory) / 'state.sqlite3')
        core = Host(app, dsh=Gateway(), dsh_project_name='隔离验收-合成图及模拟输入', scope_access=access)
        worker = threading.Thread(target=api.serve_forever, daemon=True)
        worker.start()
        try:
            with make_server(core) as server:
                yield server, counts
        finally:
            api.shutdown()
            worker.join()
            counts['loopback_requests'] = len(api.seen)


def main():
    if sys.platform not in ('win32', 'darwin'):
        print('未验证。此入口需要 Windows 11 或 macOS 原生桌面。')
        return 2
    run = _prepare_native()
    print('仅用虚构测试窗口。输入 DSH 和虚构目标，按原页提示切窗。只核对真实窗口身份，画面和输入均为模拟。')
    with session() as (server, counts):
        serve_native(server, run)
    print(json.dumps(counts, sort_keys=True))
    print('仅记录模拟次数，不判定真实设备通过。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
