# Isolated first-decision / frame contract software candidate

These newly written modules are staged for review in an independent development branch. They do not open an audio or screen source, call a provider, create a Session, grant permission, or post input. Only the existing trusted Stage 9 Host and original native owner may supply the real binding, actual current frame, provider completion, and authorization.

Tested against the separately retained, hash-verified Stage 9 brain source with its offline dependency lock: 21 frame-contract tests and 7 route tests passed. The original 67 integration software regressions also passed on the independent full-copy candidate. These tests do not constitute device, model, model-latency or whole-product acceptance. Do not install the examples as another live brain.

Integration next: carry one real authorized frame into a single first-decision stream, bind it to actual task/revision and use the original native gate and complete action parser. A never creates a DSH Session, C must not duplicate the first planner or bypass owner gates, D invokes the existing official paired Session. Reverify immediately before any effect. Do not publish or reconstruct private mixed Host files.

The private, separately retained checkpoint also includes an experimental original ordinary Host endpoint change and a reference final-only speech candidate; it is **not** a second microphone path. Baseline source, original dependencies, old runtime and user data are preserved.

## Ordered utterance software candidate

On the existing host event lane, pass echo-filtered MiniAudioIngress PCM frames
and local VAD events to UtteranceLane. Use one fresh VoiceScope object per
activation. Retire on mute, revocation or source loss. Cancel outstanding
transport separately. Recheck authority before upload and transcript use.
Only submit a returned Segment once. Call complete on terminal success or
failure (including timeout). While ASR is busy this candidate drops overlapping
sentences in full. Review that tradeoff before continuous conversation trials.
There is no live VAD, ASR adapter or private Host integration in this module.

From this directory run
`PYTHONPATH=src python3 -B -m unittest tests.test_frame_contract tests.test_utterance_contract`.
Route tests additionally require the retained Stage 9 Freefall dependency.

## Prepared C first turn (isolated software experiment)

Use a dedicated single-turn Brain with an already completed DecisionTurn.
PreparedFirst supplies one line through the existing stream reader. The Brain
still parses, assesses and dispatches it. Reuse yields no lines. The host must
bind the same task and owner, supply a nonblocking current-frame witness,
and enforce Stop and permissions again at native dispatch. The fixture uses
a synthetic frame and DryRunBackend, including for the live-policy denial.
It does not implement a screen lease, a real provider, or the private Host.
The single-turn limit exercises only the initial action, not later replanning.

From the repository root with UP pointing at a clean Freefall checkout at
9c899c04a16f013cac4e5ec325580dcf4c4253e4 and upstream dependencies installed:

```bash
stage=$(mktemp -d)
candidate=$PWD/development/unified-voice-20261228/candidate
export UP stage
(cd development/computer-engine-next && python3 -B -c '
import os
from computer_engine.runtime import prepare_engine as p
p.UP = p.Path(os.environ["UP"])
p.prepare(p.Path(os.environ["stage"]) / "engine")')
cp "$candidate"/src/computer_engine/runtime/*.py "$stage/engine/src/computer_engine/runtime/"
HOME="$stage" PYTHONPATH="$stage/engine/src:$UP/tests" python3 -B -m unittest discover -s "$candidate/tests"
```

## One-use frame lease

FrameLease.take returns the existing immutable JPEG once for a host-bound
request. Run it on the owner lane with an authoritative mailbox and the
same monotonic clock as capture. Cancel from Stop without waiting for the
target witness. The request owner must cancel transport and PreparedFirst
separately. A lease cannot start a device or grant permission.

### C scope policy update

For the new C first turn, assign PreparedFirst as the dedicated Brain provider
and ScopedFirstGate(source, scope_current=owner_check) as its gate. The owner
must match the parsed command to the initial grant and task. Assessment and
ordered dispatch recheck the grant, Stop, deadline and witnessed frame.
No risk model or action prompt runs on this path. A command within scope can
have irreversible effects. No successful confirmation is synthesized.
The original gate fixture remains as a regression control. This experiment
does not install itself in the private Host or change A, D or later turns.

## Continuing an authorized C task

ComputerSequence joins one frame lease per step to one DecisionTurn and
a scoped single-turn Brain. The host supplies the final stream, performs
native validation and stops transport on cancellation. For the next step,
verify_receipt must authenticate the exact request, actual input and
independent effect readback. Unknown outcomes stay pending. The next request
needs a different ID, the same task revision and scope, and a frame captured
at or after the verification barrier. No repeated initial planner runs.
Stop retires the sequence. The host must retire it on correction or revocation.
The fixture uses separate one-turn Brains and synthetic receipts. It does
not validate live host wiring, session persistence or latency.

Run `UP=/absolute/freefall CHECKPOINT=/absolute/unpacked-checkpoint1 bash verify_offline.sh`
here. The first run keeps public speech modules for the 41 public regression
tests. The second uses the experimental checkpoint speech modules for the 59
candidate tests. Without CHECKPOINT only the 48 public candidate tests follow
the regression run. The old microphone and terminal fixtures require unsequenced
native PCM, implicit microphone activation or partial ASR. Three tests still
fail when directly mixing those fixtures with checkpoint speech. The new
compatibility tests exercise explicit sequencing, activation, final-only ASR
and empty/echo recovery. This is not the private 67-test Stage 9 suite.
