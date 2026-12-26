"""Real GVariant request contract; no bus or seat devices."""
import time
import unittest
try:
    from gi.repository import GLib
except ImportError:
    GLib=None
from .linux_owned_pointer_portal import PointerContract
from .linux_window_portal_contract import ProtocolRejected


def props():
    return GLib.Variant("(a{sv})",({
        "version": GLib.Variant("u",2),
        "AvailableDeviceTypes":GLib.Variant("u",3),},))

def respond(c,req,fields,status=0):
    c.response(":1.44",req.path,GLib.Variant("(ua{sv})",(status,fields)))
    c.request_return(":1.44",GLib.Variant("(o)",(req.path,)))

def armed(override=None):
    c=PointerContract(client=":1.14",service=":1.44",parent_window="",deadline=time.monotonic()+30)
    c.properties(":1.44",props())
    r=c.next_request()
    assert r.method=="CreateSession"
    respond(c,r,{"session_handle":GLib.Variant("s",c._session)})
    r=c.next_request()
    assert r.method=="SelectDevices"
    _,opts=r.parameters.unpack()
    assert {k:v for k,v in opts.items() if k!="handle_token"}=={"types":2,"persist_mode":0}
    respond(c,r,{})
    r=c.next_request()
    assert r.method=="Start"
    assert r.parameters.unpack()[1]==""
    fields={"devices":GLib.Variant("u",2)}
    fields.update(override or {})
    respond(c,r,fields)
    return c


@unittest.skipIf(GLib is None,"system GVariant unavailable")
class PointerOnly(unittest.TestCase):
    def test_exact_grant_no_window_stream_or_remote_fd(self):
        c=armed()
        self.assertEqual(c.report()["phase"],"pointer_armed")
        self.assertIsNone(c.observation())
        with self.assertRaises(ProtocolRejected):c.remote_parameters()
        self.assertEqual(c.report()["phase"],"retired")
    def test_no_keyboard_restore_stream_clipboard_or_persist(self):
        for fields in ({"devices":GLib.Variant("u",3)},
                       {"restore_token":GLib.Variant("s","fixture")},
                       {"streams":GLib.Variant("a(ua{sv})",[])},
                       {"clipboard_enabled":GLib.Variant("b",True)},
                       {"persist_mode":GLib.Variant("u",1)}):
            with self.subTest(fields=fields),self.assertRaises(ProtocolRejected):armed(fields)


if __name__=="__main__":unittest.main()

class ReleaseMarker(unittest.TestCase):
    def test_actual_private_marker_blocks_other_attempt_and_exact_clear_only(self):
        from tempfile import TemporaryDirectory
        from .linux_qa_pointer_release import QAPointerRelease
        with TemporaryDirectory() as runtime:
            a=QAPointerRelease(runtime);b=QAPointerRelease(runtime)
            ident=a.create()
            self.assertFalse(b.absent())
            with self.assertRaises(OSError):b.create()
            self.assertFalse(b.clear_owned((0,0)))
            self.assertTrue(a.clear_owned(ident))
            self.assertTrue(b.absent())
