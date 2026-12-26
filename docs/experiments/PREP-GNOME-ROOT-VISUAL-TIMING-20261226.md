# Actual ordinary root visual timing regression

Parent `efd9d933902f09fd71d2278a6dd1735bea75999a`, tree
`cb49daaa19e9da120b05dd89820b73ad873128d7`. Original local laptop
software-only suite reported 63/64, then isolated root visual reruns twice
failed: one stopped stale before any motion (original receipt not_sent, first
owned TLS model response), one had real software motion/button receipts and
independent new-frame observation but withheld the second model request.
No physical input, screen or external API participated in these runs.

Cloud readback of 19 relevant original Host/control/visual paths matches
the parent exact blobs. An isolated test-only instrumented run of the
original dynamic root fixture made 795 calls to the same plain
`delegation.current` for two images and one click (count can vary under
scheduling). Adding 1.5ms synthetic scheduling cost before each such call
reproduced the observed early waiting_model failure: one original
`_FrameSendCheck.ask` took 49.6ms, and the owned TLS connection closed
without posting. This is a timing-pressure reproduction, not a claim every
real failed run crossed the identical individual deadline.

The new `root_visual` local consent witness uses the actual outer Stop and
capability-close events, rather than calling the same Stop/SQLite witness
again as an alleged independent permission. Before initial attachment
`gnome_live` still checks the actual exact original delegation. Only
after its same run/serial is attached, original `run_linked` Stop.revoked
already checks actual linked running/nonce/revision/veto/owner and
`delegation.current_in`; do not issue another plain current query in
every native surface/point sample. Final root liveness, owner challenge,
20ms/50ms/200ms boundaries, frame freshness and exact checked input
dispatch remain unchanged. No retry on unknown/stale or extra action.
In the same synthetic 1.5ms control the new fixture passed; 3ms also passed.
The exact-task read count dropped to 139 in both instrumented trials,
while 15 original owner challenges and two actual frame handshakes still
ran. This is software performance evidence, not a real GNOME/CPU
benchmark or a true model/service test.

The existing actual root capability test additionally bounds duplicate
plain owner rereads (without timing assumptions). The fictional Window
owner avoids an accidental collision with the actual test process PID
in a small cloud namespace; production self-exclusion remains exact.
No launcher, UI, credential, API, helper, original Task authority,
Schedule, or unrelated source changes.

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS \
 /usr/bin/python3 -B -m unittest -q desktop.dsh_visual.test_gnome_live
```

Actual live GNOME selected-window operation and the original laptop
full software run still require the parent-led joint verification.
