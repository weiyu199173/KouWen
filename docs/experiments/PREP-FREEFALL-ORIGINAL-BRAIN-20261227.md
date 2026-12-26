# Original Freefall Brain integration evidence (2026-12-27)

This is an independent software candidate. The original full upstream source remains the
exact Freefall gitlink at `a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a`.
No upstream planner, command grammar, instant route, decision engine, session, task
queue, provider, voice, memory, routines, drawing, or Stop implementation has been
replaced. The application's thin transport embeds the actual `Hub.websocket`
endpoint on a private loopback port and uses the original app/brain nonce-HMAC
owner proof. The optional secondary MCP socket is not exposed by this app entry.
The native worker/Root remain authoritative for capture permission, input, release,
task ownership and independent readback; upstream task-completed is not proof of
a physical effect.

## Reproducible original runtime

- `desktop/qa/freefall_original_source_lock.json` verifies every original
  `src/freefall/` file (117 files), original pyproject, full dependency hash lock,
  and original protocol schema. It does not copy or substitute the upstream source.
- The upstream official full repository and MIT license remain in the gitlink.
  The package-only source archive may include all 117 runtime source files and
  the original manifests, README, license; it is not a substitute for the
  complete cross-platform source repository.
- Run `python3 -B desktop/qa/prepare_freefall_runtime_lock.py <verified-upstream> <new-lock> --profile ordinary-linux`
  to derive the exact documented Linux ordinary base profile from original
  hash-pinned requirements. The original full lock, including optional local
  speech dependencies, is available unchanged with `--profile original-full`.
- Ordinary Linux lock SHA-256:
  `f696559d66febd912fca5f19e79e352c32b1232e175e5a23ff48734ef1b69380`.
  Original complete lock SHA-256:
  `4ee9be1aedcdea58f33205cfeefc43595d7475dcaef07329b2ec0b56709f3c60`.
  Original v1 schema SHA-256:
  `be92f4d167f3fcc63a99e0958c82051e7d94023807521ab39dab3f4e45302e70`.
- Actual isolated installation of the 34 original ordinary Linux dependencies
  used `uv pip install --target <private-dependencies> --require-hashes --only-binary :all: -r <verified-lock>`.
  Original versions include websockets 15.0.1, httpx 0.29.0, mcp 1.30.0,
  Pillow 13.0.0. The optional local model packs are not installed for the
  ordinary cloud route. The complete official lock is not removed.

## Actual software results and boundaries

The 136 fetched upstream source/schema/selected-test files matched their original
Git blob identities. The upstream ordinary protocol/instant/stream/voice-stop
tests ran on the exact isolated base runtime; the selected repeat was green.
A separate earlier compatibility run had 72 passes and 9 Unix-socket failures
because the cloud sandbox denied AF_UNIX sockets, not because the tests were
removed or modified. Those denied Unix tests were not bypassed.

Actual app-owned original Hub fixture: **5/5** on the exact lock. It used a
fictional screenshot and the original fake/local backends, tested original
streamed planning then a second instant command within one authenticated session,
owner/old-frame refusal, the actual independent Stop thread, private/background
session/routines/memory protocol, and original fake Live start/voice binary/audio/
Stop. No actual capture, microphone, physical input, audio playback, paid model,
or external provider call occurred. Original optional feature events are checked
against the exact upstream schema and explicit native capability/permission; a
running fixture is not evidence that each native Linux feature is implemented.
The caller declares only real native capabilities, never blanket confirmation.

The initial Linux desktop integration and selected authenticated external provider
route have independent tests; they require actual native scope and approved
provider/recipient. Physical outcomes and all platform-specific modes remain
subject to real acceptance. Do not treat this evidence as a completed flagship
milestone, real user installation, or permission to start an external model.
