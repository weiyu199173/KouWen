# Unified speech, multimodal first decision and performance optimization — 2026-12-28

Status: approved product direction; independent development branch, not released or device-accepted. Public baseline: c81bff33115b0b09de2c9238c081666705a2534d. The separately retained Stage 9 successful candidate is the integration and rollback reference. Do not replace it with the older public entry point; no private checkpoint, credentials, user data, actual voice/screens, or private diagnostics belong in this repository.

## 1. Adopted contract

- One explicitly activated, visible continuous conversational microphone session. No mandatory repeated name wake, no user-selectable normal/computer voice lanes. The OS capture, screen scope, recipient, and input permissions remain explicit and separate in meaning; a single informed authorization flow may collect them. Muting, fully revoking capture permission and stopping a specific task remain distinct. No auto-reauthorization on restart.
- Local lightweight audio VAD, echo management and bounded ordered audio; retain pre-roll and tune sentence endpoints from measured accuracy and latency. Cloud ASR receives one final accepted segment; no silent local recognition fallback, no speculative action from partials. No promise of native streaming ASR in this version.
- One preauthorized local adaptive screen stream, bounded latest-frame buffer, no duplicate capture owner or UI image relay. On a completed transcript, join one fresh authorized compressed frame and minimal current task context. Send one multimodal inference stream for the initial route and initial result. Use a real provider's supported ephemeral inline image protocol where available; do not default to a persistent Files upload or deliberately trigger fallback. Track separate HTTP and inference counts. If image scope unavailable, A/D may continue text-only; C must obtain permission and a fresh valid frame, or clarify.
- Model first returns a complete short route/disposition/relation marker: A ordinary answer; C native computer action; D official DSH delegation. A continues its answer in the same stream with zero DSH Session. C emits a complete first action proposal tied by the host to the original observed frame, task revision, scope and generation, never raw authority; consume it once in the original Freefall planner/action gate lifecycle, not as another text planning request or a user-pointed raw command. Additional visual planning only when needed for actual state. D uses a real paired official DSH Session (create or resume exactly one for that execution). Model labels never confer permission. A/C/D are capabilities of the same independent KouWen; maintain one authoritative task/revision and real execution references. Receipt, input posted and verified effect remain distinct.
- Stop immediately vetoes new work for the intended task; a correction retires the old revision, not unrelated tasks. Unknown effects are investigated before retry. User-facing bubbles project actual task receipts, independently of whether the microphone remains open. Keep final VIS, official DSH workbench and tools, original platform permissions and R7.
- GGUF/local LLM is retired from the product (not an optional package): remove its production entry points, boot/download/build/distribution paths after dependency migration; preserve the original archived repository, pinned historical evidence, user files, licenses and reproducibility. Lightweight local signal processing is not a local LLM. Keep Live as a future interface, not a second active ASR chain.

## 2. Performance priorities

1. Minimal context, short first route and streaming complete first action using the approved fast vision model. Avoid unnecessary provider/attachment network round trips.
2. Continuous task ownership and current observed state; avoid reinterpreting already verified goals on every page or action.
3. Frame-change and application-response-based settling rather than blind sleeps, with true result verification.
4. Bounded latest screen frames, capture/encoding not delaying Stop or native input; adaptive rate and exact aspect-ratio mapping.
5. Measure lightweight first frame, larger/cropped authorized frame only when needed; keep sufficient legibility and valid native mapping.
6. Production dependency closure and one owner/ASR/brain; no GGUF or historical duplicate entry in the distributed product. Do not blindly discard VAD/runtime dependencies.

## 3. Six integration batches

1. Record direction, restore and verify Stage 9 reference, define typed route/utterance/frame/task envelopes and tests (current batch). Work on independent branch and separately held authorized private copies.
2. Single ordered microphone/VAD and cloud final-only adapter; stress late/duplicate/overflow/mute/revoke. No background audio upload, no live provider in software fixtures.
3. Single fresh compressed frame and one initial authorized multimodal stream; invalid/stale/generation/permission cases deny effects. A/C/D route cases and mixed examples.
4. Integrate A response / secure C prepared first turn / D official task with original lifecycle and verified receipts; distinguish state and voice lifetime; current verified Stage 9 native owner and DSH authority remain. Do not silently switch execution capability.
5. Authorized Linux actual benchmark, compare same cold/warm typed versus spoken tasks. Measure end of voice, endpoint, ASR completion, first valid route/action, input receipt, independent visual readback, bubble. Record P50/P95 and actual model/HTTP/Files requests, image bytes/dims, frame age and resource use. No raw voice, images, credentials or user task content in shared diagnostics. Initial improvement targets 20–35% first-action latency, 15–30% comparable multi-step task time are goals, not results.
6. When appropriate replacement has passed acceptance, retire redundant production paths, generate per-platform minimal locked dependency manifests and real Windows/macOS acceptance. No history rewrite or data deletion. Do not alter product goals, final VIS, R7 or official DSH capabilities.

## 4. Public source mapping

Reference `development/computer-engine-next/computer_engine/speech/{ingress,pipeline,adapters}.py`, `runtime/{speech_delivery,ingress,app_binding,voice,session,owner_generation,native_owner_process,native_control,presentation_binding,renderer_binding}.py`, native owner/platform modules, and existing verified Freefall parser/authorization/dispatch/settle path. Preserve `desktop/assistant/{delegation,session,task_history,visual_progress}.py` ownership semantics while fixing single-slot limitations for independent tasks; maintain official DSH bridge/paired Session and R9 maintenance evidence. Retire KWS mandatory runtime, duplicate mode selectors, local STT fallback, Go/USB/GGUF/llama legacy production startup and old managed local-model flags, redundant SDK/CLI/old renderer only when replacements are validated. Existing official R9 patch files and licensing/history remain unchanged.

No runtime modification or performance measurement is claimed by this document.

## C route policy amendment and software progress

For the new C path the owner requested removal of per-action risk inference
and prompts. Keep initial informed scope, native input authorization, Stop,
revocation and current-frame checks for every action. Never synthesize a user
confirmation. A and D are unchanged. This supersedes the earlier C risk
prompt requirement only for this candidate.

The isolated computer_sequence experiment covers two scoped turns with
host-attested readback between them. See candidate/README.md for reproduction
and limitations. Production integration, actual paired DSH execution, private
Stage 9 regression, device checks and performance measurements remain open.
