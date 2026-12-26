# Real ordinary editor and brief feedback — 2026-12-26

Base: 832666137e478e45acd1a0097974ff1a4b421b94 (tree 465e94d9f2aee8e1560d6c83d956970a69ac2f78), the user's active independent-root ordinary UI. No new permissions, model, Host, network, animation, workbench or native geometry changes.

The user's real feedback: the editor remains on screen after a task is sent; a closed-mic hint covers the result; notices fly away too quickly, while a long weather result is flattened and difficult to read.

- Ordinary RootOwner's corresponding successful local POST acknowledgment can be only ok=true, with no DSH session/turn receipt. Close the unchanged original keyboard editor upon that acceptance, without waiting for a DSH session that might never exist. Changed/reopened editor and draft are not overwritten; rejected/not-connected retain the draft for explicit retry, unknown/timeout retain and block the same automatic/repeated ordinary text. This is local acceptance, not model delivery/completion.
- Use the existing true microphone status and glyph, not a second persistent glass card for a normal microphone state. On observed known close following an active/releasing current source, the existing orb label may show "麦已关闭" for 2.5 s while idle and without a terminal reply; unchanged polls do not extend it. The actual unknown/error/expiry/unavailable indications and close/Stop gates stay intact. No persistent routine mic card can overlap a fixed result.
- Ordinary exact DSH turn advances to a single current brief, not a queue of previous provisional phases. Ordinary temporary cards have 14 s display budget (max 2x queued pressure; no fade until 65% progress); the existing three-card geometry, independent fixed outcomes and explicit X are preserved. Legacy paths retain their original policy. Actual result text keeps literal line breaks and up to 240 code points (ellipsis when longer), only after the existing conservative sensitive-content filter, or a contiguous complete safe prefix before an unsafe suffix. No extra model summary, guessing, links/credentials, persisted raw text or false completion. The fixed result can scroll *within* its existing height/shape; the X remains separate. Existing actual session navigation requires the separately verified association/peer, and is not added or guessed here.

Evidence, actual original shipped scripts in the existing deterministic split-DOM V8 fixture:
- Four new cases in test_pet_split.cjs: old code 0/4, candidate 4/4. Accepted RootOwner no-DSH receipt, known/unknown/not-connected outcomes and re-open/edited draft; ordinary actual mic close/unchanged polls and real unconfirmed release; one current slow progress plus literal multiline final/X; private suffix rejection and three fixed slots.
- Existing targeted ordinary/root/rail six cases passed; full immediate pet/briefing/natural privacy related suites passed (final count recorded by the test command below).
- No actual desktop/ASR/model/API, no user data. GTK 3 Python imports are available but WebKit2 4.1 namespace is not installed; existing Chromium wrapper has no binary at /usr/lib/chromium/chromium. No display or new browser installation. Native GTK rendering, actual text scroll and overlap appearance need next jointly authorized live evaluation; DOM assertions are not GTK/compositor proof.

Reproduce:
    node --test --test-name-pattern='ordinary exact RootOwner|confirmed ordinary microphone close|ordinary progress is a single|ordinary readable literal' desktop/pet/tests/test_pet_split.cjs
    node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs desktop/pet/tests/test_natural_brief_privacy_independent.cjs

Rollback only this four-source/test delta, preserving original root/voice/native/DSH shared ownership and retained desktop scope. Integrate the hunk, not the whole shared pet.js/task-briefing.js, if another active branch adds root capability or task concurrency.
