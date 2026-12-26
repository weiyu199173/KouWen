# Original Freefall native actor: physical binding, not a second business task

Independent source slice from 9b4d8694d946ef0fd14bc0c2b12832154120869f.
The actual original Freefall Session/queue owns business task identity,
updates and Stop. This slice does not add a business planner, database,
task table, or another model. It is a local native and evidence adapter only.

## Exact bridge

- `delegation.start_native_session(app,project,literal,source=...,
  expected_stamp=...,expected_chat_epoch=...,owner_current=...,
  owner_confirm=...)` returns the existing opaque wire-compatible
  `Delegation` shape marked `native_only=True`. Its exact private
  `_NativeSessionOwner` is attached to the actual opened Assistant and
  native activity segment; only the creating trusted Root may supply the
  actual original scope and fresh Host response. The local random hex key
  is solely for physical Bind, input-intent and lease correlation, not the
  original Freefall business task ID. A clone or ordinary text path
  cannot use it. Native input text is not clipped by the old business goal
  length constraint. The existing real owner/profile/project/epoch checks
  and exact one-use in-process identity remain.
- For this explicitly native-only scope, `current_in/current/responsive`
  no longer read or select the redundant foreground `dsh_delegation`
  business row or its old foreground liveness slot. The current callback
  is the actual accepted Root/Freefall scope; the distinct new
  owner-confirm callback must be a fresh nonblocking same-Host confirmation,
  including after native readiness, never a cached result or model approval.
  Ordinary text/legacy task paths retain their original gates.
- The existing `visual_progress`, `visual_input_receipt`, receipt intent /
  unknown hold, `visual_input_writer`, exact native marker,
  `observed_capability_receipt` and lease release procedures remain
  operative. No new table or DB schema was added. The native physical
  safety transaction deliberately does not create the unrelated foreground
  business table. Old prior business records, receipt/hold and unknown
  facts are not erased, rewritten, treated as success or replayed.
- Actual native worker/Portal binding, fresh protected frame/target proof,
  input sequence and physical release algorithm are unchanged. The existing
  fresh final owner window remains; original Freefall current commands
  still undergo actual device/source and original protocol witness checks.
  Positive unbind and durable evidence permit the same still-current
  native permission/worker to serve a new native activity epoch rather
  than a new business task. The original Session reuse is managed by
  the separately integrated original Brain adapter, not by this key.
- Stop native-only state immediately vetoes its exact in-process scope
  and retains its existing exact durable stop latch. `revoke` does not
  mark the old business slot or announce physical release; actor Stop,
  true worker/Portal receipts still decide actual outcome. After the
  native actor returns, write the original terminal capability evidence
  before `close_owned` / `retire_native_session` removes only the exact
  local authority. Unknown closure/effects retain actual marker/holds.
  A distinct new local binding is not permission to bypass them.

## Evidence boundary

Actual isolated Python tests used the real existing Assistant SQLite and
original NativeDesktopCapability + inherited-pipe worker client, with a
fictional peer/device. Two successive native segments use one real local
worker process, one policy approval, actual Bind/unbind, two separate
submitted receipts and actual retained→released lease recording, while
the new profile has no `dsh_delegation` table. Existing unrelated
foreground rows are left byte-for-byte equivalent; copied owner, ordinary
DSH text, stop/owner-failure and unknown effects are refused without
clearing original holds. Existing adjacent legacy native and delegation
tests also passed. No real capture, input, official API or user machine.
The actual original upstream Session/model/queue fixture is the separate
Root/Freefall integration acceptance, not a claim of this fictional peer.
