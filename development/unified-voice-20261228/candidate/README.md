# Selected A/C/D first-decision and frame/continuation candidate

Independent contribution; not the default Host, not a second production
Brain, not a real model/ASR or desktop acceptance. The trusted original
Host/ComputerSession must admit the exact provider, request, task, revision,
scope, owner, frame, input lease and Stop before actual transmission or effects.

Provenance: original Dot `2adb62315ae8dabb88c34401858e7c317fde37c0`, later
`253734693d6b91a1b3d8a1eef6deb2d4e5eb164a`. Selected the frame and first
decision contracts rather than merge old versions of CORE/TASKS/Host.
UtteranceLane remains in its earlier candidate branch; see the original
Capture/Host integration in current branch rather than introduce a parallel mic.
Updated frame lease, verified readback, prepared first and computer sequence
tests use exact pinned public Freefall software, not the private Stage 9 Host.
No private model transport or account/user data copied into this directory.

This iteration:
- Initial frame selected once; provider can use the retained exact original
  with current model/image scope. A/D do not require input scope. C last-post
  requires real owner input scope, current target, frame and lease.
- Subsequent heartbeat does not by itself invalidate the retained original;
  stale age, changed mapping/target, evicted or changed bytes, Stop or revoke
  deny. A verified post-input frame may directly become the next observation
  without a second artificial post-verification frame wait.
- The promoted first-decision interface uses the existing reserved provider and
  authenticated original ComputerSession's space/grammar (idle owner does not
  create a Brain before C is claimed). Real strict SSE body proof and
  current authority required. A/D no extra Session. No tool or input side
  effects are executed here; only an accepted C candidate may be handed back
  to the current owner with the exact original lease.
- Selected frame/route/readback/first-decision interfaces have moved, not been
  copied, into the public runtime; the original private SessionBrain seed
  hook is being tested. The isolated ComputerSequence is not a production
  per-step Brain scheduler.
  The actual screen and provider authorization bridge, D session association,
  device tests and latency measurement are still separate acceptance gates.

Reproduce from repository root with UP a clean public Freefall checkout
at 9c899c04a16f013cac4e5ec325580dcf4c4253e4, the existing required dependencies,
and prepare_engine from this branch:

```bash
stage=$(mktemp -d)
candidate=$PWD/development/unified-voice-20261228/candidate
export UP stage
(cd development/computer-engine-next && python3 -B -c '
import os
from computer_engine.runtime import prepare_engine as p
p.UP=p.Path(os.environ["UP"])
p.prepare(p.Path(os.environ["stage"])/"engine")')
cp "$candidate"/src/computer_engine/runtime/*.py "$stage/engine/src/computer_engine/runtime/"
(cd "$stage" && HOME="$stage" PYTHONPATH="$stage/engine/src:$UP/tests" python3 -B -m unittest discover -s "$candidate/tests")
```

66/66 software tests passed in the prepared public tree, including real
public FrameRing/LineParser/DryRunBackend and strict MockTransport SSE.
Actual acting lock remained enabled in the fixture; dry-run input is still
not native OS permission or real input/effect. No true model service or real
screen/device. See docs/UNIFIED-VOICE-HANDOFF-20261229.md.
