# Original Freefall Rust client on Linux

This independent software candidate retains upstream Freefall MIT source at
`a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a`. Apply
`desktop/native/freefall/original-client-actor.patch` after the existing
`full-desktop-drive.patch`, `full-desktop-worker.patch`, and
`full-desktop-restore.patch` in the upstream root. The new binary uses the
original Rust `Client<WsTransport>`, original command parser/planner/queue,
`PortalCapture`, `RemoteInput`, original Held tracking, risk confirmation,
result ACK, and Stop. It does not run the earlier custom DesktopDrive worker
or use a KouWen persistent action/task journal. The older worker remains a
separate binary for rollback.

## Actual build and evidence

In a cloud-only isolated environment, the previously verified official
toolchain (Rust/Cargo 1.98.1), Ubuntu Noble 2.39 sysroot, PipeWire 1.0.5
development dependencies, and all 156 locked Rust crates were recovered.
No fresh dependencies, actual display, physical input or provider were used.
Under the prepared environment, from the upstream `clients` directory:

```sh
cargo test --offline --locked --release --target x86_64-unknown-linux-gnu \
  -p freefall-client-core --test session_fake
cargo build --offline --locked --release --target x86_64-unknown-linux-gnu \
  -p freefall-linux --features pipewire --bin kouwen-freefall-original-client
```

38/38 core session tests passed (including a new original Client hook test);
final build succeeded. A final startup-label-only change in the platform glue was
rebuilt successfully in 37.89 seconds (unchanged core source). Patch application
check passed. Actual Linux ELF:
3,199,536 bytes, SHA256
`b8465e1609d73ad04db3ec1b2ac517a6d6b46fc9dd81b4afeeac9c060457d61e`,
GLIBC maximum 2.39, dynamic dependencies libpipewire-0.3.so.0, libgcc_s.so.1,
libc.so.6. An actual process invoked with `--stdio` was given only
`{"kind":"close"}` before opening: ready_for_open then closed with opened=false
and all input/stream/Portal cleanup facts true. No OS permission was requested.

## Thin private application entry

Only the owning application provides inherited stdin/stdout, its real OS app
identity, actual original loopback Hub credentials, and current local UI.
There is no public command service. `open` starts the actual OS Portal; an
optional trusted app-specific remember_dir enables the existing upstream
restore path. Only then does `connect` open the original WebSocket session.
It requires the exact provider/decider/STT reported by the original Session.
The original Hub emits initial Listening immediately after session.created;
the client processes that label before `connected` and before new user text,
so it cannot masquerade as the new task's terminal label.
`connected` carries actual session, provider, decider, stt, displays and
source_serial. No network model is contacted by the software evidence above.

`text` contains literal text and spoken/partial booleans. Actual original
`input.text.append` carries spoken; partial/final correction remains an
original owning Hub / SessionBrain responsibility, not an extra task queue.
Original confirm requests and the Linux app-open backend callback are routed to
the owning app with exact request IDs; confirmations do not become a global
approval and launch submission is not evidence of the final visible result.
Original events (task/label/say/ink/error) are presentation facts. A task event
alone is not an input-release fact; `settled` follows actual original release
with the session and input_known flag. `stop_task` performs original
cancellation/release without revoking a valid Portal. `disconnect` is accepted
only after actual original idle and known release and retains that Portal for an
explicit next connection. `close` retires physical permission and reports real
cleanup. Unknown physical input is not converted to a false negative ACK or
automatically repeated.

## Limits

Real GNOME/Wayland grant/restore, visible capture/readback, provider, native
pointer/keyboard, and app presentation need joint on-device acceptance.
Upstream Linux's executable is a placeholder and its app-open/AX/drawing
backend is incomplete. The original protocol is preserved; app-open uses a
real registered application backend supplied by the owner, drawing requires an
actual independent Linux presentation bridge. Original streamed say events are
forwarded when present; this client does not yet advertise say.stream, so full
say is available but say.partial is not promised. Do not advertise unsupported
features or claim 38 software tests prove actual hardware. Other platforms are
not altered. This candidate is not an installation, a release, or a merge to
main.
