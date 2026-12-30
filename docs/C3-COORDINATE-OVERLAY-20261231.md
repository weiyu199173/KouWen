# C3 follow-up: coordinate fidelity and one-brain screen writing

User-authorized independent candidate; no main update until actual user acceptance. Baseline main `0f85dead941aba1d42c23cbda7db4dc109bd15bc`, frozen live rollback `32dc33cee4be593b36c17929ab3c5b21b65351f1`; actual prior installed source `7adace6a7aa12a6e319f49500c35bc5d38b5c75b`. Prior [live milestone](C3-LIVE-MILESTONE-20261231.md) and successful installation untouched.

## Exact scope

- Prior accepted: prolonged continuous microphone/voice input, actual computer operation, five-point star and text drawn on the overlay. User observed inaccurate click locations. User clarified actual physical keyboard input and cross-app switching have **not** been human-tested; do not infer failure or success.
- Coordinate: distinguish perception resolution, model coordinate convention, frame-to-display transform and actual physical input. On actual X11 device: one 1440×900 display, origin 0,0, identity XRandR transform, scale factor 1. Original cap-1280 integer sampling maps 1440×900 to 720×450 (25% source pixels); odd edge remainder may crop. This is a verified mechanism, not proof it caused every targeting error. Produce exact aspect-ratio sampling/evidence and end-to-end synthetic point tests; real user retest required. No arbitrary fixed offsets.
- Feedback: same model decides answer, write location, font size, amount/abbreviation, retain/clear previous overlay content when context changes. Actual physical clicks and keyboard operation and overlay drawing are separate capabilities, may combine, no unnecessary second full planner call for a direct response. Preserve question answering and response history; screen writing can replace intrusive answer bubble only after actual successful rendering; if unavailable, preserve honest response/detail fallback. No local semantic keywords, fixed business scripts, or fake ACKs. Maintain actual scope and Stop/revocation. Preserve previous C3 drawing, speech, task replacement/recovery and A/C/D functionality.
- Screen-sharing presentation/teaching is an explicitly desired use case; overlays are a transparent screen blackboard, not physical keystroke injection into other applications. Voice playback is a later task. DSH/Codex/Trae general UI control may be possible after coordinate/keyboard/cross-app testing; current optional direct DSH professional interface remains unchanged.
- Build from independent source and install separately. Check original integration suites (A/C/VIS/DSH, original activation, claim/Stop), overlay specific tests and coordinate tests. Distinguish regression, actual human pass, actual human failure, unverified. Do not overwrite old installation or merge main without review.

## Implementation and test evidence

Pending independent patches and final integrated regression. No claim of successful user acceptance for these new capabilities.
