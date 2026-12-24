# Independent integration check: natural batch meter and local-source exit summary

Exact frozen combination [7826184](https://github.com/weiyu199173/KouWen/tree/7826184cc1152005830c9233c237555e110a428b),
tree `e1bfa6ef47bc007166ec8fd1925db13cde90c4ad`. Read and tested in a clean
independent detached temporary cloud worktree; no dependency installation
or user checkout. Python 3.12.16, Node 24.24.0. This is the actual combined
tree, not the sum of component claims. Existing independent records
[budget detail](PREP-REBASED-CURRENT-NATURAL-DSH-BUDGET-DETAIL-20261225.md),
[termination diagnostics](PREP-NATURAL-VOICE-TERMINATION-DIAGNOSTICS-20261225.md)
and [QA source summary](PREP-NATURAL-VOICE-LOCAL-SOURCE-SUMMARY-20261225.md)
are preserved.

Combined overlapping blobs verified in the tested tree:
- natural_dsh.py `fdea8aa402b816c644684e1704a6a8db38fb8a03`
- public_search_wire.py `c2f187d0c21f368cc98f09e0dc02d897b7ddde5e`
- host.py `01b8c33967962e747192e61c38ce9263f2d35adc`
- native_continuous_dsh.py `dd97485e38e7e9d94f15a3019fdc0fe94e10bc99`
- test_natural_termination_diagnostics.py `b2613bea26a93c3f064a6e402b4390e5e213476b`

Actual commands from the individual combined checkout:

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL \
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -q \
  desktop.qa.test_native_budget_detail desktop.qa.test_native_live_multi_root \
  desktop.assistant.test_public_search_wire desktop.assistant.test_natural_relay_binding_gap \
  desktop.assistant.test_natural_host_prebind_gap_independent \
  desktop.assistant.test_natural_unknown_stop_independent \
  desktop.assistant.test_natural_unknown_stop_exit_independent \
  desktop.assistant.test_natural_termination_diagnostics

node --test desktop/pet/tests/test_pet_split.cjs \
  desktop/pet/tests/test_task_briefing.cjs \
  desktop/pet/tests/test_observed_history_page_independent.cjs \
  desktop/pet/tests/test_native_voice_team_history_briefs_independent.cjs \
  desktop/pet/tests/scope_request_source_contradictions.test.cjs
```

**Python 69/69, zero skips, 7.714s, exit 0** (A's combined 67 with its
overlapping seven diagnostic tests replaced by the same group now containing
nine; includes the five budget tests). **Node 91/91, zero failures, skips
or cancellations, 4691.620ms, exit 0**. Clean exact working tree afterward.
Original unknown Stop aggregate still confirmed: single source no longer
listening, same root rev1 retained, accepted1/bound1/M0, no late reply;
multi first shared acknowledgement false, exactly one revoke, phase error,
task retained, accepted1/bound1/wire0; known single Stop bound1/wire0.

Static review and combined cases keep the original current-only budget
visibility separated from the retrospective local QA exit observation:
- Original active, matching Host task/revision/text turn and listening
  source qualify only the read-only, batch-wide bounded instrument.
  Unknown closed/revoked/unbound/old scope => no instrument, not false zero.
  A positively reserved current pre-worker turn can have known zero
  transport attempts. Actual fixture/real *configuration* labels stay
  separate; no fixture call claims actual service.
- Attempt/validated counters from original relay are cumulative within
  one capped batch rather than per-task cost, with no new permission,
  external operation or request. Closed/changed owner and stale receipt
  do not inherit the meter; terminal and historical task UI remain
  separate. Attempt is not proof of transmission, actual usage, cost,
  provider receipt or factual answer.
- QA summary only adds the content-free accepted-slot observation and
  already-maintained source counts/allowlisted reasons. The nine tests
  include actual scripted source and qualified synthetic Host, missing
  values as null instead of invented zero, no raw speech/PCM/text,
  IDs/query/URLs/Key/path/error/time, actual localhost TLS first search +
  final or rejected timeout/no retry, old result discarded and current
  accepted. Original fixed 3-bubble/X/list/history/proposal rules pass
  the original simulated DOM scripts; no new UI command.

No real SDK run or installation, provider API, microphone, GUI, screen,
keyboard/mouse, user profile, raw personal content or billing examined.
The original source's device and model evidence, real interactive
acceptance, full flagship release requirements, and historical real-batch
results remain separate and unchanged. No main/ref change by this
independent verification; root controls integration.
