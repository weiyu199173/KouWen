"""Local CLI entry regression. Synthetic PNGs, model, Tk widgets, lease and device doubles."""
from contextlib import ExitStack, redirect_stdout
from io import BytesIO, StringIO
import json
import time
import unittest
from unittest.mock import Mock, patch

from PIL import Image
from . import cli
from .loop import Frame

ALLOW = "允许这一步"
REVISE = "打断并改口"
START = "同意发送并开始新目标"
STOP = "关闭并停止"
VERIFY = "我已核实目标达成"
SCOPE_A = "把虚构摘要里的光标右移"
SCOPE_B = "核对合成课表的颜色"


def png(color):
    out = BytesIO()
    Image.new("RGB", (20, 20), color).save(out, format="PNG")
    return out.getvalue()


def choice(kind, **extra):
    return json.dumps(dict(action=kind, evidence="visible", expected="visible change", **extra))


class Screen:
    def review_target_is_current(self, frame):
        return True

    def __init__(self, *, stale_at=None, same=False):
        self.stale_at = stale_at
        self.same = same
        self.frames, self.applied = [], []

    def capture(self):
        n = len(self.frames)
        pixels = png((0, 50, 0 if self.same else min(n, 3)))
        stamp = time.monotonic() - (31 if n == self.stale_at else 0)
        self.frame = Frame(pixels, 20, 20, 101 if n < 2 else 102, stamp)
        self.frames.append(self.frame)
        return self.frame

    def apply(self, frame, action, stopped):
        assert frame is self.frame and not stopped()
        self.applied.append((frame, action, stopped))
        return True

    def close(self):
        pass


class Windows:
    """Run the production button callbacks in order. Never open a display."""
    def __init__(self, plans, screen):
        self.screen = screen
        self.plans = iter(plans)
        self.old = []
        self.seen = []

    def root(self):
        widget = Mock()
        buttons, labels, entry = {}, [], Mock()
        entry.get.return_value = ""
        opt = Mock()
        opt.get.return_value = False
        widget.winfo_screenwidth.return_value = 800
        widget.winfo_screenheight.return_value = 600
        widget.bind.side_effect = lambda name, fn: buttons.update({name: fn})
        widget.protocol.side_effect = widget.bind.side_effect
        widget.after.side_effect = lambda ms, fn: buttons.update({"timeout": fn})
        def enter():
            plan = next(self.plans)
            self.seen.append((dict(buttons), list(labels), entry.get.return_value,
                              opt.get.return_value))
            for event in plan:
                if event == "already revoked":
                    assert self.screen.applied[-1][2]()
                elif event == "late approval":
                    self.old[-1][ALLOW]()
                elif type(event) is tuple:
                    entry.get.return_value, opt.get.return_value = event
                else:
                    buttons[event]()
            self.old.append(buttons)
        widget.mainloop.side_effect = enter
        self.current = (buttons, labels, entry, opt)
        return widget

    def patch(self, stack):
        stack.enter_context(patch("tkinter.Tk", side_effect=self.root))
        def button(w, text, command):
            self.current[0][text] = command
            return Mock()
        def label(w, **kw):
            self.current[1].append(kw.get("text"))
            return Mock()
        for name, factory in dict(Button=button, Label=label,
                                  Entry=lambda *a, **k:self.current[2],
                                  BooleanVar=lambda *a, **k:self.current[3],
                                  Checkbutton=lambda *a, **k:Mock()).items():
            stack.enter_context(patch("tkinter."+name, side_effect=factory))
        stack.enter_context(patch("PIL.ImageTk.PhotoImage", return_value=object()))


