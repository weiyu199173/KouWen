"""Cross-review for owned X11 and calculator queue: no socket or desktop."""
from threading import Event
import unittest

from desktop.host import Host
from desktop import test_owned_x11_host as test_support
from desktop.test_owned_x11_host import COMMAND, DIGITS, STAGES
from desktop.test_owned_x11_host import http_command, verified


class ReturningHost(Host):
    """Hold the old worker after it publishes a receipt but before thread exit."""
    def __init__(self, *args, **kwargs):
        self.terminal_published, self.allow_return = Event(), Event()
        self.old_task = None
        super().__init__(*args, **kwargs)

    def _execute(self, task, cancel):
        super()._execute(task, cancel)
        if task.id == self.old_task:
            self.terminal_published.set()
            if not self.allow_return.wait(3):
                raise AssertionError("return barrier timed out")


class OwnedQueueCrossTest(unittest.TestCase):
    profile = test_support.OwnedX11HostTest.profile
    complete = test_support.OwnedX11HostTest.complete

    def setup_hosts(self, *, mode):
        started, finish = Event(), Event()
        xcalls, ccalls, late = [], [], []

        def edit(text, *, approved, cancelled, on_event):
            xcalls.append((text, approved))
            for stage in STAGES[:-1]:
                on_event({"stage":stage})
            late.append(on_event)
            started.set()
            if not finish.wait(3):
                raise AssertionError("adapter barrier timed out")
            if mode == "stopped":
                self.assertTrue(cancelled())
                return {"status":"stopped","submittedCount":1,"sent":True,
                        "stopRequested":True,"stopConfirmed":True,"releaseConfirmed":True}
            self.assertFalse(cancelled())
            on_event({"stage":"readback"})
            return verified(text)

        def calculator(a, op, b, *, approved, cancelled, on_event):
            self.assertTrue(approved)
            self.assertFalse(cancelled())
            ccalls.append((a,op,b))
            # A delayed callback from the old worker cannot update the new task.
            late[0]({"stage":"submitted"})
            return {"status":"verified","result":a+b,"evidence":"native-calculator-display"}

        core = ReturningHost(self.profile(), executor=calculator, owned_x11_draft_executor=edit)
        request=lambda kind, **extra: http_command(core, {"kind":kind,**extra})
        status, anticipated = request("text", text=COMMAND+DIGITS)
        self.assertEqual(status,200)
        core.old_task = anticipated["reviewTaskId"]
        self.assertEqual(request("approve", taskId=core.old_task)[0],200)
        self.addCleanup(core.allow_return.set)
        self.addCleanup(finish.set)
        self.assertTrue(started.wait(2))
        return core,request,finish,xcalls,ccalls

    def request_later(self, core, request, *, queued):
        tid = core.old_task
        if queued:
            code, proposal = request("text",text="紧急排队算 3+4")
            self.assertEqual(code,200)
            self.assertNotIn("reviewTaskId",proposal)
            self.assertEqual(core._calculator_queue.counts(),(0,1))
            self.assertEqual(request("text",text="审阅下一项计算")[0],409)
            return None
        code, approval = request("text",text="算 3+4")
        self.assertEqual(code,200)
        newer = approval["reviewTaskId"]
        self.assertNotEqual(newer,tid)
        self.assertEqual(request("approve",taskId=newer)[0],409)
        self.assertEqual(core.snapshot()["phase"],"awaiting_approval")
        return newer

    def finish_newly_approved(self, core, request, newer, calls):
        self.assertEqual(calls,[])
        self.assertIsNone(core.snapshot()["receipt"])
        self.assertEqual(request("approve",taskId=core.old_task)[0],409)
        self.assertEqual(request("stop",taskId=core.old_task)[0],409)
        self.assertEqual(core.snapshot()["taskId"],newer)
        self.assertEqual(request("approve",taskId=newer)[0],200)
        state = self.complete(core)
        self.assertEqual(calls,[(3,"+",4)])
        self.assertEqual(state["receipt"]["taskId"],newer)
        self.assertEqual(state["receipt"]["result"],7)
        self.assertEqual(state["receipt"]["evidence"],"native-calculator-display")
        self.assertIsNone(state["receipt"]["lastNativeStage"])
        self.assertEqual(request("approve",taskId=newer)[0],409)

    def test_queued_proposal_waits_for_stopped_x11_worker_and_never_self_approves(self):
        core, request, finish, writes, calc = self.setup_hosts(mode="stopped")
        self.request_later(core,request,queued=True)
        self.assertEqual(request("stop",taskId=core.old_task)[0],200)
        self.assertEqual(core.snapshot()["phase"],"stopping")
        self.assertEqual(request("text",text="审阅下一项计算")[0],409)
        finish.set()
        self.assertTrue(core.terminal_published.wait(2))
        old = core.snapshot()
        self.assertEqual(old["receipt"]["taskId"],core.old_task)
        self.assertEqual(old["receipt"]["status"],"stopped")
        self.assertEqual(old["receipt"]["submittedCount"],1)
        self.assertEqual(request("text",text="审阅下一项计算")[0],409)
        self.assertEqual(core._calculator_queue.counts(),(0,1))
        self.assertEqual(calc,[])
        self.assertEqual(writes,[(DIGITS,True)])
        core.allow_return.set()
        joined = self.complete(core)
        self.assertEqual(joined["receipt"],old["receipt"])
        self.assertEqual(core._calculator_queue.counts(),(0,1))
        self.assertEqual(calc,[])
        status, proposed = request("text",text="审阅下一项计算")
        self.assertEqual(status,200)
        self.finish_newly_approved(core,request,proposed["reviewTaskId"],calc)

    def test_new_direct_approval_waits_after_verified_receipt_until_previous_worker_dies(self):
        core, request, finish, writes, calc = self.setup_hosts(mode="verified")
        finish.set()
        self.assertTrue(core.terminal_published.wait(2))
        self.assertTrue(core._worker.is_alive())
        self.assertEqual(core.snapshot()["receipt"]["status"],"verified")
        newer = self.request_later(core,request,queued=False)
        self.assertEqual(request("approve",taskId=core.old_task)[0],409)
        self.assertEqual(calc,[])
        core.allow_return.set()
        old_thread = core._worker
        old_thread.join(2)
        self.assertFalse(old_thread.is_alive())
        self.assertEqual(core.snapshot()["phase"],"awaiting_approval")
        self.assertEqual(writes,[(DIGITS,True)])
        self.finish_newly_approved(core,request,newer,calc)

    def test_profile_rebind_refuses_owned_approval_without_leaking_lease(self):
        calls = []
        core = Host(self.profile(), owned_x11_draft_executor=lambda *a,**kw:calls.append(a))
        _, pending = http_command(core,{"kind":"text","text":COMMAND+DIGITS})
        core.assistant = self.profile("other")
        self.assertEqual(http_command(core,{"kind":"approve","taskId":pending["reviewTaskId"]})[0],409)
        self.assertIsNone(core._execution_lease)
        self.assertIsNone(core._worker)
        self.assertIsNone(core.snapshot()["taskId"])
        self.assertEqual(calls,[])
