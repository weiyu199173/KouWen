# Official no-Session first decision (rc.4 text carrier)

This is not an installed Stage9/R9 approval and does not enable a microphone,
an input owner or a real model request. The installed original alpha.1/alpha.2
provider was not recovered for this implementation. The audited public pinned
provider is rc.4, not evidence that a private installed provider matches.

The actual no-Session path is `agentDefaultModel.currentSelection()`,
`llm.prepareCall(config, signal)`, then the prepared single-use stream. The
carrier requires the public rc.4 API-key plugin apply, LLM prepare and default
selection method fingerprints, exact loader row/fiber and service identities,
registered provider directory metadata, explicit configured
`deepseek-official / deepseek-flash / off`, and the existing official API-key
candidate's configured status for the exact official Messages recipient.
It does not read or export credential references, key, authorization objects
or header values. Public registry metadata + loader identity is not an
independent attestation of private adapter internals. The installed official
provider itself still owns its auth resolution, serializer and SSE parser.

Readiness calls only nonsecret selection/metadata/status. Preparation for an
authorized request may internally refresh the *original* official model
catalog (/models); no task data is present in that metadata operation. It is
not a second inference. Do not make a readiness probe call prepareCall or
intercept the original shared catalog refresh timer. The original paired
wire-fence adds an isolated no-Session lane: exact user/system text, fixed
model, cap and thinking disabled; no tool, attachment, extension data,
Session ID, extra header, alternative recipient, second Messages POST or
retry can reach the original fetch inside this lane. Actual text delta alone
is provisional; complete stop + text-block/usage agreement is required.

## Image limitation (fail closed)

Public pinned `@deepseek-ai/dsh-llm-deepseek@0.3.0-rc.4/lib/index.js`:
- L331–352 exposes Files limits/retry policy, not per-call inline-only.
- L1593–1609 uses mounted attachment service for every image ref.
- L1627–1640 calls `files.resolveAll`; L1439–1471 calls
  `ensureUploaded` for each image. L2321–2344 tries Files before fallback
  to inline only after FileResolutionFailure.
- L2869–2910 registers the original adapter; its private files/dependencies
  are not public per-call options. Exported constructor dependencies do not
  license replacing the existing configured provider, opening another
  credential client, mutating shared Files storage, or deliberately causing
  remote failure to reach fallback.

Accordingly `describe` reports `inlineImage:false`; an image reservation
or supplied frame rejects before preparation/dispatch. No image uploader,
private Files cache manipulation, aliasing or text downgrade is installed.
A no-frame A/D request may use this text carrier when the actual trusted
owner pairing supports it. C cannot use this version. Future inline C
requires an actually verified official protocol/provider that supports a
bounded in-request image without Files or a separately approved official
provider change. Never infer that from the Flash catalog's image modality.

## Owner integration

The module is private to the existing Node official companion process.
`createOfficialFirstProvider(ctx, existingWireFence)` yields status,
one-use reservation and a cancellable normalized stream. Reserve only
with actual original Host/owner's exact task/revision/request/profile/
authority epoch/deadline/current grant and a live AbortSignal; there is no
authority in that callback or the descriptor alone. The owner checks
receipt, route, revision, C frame/action grammar and D Session ownership.
An absent existing authenticated Host/native↔Node request/receipt transport
means native first binding ready must remain false. Do not pass a stub
callback, repurpose the DSH work task, mint Session ID or create a parallel
socket/client. No input hardware, screen or real API is exercised here.

Verify with the pinned public dependencies already installed:
`node packages/dsh-companion-bridge/test/official-first-provider-rc4.fixture.mjs`

The fixture runs actual public LlmRuntime and DeepSeekAdapter parsing against
an in-memory synthetic transport (the official URL is never sent externally),
and real public module apply/method fingerprints. Loader, selected volatile
values, configured credential status and auth response are synthetic;
no real configured official account/provider or installed app is attested.
The paired old text and speech regression suites remain required.
