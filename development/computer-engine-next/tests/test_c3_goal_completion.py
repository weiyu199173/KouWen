"""Small synthetic witness tests; no actual provider or native input."""
from types import SimpleNamespace as N
import unittest
from freefall.decide.base import Answer
from computer_engine.runtime.c3_goal_completion import (GoalCompletionWitness,whole_goal_question,GOAL_NAME,GOAL_ESTABLISHED,GOAL_UNKNOWN)
from computer_engine.runtime.verified_readback import VerifiedReadback

class GoalWitnessTests(unittest.TestCase):
    def setUp(self):
        self.frame,self.identity,self.clock,self.ring,self.binding=object(),object(),object(),object(),object()
        self.brain=N(task="synthetic full goal",cfg=N(early_done_threshold=.9),decider=N(name="synthetic"))
        self.proof=("exact action",self.identity,1.25,self.clock)
        self.effect=N(_observed=(self.proof,self.frame),_actual=lambda brain,frame:self.proof)
        self.live=True
        self.seed=N(_c3_goal=object(),_brain=self.brain,execution=object(),_task_current=lambda:self.live,
            _direct_effect=self.effect,binding=self.binding,_owner=N(ring=self.ring),action_ledger=N(ready=True),_proof=None)
        self.seed._proof=VerifiedReadback(self.binding,"exact action",self.identity,self.frame,self.ring,self.clock)
        self.w=GoalCompletionWitness(self.seed,self.brain)
    def observe(self,choice=GOAL_ESTABLISHED,backend="synthetic",strict=True):
        return self.w.observe(self.brain,self.frame,self.proof,Answer(GOAL_NAME,"choice",choice=choice,backend=backend),strict=strict)
    def test_whole_goal_choice_distinct_from_action(self):
        q=whole_goal_question(); self.assertEqual(q.options,[GOAL_ESTABLISHED,GOAL_UNKNOWN]);self.assertFalse(self.w.qualify(.99))
        self.assertTrue(self.observe());self.assertTrue(self.w.qualify(.99));self.assertTrue(self.w.completed(.99))
    def test_high_generic_score_cannot_override_unknown_goal(self):
        self.assertFalse(self.observe(GOAL_UNKNOWN));self.assertFalse(self.w.qualify(.99));self.assertFalse(self.w.completed(.99))
    def test_strict_recipient_and_action_proof_required(self):
        self.assertFalse(self.observe(strict=False));self.assertFalse(self.observe(backend="other"))
        self.effect._observed=None;self.assertFalse(self.observe())
    def test_stale_goal_frame_or_unverified_action_not_complete(self):
        self.assertTrue(self.observe());self.seed.action_ledger.ready=False;self.assertFalse(self.w.qualify(.99))
        self.seed.action_ledger.ready=True;self.assertTrue(self.w.qualify(.99))
        self.brain.task="revised goal";self.assertFalse(self.w.completed(.99))
    def test_stop_or_old_frame_before_goal_qualify(self):
        self.assertTrue(self.observe());self.live=False;self.assertFalse(self.w.qualify(.99))
        self.live=True;self.seed._proof=VerifiedReadback(self.binding,"different action",self.identity,self.frame,self.ring,self.clock)
        self.assertFalse(self.w.qualify(.99))
