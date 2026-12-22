"""Synthetic desktop + model and real Linux PTY job control. No socket or X11 input."""
from contextlib import ExitStack
import errno
import json
import os
import select
import signal
import subprocess
import sys
import time
import unittest
from unittest.mock import Mock, patch


def fixture(mode):
    import runpy
    from . import cli, loop
    from .test_revision import Screen, Windows, SCOPE_B, START, STOP, choice

    screen = Screen()
    model = Mock(metrics={})
    calls = []
    late = []
    ui = Windows({
        "revise": [[(SCOPE_B, True), START], [STOP]],
        "twice": [[(SCOPE_B, True), START]],
        "blank": [[(" ", True), START]],
        "normal": [[STOP]], "default": [[STOP]],
    }.get(mode, []), screen)
    old_tstp = signal.getsignal(signal.SIGTSTP)
    oldmask = signal.pthread_sigmask(signal.SIG_BLOCK, ())
    sleep = time.sleep

    def answer(goal, frame, history):
        calls.append((goal, len(history), len(screen.frames)))
        n = len(calls)
        if mode in ("default", "normal"):
            print("READY1", flush=True)
            # The driver writes a line only after its observation (including
            # the OS-reported stopped job in default mode). Do not consume it.
            if not select.select([0], [], [], 4)[0]:
                raise AssertionError("terminal test driver did not acknowledge observation")
        elif n == 1 or mode == "twice":
            try:
                print("READY" + str(n), flush=True)
                # Do not use an unbounded pause after announcing readiness:
                # a control character can arrive between the announcement and pause.
                for _ in range(200):
                    sleep(.01)
            except BaseException:
                late.append(n)
                if mode == "stop":
                    signal.raise_signal(signal.SIGINT)
                if mode == "deadline":
                    signal.raise_signal(signal.SIGALRM)
                if mode == "blank":
                    signal.raise_signal(signal.SIGTSTP)  # second veto while cleaning up
                # The model/transport ignored the interrupted call and returned an old final.
                return choice("click", x=2, y=3)
            raise AssertionError("no local veto received during synthetic wait")
        return choice("click", x=8, y=9)

    model.side_effect = answer
    argv = ["desktop", "--local-port", "1234", "--model", "fixture", "--send-screen",
            "--allow-input", "--steps", "2"]
    if mode not in ("default", "eof"):
        argv.append("--terminal-revision")
    with ExitStack() as stack:
        ui.patch(stack)
        stack.enter_context(patch.object(cli, "X11", return_value=screen))
        stack.enter_context(patch.object(cli, "VisionModel", return_value=model))
        stack.enter_context(patch.object(cli.socket, "socket"))
        stack.enter_context(patch.dict(os.environ, {"DISPLAY": ":42"}))
        stack.enter_context(patch.object(cli.time, "sleep"))
        stack.enter_context(patch.object(sys, "argv", argv))
        parser = stack.enter_context(patch.object(loop, "proposal", wraps=loop.proposal))
        try:
            runpy.run_module("desktop", run_name="__main__")
        except SystemExit as exc:
            code = exc.code
    unread = None
    if mode == "normal" and select.select([0], [], [], 0)[0]:
        unread = os.read(0, 256).decode()
    record = dict(code=code, calls=calls, late=late, frames=len(screen.frames),
                  inputs=len(screen.applied), parsed=parser.call_count,
                  distinctFrames=len({f.png for f in screen.frames}),
                  editorButtons=[sorted(e[0]) for e in ui.seen], untouched=unread,
                  restored=(old_tstp == signal.getsignal(signal.SIGTSTP) and
                            oldmask == signal.pthread_sigmask(signal.SIG_BLOCK, ()) and
                            signal.getsignal(signal.SIGINT) is signal.default_int_handler and
                            signal.getsignal(signal.SIGALRM) == signal.SIG_DFL and
                            signal.getitimer(signal.ITIMER_REAL) == (0, 0) and not signal.sigpending()))
    print("RESULT " + json.dumps(record), flush=True)


def terminal_child(mode):
    # An isolated session with a separate foreground job, like an interactive shell.
    # A terminal group without a parent in this session would ignore default suspension.
    import fcntl
    import termios
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)
    saved = termios.tcgetattr(0)
    ready, start = os.pipe()
    pid = os.fork()
    if not pid:
        os.close(start)
        os.setpgid(0, 0)
        os.read(ready, 1)
        os.close(ready)
        fixture(mode)
        os._exit(0)
    os.close(ready)
    try:
        os.setpgid(pid, pid)
        os.tcsetpgrp(0, pid)
        os.write(start, b"x")
        _, status = os.waitpid(pid, os.WUNTRACED)
        if os.WIFSTOPPED(status):
            print("JOB_STOP " + str(os.WSTOPSIG(status)), flush=True)
            os.kill(pid, signal.SIGCONT)
            _, status = os.waitpid(pid, 0)
        assert os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0
        assert saved == termios.tcgetattr(0)
    finally:
        os.close(start)


