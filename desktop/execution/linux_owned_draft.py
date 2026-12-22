"""One explicitly approved unsaved numeric draft in the repository's private X11 fixture."""
import os
import re
import select
import subprocess
import sys
import time

from .calculator import Halted, Unsupported, Unverified, _LOCK

APP = "X11OwnedDraft"
EVIDENCE = "owned-x11-pixel-readback"
DIGITS = re.compile(r"[0-9]{4,12}")
TITLE = (35, 235, 485, 295)
FIELD = (45, 310, 1235, 374)
BOUNDS = (15, 230, 1250, 180)


def execute_owned_x11_draft(text, *, approved=False, cancelled=lambda: False, on_event=lambda _: None):
    return _run(text, approved, cancelled, on_event, _PrivateDraft)


def _run(text, approved, cancelled, emit, make):
    r = {"app": APP, "status": "unverified", "submittedCount": 0, "sent": False,
         "openSubmitted": False, "launched": False, "freshEmptyVerified": False,
         "stopRequested": False, "stopConfirmed": False, "releaseConfirmed": True}
    if approved is not True:
        return {**r, "status": "denied"}
    if type(text) is not str or not DIGITS.fullmatch(text):
        return {**r, "status": "invalid"}
    if not _LOCK.acquire(blocking=False):
        return {**r, "status": "busy"}

    fixture = None
    matched = False
    def check():
        if cancelled():
            r["stopRequested"] = True
            raise Halted()

    def mark():
        check()
        if r["sent"]:
            raise Unverified()
        r.update(submittedCount=1, sent=True)

    try:
        check()
        fixture = make()
        fixture.open(check, lambda: r.update(openSubmitted=True))
        r["launched"] = True
        emit({"stage": "opened", "app": APP})
        check()
        if fixture.read(check) != "":
            raise Unverified()
        r["freshEmptyVerified"] = True
        emit({"stage": "target", "app": APP, "control": "draft"})
        fixture.write(text, check, mark)
        if not r["sent"]:
            raise Unverified()
        emit({"stage": "invoked", "app": APP, "control": "draft"})
        check()
        matched = fixture.read(check) == text
        check()
        if matched:
            emit({"stage": "readback", "app": APP, "control": "draft"})
    except Halted:
        r["stopRequested"] = True
    except Unsupported:
        if not r["sent"]:
            r["status"] = "unavailable"
    except Exception:
        # No OCR, subprocess or window strings are surfaced in a receipt.
        matched = False
    finally:
        try:
            if fixture is not None:
                r["releaseConfirmed"] = fixture.close() is True
        except Exception:
            r["releaseConfirmed"] = False
        finally:
            _LOCK.release()

    try:
        check()
    except Halted:
        pass
    except Exception:
        matched = False
    if not r["releaseConfirmed"]:
        r["status"] = "unverified"
    elif r["stopRequested"]:
        r.update(status="stopped", stopConfirmed=True)
    elif matched:
        r.update(status="verified", evidence=EVIDENCE, length=len(text))
    return r


