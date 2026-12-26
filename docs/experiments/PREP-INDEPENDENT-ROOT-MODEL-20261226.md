# Independent KouWen main-model and semantic proposal seam

Base source `12271d15218d26bbc0d5eab9ee3ecd986edbf6bc` (tree
`e2a7c92f5d909d644077867d2f24e1d2ad573dae`). Product decision is the
independent companion architecture: KouWen owns the conversation, memory,
task and authorization; Freefall is a capability; DSH is a replaceable
execution backend. This candidate introduces no production entry, runtime
package change, new database, model route default, account holder or scheduler.

## Actual existing code and official provider

The original `CompanionHost.command` at this base wraps every plain keyboard
input in "DSH new task"; the ordinary voice path also requests a fresh DSH
task. The independent `Assistant`/profile/epoch and `Delegation` lifecycle
already exist and must be the sole local owner. The existing single-slot
`delegation.start` atomically replaces the previous foreground task and
must **not** be called for an additional independent task while the old
one is active. Queue/multiple-root admission requires the existing
Host's explicit actual authority and durable identity, not model output.

Original `ChatEndpoint` is an explicit text-only provider abstraction but
has fixed legacy max_tokens and the old external route intentionally
does not disclose dialogue, notes, or prior result. Do not turn these old
privacy defaults into silent cloud-history permission. The old isolated
voice intent candidate is not a general independent cognitive provider.

The pinned official alpha.2 source `22f5e5ba5fe4990824a6d5101e75d752763d9ac0`
has a provider layer independent of Agent creation:

- `packages/core/agent-default-model/src/index.ts` blob
  `83a01f2fb79a382758605a57eda1f2301c4490d3`, lines 65–75,
  returns the original provider/model and optional reasoning preference.
- `packages/llm/llm/src/index.ts` blob
  `d214f8d32d557effa104ff76647cc609cf2a0514`, lines 891–941, 965–1019,
  resolves the exact adapter, materializes its defaults, validates
  requested reasoning, freezes config and permits a prepared call to
  stream only once with the same config.
- `packages/llm/llm/src/types.ts` blob
  `f7ffde1badad86692f4a56b4aeb5ff9a3b6c30a5`, lines 543–549, 577–618,
  explicitly permits one-shot identity-free request user input,
  one-shot system text and an optional sessionId. No DSH Session or Agent
  is needed for the underlying stream. Official stream protocol lines
  494–521 has explicit finish; a partial/malformed/non-stop completion is
  not a complete intent. No raw reasoning or provider identifier is
  forwarded to the Host.

This permits the already configured official provider/model and reasoning
to serve the independent root's explicit cognitive call, without reading or
copying its credentials, creating a DSH Agent or using DSH as the user's
dialogue authority. A configured non-DSH model provider may implement the
same text/proposal boundary. Only use an actually authorized receiver
and original current local grant; official configured credentials do not
authorize sending more context or unknown personal memory.

## Minimal composition with original Host

Python `desktop.assistant.root_intent.RootIntent` captures the actual
original request identity and selected local context in a frozen object.
The original Host, after its already trusted complete text/voice entrance,
chooses only the dialogue/context explicitly permitted for this provider:

```py
intent = RootIntent(
    original_request_id, complete_user_text,
    history=tuple(explicitly_authorized_dialogue_rows),
    task=actual_current_delegation, task_state=actual_state,
    share_task=explicit_task_context_authorized,
)
wire = intent.wire()
```

Default history is empty; task context is hidden unless explicitly selected
for this receiver. A real local Delegation object and request id remain
private, with no profile path/task ID/revision/credentials in the model
payload. This module reads no database/project files and creates no task.
No general dialogue or old notes are automatically retrieved. Preserve
KouWen's own persona/preferences in its profile; configurable main-model
persona composition is still an integration step, not a DSH persona swap.

The private official model-side entry:

```js
const rootModel = createIndependentRootModel(ctx, {
  owner: exactOriginalCarrierOwner,
  verifyCurrentInput: originalAuthenticatedInputEnvelopeVerifier,
  current: originalHostGrantCurrent
})
const response = await rootModel.run(owner, wire, originalRequestSignal)
```

The original authenticated transport must additionally bind the exact
requestId and payload bytes/context disclosure to current user input,
selected project/profile and configured recipient. The adapter itself
is an in-process function, **not** a Remote, public command, or new
transport endpoint. It accepts only that trusted owner, one use per
exact request, checks currentness before dispatch and during stream,
uses official prepared config unchanged (no imposed effort/token/test
budget), no tool declaration, no Session id, no alternate route, and
returns only original complete text or fixed unknown/not_admitted.
Closing aborts its in-flight owned signals. No action follows unless
the original Host receives and verifies this exact response.

```py
proposal = intent.parse(response_text)
# Require proposal.origin is the still-current admitted RootIntent,
# exact original owner/project/profile/epoch/task revision, and all
# original action/scope checks. model response alone is not authority.
```

One JSON proposal in the selected language, exact keys:
- reply / clarify / stop_candidate: message (Stop candidate is **not** Stop)
- remember: fact; recall / forget: query; correct_memory: query and fact.
  Values must be literal parts of the actual new user input; existing
  explicit-memory authority and existing same-file one-match/CAS
  remain mandatory, not model-generated permission.
- delegate / continue / revise / independent: goal. Continue or
  revision applies only to the exact previously selected task shared
  with the model; a paused task cannot be silently revived. Independent
  must not replace or retire an active task. Goals are proposed descriptions,
  not grants. Only the original Host commits the matching Delegation,
  queues separately when needed, and sends explicitly assigned work to
  the currently registered compatible execution backend. Root direct
  answers and local memory operations do not create DSH Sessions.
  The original full user message is still available locally to check
  model proposals and maintain user authority.

Use the original Host publication fence/Assistant epoch for direct answers
and existing local retention policy (not an additional history file). Exact
Delegation.current/revise/start CAS remains the only task mutation. The
independent DSH tree helper is for work already assigned by this Host,
not a second root brain.

## Executed software and unverified boundaries

```sh
node --test packages/dsh-ordinary/independent-root-model.test.mjs
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -q desktop.assistant.test_root_intent
```

Cloud Node shape fixture 5/5: one configured model/provider/effort, official
prepared default cap, tool-free identity-free request, invalid owner/fields,
late route/owner/close, invalid/missing/tool/max-token finish, no replay,
no raw reasoning forwarded. No real official provider or model was called.

Real original Assistant/Delegation code and private fictional SQLite 6/6:
direct reply creates no task/memory; scoped history and task goal include
no identity/path; real original revision CAS makes old candidate stale;
independent candidate leaves actual active original task unchanged;
untrusted/extra/duplicate JSON and invented memory text are rejected;
Stop suggestion and paused continuation cannot mutate the actual task.
The first fixture was missing one small original import after the cloud
reset, restored only original model.py and reran successfully.

No production Host/IPC hook, active α2 provider fixture, real cognitive model,
real GUI, device, or actual user context was opened. The previous locked
large official software runtime was lost on executor replacement; this
candidate relies on the exact official source contract and local shape/CAS
tests, not invented alpha.2 runtime acceptance. Next actual isolated
provider fixture must drive genuine `ctx.llm.prepareCall` + stream under
the same official installed adapter, one selected synthetic provider,
prove no Session creation and no tools; then original Host signed carrier
and direct-vs-delegated user acceptance, before actual external activation.

## Later actual official alpha.2 software proof

