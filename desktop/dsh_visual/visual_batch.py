"""One explicit owned-window visual batch; not a general model/desktop grant.

A local application owner issues this ticket only after a fresh local private
approval. The independently approved original scope/step gates remain
mandatory. Counters are conservative request-attempt counts, never cost or
remote deletion guarantees. No key, raw media, goal prose or provider body is
reported or persisted here.
"""
from hashlib import sha256
from hmac import compare_digest
from threading import Event, Lock
import math
import time

from desktop.control.loop import Frame
from desktop.control.readback import HOST_MONOTONIC
from .native import Surface

GOAL='点击本次虚构测试窗口中的浅色长方形按钮，使右下角红色方块变绿；只允许一次点击，并重新观察确认。'
CONFIRMATION='同意本次DeepSeek两次视觉判断'
DISCLOSURE=(
    '本次仅 DeepSeek 官方 deepseek-flash，专属虚构测试窗口操作前与操作后必要的两幅当前图。'
    '最多2次 Files 上传尝试、2次 Messages 模型判断，各最多1024输出token／关闭思考模式；'
    '同一服务404时仅允许同一净化图内联，不自动重试或重定向。初始文字和指认素材本机处理，'
    '不上传真人原音、其他窗口或本机身份。Files请求7天过期；服务可能保留内容和计费，'
    '不是美元硬上限，不能撤回已发内容。单一明确目标、最多1次逐步核准点击，'
    '停止/改口/换窗立即阻断后续；只有新画面另行核实才可报告目标达成。'
    '本次局部批准自确认起最长120秒，不续期。'
)
FILES='/v1/files'
MESSAGES='/v1/messages'


