"""Explicit installed Linux/native preview entrance; same original CompanionHost.

Use verified packaged artifacts and the actual user's independently selected
official workspace. The API key belongs only in KOUWEN_FIRST_DEEPSEEK_API_KEY;
never in arguments or in a configuration file produced by this launcher.
Nothing is opened before the real mic gesture's reviewed scope.
"""
from __future__ import annotations
import argparse, asyncio, json, os
from dataclasses import asdict
from pathlib import Path
import sys

def main():
    from desktop.assistant.direct_native_launcher import InstalledDirectSelection,installed_factory
    from desktop.assistant.native_c_trial import C_TRIAL_KEYBOARD_SCROLL
    from desktop.qa.native_official_companion_text import main as companion_main
    from computer_engine.runtime.x11_display_preflight import preflight_x11_displays
    if "--native-list-owner-displays" in sys.argv:
        list_parser=argparse.ArgumentParser(description="Verified native metadata-only display choices")
        list_parser.add_argument("--native-list-owner-displays",action="store_true")
        list_parser.add_argument("--native-owner-executable",type=Path,required=True)
        list_parser.add_argument("--native-owner-executable-sha256",required=True)
        args=list_parser.parse_args()
        try:
            options=asyncio.run(preflight_x11_displays(executable=args.native_owner_executable,
                         expected_sha256=args.native_owner_executable_sha256,desktop_env=dict(os.environ)))
            print(json.dumps([asdict(v) for v in options],ensure_ascii=False))
            return 0
        except (OSError,ValueError,RuntimeError,asyncio.TimeoutError):
            print("未能取得经校验的原生显示器元数据；未启动采集。",file=sys.stderr)
            return 2
    p=argparse.ArgumentParser(description=__doc__,add_help=False)
    p.add_argument("--native-brain-python",type=Path,required=True)
    p.add_argument("--native-brain-python-sha256",required=True)
    p.add_argument("--native-owner-executable",type=Path,required=True)
    p.add_argument("--native-owner-executable-sha256",required=True)
    p.add_argument("--native-engine-home",type=Path,required=True)
    p.add_argument("--native-brain-port",type=int,required=True)
    p.add_argument("--native-official-workspace-id")
    p.add_argument("--native-official-workspace-path")
    p.add_argument("--native-official-agent-preset")
    p.add_argument("--native-display",type=int)
    p.add_argument("--native-display-signature")
    p.add_argument("--native-x11-preview",action="store_true",help="显式实验 X11 官方桌面预览，要求实际选屏指纹；默认仍为 Wayland")
    scope=p.add_mutually_exclusive_group()
    scope.add_argument("--native-view-only",action="store_true")
    scope.add_argument("--native-no-screen",action="store_true")
    p.add_argument("--native-first-max-tokens",type=int,default=600)
    audio=p.add_mutually_exclusive_group()
    audio.add_argument("--native-keyboard-only",action="store_true",help="P0 键盘诊断：明确排除麦克风和 ASR，须同时禁 D 与电脑输入")
    audio.add_argument("--native-direct-asr",action="store_true",help="P0 统一键盘与语音：官方 DeepSeek 直连 ASR，无 DSH 依赖；默认禁 D 与电脑输入")
    p.add_argument("--native-disable-d",action="store_true",help="限权联调：Host 不提供 D 路、DSH 派发或会话续接；不改变官方工作台自己的工具权限")
    p.add_argument("--native-c-trial",choices=(C_TRIAL_KEYBOARD_SCROLL,),help="显式 C1 联调：只允许键盘新任务一次模型选择的滚动；语音仍仅问答；需要新的实际范围授权")
    args,rest=p.parse_known_args()
    if "--confirmed-native-continuous-preview" not in rest:
        p.error("explicit native continuous preview required")
    startup=None
    if "--local-aggregate-timings" in rest:
        from desktop.assistant.first_turn_metrics import NativeStartupMetrics
        startup=NativeStartupMetrics();startup.config_attempt()
    try:
        if args.native_c_trial is not None and (not args.native_direct_asr or args.native_view_only or args.native_no_screen
                or not args.native_disable_d or not args.native_x11_preview):
            raise ValueError("C1 requires explicit standalone reviewed X11 input; no D")
        if (args.native_keyboard_only or args.native_direct_asr) and (not args.native_disable_d or
                args.native_c_trial is None and not (args.native_view_only or args.native_no_screen)):
            raise ValueError("P0 requires no input or D")
        if args.native_direct_asr and (not args.native_x11_preview or args.native_c_trial is None and not args.native_view_only
                or any(v is not None for v in (args.native_official_workspace_id,args.native_official_workspace_path,
                                                args.native_official_agent_preset))):
            raise ValueError("direct ASR P0 requires explicit X11 display; no DSH workspace")
        choice=None
        if (args.native_display is None)!=(args.native_display_signature is None):raise ValueError("exact display selection required")
        if args.native_x11_preview and (args.native_no_screen or args.native_display is None
                or os.environ.get("XDG_SESSION_TYPE","").lower()!="x11"
                or os.environ.get("WAYLAND_DISPLAY") or not os.environ.get("DISPLAY")):
            raise ValueError("explicit actual X11 desktop and selected display required")
        if args.native_display is not None:
            options=asyncio.run(preflight_x11_displays(executable=args.native_owner_executable,
                         expected_sha256=args.native_owner_executable_sha256,desktop_env=dict(os.environ)))
            choice=next((v for v in options if (v.id,v.target_signature)==(args.native_display,args.native_display_signature)),None)
            if choice is None:raise ValueError("actual display selection changed")
        config=InstalledDirectSelection(args.native_brain_python,args.native_brain_python_sha256,
            args.native_owner_executable,args.native_owner_executable_sha256,args.native_engine_home,
            args.native_brain_port,args.native_official_workspace_id,args.native_official_workspace_path,
            args.native_official_agent_preset,screen="none" if args.native_no_screen else "selected-display",
            input="none" if args.native_view_only or args.native_no_screen else "selected-display",
            display=args.native_display,tokens=args.native_first_max_tokens,
            target_signature=None if choice is None else choice.target_signature,target_label=None if choice is None else choice.label,
            dsh_enabled=not args.native_disable_d,audio_enabled=not args.native_keyboard_only,
            **({"audio_transport":"direct","c_trial":args.native_c_trial} if args.native_direct_asr else {}))
    except (OSError,ValueError,RuntimeError,asyncio.TimeoutError):
        print("实际已安装原生首脑配置未通过校验；未启动或采集。",file=sys.stderr)
        return 2
    if startup is not None:startup.config_verified()
    old=sys.argv
    try:
        sys.argv=[old[0],*rest]
        measured={} if startup is None else {"native_startup_metrics":startup}
        return companion_main(native_first_owner_factory=installed_factory(config),
                              native_x11_selection=config if args.native_x11_preview else None,
                              **({"native_direct_only":True} if args.native_direct_asr else {}),**measured)
    finally:sys.argv=old

if __name__=="__main__":raise SystemExit(main())
