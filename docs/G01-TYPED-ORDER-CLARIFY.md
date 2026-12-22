# G01/G09: exact local alternative, not a generic order command

Parent GitHub main `5098c1dcd797168ecbe4d27cdfd3586b2a1062a6`. The current browser already produced a general “指代不明确” when a valid pointer existed. It used the same `unknown` for both the explicit alternatives and unrelated dictation. With a recent valid geometry read but its point cleared by a new wake, a genuine explicit alternative instead told the user to repeat “选这条”. No existing wrong selection was observed.

The candidate only types a closed grammar: `这个还是那个` / `那个还是这个`, optionally a single question mark (and the parser's existing terminal punctuation handling); no broad “还是” or question-word inference. The existing opt-in Controller consumes the enum for a strongly invited final utterance only. Timeline keeps the enum only on voice `decoded`, with its normal adjacent clock/scope handling; it does not retain or output recognition text. Existing ordinary editable draft stays independent/unsent. The read-only order panel prompts “不确定你指的是哪条，请只指向一条订单”. This does not claim two DOM records were found. No geometry fetch, selection, task, execution or authority is added. This guidance does not appear without existing scope and timing evidence. Without a current pointer it may appear only with the same conservative recent-probe / current-speech / contiguous event conditions as the other no-target terminal notices. Ordinary unknown behavior is unchanged.

## Actual entry point, before/after

The software chain is genuine Python Capture/VAD, wake fusion, Host/Handler `/api/timeline`, order geometry route, and unchanged JS stack except for the patch. PCM, local streaming/final ASR and wake-adapter output are synthetic, HTTP streams go to in-memory Handler, and Node supplies a fictional DOM and clock. No model implementation/network/audio device/real Chrome/OS action, and no result from the user's Mac. The locally advertised Chromium wrapper has no backing executable; Playwright alone is insufficient, no installation attempted.

1. Real local P produces A. A live “帮我选这条” preview clears A without a geometry check. Final “这个还是那个” was unknown with generic copy; now typed clarify with the specific copy. Replayed select does not restore A, and a new independent wake with real final B still succeeds. An old clarify after B is ignored.
2. New wake cleared the point but had recent read-only context. Exact reverse phrase was unknown followed by “选这条”; candidate shows the specific prompt without any geometric call or inferred point.
3. Hold actual decode and replay an old A with a new diagnostic sequence slot between the genuine onset and terminal. Candidate emits a true enum, but the order page withholds the targeted copy when there is no pointer and adjacency fails. No old target appears.
4. Five quoted, negated and ordinary-question controls all remain unknown, never typed clarification or any probe, with their same independent editable draft.
5. Missing frame clock does not display specific guidance even with a correctly classified utterance; unarmed speech does not emit any order enum.

Candidate unit tests: Node 9/9, Python 15 pass + 2 real-model-only skips. Before/after fixture runs five scenarios each, all with zero execution/writes; all geometry counts were identical. Test-only stale metadata copies are not claims of a concurrently decoding ASR. This does not assert user speech recognition, real browser layout/focus, two native windows, or product completion.

## Offline reconstruction

Prepare `before/source` from exactly the 39 files in `5098c1d-pins.txt`, not from mixed branches. The comparison runner verifies each file's Git blob identity, creates disposable local copies and applies only the provided diff in the candidate copy. Use the prepared `after/source` to run unit tests, or apply the patch to a separate local tree of the fixed base. Data files/fixture helpers are for independent reproduction, not part of the product patch.

```sh
sha256sum -c QA-SHA256SUMS
python3 -I -B verify_and_replay.py
(cd after/source && node --test desktop/pet/tests/order-demo-feedback.cjs)
(cd after/source && python3 -B -m unittest desktop.test_timeline desktop.voice.test_partials)
```
