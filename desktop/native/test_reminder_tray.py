from unittest import TestCase
from unittest.mock import Mock

from .reminder_tray import ReminderTray


class TrayReminderTest(TestCase):
    def setUp(self):
        self.tray = Mock()
        self.available = Mock(return_value=True)
        self.notice = ReminderTray(self.tray, self.available)

    def test_coalesces_no_repeat_and_cooldown(self):
        self.notice.poll(((2, 100), (1, 100), (2, 100), (True, 100), (3, False), "3"), now=0)
        self.tray.showMessage.assert_called_once_with("虚空叩问", "有到点提醒，点击打开虚空叩问查看。")
        self.assertEqual(set(self.notice._recent), {(1, 100), (2, 100)})
        self.notice.poll((), now=3)  # stale/missing host snapshot
        self.notice.poll(((1, 100), (2, 100), (3, 100)), now=4)
        self.assertEqual(self.tray.showMessage.call_count, 1)
        self.notice.poll(((1, 100), (2, 100), (3, 100)), now=8)
        self.notice.poll(((1, 100), (3, 100)), now=18)
        self.assertEqual(self.tray.showMessage.call_count, 2)

    def test_no_tray_or_unsupported_does_not_claim_handled(self):
        self.available.return_value = False
        self.notice.poll(((1, 100),), now=0)
        self.tray.showMessage.assert_not_called()
        self.available.return_value = True
        self.tray.isVisible.side_effect = [False, True]
        self.tray.supportsMessages.return_value = False
        self.notice.poll(((1, 100),), now=1)
        self.tray.show.assert_called_once()
        self.tray.showMessage.assert_not_called()
        self.tray.isVisible.side_effect = None
        self.tray.supportsMessages.return_value = True
        self.notice.poll(((1, 100),), now=2)
        self.tray.showMessage.assert_called_once()

    def test_suppression_or_error_does_not_retry_each_poll(self):
        self.tray.showMessage.side_effect = RuntimeError()
        self.notice.poll(((1, 100),), now=0)
        self.notice.poll(((1, 100),), now=60)
        self.tray.showMessage.assert_called_once()
