"""Synthetic-only QA through the same DSH image adapter as supervised control."""
import argparse
from dataclasses import replace
import os
import sys
import time

from desktop.dsh_visual import VisualModel
from desktop.qa.deepseek_probe import measure


class Synthetic:
    model = "deepseek-flash"
    reported_model_relation = "unknown"

    def __init__(self, backend):
        self.backend = backend

    def __call__(self, goal, frame, history):
        started = time.monotonic()
        # Fixture identity stays local. There is no display or input driver here.
        result = self.backend(goal, replace(frame, focus=2), history)
        self.metrics = {"elapsedMs": round((time.monotonic() - started) * 1000)}
        return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="仅通过 DSH 发送三张合成图，可能使用 Files 并计费，无桌面采集及输入")
    parser.add_argument("--send-synthetic", action="store_true", required=True)
    parser.parse_args(argv)
    key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not key:
        parser.error("需要 DEEPSEEK_API_KEY。未发送。")
    backend = VisualModel(key, lambda: False)
    try:
        return 0 if measure(Synthetic(backend)) else 1
    except Exception as error:
        print("测试未完成", type(error).__name__, file=sys.stderr)
        return 2
    finally:
        backend.reset()


if __name__ == "__main__":
    raise SystemExit(main())
