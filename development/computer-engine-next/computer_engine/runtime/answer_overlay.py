"""Default C3 A-answer presentation on the original authenticated native owner.

No task, Brain, input lease, pointer/keyboard command, separate provider or
semantic local classifier. The complete answer remains available on every
presentation failure. Only the actual native batch receipt can suppress it.
"""
import asyncio
import json
import uuid

from .c3_display_mark import ANNOTATION_VERBS, C3_TEXT_CAPABILITY, available_verbs, mark_command, parse_mark_receipt

CAPABILITY="kouwen.c3.answer-overlay.v1"
TEXT={"text","text18","text24"}
VERBS=ANNOTATION_VERBS|TEXT|{"retain"}
MAX_LINES=8
MAX_BYTES=6000
# Fixed numeric diagnostic names; no model text, coordinates or image retained.
# These fixed categories are the only A fallback data retained. Native error
# messages and model content never leave the local ephemeral receipt.
LEASE_FAILURES={
    "authority":"aInkFailLeaseAuthority","original_mismatch":"aInkFailLeaseOriginal",
    "ring_evicted":"aInkFailLeaseRing","latest_mismatch":"aInkFailLeaseLatest",
    "deadline":"aInkFailLeaseDeadline","mapping_changed":"aInkFailLeaseMapping",
    "epoch_mismatch":"aInkFailLeaseMapping","unretained_frame":"aInkFailLeaseRing",
    "latest_expired":"aInkFailLeaseLatestAge","proposal_expired":"aInkFailLeaseSourceAge",
    "content_changed":"aInkFailLeaseContent","target_unverified":"aInkFailLeaseWitness",
    "owner_witness_missing":"aInkFailLeaseWitness","owner_witness_failed":"aInkFailLeaseWitness",
    "changed_during_witness":"aInkFailLeaseRace",
}
NATIVE_FAILURES={
    "actual reviewed answer overlay unavailable":"aInkFailNativeBatch",
    "actual reviewed C3 annotation unavailable":"aInkFailNativeGate",
    "annotation outside actual visible geometry or font unavailable":"aInkFailNativeRaster",
    "annotation raster unavailable":"aInkFailNativeRaster",
    "annotation requires exact selected display":"aInkFailNativeMapping",
    "stale native annotation frame":"aInkFailNativeFrame",
    "current native annotation frame unavailable":"aInkFailNativeFrame",
    "native annotation mapping changed":"aInkFailNativeMapping",
    "native annotation renderer unavailable":"aInkFailNativeRenderer",
    "actual X11 annotation unavailable":"aInkFailNativeRenderer",
    "input_release_unknown":"aInkFailNativeInputState",
    "input_handoff_pending":"aInkFailNativeInputState",
    "bad_command: stopped by the user":"aInkFailNativeStop",
}
INK_FALLBACK_COUNTS=tuple(sorted(set(LEASE_FAILURES.values())|set(NATIVE_FAILURES.values())|{
    "aInkFailPermit","aInkFailCapability","aInkFailBusy","aInkFailSpeechCut","aInkFailLeaseOther",
    "aInkFailPlanParse","aInkFailPlanBounds","aInkFailPlanCapability","aInkFailPlanBytes",
    "aInkFailNativeNoAck","aInkFailNativeRejected","aInkFailNativeClock","aInkFailNativeReceipt",
    "aInkFailException","aInkPosted","aInkNativeAck"}))
PLAN_SHAPE_COUNTS=("aInkPlanStructured","aInkPlanLegacy","aInkExplicitEmpty",
    "aInkShapeType","aInkShapeCount","aInkShapeFields","aInkShapeBounds",
    "aInkShapeLine","aInkShapeNoText","aInkShapeClearOrder","aInkShapeBytes")
