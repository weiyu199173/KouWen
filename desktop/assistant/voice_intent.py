"""One text-only DSH turn can propose a voice intent, never a capability.

This contract is used by the isolated continuous source fixture, not the
regular text or voice chat paths. No extra model/classification request.
Model output is untrusted; invalid output is a visible clarification.
"""
from dataclasses import dataclass
import json
import unicodedata


def _text(value,limit):
    return (type(value) is str and value==value.strip() and 0<len(value)<=limit
            and not any(unicodedata.category(c) in ('Cc','Cf','Cs','Zl','Zp') for c in value))


@dataclass(frozen=True,slots=True)
class VoiceIntent:
    text:str
    prior_goal:str|None
    original_goal:str|None=None

    def prompt(self):
        if (not _text(self.text,1200) or self.prior_goal is not None and not _text(self.prior_goal,1200)
                or self.original_goal is not None and not _text(self.original_goal,1200)
                or (self.prior_goal is None)!=(self.original_goal is None)):
            return None
        # This is a text-only candidate, bound to the original Host root.
        # No model prose can grant screen, input, provider or new scope.
        payload={"schema":"xukong.voice.intent.v1","mode":"control","authorized_scope":"本机虚构文字建议；无电脑输入、屏幕或真实模型权限",
                 "utterance":self.text,"existing_goal":self.prior_goal,"original_goal":self.original_goal,
                 "instruction":("根据完整语句只给本轮意图候选，不猜半句，不执行、不授权限。"
                    "仅输出 JSON 对象，恰好两个字段 kind 和 message。kind 为 "
                    +("task" if self.prior_goal is None else "revise")
                    +"（清楚的新目标或对当前目标的改口）、clarify（含糊、越界或不完整，请提问）、reply（仅文字答复）、stop_candidate（仍需核对停止意图）。"
                    "message 仅简短普通文字，不包含命令/工具调用。")}
        result=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
        return result if len(result)<=2000 else None

    def parse(self,answer):
        if type(answer) is not str or not 0<len(answer)<=2000:return None
        def exact(pairs):
            out={}
            for key,value in pairs:
                if key in out:raise ValueError('duplicate field')
                out[key]=value
            return out
        try:data=json.loads(answer,object_pairs_hook=exact)
        except (ValueError,TypeError,RecursionError):return None
        if type(data) is not dict or set(data)!={'kind','message'} or not _text(data['message'],500):return None
        accepted='task' if self.prior_goal is None else 'revise'
        if type(data['kind']) is not str or data['kind'] not in (accepted,'clarify','reply','stop_candidate'):
            return None
        kind=data['kind']
        # No goal override, no coordinates, no tool declaration, no execution,
        # no grant or remote Stop based on a model's classification alone.
        if kind==accepted:return 'proposal','DSH 语音意图候选（未执行、未授予电脑权限） · '+data['message']
        if kind=='stop_candidate':return 'clarify','停止意图尚需明确，请直接说「停止」或点原停止任务。没有因模型判词执行。'
        if kind=='clarify':return 'clarify','DSH 需要澄清（没有执行） · '+data['message']
        return 'reply','DSH 语音文字答复（没有执行） · '+data['message']
