"""One locally confirmed production Team goal; no permission from chat content.

This initial developer CLI seam is not a general license or settings UI.
The approved text is retained only as a digest in this ticket, never sent or
used to reconstruct it. The original Host later binds exact task/revision/turn.
"""
import getpass
import hashlib
import hmac
import re
import sys
import threading
import time
import warnings

TEAM_DISCLOSURE = (
    "本次只允许一个明确文字 Team 委托，经 DeepSeek 官方 API（含模型目录查询）处理；"
    "最多20次整树模型流请求、每次最多512输出token、最多两直接子智能体及两内部任务。"
    "实际网络请求数及金额不等于这些上限，对话和子任务内容可能计费或由服务留存；"
    "不读取文件、图像、麦克风，不允许系统输入；停止阻断本机后续，无法撤回已经发送的内容。"
    "在原小黑洞中重新输入相同目标并主动发送，120秒内仅一次。"
)


def _digest(goal):
    return hashlib.sha256(goal.encode("utf-8")).digest()


class TeamCloudConsent:
    def __init__(self, goal, confirmation, *, clock=time.monotonic):
        if (type(goal) is not str or not goal.strip() or goal.strip()!=goal or len(goal)>1990
                or goal.startswith("续办") or confirmation!="同意本轮DeepSeek团队费用"):
            raise ValueError("未取得本轮确切文字及费用同意。未启用团队。")
        self._goal = _digest(goal)
        self._clock=clock
        self._deadline=clock()+120
        self._lock=threading.Lock()
        self._bound=None
        self._sent=False

    @classmethod
    def from_terminal(cls):
        # The original native pet still submits the task; this explicit local
        # developer-only capability setup is separate from Send and cannot
        # be satisfied merely by a key, --dsh-team, or browser JSON.
        if not sys.stdin.isatty() or not sys.stderr.isatty():
            raise ValueError("团队需要本机明确确认本轮目标和费用；无私有交互终端，未启用。")
        print(TEAM_DISCLOSURE,file=sys.stderr,flush=True)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error",getpass.GetPassWarning)
                goal=getpass.getpass("请在本机输入待授权的确切目标（不含 DSH 前缀）：")
            confirmation=input("若同意上述本轮范围，请输入「同意本轮DeepSeek团队费用」：")
            return cls(goal,confirmation)
        except (EOFError,KeyboardInterrupt,getpass.GetPassWarning):
            raise ValueError("未确认本轮目标及费用，未启用团队。") from None

    def can_accept(self,goal):
        with self._lock:
            return (type(goal) is str and self._bound is None and self._clock()<self._deadline
                    and hmac.compare_digest(_digest(goal),self._goal))

    def bind(self,goal,task_id,revision,turn):
        with self._lock:
            if (type(goal) is not str or self._bound is not None or self._clock()>=self._deadline
                    or not hmac.compare_digest(_digest(goal),self._goal)
                    or type(task_id) is not str or re.fullmatch(r"[a-f0-9]{32}",task_id) is None
                    or type(revision) is not int or not 0<revision<2**53
                    or type(turn) is not int or not 0<turn<2**53):
                return False
            self._bound=(task_id,revision,turn)
            return True

    def can_send_bound(self,task_id,revision,turn):
        """Check the original confirmation deadline again before pipe admission."""
        with self._lock:
            return not self._sent and self._bound==(task_id,revision,turn) and self._clock()<self._deadline

    def allow_payload(self,goal,task_id,revision,turn,*,consume=False):
        """The private exchange itself must reject unbound/reused payloads."""
        with self._lock:
            approved=(type(goal) is str and not self._sent and self._bound==(task_id,revision,turn)
                      and self._clock()<self._deadline and hmac.compare_digest(_digest(goal),self._goal))
            if approved and consume:self._sent=True
            return approved


def disable_team_core_dumps():
    """Real Team startup only, before any worker or server thread; no system settings."""
    import resource
    try:
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        if resource.getrlimit(resource.RLIMIT_CORE)!=(0,0):
            raise ValueError
    except (OSError,ValueError):
        raise ValueError("无法关闭本次Team进程的core dump，未启用真实协作。") from None
