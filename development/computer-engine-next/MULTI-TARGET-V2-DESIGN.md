# First decision v2: immutable multi-target reservation (candidate design)

Status: pure data/parser/claim regression only. This does not enable a
v2 wire, new DSH Session, screen source, or native execution. The installed
owner must negotiate and implement the actual authenticated transport and
its original task authority first. Existing v1 remains unchanged.

## Why v2

In v1, Binding.task_id/revision are one already selected task identity.
A correction selects the exact next execution revision before inference;
continue and revise retain the same task and Session. But a new independent
D task needs its own fresh task ID and revision 1. When a prior D task is
ongoing, choosing between new and continue after inference by rewriting
Binding would break the original reservation, nonces, frame and authority.

V2 signs both choices before that same single first request:
- request Binding: source, profile/project, durable grant revision, selected
  provider, owner generation, final utterance, deadline, unique request ID,
  fresh local candidate ID/revision 1 (not an allocated task or Session).
- TargetSet: up to 8 explicit target records. One optional fresh candidate
  can admit C:new or D:new, as the actual owner permits. Each existing target
  has a unique opaque alias, same actual task ID, exact prior revision and
  next execution revision (prior + 1), actual native reference OR actual
  official Session ID, approved relations and bounded optional minimal
  context. At most one existing C native target per actual owner. Do not
  enumerate other profiles/workspaces or unrelated history.
- target_set_hash covers the common request identity/digests and complete
  ordered immutable manifest; context hashes are included. The original
  owner's nonce/reserve receipt still separately binds the exact approved
  frame and mapping. No model-generated task or Session ID is accepted.
- The model sees only alias, allowed route/relation and shortest authorized
  context (combined JSON at most 4096 UTF-8 bytes), plus the complete final
  user text and the same one approved image if the real provider supports
  inline media. It sees no actual TaskID/SessionID/profile/owner references
  from target metadata.

## Versioned first-line grammar

One original provider and the same strict complete SSE terminal, no second
classification/planning model. The version is chosen by actual owner
capability at reserve, never inferred from output.

    {"v":2,"route":"A","disposition":"ready"}
    ...actual answer body...

    {"v":2,"route":"C","target":"t2","relation":"revise","goal":"...","proposal":"one original owner action line"}

    {"v":2,"route":"D","target":"new","relation":"new","goal":"..."}

    {"v":2,"route":"D","target":"t1","relation":"continue","goal":"..."}

A carries no target. C/D must choose an exact provided alias and allowed
relation. No extra fields, duplicate JSON keys, second object or extra C/D
body. Unknown/ambiguous intent can be A:clarify; no fabricated target.
MultiTargetDecisionTurn verifies the same actual provider/timing identity
from the first delta, normalizes only the first-line v2 alias to the
existing strict DecisionTurn content validator, and retains the alias in
TargetProposal. It uses the existing full terminal proof. No stream replay,
v1 fallback, or downgrade on malformed output.

At local claim, TargetAuthority is the original Host's exact live model/
image grant and one accepted target relation. Current target permit is
independently verified by the original owner. C also needs current exact
frame + image/computer/input permission; D requires actual DSH permission
and new-create or same Session permission. TargetClaim has immutable
request_binding (same object as original) and a separate ExecutionRef:
actual selected task ID, revision, prior revision, native/Session reference,
request ID, owner generation. Do not construct a new Binding after inference.
The local claim is still not a scheduled C job, official D receipt, or
verified external effect.

## Proposed authenticated wire extension

Use negotiated v2 on the same original inherited private pipe + HMAC
pairing. Old v1 exact schema continues to reject v2. Do not allow a v2
request to automatically fall back to v1 or start a second model.

1. Reserve v2 carries existing common request identity/hashes, monotonic
   request_seq/deadline and clock_ref, want_frame, plus full target manifest
   (local owner metadata) and target_set_hash; base candidate revision 1,
   dsh_session_ref=null. Original owner must prove it matches the real Host
   selection/authority, not trust strings in an app message. Reserve still
   carries no raw utterance, context or frame bytes. Owner returns one nonce,
   header_hash, actual frame_hash/cap, and exact target_set_hash.