class RevisionCLI(unittest.TestCase):
    def drive(self, goal, answers, plans, steps=6, allow=True, screen=None):
        screen = Screen() if screen is None else screen
        ui = Windows(plans, screen)
        called = []
        model = Mock()
        model.metrics = {}
        def decide(g, f, history):
            called.append((g, f, history))
            return answers[len(called)-1]
        model.side_effect = decide
        out = StringIO()
        with ExitStack() as s:
            ui.patch(s)
            s.enter_context(patch.object(cli, "X11", return_value=screen))
            s.enter_context(patch.object(cli, "VisionModel", return_value=model))
            s.enter_context(patch.object(cli.socket, "socket"))
            s.enter_context(patch.dict(cli.os.environ, {"DISPLAY": ":42"}))
            s.enter_context(patch("builtins.input", return_value=goal))
            s.enter_context(patch.object(cli.time, "sleep"))
            s.enter_context(redirect_stdout(out))
            args = ["--local-port","1234","--model","fixture","--send-screen","--steps",str(steps)]
            code = cli.main(args + (["--allow-input"] if allow else []))
        self.assertEqual(next(ui.plans, None), None)
        status = out.getvalue().splitlines()[-1].split()[-1]
        self.assertEqual(code, 0 if status == "user_verified" else 1)
        return status, called, screen, ui

    def test_offset_click_shows_prior_submission_without_claiming_success(self):
        status, calls, screen, ui = self.drive(SCOPE_A,
            [choice("click", x=4, y=8), choice("click", x=5, y=8)],
            [[ALLOW], [STOP]], screen=Screen())
        self.assertEqual((status, len(calls), len(screen.applied)), ("stopped", 2, 1))
        self.assertTrue(any("上次点击 (4, 8) 的结果未核实" in label for label in ui.seen[1][1] if label))

    def test_old_proposal_never_dispatched_new_frame_and_history_isolated(self):
        key = choice("key", key="Right")
        tap = choice("click", x=4, y=8)
        withheld = choice("click", x=19, y=16)
        for a, b, first, second in ((SCOPE_A, SCOPE_B, key, tap), (SCOPE_B, SCOPE_A, tap, key)):
            with self.subTest(a=a):
                status, calls, screen, ui = self.drive(a, [first, withheld, second, choice("done")],
                    [[ALLOW], [REVISE, "already revoked", ALLOW], ["already revoked", "late approval", (b, True), START],
                     [ALLOW], [VERIFY]])
                self.assertEqual(status, "user_verified")
                self.assertEqual([c[0] for c in calls], [a,a,b,b])
                self.assertEqual(calls[1][2][0]["submitted"], json.loads(first))
                self.assertEqual(calls[2][2], ())
                self.assertIs(calls[2][1], screen.frames[2])
                self.assertIsNot(calls[1][1], calls[2][1])
                self.assertNotEqual(calls[1][1].png, calls[2][1].png)
                self.assertNotEqual(calls[1][1].focus, calls[2][1].focus)
                self.assertEqual(ui.seen[2][2:], ("",False))
                self.assertIn("当前目标  " + b, ui.seen[3][1])
                self.assertEqual([step for _,step,_ in screen.applied], [json.loads(first),json.loads(second)])
                self.assertTrue(all(revoked() for _,_,revoked in screen.applied))

    def test_cancel_at_replacement_is_terminal_even_with_delayed_click(self):
        for cancel in ("停止","<Escape>","WM_DELETE_WINDOW","timeout"):
            with self.subTest(cancel=cancel):
                status, calls, screen, _ = self.drive(SCOPE_A, [choice("click", x=4, y=8)],
                    [[REVISE], ["late approval",(SCOPE_B,True),cancel,START]])
                self.assertEqual((status,len(calls),len(screen.frames),len(screen.applied)),
                                 ("stopped",1,1,0))

    def test_default_preview_does_not_inherit_input(self):
        for old in ("ask","done","click"):
            decision = choice(old, **({"x":1,"y":2} if old == "click" else {}))
            status, calls, screen, ui = self.drive(SCOPE_A,[decision,choice("click",x=1,y=2)],
                [[REVISE],[(SCOPE_B,False),START],[STOP]])
            self.assertEqual((status,len(calls),len(screen.applied)),("stopped",2,0))
            self.assertNotIn(ALLOW, ui.seen[2][0])

    def test_revision_editor_error_retires_even_a_submitted_goal(self):
        for exc in (KeyboardInterrupt, RuntimeError):
            with self.subTest(exc=exc):
                window = Mock()
                buttons = {}
                def button(*_, text, command):
                    buttons[text] = command
                    return Mock()
                def dispatch():
                    buttons[START]()
                    window.report_callback_exception(exc, exc(), None)
                    buttons[START]()
                window.mainloop.side_effect = dispatch
                with patch("tkinter.Tk", return_value=window), patch("tkinter.Button", side_effect=button), \
                     patch("tkinter.Entry") as entry, patch("tkinter.Label"), patch("tkinter.BooleanVar"), \
                     patch("tkinter.Checkbutton"):
                    entry.return_value.get.return_value = "new goal"
                    with self.assertRaises(exc):
                        cli.replacement("local", True)
                window.destroy.assert_called_once()

    def test_stop_on_old_proposal_never_opens_revision(self):
        for decision in (choice("key",key="Tab"),choice("ask")):
            events = [STOP,REVISE] if json.loads(decision)["action"] == "ask" else [STOP,REVISE,ALLOW]
            status, calls, screen, _ = self.drive(SCOPE_A,[decision],[events])
            self.assertEqual((status,len(calls),len(screen.applied)),("stopped",1,0))

    def test_revisions_cannot_extend_budget(self):
        status, calls, screen, _ = self.drive(SCOPE_A,[choice("click",x=1,y=2),choice("ask")],
            [[REVISE],[(SCOPE_B,True),START],[REVISE]],steps=2)
        self.assertEqual((status,len(calls),len(screen.applied)),("limit",2,0))

    def test_read_only_ceiling(self):
        status, calls, screen, ui = self.drive(SCOPE_A,[choice("ask"),choice("click",x=1,y=2)],
            [[REVISE],[(SCOPE_B,True),START],[STOP]],allow=False)
        self.assertEqual((status,len(calls),len(screen.applied)),("stopped",2,0))
        self.assertNotIn(ALLOW, ui.seen[2][0])
        self.assertEqual([g for g,_,_ in calls],[SCOPE_A,SCOPE_B])

    def test_blank_replacement_stops_immediately(self):
        for blank in (""," \t "):
            status, calls, screen, _ = self.drive(SCOPE_A,[choice("key",key="Tab")],
                [[REVISE],[(blank,True),START,(SCOPE_B,True),START]])
            self.assertEqual((status,len(calls),len(screen.frames),len(screen.applied)),
                             ("stopped",1,1,0))

    def test_expired_new_frame_never_sent_or_dispatched(self):
        screen = Screen(stale_at=1)
        status, calls, screen, _ = self.drive(SCOPE_B,[choice("click",x=2,y=1)],
            [[REVISE],[(SCOPE_A,True),START]],screen=screen)
        self.assertEqual((status,len(calls),len(screen.frames),len(screen.applied)),
                         ("stale",1,2,0))

    def test_new_goal_requires_a_distinct_capture_even_if_pixels_and_focus_match(self):
        answer = choice("ask")
        status, calls, screen, _ = self.drive(SCOPE_A, [answer, answer],
            [[REVISE], [(SCOPE_B, False), START], [STOP]], screen=Screen(same=True))
        self.assertEqual((status, len(screen.frames), len(screen.applied)), ("stopped", 2, 0))
        self.assertEqual([goal for goal, _, _ in calls], [SCOPE_A, SCOPE_B])
        old, new = [frame for _, frame, _ in calls]
        self.assertIs(old, screen.frames[0])
        self.assertIs(new, screen.frames[1])
        self.assertTrue(old.matches(new))
        self.assertIsNot(old, new)

    def test_unknown_prior_submission_does_not_start_a_new_goal(self):
        status, calls, screen, _ = self.drive(SCOPE_B,[choice("click",x=2,y=1)],
            [[ALLOW]],screen=Screen(same=True))
        self.assertEqual((status,len(calls),len(screen.frames),len(screen.applied)),
                         ("unverified",1,2,1))
