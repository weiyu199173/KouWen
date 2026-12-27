import unittest
from computer_engine.runtime.presentation import SessionPresentation


class PresentationTests(unittest.TestCase):
    def setUp(self):
        self.p=SessionPresentation();self.p.begin('first')

    def event(self, kind, **data):
        return self.p.event('first', kind, data)

    def test_quiet_open_mic_does_not_freeze_listening(self):
        self.event('computer.label.updated',label='Listening')
        self.p.microphone('first',open=True,speech=False)
        self.assertEqual(self.p.snapshot().motion,'idle')
        self.p.microphone('first',open=True,speech=True)
        self.assertEqual(self.p.snapshot().motion,'listen')
        self.p.microphone('first',open=True,speech=False)
        self.assertEqual(self.p.snapshot().motion,'idle')

    def test_two_tasks_aggregate_and_hide_keeps_capsule(self):
        self.event('task.updated',task_id='a',state='active')
        self.event('task.updated',task_id='b',state='queued')
        self.assertEqual(self.p.snapshot(False).indicator,'capsule')
        self.event('task.updated',task_id='a',state='done')
        self.assertEqual(self.p.snapshot().motion,'think')
        self.event('task.updated',task_id='b',state='stopped')
        self.assertEqual(self.p.snapshot().motion,'idle')
        self.assertEqual(self.p.snapshot().indicator,'none')

    def test_not_fake_success_or_playback(self):
        self.event('say.partial',text='正在查询')
        self.assertTrue(self.p.snapshot().partial)
        self.assertNotEqual(self.p.snapshot().motion,'speak')
        self.event('say.partial',text='',withdrawn=True)
        self.assertEqual(self.p.snapshot().text,'')
        self.event('say',text='查询结束')
        self.assertFalse(self.p.snapshot().partial)
        self.assertEqual(self.p.snapshot().motion,'idle')
        self.p.playback('first',speaking=True)
        self.assertEqual(self.p.snapshot().motion,'speak')
        self.p.playback('first',speaking=False)
        self.assertEqual(self.p.snapshot().motion,'idle')

    def test_request_lifecycle_is_native_and_exact(self):
        self.event('confirm.request',confirm_id='q')
        self.event('computer.label.updated',label='Listening')
        self.assertEqual(self.p.snapshot(False).indicator,'capsule')
        self.assertEqual(self.p.snapshot().motion,'approve')
        self.assertFalse(self.p.request_resolved('first','drive','q'))
        self.assertFalse(self.p.request_resolved('stale','confirm','q'))
        self.assertTrue(self.p.request_resolved('first','confirm','q'))
        self.assertEqual(self.p.snapshot().motion,'idle')

    def test_unverified_error_is_not_done_and_safe_summary(self):
        self.event('error',code='unverified',message='unknown effect detail')
        self.assertEqual(self.p.snapshot().motion,'hold')
        self.assertEqual(self.p.snapshot().text,'结果待确认')
        self.event('computer.label.updated',label='Thinking')
        self.assertEqual(self.p.snapshot().text,'')

    def test_stale_generation_and_live_activity(self):
        self.event('say',text='old')
        self.p.begin('new')
        self.assertFalse(self.event('say',text='late'))
        self.assertEqual(self.p.snapshot().text,'')
        self.p.event('new','live.state',{'on':True})
        self.p.event('new','live.activity',{'who':'agent','active':True})
        self.assertFalse(self.p.snapshot().model_speaking)
        self.assertTrue(self.p.close('new'))
        self.assertFalse(self.p.playback('new',speaking=True))

    def test_role_separated_cumulative_chinese_transcript(self):
        self.event('live.state',on=True)
        self.event('live.transcript',role='user',text='请打开',final=False)
        self.event('live.transcript',role='user',text='请打开浏览器',final=True)
        self.event('live.transcript',role='agent',text='好的',final=False)
        view=self.p.snapshot()
        self.assertEqual(view.transcript,'请打开浏览器')
        self.assertTrue(view.transcript_final)
        self.assertEqual(view.text,'好的')
        self.assertTrue(view.partial)
        self.assertFalse(view.model_speaking)


if __name__=='__main__':unittest.main()
