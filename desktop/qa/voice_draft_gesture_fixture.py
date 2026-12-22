"""Production passive voice QA wrapped in a private stdin fixture; fictional only."""
import json
import sys

from desktop.grounding.plan_preview_fixture import canned_stream
from desktop.voice.test_controller import wait
from desktop.voice.test_passive_draft_withdrawal import VoiceDraftWithdrawal, WITHDRAW


def main():
    args = sys.argv[1:]
    if args not in (["--fixture"], ["--fixture","--planner"]):
        raise SystemExit("only the local fixed fixture is supported")
    qa = VoiceDraftWithdrawal()
    if args == ["--fixture","--planner"]:
        qa.plan_fixture = canned_stream
    text = "同一条虚构听写"
    try:
        qa.setUp()
        print(json.dumps({"origin":qa.server.origin,"key":qa.server.token}),flush=True)
        for raw in sys.stdin:
            cmd = json.loads(raw)["kind"]
            if cmd == "draft":
                qa.draft(text)
            elif cmd == "withdraw":
                qa.invite()
                qa.speech(WITHDRAW)
                snapshot = qa.state()
                assert snapshot["voiceDraft"] is None and "已撤回" in snapshot["voice"]["hint"]
            elif cmd == "reject-late-withdraw":
                qa.invite()
                qa.speech(None,wait_for=None)
                assert qa.entered.wait(2)
                # A different trusted local draft owner supplied the same text
                # while A's withdrawal was decoding; distinct token, no UI click.
                qa.host._store_voice_draft(text)
                qa.release.set()
                wait(lambda: qa.stage()=="wake")
                snapshot = qa.state()
                assert snapshot["voiceDraft"]["text"] == text
                assert "没有撤回" in snapshot["voice"]["hint"]
            else:
                raise AssertionError("unrecognized fixed voice QA phase")
            final = qa.state()
            assert final["taskId"] is None and final["receipt"] is None and not qa.executions
            print(json.dumps({"ok":True}),flush=True)
    finally:
        qa.doCleanups()


if __name__ == "__main__":
    main()