MODEL_PROMPT=(
    '\n本轮恰好一个 JSON 对象，禁止在对象外追加文字。'
    '用户已选择屏幕书写作为 A 的默认回答方式：普通问答、解释画面、试卷答案和解题过程都是 A 屏幕书写，'
    '不是打开应用、键盘输入或 C 电脑操作。即使用户没重复说“写屏”，也默认写屏。'
    'A ready 必须同时给完整 answer 和 overlay 数组。首选结构对象而非命令字符串。格式示例：'
    +json.dumps(dict(v=2,route="A",disposition="ready",answer="解答和过程",
        overlay=[dict(kind="text",x=120,y=320,size=18,text="解答第一步")]),ensure_ascii=False,separators=(",",":"))+
    '。示例坐标仅说明格式，你必须根据本次画面选择真实位置。x,y 是图像左上起算0–1000的整数，分别按横纵归一化，'
    'size 只选13、18、24磅，text 是一行实际精简内容（不超过120字）；需要多行自行给不同 x,y；按真实字号保留足够行距（24磅建议至少50物理像素），最多8条。'
    '每次普通新答案默认替换上一轮答案，但保留独立画图。若意图明确需要保留旧答案，首项写 {"kind":"retain"}；若明确清除全部标记，首项写 {"kind":"clear"}。两者只能择一。'
    '可以辅助用现有 arrow/line/stroke/highlight 字符串指令，至少一个 text 对象。'
    '只有用户明确不写屏、确实没有安全留白，或者澄清/暂停/结束时，才能让 overlay 为 []（澄清/控制也可以省略）；'
    '不要为了默认气泡而省略 ready 的 overlay。不要遮挡题目/重要控件或超出屏幕。'
    '字号是原生字形的点数，13/18/24磅中文每字约17/24/32像素，实际字体可能略不同。'
    '原生一行最多1024物理像素，并要求文字整个矩形都在显示范围；根据当前画面剩余横向空间自行估算、短行分写，右下角留足字宽/行高。'
    'answer 供详情与失败回退，overlay 只写真实必要的解答短行；在本次预算内结束完整 JSON，不宣称已显示。'
    '若选择真正的 C 操作或独立画图目标，严格按 C 格式，不能带 answer 或 overlay。'
)


def model_prompt(space):
    if space=="pixels":
        return MODEL_PROMPT.replace("x,y 是图像左上起算0–1000的整数，分别按横纵归一化，",
            "x,y 是本次传入JPEG从左上起算的真实整数像素，不做1000归一化；所有绘图端点、宽高也用这个JPEG的像素，")
    return MODEL_PROMPT


def offered(owner):
    try:
        from .chained_trial import is_c3_trial
        runtime=owner._direct_owner_runtime
        return (owner.owner is True and not owner.local and owner.platform=="linux"
                and is_c3_trial(runtime.selection.c_trial) and owner.mode=="drive"
                and owner.consent is True and owner.capture_mode=="screen"
                and not owner.private_capture and CAPABILITY in owner.capabilities
                and C3_TEXT_CAPABILITY in owner.capabilities)
    except (AttributeError,TypeError):return False


def _structured_line(mark,space="norm1000",frame_size=None):
    """Lossless serialization of model-chosen presentation only.

    No local layout/coordinate inference, clipping, rounding, text rewrite,
    or physical command. Native parser and renderer still independently
    validate the resulting exact annotation as before.
    """
    from freefall.commands import quote
    from freefall.draw import asks_for_secret
    kind=mark.get("kind")
    if type(kind) is not str or kind not in VERBS:return None,"aInkShapeFields"
    if space=="pixels":
        if (type(frame_size) is not tuple or len(frame_size)!=2 or
                not all(type(n) is int and 0<n<=65535 for n in frame_size)):return None,"aInkShapeBounds"
        width,height=frame_size
        xmax,ymax=width-1,height-1
    elif space=="norm1000":width=height=xmax=ymax=1000
    else:return None,"aInkShapeBounds"
    def number(v):return type(v) is int and 0<=v<=max(width,height)
    def point(x,y):return number(x) and number(y) and x<=xmax and y<=ymax
    def exact(keys):return set(mark)=={"kind",*keys}
    if kind in TEXT:
        fields={"x","y","text"}
        if kind=="text" and "size" in mark:fields.add("size")
        if not exact(fields):return None,"aInkShapeFields"
        x,y,size,t=mark["x"],mark["y"],mark.get("size",13),mark["text"]
        if kind=="text18":size=18
        if kind=="text24":size=24
        if (not point(x,y) or type(size) is not int or size not in (13,18,24)
                or type(t) is not str or not t.strip() or not t.isprintable()
                or len(t)>120 or len(t.encode("utf-8"))>480 or asks_for_secret(t)):
            return None,"aInkShapeBounds"
        verb={13:"text",18:"text18",24:"text24"}[size]
        return f"{verb} {x} {y} {quote(t)}",None
    if kind in ("clear","retain"):
        return (kind,None) if exact(()) else (None,"aInkShapeFields")
    if kind=="erase" and exact(("id",)):
        return ("erase @last",None) if mark["id"]=="last" else (None,"aInkShapeFields")
    if kind=="stroke":
        if not exact(("pts",)):return None,"aInkShapeFields"
        pts=mark["pts"]
        if (type(pts) is not list or not 2<=len(pts)<=48
                or any(type(p) is not list or len(p)!=2 or not point(*p) for p in pts)
                or all(p==pts[0] for p in pts)):
            return None,"aInkShapeBounds"
        return "stroke "+" ".join(str(n) for p in pts for n in p),None
    keys=("x1","y1","x2","y2") if kind in ("line","arrow") else ("x","y","w","h")
    if not exact(keys):return None,"aInkShapeFields"
    args=[mark[k] for k in keys]
    if not all(map(number,args)):return None,"aInkShapeBounds"
    if kind in ("line","arrow") and (not point(*args[:2]) or not point(*args[2:]) or args[:2]==args[2:]):return None,"aInkShapeBounds"
    if kind in ("highlight","erase") and (not point(*args[:2]) or min(args[2:])<1 or args[0]+args[2]>width or args[1]+args[3]>height):
        return None,"aInkShapeBounds"
    return kind+" "+" ".join(map(str,args)),None


