# Original official Agent task coordination

Independent candidate based on `12271d15218d26bbc0d5eab9ee3ecd986edbf6bc`
(tree `e2a7c92f5d909d644077867d2f24e1d2ad573dae`).
Only a scoped helper, its test, and this evidence are added. Existing ordinary
carrier, Host, grants, package, official profile, P7, renderer and main are
unchanged. No new model, provider, scheduler, Agent, tool, remote surface,
classification service or automatic package activation.

## Architecture correction

KouWen is the independent personal assistant and the sole owner of user's
conversation, task identity, memory, authority, and assignment decisions.
DSH is the selected replaceable execution backend; Freefall is a capability.
This helper is **only the internal lifecycle of an already assigned DSH
work item**, not the companion's identity, top-level task router, or a route
that sends every user message to DSH. The same configured underlying model
may be used through a separate, explicit model adapter without opening a
DSH Session or Agent. Only an actual admitted delegation creates or continues
an official backend Session mapped to that KouWen task. Do not move the
companion profile or orchestration authority to DSH.

## What the actual DSH alpha.2 supports

Official release source `22f5e5ba5fe4990824a6d5101e75d752763d9ac0`:

- Web/desktop `presets/standard.patch.yml` (`278eca6a1db4cd94571d3bd1607d2776b70997ba`)
  has official subagent spawn/fork, model discovery/selection using live
  official configured preferences, shared messaging/list/wait, todo,
  persistent goal, scheduling, tools and approval. The Chat preset
  (`2532f224a7d45e8683cc2fcfeef67f8cd6982ef9`) uses complete persona and
  web_search/web_fetch only. Do not synthesize a second planner or pretend
  those tools exist in the selected preset.
- `packages/api/session-controller/src/commands.ts`
  (`50f8181ff029ec392a98b6807c81d273a88c56f4`, lines 353–408)
  admits a complete current human message into the same official Agent;
  `queue` calls followup and `steer` calls steer. It deduplicates the
  caller's requestId and checks exact live Agent during admission.
  Steer reaches the next model step; it is not proof of mid-tool
  interruption or immediate replacement.
- `packages/subagent/subagent/src/index.ts`
  (`c087e80a4675b23eae3dc7199cae98bde7ef3c41`, lines 127–143,
  275–340, 344–382, 407–419) exposes actual tree-root-scoped start/end
  events, root identity, waitForTreeWork, sendMessage, interrupt and
  drainDescendants. Subagent start returns activation, not result.
  Parent settlement can initiate a new model turn; member identities and
  run receipts are not permission.
- Native manager `manager.ts` (`c6c8d5f09a834f1fe0bff5cb5dabe7c60c0106ce`,
  lines 269–299, 1300–1362) joins progressing work and cleanup, then
  sends a direct creator notice; idle parked children need not delay its
  wait. The exact source attribution is in `continuation-messages.ts`
  (`f4f53040d457d339b09c31d896662ed95ab6e7d2`): agent-message/relay has
  senderSessionId, subagent-settled/notice has senderSessionId and stopReason.
  These are not direct human inputs.
- The actual SDK host already waits for whole-tree quiescence:
  `packages/sdk/server/src/server.ts`
  (`eb0f331047b95368747a7bed8c25c4618bb58f1e`, lines 477–493)
  waits for agent.whenIdle, captures Session seq, waits for
  subagents.waitForTreeWork, and requires the same live idle root and
  unchanged seq before finishing. Recheck again if a child wakes the root.
  The passive SessionController.wait is not this whole-tree wait.
- Team is an optional official task DAG keyed by root Session, not an
  independent execution engine. Its tool rows appear only when that exact
  root has Team mode enabled by the official setting (default false).
  team_task_create/list/get/update use actual task id/revision;
  the board does not wake an idle assignee or itself prove task success.
  Use official send_message and lifecycle for delivery and verification.
  See `packages/team/tool-agent-team/README.zh.md` blob
  `0b6b197ce127c5aa963c26a45bb7235a13953b5a`.
- Official goal state and schedule are separate, durable domains of that
  same root. Existing official goal tools require an actual current
  direct human turn to create/edit/pause/resume. Do not reinterpret a
  child notice as such authority or automatically start an indefinite
  goal/schedule continuation outside the ordinary request's existing
  scope. Their additional admission/lifetime integration remains a
  separate real task, not a new scheduler.

## Small integration seam

