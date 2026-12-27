# Native original-client pre-open release witness

Independent correction after original Freefall a85 and the five previous
native patches (drive, worker, restore, original-client, exact Closed).
No product task, memory, authority, extra confirmation, or retry policy
changes. Only `clients/linux/src/portal_dbus.rs` and
`clients/linux/src/kouwen_original_client.rs` are changed by the sixth
patch.

## Observed source defect and correction

The previous `start_once` called the exact session's native Close after a
failed SelectDevices/SelectSources/Start. It kept positive Close only in
the existing stale-restore retry gate, discarded it on the error return,
and the original actor hardcoded `portal_closed:false` for any error
before opening. The previous Closed listener was installed after successful
Start, so could not observe the same actual session ending during the
picker.

The correction carries a typed pre-open failure with a positive closure
fact. A listener after exact successful CreateSession and before the
picker observes only the authenticated same unique sender/session
path/interface/Closed message. The witness is per physical attempt,
never inherited from an earlier attempt. This listener does not authorize
input, widen the original retry gate, or initiate another share.
Successful original Close acknowledgement and exact Closed are the
only positive facts. Unknown CreateSession, EOF, unrelated message,
unconfirmed Close, or no session handle remain unknown. The earlier
original Connection failure path that made no session call remains
unchanged. Original current-owner and safe stale-token retry conditions
remain unchanged. The same witness carries into successful PortalSession
lifecycle; a session already closed before the later watcher is not usable.

When the original actor fails to open, it emits a separate fixed
`{"kind":"open_failed","reason": ...}` event followed by the **unchanged**
five-key original `closed` terminal (kind/opened/input_known/stream_joined/
portal_closed). Reasons are fixed data-free categories such as picker_cancelled,
picker_stopped, picker_timeout, portal_request_timeout, desktop_grant_incomplete,
source_unconfirmed, portal_disconnected, portal_open_unconfirmed,
portal_connect_failed, portal_watch_failed, portal_owner_retired,
pipewire_unavailable, pipewire_start_failed, permission_withdrawn.
No task text, IDs, screen data or arbitrary error strings are exported.
The genuine 60s picker and 120s non-picker waiting paths are distinguished
without enabling stale-token retry after either timeout.

No RemoteInput or local PipeWire worker is built before a failed
Start path; input_known=true and stream_joined=true reflect those actual
facts, and portal_closed still must be independently true to retire the
physical marker. Later stream or input cleanup keeps original separate
requirements. The old pre-open unknown marker cannot be retroactively
erased using a new code version.

## Software evidence

Recovered the exact already verified private official compiler cache,
SHA256 f362e5b677430d373dc1b62b6cbfe44ab213467e88ce51ac0bf93975687a2026.
Actual original a85 source archive with original Cargo.lock
a631ee53c23e887882c9739359e6c2b0f86cb98e, verified five prior patch hashes.
Sixth patch Git blob be90db68ff1441f4373d3812bb1aa4779db43205, 13,778 bytes,
actual apply check.

Official Rust/Cargo 1.98.1 and Ubuntu Noble target glibc 2.39, original
locked graph offline; from upstream clients:

```sh
cargo test --offline --locked --release --target x86_64-unknown-linux-gnu \
 -p freefall-linux --features pipewire --lib portal_dbus::tests
cargo build --offline --locked --release --target x86_64-unknown-linux-gnu \
 -p freefall-linux --features pipewire --bin kouwen-freefall-original-client
```

4/4 actual native module tests passed, including positive pre-open Close,
unconfirmed create/EOF negative, actual Zbus same-peer/session message
validation and original stream serial tests. Final Release build 36.62s.
ELF SHA256 51fff0fd51d35602522769f7c98d925d26a98639b7053747e7612c7606daffc6,
3,210,672 bytes, maximum GLIBC_2.39. Actual process close-before-open
retained original ready/closed shape and all actual no-open cleanup facts.
No Portal/session, screen, input or model opened in the cloud. Real
compositor cancellation/timeout and physical release still need user's
authorized machine validation; prior real failure cause is not asserted.
