"""Actual _run callback regression, no real compositor or input device."""
import unittest
from desktop.native import linux_overlay as overlay
from desktop.native.test_linux_native_pin import LargeRunner


def first_drag(r,with_controls=False):
    r.startup();startup_check=r.check
    r.pointer('begin',1,720,464)
    r.pointer('move',1,720,250)
    for _ in range(5):
        if r.shape.rows[-1][1]:break
        r.acknowledge()
    assert r.center()==(720,250)
    assert r.view.anchors[-1][2]=='bottom'
    if with_controls:
        r.layout(r.view.anchors[-1][0],r.box,[[210,95,360,130,14]])
        assert len(r.shape.rows[-1][1])==2
    r.pointer('end',1,720,250)
    assert r.view.anchors[-1][2]=='top'
    return startup_check


class RepeatDragRecovery(unittest.TestCase):
    def test_same_pin_release_keeps_only_confirmed_orb_and_next_drag_waits_for_current_ack(self):
        def scenario(r):
            first_drag(r,with_controls=True)
            # No reflow ACK yet: an immediate re-grab must still reach
            # the exact same stable ball, never stale control regions.
            self.assertEqual(r.shape.rows[-1][1],(tuple(r.box)+(min(r.ORB)/2,),))
            before=r.window.xy
            r.pointer('begin',2,720,250)
            r.pointer('move',2,720,210)
            self.assertEqual(r.window.xy,before) # wait for exact new layout
            r.acknowledge()
            if not r.shape.rows[-1][1]:r.acknowledge()
            else:
                # One residual reflow can retain the same pin; reconcile
                # the actual reported local visual if a new anchor arrived.
                if r.requested_box()!=r.box:r.acknowledge()
            self.assertAlmostEqual(r.center()[1],210,delta=.51)
            r.pointer('end',2,720,210)
        LargeRunner(scenario)

    def test_current_bad_allocation_report_recovers_without_idle_pointer_poll(self):
        def scenario(r):
            startup_check=first_drag(r)
            calls=[];original=r.view.run_javascript
            r.view.run_javascript=lambda script,*args:(calls.append(script),original(script,*args))[1]
            current=r.view.anchors[-1][0]
            q=r.requested_box()
            r.manager.emit('xukongOverlayLayout',dict(w=386,h=540,scale=1,placement=current,
                orb=q,areas=[q+[min(r.ORB)/2]],focus=[]))
            self.assertEqual(r.shape.rows[-1][1],()) # size uncertain => no hit
            # Actual callback must schedule a bounded forced DOM report,
            # not rely on the normal dedup that already sent this row.
            self.assertIsNotNone(r.check)
            self.assertIsNot(r.check,startup_check) # old startup callback already retired
            r.check()
            self.assertIn('window.__kwNativeReport?.()',calls)
            r.acknowledge()
            self.assertTrue(r.shape.rows[-1][1])
            r.pointer('begin',2,720,250);r.pointer('move',2,720,220)
            for _ in range(3):
                if r.requested_box()==r.box:break
                r.acknowledge()
            self.assertAlmostEqual(r.center()[1],220,delta=.51)
            r.pointer('end',2,720,220)
        LargeRunner(scenario)

    def test_expired_recovery_never_keeps_old_region_or_delayed_drag(self):
        def scenario(r):
            startup_check=first_drag(r)
            self.assertIsNot(r.check,startup_check)
            calls=[];original=r.view.run_javascript
            r.view.run_javascript=lambda script,*args:(calls.append(script),original(script,*args))[1]
            before=r.center()
            r.pointer('begin',2,*before);r.pointer('move',2,720,210)
            retry=r.check
            for _ in range(6):self.assertTrue(retry())
            self.assertFalse(retry())
            self.assertEqual(calls.count('window.__kwNativeReport?.()'),6)
            self.assertEqual(r.shape.rows[-1][1],())
            r.acknowledge()
            self.assertEqual(r.center(),before) # expired gesture never moves late
        LargeRunner(scenario)

    def test_wrong_current_pin_requires_new_report_never_old_coordinate_drag(self):
        def scenario(r):
            startup_check=first_drag(r)
            anchor=r.view.anchors[-1];q=r.requested_box(anchor)
            bad=[q[0],q[1]+20,q[2],q[3]+20]
            calls=[];original=r.view.run_javascript
            r.view.run_javascript=lambda script,*args:(calls.append(script),original(script,*args))[1]
            r.layout(anchor[0],bad)
            self.assertEqual(r.shape.rows[-1][1][0][:4],tuple(bad))
            before=r.window.xy; r.pointer('begin',2,*r.center());r.pointer('move',2,720,180)
            self.assertEqual(r.window.xy,before)
            self.assertIsNot(r.check,startup_check);r.check()
            self.assertIn('window.__kwNativeReport?.()',calls)
            r.acknowledge(anchor)
            self.assertEqual(r.center(),(720,250))
            r.pointer('begin',3,720,250);r.pointer('move',3,720,220)
            for _ in range(3):
                if r.requested_box()==r.box:break
                r.acknowledge()
            self.assertAlmostEqual(r.center()[1],220,delta=.51)
        LargeRunner(scenario)

    def test_scale_change_never_reuses_old_retained_hit_or_pending_gesture(self):
        def scenario(r):
            first_drag(r)
            self.assertTrue(r.shape.rows[-1][1])
            self.assertEqual(r.shape.rows[-1][2],1)
            before=r.center()
            # GTK monitor scale can change independently of CSS zoom.
            r.view.get_scale_factor=lambda:2
            r.pointer('begin',2,*before);r.pointer('move',2,720,210)
            r.check() # recovery sees scale mismatch; clears the old shape
            self.assertEqual(r.shape.rows[-1][1],())
            r.acknowledge()
            self.assertEqual(r.shape.rows[-1][2],2)
            self.assertEqual(r.center(),before)
        LargeRunner(scenario)

    def test_new_ack_before_recovery_probe_cannot_consume_old_scale_or_origin_gesture(self):
        for changed in ('scale','origin','actual_box','origin_unknown'):
            with self.subTest(changed=changed):
                def scenario(r):
                    first_drag(r);before=r.center()
                    r.pointer('begin',2,*before);r.pointer('move',2,720,210)
                    if changed=='scale':
                        r.view.get_scale_factor=lambda:2
                    elif changed=='origin':
                        r.window.xy=(r.window.xy[0]+11,r.window.xy[1]+8)
                    original_origin=r.window.get_origin
                    if changed=='origin_unknown':r.window.get_origin=lambda:(False,0,0)
                    q=r.requested_box()
                    if changed=='actual_box':
                        q=[q[0]+1,q[1],q[2]-1,q[3]] # same pin, different real width
                    physical_before=(r.window.xy[0]+(q[0]+q[2])/2,
                                     r.window.xy[1]+(q[1]+q[3])/2)
                    # The current valid report arrives before ANY 90ms
                    # retry or native configure callback has observed the change.
                    r.layout(r.view.anchors[-1][0],q)
                    if changed=='origin_unknown':
                        r.window.get_origin=original_origin
                        r.layout(r.view.anchors[-1][0],q)
                    if r.requested_box()!=r.box:r.acknowledge()
                    self.assertEqual(r.center(),physical_before)
                    self.assertTrue(r.shape.rows[-1][1])
                LargeRunner(scenario)
