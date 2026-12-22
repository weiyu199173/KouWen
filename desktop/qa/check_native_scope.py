"""Manual, metadata-only check on an isolated Windows 11 or macOS desktop.

Run once with --expect same and once with --expect changed. Keep a single
display and use fictional windows. No pixel capture, input, upload, or saved IDs.
This checks native identity sampling only, not the pet or a grant.
"""
import argparse
from contextlib import closing
import sys
import time

from desktop.dsh_visual.pet_scope import Platform, review_target


def check(platform, expected, pause=time.sleep):
    def sample():
        with closing(platform.open()) as screen:
            return review_target(screen, lambda: True)

    print("请在 3 秒内切到第一个虚构测试窗口。", flush=True)
    pause(3)
    first = sample()
    print("请保持原窗口。" if expected == "same" else "请切换到另一个虚构窗口。", flush=True)
    pause(3)
    second = sample()
    # A display or geometry change cannot substitute for a foreground switch.
    if (first.display, first.width, first.height) != (second.display, second.width, second.height):
        return False
    return first == second if expected == "same" else first.focus != second.focus


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect", required=True, choices=("same", "changed"))
    expected = parser.parse_args().expect
    if sys.platform not in ("win32", "darwin"):
        print("未验证。需要 Windows 11 或 macOS 隔离桌面。")
        return 2
    try:
        passed = check(Platform(), expected)
    except Exception:
        print("未验证。无法取得稳定的单屏前台身份，未请求额外权限。")
        return 2
    print("前台身份对照符合预期，未验证实际授权。" if passed else "前台身份变化与预期不符。")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
