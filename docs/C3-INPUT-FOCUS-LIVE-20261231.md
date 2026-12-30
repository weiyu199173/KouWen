# C3 independent regression isolation — 2026-12-31

Status: human failure recorded, repair candidate under software test. Do not merge to main before explicit human acceptance.

## Frozen source and the failed combined test

- Accepted human checkpoint: `checkpoint/c3-live-voice-annotation-20261231` at `32dc33cee4be593b36c17929ab3c5b21b65351f1`. Main `0f85dead941aba1d42c23cbda7db4dc109bd15bc` contains documentation-only handoff after that checkpoint. The corresponding installed binary and wheel remain unchanged.
- Combined coordinate + A-overlay branch `agent/dot/c3-coordinate-overlay-20261231`, runtime `3f9af6c28e5baedb33cead72e32fb40d45993331`, human test at 01:34 local **failed**, despite software regression.
- Anonymous evidence: 585.48 s monitored, clean exit; 31 ASR HTTP 200, 27 valid finals, one mic enable and one mute, no capture failure. 35 ordinary voice first requests plus two visual re-observations; 8 A answers projected as bubbles, 21 C terminal results, 12 C scheduled and 8 deferred in first lane. 76 actual input ACKs and settled observations (70 clicks, 6 scrolls), no type/key or display-mark intents/ACKs, 3 continuation focus-unavailable results. 6 user-pause confirmations, 0 whole-goal verified. Mechanical ACKs are not proof of successful task completion.
- Human report: accurate click into the browser's address field when asked to open Baidu, but no typing; drawing absent, A bubbles remain, some target selection failures. This is real partial evidence for coordinate improvement, not general cross-app accuracy or full recovery.
- Follow-up metadata-only probe with the user personally focusing the browser input: browser registered on the accessibility bus; matching browser process, click inside actual window, client inside selected display, exactly one overlapping AT-SPI window with exact native/window geometry. Ten-plus observations of hit-test traversal returned the root only, without focused/editable metadata. This does not prove absence of all accessibility support or that the proposed fallback is already successful. No private labels, URL, text, raw media or keys were stored.

## Repair isolation

New candidate starts from coordinate-only runtime `47ed7fa444ecb8b2da6dc8ad99ee117c4ea3f55d`, prior to the separate experimental A-overlay changes. Reuse the original accepted screen annotation path, same native owner, ASR, intent generations, task scheduling and authorization. Retain exact per-frame coordinates. Do not merge or replace either previous installation. The A-overlay interaction remains an independent future fix.

Native focus probe: only when the actual AT-SPI hit test cannot descend from its verified top-level window, walk a bounded current-click geometry branch under the same window/process, accept a unique positively focused editable field, then apply the existing same-field, parent-chain, non-password, exact click, selected display and recheck requirements. No text/name/value access, no blanket input permission, no fixed browser special case. Error, ambiguity, stale evidence remain non-input conditions. Add fixed numeric diagnostics for offered/proposed annotation, actual C3 settled focus latch and absence/mismatch of focus witnesses. New model goals and continued listening remain independent of physical input capability.

Test requirements: actual original native compilation, bounded fallback and negative tests, archived C1, C3 ASR/intent/annotation/focus, VIS, and D bridge software regression; then actual user's browser input and original screen marks, voice continuity, accurate cross-app clicks. A-direct overlay deliberately not claimed. The entire Ubuntu technical preview is not accepted yet.

## Independent software build completed 02:09 CST

- Candidate exact runtime local `769471c2cc931fdcbe33ec638e80bd3c65bdb566`, remote `ac6f852e4b75507b5f62757050fb8f0d0bfd4bcc`; new independent installation. Wheel SHA-256 `dc94639063d6f553a0f084d3e2a8bfe545d75b23c63d2e7e0e7f9752e1b5af58`, 208 installed Python files checked against wheel, zero mismatches. Actual compiled binary SHA-256 `3902ef32d4647b4412421922d5db2f593cbbf889905ee84958525b894a04ebc4`, verified against installed file.
- Native focus tests 6/6, release build succeeded. Host 358 cases, 355 passed, 3 skipped; engine 408/408 passed; activation 15/15; VIS 160/160; D bridge 27 passed/1 skipped. All suite exit codes 0. Tests overlap; no claims of DSH live account or physical input success.
- Actual startup preflight ready, one selected X11 display; audio not opened, official DSH fixture/account not verified. Port clear at preflight. The runtime has not been launched for the next human round. Original accepted installation and previous failed combined branch remain unchanged.