class VisualBatch:
    def __init__(self,goal,confirmation,*,expected_surface,voice_check,clock=time.monotonic,
                 button=(18,32,146,45),marker=(184,99,32,32),
                 before=(0xa3,0x3a,0x36),after=(0x26,0x99,0x5b)):
        if (goal!=GOAL or confirmation!=CONFIRMATION or type(expected_surface) is not Surface
                or not callable(voice_check) or not callable(clock)):
            raise ValueError('explicit exact test goal and local batch confirmation required')
        for region in (button,marker):
            if (type(region) is not tuple or len(region)!=4 or any(type(x) is not int for x in region)
                    or region[0]<0 or region[1]<0 or region[2]<=0 or region[3]<=0
                    or region[0]+region[2]>expected_surface.width or region[1]+region[3]>expected_surface.height):
                raise ValueError('dedicated owned test target geometry required')
        if before==after or any(type(rgb) is not tuple or len(rgb)!=3 or any(type(x) is not int or not 0<=x<=255 for x in rgb) for rgb in (before,after)):
            raise ValueError('distinct dedicated local target marker required')
        self._button,self._marker,self._before,self._after=button,marker,before,after
        self._goal=sha256(goal.encode('utf-8')).digest()
        self._expected_surface=expected_surface
        self._voice_check=voice_check
        self._clock=clock
        self._deadline=clock()+120.
        self._lock=Lock()
        self._revoked=Event()
        self._bound=None
        self._turns=[]
        self._counts={FILES:0,MESSAGES:0}
        self._replies={FILES:0,MESSAGES:0}
        self._input_attempted=False
        self._completed_at=None

    def bind(self,attempt,scope):
        """Called once by the original Host at independent input grant."""
        with self._lock:
            task=attempt.task
            if (self._bound is not None or self._revoked.is_set() or self._clock()>=self._deadline
                    or task.goal!=task.original_goal
                    or not compare_digest(sha256(task.goal.encode('utf8')).digest(),self._goal)
                    or scope.provider.real_batch_only is not True or scope.provider.point_then_input
                    or scope.provider.owned_window_only is not True or scope.provider.destination.batch is not self
                    or scope.mode!='input' or scope.used or attempt.scope is not scope
                    or type(scope.surface) is not Surface or scope.surface!=self._expected_surface
                    or attempt.stop.is_set() or scope.stop.is_set()
                    or self._voice_check(attempt.app,task) is not True):
                return False
            self._bound=(attempt,task,scope,scope.surface,task.task_id,task.revision)
            return True

    def _live(self):
        if self._revoked.is_set() or self._bound is None or self._clock()>=self._deadline:return False
        attempt,task,scope,surface,tid,rev=self._bound
        return (attempt.task is task and attempt.scope is scope and not attempt.stop.is_set()
                and not scope.stop.is_set() and scope.used and scope.mode=='input'
                and scope.surface==surface and task.task_id==tid and task.revision==rev
                and self._voice_check(attempt.app,task) is True
                and self._clock()<min(scope.active_until,scope.page_until))

    @staticmethod
    def _again(frame,surface):
        return (type(frame) is Frame and frame.focus==surface.focus and frame.target_scope==surface.witness()
                and frame.width==surface.width and frame.height==surface.height
                and frame.clock_domain==HOST_MONOTONIC and type(frame.png) is bytes and bool(frame.png)
                and type(frame.captured) in (float,int) and math.isfinite(frame.captured))

    def _marker_is(self,frame,rgb):
        from PIL import Image
        from io import BytesIO
        x,y,w,h=self._marker
        try:
            with Image.open(BytesIO(frame.png),formats=('PNG',)) as image:
                return (image.size==(frame.width,frame.height) and image.n_frames==1 and
                        image.convert('RGB').getpixel((x+w//2,y+h//2))==rgb)
        except (OSError,ValueError):return False

    def begin_turn(self,task,frame):
        """Consume one of the two decisions, before a relay is opened."""
        with self._lock:
            if not self._live() or self._bound[1] is not task or len(self._turns)>=2:return None
            surface=self._bound[3]
            if not self._again(frame,surface) or not 0<=self._clock()-frame.captured<25:return None
            digest=sha256(frame.png).digest()
            if not self._marker_is(frame,self._after if self._turns else self._before):return None
            if self._turns:
                previous=self._turns[0]
                if (self._completed_at is None or frame.captured<=self._completed_at
                        or digest==previous['digest'] or previous['reply'].get(MESSAGES)!=200):
                    return None
            token=object()
            self._turns.append(dict(token=token,stamp=frame.captured,digest=digest,attempted=set(),reply={}))
            return token

    def _turn(self,token):
        return next((t for t in self._turns if t['token'] is token),None)

    def wire_attempt(self,token,path):
        """Last-hop non-waiting reservation immediately before HTTPS request.
        Never refund a possibly submitted write or retry a lost response.
        """
        if not self._lock.acquire(blocking=False):return False
        try:
            t=self._turn(token)
            if (not self._live() or t is None or t is not self._turns[-1] or path not in self._counts
                    or self._counts[path]>=2 or path in t['attempted']
                    or (path==MESSAGES and t['reply'].get(FILES) not in (200,404))):
                return False
            t['attempted'].add(path);self._counts[path]+=1
            return True
        finally:self._lock.release()

    def wire_reply(self,token,path,status):
        """Record only a validated reply. Actual network failures remain attempts."""
        if not self._lock.acquire(blocking=False):return False
        try:
            t=self._turn(token)
            if (not self._live() or t is None or t is not self._turns[-1] or path not in t['attempted']
                    or path in t['reply'] or type(status) is not int
                    or (status not in (200,404) if path==FILES else status!=200)):
                return False
            t['reply'][path]=status;self._replies[path]+=1
            return True
        finally:self._lock.release()

    def _button_click(self,choice):
        x,y,w,h=self._button
        return (type(choice) is dict and choice.get('action')=='click'
                and type(choice.get('x')) is int and type(choice.get('y')) is int
                and x<=choice['x']<x+w and y<=choice['y']<y+h)

    def proposal_allowed(self,scope,frame,choice):
        # Additional exact toy-target veto BEFORE showing any step as
        # approvable. This is not computer vision or an action selector.
        with self._lock:
            if (not self._live() or self._bound[2] is not scope or not self._turns
                    or not self._again(frame,self._bound[3]) or self._turns[-1]['stamp']!=frame.captured
                    or self._turns[-1]['reply'].get(MESSAGES)!=200 or sha256(frame.png).digest()!=self._turns[-1]['digest']):return False
            action=choice.get('action') if type(choice) is dict else None
            if len(self._turns)==1:return self._button_click(choice)
            return (action=='done' and self._completed_at is not None
                    and frame.captured>self._completed_at and self._marker_is(frame,self._after))

    def reserve_input(self,scope,frame,choice):
        """Not an input permission. Additional one-click budget veto only."""
        with self._lock:
            if (not self._live() or self._bound[2] is not scope or self._input_attempted
                    or len(self._turns)!=1 or self._turns[0]['reply'].get(MESSAGES)!=200
                    or not self._again(frame,self._bound[3])
                    or frame.captured!=self._turns[0]['stamp'] or sha256(frame.png).digest()!=self._turns[0]['digest']
                    or not self._button_click(choice)):
                return False
            self._input_attempted=True
            return True

    def input_submitted(self,scope):
        """Only after existing native apply and durable dispatch receipt returned."""
        with self._lock:
            if not self._live() or self._bound[2] is not scope or not self._input_attempted or self._completed_at is not None:
                return False
            self._completed_at=self._clock()
            return True

    def revoke(self,scope=None):
        if scope is None or self._bound is not None and self._bound[2] is scope:
            self._revoked.set()

    def report(self):
        with self._lock:
            return dict(model_decisions=len(self._turns),files_attempted=self._counts[FILES],
                        messages_attempted=self._counts[MESSAGES],files_replies=self._replies[FILES],
                        messages_replies=self._replies[MESSAGES],input_attempted=self._input_attempted,
                        input_submitted=self._completed_at is not None,retired=self._revoked.is_set())