def inspect_plan(raw,*,space="norm1000",frame_size=None):
    """Bound the untrusted plan; return only canonical lines and one fixed category.

    Common one-item structured/object or string forms are equivalent to a
    single-element array. Never guess absent content or position. Explicit []
    is a model-presented choice, not malformed or an invented layout.
    """
    try:
        if type(raw) in (dict,str):raw=[raw]
        if type(raw) is not list:return (),"aInkShapeType"
        if not raw:return (),"aInkExplicitEmpty"
        if len(raw)>MAX_LINES:return (),"aInkShapeCount"
        if len(json.dumps(raw,ensure_ascii=False,separators=(",",":")).encode())>MAX_BYTES:
            return (),"aInkShapeBytes"
        lines=[];structured=False
        for item in raw:
            if type(item) is dict:
                structured=True
                line,issue=_structured_line(item,space,frame_size)
                if issue:return (),issue
            elif type(item) is str:
                line=item.strip()
            else:return (),"aInkShapeType"
            if (not line or not line.isprintable() or line.partition(" ")[0] not in VERBS
                    or len(line.encode())>2048):return (),"aInkShapeLine"
            lines.append(line)
        if not any(line.partition(" ")[0] in TEXT for line in lines):return (),"aInkShapeNoText"
        if any(line in ("clear","retain") for line in lines[1:]) or any(line.startswith("retain ") for line in lines):return (),"aInkShapeClearOrder"
        if len(json.dumps(lines,ensure_ascii=False,separators=(",",":")).encode())>MAX_BYTES:
            return (),"aInkShapeBytes"
        return tuple(lines),"aInkPlanStructured" if structured else "aInkPlanLegacy"
    except (TypeError,ValueError,UnicodeError,RecursionError):return (),"aInkShapeType"


def plan_lines(raw,*,space="norm1000",frame_size=None):
    return inspect_plan(raw,space=space,frame_size=frame_size)[0]

def _commands_with_issue(lines,frame,space,capabilities):
    from freefall.commands import Command,LineParser
    if not lines or plan_lines(list(lines),space=space,frame_size=(frame.width,frame.height))!=lines:return (),"aInkFailPlanParse"
    verbs=available_verbs(capabilities)&VERBS
    out=[]
    for line in lines[1:] if lines[0]=="retain" else lines:
        verb,_,args=line.partition(" ")
        if verb in TEXT:line="text "+args
        try:
            parser=LineParser(width=frame.width,height=frame.height,space=space,elements=None)
            got=parser.feed(line+"\n")
        except (ValueError,TypeError,UnicodeError):return (),"aInkFailPlanParse"
        if (len(got)!=1 or type(got[0]) is not Command or got[0].as_written!=line
                or parser.prose or parser.buffer):return (),"aInkFailPlanParse"
        if got[0].verb not in verbs:return (),"aInkFailPlanCapability"
        if not mark_command(got[0],frame):return (),"aInkFailPlanBounds"
        out.append(got[0])
    return tuple(out),None


def commands(lines,frame,space,capabilities):
    return _commands_with_issue(lines,frame,space,capabilities)[0]

def actual_receipt(reply,key,seq,kinds):
    """A complete native verified mapped/pass-through receipt for every mark."""
    if type(reply) is not dict or reply.get("cmd_id")!=key or reply.get("ok") is not True:return False
    observed=reply.get("observed")
    if type(observed) is not dict or {"kouwen_c3_pointer","kouwen_c3_pointer_failure","kouwen_c3_mark"}&set(observed):return False
    rows=observed.get("kouwen_c3_answer_overlay")
    if type(rows) is not list or len(rows)!=len(kinds):return False
    return all(parse_mark_receipt({"ok":True,"observed":{"kouwen_c3_mark":r}},seq,k) is not None
               for r,k in zip(rows,kinds))


