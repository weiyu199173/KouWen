# Existing official DSH Session execution: rc.4 trusted carrier

This is a post-claim D-only carrier on the original installed official Node
service. It neither chooses A/C/D nor creates a Session during first model
routing. It has no new credentials, provider, tool runtime, socket, or
production default. The existing Host/native owner must bind the actual
signed paired Node request/receipt path before advertising readiness.

## Exact official APIs and why

Pinned public `@deepseek-ai/dsh-api-session-controller@0.3.0-rc.4/lib/index.js`
L654–688 implements `create({workspaceId,sessionId,agentPreset})`. Creation
can precede a failed workspace attachment; even a thrown create is not proof
that the assigned Session does not exist. A named blank existing Session
can be reused by the official API. Therefore new requires a candidate ID
minted and persisted once by the original Host reservation, an exact
`sessionPersistence.stat(id)` absence, and actual workspace/Agent/session
identity checks. Unknown never retries or mints another ID.

L830–914 implements `prompt({requestId,sessionId,mode,content},signal)`.
It deduplicates durable request IDs on actual own inbox insertion/user
message events, even if the old input was removed, but does not compare
same-ID content. Its public facade L3814–3829 observes signal only before
asynchronous admission. For already approved text-only owned input, reuse
the original live Agent's PUBLIC synchronous `followup(createUserMessage)`
after `resolveAgent` and exact last-current/log-cut check. This is the same
normal next-turn insertion and wake called by the official prompt handler,
not a second Session or a different workbench. The actual original
`Session.readEvents` confirms one matching in-process inbox splice.
Do not use the deprecated synchronous event snapshots or private
promptReceipts. No attachment admission is bypassed: only the exact bounded
plain-text D goal is accepted, with no attachment/path dereference.

`@deepseek-ai/dsh-agent-loop@0.3.0-rc.4/lib/index.js` L605–619
`followup` sends next-turn; `steer` sends next-step, but L599–603
can redirect waking input to next-turn if the activity was aborted.
L245–251 implements public `Inbox.replace(messageId,newMessage)`.
Hence the safe revise supported here replaces *only* the original exact
still-pending next-turn message, by original public synchronous durable
splice, with a new request/message identity and the next revision. No
second followup. It rejects an already claimed/active correction; there
is no public expected active-turn+abort CAS. `updateQueue({itemId,edit})`
keeps the old source/rpcId, unsuitable for a new independently receipted
revision. `cancel(sessionId)` has no active-turn CAS and is not used.
Do not silently turn revise into continue or claim old tool effects undone.
A future genuine active-steer implementation needs an official in-owner
conditional turn/abort admission contract, not private phase mutation.

## Actual reservation and receipt

Only existing original Host accepted D claim may invoke the carrier, via
the already authenticated official Desktop pairing. The private scope
contains current profile/project/task/revision/authority/owner generation,
exact request and SHA256 goal, pre-reserved Session ID, actual official
workspace ID+canonical path, full authorized preset, and actual configured
provider/model/effort. `new` revision 1, createdAt/prior null.
`continue/revise` both use prior revision+1, same original Session ID and
actual header createdAt, prior exact request ID and goal hash retained from
the preceding submitted receipt. Project may be null if the real owner
approved its actual default workspace. Null reasoning means original
configured unspecified effort; never rewrite the user's model selection.
The Node carrier checks actual installed service/loader methods,
workspace identity/membership, ordinary nonfork Session header, actual Agent
identity, preset and actual model selection. The existing owner must also
attest the actual reviewed preset revision/tool capabilities, profile and
project identity (not infer auth from these strings).

`owner.current(scope)` is the real original paired owner/current task
claim. `owner.consume(scope)` atomically spends the existing private Host
reservation, already persisted before new create. Both are supplied by the
trusted carrier, never renderer/model/stub. The scope's candidate ID is
not generated in this module. No new database. The existing Host should
validate and record the proof (taskId, revision, requestId, goalHash,
createdAt, messageId) before reducing to DshDispatchReceipt(status,actual
session_ref). A submitted receipt indicates one accepted original inbox
entry, not completed work, disk flush, live remote cancellation or tool
success. A create started or inbox submission attempted followed by
withdrawal/failure is unknown, preserving candidate/actual ref; never
retry/reopen automatically. If no effect invoked, not_admitted. Subsequent
exact task work is still subject to the original official controls.

