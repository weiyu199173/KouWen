# Voice configuration is not a conversation or operation result

This narrow fix was reproduced on main `5098c1dcd797168ecbe4d27cdfd3586b2a1062a6`. With no passive microphone configured, the visible button offered to enable voice and sent the old `voice` command. Inspecting configuration after a successful local text reply replaced its bubble with a turn error. The same request demoted an independently verified task receipt, and the legacy route could revoke a separate draft-dictation fixture merely to check availability.

A known unavailable passive microphone now shows a local, input-only explanation in the existing microphone status region. It sends no command and does not write the task notice. The exact legacy configuration check is read-only and cannot enable a configured microphone or revoke a dictation session. Capture consent, device-release reporting, draft submission, and task Stop remain separate. The local capability help explicitly says replies and receipts are text; this is **not** playback, a speaker receipt, or a TTS implementation.

## Reproduce

From an isolated checkout with Python 3 and Node already available:

```sh
python3 -B -m unittest desktop.test_host desktop.test_latest_result_unknown
node --test desktop/pet/tests/test_voice_unavailable.cjs
```

The Node test loads the actual HTML IDs and stock pet/bridge JavaScript into a small test DOM, and routes only to the genuine Host and HTTP Handler on a new loopback port. The local model returns inert fictional text, and the editor adapter is never used: after pressing the independent Stop, the pending task is classified `not-started`, not as output stopped or an operation undone. Against the original product files it observes `phase=error`, `replySource=null`, no bubble, and an extra `voice` POST. The patched product retains `done/local_chat`, the bubble, and a closed microphone, with no such POST. The tests do not exercise a real window, browser, mic, readback device, or speaker.
