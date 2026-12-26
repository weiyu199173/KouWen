# Actual original Freefall model decider on the existing authorized stream

Candidate base `d363f9e0b11636a470e180fea210cd0f368e2e95`. Original upstream a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a. No production behavior changes, no new provider/credentials, no device or real model access, no main or milestone change.

Use the existing explicit option `--original-freefall-decider structured:deepseek:deepseek-flash` for the first joint real ordinary test. `local` remains the original offline heuristic choice, not a model. Original registry `freefall.decide` also retains OpenAI Decisions, Gemini Decisions, TypeSafe Jev, Nemotron, and arbitrary supported structured providers; each different real recipient/model requires actual configuration and authorization. The original Config default is OpenAI GPT-6 Luna Decisions; this is not evidence that the existing DeepSeek credential can use that independent specialized endpoint.

Original `decide/structured.py` (Git blob 3572d151c18d09acab9801580464a01836553e03) directly calls the selected original `Provider.stream` with JSON questions, images, and `max(800,128*question_count)` tokens. The existing scoped bridge accepts that exact streamed native DeepSeek Flash payload. The original DeepSeek adapter explicitly disables thinking, uses original temperature 0.2 and norm1000. No assumption about a nonstream Decisions API is needed. The original StructuredDecider validates all question identities and types; a malformed result is not interpreted as acceptance. Actual original RiskGate treats a malformed scoring reply as no known score and asks; on unreachable/timeout, its own established offline fallback and safeguards remain. No substitute KouWen model-risk pass.

Original limits are owned by upstream: Config risk timeout 2.5 seconds; general Brain decision timeout 8 seconds; VoicePipeline addressed/intent timeout 5 seconds; the original settle loop may overlap work and uses its own action-ready policy. These are not real service latency or cost measurements. Keeping the original model/settle/instant path and preserving the provider selection matters more than promising a particular speed. The selected Root routes delegation; original Freefall's decision loop judges the detailed screen/goal/action, risk and verification, rather than a second full planning layer. Current production speech uses one shared sealed transcript; the original VoicePipeline partial addressed/intent is demonstrated by software, not advertised as already installed in the production interactive voice path.

Actual cloud software test `packages/dsh-ordinary/freefall-structured-decision.test.mjs` (1/1, 0.656s) used unmodified original verified upstream source, existing scoped HTTP/SSE bridge, and an owned synthetic provider, not a real API. Four authenticated HTTP/SSE requests, no external connection: original typed addressed/target/step_done/risk questions batched together with a real synthetic JPEG; original VoicePipeline addressed + partial intent completeness batched; real original SafetyGate risk score; malformed risk reply recognized as needing confirmation rather than silently accepting. The recovered cloud runtime used compatible system httpx 0.28.1 and websockets 16.0; previous locked upstream runtime and the already-prepared target machine were separately verified with actual original 34 dependency lock. Do not report this particular test as having reinstalled or reverified the exact 34 wheels. It accepts the exact local locked dependency directory for the real offline software regression:

```sh
KOUWEN_FREEFALL_SOURCE=/absolute/a85 \
KOUWEN_FREEFALL_DEPS=/absolute/original-lock-deps \
KOUWEN_FREEFALL_PYTHON=/absolute/python3 \
node --test packages/dsh-ordinary/freefall-structured-decision.test.mjs
```

No actual provider inference, cost, speaker, screen or user-action success is claimed.
