"""Local pixel check for the three built-in review samples only. No model or network."""
from base64 import b64decode
from io import BytesIO
import json
import time

from desktop.grounding.vision_review import VisionProvider


def local_pixel_provider():
    from PIL import Image

    def complete(take, deadline):
        if time.monotonic() >= deadline:
            return None
        raw = take()
        if raw is None:
            return None
        url = json.loads(raw)["content"][1]["image_url"]["url"]
        prefix = "data:image/png;base64,"
        if not url.startswith(prefix):
            return None
        with Image.open(BytesIO(b64decode(url[len(prefix):], validate=True)), formats=["PNG"]) as image:
            if image.size != (320, 112) or image.mode != "RGB":
                return None
            hits = [side for side, x in (("left", 86), ("right", 234))
                    if image.getpixel((x, 56)) == (255, 197, 44)]
        if time.monotonic() >= deadline:
            return None
        if len(hits) == 1:
            decision = dict(kind="candidate", candidate=hits[0], reason="visible")
        else:
            decision = dict(kind="wait", candidate=None, reason="ambiguous" if hits else "not_visible")
        return json.dumps(decision).encode("ascii")

    return VisionProvider("本机固定像素检测（仅合成图，无模型、无网络）", complete)
