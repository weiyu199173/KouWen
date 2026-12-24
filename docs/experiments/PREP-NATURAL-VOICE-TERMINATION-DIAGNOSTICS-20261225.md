# Natural voice: bounded, content-free termination observations

Independent preparation, not a new grant or a completed 2.2/2.3 milestone.
Original real-test commits 3ffa659 and a55c3e8 are not modified. The earlier
accepted-position, old-worker, unknown-Stop and short-bubble fixes remain
separate; the actual earlier sessions cannot be reclassified retrospectively
from aggregate counts. Do not automatically repeat either real batch.

## Basis and narrow scope

Original trusted main inspected at
`6aa8d4ab1fc8fe4c6fa39ae4847bc136c060c56a`; actual code checkout from the
then latest `f4a1ade24553163aa3651011751a59f31f5071df` (only one intervening
PROJECT-STATUS documentation change; affected production blobs exact).
Original Host/SQLite accepts a complete utterance and reserves its exact
NaturalDshAccess position before its private worker claims it. The original
relay counts actual attempts before connection and validations only after
the bounded SSE or Search response passes the original guard. Their
aggregates alone cannot identify the turn that reached each boundary, or
distinguish an unbound acceptance from a bound but never submitted request.

Final exact independent candidate
[28c14cb](https://github.com/weiyu199173/KouWen/tree/28c14cbace076185b268f3ad480bc5db4d7d52ba),
tree `7950771d4a9eea625785188c05b50e823c074907`, corresponding local
`1c132d01a479066eece2c703cbc53db3714c6874`. Only these paths:

| Path | Exact blob |
| --- | --- |
| desktop/assistant/natural_dsh.py | 3b960dcc5852e24fc8eae27ee661e4ca506b16ae |
| desktop/assistant/public_search_wire.py | 5334e06ef170df98113683e72a57780b91f861c4 |
| desktop/host.py | 4de36534229868c452d7be1e879da1e7a778e1da |
| desktop/qa/native_continuous_dsh.py | 7dadf156dda1b3b34b0b7231d138d35b52eff5c7 |
| desktop/assistant/test_natural_termination_diagnostics.py | 3644e6a042bd17806592f6edf6f62de8aca53ed3 |

Host adds an in-memory observation only after the original exact local
delegation commit, before worker-ticket reservation. At most three slots,
in the order of actual local acceptance, whether bound or not. A successful
original binding associates its internal ordinal with the slot. No slot
is a ticket/proof, no control branch depends on it, no slot is accepted from
renderer/SDK/HTTP/model/public context, and no callback or I/O is added under
the capability/relay locks. A normal worker completion, actual cap claim/
admit/retirement, independently revoked authority, and a valid current Host
display or a discarded old result each retain their distinct evidence. The
relay records only per-internal-binding counts at its existing reserve and
validated-reply boundaries, independent of Host terminal status. All
authority, budgets, refusal, timeout, no-retry, same-task/old-ticket/Stop
and physical group-cleanup mechanisms remain unchanged.

## Existing QA exit only

The existing explicitly confirmed `desktop.qa.native_continuous_dsh` QA
exit aggregate now has `host_accepted_turns` in either approved mode and
`termination_diagnostics` (schema 1); no new real entrypoint, selection,
device access, persistence, network, renderer/HTTP route, task bubble,
history, credential storage or diagnostic uploader. The old
`real_model_search_wire` aggregate is identical. The original QA prints
the fixed local exit summary only; it does not enable stdout of the model
or user's voice. No diagnostic field contains raw transcript, goal,
answer, query, URL, path, account identifier, task ID, request ID, token,
key, original exception/error body, metadata, time or personal content.

- `slots` list index + 1 = locally accepted position; `bound_ordinal` is
  the actual internal binding position or null. `worker_claimed` and
  `admitted` are exact pre-existing successful operation boundaries.
  `worker_finished` is the observed cap worker finish, **not** a
  separately proven OS process exit; use existing independent cleanup
  evidence for that. `authority_revoked` is local veto, not a proof of
  server-side cancellation.
- `worker_completion`: `not_observed`, `text`, `search`, `unverified`
  from the original completion/source-citation guard. Accepted text does
  not certify external truth, search conclusion, or physical effect.
- `host_result`: `not_observed`, `accepted`, `failed`, `discarded`.
  Recorded at the original current Host terminal branches; old/closed
  results cannot create an accepted observation. Worker completion is
  explicitly **not** Host acceptance.
- `failure`: `none`, `local_binding_unavailable`, `timeout_observed`,
  `unconfirmed`, or one of `sdk_credentials`, `sdk_quota`,
  `sdk_rate_limited`, `sdk_connection` from the already bounded private
  worker failure category. These are local observations, not an inferred
  cause of a provider's remote outcome. A generic SDK/pipe error (including
  an unobserved timer cause) is still unconfirmed. No exception string
  inspection or storage.
