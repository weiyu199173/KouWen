"""Strict local-ASR wake matching for 虚空叩问. Never identifies a speaker or grants permission."""
from dataclasses import dataclass
import re

ASSISTANT_NAME = "虚空叩问"
WAKE_PHRASES = ("你好虚空", "你好叩问", "帮忙叩问", "叩问帮我")

# Accept ASR punctuation/spacing around the two words. Do not correct sounds or infer missing characters.
_LEAD = re.compile(
    r"\A(?P<p1>你[ \t]*好[ \t，,、]*虚[ \t]*空)"
    r"|\A(?P<p2>你[ \t]*好[ \t，,、]*叩[ \t]*问)"
    r"|\A(?P<p3>帮[ \t]*忙[ \t，,、]*叩[ \t]*问)"
    r"|\A(?P<p4>叩[ \t]*问[ \t，,、]*帮[ \t]*我)"
)
_SOFT = " \t，,、：:"
_END = "。.!！?？…"
_STRIP_REPEATED = re.compile(r"[ \t，,、：:]")
# No transcript can exclude a live/media replay of the exact phrase. These are
# only deterministic text guards, deliberately biased toward not waking.
_META = re.compile(
    r"^(?:"
    r"不是|并非|不要|还不要|先不要|别|不用|用不着|不必|无需|无须|勿|请勿|请别|请不要|"
    r"请先别|先别|禁止|不能|不可以|没有|没说|没叫|不叫|不想|不需要|只是在|只是|仅是|"
    r"的(?:意思|读音|名字|称呼|唤醒)|"
    r"是不是|是什么|是|叫作|叫做|这(?:四个字|句话|几个字|句|个名字|个唤醒词)|"
    r"几(?:个字|个音节)|"
    r"唤醒词|唤醒语|口令|触发词|关键词|举例|例如|比如|"
    r"我(?:刚才|之前|曾经|在|说的|说过|没说|没有|不是)|有人(?:说|喊|叫)|"
    r"复述|模仿|引用|重复(?:这|一遍|一次|一下|一下这个|说过的)|"
    r"[“”‘’\"'「」『』]|\[(?:speaker|说话人)|\((?:speaker|说话人)|"
    r"(?:speaker[ \t]*[0-9]|说话人[ \t]*[0-9一二三])"
    r")", re.IGNORECASE
)
# A comma/colon is not always present in streaming ASR. Unseparated suffixes
# still need a recognizable start to reduce false activations on ordinary mentions.
_REQUEST_START = re.compile(
    r"^(?:请|帮|给|替|为我|跟我|和我|把|让我|我要|我想|能否|能不能|可以|"
    r"先|再|继续|立即|立刻|现在|今天|明天|今晚|明早|待会|十分钟后|"
    r"打开|关闭|算|计算|做|写|读|查|找|看|列|加|减|乘|除|"
    r"说|问|答|整理|搜索|总结|概括|翻译|解释|比较|设置|建立|新建|生成|"
    r"复制|保存|编辑|播放|显示|换|切换|提醒|记得|记住|记录|记下|停止|停下|暂停|取消|"
    r"启动|开始|读取|告诉|返回|检查|发送|发给|移动|选择)"
)


@dataclass(frozen=True, slots=True)
class WakeMatch:
    phrase: str
    command: str | None = None

    @property
    def capture_next(self) -> bool:
        return self.command is None


def match_wake(transcript: str) -> WakeMatch | None:
    """Only consume a finalized, single-utterance local transcript.

    A result starts an attentive/capture round; it is never an approval, verified
    live speaker, verified liveness, or authorization to read screen or run actions.
    """
    if not isinstance(transcript, str) or len(transcript) > 2048:
        return None
    raw = transcript.strip()
    if not raw or any(c in raw for c in "\r\n\v\f\x85\u2028\u2029\x00"):
        return None
    lead = _LEAD.match(raw)
    if not lead:
        return None
    phrase = WAKE_PHRASES[int(lead.lastgroup[1:]) - 1]
    tail = raw[lead.end():]
    suffix = tail.lstrip(_SOFT)
    if not suffix or not suffix.strip(_END + _SOFT):
        return WakeMatch(phrase)

    # The recognizer often chooses a comma between wake and command. A completed
    # sentence or speaker-label before unrelated text isn't the same utterance.
    if suffix[0] in _END or len(suffix.strip(_END + _SOFT)) < 2:
        return None
    if _META.match(suffix):
        return None
    compact = _STRIP_REPEATED.sub("", suffix)
    if any(keyword in compact for keyword in WAKE_PHRASES):
        return None
    has_separator = len(suffix) < len(tail)
    if not has_separator:
        # “叩问帮我算...” already includes the imperative, so "这个周末..." and
        # "明天..." work while obvious possessive continuations remain blocked.
        if phrase == "叩问帮我" and suffix.startswith(("的", "了", "过", "吧", "嘛")):
            return None
        if not _REQUEST_START.match(suffix) and not (phrase == "叩问帮我" and suffix.startswith("这个")):
            return None
    if re.search(r"(?:^|[：:，,。])\s*(?:说话人\s*[0-9一二三]|speaker\s*[0-9])\s*[:：]", suffix, re.IGNORECASE):
        return None
    return WakeMatch(phrase, suffix)

