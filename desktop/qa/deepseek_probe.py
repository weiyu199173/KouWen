"""Opt-in, synthetic images only. No desktop access, input driver or action dispatch."""
import argparse
import io
import json
import os
import sys
import time

from desktop.control.loop import Frame, proposal
from desktop.control.model import ProviderError, VisionModel


def sample(width, height, side):
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (width, height), "#e9edf0")
    draw = ImageDraw.Draw(image)
    radius = height // 14
    for column in range(3):
        x, y = width*(1+2*column)//6, height*2//5
        box = (x-radius, y-radius, x+radius, y+radius)
        if column == side:
            draw.ellipse(box, fill="#d52832")
        else:
            draw.rectangle(box, fill="#264c89")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return Frame(buf.getvalue(), width, height, 0, time.monotonic())


def measure(model):
    # Only the independent scorer knows the layout. Never send the answer or score.
    goal = "单击红色圆形中心。如果没有红色圆形，请用 ask 请求澄清。"
    passed = True
    for width, height, side in ((960,540,0), (1920,1080,2), (960,540,None)):
        frame = sample(width, height, side)
        action = proposal(model(goal, frame, ()), frame)
        if side is None:
            hit = action["action"] == "ask"
        else:
            dx = action.get("x", -1) - width*(1+2*side)//6
            dy = action.get("y", -1) - height*2//5
            hit = action["action"] == "click" and dx*dx + dy*dy <= (height//14)**2
        passed &= hit
        print(json.dumps(dict(width=width, height=height, targetPresent=side is not None,
                              action=action["action"], passed=hit, requestedModel=model.model,
                              reportedModelRelation=model.reported_model_relation, **model.metrics)))
    return passed


def main(argv=None):
    parser = argparse.ArgumentParser(description="仅发送三幅合成图至 DeepSeek，产生 API 费用，不采集桌面或执行动作")
    parser.add_argument("--send-synthetic", required=True, action="store_true")
    parser.add_argument("--effort", choices=("none","low","high","max"), default="none")
    args = parser.parse_args(argv)
    token = os.getenv("DEEPSEEK_API_KEY")
    if not token:
        parser.error("缺少 DEEPSEEK_API_KEY，未发送请求")
    try:
        model = VisionModel(provider="deepseek", token=token, effort=args.effort)
        print("api.deepseek.com", model.model, model.effort)
        return 0 if measure(model) else 1
    except ProviderError as exc:
        print(f"HTTP {exc.status}，停止测试", file=sys.stderr)
    except Exception as exc:
        print("未完成测试", type(exc).__name__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
