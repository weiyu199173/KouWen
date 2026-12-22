"""One approved unsaved draft in a freshly bound system editor; no shell or disk write."""
from __future__ import annotations

import math
import sys
import time
import unicodedata

from .calculator import Halted, Unsupported, Unverified, _LOCK

MAX_UTF16_UNITS=512
_ALLOWED_SPACES=("macos-ax-screen","windows-uia-screen","windows-uia-physical")
_ALLOWED_APPS=("Notepad","TextEdit")
_WAIT_SECONDS=1.2

def canonical_text(text:object)->str|None:
    """Limit one short draft; the only equivalence allowed is CRLF versus LF."""
    if type(text) is not str or not text or len(text)>MAX_UTF16_UNITS*2:
        return None
    text=text.replace("\r\n","\n")
    if not text.strip():
        return None
    for c in text:
        if c not in ("\n","\t") and unicodedata.category(c) in ("Cc","Cf","Cs","Zl","Zp"):
            return None
    if len(text.encode("utf-16-le"))//2>MAX_UTF16_UNITS:
        return None
    return text

def _native():
    try:
        if sys.platform=="win32":
            from .native_notepad import NativeNotepad
            return "Notepad",NativeNotepad()
        if sys.platform=="darwin":
            from .native_textedit import NativeTextEdit
            return "TextEdit",NativeTextEdit()
    except ImportError:
        raise Unsupported() from None
    raise Unsupported()

def _position(value):
    if type(value) is not dict or value.get("space") not in _ALLOWED_SPACES:
        return {}
    x,y=value.get("screen_x"),value.get("screen_y")
    if any(type(n) not in (float,int) or not -131072<=n<=131072 or not math.isfinite(n) for n in (x,y)):
        return {}
    return {"screen_x":x,"screen_y":y,"space":value["space"]}

def _run(text,approved,cancelled,emit,make):
    draft=canonical_text(text) if approved is True else None
    receipt={"status":"unverified","detail":"未核对到这份草稿。","submittedCount":0,"sent":False,
             "openSubmitted":False,"launched":False,"freshEmptyVerified":False,
             "stopRequested":False,"stopConfirmed":False}
    if approved is not True:
        return {**receipt,"status":"denied","detail":"草稿还未获得本次授权，不会打开系统编辑器。"}
    if draft is None:
        return {**receipt,"status":"invalid","detail":"提供一段 1–512 个 UTF-16 单元的可见文本草稿。"}
    if not _LOCK.acquire(blocking=False):
        return {**receipt,"status":"busy","detail":"已在执行另一项桌面操作。"}

    driver=None
    def check():
        if cancelled():
            receipt["stopRequested"]=True
            raise Halted()
    def notify(stage,**fields):
        emit({"phase":"acting","stage":stage,**fields})
    def expect_readback():
        end=time.monotonic()+_WAIT_SECONDS
        while True:
            check()
            value=driver.read()
            check()
            if canonical_text(value)==draft:
                return True
            # Blank output can be a fresh view waiting on the prior property set.
            # Unexpected visible content means drift; do not wait/retry or overwrite.
            if type(value) is not str or value!="":
                return False
            if time.monotonic()>=end:
                return False
            time.sleep(.036)
    try:
        check()
        app,driver=make()
        if type(app) is not str or app not in _ALLOWED_APPS or driver is None:
            raise Unsupported()
        check()
        receipt["openSubmitted"]=True
        # The adapter must refuse any existing target and bind an untitled
        # window owned by its just-launched instance. Never closes user apps.
        driver.open_fresh(check)
        receipt.update(app=app,launched=True)
        check()
        notify("opened",app=app)
        check()
        initial=driver.read()
        check()
        if type(initial) is not str or initial != "":
            raise Unverified()
        receipt["freshEmptyVerified"]=True
        loc=getattr(driver,"locate",None)
        pos=_position(loc()) if loc is not None else {}
        check()
        notify("target",app=app,control="draft",**pos)
        check()
        # Latch before the call: a failed native call might already have had
        # an effect. No retry, compensating action, save, or close of editor.
        receipt.update(submittedCount=1,sent=True)
        driver.write(draft)
        notify("invoked",app=app,control="draft")
        check()
        if not expect_readback():
            raise Unverified()
        check()
        receipt.update(status="verified",evidence="native-editor-readback",
                       length=len(draft.encode("utf-16-le"))//2,
                       detail="已从系统编辑器核对未保存草稿。")
        notify("readback")  # Exact text observed; release and the terminal receipt still follow.
    except Halted:
        if receipt["stopRequested"]:
            receipt.update(status="stopped",detail="未再提交新的操作；已提交的内容可能保留，未回滚。")
    except Unsupported:
        # Once a write may have happened, an unavailable observation is still
        # an unverified effect. Do not imply that a retry would be harmless.
        if not receipt["sent"]:
            receipt.update(status="unavailable",detail="系统编辑器或权限不可用，未发送草稿。")
    except Exception:
        # In particular, native exception messages can contain private text or
        # paths. Send only fixed facts, never exception strings.
        pass
    finally:
        try:
            if driver is not None:
                driver.close()
        except Exception:
            receipt.pop("length",None)
            receipt.pop("evidence",None)
            receipt.update(status="unverified",detail="无法确认编辑器接口已释放；不重试。")
        finally:
            _LOCK.release()
    if receipt["status"]=="stopped":
        receipt["stopConfirmed"]=True
    return receipt

def execute_draft(text,*,approved=False,cancelled=lambda:False,on_event=lambda event:None):
    """Run on the desktop worker. Observes only the freshly bound app editor."""
    return _run(text,approved,cancelled,on_event,_native)
