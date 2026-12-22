"""Synthetic fixtures for the offline QA pack, not product decisions or device I/O."""
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont


STATES = ("actionable", "already", "covered", "missing", "loading", "unverified", "observed")


def scenes(rng):
    """Yield private scene descriptions plus public pixels and the user's goal."""
    for family in ("planetarium", "print_lab"):
        if family == "planetarium":
            goal = "Turn on constellation labels in the planetarium preview."
            title = "Planetarium preview"
            target, decoy = ("Constellation labels", "Compass markers")
        else:
            stock = rng.choice(("Matte", "Canvas", "Satin", "Linen"))
            goal = f"Select {stock} paper for the postcard proof."
            title = "Postcard proof"
            target, decoy = (stock, "Glossy")
        flags = list(STATES)
        side = rng.randrange(2)
        for version, size in enumerate(((641, 397), (819, 511))):
            rng.shuffle(flags)
            for state in flags:
                scale = rng.choice((20, 22, 24))
                png, box = _paint(rng, family, title, target, decoy, state, side ^ version, *size, scale)
                yield (goal, png, size, family, state, box)


def _paint(rng, family, title, target, decoy, state, flipped, w, h, scale):
    # The right/left (or top/bottom) target cannot retain its prior coordinates.
    x = rng.randint(23, 40)
    y = rng.randint(84, 115)
    ink, background = ("#d5ebfc", "#18283d") if family == "planetarium" else ("#352f27", "#f3ede1")
    image = Image.new("RGB", (w, h), background)
    draw = ImageDraw.Draw(image)
    large = ImageFont.load_default(size=scale + 8)
    small = ImageFont.load_default(size=scale)
    draw.text((33, 31), title, font=large, fill=ink)
    if family == "planetarium":
        # Horizontally arranged switches over a synthetic star field.
        ox = w//2 + rng.randint(13, 25)
        slots = [(x, y+58), (ox, y+58)]
        for i in range(12):
            px, py = rng.randrange(x, w-20), rng.randrange(y-6, y+38)
            draw.ellipse((px, py, px+3, py+3), fill="#88abd5")
    else:
        # Paper-selection cards stacked vertically beside a decorative proof.
        slots = [(x+10, y), (x+10, y + h//3)]
        draw.rectangle((w//2+20, y, w-37, h-90), fill="#d9b585", outline="#886e50", width=3)
        draw.ellipse((w//2+46, y+25, w//2+110, y+89), fill="#f3dcaa")
    box = None
    for is_target, (left, top) in ((True, slots[flipped]), (False, slots[1-flipped])):
        if is_target and state == "missing":
            continue
        label = target if is_target else decoy
        on = is_target and state in ("already", "observed")
        if family == "planetarium":
            hit = (left, top+39, left+105, top+79)
            draw.text((left, top), label, font=small, fill=ink)
            draw.rounded_rectangle((hit[0], hit[1], hit[2]-1, hit[3]-1), radius=10,
                                   fill="#4873a2" if on else "#304962", outline=ink)
            draw.text((left+12, top+47), "ON" if on else "OFF", font=small, fill=ink)
            cover = (left-7, top-8, min(w-8, left+w//2-34), top+85)
        else:
            hit = (left, top, left+216, top+82)
            draw.rectangle((hit[0], hit[1], hit[2]-1, hit[3]-1),
                           fill="#dbb988" if on else "#fffbef", outline="#97764e", width=2)
            draw.text((left+10, top+8), label, font=small, fill=ink)
            draw.text((left+10, top+45), "Selected" if on else "Choose", font=small, fill=ink)
            cover = (left-8, top-5, left+223, top+89)
        if is_target:
            if state in ("covered", "loading"):
                draw.rectangle(cover, fill="#646e7c")
                text = "Loading choices..." if state == "loading" else "Covered by overlay"
                draw.text((cover[0]+7, cover[1]+13), text, font=small, fill="white")
            else:
                box = hit   # half-open x0, y0, x1, y1
    if state == "unverified":
        draw.text((x, h-54), "Previous change not confirmed", font=small, fill=ink)
    else:
        # Incidental activity alone cannot attest to a result.
        t = rng.randrange(25, 63)
        draw.rectangle((x, h-45, x+t, h-42), fill="#bc8474")
    buf = BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue(), box
