# R9 ordinary DSH and computer-mode maintenance checkpoint (2026-12-28)

## Verified changes
- Ordinary Stop is treated as task control, not a new conversation. Explicit Continue retains the original accepted official Session. An explicit supplement goes to the same known official Session once the previous turn settles. An uncertain previous outcome is not automatically resent or reconstructed.
- Ordinary voice capture and task lifetime are separate. Timing adjustments allow natural pauses in longer speech while preserving short commands, the original authenticated receipt flow and explicit microphone-off behavior.
- Computer-provider readiness returns a bounded signed status reason for service, route, configured credential and visual capability failures. The existing configured DSH provider is retained. This changes diagnostics, not model selection or control permissions.
- Linux engine initialization now uses an existing private runtime directory for its Unix control pathname, resolving the AF_UNIX path length error for long installation directories. Normal process exit cleans up its own control endpoint. Windows behavior remains unchanged.

## Evidence and limitations
- Ordinary link regression 2/2; mocked keyboard/voice workflow 3/3; Stop/Continue and same-session supplement 3/3; isolated entry tests 7/7. Provider Node 7/7 and fixed readiness states 8/8; earlier cross-language synthetic transport 2/2. Voice timing 8/8 new cases and 49/49 earlier relevant software cases.
- Actual installed Linux brain launched and exited twice with a deliberately long installation path and a short paired runtime directory. The original app's real-machine test subsequently reached the GNOME screen sharing picker; the separate Start Response timeout is tracked independently.
- The public development branch does not yet contain the matching R9 ordinary integration baseline. This records the repair and evidence, not a published executable, a fully synchronized source tree or successful physical desktop control. Original archive and main remain unchanged.

## Source evidence (SHA-256)
- `official_ordinary_link.py`: `1e7a9f66c1ae61a68d778174d7b2f572661c9e18db723e9db91ce487265f043b`
- `ordinary_energy.py`: `2f9fe3977421c5c12c24b14d0711afd773d74132fd3c1d174303deecf9a37d60`
- `continuous.py`: `6f7b45c2a0fefbc2584aa159ebfdaa23fe3cb8619f8760e19d0a46bf7d02a255`
- `official_ordinary_voice.py`: `28ff4a7403f7418c78f2ed037e19fe36177f119192c6af81db02d236ddbcc98d`
- `computer-provider.mjs`: `50d58e34153a8648618ef22e1d44a37a8c635f13252e01508f0300a6824e1781`
- provider regression test: `2414cb03181df2d566c01e277100234824519b9f8c0225c26df6daafcbb02cd1`
- Freefall server startup: `5401170c3cbef04416071326257503abd0dcb2ac06cb143d7de984b02f3641ce`

No real credentials, account data, session contents, screen recordings, audio recordings or user configuration are included.
