"""Distinct C3 native document focus evidence, never a navigation claim.

No model, screen capture, input, app-name heuristic, or authorization.
The authenticated original native client positively identifies the same
actual clicked nonsecure multiline document field; engine still rechecks
its own exact frame, scope and input lease before original native post.
"""
from dataclasses import dataclass

C3_DOCUMENT_CAPABILITY="kouwen.c3.document.v1"

@dataclass(frozen=True,slots=True,repr=False)
class NativeDocumentFocus:
    frame_seq:int
    capture_epoch:int
    layout_revision:int
    target_signature:str
    clock_ref:str
    observed_mono_ns:int
    token:str
    rect:tuple[int,int,int,int]

    def wire(self):
        return dict(v=1,frame_seq=self.frame_seq,capture_epoch=self.capture_epoch,
            layout_revision=self.layout_revision,target_signature=self.target_signature,clock_ref=self.clock_ref,
            observed_mono_ns=self.observed_mono_ns,token=self.token,rect=list(self.rect),
            kind="document_editable",multiline=True)

    def same_field(self,other):
        return (type(other) is NativeDocumentFocus and self.token==other.token and self.rect==other.rect
                and self.target_signature==other.target_signature and self.clock_ref==other.clock_ref
                and self.capture_epoch==other.capture_epoch and self.layout_revision==other.layout_revision)

def parse_native_document_focus(owner,d,g,signature,received_ns):
    from .first_decision_ipc import exact,hex64
    if "kouwen_document_focus" not in d:return None
    w=d["kouwen_document_focus"]
    keys={"v","frame_seq","capture_epoch","layout_revision","target_signature","clock_ref",
          "observed_mono_ns","token","rect","kind","multiline"}
    if (C3_DOCUMENT_CAPABILITY not in owner.capabilities or not exact(w,keys)
            or type(w["v"]) is not int or w["v"]!=1 or w["kind"]!="document_editable" or w["multiline"] is not True
            or not hex64(w["token"]) or w["target_signature"]!=signature or not hex64(signature)
            or g["source_kind"]!="x11_sync" or g["scope_kind"]!="screen" or w["clock_ref"]!=g["clock_ref"]
            or type(w["frame_seq"]) is not int or w["frame_seq"]!=g["seq"]
            or type(w["capture_epoch"]) is not int or w["capture_epoch"]!=g["capture_epoch"]
            or type(w["layout_revision"]) is not int or w["layout_revision"]!=g["layout_revision"]
            or type(w["observed_mono_ns"]) is not int
            or not g["captured_mono_ns"]<=w["observed_mono_ns"]<=received_ns
            or w["observed_mono_ns"]-g["captured_mono_ns"]>350_000_000
            or type(w["rect"]) is not list or len(w["rect"])!=4
            or any(type(v) is not int or not -(1<<31)<=v<(1<<31) for v in w["rect"])):
        raise ValueError("invalid native C3 document focus receipt")
    x,y,width,height=w["rect"];l,t,W,H=g["region"]
    if not (width>0 and height>0 and l<=x and t<=y and x+width<=l+W and y+height<=t+H):
        raise ValueError("native C3 document focus outside selected display")
    return NativeDocumentFocus(w["frame_seq"],w["capture_epoch"],w["layout_revision"],signature,
        w["clock_ref"],w["observed_mono_ns"],w["token"],tuple(w["rect"]))