@unittest.skipUnless(sys.platform == "linux", "Linux terminal job control")
class TerminalRevisionTests(unittest.TestCase):
    def drive(self, mode, actions):
        master, slave = os.openpty()
        child = subprocess.Popen([sys.executable, "-B", "-m", __spec__.name, mode],
                                 stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        data = b""
        try:
            end = time.monotonic() + 6
            events = iter([("留空退出：", b"A\n"), *actions])
            event = next(events)
            while time.monotonic() < end:
                if event and event[0].encode() in data:
                    os.write(master, event[1])
                    event = next(events, None)
                if select.select([master], [], [], .04)[0]:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError as exc:
                        if exc.errno != errno.EIO:
                            raise
                        break
                    if not chunk:
                        break
                    data += chunk
            text = data.decode(errors="replace")
            try:
                code = child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.fail("terminal job did not finish: " + text)
            self.assertEqual(code, 0, text)
            self.assertIsNone(event, text)
            result = json.loads(text.split("RESULT ", 1)[1].splitlines()[0])
            self.assertTrue(result["restored"], text)
            self.assertEqual(result["inputs"], 0, text)
            return result, text
        finally:
            os.close(master)
            if child.poll() is None:
                child.kill()
            child.wait(timeout=2)

    def test_revise_late_old_reply_resets_history_frame_and_permission(self):
        r, out = self.drive("revise", [("READY1", b"\x1a")])
        self.assertEqual((r["code"], r["parsed"], r["frames"], r["late"]), (1, 1, 2, [1]))
        self.assertEqual(r["calls"], [["A", 0, 1], ["核对合成课表的颜色", 0, 2]])
        self.assertEqual(r["distinctFrames"], 2)
        self.assertEqual(len(r["editorButtons"]), 2)
        self.assertNotIn("允许这一步", r["editorButtons"][1])
        self.assertIn("仍可能在远端处理", out)
        self.assertNotIn("JOB_STOP", out)

    def test_repeated_revisions_spend_both_slots(self):
        r, out = self.drive("twice", [("READY1", b"\x1a"), ("READY2", b"\x1a")])
        self.assertEqual((r["parsed"], r["frames"], r["late"], len(r["editorButtons"])),
                         (0, 2, [1, 2], 1))
        self.assertIn("本次状态 limit", out)

    def test_cancel_empty_after_duplicate_gesture(self):
        r, out = self.drive("blank", [("READY1", b"\x1a")])
        self.assertEqual((r["parsed"], r["frames"], len(r["editorButtons"])), (0, 1, 1))
        self.assertIn("本次状态 stopped", out)
        self.assertNotIn("JOB_STOP", out)

    def test_stop_and_deadline_override_a_pending_revision(self):
        for mode, code in (("stop", 130), ("deadline", 2)):
            with self.subTest(mode=mode):
                r, _ = self.drive(mode, [("READY1", b"\x1a")])
                self.assertEqual((r["code"], r["parsed"], r["frames"], r["editorButtons"]),
                                 (code, 0, 1, []))

    def test_ctrl_c_on_pty_is_stop_not_a_goal_revision(self):
        r, out = self.drive("ctrl_c", [("READY1", b"\x03")])
        self.assertEqual((r["code"], r["parsed"], r["late"], r["editorButtons"]), (130, 0, [1], []))
        self.assertIn("本机已停止", out)

    def test_default_ctrl_z_still_suspends_the_foreground_job(self):
        r, out = self.drive("default", [("READY1", b"\x1a"), ("JOB_STOP", b"resume\n")])
        self.assertIn("JOB_STOP " + str(signal.SIGTSTP.value), out)
        self.assertEqual((r["parsed"], r["late"]), (1, []))

    def test_ordinary_typed_line_is_neither_goal_nor_consent(self):
        r, _ = self.drive("normal", [("READY1", b"not a new goal\n")])
        self.assertEqual((r["parsed"], r["late"], r["untouched"]), (1, [], "not a new goal\n"))

    def test_pipe_opt_in_refused_and_default_eof_keeps_its_meaning(self):
        for mode, code in (("pipe", 2), ("eof", 130)):
            with self.subTest(mode=mode):
                p = subprocess.run([sys.executable, "-B", "-m", __spec__.name, mode],
                                   input="", capture_output=True, text=True, timeout=4)
                self.assertEqual(p.returncode, 0, p.stderr)
                r = json.loads(p.stdout.split("RESULT ")[1])
                self.assertEqual((r["code"], r["calls"], r["frames"], r["inputs"]), (code, [], 0, 0))
                self.assertTrue(r["restored"])


if __name__ == "__main__":
    if sys.argv[1] in ("pipe", "eof"):
        fixture(sys.argv[1])
    else:
        terminal_child(sys.argv[1])
