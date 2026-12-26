"""Actual same Root/Host owner and original target policy; fictional frames.
All pointer choices only exercise a read-only admission test, no native input.
"""
import time,unittest
from desktop.assistant import delegation
from desktop.assistant.test_independent_root_host import RootCapabilityHost
from desktop.dsh_visual.desktop_policy import DesktopPolicySample,GnomeDesktopProtection
from desktop.dsh_visual.freefall_native import NativeFrame
from desktop.dsh_visual.gnome_live import SelectedWindowResult

class MaskedCurrentFocusPointer(RootCapabilityHost):
    def test_original_policy_safe_cross_window_pointer_not_rejected_by_own_focus(self):
        root=self.h._independent_root
        root.visual.permission_state=lambda:dict(permission_active=True,operation_active=True,stop_pending=False)
        cases=("click 75 75","move 85 75","right_click 80 80","double 70 70",
               "scroll 75 75 0 -1","drag 70 70 80 80",
               "click 5 5","drag 5 50 50 5","drag 5 5 75 75",
               "type fictional","press a","click 75 75 extra")
        observed={}
        def visual(app,task,stop,*,progress):
            assert delegation.current(app,task)
            # Same protected current focus (our own locally excluded UI),
            # distinct unmasked actual pointer target, real original policy.
            t=time.monotonic_ns()
            prior=DesktopPolicySample(1,t,t-1000,(0,0,100,100),((0,0,20,20),),2,True,(0,0,20,20))
            current=DesktopPolicySample(1,t+1000,t-1000,prior.monitor,prior.masks,prior.focus,True,prior.focus_rect)
            rgb=bytes([90,120,130])*10000
            old=NativeFrame(17,1,t,(0,0,100,100),100,100,rgb)
            new=NativeFrame(17,2,t+500,(0,0,100,100),100,100,rgb)
            policy=object.__new__(GnomeDesktopProtection);policy.withdrawn=lambda:False;policy.sample=lambda:current
            for command in cases:
                admitted=policy.admit(old,new,command,prior)
                # Exact same production order: actual native source/target
                # mask/path review FIRST, then this private Root callback.
                passed=admitted and root.review_native_action(app,task,command,prior,lambda:delegation.current(app,task) and not stop.is_set())
                observed[command]=(admitted,passed)
            return SelectedWindowResult(task.task_id,task.revision,"awaiting_permissions",True,False,())
        root.visual.run=visual
        self.command("fictional cross-window operation",dict(kind="visual",goal="fictional legitimate target"))
        for command in cases[:6]:self.assertEqual(observed[command],(True,True),command)
        for command in ("click 5 5","drag 5 50 50 5","drag 5 5 75 75","type fictional","press a"):
            self.assertEqual(observed[command],(False,False),command)
        self.assertEqual(observed["click 75 75 extra"],(True,False))

if __name__=="__main__": unittest.main()