1. The independent KouWen assistant's explicitly selected main model, with
   the current local user/task context, decides whether to answer, handle
   memory, continue, revise or delegate independently; it is not a hidden
   classifier and does not grant authority. The original Host owns the
   actual task admission and maps only an admitted work item into an
   original official backend Session. The DSH Agent interprets its assigned
   goal and authenticated amendments, and decomposes useful parallel
   subwork within the delegated scope using its actual native tools. It
   does not see arbitrary unrelated companion conversation, or create a
   new top-level task on its own. An active backend root can receive a
   separately authenticated complete amendment as official steer once that
   ingress exists; the current single request carrier must not fabricate
   it, and steer is not Stop.
2. Call `openOfficialTreeOwner(ctx, root, { current, signal, stopCurrent })`
   only after the exact original carrier selects the already verified
   live root, before its initial prompt. Use a fresh tree or a previous
   conclusively quiescent owned tree, never silently attach unknown old
   children. Both predicates must be from the current original owner and
   real grant, independent of printed IDs; stopCurrent must validate the
   exact bound user Stop even after the current input signal is withdrawn.
   The helper installs two original root-scoped listeners and a short,
   additive coordination guidance section; it neither changes the complete
   prompt policy nor invokes any model. The original configured model makes
   decisions; guidance contains no task keywords or canned answer.
3. Keep the existing initial signed human pre-step admission. Within its
   current physical turn and later turns, require exact current root
   ownership and allow only real `agent-message`/matched `subagent-settled`
   claimed messages with `admitContinuation(messages)`, in addition to
   independently admitted new human messages when that product route exists.
   A subsequent empty turn cannot mint authority. Reject unrelated/manual
   user input, unknown sources, repeated notice IDs, mismatched run/end and
   stale owner; do not convert nonhuman sources to user. The first narrow
   implementation intentionally does not adopt old parked/resident
   activations from a preceding unknown grant, so those remain unconfirmed.
4. On a root turn/end, observe the official whole tree with
   `waitForStable()` rather than reporting the first turn's provisional
   answer. On idle, recheck current ownership and the immutable seq, and use
   the latest durable, exact root final assistant result (not an activation
   receipt, child message, old answer, mere idle or board state). A failed
   child is a fact for the root to integrate, never proof of goal completion.
   Pending/unknown/parked is not success. Release listeners with close on
   original termination; it does not stop other tasks. The current public
   ordinary carrier waits only for parent idle and rejects later turn
   numbers, so merely enabling the official Standard preset does not yet
   satisfy the flagship multi-agent requirement.
5. On explicit same-root user Stop, revoke original Host/action authority,
   stop the parent through its actual original current-owner gate, and use
   `retireChildren()` only with the exact Stop citation to await official
   drainDescendants([root]). It stops descendants, not the parent, and
   requires the original root owner to release that instance before new
   child admission: the official service closes child admission for that
   root until it leaves the registry. Do not claim the user can immediately
   launch more children on the still-drained live instance. Unknown cleanup
   stays unknown, without retry or global shutdown. Official interrupt
   only cancels a child's current turn, preserving queued work and
   descendants; it is not full Stop. Do not use the archive/deletion
   workspace event as a shortcut that could stop unrelated job/schedule
   ownership. Parent/session reopening remains an original-controller
   lifecycle decision, not a new Agent created here.

## Tests and next real acceptance

On the available cloud Node 24.24.0, the deterministic new helper test:

```sh
node --test packages/dsh-ordinary/official-tree-owner.test.mjs
```

9/9, no actual API, physical desktop, devices, external model or private
profile. Tests use controlled object-shape events, including same-tree exact
notice, foreign/early/duplicate, parked child, failed child, genuine root
seq changes, nested recipient, retired/replaced root, scoped Stop/unknown
cleanup and additive guidance. They are not a real official Agent runtime.

The previous pinned cloud Agent graph was lost during executor replacement;
no large dependency rebuild was attempted. The next integration shall use
the already installed/verified independent official alpha.2 fixture. Relevant
actual upstream tests are
`packages/subagent/subagent/tests/parent-result.spec.ts`
(`504cffd73c565b6b64ffff7e4f3b56b152da0528` starts one child and observes a
second actual parent model request),
`snapshots/session/subagent-parallel/execution-order.mjs`
(`bfbf1ec759729c6a504ba686481bd1dff73e0ca8` requires overlapping children),
and `packages/sdk/server/tests/wait.spec.ts` for wait and release races.
Adapt the existing actual ordinary fixture, same primary model and
authenticated request: model chooses original native subagent tools,
returns provisional lead turn, child A and B overlap, parent receives
actual structured settlement, final reply only after required tree idle
plus later root result. Fail/Stop/foreign session cases must stay unconfirmed,
and actual user steer needs its own exact new authorization. Real semantic
judgment, actual child completion, physical owner, full Stop/reopen, and
user experience are not accepted yet. Preserve the currently functional
single-session ordinary path and original status.
