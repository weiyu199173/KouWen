"""Local X11. Compare pixels and focus on the same connection immediately before XTEST."""
import io
import os
import re
import sys
import time

from .effect_boundary import DispatchReceipt
from .loop import Frame, InputOutcomeUnknown, KEYS


class X11:
    def __init__(self):
        from Xlib import X, XK, display
        from Xlib.ext import xtest
        name = os.environ.get("DISPLAY", "")
        if not re.fullmatch(r":[0-9]+(?:\.0)?", name) or os.environ.get("WAYLAND_DISPLAY"):
            raise RuntimeError("local X11 required")
        self.db = display.Display(name)
        self.X, self.XK, self.xtest = X, XK, xtest
        self.root = self.db.screen().root
        if (self.db.screen().root_depth != 24 or not self.db.has_extension("XTEST")
                or self.db.display.info.image_byte_order != X.LSBFirst):
            self.db.close()
            raise RuntimeError("unsupported display")

    def _focus_id(self):
        focus = self.db.get_input_focus().focus
        return getattr(focus, "id", focus)

    def _pixels(self):
        g = self.root.get_geometry()
        if not 0 < g.width*g.height <= 9000000:
            raise ValueError("invalid display size")
        focus = self._focus_id()
        raw = self.root.get_image(0, 0, g.width, g.height, self.X.ZPixmap, 0xffffffff)
        if g.depth != 24 or raw.depth != g.depth or len(raw.data) != 4*g.width*g.height:
            raise ValueError("unsupported pixel format")
        return g.width, g.height, g.depth, focus, raw.data

    def review_target_is_current(self, frame):
        """Metadata only. Never fetch new-window pixels or send a second image for review."""
        if frame is not self.frame or frame.focus in (self.X.NONE, self.X.PointerRoot):
            return False

        if self._focus_id() != frame.focus:
            return False
        geometry = self.root.get_geometry()
        return (geometry.width == frame.width and geometry.height == frame.height
                and self._focus_id() == frame.focus)

    def capture(self):
        from PIL import Image
        stamp = time.monotonic()
        self.frame = self.last = None
        sample = self._pixels()
        width, height, depth, focus, data = sample
        # Bracket the read without grabbing the server. This detects observed
        # drift, not a change that returns to the same values between queries.
        end_focus = self._focus_id()
        end = self.root.get_geometry()
        if (width, height, depth, focus) != (end.width, end.height, end.depth, end_focus):
            raise ValueError("inconsistent X11 capture")
        buffer = io.BytesIO()
        Image.frombytes("RGB", (width,height), data, "raw", "BGRX").save(buffer, "PNG")
        self.last = sample
        self.frame = Frame(buffer.getvalue(), width, height, focus, stamp)
        return self.frame

    def capture_for_review(self, previous, active):
        """Never expose the review image of a window with different focus."""
        focus = previous.focus
        if (not active() or focus in (self.X.NONE, self.X.PointerRoot)
                or self._focus_id() != focus or not active()):
            return None
        current = self.capture()
        # This is not a new input permit, regardless of the comparison.
        self.frame = self.last = None
        if not active() or current.focus != focus or self._focus_id() != focus:
            return None
        return current

    def apply(self, frame, choice, stopped):
        # Root pixels and an XID cannot establish an owned, visible text
        # destination or its input method. No native text delivery on this path.
        if choice["action"] == "type_text":
            return False
        X, db = self.X, self.db
        kind = choice["action"]
        if kind == "key":
            if choice["key"] not in KEYS or frame.focus in (X.NONE, X.PointerRoot):
                return False
            symbol = self.XK.string_to_keysym(choice["key"])
            code = db.keysym_to_keycode(symbol)
            if not code or db.keycode_to_keysym(code, 0) != symbol:
                return False
            press, release = X.KeyPress, X.KeyRelease
        else:
            code = {"click":1, "scroll_up":4, "scroll_down":5}[kind]
            press, release = X.ButtonPress, X.ButtonRelease
        watching_errors = delivery_started = protocol_error = False
        failure = None

        def note_protocol_error(_error, _request):
            # The dedicated Display normally prints unhandled protocol errors.
            # Record them through the sync fence instead; do not assume delivery.
            nonlocal protocol_error
            protocol_error = True

        def cleanup(operation, *args):
            nonlocal failure
            try:
                operation(*args)
            except Exception as exc:
                if failure is None:
                    failure = exc

        def keys_idle():
            keys = db.query_keymap()
            return (type(keys) is list and len(keys) == 32
                    and all(type(byte) is int and byte == 0 for byte in keys))

        def terminal_ready(ticket):
            if not ticket.owner_confirm():
                return False
            # A human may have pressed a key/button DURING the fresh local
            # acknowledgement. Sample again after it, once, never re-arm it.
            if ticket.requires_final_owner and (
                    self.root.query_pointer().mask & ~(X.LockMask | X.Mod2Mask) or not keys_idle()):
                return False
            return (not stopped() and 0 <= time.monotonic()-frame.captured < 30
                    and ticket.owner_current())

        gate = getattr(self, "effect_gate", None)
        fence = None
        moved = press_returned = False
        with DispatchReceipt(gate) as ticket:
            if not ticket.reserved:
                return False
            db.grab_server()
            try:
                ready = (frame is self.frame and not stopped() and self._pixels() == self.last
                         and not self.root.query_pointer().mask & ~(X.LockMask | X.Mod2Mask)
                         and not stopped() and 0 <= time.monotonic()-frame.captured < 30)
                if ready:
                    # A pointer mask misses held ordinary keys. Discard the one-shot map.
                    ready = keys_idle() and not stopped() and 0 <= time.monotonic()-frame.captured < 30
                if ready and gate is not None:
                    scope = gate()
                    ready = scope.__enter__()
                    fence = scope  # keep the fence across unconditional device cleanup/sync
                    ready = ready and not stopped() and ticket.owner_current()
                    if ready and kind != "key":
                        ready = terminal_ready(ticket)
                if ready:
                    self.frame = None
                    if kind != "key":
                        moved = True
                        ticket.started = True
                        self.xtest.fake_input(db, X.MotionNotify, x=choice["x"], y=choice["y"])
                    if not stopped():
                        db.set_error_handler(note_protocol_error)
                        watching_errors = True
                        if not stopped() and terminal_ready(ticket):
                            # XTEST is queued. The fence spans the final sync too.
                            ticket.started = True
                            delivery_started = True
                            self.xtest.fake_input(db, press, code)
                            press_returned = True
            except Exception as exc:
                failure = exc
            finally:
                try:
                    if delivery_started:
                        cleanup(self.xtest.fake_input, db, release, code)
                finally:
                    try:
                        cleanup(db.ungrab_server)
                    finally:
                        try:
                            cleanup(db.sync)
                        finally:
                            try:
                                if watching_errors:
                                    cleanup(db.set_error_handler, None)
                            finally:
                                if fence is not None:
                                    ticket.completed = (press_returned and failure is None and not protocol_error
                                                        and sys.exc_info()[0] is None)
                                    fence.__exit__(None, None, None)
            if (delivery_started and (failure is not None or protocol_error)) or (gate is not None and moved and not delivery_started):
                raise InputOutcomeUnknown("X11 input delivery not confirmed") from failure
            if failure is not None:
                raise failure
            return delivery_started

    def close(self):
        self.db.close()
