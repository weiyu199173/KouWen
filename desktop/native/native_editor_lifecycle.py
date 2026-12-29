"""One trusted native keyboard draft. No renderer authority or global hooks."""
class NativeEditorLifecycle:
    def __init__(self,*,submit,cancel,current):
        self._submit=submit
        self._cancel=cancel
        self._current=current
        self._closed=False
        self._seen_focus=False
        self._focus_epoch=0
    def focused(self):
        self._seen_focus=True
        self._focus_epoch+=1
    def focus_lost(self):
        if self._closed or not self._seen_focus:return None
        self._focus_epoch+=1
        return self._focus_epoch
    def dismiss_on_blur(self,token,active):
        return not self._closed and token==self._focus_epoch and not active
    def finish(self,send,text):
        if self._closed:return False
        self._closed=True
        accepted=False
        try:
            if send is True and isinstance(text,str) and text.strip() and self._current() is True:
                accepted=self._submit(text) is True
            return accepted
        finally:
            if not accepted:self._cancel()
