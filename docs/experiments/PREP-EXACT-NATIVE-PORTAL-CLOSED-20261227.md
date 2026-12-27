# Exact native Portal Closed witness

This independent correction is layered after the four existing a85 native
patches (drive, worker, restore, original client actor) at the frozen original
Rust Client source. It changes only `clients/linux/src/portal_dbus.rs`.

The earlier watcher discarded the difference between its exact native
`Closed` signal and the end of the D-Bus signal iterator. Both must immediately
retire the permission. But following the genuine Closed, another Session.Close
can fail because the object no longer exists. That earlier authenticated
Closed is already positive evidence of that exact session's termination,
whereas EOF, a missing object alone, an unrelated signal, or a changed owner
is not.

The patch records a per-session flag only on an actual Zbus Signal with the
same unique original portal sender, session object path, Session interface and
Closed member. The watcher publishes that fact before the original stop.
The current owner gate retires that session and no longer sends Close when it
already knows the real Closed. The existing Close RPC success remains a
positive result; an RPC error can become known only with that independent
actual Closed witness. The existing restore error/withdrawal cleanup remains.
The actor's real input_known and stream_joined requirements remain distinct,
unchanged and necessary; this patch does not authorize any action, change the
original command loop, or repair an old unknown marker without old evidence.

## Actual software/build evidence

- The previously verified private compiler cache was recovered byte-for-byte
  (SHA256 f362e5b677430d373dc1b62b6cbfe44ab213467e88ce51ac0bf93975687a2026).
  Four starting patch Git blobs exactly matched: drive 0de43289ef3d546777ba5c08266c2284e83c9ccf,
  worker bc506f9aca1e409af658789028322d6f72db0937, restore 19c3d653b65dacfd58e728089e09d99a42472c24,
  original Client 16edb72d528251576898be6b044d5c7e7fa8d549.
- New fifth patch `original-client-closed-witness.patch` Git blob
  f552c376f02d511c9505e692e5d8b919e6faca0f, 6,345 bytes, actual apply check
  and remote readback equality.
- Isolated official Rust/Cargo 1.98.1 with Ubuntu Noble 2.39 target sysroot
  and existing locked graph. From upstream `clients`:
```sh
cargo test --offline --locked --release --target x86_64-unknown-linux-gnu \
 -p freefall-linux --features pipewire --lib \
 portal_dbus::tests::exact_closed_proves_only_its_original_session_not_eof_or_unrelated_signal
cargo build --offline --locked --release --target x86_64-unknown-linux-gnu \
 -p freefall-linux --features pipewire --bin kouwen-freefall-original-client
```
  1/1 actual targeted Rust unit test passed using real Zbus message headers;
  wrong sender/path/interface/member and EOF not positive. Actual final build
  36.34 seconds.
- Final ELF SHA256 ea8439fa36144c44ec3cca5b28f763b96ef5931c7829d3c179e50612cea89631
  (3,201,584 bytes; max GLIBC_2.39; libpipewire-0.3, libgcc_s, libc). The actual
  process given only `{"kind":"close"}` before open printed ready and closed
  with all cleanup facts true, and exited zero. No live Portal or input was
  opened, no model called, no deployment.

The actual previous user failure may have included other causes. This
source-level ambiguity and its software correction do not prove which event
the previous desktop emitted, or that an existing unknown marker is now safe
to erase. Real compositor/device testing remains necessary.
