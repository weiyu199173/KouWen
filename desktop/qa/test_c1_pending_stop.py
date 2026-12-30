"""Local C1 Stop routing seam; synthetic private tickets, no device/provider."""
import tempfile,time,threading,unittest
from pathlib import Path
from types import SimpleNamespace as N,MethodType
from unittest.mock import Mock
from desktop.assistant import Assistant
from desktop.assistant.first_decision_host import HostFirstIngress
from desktop.qa.native_official_companion_text import CompanionHost,NativeFirstStopChoice

class PendingC1StopTests(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.host=CompanionHost(Assistant(root/"profile.sqlite3"),dsh=None,dsh_text_only=True,native_direct_only=True)
        self.owner=object()
        self.host._interaction_consent=N(_owner=self.owner,store=N(app=self.host.assistant))
        self.now=time.monotonic_ns()
        self.ingress=N(host=self.host,_turns={},_kept_c={},_intent_wait=None,_active_turn=None,
            _now=lambda:self.now,loop=N(call_soon_threadsafe=Mock()))
        self.ingress._claim_lane=MethodType(HostFirstIngress._claim_lane,self.ingress)
        # C3 claim lookup is part of the shared Stop menu; a C1 fixture
        # must bind the real method (and reject non-C3 synthetic turns).
        self.ingress.pending_claim_target=MethodType(HostFirstIngress.pending_claim_target,self.ingress)
        self.ingress.stop=MethodType(HostFirstIngress.stop,self.ingress)
        self.ingress._expire_queued=Mock()
        self.app=N(_closing=False,dsh=None,ingress=self.ingress,native_c_prior=lambda:None,
            grant_current=Mock(return_value=True),stop_task=Mock(return_value=True))
        self.host._native_first_application=self.app

    def turn(self,name,*,source="text",trial="keyboard-scroll-once",route=None,allowed=None):
        allowed=allowed if allowed is not None else frozenset({("A",None),("C","new")})
        target=N(alias="new",task_id=name,revision=1,prior_revision=None,allowed=frozenset({("C","new")}))
        binding=N(task_id=name,revision=1,request_id=name,source=source,deadline_ns=self.now+1000000000)
        permit=N(capability=N(c_trial=trial),retired=False,route=route,selected_target=target)
        ticket=N(binding=binding,scope=N(screen="selected-display",input="selected-display",dsh_receiver=None,c_trial=trial),
            input=N(source=source,intent_plan=None,retained_new=None),profile=self.host.assistant,project=self.host.dsh_project,
            selection=N(target=permit,allowed=allowed,targets=(target,)))
        turn=N(ticket=ticket,claim_pending=False,accepted=False,veto=threading.Event(),target_veto=set(),accepted_alias=None,
            target_tx=N(envelope=N(targets=(target,))))
        self.ingress._turns[name]=turn
        return turn

    def test_only_exact_pending_keyboard_c1_is_stoppable(self):
        eligible=self.turn("candidate")
        voice=self.turn("voice",source="voice")
        ordinary=self.turn("plain",trial=None,allowed=frozenset({("A",None)}))
        known_a=self.turn("known-a",route="A")
        stale=self.turn("stale");stale.ticket.binding.deadline_ns=self.now
        bad_scope=self.turn("bad-scope");bad_scope.ticket.scope.input="none"
        wrong_target=self.turn("wrong-target");wrong_target.ticket.selection.targets[0].task_id="wrong"
        choices=self.host._native_stop_choices(self.owner)
        self.assertEqual([(c.route,c.task_id,c.revision) for c in choices],[("P","candidate",1)])
        self.assertFalse(self.host._native_stop_choices(object()))
        self.assertFalse(self.host._native_stop_choice(self.owner,NativeFirstStopChoice(self.app,"P","candidate",2,"stale")))
        self.assertFalse(eligible.veto.is_set())
        self.assertEqual(self.host._native_stop_choice(self.owner,choices[0]),"pending_requested")
        self.assertTrue(eligible.veto.is_set());self.assertIn("new",eligible.target_veto)
        self.assertFalse(voice.veto.is_set());self.assertFalse(ordinary.veto.is_set());self.assertFalse(known_a.veto.is_set())
        self.assertFalse(self.host._native_stop_choice(self.owner,choices[0]))
        self.app.stop_task.assert_not_called()
        self.ingress.loop.call_soon_threadsafe.assert_called_once()

    def test_new_voice_trial_pending_stop_stays_exact_source_scope_and_task(self):
        from desktop.assistant.native_c_trial import C_TRIAL_VOICE_KEYBOARD_SCROLL
        trial=C_TRIAL_VOICE_KEYBOARD_SCROLL
        voice=self.turn("new-voice",source="voice",trial=trial)
        text=self.turn("new-text",trial=trial)
        old=self.turn("old-voice",source="voice")
        mismatch=self.turn("source-mismatch",source="voice",trial=trial)
        mismatch.ticket.binding.source="text"
        scope_mismatch=self.turn("scope-mismatch",source="voice",trial=trial)
        scope_mismatch.ticket.scope.c_trial="keyboard-scroll-once"
        known_a=self.turn("new-known-a",source="voice",trial=trial,route="A")
        choices=self.host._native_stop_choices(self.owner)
        self.assertEqual([(c.route,c.task_id,c.revision) for c in choices],
                         [("P","new-voice",1),("P","new-text",1)])
        self.assertEqual(self.host._native_stop_choice(self.owner,choices[0]),"pending_requested")
        self.assertTrue(voice.veto.is_set())
        for t in (text,old,mismatch,scope_mismatch,known_a):self.assertFalse(t.veto.is_set())
        self.assertFalse(self.host._native_stop_choice(self.owner,choices[0]))
        self.app.stop_task.assert_not_called()
    def test_pending_choice_only_transitions_to_exact_real_c(self):
        turn=self.turn("candidate")
        choice=self.host._native_stop_choices(self.owner)[0]
        turn.ticket.selection.target.route="C";turn.accepted=True;turn.accepted_alias="new"
        self.ingress._active_turn=turn
        other=self.turn("another")
        self.assertEqual(self.host._native_stop_choice(self.owner,choice),"computer_requested")
        self.app.stop_task.assert_called_once_with("candidate",1)
        self.assertFalse(other.veto.is_set())
        turn.ticket.selection.target.route="A"
        self.assertFalse(self.host._native_stop_choice(self.owner,choice))

    def test_scope_lost_or_unclassified_a_never_creates_pending_stop(self):
        turn=self.turn("candidate")
        self.app.grant_current.return_value=False
        self.assertEqual(self.host._native_stop_choices(self.owner),())
        self.assertIsNotNone(self.host._pending_c1_stop_binding(self.app,turn,verify=False))
        self.assertFalse(self.host._native_stop_choice(self.owner,NativeFirstStopChoice(self.app,"P","candidate",1,"unknown")))
        self.assertFalse(turn.veto.is_set())
        self.app.stop_task.assert_not_called()

if __name__=="__main__":unittest.main()