Only owned Session event ranges are read (no broad history list);
prior ID/hash, exact log cut, and foreign prompt insertion after prior
are checked. Temporary bounded 32768 event limit fails closed; an official
projection keyed on owner request facts is preferable for very long tasks.
Actual live status+pending queue checked synchronously immediately before
the real original Agent call. No private provider/phase access.

## Validation and limits

Use pinned public dependencies:
`node packages/dsh-companion-bridge/test/official-dsh-executor-rc4.fixture.mjs`

Fixture runs actual rc.4 exported SessionController facade, Session,
ArraySessionData, createUserMessage, and validated event append/read
protocol. Business create/resolve/Agent inbox methods and workspace/owner
are explicit synthetic fixtures, no real model/tool/API/device, no new
runtime. It checks new/create once, continuing same active/claimed original
Session, pending revision replacement, exact revision/goal/session,
active revise denied, foreign prompt denied, revoked-after-create and
post-insert ambiguous failures with no retry, no duplicate prompts or
wrong Session. Actual installed Stage9/R9 provider/preset/Session and
authenticated Host↔Node route still require validation. Do not enable
production native first gate or D execution from this fixture alone.

### Active Stop: actual public rc.4 boundary, independently re-audited

Rechecked the existing lock's actual lib/index.js files, not merely API docs.

| Package (0.3.0-rc.4) | SHA-256 of lib/index.js | Actual cancellation boundary |
|---|---|---|
| dsh-api-session-controller | b01d403a8519fe3f1b18fd7f4a1733b345c0465582776f594d8d13b3b0310c28 | L1003–1013, L3849–50; SessionCancelRequest (lib/types/types.d.ts L299) has only sessionId; commands.cancel synchronously locates ordinary live Agent, calls public cancel with keepInbox true, returns accepted, not settlement |
| dsh-agent-loop | 0fd3fdba8bc06c1b88e364495b93ee19809f6ea55eb9d00ab52268b2dc3c14d0 | L589–622: status is idle/running, cancel aborts current loop phase's signal, no expected-turn, expected-eventSeq or requestId. L690–703, L814–847: driver writes turn/end(aborted), returns unopened claims and retires; existing queue can be preserved for a later wake, without promised immediate execution |
| dsh-agent | 337db845f34d05255be899166299be01c56b0d92c46dddcf2b7f07eafafd6587 | L44–72: turnBoundary is durable Session projection, not a live cancellable AbortSignal identity/lease. Public Agent.whenIdle follows whole Agent activity, including replacement work, rather than one exact task |

An active running/claimed input can coexist with another task's pending next-turn
or next-step. Ordinary cancel aborts current activity and even keepInbox does not
guarantee that those preserved requests continue waking. A matching durable log
cut alone is not an official expected live turn/signal generation contract across
driver attachment, between-turn activity and recovery. The existing narrow
revision-specific Stop must never broaden to Session-level cancellation.

A separately authorized whole, exclusively owned Session stop could use the
official Session-level cancellation on that exact Agent. It would need the
user's explicit whole-session intent, current Host task/revision fence and
verified complete original ownership from session birth (no manual/foreign
input or neighbor pending/claimed work), final same-stack Session/agent/cut
checks, no new revision while Stop is in-flight, and a distinct stop-requested
acknowledgement followed by same-owned abort terminal readback. Current d-stop
scope and incremental observation beginning at insertionSeq do not attest all
those facts; current Host has no such explicit grant or pending-stop readback
state. Do not silently reinterpret its existing exact task/revision Stop.
The user can use the original official Workbench's explicit Session Stop.

No private phase mutation, broad Session or Agent cancellation, competing
runtime, sleep-based race workaround, or synthetic stopped receipt is added.
Active remote outcome stays unknown unless original exact Session events
subsequently prove abort. The new locked-source fixture verifies ordinary
official Session append/read objects, same-Session queued neighbor and separate
active Session untouched, stopId not consumed on active unknown, and subsequently
observed exact original aborted terminal. Synthetic driver/events only: no real
provider, tool, account, desktop, or production active-abort claim.
