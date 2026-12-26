"""Pinned real Freefall MIT safety floor and a one-action local proof. No API/device."""
import os,io,unittest,tempfile,dataclasses
from pathlib import Path
from PIL import Image
from desktop.assistant import Assistant,delegation
from .desktop_policy import DesktopPolicySample
from .freefall_native import NativeFrame,NativeUnavailable
from .desktop_risk import FreefallRisk,RiskDecision,RiskOffer,action_witness,confirmed_target

class OriginalRiskFloor(unittest.TestCase):
    def setUp(self):
        self.source=os.environ.get('KOUWEN_FREEFALL_RISK_SOURCE')
        if not self.source:self.skipTest('explicit locked Freefall pure source not prepared')
        self.r=FreefallRisk(self.source);self.addCleanup(self.r.close)
        self.safe=RiskDecision('allow','reversible','Search','ordinary reversible navigation')
    def test_offline_pixel_is_not_a_low_risk_permission(self):
        click=self.r.precheck('click 50 50',100,100,'look up fictional weather')
        self.assertTrue(click.needs_review);self.assertEqual(self.r.decide(click,None,''),'deny')
        self.assertEqual(self.r.decide(click,self.safe,''),'allow')
        for d in (RiskDecision('confirm','external','Send','external message'),RiskDecision('allow','external','Send','malformed category')):
            self.assertIn(self.r.decide(click,d,''),('confirm','deny'))
        move=self.r.precheck('move 10 10',100,100,'move pointer');self.assertFalse(move.needs_review)
        self.assertEqual(self.r.decide(move,None,''),'allow')
    def test_real_upstream_hard_deny_and_always_ask_cannot_be_downgraded(self):
        for line in ('press ctrl+w','press shift+delete'):
            p=self.r.precheck(line,100,100,'fictional');self.assertEqual(self.r.decide(p,self.safe,''),'confirm')
        p=self.r.precheck('type "sudo imaginary"',100,100,'fictional')
        self.assertEqual(p.action,'deny');self.assertEqual(self.r.decide(p,self.safe,''),'deny')
        p=self.r.precheck('click 50 50',100,100,'fictional')
        d=RiskDecision('allow','reversible','Delete selected','claimed reversible')
        self.assertEqual(self.r.decide(p,d,''),'confirm')
    def test_missing_or_altered_upstream_never_loads_ambient_gate(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(NativeUnavailable):FreefallRisk(d)

class ApprovalWitness(unittest.TestCase):
    def test_exact_one_action_requires_new_frame_focus_same_pixels_and_current_owner(self):
        with tempfile.TemporaryDirectory() as root:
            app=Assistant(Path(root)/'state.sqlite3');task=delegation.start(app,'fictional','fictional')
            def sample(focus=11,ts=100,ordinal=1,color=20):
                raw=bytes((color,100,120))*10000
                f=NativeFrame(7,ordinal,ts,(0,0,100,100),100,100,raw)
                p=DesktopPolicySample(ordinal,ts+1,ts-1,(0,0,100,100),(),focus,False,(0,0,100,100))
                png=io.BytesIO();Image.frombytes('RGB',(100,100),raw).save(png,format='PNG')
                return action_witness(task,'click 50 50',f,p,png.getvalue())
            w,png=sample();offer=RiskOffer(w,RiskDecision('confirm','external','fictional send','explicit confirmation'), 'click 50 50',png)
            self.assertFalse(confirmed_target(offer,True,w,lambda:True))
            self.assertFalse(confirmed_target(offer,offer,w,lambda:True))
            self.assertFalse(confirmed_target(offer,offer,sample(12,200,2)[0],lambda:True))
            self.assertFalse(confirmed_target(offer,offer,sample(11,200,2,21)[0],lambda:True))
            fresh=sample(11,200,2)[0]
            self.assertFalse(confirmed_target(offer,dataclasses.replace(offer),fresh,lambda:True))
            self.assertFalse(confirmed_target(offer,offer,fresh,lambda:False))
            self.assertTrue(confirmed_target(offer,offer,fresh,lambda:delegation.current(app,task)))
            self.assertFalse(confirmed_target(offer,offer,sample(11,300,3)[0],lambda:True))
