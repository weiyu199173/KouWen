# R9: task bubbles and computer-mode error presentation (2026-12-28)

Development checkpoint; not a release or a claim of desktop acceptance.

## Changes

- A completed DSH bubble uses its original task/revision/turn identity. The visual title is not the navigation target. Older visible completion bubbles remain linked to their original existing Session rather than being redirected to the newest task. The completion body and its separate X get distinct hit regions. A trusted first click no longer depends on asynchronous window focus; navigation still requires the existing paired Host and official Session acknowledgement. Failed/unknown navigation retains the bubble; accepted navigation dismisses only that bubble.
- The DSH navigation plugin's independent process-local, bounded completion map resolves an authenticated existing Session. It retains at most 32 metadata entries and clears with the existing pairing. It does not create a second task archive or change model execution, authorization, or persistence.
- Computer-mode error notices are projected after ordinary task/voice transitions. The small error dismiss button clears only the current displayed error; polling the same error does not resurrect it. A later new actual error can appear. The added native hit rectangle belongs only to the small local dismiss button; the surrounding transparent surface remains click-through.
- Synthetic test fixtures exercise two independent completion targets, unavailable acknowledgement, dismissal, first-press focus timing, repeated-error dismissal, and bounded local hit geometry.

## Evidence and prerequisites

`ui-fixes.patch` is a precise seven-file presentation delta against the R8 development checkpoint. The separate `dsh-navigation-map.patch` is the independent plugin mapping delta, and `ordinary-navigation-bounded.test.mjs` uses dummy test metadata and the published official authentication factory source, not a real account or live device. See `ui-fixes.manifest.json` for exact before/after source hashes. Both patches were dry-run against their actual R8 bases with no conflicts.

Final R9 recorded verification: split-DOM 110/110, native geometry 2/2, original Host synthetic task navigation 1/1, independent DSH old/new Session mapping and rejection of mismatched/deleted/closed pair PASS. These are software fixtures, not proof of a real window, screen interaction or microphone. Keyboard task assignment had passed before the repairs; post-change navigation, ordinary speech/Stop and actual Drive/Guide still need acceptance on the user's desktop. The actual prior failure to start computer mode is not claimed repaired by the presentation change.

The public development branch base `70d458edbb479728e23e3118e60bbf5974fbccc1` does not contain all the exact R8 private integration prerequisites. These are source-preservation patches, not a replacement executable or a promise that they apply directly to that public checkout. Other runtime/Host, speech/provider and credential-handling sources are deliberately not contained in this visual checkpoint. No user settings, logs, session contents, screen/audio recordings or credentials are included.
