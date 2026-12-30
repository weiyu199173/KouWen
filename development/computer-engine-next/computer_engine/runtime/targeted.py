"""Targeted stop on the original Freefall task list; no second scheduler."""
from __future__ import annotations
import asyncio,json

class TargetedStopMixin:
    _selected_stop_id: int | None = None

    def _mark_selected_stopped(self, tid: int) -> None:
        task=self.tasks.get(tid)
        if task is not None:
            self.stopped.add(tid)
            self.asked.discard(tid)
            if task.status!='done':
                self.tasks.done(tid, reason='user stopped selected task')
        if self.current == tid:
            self.current = None

    def list_status(self, tid):
        if self._selected_stop_id == tid:
            self._selected_stop_id = None
            if self.stopping or self.closing:
                return super().list_status(tid)
            self._mark_selected_stopped(tid)
            self.ends.pop(tid, None)
            return 'skipped'
        return super().list_status(tid)

    async def stop(self, *args, **kwargs):
        from .native_handoff_wire import stop_handoffs
        stop_handoffs(self)
        try:
            return await super().stop(*args, **kwargs)
        finally:
            self._selected_stop_id = None

    async def _cancelled_job(self,task):
        seed=getattr(self,"_kouwen_active_c_seed",None)
        pause=getattr(seed,"_c3_user_pause",None)
        if pause is not None and pause.matches(self,task):
            from .c3_voice_control import park_task
            if await park_task(self,task,pause):return
        return await super()._cancelled_job(task)

    async def stop_task(self, tid: int, *, _handoff=None):
        if type(tid) is not int:
            raise ValueError('expected original native task id')
        from .native_handoff_wire import stop_handoffs
        if _handoff is None:
            stop_handoffs(self,tid)
        else:
            from .active_c_handoff import handoffs
            if (_handoff.prior.native_task_id!=tid
                    or handoffs(self).get((_handoff.prior.profile_ref,_handoff.prior.task_id)) is not _handoff
                    or _handoff.phase=="cancelled"):
                raise ValueError("exact internal old handoff required")
        t = self.tasks.get(tid)
        if t is None:
            raise ValueError('unknown task in this session')
        if self.current != tid:
            if self.task_state(t) != 'done':
                await self.receive(json.dumps({'type':'task.dismiss','data':{'task_id':tid}}))
            return self.describe_mcp(t)
        if self.list is None:
            if self._selected_stop_id==tid and self.job is not None and self.job.done():
                self._mark_selected_stopped(tid)
                return self.describe_mcp(t)
            # A claimed C has exactly one scheduled original job, including
            # the instant before Session.plan sets self.planning. Targeted
            # task Stop must not cancel independent microphone/ASR work.
            seed=getattr(self,"_kouwen_active_c_seed",None)
            job=getattr(self,"_kouwen_active_c_job",None)
            if seed is not None and seed._owner is self and seed._native_id==tid and job is self.job:
                if job is None or job.done():
                    raise RuntimeError("native C is transitioning; check actual task status")
                if self._selected_stop_id not in (None,tid):
                    raise RuntimeError("another native task cancellation is finishing")
                if self._selected_stop_id is None:
                    self._selected_stop_id=tid
                    seed.cancel()  # immediate gate/last-post veto
                    self.fresh_after=self.clock.now()
                    job.cancel() # original Brain.run release cleanup remains
                try:
                    await asyncio.gather(job,return_exceptions=True)
                    # Session.plan normally handles its own cancelled_job.
                    # If cancelled before entering plan, close only this id.
                    current=self.tasks.get(tid)
                    if self.current==tid or current is not None and current.status!="done":
                        self._mark_selected_stopped(tid)
                        await self.publish_tasks()
                    return self.describe_mcp(t)
                finally:
                    if self._selected_stop_id==tid:self._selected_stop_id=None
            await self.stop()
            return self.describe_mcp(t)
        job = self.job
        if job is None or job.done() or self.list_job is None or self.list_job.done():
            raise RuntimeError('native task is transitioning; check its status')
        if self._selected_stop_id not in (None, tid):
            raise RuntimeError('another native task cancellation is finishing')
        if self._selected_stop_id is None:
            self._selected_stop_id = tid
            self.fresh_after = self.clock.now()
            job.cancel()
        await asyncio.gather(job, return_exceptions=True)
        self._mark_selected_stopped(tid)
        await self.publish_tasks()
        return self.describe_mcp(t)
