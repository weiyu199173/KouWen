# C3 independent screen annotation candidate

Scope: the existing explicitly reviewed selected-display C3 execution owner.
There is no separate Brain, mouse emulation, user-app write, or generic native
drawing privilege. This candidate is independent of the session-repair and
cloud-command arbitration branches.

## Actual protocol

The existing original Freefall drawing grammar already parses grid coordinates
and converts them into the exact source frame coordinates. Preserve that
parser; only advertise and admit this strict subset after the authenticated
Linux native peer negotiates actual presentation capability.

| Model action in the original C3 action field | Native effect |
| --- | --- |
| `circle X Y R` | Existing v1 hollow circle, 10-second TTL |
| `line X1 Y1 X2 Y2` | Straight ink stroke |
| `arrow X1 Y1 X2 Y2` | Shaft plus arrowhead |
| `stroke X1 Y1 X2 Y2 ...` | 2–48 absolute polyline points; repeat for complex shapes |
| `highlight X Y W H` | Unfilled visible border, rather than an opaque rectangle |
| `text X Y "plain Unicode"` | Actual in-process native glyph raster when available; one line, max 120 characters/480 bytes |
| `erase X Y W H` | Remove our intersecting overlay marks |
| `erase @last` | Undo latest still-visible overlay mark |
| `clear` | Clear only our overlay layer |

No arbitrary options, element aliases, labels, embedded scripts, arbitrary font
paths, user input requests, or widget identities. Model-authored geometry still
has to pass the exact owner/display/frame/mapping witness. The native renderer
checks actual rendered extent (including arrowheads, stroke halo, and glyph
footprint) against the selected monitor and masked regions. A fresh visual frame
and exact native command clock/typed receipt are needed to settle the original
display-only action. A missing/wrong-kind/stale receipt cannot prove a mark.
The action ledger counts display marks separately from physical inputs.

## Native plane

- X11 override-redirect windows with checked mapped geometry, bounding shape,
  and **empty XShape input region** before mapping. They do not request focus or
  issue XTest/keyboard/mouse events. Black halo + existing amber accent.
- Distinct `kouwen.c3.annotation.v1` capability; text additionally requires
  `kouwen.c3.annotation-text.v1` from actual local Pango/Cairo support.
- New primitives are version-2 typed native presentation receipts, 60-second
  TTL (erase/clear are immediate mutations), retaining prior windows up to 32
  and an 8MP aggregate rectangle budget. Circle v1 stays compatible and expires
  at 10s. Scope/frame loss, mapping change, native Stop and owner teardown clear.
- Text is plain Unicode, e.g. `解：x² + √2 = 3`; no webview, markup, links, LaTeX
  evaluator or external speech/plot process. Font/geometry failure refuses
  the mark instead of approximating it. Actual CJK glyph coverage depends on
  installed fonts. Current implementation is one line; multi-step explanations
  can place several separately positioned lines.

## Limitations

This increment is X11-specific; no new macOS or Wayland capability is claimed.
Marks use screen coordinates and do not track page objects through scroll or
app navigation. It is not a drawing editor: arbitrary stroke IDs, arbitrary
style/color, pressure, translucent fills, partial pixel erasing, rich LaTeX
layout, document anchoring and multi-timestep animated ink are future work.
The user should be able to see existing marks until expiry/erase/clear; actual
human acceptance of legibility and native screen composition is still needed.
The old accepted checkpoints and main remain intact.

## Independent candidate verification (2026-12-30)

- Python 39/39 (38 grouped + mixed continuation), actual prepared C3 scheduler
  with synthetic native/display and model responses. New annotation commands,
  independent display/physical counts, exact receipts, absence of capability,
  prior circle and speech interruption/continuation regressions. The older circle
  path incorrectly left a physical target sidecar attached when native circle
  refused it; the candidate verifies the same point/display first and removes
  that sidecar before presentation dispatch.
- Rust strict parser 1/1, original native core mark integration 5/5, Linux
  C3 software tests 16/16 (one explicit Xvfb-only test excluded there).
  Native font tests include actual local Chinese and formula raster. Pango
  background font worker/dynamic library unload race reproduced in GDB and
  fixed with a single process-owned pinned text library; no unload on Stop.
- Isolated real X11 renderer 1/1 on a temporary Xvfb virtual display, private
  Xauthority and disabled TCP. Circle/arrow/stroke/highlight/Chinese formula
  text all simultaneously mapped and nonzero real pixels; each actual input
  region was empty, pointer position unchanged, root image changed after
  drawing and exactly restored after undo/erase/clear sequence. Frame loss and
  Stop removed the layers. The separate server was terminated after the test,
  no human desktop or application was opened.
- Pristine preparation rerun from the exact upstream lock matched the tested
  changed Rust modules, native test/controller, Python runtime and original
  patched Brain loop byte-for-byte. This is independent software/Xvfb evidence,
  **not human acceptance** on a live user app.
