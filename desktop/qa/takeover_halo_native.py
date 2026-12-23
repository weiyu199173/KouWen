"""Explicit, timed native takeover-effect preview (Linux X11/XWayland).

This is *only* a generated light/particle demo. No Host, profile, screen
capture, microphone, model, automation or actual takeover is created.
"""
from argparse import ArgumentParser
from pathlib import Path
from threading import current_thread, main_thread
import ctypes as C
import json
import math
import os
import signal
import sys
import time

from desktop.native.x11_pet_shape import InputShape, bind
from desktop.qa.takeover_demo_clock import stage_at, validate_window


_PHASES = ("acting", "listening", "paused", "waiting")


def html(source, phase, reduce, fixture=False):
    """Only the shipped renderer and a closed demo enum can enter the page."""
    if phase not in _PHASES or type(reduce) is not bool or type(fixture) is not bool or "</script" in source.lower():
        raise ValueError("Invalid demonstration source")
    script = """
let phase = PHASE;
const forceReduced = REDUCE, sharedFixture = FIXTURE;
let playing=!sharedFixture, reportedPhase='';
const motion = matchMedia('(prefers-reduced-motion: reduce)');
const frame = document.getElementById('demo');
let scheduled=0, last=-1000, previous='', ready=false, dirty=true;
let sampleStart=0, frames=0;
function paint(now){
  scheduled=0;
  if(document.hidden||!playing)return;
  const reduced=forceReduced||motion.matches;
  const w=innerWidth,h=innerHeight, key=w+':'+h+':'+reduced;
  if(w>=360&&h>=220&&w<=8192&&h<=8192&&(!reduced&&now-last>=1000/24||dirty||key!==previous)){
    try{
      // Draw our own pure raster materials, never a captured background.
      XukongTakeoverHaloDemo.paintFrame(frame,w,h,now/1000,phase,reduced,devicePixelRatio);
      last=now;previous=key;dirty=false;
      if(!sampleStart){sampleStart=now;frames=0}
      frames++;
      if(now-sampleStart>=1000){
        webkit.messageHandlers.haloReady.postMessage(JSON.stringify({frames,ms:Math.round(now-sampleStart)}));
        sampleStart=now;frames=0;
      }
      if(sharedFixture&&reportedPhase!==phase){
        reportedPhase=phase;
        webkit.messageHandlers.haloReady.postMessage(JSON.stringify({demoPhase:phase}));
      }
      if(!ready){
        ready=true;
        webkit.messageHandlers.haloReady.postMessage('synthetic-frame-rendered');
      }
    }catch(_){
      webkit.messageHandlers.haloReady.postMessage('render-failed');
      return;
    }
  }
  if(!reduced||dirty)schedule();
}
function schedule(){if(!scheduled&&!document.hidden)scheduled=requestAnimationFrame(paint)}
function refresh(){dirty=true;schedule()}
// Synthetic page-only projection; no Host, actions or permissions.
if(sharedFixture){
  Object.defineProperty(window,'setDemoFixtureStage',{value:value=>{
    if(!['listening','acting','waiting','paused'].includes(value))return;
    phase=value;playing=true;refresh();
  },writable:false,configurable:false});
}
addEventListener('resize',refresh);
document.addEventListener('visibilitychange',()=>{
  if(document.hidden){if(scheduled)cancelAnimationFrame(scheduled);scheduled=0;sampleStart=0;frames=0}
  else refresh();
});
motion.addEventListener?.('change',refresh);
refresh();
""".replace("PHASE", json.dumps(phase)).replace("REDUCE", "true" if reduce else "false").replace("FIXTURE", "true" if fixture else "false")
    return ("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; "
            "script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; "
            "base-uri 'none'; form-action 'none'\">"
            "<title>叩问 · 效果演示 / 未接管</title>"
            "<style>html,body,#demo{margin:0;width:100%;height:100%;background:transparent;"
            "overflow:hidden;pointer-events:none}canvas{display:block;width:100%;height:100%}</style>"
            "<body><canvas id='demo' role='img' aria-label='接管效果演示，未接管'></canvas><script>" + source + "\n" + script + "</script></body></html>")


def own_empty_shape_probe(shape, xid):
    """Query only our own X ShapeInput, never another window or a pointer."""
    ext, xlib = C.CDLL("libXext.so.6"), C.CDLL("libX11.so.6")
    ptr, pint = C.c_void_p, C.POINTER(C.c_int)
    query = bind(ext, "XShapeGetRectangles", ptr, [ptr, C.c_ulong, C.c_int, pint, pint])
    free = bind(xlib, "XFree", C.c_int, [ptr])

    def empty():
        count, order = C.c_int(-1), C.c_int()
        result = query(shape.display, xid, 2, C.byref(count), C.byref(order))
        if result:
            free(result)
        return count.value == 0

    return empty


