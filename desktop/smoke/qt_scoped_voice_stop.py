"""Standalone engineering widget: no loader, app wiring, Web or real mic.

The product's Windows panel hides during execution. This independent widget
can only point at the fixed benign QA calculator task, in a separate Host with
resident voice absent. The fixture owner supplies an explicitly synthetic
capture factory; there is no default factory, CLI route, or hardware fallback.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import threading
import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from desktop.voice.deliberate_stop import WINDOW_S
from desktop.voice.mic import Capture
from desktop.voice.scoped_stop import ScopedVoiceStop

FIXED_ARGS = (38, "*", 22)


class _PhysicalPathButton(QPushButton):
    """A real Qt press/release path, not `.clicked.emit()`/DOM/model text.

    Qt spontaneous events are not a platform authentication or liveness
    signal. QTest can drive this path deliberately in engineering tests.
    """
    deliberate = Signal()

    def __init__(self,text,parent):
        super().__init__(text,parent)
        self._pressed_here = False

    def mousePressEvent(self,event):
        self._pressed_here = (event.spontaneous() and event.button()==Qt.MouseButton.LeftButton
                              and self.isVisible() and self.isEnabled()
                              and self.rect().contains(event.position().toPoint()))
        super().mousePressEvent(event)

    def mouseReleaseEvent(self,event):
        local = (self._pressed_here and self.isDown() and self.isVisible() and self.isEnabled()
                 and event.spontaneous() and event.button()==Qt.MouseButton.LeftButton
                 and self.rect().contains(event.position().toPoint()))
        self._pressed_here = False
        super().mouseReleaseEvent(event)
        if local:
            self.deliberate.emit()

    def hideEvent(self,event):
        self._pressed_here = False
        super().hideEvent(event)


@dataclass(frozen=True, slots=True, eq=False)
class _Attempt:
    task: object
    cancel: object
    pressed_at: float
    revoked: threading.Event = field(default_factory=threading.Event,repr=False)


class QtScopedVoiceStopFixture(QWidget):
    _settled = Signal(object,str)

    def __init__(self, host, *, enabled=False, synthetic_capture=None, synthetic_decode=None,
                 clock=time.monotonic):
        super().__init__()
        self._host = host
        self._clock = clock
        self._enabled = enabled is True and callable(synthetic_capture) and callable(synthetic_decode)
        self._open = synthetic_capture
        self._decode = synthetic_decode
        self._shown = None
        self._attempt = None
        self._worker = None
        self.setWindowTitle("工程验收 · 单任务语音停止")
        self.task_label = QLabel(self)
        self.status = QLabel("未开启；不使用真实麦克风。",self)
        self.status.setWordWrap(True)
        self.arm = _PhysicalPathButton("仅本项：听一次停止（合成，5 秒）",self)
        self.manual = QPushButton("立即手动停止本项",self)
        self.arm.setEnabled(False)
        self.manual.setEnabled(False)
        layout=QVBoxLayout(self)
        for obj in (self.task_label,self.status,self.arm,self.manual):
            layout.addWidget(obj)
        self.arm.deliberate.connect(self._press)
        self.manual.clicked.connect(self._manual)
        self._settled.connect(self._worker_done,Qt.ConnectionType.QueuedConnection)
        self._poll=QTimer(self)
        self._poll.setInterval(30)
        self._poll.timeout.connect(self._refresh)

    def _active_locked(self):
        host=self._host
        task=host.task
        return (task if not host._closing and host.phase=="acting"
                and not host.cancel.is_set() and task is not None
                and task.kind=="calculator" and task.args==FIXED_ARGS else None)

    def _valid_locked(self,a):
        return (not a.revoked.is_set() and self._active_locked() is a.task and self._host.voice is None
                and self._host.cancel is a.cancel and 0 <= self._clock()-a.pressed_at < WINDOW_S)

    def _refresh(self):
        visible=self.isVisible()
        with self._host.lock:
            active=self._active_locked() if visible else None
            dedicated=self._host.voice is None
            self._shown=active
            if self._attempt and (active is None or not self._valid_locked(self._attempt)):
                self._attempt.revoked.set()
        self.task_label.setText("已批准、正在执行：38 × 22（固定工程试算）" if active else "无可用的本机固定工程任务。")
        self.arm.setEnabled(self._enabled and dedicated and active is not None and self._attempt is None)
        self.manual.setEnabled(active is not None)

    def showEvent(self,event):
        super().showEvent(event)
        self._refresh()
        self._poll.start()

    def hideEvent(self,event):
        self._poll.stop()
        with self._host.lock:
            self._shown=None
            if self._attempt is not None:
                self._attempt.revoked.set()  # order revocation against Host's exact Stop decision
        self.arm.setEnabled(False)
        self.manual.setEnabled(False)
        super().hideEvent(event)

    def _press(self):
        if not self._enabled or self._attempt is not None or not self.isVisible():
            return
        with self._host.lock:
            task=self._active_locked()
            if task is None or task is not self._shown or self._host.voice is not None:
                return
            a=_Attempt(task,self._host.cancel,self._clock())
            self._attempt=a
        self.arm.setEnabled(False)
        self.status.setText("已开启一次工程监听；等待合成录音。")
        self._worker=threading.Thread(target=self._run,args=(a,),name="qt-synthetic-voice-stop",daemon=True)
        self._worker.start()

    def _run(self,a):
        report="未发出本次语音停止请求。"
        capture=None
        delegated=False
        try:
            with self._host.lock:
                if not self._valid_locked(a):
                    return
            candidate=self._open(a.revoked)
            if type(candidate) is not Capture or candidate._external is not a.revoked:
                return  # a foreign capture does not belong to this widget; never close it
            capture=candidate
            with self._host.lock:
                if not self._valid_locked(a):
                    return
            bridge=ScopedVoiceStop(self._host,capture,self._decode,clock=self._clock)
            if not bridge.arm_from_native_control(a.task.id,pressed_at=a.pressed_at):
                return
            delegated=True  # the existing bridge always closes its dedicated input
            if bridge.run_on_worker():
                report="已发出本机停止请求；尚未确认执行器已停止。"
        except Exception:
            report="工程录音不可用或退出未确认；请查看独立任务回执。"
        finally:
            if type(capture) is Capture and not delegated:
                try:
                    capture.close()
                except Exception:
                    report="工程录音退出未确认；没有发出语音停止请求。"
            try:
                self._settled.emit(a,report)
            except RuntimeError:
                pass  # widget was destroyed; no replay on another widget

    def _worker_done(self,a,report):
        if self._attempt is not a:
            return
        self._attempt=None
        if self.isVisible():
            with self._host.lock:
                awaiting = self._host.task is a.task and self._host.phase == "stopping"
            if awaiting:
                self.status.setText("已发出本机停止请求；尚未确认执行器已停止。")
            else:
                self.status.setText(report if not a.revoked.is_set() else "已结束本次工程监听；请查看独立任务回执。")
            self._refresh()

    def _manual(self,*_):
        # No capture, ASR, worker join or system probe before the existing stop.
        with self._host.lock:
            if self._attempt is not None:
                self._attempt.revoked.set()
            task=self._active_locked()
            if task is not None and task is self._shown:
                self._host.stop(task.id)
        self._refresh()
