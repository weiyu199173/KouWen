# Natural voice: preserve accepted local turns before worker binding

Engineering preparation only; independent branch. No actual microphone, screen,
files, input, provider API, user profile, real key or actual DSH SDK process
was opened by these tests. The existing Host/SQLite/continuous-source contracts
and the real local access/relay were used with fictional source marks, a
substituted private worker exchange and a synthetic HTTPS transport. Socket
creation is explicitly denied by the new fixture. This is not an OS sandbox
claim or acceptance of the full voice/visual/operation flow.

## Distinct defects and provenance

- The earlier cap-to-relay binding-position gap was repaired separately and
  integrated at `bfb3af3319dd075a3a104cb42d4166a52052dd88`.
  [Independent relay-gap evidence](PREP-3FFA-NATURAL-DSH-RELAY-GAP-INDEPENDENT-20261225.md).
- New Host-to-cap gap: from the real original Host, hold revision 2's
  private worker before Gateway binding, after the Host already accepted its
  full revision. Then accept revision 3. The old source actually accepted
  three revisions but cap bound only one, last current Host failed, 1 synthetic
  Messages attempt/validation; fourth refused. Old reproduction frozen
  [c96d9d9](https://github.com/weiyu199173/KouWen/tree/c96d9d9715621d08c6fcf603495655234a9d21cb)
  on the then current main code. This is distinct from a session in which
  all three bindings were already observed; it establishes a software
  defect, not the unique cause of an actual user's incomplete exchange.
- First fixed source
  [3ac5cb2](https://github.com/weiyu199173/KouWen/tree/3ac5cb247f7c64c1e85d79367c5afd147a005d08),
  tree `30099a3aa67c01f7f4a7e8bd1077e157240201dd`, local equivalent
  c090cd7219a0a99ff0dd8f2a2450b9539c619fd7. Reservation now happens at the
  accepted local Host commit, under the exact immutable task/profile/revision/
  request owner. Worker must claim the original opaque ticket once, in its own
  thread, before local launch/admission; no SDK or wire at reservation.
  Current source veto, independent revoke, and closed capability refuse
  worker/relay and late publication, preserving a consumed position. A
  failed reservation cannot fall back into a legacy worker bind; it records
  a current uncompleted result instead. Tests require same-root final revision 3
  and no fourth task/wire, both original single-root and explicitly selected
  multi-root modes. 3 complete accepted turns, total 6 Messages and 3 optional
  Search / per turn 2 and 1 are unchanged; a reservation is not a transport
  call or charge. Cap callbacks do not wait for outside I/O under a Host lock.

## Stop review found two more real software defects

Independent reviewer A reproduced at immutable c090/3ac5: one known Stop
case passed, two unknown-Stop cases failed. Single-root source incorrectly
kept listening, and a following trusted synthetic wake/full sentence reached
same-root rev2, one synthetic Messages validation and a Host reply. Explicit
multi-root source withdrew, but its worker finally path repeated shared
Stop: two revoke calls and the unknown result became done. The original
unknown result must not be overwritten by teardown. See
[independent old-red and final tests](https://github.com/weiyu199173/KouWen/blob/87c1b0490cfebb7dca1ec6f1b4c3cedf44846187/docs/experiments/PREP-NATURAL-UNKNOWN-STOP-INDEPENDENT-20261225.md)
(the frozen independent fixtures are f17ec20 and 8b97ec90).

With only the source-side correction and the old Host still present, B
then actually reproduced the further whole-Host teardown edge: both single
and multi cases called shared revoke a second time when begin_shutdown ran
(0/2, .086s). This was not a device test.

Final narrow correction
[8a84e4e](https://github.com/weiyu199173/KouWen/tree/8a84e4e81929babf4e7ffb3a472ab5e26ecd81b2),
tree `2958a4b90111bbaf32cabd45781493e0744e77ac` (locally committed
e04f4d056a5792c18b418ce27b5a55652abd0a2d): for all natural speech modes,
unknown shared Stop immediately vetoes the exact capability, retires the
source and relinquishes its execution ownership while retaining the Host
unknown/error task. Its original run-finally does not retry. Exact natural
unknown task marker prevents whole Host shutdown and old scope retirement from
implicitly repeating shared revoke; local groups and source still retire.
A later genuinely separate exact explicit Stop may use the existing shared
route to check again. Known task Stop keeps the original source in standby;
known active-task shutdown still attempts the ordinary single Stop.
Independent neighboring tasks and ordinary paths are not given natural
authority. No new remote call or action permission.

Production blobs: continuous_voice.py
`963612b88d641059a8d35498f5cd0032e86fb145`, natural_dsh.py
`c30758ad108d3e7f4714e3e3a26d1fc9b10e1855`, host.py
`0fee8e197376458b9c0e4df8adbd6bd9d3e76372`;
DshGateway unchanged since the prebind commit
`cec28bb42082875324a28f18deec003b239e432e`.
New test blob `911ae2f4f1dc8a52fab7c3e70c6d9a7bd26bba70`.

## Actual verification

Use an independent temporary Linux checkout, without display variables or
real assets/credentials. Exact final source:

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL \
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
  desktop.assistant.test_natural_host_prebind_gap_independent \
  desktop.assistant.test_natural_relay_binding_gap \
  desktop.qa.test_native_live_multi_root \
  desktop.assistant.test_public_search_wire \
  desktop.voice.test_continuous -q
```

- Prebind/independent-close first candidate: 61 discovered, 59 passed,
  2 preexisting absent-public-ASR-resource skips (2.974s). Three earlier
  independent relay-gap scripts also returned 0. An initially older
  assertion expected an accepted stopped task to have no binding; corrected
  to count the already accepted complete local turn (not a wire attempt,
  still zero Messages/Search). No extra turn admitted by that correction.
- Final 8a84e4 exact source: 66 discovered, 64 passed, 2 same resource
  skips (3.056s). Five additions cover known Stop standby, both unknown
  source paths, both whole Host shutdown paths. Exact synthetic aggregate
  current last reply with cap bound3, M2 attempted/validated2, Search0;
  held middle revision/old result rejected, fourth unchanged, actual network0.
  Unknown paths maintain first shared call, error and source release, M/S0;
  separate explicit exact user Stop may then recheck.
- Independently A used immutable e04f4d archive (same public 8a84e4
  tree): 9/9, including its original three cases 1.094s, actual hosted
  shutdown and normal active exit 2/2 .056s, four further exact gap/Stop
  checks .475s. See the linked independent record for exact red/green
  outcomes. Its earlier moving-worktree run is not the final evidence.
- Other old feedback suite was attempted, not passed: the candidate and
  exact old bfb3af3 both had 15 failures and 2 errors. It predates these
  changes; its fixture creates a limited copied agent/entrypoint package
  and no usable calls log appeared. No locked SDK was reinstalled or old
  assertions weakened to mask it. Not proof that those old tests are
  harmless; isolate and address separately.

## Independent title-only follow-up

[2284ce2](https://github.com/weiyu199173/KouWen/tree/2284ce25a1378eb3c57e578dedfa7fa762426064),
tree `f368e7e9b1c87e2b06967304e4233d07bebf0e74`, child of 8a84e4.
Only natural_dsh.py local_task_label and a separate
test_natural_task_label_privacy.py. It checks the full original string
before taking 20 characters, refusing obvious local paths, URI schemes,
endpoint labels, sensitive document/account markers and Unicode controls.
This is a deliberately conservative display filter, **not** a complete
private-data detector. Normal public Chinese wording and truncation retain
their prior behavior; the original complete goal and tool-only query
admission are untouched. Test cases explicitly assert the complete goal
shape remains accepted. Old source four tests, 28 failing subcases;
new source same four pass (.006s) plus prebind/Stop Host tests 12/12
(.630s). Production blob `b3988fc39449be0d374e36dbdc9bca985409e87e`,
test blob `aad5b4179820055184a659aab9e0647491198f79`.
Renderer integration/review is independent and not certified by these Python
tests.

## Limits and recovery

No true provider session, live ASR/KWS, real SDK process, native physical GUI
or input was tested in these new fixtures. No inference of a remote charge
or whether an attempted external call took effect. Unknown transport and
shared task effects cannot be automatically retried. Content-free final
diagnostics remain separate from this correction: distinguish accepted
local position, worker claim, relay entry, Messages/Search attempts versus
validation, cancelled/current and Host final receipt or unknown, without
capturing user speech, full prompt, response, key, private paths or tool
query. Never treat aggregate counts as an individual attempt's outcome.

The prior actual-user test candidate `3ffa6594834a3d03839eb7a76a20faacca7cafad`
is unchanged. No new live test is authorized by this code. Preserve old
source and evidence; if reverting, remove these narrow commits in reverse
order on a review branch, never reintroduce the old root/worker gaps or
unknown replay as a production fallback. Root controls integration and any
subsequent actually authorized test.
