# Linux black-hole edge drag: independent physical ball pin, 2026-12-25

The owner reported on the real a691 preview at 10:13 that jumps still occur near screen edges (visual effects and fan experience improved). Midline behavior was not newly accepted by the owner. Base public **a691e5a9c2088b45604a92972b57b68996bd19af / tree 28ddcb320a9e693e8c938a75770e2ad221c8f123**, Linux overlay blob **e8057a5ecfee2e5fb6333b3c599206bbd799efba** (previous midpoint repair). The enclosing real preview CSS size is 178×142, distinct from the 176×139 inner canvas. This is an independent Linux-only preparation; no user machine, display, actual motion/input, audio, real model, profile, or new rendering/effect is used. No original CSS/HTML/visual model change, whole-screen carrier, extra canvas, native window, or broad hit rectangle.

## Reproduced remaining gap, not a claimed unique human root cause

Actual old `_run` callbacks and layout parser run against synthetic GTK/GDK/WebKit surfaces; workarea (0,28,1440,872), carrier 388×540, hit box 178×142. The old midpoint fix waited for the new DOM layout before moving the window, but the renderer can paint the new local rectangle **before** GTK receives the geometry IPC. Previous tests checked the final ACK only.

- No visible extra region: move the ball to y=250, release. Old layout chooses top to reserve future bubble track, but the newly computed local ball rectangle carries the ball to world y=107 using the still-existing native origin. That is a temporary 143-unit backward visual jump even though its final acknowledged center returns to 250.
- Visible real-shape fixture region 180 units above the ball: during the same held drag from y=330 toward y=260 the old native plan flips the insufficient side. New pre-native-ACK DOM position becomes y=107, overshooting the intended y=260 by 153 units.

Both unchanged regression assertions ran against the exact old production blob, 0/2, exit 1 in 0.004s. These fixtures model a feasible ordering of browser-painted geometry and native position, not an observed compositor frame or the owner's actual drag trace.

## Fix

- Keep the same original summon DOM button in the dock flow and translate its exact measured visual/hit center to a native-local **pin** before layout reporting. Old control/art/canvas stays in place in the object tree, no duplicate object. Native anchor message includes the actual requested local center. Changes to dock side/margin/rail and other controls are measured and corrected within one injected JS layout task before the new hit regions are reported. The pin is not computed from screen half or the dock side. Stale anchor/gesture ordinal rejected as before; a current but nonmatching actual pin cannot drive further movement, and only actual complete measured hit regions can be usable.
- Visible native translation is independent of surrounding layout. First translate the *unchanged* local ball as far as the bounded carrier permits; obtain the actual undecorated GdkWindow origin (not GtkWindow's requested position). Only after that real origin matches is the remaining motion performed inside the confirmed carrier through the local pin. Pending native movement serializes with anchor changes; newer pointer events replace the target rather than queueing old moves. If WM completion is unknown, no compensating CSS movement is allowed; a bounded 20 ms check for at most .5s can observe the actual origin, or a later configure event may do so. No new idle polling. GTK3 [get_origin API](https://docs.gtk.org/gdk3/method.Window.get_origin.html) and [GTK 3.24.41 X11 implementation](https://github.com/GNOME/gtk/blob/3.24.41/gdk/x11/gdkwindow-x11.c#L2983-L3004) show current root coordinates normalized by the scale; the C return value does not prove WM completion.
- After release only adjust surrounding layout in the same actual bounded carrier (side and available rail). No independent carrier move to make more bubble room; native ball position is not sacrificed. Preserve exact startup hidden/center verification, fixed actual allocation, original per-region XShape and no expanded input capture. No additional visible opacity hide/show during dragging. The original active own-orb trusted pointer sample and JS setPointerCapture stay in place. If an actual GTK allocation changes, invalid old shape cannot authorize current movement.
- This is a design for eliminating a visible old-origin/new-local-position conflict, not an atomic OS compositor transaction guarantee. Native pending translation can still lag if the WM is unresponsive; unsupported tiny-monitor layout, mixed-scale behavior and physical pointer capture are not assumed successful. Existing bubble rail stays bounded; any extra room cannot be acquired by moving the ball's carrier after release.

## Verification

Final exact software command in a fresh cloud copy, no DISPLAY, no WAYLAND_DISPLAY:

```sh
env -u DISPLAY -u WAYLAND_DISPLAY PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
 desktop.native.test_linux_native_pin desktop.native.test_linux_drag_stability \
 desktop.native.test_linux_orb_anchor \
 desktop.native.test_linux_overlay.WindowBoundary.test_shape_matches_original_rounded_targets_at_one_and_two_scale \
 desktop.native.test_linux_overlay.WindowBoundary.test_visible_control_regions_keep_gaps_and_bound \
 desktop.native.test_linux_overlay.WindowBoundary.test_script_guard_is_exact_and_precedes_any_listener \
 desktop.native.test_linux_overlay.WindowBoundary.test_no_x_server_no_fake_web_fallback -q
```

**23/23 actual software pass, 1.170s**: six new (the two exact old red ordering cases; held native position with GTK requested coordinates ahead of actual GDK origin; actual injected JS pin across dock flip and 36-unit added flex displacement / same pointer capture and stale ordinal; nonmatching actual pin cannot drive native motion; ordinary idle layout does not poll origin), previous 17 geometry/runner/shape/JS guards still pass. The new held WM fixture specifically observed no CSS pin/new native request while origin unknown, latest requested y815 reached after confirmed native move plus residual, no extra move on release. Old two affected fixture files are updated **only** for the new exact native origin and explicit local center message shape; existing acceptance assertions remain. No real screenshot, GUI frame timing or native input has been measured.

## Next real acceptance

Owner's separately approved native preview (root only): start centered, slowly and rapidly drag vertically/horizontally through the midpoint, all four edges and corners; while holding and releasing near a constraining edge with shortcuts/bubbles visible, the ball should remain at the grip or clamped edge, without a backward jump, fade, secondary ball, dropped drag or phantom hit box. Move away from the edge and back repeatedly; check original buttons/keyboard/brief X stay aligned and transparent gaps remain click-through. If WM cannot move or real pin report differs, stop rather than adjust system/permissions. Check unchanged fan/CPU experience by actual owner test; no performance conclusion from the headless counters.
