"""Synthetic fixtures emitted in memory. No screen, input, HTTP server or model."""
import json
from pathlib import Path
import tempfile
import time

from desktop.assistant import delegation, visual_progress as vp
from desktop.assistant.session import Assistant
from desktop.host import Host


def _query(host):
    if not host.command({"kind": "text", "text": vp.QUERY}):
        raise AssertionError("explicit read-only local query rejected")
    end = time.monotonic() + 3
    while time.monotonic() < end:
        s = host.snapshot()
        if s["phase"] != "thinking":
            if s["replySource"] != "visual_progress" or s["receiptCurrent"] is not False:
                raise AssertionError("not a read-only progress view")
            # No task receipts, credentials, file paths or profile data are exported.
            return {k:s[k] for k in ("phase","replySource","receiptCurrent","taskId","detail")}
        time.sleep(.005)
    raise AssertionError("fixture did not settle")


def sample(state, terminal):
    with tempfile.TemporaryDirectory(prefix="kw-e-projection-") as tmp:
        file = Path(tmp)/"state.sqlite3"
        app = Assistant(file)
        task = delegation.start(app, "样本甲", "虚构任务")
        host = Host(Assistant(file), dsh_project_name="样本甲")
        try:
            record, _, fence = vp.begin_linked(app, task)
            # Exercise the real journal only. There is no driver, screen, input or action.
            finish = fence.reserve()
            if not callable(finish):
                raise AssertionError("could not create a synthetic journal entry")
            finish(state)
            if not record(terminal):
                raise AssertionError("fixture terminal declined")
            own = _query(host)
            host.dsh_project = "样本乙"
            other = _query(host)
            if task.task_id[:8] not in own["detail"] or task.task_id[:8] in other["detail"]:
                raise AssertionError("fixture scope mismatch")
            return {"own":own,"other":other}
        finally:
            try:
                host.begin_shutdown()
            finally:
                delegation.close_owned(app, task)


if __name__ == "__main__":
    print(json.dumps({"unknown":sample("unknown", "input_outcome_unknown"),
                      "goal":sample("submitted", "user_verified")}, ensure_ascii=False))
