# Native Freefall remembered desktop grant (independent Linux candidate)

- Base: existing Freefall upstream a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a,
  with the reviewed exact source/frame proof patches. Apply
  `desktop/native/freefall/full-desktop-restore.patch` **after** those two
  patches. The original MIT restore store, token rotation, options and retry
  rule remain unmodified.
- XDG Desktop Portal 1.18.4 supports RemoteDesktop v2 persistence; it binds
  durable tokens to actual application identity (official `remote-desktop.c`
  8a33a81470c24a64ba17678db6a5453b8ca5e914,
  `restore-token.c` cbe26c8de2618a3a421a4df620d6a9bdd819715e,
  and `xdp-utils.c` eb59444a4f68d3abe711af23096737fae34687c3).
  Host Registry is not available on that old version; app ID derives from the
  actual systemd user app unit. New portal Registry is used only for this
  genuine app ID. Do not register another application or inherit its token.
- Installation integration (not installed here): a real user-owned desktop
  entry `io.github.weiyu199173.KouWen.desktop` with Name=叩问,
  Type=Application and Exec pointing to the **actual approved KouWen launcher**
  (no secret, no other application's identity) under the normal applications
  directory. Launch it normally from the GNOME app menu. Only the actual
  worker systemd unit and own corresponding cgroup, together with the real
  installed entry, qualify. A normal shell, another app or unknown identity
  uses the existing nonpersistent OS consent flow. No user cgroup is manually
  created, reassigned or renamed by this code. Actual GNOME scope/registration
  and Portal restoration/indicator remain device acceptance work.

## Existing private carrier

- Existing protocol 2 `open{id}` remains unchanged. Trusted caller may send
  `open{id,remember_dir}` for an exact existing app-private profile directory;
  response adds only fixed status `remembered`, `remembered_token_sent`
  (a sent token does not prove the system skipped the picker),
  `not_remembered`, `unavailable`, or `disabled`.
- `PortalRestoreProfile` scopes original Store to actual Assistant path and
  file incarnation, directory ownership/mode/inode. Python never reads token
  contents. No screen/audio, keys, remote credentials or images are saved.
- Only explicit trusted startup selection
  `present_original_freefall_desktop(..., remember_desktop=True)` supplies a
  restore profile; actual root/OS permission and all prior native safety and
  unknown-effect boundaries still apply. Normal worker/task retirement does
  not clear a current token. Explicit user's **close desktop permission**
  handler calls `visual.revoke_desktop_permission()`; ordinary task Stop
  and normal process close must not invoke that separate revocation hook.
  User revoke retires the store and current native worker; close re-cleans
  after a racing Start. An unexpected native Closed/disconnect or an unknown
  native release drops the local token. Uprooting or replacing the profile
  directory cannot delete a different profile's token.
- Unchanged original restore rule retries a rejected saved choice at most
  once; the explicit bridge additionally requires prior known Session.Close
  and current owner/no Stop. Cancel/expiry/unknown prior session never prompts
  again in that workflow. Only the OS may grant/restore true sharing.
- Software-only: actual locked original Cargo restore tests plus app identity
  and private-store/rotation/link tests; original Rust worker parse tests;
  actual Assistant+inherited pipe fictional peer tests
  `desktop.dsh_visual.test_portal_restore_profile` (2/2).
  No native Open, desktop capture, input, user profile or real API occurred.
