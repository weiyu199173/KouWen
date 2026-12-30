"""Optional C3 A-answer presentation on the original authenticated native owner.

No task, Brain, input lease, pointer/keyboard command, separate provider or
semantic local classifier. The complete answer remains available on every
presentation failure. Only the actual native batch receipt can suppress it.
"""
import asyncio
import json
import uuid

from .c3_display_mark import ANNOTATION_VERBS, C3_TEXT_CAPABILITY, available_verbs, mark_command, parse_mark_receipt

CAPABILITY="kouwen.c3.answer-overlay.v1"
VERBS=ANNOTATION_VERBS|{"text"}
MAX_LINES=8
MAX_BYTES=6000
MODEL_PROMPT=(
    '\n独立的屏幕讲解层已获准，本次普通 A 回答可由你根据用户意图选择当前画面直接书写。'
    '用户希望边看试卷、文章或画面边理解时，优先在内容附近留白区域用清楚精简的解题步骤、公式或注解；'
    '普通聊天或无适合空间不必画。仅 A ready 时可加 overlay 数组：'
    '{"v":2,"route":"A","disposition":"ready","overlay":["text X Y \\"精简步骤 1\\"","text X Y \\"答案\\""]}。'
    '坐标必须用本次画面的 0–1000 归一化坐标（横纵分别缩放），不得使用屏幕物理像素；每条 text 一行，最多120字，每组最多8条。'
    '也可用 line、arrow、stroke、highlight、erase 或 clear；至少含一条 text。'
    '决定保留旧标记或在数组开头 clear 再写；避开遮挡、屏幕边缘和原内容，简短分行。'
    '文字当前为统一字号；以留白/分行控制排版。'
    '首行 JSON 后仍换行写真实完整自然语言答案，供详情及书写不成功时使用。'
    '不要声称已在屏幕绘制成功，真正成功由原生展示回执决定。'
    '不是修改应用或输入文字，不需要 C 键鼠任务或第二次规划。'
)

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


def plan_lines(raw):
    """Bound untrusted model header; reject only presentation on malformed plans."""
    try:
        if (type(raw) is not list or not 1<=len(raw)<=MAX_LINES
                or any(type(s) is not str or not s or s.strip()!=s or not s.isprintable()
                    or s.split(" ",1)[0] not in VERBS or len(s.encode())>2048 for s in raw)
                or not any(s.startswith("text ") for s in raw)
                or len(json.dumps(raw,ensure_ascii=False,separators=(",",":")).encode())>MAX_BYTES):
            return ()
        return tuple(raw)
    except (ValueError,UnicodeError):return ()


def commands(lines,frame,space,capabilities):
    from freefall.commands import Command,LineParser
    if not lines or plan_lines(list(lines))!=lines:return ()
    verbs=available_verbs(capabilities)&VERBS
    out=[]
    for line in lines:
        parser=LineParser(width=frame.width,height=frame.height,space=space,elements=None)
        got=parser.feed(line+"\n")
        if (len(got)!=1 or type(got[0]) is not Command or got[0].as_written!=line
                or parser.prose or parser.buffer or got[0].verb not in verbs
                or not mark_command(got[0],frame)):return ()
        out.append(got[0])
    return tuple(out)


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
    """After Host's A claim, use only the source image and original renderer.

    The native batch has one private id, no physical cmd id/task or retries.
    Stop/new intent can invalidate while awaiting; never report success after.
    """
    try:
        p=result.target_proposal;lease=result.lease
        if (p is None or p.route!="A" or p.decision.disposition!="ready" or result.session is not owner
                or not offered(owner) or not current() or lease is None
                or getattr(owner,"_answer_overlay_pending",None) is not None):return False
        runtime=owner._direct_owner_runtime
        def presentation_current():
            permit=runtime.pending
            if not current() or permit is None or permit.binding is not lease.binding:return False
            cue=runtime._speech_hold
            reserve=permit.speech_cue_at_reserve
            return cue is None or reserve is not None and cue[:2]<=reserve
        if not presentation_current():return False
        frame=lease.original_for_presentation()
        if frame is None:return False
        cmds=commands(p.answer_overlay,frame,result.space,owner.capabilities)
        if not cmds:return False
        # The strict frame lease is the same actual dynamic C3 display
        # observation. Native re-verifies actual full selected mapping and
        # clipping/raster, not a newly acquired or relabeled image.
        if not presentation_current() or lease.original_for_presentation() is not frame:return False
        key="answer_"+uuid.uuid4().hex
        body=json.dumps([c.raw for c in cmds],ensure_ascii=False,separators=(",",":"))
        if len(body.encode())>MAX_BYTES:return False
        owner._answer_overlay_pending=key
        try:
            # No await before the final owner/current image check and post.
            if not presentation_current() or lease.original_for_presentation() is not frame:return False
            reply=await owner.request(key,"computer.commands",1.25,cmds=[dict(
                cmd_id=key,line="answer_overlay "+body,seq=frame.seq,frame_seq=frame.seq,mode="drive")])
            from .verified_readback import command_clock
            stamp,_=command_clock(reply,lease.binding.frame_identity,required=True)
            return (presentation_current() is True and offered(owner) and stamp
                    and actual_receipt(reply,key,frame.seq,[c.verb for c in cmds]))
        finally:
            if getattr(owner,"_answer_overlay_pending",None)==key:owner._answer_overlay_pending=None
    except asyncio.CancelledError:raise
    except Exception:return False
