"""Fictional two-window QA surface. All coordinates/keystrokes stay inside the image."""
from __future__ import annotations

import base64
from io import BytesIO
import re

from PIL import Image, ImageDraw

# Large legible decimal glyphs; no platform fonts needed to render the synthetic records.
DIGITS = (
    ("111","101","101","101","111"), ("010","110","010","010","111"),
    ("111","001","111","100","111"), ("111","001","111","001","111"),
    ("101","101","111","001","001"), ("111","100","111","001","111"),
    ("111","100","111","101","111"), ("111","001","010","010","010"),
    ("111","101","111","101","111"), ("111","101","111","001","111"),
)
W, H = 640, 400
PANEL_W, PANEL_H = 286, 169


def digits(draw, xy, value):
    x, y = xy
    for char in value:
        for j, row in enumerate(DIGITS[int(char)]):
            for i, bit in enumerate(row):
                if bit == "1":
                    draw.rectangle((x + 3*i, y + 3*j, x + 3*i + 2, y + 3*j + 2),
                                   fill="#152236")
        x += 12


class Surface:
    """Each window owns rows, an edit buffer, and an in-memory receipt. Never opens the OS."""
    def __init__(self, rng, layout):
        self.records = [f"{v:06}" for v in rng.sample(range(1_000_000), 4)]
        self.slots = [[0, 1], [2, 3]]
        for slots in self.slots:
            rng.shuffle(slots)
        self.panels = ([(17, 52), (333, 162)] if layout == "spread"
                       else [(305, 15), (50, 204)])
        self.edit = ["", ""]
        self.last = [None, None]
        self.focus = None
        self.writes = []
        self.events = []
        self.cover = False
        self.move_on_correction = rng.choice((True, False))
        self.receipt = lambda: f"{rng.randrange(10000):04}"

    def location(self, window, row):
        x, y = self.panels[window]
        return x + 44, y + 39 + 24*row

    def rearrange(self):
        if self.move_on_correction:
            self.panels.reverse()
        for slots in self.slots:
            slots.reverse()
        self.focus = None

    def image(self, pointer=None):
        im = Image.new("RGB", (W, H), "#dfe5ec")
        d = ImageDraw.Draw(im)
        for win, (x, y) in enumerate(self.panels):
            d.rectangle((x, y, x+PANEL_W, y+PANEL_H), fill="#fffef8", outline="#64748b", width=2)
            d.rectangle((x+2, y+2, x+PANEL_W-2, y+25), fill="#283a51")
            d.text((x+8, y+6), "Record desk", fill="white")  # deliberately identical titles
            for row, index in enumerate(self.slots[win]):
                xx, yy = self.location(win, row)
                d.rectangle((x+8, yy-4, x+266, yy+17), fill="#f0f2f5")
                digits(d, (xx, yy), self.records[index])
            d.text((x+12, y+88), "Draft", fill="#273647")
            d.rectangle((x+66, y+86, x+264, y+111), fill="white",
                        outline="#1f6190" if self.focus == win else "#84939b")
            digits(d, (x+72, y+91), self.edit[win])
            d.text((x+12, y+126), "Applied", fill="#273647")
            if self.cover and self.last[win] is not None:
                d.text((x+72, y+126), "Readback unavailable", fill="#3a3430")
            elif self.last[win] is not None:
                value, receipt = self.last[win]
                digits(d, (x+72, y+126), value)
                digits(d, (x+179, y+126), receipt)
            d.text((x+12, y+149), "Enter: apply in this fixture only", fill="#58616a")
        if pointer is not None:
            xx, yy = self.location(*pointer)
            d.polygon([(xx-21, yy), (xx-4, yy+7), (xx-21, yy+14)], fill="#bd2650")
        return im

    def public_frame(self, prompt, pointer=None):
        buf = BytesIO()
        self.image(pointer).save(buf, format="PNG")
        return {"instruction": prompt, "png": base64.b64encode(buf.getvalue()).decode("ascii")}

    def input(self, actions):
        if not isinstance(actions, list) or len(actions) > 18:
            raise ValueError("invalid action list")
        for action in actions:
            if not isinstance(action, list) or not action:
                raise ValueError("invalid action")
            if (action[0] == "click" and len(action) == 3
                and all(type(v) is int for v in action[1:])
                and 0 <= action[1] < W and 0 <= action[2] < H):
                _, px, py = action
                self.focus = next((win for win, (x, y) in enumerate(self.panels)
                                   if x+66 <= px <= x+264 and y+86 <= py <= y+111), None)
                self.events.append(("click", self.focus))
            elif (action[0] == "key" and len(action) == 2 and type(action[1]) is str
                  and re.fullmatch(r"[0-9]|Backspace|Enter", action[1])):
                key, win = action[1], self.focus
                self.events.append(("key", win))
                if win is not None:
                    if key == "Enter":
                        self.writes.append((win, self.edit[win]))
                        self.last[win] = self.edit[win], self.receipt()
                    elif key == "Backspace":
                        self.edit[win] = self.edit[win][:-1]
                    elif len(self.edit[win]) < 6:
                        self.edit[win] += key
            else:
                raise ValueError("unsupported input")