- `wire` null = no relay-entry observation for this slot. Otherwise only
  Messages attempted/validated (0..2), Search attempted/validated (0..1),
  first validated model response branch `not_observed` / `direct` /
  `tool_use`, and actual `final_model_validated`. It may be true even
  when the Host later discards the result; model validation isn't delivery.
  The fixed `failure_stage` is `none`, `request_or_current_rejected`,
  `admission_rejected`, `upstream_unverified`,
  `response_or_current_rejected`, `validated_late_rejected`, or
  `timeout_observed` (typed Python TimeoutError only). A post-failure
  duplicate refusal cannot overwrite the first observed failure stage.
  Invalid token/context without a proven turn is not attributed to
  any slot. Attempt counters may be spent before a connection or request
  write; they do not prove sent bytes, provider receipt, actual billing,
  response availability or why the original user's session did not finish.
- `batch_closed` is the cap's actual closed bit at this snapshot; the
  original context exit follows the summary. Two independently locked
  local snapshots are intentionally not a global transaction; an in-flight
  late operation may not have produced an observation yet. No extra wait,
  request, retry, inference, or forced classification to make it terminal.

## Actual isolated verification

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL \
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
  desktop.assistant.test_natural_termination_diagnostics \
  desktop.assistant.test_natural_host_prebind_gap_independent \
  desktop.assistant.test_natural_relay_binding_gap \
  desktop.qa.test_native_live_multi_root \
  desktop.assistant.test_public_search_wire \
  desktop.voice.test_continuous -q
```

New seven actual software cases: original Host bare wake/idle, held original
worker revision1/2/3 and same QA projection, local-binding unavailable three
accepted failures, independent cap close after worker completion (discarded,
not Host reply), real local private HTTP to owned TLS Search then final and
direct answer, local TLS first Messages/Search with typed synthetic timeout
before the third upstream connection and a rejected duplicate, request
refusal before attempt and malformed/unacceptable response after attempt.
Host cases use temporary fictional SQLite and trusted synthetic source marks,
the original real local relay with an explicit synthetic HTTPS substitute;
no SDK or external socket there. Three wire cases use the original real
private HTTP/owned 127.0.0.1 TLS fixture, temporary OpenSSL certificate; timeout
is explicitly injected by the test, not a claimed real-provider timeout.

The first new-group run was 6/7 (1.610s); actual fixed-enum observation of
typed timeout was replaced by the next explicitly attempted but refused
duplicate. Existing gate already sent no second attempt. Sticky first
failure-stage observation fixes that narrow evidence bug without relaxing
refusal or modifying existing budgets. Final unchanged assertions: seven
new pass, full combined **73 discovered / 71 pass / 2 preexisting
missing-public-ASR-resource skips**, 4.480s, exit 0. No dependency reinstall.
Actual synthetic Host shows three accepted/three bound, one claimed/validated
old result, middle bound never claimed/no wire, current last result accepted,
old results discarded, fourth denied; separate original test accepts three
local revisions with zero bound and no wire (three observed Host failures).
Actual TLS direct and Search completion preserve the original aggregate;
timeout case has M2 attempted/M1 validated, S1/1, two actual localhost
upstream hits, final_model_validated false, sticky timeout, duplicate
rejected with no extra upstream. Serialized QA projection tested not to
include the fictional goal, task ID, key, token or profile path; per-wire
projection likewise excludes query, source URL and goal. There is no
new app-global telemetry or durable diagnostic state.

No real model/Search API, real SDK program, operator microphone, native
GUI, screen, input, user profile, receipt content or credential was accessed
by these tests. This is diagnostic engineering evidence only. Actual
microphone/KWS/ASR/SDK and UI remain distinct acceptance gates; a new
real session still requires explicit current consent. Revert only this
small read-only observation patch if needed; preserve the previously
verified acceptance/relay/Stop and privacy fixes, historical test commits
and original product boundaries.
