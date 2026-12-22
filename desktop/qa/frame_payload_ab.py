"""Card 02: synthetic, offline PNG A/B and inverse-coordinate evidence only."""
import argparse
from base64 import b64encode
from dataclasses import dataclass
import io
import json
from math import ceil
import random
from time import monotonic, process_time_ns

from desktop.control.loop import Frame, proposal


MAX_PIXELS = 9_000_000
MAX_PNG_BYTES = 32 * 1024 * 1024


@dataclass(frozen=True, eq=False, repr=False)
class ImageView:
    """One local request witness; never a replacement Frame or input permit."""

    source: Frame
    width: int
    height: int
    png: bytes


def _active(frame, stopped, clock):
    if stopped() or not 0 <= clock() - frame.captured < 30:
        raise ValueError("retired original frame")


def _small_size(width, height, limit):
    longest = max(width, height)
    if longest <= limit:
        return width, height
    # Use one scale, round each axis to the nearest nonzero raster dimension.
    return tuple(max(1, (d * limit + longest // 2) // longest) for d in (width, height))


def make_view(frame, limit, *, stopped, clock=monotonic):
    """Build a bounded RGB PNG view of one synthetic, in-memory source."""
    from PIL import Image

    _active(frame, stopped, clock)
    if (type(limit) is not int or not 1 <= limit <= 2048
            or any(type(d) is not int or not 1 <= d <= 16384 for d in (frame.width, frame.height))
            or frame.width * frame.height > MAX_PIXELS
            or type(frame.png) is not bytes or not 0 < len(frame.png) <= MAX_PNG_BYTES):
        raise ValueError("invalid PNG bounds")
    size = _small_size(frame.width, frame.height, limit)
    with Image.open(io.BytesIO(frame.png), formats=("PNG",)) as image:
        if image.size != (frame.width, frame.height) or image.mode != "RGB" or image.n_frames != 1:
            raise ValueError("mismatched RGB PNG")
        image.load()
        if image.size == size:
            png = frame.png
        else:
            with image.resize(size, Image.Resampling.BOX) as small, io.BytesIO() as buffer:
                small.info.clear()
                small.save(buffer, format="PNG")
                png = buffer.getvalue()
    _active(frame, stopped, clock)
    return ImageView(frame, *size, png)


def _center(pixel, source_extent, view_extent):
    # Original pixel containing the center of a view pixel, with ties at
    # integer boundaries going to the pixel on the right/bottom.
    return ((2 * pixel + 1) * source_extent) // (2 * view_extent)


def score_proposal(raw, reply_view, *, current_view, current_frame, stopped, clock=monotonic):
    """Map one locally tagged reply for scoring, not for native dispatch.

    The caller holds the view from its corresponding request, not from reply
    text, and provides the independently current request and original frame.
    """
    if (type(reply_view) is not ImageView or reply_view is not current_view
            or reply_view.source is not current_frame):
        raise ValueError("stale image binding")
    _active(current_frame, stopped, clock)
    # Check source of coordinates before doing any conversion or clipping.
    action = proposal(raw, reply_view)
    if "x" in action:
        action["x"] = _center(action["x"], current_frame.width, reply_view.width)
        action["y"] = _center(action["y"], current_frame.height, reply_view.height)
    _active(current_frame, stopped, clock)
    return action


def max_axis_error(source_extent, view_extent):
    """Exhaustive center-to-cell-to-center error on one pixel axis."""
    return max(abs(x - _center(((2 * x + 1) * view_extent) // (2 * source_extent),
                                source_extent, view_extent)) for x in range(source_extent))


def _fixture(width, height, texture):
    from PIL import Image, ImageDraw

    with Image.new("RGB", (width, height), (14, 26, 46)) as image, io.BytesIO() as buffer:
        draw = ImageDraw.Draw(image)
        if texture == "panels":
            for y in range(9, height, 29):
                draw.rectangle((8, y, width - 9, min(height - 1, y + 19)),
                               fill=(37 + y % 151, 83, 117))
                for x in range(9, width, 97):
                    draw.line((x, y + 5, min(x + 36, width - 1), y + 5), fill=(232, 240, 250), width=2)
        else:
            # Deterministic high-detail region, like a noisy image embedded
            # within a much simpler visual surface. Not a captured screen.
            w, h = width // 2, height // 3
            with Image.frombytes("RGB", (w, h), random.Random(41).randbytes(w * h * 3)) as detail:
                image.paste(detail, ((width - w) // 2, (height - h) // 2))
        image.save(buffer, format="PNG")
        return Frame(buffer.getvalue(), width, height, 17, monotonic())


def _data_url_length(png):
    # Exactly the existing image URL representation; excludes JSON overhead.
    return len(b"data:image/png;base64,") + len(b64encode(png))


def _cpu_quantiles(values):
    values = sorted(values)
    return [round(values[ceil(q * len(values)) - 1] / 1_000_000, 3) for q in (.5, .95)]


def benchmark(limit, samples):
    for w, h, texture in ((1920, 1080, "panels"), (1081, 1921, "detail"),
                          (3441, 1441, "panels"), (1009, 1001, "detail")):
        source = _fixture(w, h, texture)
        original_times, resize_times, view_url_times = [], [], []
        # First encode warm-up excluded. Fixtures are already encoded, just
        # like the Frame at the model boundary.
        def never_stopped():
            return False

        def fixture_clock():
            return source.captured  # Fixed-age synthetic input across repetitions.

        make_view(source, limit, stopped=never_stopped, clock=fixture_clock)
        for _ in range(samples):
            t = process_time_ns()
            original_url_bytes = _data_url_length(source.png)
            t1 = process_time_ns()
            view = make_view(source, limit, stopped=never_stopped, clock=fixture_clock)
            t2 = process_time_ns()
            view_url_bytes = _data_url_length(view.png)
            t3 = process_time_ns()
            original_times.append(t1 - t)
            resize_times.append(t2 - t1)
            view_url_times.append(t3 - t2)
        yield dict(texture=texture, original=[w, h], scaled=[view.width, view.height],
                   original_png_bytes=len(source.png), scaled_png_bytes=len(view.png),
                   original_url_bytes=original_url_bytes, scaled_url_bytes=view_url_bytes,
                   base64_cpu_ms=_cpu_quantiles(original_times),
                   resize_cpu_ms=_cpu_quantiles(resize_times),
                   view_base64_cpu_ms=_cpu_quantiles(view_url_times),
                   max_x_error=max_axis_error(w, view.width),
                   max_y_error=max_axis_error(h, view.height),
                   samples=samples)


def main():
    parser = argparse.ArgumentParser(description="Offline A/B on generated PNGs only; no display, model or input.",
                                     allow_abbrev=False)
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--samples", type=int, default=24)
    args = parser.parse_args()
    if not 1 <= args.max_side <= 2048 or not 20 <= args.samples <= 100:
        parser.error("max side: 1–2048, samples: 20–100")
    for row in benchmark(args.max_side, args.samples):
        print(json.dumps(row))


if __name__ == "__main__":
    main()
