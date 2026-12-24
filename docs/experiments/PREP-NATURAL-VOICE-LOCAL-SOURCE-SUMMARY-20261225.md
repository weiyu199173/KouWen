# Natural voice QA: existing local-source observation summary

Separate two-file follow-up to the
[bounded termination diagnostic](PREP-NATURAL-VOICE-TERMINATION-DIAGNOSTICS-20261225.md).
The original natural QA can have no accepted complete round and no relay
entry: its bounded task slots are then correctly empty, but not evidence of
why no local utterance completed. The original local recognition QA already
reads real in-process `ContinuousSpeechSource.diagnostic_view()`, which
records counts and fixed reasons, not decoded speech. Natural QA constructs
the same source with diagnostics enabled; it previously omitted that
aggregate from its existing local exit summary.

Exact independent candidate
[0770677](https://github.com/weiyu199173/KouWen/tree/0770677c9fad7216b3b5b92e295fd29ffdc85994)
tree `4377152fda2d81a2bff6c1a4d07ef7ec803350b7`, local source-equivalent
`eb7eea77b7b1e8677e88a42b6a262da9fe8a7ce1`, parent 0e195dd:
- `desktop/qa/native_continuous_dsh.py` blob dd97485e38e7e9d94f15a3019fdc0fe94e10bc99;
- `desktop/assistant/test_natural_termination_diagnostics.py` blob b2613bea26a93c3f064a6e402b4390e5e213476b.

Only the existing QA summary helper reads the already-maintained snapshot
once; it adds `local_diagnostic` with exactly validFrames, voicedFrames,
quietFrames, maxConsecutiveQuiet, quietGatePasses, onsets, segments,
decodeStarted, decodeAccepted, incompleteCount, incompleteReason,
retireReason. Counts are exact non-negative bounded integers (not bool,
float or string); unknown, missing or malformed counts are null. Real
zero remains zero. Retire reason uses the original `_REASONS` whitelist;
incomplete reason is separately limited to actual `_Utterance.feed` /
`_no_final` fixed values short, too_long, no_wake, invalid_text, empty,
decode_failed. An unknown reason, absent source diagnostic or exception
is null; no exception text. The original state view contributes
acousticFollowups, targetWakes, targetIdleReturns under the local-only QA's
same output field names acoustic_followups, target_kouwen_wakes and
target_kouwen_idle_returns, with the identical scalar type discipline.

No raw microphone samples, transcripts, model text, paths, key, identifiers,
query/url, exception contents, or time fields enter these additions.
No new capture, listening, controller, diagnostic event, device, API, route,
persistence, UI, scope or budget. Original transport report and up-to-three
accepted-task slots are unchanged. These observations record actual local
boundaries; a short/too-long/no-wake/error reason is not a claim about
what the user intended or a proven diagnosis of any earlier actual session.

## Exact isolated verification

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL \
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
  desktop.assistant.test_natural_termination_diagnostics -v
```

**9/9 passed**, 2.820s, exit 0, no skips, original seven rerun (not new
coverage) plus two new cases:

1. Real original ordered ContinuousSpeechSource/Capture with the existing
   strictly scripted PortAudio substitute, synthetic frames and decoder
   result, real initial quiet gate, one complete accepted utterance and
   one short incomplete, source stopped/known release and fake open/close
   each once. Explicit projection matches every whitelisted actual source
   field, valid frames = voiced + quiet, one segment/decode start/accepted,
   incomplete short, retire expired. No actual device or original audio.
2. Original Host with trusted synthetic bare wake/idle and existing state
   view, injected fixed source-diagnostic stand-in. Summary reads once
   and excludes extra fields, raw bytes, fictional transcript/key/path/time
   and error text. The established zero slot/wire remains zero; state
   counters match their observations. Missing/malformed counters and
   wrong-source reason enums yield null, while actual zero survives.

The existing seven regression cases retain synthetic Host/owned localhost
TLS constraints. No actual microphone, API, SDK installation, user
profile, native GUI, input or private content. Previous real-user candidate
snapshots 3ffa659/a55c3e8 unchanged; do not automatically retry a real batch.
Rollback removes only this summary projection and its two added tests,
retaining the prior bounded termination diagnostic, original source capture
and grant/transport behavior.
