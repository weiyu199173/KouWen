"""Strict actual frame receipt sidecar; synthetic native metadata only."""
import json,time,unittest
from dataclasses import replace
from tests import test_native_frame_factory_regression as fixture
from computer_engine.runtime.native_frame_factory import DISPLAY_WITNESS_CAPABILITY
from computer_engine.runtime.native_document_focus import C3_DOCUMENT_CAPABILITY,NativeDocumentFocus

class NativeDocumentProof(unittest.IsolatedAsyncioTestCase):
    bind=fixture.NativeFrameTests.bind

    async def asyncSetUp(self):
        await fixture.NativeFrameTests.asyncSetUp(self)
        self.s.capabilities.update((DISPLAY_WITNESS_CAPABILITY,C3_DOCUMENT_CAPABILITY))
        self.modifications={};self.omit=False
        receive=self.s.receive
        async def wrap(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="media.frame.meta" and not self.omit:
                    d=m["data"];g=d["kouwen_geometry"]
                    doc=dict(v=1,frame_seq=g["seq"],capture_epoch=g["capture_epoch"],
                        layout_revision=g["layout_revision"],target_signature=g["target_signature"],clock_ref=g["clock_ref"],
                        observed_mono_ns=time.monotonic_ns(),token="d"*64,rect=[100,100,600,300],
                        kind="document_editable",multiline=True)
                    doc.update(self.modifications);d["kouwen_document_focus"]=doc
                    msg=json.dumps(m)
            return await receive(msg)
        self.s.receive=wrap
    async def frame(self,n):
        return await fixture.NativeFrameTests.frame(self,n,target_signature="f"*64)

    async def test_distinct_typed_document_same_field_not_navigation(self):
        f,_=await self.frame(1);factory=self.bind()
        doc=factory.document_focus_for(f)
        self.assertIs(type(doc),NativeDocumentFocus)
        self.assertEqual(doc.wire()["kind"],"document_editable")
        self.assertNotIn("navigation",doc.wire())
        self.assertIsNone(factory.focus_for(f))
        f2,_=await self.frame(2)
        self.assertTrue(doc.same_field(factory.document_focus_for(f2)))
        self.modifications={"token":"e"*64};f3,_=await self.frame(3)
        self.assertFalse(doc.same_field(factory.document_focus_for(f3)))
        self.s.capabilities.discard(C3_DOCUMENT_CAPABILITY)
        self.assertIsNone(factory.document_focus_for(f3))

    async def test_missing_positive_capability_or_receipt_never_inferred(self):
        self.omit=True;f,_=await self.frame(1);factory=self.bind()
        self.assertIsNone(factory.document_focus_for(f))
        self.omit=False;self.s.capabilities.discard(C3_DOCUMENT_CAPABILITY)
        with self.assertRaises(ValueError):await self.frame(2)

    async def test_reject_malformed_or_wrong_scope_document_sidecar(self):
        for n,changes in enumerate(({"multiline":False},{"kind":"navigation"},{"frame_seq":99},
                {"target_signature":"c"*64},{"rect":[1900,100,200,300]},{"navigation":True},
                {"observed_mono_ns":1},{"token":123},{"layout_revision":2}),1):
            self.modifications=changes
            with self.subTest(changes=changes),self.assertRaises(ValueError):await self.frame(n)
