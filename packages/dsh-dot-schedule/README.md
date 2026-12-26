# KouWen independent root scheduled execution
This preview reuses official DSH 0.4.0-alpha.2 Schedule and Automation.
An installed dedicated preset is inactive without the exact selected original
RootOwner. It is not another scheduler or workbench. It defaults to reject
after disconnection or process restart; it creates no Model call by itself.

The trusted original ordinary plugin can call
`ctx.get('kouwenDotSchedule')?.connectOwner({root,secret,workspace,ownerCurrent})`
only for its explicit same-pair schedule option. Call the returned `poll()` from
the existing ordinary transport poll, and `close()` on the original cleanup.
This existing poll only establishes the private authenticated owner channel;
the official Schedule runtime alone decides when a task becomes due.

The original Host starts `OfficialScheduleOwnerPort` over its actual
`OfficialOrdinaryLink`, `OfficialScheduleAuthority`, owner and real lock.
An explicit configured capability enables the root model's schedule proposal
only: the trusted Host must display/review the exact date/time, goal, and
authorized execution boundary, then admit the original local task and prepare
its permit. Only a committed permit can be queued through `queue_create`.
A signed official delivery ID and exact history are checked against that
original ledger; even an official turn end is not verified business success.
`queue_stop` first revokes local authority, then attempts the exact future
official CAS pause. A missing or unknown response is never replayed.

This first preview accepts a one-time absolute UTC task on a dedicated
text-only execution scope; ordinary chat/presets and user model/effort settings
are unchanged. Other schedule kinds, real external tool authorization,
cross-restart permission recovery, actual GUI and real provider are not
represented as passed. The dedicated preset contains a deny-by-default guard,
not a custom agent runtime. The original official Automation workbench retains
actual plan/history. No default installation or automatic task creation.

Build a deterministic private local package using `python3 -B pack_local.py
NEW_OUTPUT_DIR`. New Python/Node tests use fictional facts, original SQLite,
and explicit official service shapes; no external model, real account, user
profile or physical device. The actual official schedule service in the current
alpha.2 Desktop, the actual ordinary launcher hookup and user approval still
require independent integration acceptance.