class _PrivateDraft:
    def __init__(self):
        self.server = self.child = None
        self.paired_release = True

    def open(self, check, mark_open):
        from desktop.qa.private_fixture_x11 import require_private_xvfb
        try:
            self.scope = require_private_xvfb()
            from Xlib import X, display
            from Xlib.ext import xtest
        except (ImportError, RuntimeError):
            raise Unsupported() from None
        check()
        self.X, self.xtest = X, xtest
        self.server = display.Display(self.scope.name)
        if not self.server.has_extension("XTEST"):
            raise Unsupported()
        self.root = self.server.screen().root
        before = {child.id for child in self.root.query_tree().children}
        check()
        child_env = self.scope.child_env()
        check()
        mark_open()
        self.child = subprocess.Popen(
            [sys.executable, "-B", "-m", "desktop.execution.linux_owned_draft", "--owned-fixture-child"],
            env=child_env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        until = time.monotonic() + 4
        while time.monotonic() < until and self.child.poll() is None:
            check()
            if select.select([self.child.stdout], [], [], .05)[0]:
                claim = os.read(self.child.stdout.fileno(), 24)
                if not re.fullmatch(rb"[1-9][0-9]{0,9}\n", claim):
                    raise Unverified()
                self.window = self._top_level(int(claim))
                if self.window in before:
                    raise Unverified()
                break
        else:
            raise Unverified()
        self._guard(check, focus=False)
        if self._picture() != ("DRAFT READY", ""):
            raise Unverified()
        self._guard(check, focus=False)
        x, y = 640, 342  # Center of the fixture's sole editable field.
        self.server.grab_server()
        try:
            self._guard(check, focus=False)
            self.xtest.fake_input(self.server, self.X.MotionNotify, x=x, y=y)
            self._send_pair(self.X.ButtonPress, self.X.ButtonRelease, 1)
        finally:
            self.server.ungrab_server()
            self.server.sync()
        # One small wait for the independent Tk process to handle its own click.
        time.sleep(.07)
        self.focus = self._focus_id()
        if self.focus is None:
            raise Unverified()
        check()

    def _top_level(self, xid):
        node = self.server.create_resource_object("window", xid)
        for _ in range(8):
            parent = node.query_tree().parent
            if getattr(parent, "id", None) == self.root.id:
                return node.id
            if getattr(parent, "id", None) is None or node.id == parent.id:
                break
            node = parent
        raise Unverified()

    def _focus_id(self):
        current = getattr(self.server.get_input_focus().focus, "id", None)
        return current if current is not None and self._top_level(current) == self.window else None

    def _guard(self, check, *, focus=True):
        check()
        if self.child.poll() is not None:
            raise Unverified()
        node = self.server.create_resource_object("window", self.window)
        geometry = node.get_geometry()
        origin = self.root.translate_coords(node, 0, 0)
        if (not origin.same_screen or geometry.root.id != self.root.id or geometry.border_width != 0
                or (origin.x, origin.y, geometry.width, geometry.height) != BOUNDS):
            raise Unverified()
        for x, y, right, bottom in (TITLE, FIELD):
            hit = self.root.translate_coords(self.root, (x+right)//2, (y+bottom)//2)
            if not hit.same_screen or getattr(hit.child, "id", None) != self.window:
                raise Unverified()
        if focus and self._focus_id() != self.focus:
            raise Unverified()
        check()

    def _picture(self):
        from desktop.screen_watch import recognize
        left, top, right, bottom = TITLE[0], TITLE[1], FIELD[2], FIELD[3]
        frame = self.scope.grab((left, top, right, bottom)).convert("L")
        def crop(box):
            x, y, r, b = box
            return frame.crop((x-left, y-top, r-left, b-top))
        field = crop(FIELD)
        field = field.resize((field.width*2, field.height*2)).point(lambda x: 255 if x > 220 else 0)
        return recognize(crop(TITLE)).strip(), recognize(field).strip("\r\n\f")

    def read(self, check):
        self._guard(check)
        title, value = self._picture()
        self._guard(check)
        if title != "DRAFT INPUT":
            raise Unverified()
        return value

    def write(self, text, check, mark):
        from Xlib import XK
        # Only this already-attested private Xvfb; never lock a user's desktop.
        # Do not hold the private server while capturing pixels, doing OCR, or waiting.
        for i, digit in enumerate(text):
            key = self.server.keysym_to_keycode(XK.string_to_keysym(digit))
            if not key:
                raise Unverified()
            check()
            self.server.grab_server()
            try:
                self._guard(check)
                if not i:
                    mark()
                self._send_pair(self.X.KeyPress, self.X.KeyRelease, key)
            finally:
                self.server.ungrab_server()
                self.server.sync()
        time.sleep(.07)
        check()

    def _send_pair(self, press, release, code):
        self.paired_release = False
        try:
            self.xtest.fake_input(self.server, press, code)
        finally:
            self.xtest.fake_input(self.server, release, code)
            self.server.sync()
            self.paired_release = True

    def close(self):
        # No application changes, saves or closes outside this dedicated child.
        released = True
        try:
            if self.child is not None:
                if self.child.poll() is None:
                    self.child.terminate()
                try:
                    self.child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.child.kill()  # Only the exact subprocess created by open().
                    self.child.wait(timeout=1)
        except (OSError, subprocess.TimeoutExpired):
            released = False
        finally:
            if self.child is not None and self.child.stdout is not None:
                self.child.stdout.close()
            if self.server is not None:
                self.server.close()
        return released and self.paired_release


def _owned_fixture_child():
    """Owned scratch editor. Private pipe returns only its native window identity."""
    import tkinter as tk
    root = tk.Tk()
    root.title("Xukong owned draft fixture")
    root.geometry("1250x180+15+230")
    root.configure(bg="white")
    font = ("DejaVu Sans Mono", -30)
    title = tk.Label(root, text="DRAFT READY", bg="white", fg="black", font=font)
    title.place(x=20, y=5, width=450, height=60)
    entry = tk.Entry(root, bg="white", fg="black", bd=0, highlightthickness=0, insertwidth=0, font=font)
    entry.place(x=30, y=80, width=1190, height=64)
    def focus(_):
        entry.focus_force()
        title.configure(text="DRAFT INPUT")
    entry.bind("<Button-1>", focus)
    root.update()
    print(root.winfo_id(), flush=True)
    root.mainloop()


if __name__ == "__main__" and sys.argv[1:] == ["--owned-fixture-child"]:
    _owned_fixture_child()
