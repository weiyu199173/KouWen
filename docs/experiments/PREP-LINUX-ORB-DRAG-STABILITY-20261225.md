# Linux floating-ball drag stability — engineering preparation, 2026-12-25

## Scope and observed failure

The owner reported at 09:54–09:55 that the real large black-hole preview moved wildly up/down, especially across the screen midpoint. Current public reference is `ed9b32278a2ace86b4a7dd6c7daf9cbe7fc837a8`, `desktop/native/linux_overlay.py` blob `63c3e8e9e10d3d0c7cf01f223715c385b3ba693e`. This patch changes only the Linux native placement module, adds an independent test and this record; it does not replace either artwork or the original UI, expand any authorization, change microphone/DSH/model/input permissions or enable a new GUI.

The precise old source was exercised in the actual `_run` path with synthetic GTK/GDK/WebKit objects, original layout parser, original callbacks and synthetic workarea `(0,28,1440,872)`, carrier `388×540`, orb `176×139`. After a valid centered startup at `(720,464)`, a one-logical-unit drag to `(720,463)` caused the old `window.move` to jump **332 logical pixels** before the old CSS orb box had changed. The unchanged regression failed: `332 not less than or equal to 2`, exit 1. This is an actual software reproduction of a feasible failure mechanism, not a captured native compositor trace or a claim that GTK itself was at fault.

## Narrow change

- Retain the last measured complete ball rectangle and translate its own bounded native carrier as long as physical space allows. Fixed GTK allocation is still authoritative. There is no automatic midpoint flip during a drag.
- When translation alone cannot reach the requested physical center, retain the existing direction if the space on that side can contain the last validated surrounding regions. Flip only if that measured physical space runs out and the other side offers more. On release, it is permissible to restore available future briefing/shortcut room, without moving the ball center to another half.
- One anchor transaction may be in flight. No premature carrier move using the old CSS orb rectangle. Actual pointer positions replace the target, rather than enqueueing stale anchor changes. A valid exact placement-epoch report measures the actual current orb box, then positions its center against the latest target. Old epochs cannot reinstate old shapes. If a newly acknowledged box cannot reach the latest target, only the nearest bounded position of that confirmed box may be used before a necessary further reflow.
- The existing own-orb trusted event and original hit check are preserved. A gesture serial prevents an ended/superseded drag's late events from moving a newer gesture. There is no global pointer sampling or new input; GDK still reads the pointer only inside the acknowledged own-window drag. Shape remains exact original visible hit regions, and is emptied while a new layout is pending.
- Initial center reveal, fixed-size GTK allocation correction, valid-monitor constraints, all-screen edges, negative-display coordinates, existing XShape scaling, transparent gaps, focus and cleanup checks are retained.

## Actual results

Commands from a disposable public source copy, no DISPLAY, no user machine, no real GTK window, no API:

```sh
env -u DISPLAY -u WAYLAND_DISPLAY PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
  desktop.native.test_linux_orb_anchor \
  desktop.native.test_linux_drag_stability \
  desktop.native.test_linux_overlay.WindowBoundary.test_shape_matches_original_rounded_targets_at_one_and_two_scale \
  desktop.native.test_linux_overlay.WindowBoundary.test_visible_control_regions_keep_gaps_and_bound \
  desktop.native.test_linux_overlay.WindowBoundary.test_script_guard_is_exact_and_precedes_any_listener \
  desktop.native.test_linux_overlay.WindowBoundary.test_no_x_server_no_fake_web_fallback -v
```

Three new tests (actual runner callback midpoint oscillation, four edges/release/stale gestures, measured space and negative display) plus 14 existing geometry/shape/injected JS tests: **17/17**. The old-source identical midpoint regression went red, then green with the fix. First harness attempt rejected an incorrectly sized synthetic token before the actual callback, corrected to the existing 43-character token contract; it is not counted as product evidence. The actual runner test exercises real application callbacks through synthetic GTK-shaped objects; native pointer capture behavior, compositor frame ordering/visual continuity, real mixed-DPI crossing and tiny unsupported monitor layouts are **not** proven. The owner's next native trial should drag slowly and rapidly around the midpoint, then all four edges and release, confirming the ball remains at the grip point, surrounding controls remain reachable, and transparent gaps still pass clicks through. No actual operation or user profile is involved.
