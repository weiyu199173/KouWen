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
        try:
            return await super().stop(*args, **kwargs)
        finally:
            self._selected_stop_id = None

    async def stop_task(self, tid: int):
        if type(tid) is not int:
            raise ValueError('expected original native task id')
        t = self.tasks.get(tid)
        if t is None:
            raise ValueError('unknown task in this session')
        if self.current != tid:
            if self.task_state(t) != 'done':
                await self.receive(json.dumps({'type':'task.dismiss','data':{'task_id':tid}}))
            return self.describe_mcp(t)
        if self.list is None:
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
