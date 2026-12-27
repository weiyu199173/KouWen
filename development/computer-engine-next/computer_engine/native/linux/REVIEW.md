# Linux native owner candidate
Upstream lock: Freefall 9c899c04a16f013cac4e5ec325580dcf4c4253e4 (MIT).
Build an isolated staging tree, never modify original reference.
`python -m computer_engine.native.linux.prepare_owner_stage <empty-stage>`.
The staged client preserves original Portal, PipeWire, X11, AT-SPI and owner protocol;
uses the original native consent and session lifetime, no second screen or microphone.
The shared app wire accepts only typed owner events through private inherited pipes.
The original terminal-only Portal notices use stderr in owner-pipe mode so they
cannot invalidate the typed JSON stream. Existing standalone CLI text is unchanged.

Verified 2026-12-27 UTC:
- `cargo +1.98.1 check --locked -p freefall-linux --features gio-apps,pipewire`
  succeeded on isolated stages 1, 2 and 3, including the native owner wire and
  GNOME presentation-only adapter. Debian 1.4.2 development headers were
  SHA256-verified and extracted into a private compiler sysroot; no user machine setup.
- No claim of graphical capture, text, mouse, actual painter or remote model acceptance:
  checks are compilation only. Ubuntu-compatible release build still required.
- GNOME renderer integration uses existing authorized compositor presentation route;
  the current optional candidate validates full monitor geometry and actual painter ACK.
  Legacy ink events, rich capability negotiation, user dismiss feedback, actual screen
  rendering and X11 drawing remain outstanding; not presented as complete.
- Real registered application calls return submission, not fabricated focus success.
  Actual foreground readback and multi-window activation need independent testing.
- Task cancellation vs owner close and continuing commands must be checked against
  real same-session lifecycle on each platform. No synthetic OS input is used as proof.

Stage 4: 125/125 Linux native library software tests passed with DISPLAY and
WAYLAND_DISPLAY unset, including the 5 new native owner/application/drawing
cases. Separate core app-wire fixtures: 3/3. No physical capture/input.

Stage 5/6: 126/126 native software library tests passed; the core same-session
owner suite 4/4 passed including nonterminal current computer-action interrupt.
GIO now acknowledges only the real launch submission; its independent
fresh-frame/visual-decider check must confirm the target (or report unverified).
No repeated launch, fake frontmost report, or actual desktop acceptance claim.
All 14 targeted r6 Python tests passed using fictional provider and native
process fixtures; the platform-specific user app wiring remains in progress.
