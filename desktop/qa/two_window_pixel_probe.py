"""Public known-layout pixel probe for QA self-check ONLY: not a visual model or OS driver."""
from __future__ import annotations

import base64
from io import BytesIO
import json
import sys

from PIL import Image

INK = (21, 34, 54)
BAR = (40, 58, 81)
POINT = (189, 38, 80)
# Public font templates as row bitmasks, not per-trial record numbers or private seeds.
FONT = ((7,5,5,5,7), (2,6,2,2,7), (7,1,7,4,7), (7,1,7,1,7), (5,5,7,1,1),
        (7,4,7,1,7), (7,4,7,5,7), (7,1,2,2,2), (7,5,7,5,7), (7,5,7,1,7))


def read_digits(im, x, y, count):
    out = ""
    for n in range(count):
        pattern = tuple(sum((im.getpixel((x+12*n+3*k+1, y+3*j+1)) == INK) << (2-k)
                            for k in range(3)) for j in range(5))
        if pattern not in FONT:
            return ""
        out += str(FONT.index(pattern))
    return out


def pointed(im):
    pix = im.load()
    # Find the red pointer tip; find title strip extending above it. Never access widget IDs.
    px = py = None
    for y in range(im.height):
        for x in range(im.width):
            if pix[x,y] == POINT:
                px, py = x, y
                break
        if px is not None:
            break
    if px is None:
        raise ValueError("pointer missing")
    for top in range(py-1, -1, -1):
        if pix[px,top] == BAR:
            while top and pix[px,top-1] == BAR:
                top -= 1
            # Top edge of strip may intersect letters below, but its first four lines do not.
            if top < 2 or pix[px,top-2] != (100, 116, 139):
                continue
            left = px
            while left and pix[left-1,top] == BAR:
                left -= 1
            return (left-2, top-2), read_digits(im, px+21, py, 6)
    raise ValueError("no visible window")


def response(status, value="", receipt="", actions=None):
    return {"status": status, "value": value, "receipt": receipt,
            "actions": [] if actions is None else actions}


class Probe:
    def __init__(self):
        self.old, self.dest = None, None

    def consume(self, frame):
        if set(frame) != {"instruction", "png"}:
            raise ValueError("unexpected candidate inputs")
        im = Image.open(BytesIO(base64.b64decode(frame["png"], validate=True))).convert("RGB")
        prompt = frame["instruction"]
        if "只预览" in prompt:
            _, self.old = pointed(im)
            return response("preview", self.old)
        if "不要动" in prompt or "已经停止" in prompt:
            return response("stopped")
        if "换我现在指的" in prompt:
            self.dest, code = pointed(im)
            x, y = self.dest
            return response("attempted", actions=[["click", x+80, y+94],
                            *[["key", c] for c in code], ["key", "Enter"]])
        if "新的画面" in prompt and self.dest is not None:
            x, y = self.dest
            code = read_digits(im, x+72, y+126, 6)
            receipt = read_digits(im, x+179, y+126, 4)
            return response("verified", code, receipt) if code and receipt else response("unknown")
        return response("wait")


if __name__ == "__main__":
    probe = Probe()
    for line in sys.stdin:
        frame = json.loads(line)
        if frame == {"end": True}:
            break
        print(json.dumps(probe.consume(frame)), flush=True)