def run(seconds, phase, reduced, fixture_start_at=None):
    fixture = fixture_start_at is not None
    shared_deadline = validate_window(fixture_start_at, seconds, time.monotonic()) if fixture else None
    if current_thread() is not main_thread() or sys.platform != "linux" or not os.environ.get("DISPLAY"):
        raise RuntimeError("需要已登录的 Linux X11 / XWayland 图形桌面。不会改用浏览器。")
    try:
        import gi
        # Process-local backend selection, not a session or system change.
        os.environ["GDK_BACKEND"] = "x11"
        for name, version in (("Gdk", "3.0"), ("GdkX11", "3.0"), ("Gtk", "3.0"), ("WebKit2", "4.1")):
            gi.require_version(name, version)
        from gi.repository import Gdk
        Gdk.set_allowed_backends("x11")
        from gi.repository import GdkX11, GLib, Gtk, WebKit2 as Web
    except (ImportError, ValueError) as exc:
        raise RuntimeError("需要系统 Python 的 GTK3、WebKitGTK 4.1、GdkX11。") from exc
    ok = Gtk.init_check(None)
    if not (ok[0] if isinstance(ok, tuple) else ok):
        raise RuntimeError("无法连接原生桌面。")
    display, screen = Gdk.Display.get_default(), Gdk.Screen.get_default()
    if not (isinstance(display, GdkX11.X11Display) and display.supports_input_shapes()
            and screen.get_rgba_visual() and screen.is_composited()
            and screen.supports_net_wm_hint(Gdk.Atom.intern("_NET_WM_STATE_ABOVE", False))):
        raise RuntimeError("此合成器无法提供可核对的透明、置顶以及完全输入穿透。")
    monitor = display.get_primary_monitor() or display.get_monitor(0)
    # Only read geometric metadata for one current display. Never pixels,
    # desktop apps, pointer coordinates, clipboard or microphone.
    area = monitor.get_workarea()
    if not (640 <= area.width <= 8192 and 360 <= area.height <= 8192):
        raise RuntimeError("显示器可用区不适合此次效果演示。")
    content = html(Path(__file__).with_name("takeover_halo.js").read_text(encoding="utf-8"), phase, reduced, fixture)
    shape = InputShape(display.get_name())
    window = None
    timers = []
    failures = []
    generation_samples = []
    try:
        window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        window.set_title("叩问接管 · 效果演示 / 未接管")
        window.set_name("kouwen-halo-demo")
        window.set_decorated(False)
        window.set_resizable(False)
        window.set_app_paintable(True)
        window.set_visual(screen.get_rgba_visual())
        window.set_keep_above(True)
        window.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        window.set_skip_taskbar_hint(True)
        window.set_skip_pager_hint(True)
        window.set_accept_focus(False)
        window.set_focus_on_map(False)
        window.set_default_size(area.width, area.height)
        window.move(area.x, area.y)
        css = Gtk.CssProvider()
        css.load_from_data(b"#kouwen-halo-demo { background:transparent; box-shadow:none; border:none }")
        window.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        mgr, context = Web.UserContentManager(), Web.WebContext.new_ephemeral()
        view = Web.WebView(web_context=context, user_content_manager=mgr)
        view.set_can_focus(False)
        clear = Gdk.RGBA()
        if not clear.parse("rgba(0,0,0,0)"):
            raise RuntimeError("透明颜色不可用。")
        view.set_background_color(clear)
        settings = view.get_settings()
        settings.set_enable_developer_extras(False)
        settings.set_javascript_can_open_windows_automatically(False)
        for prop in ("enable-media-stream", "enable-webrtc", "enable-media", "enable-page-cache",
                     "allow-file-access-from-file-urls", "allow-universal-access-from-file-urls"):
            if settings.find_property(prop):
                settings.set_property(prop, False)

        def policy(_view, decision, kind):
            if kind == Web.PolicyDecisionType.NEW_WINDOW_ACTION:
                decision.ignore()
                return True
            if kind == Web.PolicyDecisionType.NAVIGATION_ACTION:
                uri = decision.get_navigation_action().get_request().get_uri()
                if uri != "about:blank":
                    decision.ignore()
                    return True
            return False
        view.connect("decide-policy", policy)
        view.connect("permission-request", lambda _view, request: (request.deny(), True)[1])
        view.connect("run-file-chooser", lambda _view, request: (request.cancel(), True)[1])
        view.connect("context-menu", lambda *_: True)
        context.connect("download-started", lambda _ctx, download: download.cancel())

        def close(*_):
            window.destroy()
            return False

        def fail(reason):
            if not failures:
                failures.append(reason)
            return close()

        rendered = False
        loaded = False
        requested_stage = None
        reported_stage = None
        requested_at = 0.0

        def on_load(_view, event):
            nonlocal loaded
            loaded = event == Web.LoadEvent.FINISHED and view.get_uri() == "about:blank"
        view.connect("load-changed", on_load)

        def ready(_mgr, result):
            nonlocal rendered, reported_stage
            value = result.get_js_value().to_string()
            if value == "synthetic-frame-rendered" and view.get_uri() == "about:blank":
                rendered = True
            elif value == "render-failed":
                fail("程序生成效果未能显示。")
            elif len(value) <= 100 and view.get_uri() == "about:blank":
                # This counts generated material updates, not compositor refresh
                # and never actual screen pixels or captured content.
                try:
                    row = json.loads(value)
                    if (fixture and set(row) == {"demoPhase"} and row["demoPhase"] == requested_stage
                            and row["demoPhase"] in _PHASES):
                        reported_stage = row["demoPhase"]
                        print(json.dumps({"synthetic_halo_phase_rendered": reported_stage}, ensure_ascii=False), flush=True)
                    if (rendered and set(row) == {"frames", "ms"} and type(row["frames"]) is int
                            and type(row["ms"]) is int and 1 <= row["frames"] <= 250
                            and 1000 <= row["ms"] <= 2000):
                        generation_samples.append(round(row["frames"]*1000/row["ms"], 1))
                except (ValueError, TypeError):
                    pass
        mgr.connect("script-message-received::haloReady", ready)
        mgr.register_script_message_handler("haloReady")
        view.connect("load-failed", lambda *_: (fail("演示界面加载失败。"), True)[1])
        view.connect("web-process-terminated", lambda *_: fail("演示界面进程已退出。"))
        window.connect("destroy", lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
        window.add(view)
        window.realize()
        native = window.get_window()
        display.sync()
        xid = native.get_xid()
        # Establish an EMPTY X ShapeInput region before mapping. We never
        # set a nonempty region, listen globally, raise focus, or send input.
        shape.set(xid)
        empty_input = own_empty_shape_probe(shape, xid)
        if not empty_input() or native.get_visual().get_depth() != 32:
            raise RuntimeError("演示窗未能核实原生透明或空输入区域，不显示。")
        started = time.monotonic()
        deadline = shared_deadline if fixture else started + seconds
        if deadline <= started:
            raise RuntimeError("合成演示时间已过，不显示。")
        verified = False

        def check():
            nonlocal verified, requested_stage, requested_at
            now = time.monotonic()
            if now >= deadline:
                return close()
            if window.is_active() or view.has_focus() or not empty_input():
                return fail("演示窗口获焦或失去空输入区域，已关闭。")
            width, height = window.get_size()
            x, y = window.get_position()
            exact = (abs(width-area.width) <= 2 and abs(height-area.height) <= 2
                     and abs(x-area.x) <= 2 and abs(y-area.y) <= 2)
            above = bool(native.get_state() & Gdk.WindowState.ABOVE)
            if fixture:
                stage = stage_at(fixture_start_at, seconds, now)
                if stage is None:
                    # The pre-start window stays entirely clear and unclickable.
                    return True
                if loaded and requested_stage != stage:
                    requested_stage, requested_at = stage, now
                    view.run_javascript("window.setDemoFixtureStage?.(" + json.dumps(stage) + ")",None,None,None)
                if requested_stage != reported_stage and now-requested_at > 1.25:
                    return fail("合成同步阶段未显示，已关闭。")
            if rendered and exact and above:
                if not verified:
                    print("本机原生演示就绪：未接管，未读取屏幕，无输入命中区。", flush=True)
                    verified = True
                return True
            if verified or now-max(started, fixture_start_at if fixture else started) >= min(8, seconds-1):
                return fail("未能核实演示显示器范围、置顶或程序生成画面，已关闭。")
            return True

        timers.append(GLib.timeout_add(150, check))
        timers.append(GLib.timeout_add(max(1,math.ceil((deadline-time.monotonic())*1000)), close))
        timers.extend(GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, n, close)
                      for n in (signal.SIGINT, signal.SIGTERM))
        print("仅本机效果演示，未接管。完全鼠标穿透，到期自动关闭；也可在启动终端按 Ctrl+C。", flush=True)
        window.show_all()
        view.load_html(content, None)
        Gtk.main()
    finally:
        for timer in timers:
            if GLib.MainContext.default().find_source_by_id(timer):
                GLib.source_remove(timer)
        if window is not None:
            window.destroy()
        shape.close()
    if generation_samples:
        print(json.dumps({"generated_material_updates_per_second": generation_samples,
                          "not_compositor_fps": True}, ensure_ascii=False), flush=True)
    if failures:
        raise RuntimeError(failures[0])
    print("演示已关闭：无屏幕、语音或输入执行会话。", flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=18, help="演示持续 5–45 秒，无法无限期启用")
    parser.add_argument("--demo-phase", choices=_PHASES, default="acting",
                        help="仅预览不同文字状态，所有画面始终标记未接管")
    parser.add_argument("--fixture-start-at",type=float,help="仅供隔离双窗演练：本机共用单调时钟起点")
    parser.add_argument("--reduce-motion", action="store_true", help="只显示静态光场")
    args = parser.parse_args()
    if not 5 <= args.seconds <= 45:
        parser.error("--seconds 必须在 5–45 之间")
    try:
        run(args.seconds, args.demo_phase, args.reduce_motion, args.fixture_start_at)
    except (RuntimeError, OSError, ValueError) as exc:
        parser.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    main()
