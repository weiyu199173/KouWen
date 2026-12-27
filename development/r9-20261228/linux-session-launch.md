# Linux display session launch regression

## Observed fault
After the user explicitly selected the installed Ubuntu on Xorg login session, the operating system reported an active X11 session. The DSH application launcher passed a fixed `--ozone-platform=wayland`, and the joint companion entry rejected the absence of `WAYLAND_DISPLAY`. On Xorg, Electron reported that the Wayland display could not be found, then exited.

## Correction
The Linux joint entry now selects the backend from the actual login session: confirmed X11 uses `--ozone-platform=x11`; confirmed Wayland uses `--ozone-platform=wayland`. Missing or inconsistent display metadata is rejected rather than silently falling back across a known session type. The standalone desktop entry uses Electron's automatic backend selection. Existing display, sandbox, platform consent and input-control mechanisms are unchanged. This does not convert a Wayland session into an X11 session.

The independent selector is preserved in `linux_session_platform.py`. Its integration points are `desktop/qa/native_official_companion_text.py` and `desktop/qa/native_official_joint_launch.py`. A normal login session must remain the one explicitly selected by the user.

## Acceptance
Eight synthetic cases passed: actual X11 (even with stale Wayland metadata); actual Wayland; both declared types with missing required display; two legacy untyped valid displays; no display; a non-graphical declared session. Real startup and computer operation remain separate acceptance steps. The public branch still lacks the full matching R9 Host integration baseline; the standalone selector and this document are preservation records, not a claim that the entire R9 source tree is public.
