"""Private child of the Node QA. Real Host; bounded fictional model/mic only."""
import json
import sys
from threading import Event

from desktop.grounding.test_order_pet_preview import serve

REQUESTS = {"甲": "讲讲虚构灯塔甲", "乙": "讲讲虚构灯塔乙"}
REPLIES = {"甲": "这是虚构灯塔甲的迟到回答。", "乙": "这是虚构灯塔乙的普通回答。"}


class LocalFixture:
    def __init__(self):
        self.gates = {tag: Event() for tag in REQUESTS}

    def complete(self, messages, *, cloud_consent):
        assert cloud_consent is False
        tag = next(tag for tag, request in REQUESTS.items() if request == messages[-1]["content"])
        if not self.gates[tag].wait(8):
            raise TimeoutError("synthetic test responder timed out")
        return REPLIES[tag]


class CountingVoice:
    def __init__(self):
        self.owner = object()
        self.calls = 0

    def view(self):
        return {"available": True, "active": True, "stage": "wake", "hint": "", "captureRevision": 3}

    def try_draft_view(self):
        return self.view(), self.owner, False, None

    def set_capture_target(self, _enabled, _expected):
        self.calls += 1
        raise AssertionError("scoped Stop must not change the fictional microphone")


class StateReadBarrier:
    """Hold exactly one real state read after Host captures the task, QA only."""
    def __init__(self, normal_due):
        self.arm_read, self.entered, self.unlock = Event(), Event(), Event()
        self.normal_due = normal_due

    def due(self):
        if self.arm_read.is_set():
            self.arm_read.clear()
            self.entered.set()
            if not self.unlock.wait(3):
                raise TimeoutError("test state snapshot barrier timed out")
        return self.normal_due()

    def stage(self, name):
        if name == "arm_state":
            self.entered.clear()
            self.unlock.clear()
            self.arm_read.set()
        elif name == "state_entered":
            return {"entered":self.entered.wait(1)}
        elif name == "release_state":
            self.release()
        else:
            return None
        return {}

    def release(self):
        self.unlock.set()


def main():
    model = LocalFixture()
    with serve() as (core, server):
        core.assistant.local_model = model
        voice = core.voice = CountingVoice()
        barrier = StateReadBarrier(core.assistant.due)
        core.assistant.due = barrier.due
        # Bootstrap over child stdin/stdout only; never log the ephemeral local key.
        print(json.dumps({"origin": server.origin, "key": server.token}), flush=True)
        try:
            for line in sys.stdin:
                cmd = json.loads(line)
                if cmd["kind"] == "release":
                    model.gates[cmd["tag"]].set()
                    result = {}
                elif cmd["kind"] == "native_stop":
                    result = {"ok": core.stop_current()}
                elif (result := barrier.stage(cmd["kind"])) is not None:
                    pass
                elif cmd["kind"] == "check":
                    with core.assistant._db() as conn:
                        bodies = set(row[0] for row in conn.execute("SELECT body FROM recent"))
                    result = {"micChanges": voice.calls, "aStored": REPLIES["甲"] in bodies,
                              "bStored": REPLIES["乙"] in bodies}
                else:
                    raise AssertionError("command not supported by fictional fixture")
                print(json.dumps(result), flush=True)
        finally:
            barrier.release()
            for gate in model.gates.values():
                gate.set()


if __name__ == "__main__":
    main()
