import unittest
from unittest.mock import Mock
from desktop.native.native_editor_lifecycle import NativeEditorLifecycle

class NativeEditorLifecycleTests(unittest.TestCase):
    def editor(self,current=True,accepted=True):
        submit=Mock(return_value=accepted);cancel=Mock()
        return NativeEditorLifecycle(submit=submit,cancel=cancel,current=lambda:current),submit,cancel
    def test_escape_outside_right_click_and_parent_destroy_discard_once(self):
        for _ in range(4):
            life,submit,cancel=self.editor()
            self.assertFalse(life.finish(False,"unsent"))
            self.assertFalse(life.finish(True,"late"))
            submit.assert_not_called();cancel.assert_called_once_with()
    def test_explicit_submit_once_and_destroy_cannot_cancel_accepted(self):
        life,submit,cancel=self.editor()
        self.assertTrue(life.finish(True,"hello"))
        self.assertFalse(life.finish(True,"second"))
        self.assertFalse(life.finish(False,""))
        submit.assert_called_once_with("hello");cancel.assert_not_called()
    def test_empty_rejected_or_changed_scope_never_leaves_ticket(self):
        for current,accepted,text,expected in ((False,True,"text",0),(True,True," ",0),(True,False,"text",1)):
            life,submit,cancel=self.editor(current,accepted)
            self.assertFalse(life.finish(True,text))
            self.assertEqual(submit.call_count,expected);cancel.assert_called_once_with()
    def test_ime_or_temporary_focus_roundtrip_is_not_outside_click(self):
        life,submit,cancel=self.editor()
        self.assertIsNone(life.focus_lost())
        life.focused();token=life.focus_lost()
        self.assertFalse(life.dismiss_on_blur(token,True))
        life.focused()
        self.assertFalse(life.dismiss_on_blur(token,False))
        token2=life.focus_lost()
        self.assertTrue(life.dismiss_on_blur(token2,False))
        life.finish(False,"pending")
        self.assertFalse(life.dismiss_on_blur(token2,False))
        submit.assert_not_called();cancel.assert_called_once_with()
    def test_original_gtk_entry_is_nonmodal_and_menu_dismisses(self):
        import inspect
        from desktop.native import linux_overlay
        src=inspect.getsource(linux_overlay._run)
        section=src.split("def open_native_keyboard(",1)[1].split("def do_native_stop(",1)[0]
        self.assertIn("modal=False",section)
        self.assertNotIn("if d.run()",section)
        self.assertIn('d.connect("response",finish)',section)
        self.assertIn('entry.connect("preedit-changed",preedit)',section)
        self.assertIn('and not composing[0]',section)
        self.assertIn('d.connect("focus-out-event",focus_out)',section)
        # The original native Entry/IM context is cached, while each open
        # creates a new ticket and a new one-shot draft lifecycle.
        self.assertIn("if editor_cache[0] is None:",section)
        self.assertIn("editor_cache[0]=(d,entry,send,composing,life_ref)",section)
        self.assertIn("d,entry,send,composing,life_ref=editor_cache[0]",section)
        self.assertIn("life_ref[0]=NativeEditorLifecycle(",section)
        self.assertIn('entry.set_text("");send.set_sensitive(False);d.hide()',section)
        self.assertIn("life_ref[0] is life",section)
        self.assertNotIn('d.destroy()',section)
        self.assertIn('def context_menu(_view,_menu,event,_hit,qa_menu=False):\n        close_native_keyboard()',src)