2. Request v2 sends same nonce/header_hash/target_set_hash, final text and
   exact bounded model_context JSON (digest bound at reserve). Original
   owner retains image locally and the one configured provider. No Files
   API, no extra Session, no fallback endpoint.
3. Provisional messages are only local route/answer display observations.
   A completed receipt is strict model terminal + disposition/answer or
   route/relation/target_alias/goal (+ proposal_hash for C), plus same
   header/nonce/target set. No task/Session selected by model payload.
4. Accept carries exact receipt_hash and target_set_hash. Host proves
   pre-bound target alias current, exact old+next or fresh candidate,
   permission and real task relation in the original transaction. Claim
   returns separate execution reference while request_binding stays
   unchanged. It is single use. Deferred C retains only same target/final
   until original owner real handoff/readback; no transferred carrier before
   schedule proof. D new still has no real Session until actual official
   dispatch, whose candidate ID is durably reserved before create.
5. Stop/retire/deferred/claimed and UI facts use the original request ID
   plus exact selected target alias/ref, never a broad pairing reset.
   Expired or stale queued manifests retire without re-binding to a new
   task. A never changes another C/D task or Session.

## Original actual task storage migration (not implemented here)

The current original Host uses one foreground _dsh_task and
dsh_delegation(slot=1), dsh_host_life(slot=1), and the new official
submission metadata single slot. A new official task will otherwise replace
or be blocked by an unrelated active D Session. Do not pretend independent
tasks by overwriting the single slot, running a parallel task manager, or
using the historical one-shot gateway.ask.

Migration should remain inside the original delegation/Host-life authority,
not another DSH runtime.

- In one locked profile migration, make actual delegation rows keyed by
  task_id, with nullable unique legacy slot (slot=1 only for the original
  legacy projection). Legacy SQL/API semantics remain scoped to that slot;
  installed native multi-target operations use exact task ID and revision.
  Likewise host-life rows keyed by task ID, one real existing creator lock/
  pulse per task. Keep compatibility with the original single creator for
  legacy preview; no persisted row automatically adopts on restart.
- Native create appends the exact pre-bound fresh TaskID and revision 1;
  does not revoke a neighbor. Native continue/revise CAS updates only that
  old task's exact next revision, continue preserves effective goal while
  revise changes it. Current/stop/revoke and project/profile switches use
  exact active task and owner lease. Allow independent D task creation only
  when the original official owner can truly own separate Sessions.
- Official Session binding metadata keyed by task ID with unique actual
  candidate/Session ID, actual selected workspace/preset/model fingerprint
  and real createdAt. Per-request submission receipts keyed by task ID,
  revision/request ID, storing goal/scope digests and one-use consumed CAS.
  Candidate ID is committed before actual new Session create. Unknown
  submission stays exact unknown, no replay or replacement. Retain other
  active tasks and their prior exact official receipts; original actual
  SessionController/Agent owns all real execution. Need actual reconciliation
  and exact pending/active Stop semantics before claiming completion, restart
  adoption, or external cancellation.
- Keep Host._dsh_task only as compatibility selected foreground projection;
  authoritative v2 task lookup uses original keyed delegation rows and
  original owner. The real DSH task list/working/terminal receipts drive UI;
  local submitted is not completed. A/C/D first-decision bubbles remain
  existing shared three-slot visual, with fixed terminal/unknown X.
- Bridge remains the same original configured official provider and private
  pair. No key read/copy; actual selected descriptor cache read under Host
  lock, network/IPC outside; official service rechecks true config and scope.
  D independent Session does not imply permission for a competing computer
  input tool. C remains the single actual visual owner; contradictory local
  input scopes require original safe ownership/barrier, not two injectors.

Implementation sequence: (1) pure v2 contract regression (this candidate);
(2) migrate original keyed delegation/liveness/submission metadata with real
SQLite and exact official Session tests, preserve v1; (3) versioned native
wire/authenticated carrier, C scheduler consumes ExecutionRef while retaining
original request/lease provenance; (4) actual selected target builder and
UI/Stop/readback; (5) real package/local device/provider acceptance only
under separately approved actual setup. Missing actual official inline
image capability stays not-ready, never text-only silent downgrade.
