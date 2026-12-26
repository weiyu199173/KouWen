# Independent KouWen root: explicit local memory

Base: `efd9d933902f09fd71d2278a6dd1735bea75999a` /
tree `cb49daaa19e9da120b05dd89820b73ad873128d7`.
This is an independent software candidate, not a deployment or a new stage
acceptance. No installed DSH package, model selection, schedule, visual
provider, UI geometry, permission policy, CORE or task order is changed.

## Actual route

The selected independent root's existing model already proposes `remember`,
`recall`, `correct_memory`, and `forget`. Before this change those
proposals had no Host handler: an actual original CompanionHost fixture, in
an isolated fictional profile, returned error and kept zero notes for an
explicit remember proposal (zero DSH admissions).

The root now admits only the exact complete current user input and a
literal matching explicit memory proposal. Save with an explicit prefix
or trailing imperative, a specific lookup, and an explicit one-note
correction/forget cross the same local owner. Ambiguous saves, questions
about whether something was remembered, broad deletion, and multiple
matches do not mutate or disclose note bodies. A by-number or recent
mutation needs the exact current previously observed single-note CAS;
a specific content match needs one exact current M0 match. This is a
local permission check, not an alternate general-purpose router.
Unsupported phrasing requests clarification rather than guessing.

The existing Python M0 `ExistingMemoryAssistant` on the original private,
explicitly selected `state.sqlite3` is the sole operation path. Its
existing Assistant.handle, note metadata, duplicate handling, 64-note
limit, epoch invalidation, and original read witness/numbered edit/delete
CAS are reused. Optional private guards compare the root's profile,
original current epoch/project, pending input and task identity inside
the real read/writer transaction, again before commit. The old official
memory command adapter has no new default guard or authority.

An explicit lookup shows at most a unique matching fact, its original
recorded source (save/correction/unknown), and its bounded text. The
currently displayed read is retired if the selected file or original
memory/context epoch changes, including during the UI snapshot.
No memory operation appends its command/result to the recent root
model-context table. This prevents a retrieved fact from being silently
injected into a subsequent cloud turn. Explicit user input still
uses the already selected cognitive model; no new raw notes disclosure,
model call, credential, provider, or DSH Session is introduced.
The original deletion/correction semantics clear invalidated recent
dialogue; deletion of a local note is not deletion of any separate
official workbench conversation history.

No new table/archive, import, durable view, automatic learning or
schedule is introduced. The one temporary read witness stays in memory.
Old notes with unavailable provenance remain unknown. A root cognitive
provider's own interpretation and human behavior must still be verified
in the real accepted application; local lookup is bounded literal
matching, not an automatic semantic search of all notes.

## Software evidence (cloud-only, fictional data)

- Original real Host regression before fix: explicit remember model
  proposal, notes=0, phase=error, DSH admissions=0.
- Final focused 10 tests passed: actual root typed save, natural recall,
  correction, lookup and forget on the same original SQLite/M0;
  DSH foreground task unchanged; absence of automatic recall context;
  multiple matches and interrogative writes; numbered view CAS;
  actual stale writer at admission and rollback of a fully staged note
  before original transaction commit; stale read and display retirement;
  exact file replacement, Stop, new root reopening the same database;
  original signed software ordinary voice capture/final receipt to local
  save with zero DSH model-task admissions.
- Final exact source combined original Host/M0/schedule and focused memory
  suite: 68/68 passed, no skips (12.802s).
- Tests use the existing selected model software double, actual Host,
  SQLite, and existing signed owned synthetic audio/device/peer fixture.
  No physical microphone, actual model API, user archive, actual DSH
  Session, desktop installation or real operation was used.

Runnable focused command:
`PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_root_memory desktop.assistant.test_official_memory desktop.assistant.test_independent_root_host desktop.assistant.test_root_schedule_host`.
The test module deliberately reuses the established Host fixtures; the
suite also runs original inherited regression cases.

Next joint human acceptance: use the same selected existing memory
archive and independent root, explicitly tell it to remember one
non-sensitive test fact, find it in a later conversation, correct it,
find the corrected fact and forget it; repeat lookup and verify absence.
No additional DSH work Session should open for these requests.
A real voice trial requires the user's ordinary microphone choice.
The previously installed ordinary alpha2 preview.8 package is unchanged.
