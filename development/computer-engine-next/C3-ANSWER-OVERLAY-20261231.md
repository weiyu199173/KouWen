# C3 answer overlay, source candidate 2026-12-31

## Scope and model contract

The accepted C3 annotation capability is unchanged. The optional new
`kouwen.c3.answer-overlay.v1` capability is advertised by the genuine native
owner only when its existing text renderer is available. The selected C3
scope already includes this independent presentation surface (schema 9);
no additional physical permission or reapproval is introduced. The default
A-only/no-screen and legacy first-decision modes keep their existing grammar.

The single existing model first stream can choose ordinary A text or an A
answer with a short typed `overlay` array. It retains a natural-language answer
body for conversation details and fallback. The model decides whether the
screen is an appropriate answer medium, placement, concise line count, and
whether to preserve, erase or clear existing annotations. It receives the same
current image and same context; there is no second model planner/task or
local semantic keyword routing. The optional plan is strictly bounded (8 lines,
6000 UTF-8 bytes, one text primitive required). The model is instructed to use
the existing normalized 0–1000 coordinate space; the original LineParser
converts the selected marks to exact frame pixels.

## Actual native presentation

1. The strict verified model terminal retains the actual first-frame lease.
   A malformed/unsupported proposal does not remove the real A answer.
2. The original authenticated Host accepts A, with its existing request hash,
   authority, and target-independent claim. The optional overlay count is
   only metadata, not authorization or an effect receipt.
3. Presentation uses a single private native `answer_overlay` batch command,
   separately correlated by a new unique id, not the current physical command
   id. No target alias, physical task id, physical input lease, SessionBrain,
   keyboard/mouse action, or external application is created. The native
   gate reparses every primitive, checks selected display/scope, current
   geometry, privacy, Stop, real owner, no pending/unknown input guard, and
   uses the existing transparent pass-through X11 renderer.
4. The same originally observed frame must remain retained on the same signed
   scope and mapping; only display-only presentation may use an original up to
   8s old while latest must satisfy existing freshness (3s); C physical input
   and model image acquisition still use their unchanged 3s rules. The
   original frame is never relabelled as a new frame. New genuine utterance,
   Stop/revoke, newer speech cue and stale mapping veto old presentation.
5. Only the complete native batch's actual per-mark mapped/input-passthrough
   receipt, original frame seq, kind, TTL, and exact native monotonic completion
   clock count as success. The original Host claim also checks its authenticated
   receipt hash. Partial/missing/stale/wrong ACK is never success.
6. On actual success, the A natural answer stays in the local conversation
   details, but conventional answer bubble/public local-chat projection for
   that request is suppressed. No provisional answer delta is displayed for
   an overlay plan. On failure, while the original request remains current,
   the true A answer is displayed normally. New intent/Stop retires the old
   request instead of reviving its answer.

## Limits of this first increment

- X11 and existing native C3 annotation capabilities only. Existing primitives
  and bounds are preserved. Text currently uses the renderer's existing
  uniform font and plain Unicode mathematics, not user-adjustable sizing,
  LaTeX or rich text. The model controls line spacing/placement/conciseness;
  real font scaling is a separate enhancement.
- A batch can comprise several actual native marks; if a later X11 glyph or
  geometry operation fails, already painted earlier marks may remain until
  normal TTL/clear. No success notification is suppressed in that case.
  The renderer retains its original protection/cleanup behavior.
- Software tests use an authenticated synthetic native peer and strict
  synthetic model stream; this does not claim real cloud or user's display
  acceptance. Actual integrated native release build and real-machine
  user testing remain separate.

## Synthetic evidence

- 50 Python tests passed: actual first transaction and native ACK fixture,
  A no C task/Brain, one model stream, wrong/missing ACK fallback, no new
  capability, invalid/outside plan, Stop before claim and late ACK after
  Stop/new answer, genuine newer generation, independent frame age,
  existing multi-target A/C/D and C3 drawing regressions.
- 17 original Host projection / first-decision tests passed, including verified
  A overlay silent bubble with complete detail.
- 7 native core synthetic renderer integration tests passed, including
  no active C task, native gate/receipt, no OS post, false receipt/Stop/scope.
- Integrated native wire/release and visual acceptance are tracked separately.
