"""Read-only UI projection from the native Freefall session's validated events.

No capture, input, permission, task admission, retries or persistence. The
caller must supply events from its existing authenticated session generation;
this is not a second protocol parser or a route to execute commands.
"""
from dataclasses import dataclass
from typing import Literal

Mode = Literal['dry-run', 'background', 'drive', 'guide']
_BUSY = frozenset({'thinking', 'acting', 'waiting', 'paused'})
_LABELS = {'Listening': 'idle', 'Idle': 'idle', 'Thinking': 'thinking',
           'Working': 'acting', 'Paused': 'paused', 'Waiting for you': 'waiting',
           'Done': 'idle', 'Error': 'failed', 'Stopped': 'idle'}


@dataclass(frozen=True)
class View:
    motion: str
    indicator: str  # none, pill, capsule
    active: int
    queued: int
    pending: tuple[str, str] | None
    text: str
    partial: bool
    model_speaking: bool
    mic_listening: bool
    transcript: str = ''
    transcript_final: bool = False
    stop_state: str = ''  # stopping, released, unverified; presentation only


class SessionPresentation:
    def __init__(self):
        self.generation = None
        self._reset()

    def _reset(self):
        self.label = 'idle'
        self._tasks = {}
        self.pending = None
        self.text = ''
        self.partial = False
        self.speaking = False
        self.mic = False
        self.onset = False
        self.live = False
        self.live_ran = False
        self.connected = False
        self.notice = ''
        self.transcript = ''
        self.transcript_final = False
        self.stop_state = ''
        self._stop_id = None

    def begin(self, generation):
        self.generation = generation
        self._reset()
        self.connected = True

    def close(self, generation):
        if generation != self.generation:
            return False
        self._reset()
        self.generation = None
        return True

    def microphone(self, generation, *, open, speech):
        if not self.connected or generation != self.generation:
            return False
        self.mic = bool(open)
        self.onset = self.mic and bool(speech)
        return True

    def playback(self, generation, *, speaking):
        """Actual audio player callback, never inferred from text generation."""
        if not self.connected or generation != self.generation:
            return False
        self.speaking = bool(speaking)
        return True

    def user_transcript(self, generation, text, *, final):
        """Local UI snapshot only; never submit a request or repeat ASR."""
        if not self.connected or generation != self.generation:
            return False
        self.transcript = text
        self.transcript_final = bool(final)
        return True

    def request_resolved(self, generation, kind, request_id):
        """Native client's actual close/answer/timeout callback; does not answer."""
        if not self.connected or generation != self.generation or self.pending != (kind, request_id):
            return False
        self.pending = None
        return True

    def native_stop(self, generation, phase, stop_id=None):
        """Project existing native Stop callbacks; never request/perform Stop.

        `released` means the native owner's input release was confirmed, not
        that any requested effect succeeded or every task finished. A later
        genuine new-turn callback resets this presentation latch.
        """
        if not self.connected or generation != self.generation:
            return False
        if phase == 'stopping' and stop_id is not None:
            self._stop_id = stop_id
            self.stop_state = phase
        elif (phase in ('released', 'unverified') and stop_id == self._stop_id
              and (self.stop_state == 'stopping' or (self.stop_state == 'unverified' and phase == 'released'))):
            self.stop_state = phase
        elif phase == 'new_turn':
            self.stop_state = ''
            self._stop_id = None
            if self.label == 'paused':
                self.label = 'idle'
        else:
            return False
        return True

    def event(self, generation, type_, data):
        if not self.connected or generation != self.generation:
            return False
        if type_ == 'computer.label.updated':
            self.label = _LABELS.get(data['label'], 'uncertain')
            if self.label in ('thinking','acting'):
                self.notice = ''
        elif type_ == 'task.updated':
            tid = str(data['task_id'])
            if data['state'] in ('active', 'queued'):
                self._tasks[tid] = data['state']
            else:
                retired=self._tasks.pop(tid, None)
                if retired is not None and not self._tasks and data['state'] in ('done','failed','stopped','cancelled') and self.label in ('acting','thinking','waiting'):
                    self.label='idle'
            # done means task lifecycle ended, not independently verified effect.
        elif type_ in ('drive.request', 'confirm.request'):
            key = 'request_id' if type_ == 'drive.request' else 'confirm_id'
            self.pending = ('drive' if key == 'request_id' else 'confirm', data[key])
        elif type_ == 'drive.answered':
            if self.pending == ('drive', data['request_id']):
                self.pending = None
        elif type_ == 'say.partial':
            if data.get('withdrawn') is True:
                if self.partial:
                    self.text = ''; self.partial = False
            else:
                self.text = data['text']; self.partial = True
        elif type_ == 'say':
            self.text = data['text']; self.partial = False
        elif type_ == 'error':
            code = data.get('code')
            # Do not mislabel unknown side effects as safe or successful.
            self.label = 'uncertain' if code == 'unverified' else 'failed'
            self.notice = {'unverified':'结果待确认','audio':'没听清','audio_busy':'正在转写',
                           'audio_empty':'没听到声音','capture_start':'屏幕连接中断',
                           'timeout':'任务超时','stuck':'任务未完成','max_turns':'任务未完成'}.get(code,'本次未完成')
        elif type_ == 'live.state':
            self.live = data['on']
            if self.live:
                self.live_ran = True
                if self.notice in ('实时语音未启动','实时语音已结束'):
                    self.notice = ''
                    self.label = 'idle'
            else:
                self.onset = False
                if data.get('error'):
                    self.label = 'failed'
                    self.notice = '实时语音已结束' if self.live_ran else '实时语音未启动'
                self.live_ran = False
        elif type_ == 'live.transcript' and self.live:
            # The typed role matters. Cumulative snapshots replace, never
            # concatenate or infer that text was played. The native session
            # continues to own the actual request and voice pipeline.
            if data['role'] == 'user':
                self.transcript = data['text']; self.transcript_final = data.get('final',False)
            elif data['role'] == 'agent':
                self.text = data['text']; self.partial = not data.get('final',False)
            else:return False
        elif type_ == 'live.activity' and self.live:
            # Agent activity is model-side, not proof of acoustic output.
            if data['who'] == 'user':
                self.onset = self.mic and data['active']
        else:
            return False
        return True

    def snapshot(self, companion_visible=True):
        active = sum(s == 'active' for s in self._tasks.values())
        queued = sum(s == 'queued' for s in self._tasks.values())
        busy = (self.label in _BUSY and not self.stop_state) or active > 0 or queued > 0 or self.pending is not None or self.stop_state == 'stopping'
        # Native Freefall retains error/uncertain feedback even when the
        # companion is hidden. A visible capsule is not proof of execution.
        terminal_notice = self.label in ('failed', 'uncertain') or self.stop_state == 'unverified'
        indicator = ('pill' if companion_visible else 'capsule') if busy or terminal_notice else 'none'
        if not self.connected:
            motion = 'uncertain'
        elif self.stop_state == 'stopping':
            motion = 'stop'
        elif self.stop_state == 'unverified':
            motion = 'hold'
        elif self.stop_state == 'released':
            # A lingering task projection is not proof of ongoing input or
            # final completion. Preserve its count; do not claim success.
            motion = 'hold' if active or queued or self.pending else 'idle'
        elif self.pending:
            motion = 'approve'
        elif self.label == 'paused':
            motion = 'hold'
        elif self.label in ('acting', 'thinking', 'waiting', 'failed', 'uncertain'):
            motion = {'acting':'act','thinking':'think','waiting':'hold','failed':'fail','uncertain':'hold'}[self.label]
        elif active or queued:
            motion = 'think'
        elif self.onset:
            motion = 'listen'
        elif self.speaking:
            motion = 'speak'
        else:
            motion = 'idle'
        stop_text = {'stopping':'正在停止','released':'已停止输入','unverified':'停止结果待确认'}.get(self.stop_state, '')
        return View(motion, indicator, active, queued, self.pending, stop_text or self.notice or self.text,
                    self.partial and not self.notice and not stop_text, self.speaking, self.mic,
                    self.transcript,self.transcript_final,self.stop_state)
