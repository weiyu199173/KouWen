"""Run on the task thread, not the GUI event loop. One acknowledged effect at a time."""
from __future__ import annotations
import operator
import re
import sys
import threading
import time
import unicodedata

_LOCK = threading.Lock()
_OPS = {"+":operator.add, "-":operator.sub, "*":operator.mul, "/":operator.floordiv}
_ALIASES = {"×":"*", "÷":"/", "−":"-"}
class Unsupported(Exception): pass
class Halted(Exception): pass
class Unverified(Exception): pass

def display_integer(raw):
    # Match only a whole reading, never a number taken from an equation/history.
    if not isinstance(raw, str) or len(raw)>96: return None
    normalized = unicodedata.normalize("NFKC",raw.strip()).replace("−","-")
    normalized = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in normalized)
    m = re.fullmatch(r"(?:(?:Display is|显示为|显示为:|显示为：|显示|顯示為|顯示為:|顯示|Result:|结果:|結果:)\s*)?(-?[0-9]{1,7})",normalized,re.I)
    return int(m[1]) if m else None

def validate_expression(a, op, b):
    """Return (canonical operator, error message) without opening any app."""
    unsupported = "支持两个 0 至 999 整数的四则运算。"
    if type(a) is not int or type(b) is not int or type(op) is not str:
        return None, unsupported
    if not 0 <= a <= 999 or not 0 <= b <= 999:
        return None, unsupported
    op = _ALIASES.get(op, op)
    if op not in _OPS:
        return None, unsupported
    if op == "/":
        if b == 0:
            return None, "除数不能为 0。"
        if a % b:
            return None, "系统计算器入口目前只支持能整除的除法。"
    return op, None

def _native():
    if sys.platform == "win32":
        from .native_windows import Native
    elif sys.platform == "darwin":
        from .native_macos import Native
    else:
        raise Unsupported("仅支持目标系统的原生计算器；没有切换成内置计算。")
    try: return Native()
    except ImportError: raise Unsupported("缺少本平台的计算器辅助功能依赖。") from None

def _run(a, op, b, approved, cancelled, emit, make):
    submitted = []
    def end(status, detail, **extra):
        return {"status":status, "detail":detail, "submitted":list(submitted), **extra}
    if approved is not True: return end("denied","请先授权打开系统计算器并输入这一道算式。")
    op, invalid = validate_expression(a, op, b)
    if invalid is not None: return end("invalid", invalid)
    if not _LOCK.acquire(blocking=False): return end("busy","已有一项计算器操作。")
    def check():
        if cancelled(): raise Halted()
    def notify(stage, **data):
        emit({"phase":"acting","stage":stage, **data})
    def wait_for(driver, expected):
        deadline = time.monotonic() + 1.5
        while True:
            check()
            val = display_integer(driver.display())
            if val == expected: return val
            if time.monotonic() >= deadline:
                raise Unverified("未能从计算器显示框核对预期数值。")
            time.sleep(.035)
    def tap(driver,key):
        check()
        # This never moves the user's real pointer. Report only a bound native target.
        pos = driver.locate(key)
        notify("target", control=key, **(pos or {}))
        check()
        submitted.append(key)  # a submitted call may have taken effect if it times out
        driver.invoke(key)
        notify("invoked", control=key)
        check()
    driver = None
    display_matched = False
    try:
        check()
        driver = make()
        driver.open_fresh(check)
        check()
        notify("opened", app="Calculator")
        tap(driver,"clear")
        wait_for(driver,0)
        for i,d in enumerate(str(a)):
            tap(driver,d)
            wait_for(driver,int(str(a)[:i+1]))
        tap(driver,op)
        for i,d in enumerate(str(b)):
            tap(driver,d)
            wait_for(driver,int(str(b)[:i+1]))
        tap(driver,"=")
        n = wait_for(driver,_OPS[op](a,b))
        display_matched = True
        check()
        result = end("verified","已从系统计算器显示框核对结果。",result=n,evidence="native-calculator-display",expression=f"{a}{op}{b}")
    except Halted:
        result = end("stopped","未再提交新的按钮操作；已提交的操作可能保留，未回滚。")
    except Unsupported as e:
        result = end("unavailable",str(e))
    except Unverified as e:
        result = end("unverified",str(e))
    except Exception:
        # Native framework errors may contain other app information; fail closed.
        result = end("unverified","操作未核实或系统拒绝访问，没有自动重试。")
    finally:
        try:
            if driver is not None and hasattr(driver, 'close'): driver.close()
        except Exception:
            # A close failure can follow an effect or even an exact display match.
            # Keep the attempted keys but cannot certify a result or completed Stop.
            result = end("unverified","计算器接口释放未确认。不会自动重试。",
                         releaseConfirmed=False,displayMatchedBeforeRelease=display_matched)
        finally:
            _LOCK.release()
    return result

def execute(a,op,b,*,approved=False,cancelled=lambda:False,on_event=lambda event:None):
    """Never sends data over the network; no generic command, screen or key injection.
    Callback must return quickly. A blocked native call delays this function and its
    stop receipt; do NOT announce a completed stop simply because a UI button fired.
    """
    return _run(a,op,b,approved,cancelled,on_event,_native)

