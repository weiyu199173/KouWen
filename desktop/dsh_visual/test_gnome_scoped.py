"""Actual local proc pin, source clock/PNG boundary, original screen API.

Fictional window metadata and generated images only; not GNOME Shell, not a
real compositor/owner witness, no bus, user display, model, or input.
"""
import base64
import io
import os
import time
import unittest
from unittest.mock import patch

from PIL import Image
from desktop.control.readback import shows_after_dispatch
from .gnome_scoped import GnomeScopedWindow, _ProcessPin, _pixels, _surface
from desktop.native.linux_window_portal_contract import ProtocolRejected, _gi

class ScopedActorClientTests(unittest.TestCase):
    def setUp(self):
        self.pin=_ProcessPin(os.getpid())
        self.addCleanup(self.pin.close)
        self.row=(15,os.getpid(),1,16,8)
        self.target=_surface(self.row,self.pin)
    @staticmethod
    def png(color):
        data=io.BytesIO();Image.new("RGB",(16,8),color).save(data,"PNG")
        return base64.b64encode(data.getvalue()).decode("ascii")
    def test_real_proc_pin_and_actual_image_decode_clock_rejects_stale(self):
        self.assertTrue(self.pin.current())
        lo=time.monotonic_ns();start=lo//1000+1;end=start+1;hi=end*1000+1
        payload=(self.png("white"),start,end,*self.row)
        image,last=_pixels(payload,self.target,self.pin,lo,hi,0)
        self.assertEqual(image.size,(16,8))
        for args in [(payload,self.target,self.pin,lo,hi,last),
                     (payload,self.target,self.pin,end*1000+1,hi,0),
                     ((payload[0],start,end,16,*self.row[1:]),self.target,self.pin,lo,hi,0)]:
            with self.assertRaises(ProtocolRejected):_pixels(*args)
        self.pin.close()
        with self.assertRaises(ProtocolRejected):_pixels(payload,self.target,self.pin,lo,hi,0)
    def test_actual_foreground_screen_and_adapter_grab_no_input(self):
        # Only the transport observation is substituted. Real proc pin,
        # actual GVariant payload and source clock/PNG check, actual original
        # ForegroundScreen frame slots/capture/review are used.
        _,GLib=_gi()
        source=object.__new__(GnomeScopedWindow)
        source.window=self.pin;source.target=self.target;source.last=0;source.retired=False;source.peer=":1.99"
        colors=iter(("red","blue"))
        def call(*_,**kw):
            time.sleep(.001)
            start=time.monotonic_ns()//1000
            return GLib.Variant("(sttuuuuu)",(self.png(next(colors)),start,start,*self.row))
        with patch.object(source,"surface",return_value=self.target),patch.object(source,"_call",side_effect=call):
            screen=source.open()
            first=screen.capture()
            self.assertTrue(screen.review_target_is_current(first))
            boundary=time.monotonic()
            second=screen.capture_for_review(first,lambda:True)
            self.assertTrue(shows_after_dispatch(second,boundary,time.monotonic()))
            self.assertTrue(screen.review_capture_is_current(second))
            self.assertNotEqual(first.png,second.png)
            self.assertFalse(source.ready(self.target,(1,1)))
            with self.assertRaises(PermissionError):source.send(self.target,(1,1),None)

    def test_failed_observation_retires_client_instead_of_new_request(self):
        source=object.__new__(GnomeScopedWindow)
        source.requested=True;source.retired=False
        with patch.object(source,"_attest",side_effect=ProtocolRejected("shell_owner_changed")):
            with self.assertRaises(ProtocolRejected):source.poll()
        self.assertTrue(source.retired)

if __name__=="__main__":unittest.main()