The small isolated runtime became available without reinstalling the SDK or
launching Desktop: 12 published npm lock entries, 11 MiB installed,
scripts disabled, exact dependency integrity in
`packages/dsh-ordinary/fixtures/independent-root-alpha2/package-lock.json`
(SHA256 `006cfffa2060b0edd3af946c058653b524e9a7688aadcf37ed35a7833cdcfdc6`).
Official LLM main compiled SHA256
`b23434626938745477f239bec0910eacf9fc935853a08340fd0f5ba4014a9614`
and Cordis 4.2.2-alpha.4 main
`5941791d9e44c93c53f8a41c69401cf9fe34298dbec47cf0e4144df944f99853`
match the already independently verified official Desktop alpha.2 public
ASAR files. No original installed profile or credential was accessed.

Use a separate temporary directory containing a copy of the two fixture
manifests and the locked public modules, never a live user DSH profile:
```sh
# Only if the locked fixture modules are missing; scripts remain disabled.
npm ci --ignore-scripts --omit=optional --no-audit --no-fund
# From the KouWen source checkout:
node packages/dsh-ordinary/independent-root-model-official-fixture.mjs ABSOLUTE_PRIVATE_FIXTURE_DIR
```

The actual published Cordis alpha.4 and official LlmRuntime alpha.2 executed
the original `prepareCall` and `stream` with an in-process fictional
adapter and synthetic selection service (not the full Desktop).
Four actual runtime streams: configured route A/high then B/medium, original
adapter-supplied 4096 default preserved, genuine official call preparation,
no Session or Agent service even present, no tool schemas or Session id,
raw reasoning not returned. Replay, unauthorized owner, non-stop terminal
and withdrawn request are refused or unknown, zero network and subprocess.
The Node 5 and original SQLite 6 tests remain unchanged. Tests do not prove
real semantic decisions, actual provider-account access or physical Host
transport; those require the independently integrated owner/consent path.

The complete product is intended to carry the full official DSH engine as
its default replaceable execution backend and support official updates.
The first model provider is the user's configured official choice, not a
new account or hidden second model. Switching providers is independently
authorized. This source fixture does not install the product or activate
a real request.

## Paired ordinary integration

The existing ordinary desktop plugin can explicitly opt in through the protected
`DSH_KOUWEN_ROOT_MODEL=1` startup flag. Its own private pair and original
process identity are reused. The Python `OfficialRootModelLink` requires the
original ordinary readiness, exact original child peer, signed one-use
request/payload hash, current Host input and authenticated result. No
utterance or preference is written to the local grant. Only actual accepted
model-produced delegation can be claimed once by the existing ordinary
carrier, with the derived work goal hash separate from the authenticated
original voice receipt hash. Old ordinary grants keep their exact old domain.
There is no new provider or execution permission, no automatic retry, no
fixed model/effort/task duration, and no extra Agent/Session for direct reply.
The 45-second bound applies only to local connection establishment.

The existing independently configurable personality plugin exports its scoped
presentation section for the admitted independent-root turn, not a new
personality file. It uses only explicit Settings values, not previous private
memory; the actual official model/runtime fixture checks configuration-shaped
fictional preferences on successive selected model calls, disabled omission
and no unauthorized section. The prior separate Settings fixture proved
actual official profile persistence. The complete installed alpha.2 graphical
Settings/runtime is not yet exercised here.

Actual software tests: Python RootIntent 6, Node adapter and signed grant
9, actual locked alpha.2 LlmRuntime/Cordis 4 streams (including actual
candidate personality section); zero external calls. The new physical
Unix/official-model test stopped at its environment socket probe with EPERM
and is skipped. The complete real paired Desktop, actual configured account
and actual user have not been tested by these candidates. The original
Host requires its own trusted binding and permission before use.

Local deterministic candidate packages: ordinary preview.6, 22003 bytes,
SHA256 `1205a3671f0e67d65e8502c67fd51b608a0757f0a623c43718261c503ccac0bc`;
personality preview.2, 7176 bytes, SHA256
`f493b98b8ddd432e1b6472ddbd6e071605b6451d07663a306137b6c68c4df305`.
No installation or publication of packages was performed.