def receive_result(owner,event,msg):
    """Exact separate pending command id on the same authenticated owner socket."""
    key=getattr(owner,"_answer_overlay_pending",None)
    if key is None or owner.owner is not True:return
    rows=event.get("data",{}).get("results",[])
    if type(rows) is not list or not any(type(r) is dict and r.get("cmd_id")==key for r in rows):return
    from .native_handoff_wire import exact,_pairs,finite_time
    e=json.loads(msg,object_pairs_hook=_pairs)
    if (not exact(e,("type","id","session","ts","data")) or e["type"]!="computer.command.results"
            or e["session"]!=owner.id or not finite_time(e["ts"]) or type(e["id"]) is not str
            or not exact(e["data"],("results",)) or type(e["data"]["results"]) is not list):
        raise ValueError("invalid answer overlay receipt")
    found=[r for r in e["data"]["results"] if type(r) is dict and r.get("cmd_id")==key]
    if len(found)!=1:raise ValueError("ambiguous answer overlay receipt")
    owner.resolve(key,found[0])


async def present(owner,result,current):
    """One native display-only batch on the same bound model observation.

    Failures are counted by one closed stage; no private model or native
    error string is logged. No local coordinates, fabricated marks or retry.
    """
    runtime=getattr(owner,"_direct_owner_runtime",None)
    metrics=getattr(runtime,"metrics",None)
    def count(label):
        if metrics is not None and label in INK_FALLBACK_COUNTS:metrics.count("native",label)
    def fail(label):
        count(label);return False
    def lease_fail(lease):
        return fail(LEASE_FAILURES.get(lease.last_issue,"aInkFailLeaseOther"))
    try:
        p=result.target_proposal;lease=result.lease
        if (p is None or p.route!="A" or p.decision.disposition!="ready" or result.session is not owner
                or not current() or lease is None):return fail("aInkFailPermit")
        if not offered(owner):return fail("aInkFailCapability")
        if getattr(owner,"_answer_overlay_pending",None) is not None:return fail("aInkFailBusy")
        def presentation_issue():
            permit=runtime.pending
            if not current() or permit is None or permit.binding is not lease.binding:return "aInkFailPermit"
            cue=runtime._speech_hold
            reserve=permit.speech_cue_at_reserve
            if cue is not None and (reserve is None or cue[:2]>reserve):return "aInkFailSpeechCut"
            return None
        issue=presentation_issue()
        if issue:return fail(issue)
        frame=lease.original_for_presentation()
        if frame is None:return lease_fail(lease)
        cmds,issue=_commands_with_issue(p.answer_overlay,frame,result.space,owner.capabilities)
        if issue:return fail(issue)
        issue=presentation_issue()
        if issue:return fail(issue)
        if lease.original_for_presentation() is not frame:return lease_fail(lease)
        key="answer_"+uuid.uuid4().hex
        lines=[src.partition(" ")[0]+c.raw[4:] if c.verb=="text" else c.raw
               for src,c in zip(p.answer_overlay[1:] if p.answer_overlay[0]=="retain" else p.answer_overlay,cmds)]
        if p.answer_overlay[0]=="retain":lines.insert(0,"retain")
        body=json.dumps(lines,ensure_ascii=False,separators=(",",":"))
        if len(body.encode())>MAX_BYTES:return fail("aInkFailPlanBytes")
        owner._answer_overlay_pending=key
        try:
            # The last positive current and exact source checks precede
            # the sole possible native post. No retries on no ACK.
            issue=presentation_issue()
            if issue:return fail(issue)
            if lease.original_for_presentation() is not frame:return lease_fail(lease)
            count("aInkPosted")
            reply=await owner.request(key,"computer.commands",1.25,cmds=[dict(
                cmd_id=key,line="answer_overlay "+body,seq=frame.seq,frame_seq=frame.seq,mode="drive")])
            issue=presentation_issue()
            if issue:return fail(issue)
            if not offered(owner):return fail("aInkFailCapability")
            if type(reply) is not dict:return fail("aInkFailNativeNoAck")
            if reply.get("cmd_id")!=key:return fail("aInkFailNativeReceipt")
            count("aInkNativeAck")
            if reply.get("ok") is not True:
                error=reply.get("error")
                return fail(NATIVE_FAILURES.get(error,"aInkFailNativeRejected") if type(error) is str else "aInkFailNativeRejected")
            from .verified_readback import command_clock
            stamp,_=command_clock(reply,lease.binding.frame_identity,required=True)
            if not stamp:return fail("aInkFailNativeClock")
            if not actual_receipt(reply,key,frame.seq,[c.verb for c in cmds]):return fail("aInkFailNativeReceipt")
            return True
        finally:
            if getattr(owner,"_answer_overlay_pending",None)==key:owner._answer_overlay_pending=None
    except asyncio.CancelledError:raise
    except Exception:return fail("aInkFailException")
