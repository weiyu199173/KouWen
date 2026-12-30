"""Exact semantic-only blocked visual result from original authenticated peer."""
import json,time
from desktop.qa.test_c3_no_frame_intent_host import NoFrameHost
from desktop.qa.test_direct_native_launcher import Writer
from computer_engine.runtime import multi_target_wire as wire

class BlockedVisualHost(NoFrameHost):
    for _n in dir(NoFrameHost):
        if _n.startswith("test_"):locals()[_n]=None

    def test_blocked_visual_retains_exact_goal_without_accept_or_raw_repost(self):
        final="original sealed visual request";goal="exact model selected goal"
        raw_write=self.writer.write
        def peer(raw):
            ctl=json.loads(raw)
            if ctl["kind"]=="input" and ctl["event"]["type"]=="first_decision":
                d=ctl["event"]["request"]
                if d["op"]=="request" and d["text"]==final:
                    Writer.write(self.writer,raw)
                    rid=d["request_id"];h=self.writer.headers[rid];r=self.writer.reservations[rid]
                    self.writer.model_requests.append(d)
                    self.writer._reply(wire.owner_reply(h,r,"submitted",local_only=True))
                    self.writer._reply(wire.owner_reply(h,r,"receipt",status="blocked_visual",model_terminal=True,
                        route="C",relation="new",target_alias="new",goal=goal))
                    return
            return raw_write(raw)
        self.writer.write=peer;self.writer.block_plan=True
        self.native_send(final);k=self.eventually(lambda:self.app.ingress._intent_wait)
        self.assertEqual(k.goal,goal);task_id=k.decision.envelope.request.task_id
        request_id=k.original.binding.request_id
        self.assertFalse(any(a["request_id"]==request_id for a in self.writer.accepted))
        self.assertIsNone(self.app.native_c_prior());self.assertFalse(self.calls)
        for n in range(1,4):self.frame(n);time.sleep(.06)
        self.assertIs(self.app.ingress._intent_wait,k)
        self.assertEqual([v["text"] for v in self.writer.model_requests].count(final),1)
        self.writer.block_plan=False;self.writer.plans[goal]=("C","new",goal);self.frame(5)
        ref=self.eventually(lambda:self.app.native_c_prior())
        self.assertEqual(ref.task_id,task_id)
        self.assertEqual([v["text"] for v in self.writer.model_requests].count(final),1)
        self.assertEqual([v["text"] for v in self.writer.model_requests].count(goal),1)
        self.assertIsNone(self.app.ingress._intent_wait)
