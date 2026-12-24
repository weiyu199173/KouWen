from threading import Event,current_thread
from unittest import TestCase,main
from unittest.mock import patch
from desktop.assistant import delegation
from desktop.assistant import test_natural_host_prebind_gap_independent as existing

class UnknownStopExitIndependent(TestCase):
    setup_host=existing.HostPreBindGap.setup_host
    marks=existing.HostPreBindGap.marks
    wake=existing.HostPreBindGap.wake
    wait=existing.HostPreBindGap.wait

    def held_task(self):
        self.setup_host(False)
        entered,release=Event(),Event()
        self.addCleanup(release.set);threads=[]
        original_ask=self.g.ask
        def held(*a,**kw):
            threads.append(current_thread());entered.set();release.wait(4)
            return original_ask(*a,**kw)
        self.enterContext(patch.object(self.g,'ask',side_effect=held))
        self.wake('虚构已接受未发送的完整目标')
        self.wait(entered.is_set)
        self.wait(lambda:self.session.view()['naturalAcceptedTurns']==1)
        return self.h._dsh_task,release,threads

    def test_teardown_after_explicit_unknown_does_not_rewrite_old_task(self):
        task,release,threads=self.held_task()
        original=delegation.revoke;calls=[]
        def first_unknown(*a,**kw):
            calls.append(True)
            if len(calls)==1:return False
            return original(*a,**kw)
        with patch.object(delegation,'revoke',side_effect=first_unknown):
            self.assertFalse(self.h.command(dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision)))
            self.h.begin_shutdown()
            release.set()
            self.assertTrue(self.session.join(3))
            for thread in threads:thread.join(3);self.assertFalse(thread.is_alive())
            self.assertEqual(len(calls),1)
            self.assertIs(self.h._dsh_task,task);self.assertEqual(self.h.phase,'error')
            self.assertEqual(self.access.report()['bound_turns'],1)
            self.assertEqual(self.access.report()['messages_attempted'],0)

    def test_normal_active_teardown_still_stops_own_actual_task_once(self):
        task,release,threads=self.held_task()
        original=delegation.revoke;calls=[]
        def counted(*a,**kw):
            calls.append(a[1]);return original(*a,**kw)
        with patch.object(delegation,'revoke',side_effect=counted):
            self.h.begin_shutdown()
            release.set()
            self.assertTrue(self.session.join(3))
            for thread in threads:thread.join(3);self.assertFalse(thread.is_alive())
            self.assertEqual(calls,[task]);self.assertIsNone(self.h._dsh_task)
            self.assertEqual(self.access.report()['bound_turns'],1)
            self.assertEqual(self.access.report()['messages_attempted'],0)

if __name__=='__main__':main()

