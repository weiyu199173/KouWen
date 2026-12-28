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


## Stage 9 freeze — 2026-12-28

This is a separate development acceptance milestone, not a general release. Earlier results above describe the earlier R9 baseline.

- Verified the corrected DSH close path with the existing normal quit lifecycle; 10/10 caption-close regressions passed.
- Verified the Linux native input component with 301/301 software regressions. Windows and macOS runtime acceptance remains separate.
- The integrated engine's 67/67 regression suite, offline dependency check, package inventory and actual launch preflight passed. The current candidate preserves the original continuously updated screen/coordinate mapping and user stop behavior.
- A real DeepSeek invocation drove an isolated, synthetic GTK entry to the requested text, with native readback.
- The final candidate then passed an independent actual DeepSeek mouse test: the model located the calculator's 9 key from real rendered frames, the application received a real left-button event, and its display read 9. No per-action confirmation appeared during this particular test. This was not a mock model, prerecorded click, or keyboard substitution. The environment was isolated and contained only synthetic test content.
- The first successful real Linux desktop operation was subsequently reported during interactive acceptance. Some confirmation events remain observable in that real session; this is not a claim that all operations or all platforms have been validated.

Frozen candidate SHA-256 values:

| Component | SHA-256 |
| --- | --- |
| Integrated Python wheel | `ffd5eec5d4cb6b377449ee1f86c59dfd3b08c4dda516010b915106a663f0a334` |
| Candidate lock | `1695b42f20c9d8caae6d1bbeb3f543c74b89b99ec8728711ae0c2ea7ce297c19` |
| Linux x64 native engine | `59a4e4911d53dc2ff085ed2bb2846961581dcda21dfe6a9aff72dfed6c118bfb` |
| DSH caption-quit derived unsigned AppImage | `a76817f10cd50c44288742b1a30f07e059d20942def1bda196e3a56fd345006b` |

The actual candidate and precise integration artifacts are retained separately from this public checkpoint; this record alone does not turn the public branch into a complete buildable release. No account configuration, credentials, actual desktop recordings, speech, user task history, or private diagnostics appear in the public record. The historical archive repository is unchanged. After this checkpoint was recorded, the public development branch was fast-forwarded into main at `51dcdc26f455e160a7e41aabbdb93a444d1ad490`; the independently archived development source and records are now on main, but the existing production runtime files were not replaced by an incomplete distribution. The frozen private candidate remains the reproducible acceptance reference.
