"""Linux visual CLI only: one synchronous model request, no worker and no retry."""
from contextlib import ExitStack
import os
import signal
import sys
from threading import active_count, current_thread, main_thread
import time


class WaitDeadline(TimeoutError):
    """Local wait expired. This says nothing about the provider."""


class WaitUnavailable(RuntimeError):
    """Never borrow process signal handlers, masks or timers owned elsewhere."""


class WaitRevised(BaseException):
    """Explicit local veto only. It grants no permission to observe or act."""


def _standard_suspend_key():
    # Do not read input or alter terminal flags, foreground ownership or the key.
    import termios
    try:
        fd = sys.stdin.fileno()
        if (not sys.stdin.isatty() or not sys.stdout.isatty()
                or os.fstat(fd).st_rdev != os.fstat(sys.stdout.fileno()).st_rdev
                or not os.getpid() == os.getpgrp() == os.tcgetpgrp(fd)):
            return False
        attrs = termios.tcgetattr(fd)
        return bool(attrs[3] & termios.ISIG) and attrs[6][termios.VSUSP] == b"\x1a"
    except (AttributeError, OSError, ValueError, termios.error):
        return False


def available(*, terminal_revision=False):
    if current_thread() is not main_thread() or active_count() != 1:
        raise WaitUnavailable
    mask = signal.pthread_sigmask(signal.SIG_BLOCK, ())
    if terminal_revision and (not _standard_suspend_key() or
            signal.getsignal(signal.SIGTSTP) != signal.SIG_DFL or
            signal.SIGTSTP in (mask | signal.sigpending())):
        raise WaitUnavailable
    if ({signal.SIGALRM, signal.SIGINT} & (mask | signal.sigpending())
            or signal.getsignal(signal.SIGINT) is not signal.default_int_handler
            or signal.getsignal(signal.SIGALRM) != signal.SIG_DFL
            or signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0)):
        raise WaitUnavailable


def wait_for_final(model, goal, frame, history, stopped, *, terminal_revision=False):
    """Host admission only; no timer/timeout parameter is accepted from the model."""
    if stopped.is_set():
        raise KeyboardInterrupt
    available(terminal_revision=terminal_revision)
    interrupts = {signal.SIGINT, signal.SIGALRM}
    if terminal_revision:
        interrupts.add(signal.SIGTSTP)
    reason = None
    deadline = min(time.monotonic() + 20, frame.captured + 30)

    def interrupt(signum, _):
        nonlocal reason
        # A second signal must not interrupt cleanup while it disarms our timer.
        signal.pthread_sigmask(signal.SIG_BLOCK, interrupts)
        if signum == signal.SIGINT or reason == "stop":
            reason = "stop"
            raise KeyboardInterrupt
        if signum == signal.SIGALRM or reason == "deadline":
            reason = "deadline"
            raise WaitDeadline
        reason = "revise"
        raise WaitRevised

    original_mask = signal.pthread_sigmask(signal.SIG_BLOCK, interrupts)
    try:
        if stopped.is_set():
            raise KeyboardInterrupt
        now = time.monotonic()
        if not frame.captured <= now < deadline:
            stopped.set()
            raise WaitDeadline
        # The standalone CLI owns these only during the synchronous call. Block
        # them while installing/removing handlers so a pending alarm never runs
        # the default handler, nor leaks into the following capture or Tk review.
        try:
            with ExitStack() as handlers:
                for sig in interrupts:
                    handlers.callback(signal.signal, sig, signal.signal(sig, interrupt))
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise WaitDeadline
                signal.setitimer(signal.ITIMER_REAL, remaining)
                try:
                    signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)
                    if time.monotonic() >= deadline:
                        raise WaitDeadline
                    return model(goal, frame, history)
                except KeyboardInterrupt:
                    reason = "stop"
                    raise
                finally:
                    signal.pthread_sigmask(signal.SIG_BLOCK, interrupts)
                    signal.setitimer(signal.ITIMER_REAL, 0)
                    # Consume our pending alarm without ever waiting for one.
                    if signal.sigtimedwait({signal.SIGALRM}, 0) is not None and reason != "stop":
                        reason = "deadline"
                    if terminal_revision:
                        pending = signal.sigtimedwait({signal.SIGTSTP}, 0)
                        if pending is not None and reason is None:
                            reason = "revise"
        finally:
            # A late return (even a malformed final/error thrown by cleanup)
            # must never replace a latched stop or a passed frame deadline.
            if reason == "stop":
                stopped.set()
                raise KeyboardInterrupt from None
            if reason == "deadline" or time.monotonic() >= deadline:
                stopped.set()
                raise WaitDeadline from None
            if reason == "revise":
                raise WaitRevised from None
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)
