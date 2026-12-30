#!/usr/bin/env bash
# Only generated GTK fixtures on a new display and a private AT-SPI bus.
# Argument is the prepare_owner_stage output directory.
set -euo pipefail
test ! -e /tmp/.X184-lock && test ! -e /tmp/.X11-unix/X184 || {
    echo 'Display :184 already in use. Refusing to connect.' >&2
    exit 1
}
export KW_FIXTURE="$(cd "$(dirname "$0")" && pwd)/isolated_gtk.py"
cd "$1/upstream/freefall/clients"
cargo test --locked -p freefall-linux --lib --no-run
export KOUWEN_ANNOTATION_ISOLATED_XVFB=yes KOUWEN_CORE_METRICS=1
unset WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS AT_SPI_BUS_ADDRESS
export GDK_BACKEND=x11
xvfb-run -n 184 -s "-screen 0 1440x900x24 -nolisten tcp" dbus-run-session -- bash -se <<'INNER'
set -euo pipefail
cargo test --locked -p freefall-linux --lib isolated_xvfb -- --ignored --test-threads=1 --nocapture
scratch=$(mktemp -d)
pids=()
finish() {
    for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
    rm -f "$scratch"/{entry,editor,target}
    rmdir "$scratch"
}
trap finish EXIT
for role in entry editor target; do
    /usr/bin/python3 -B "$KW_FIXTURE" "--$role" > "$scratch/$role" &
    pids+=("$!")
    for i in {1..100}; do
        grep -q '^ready$' "$scratch/$role" && break
        sleep .05
    done
    grep -q '^ready$' "$scratch/$role"
done
cargo test --locked -p freefall-linux --lib isolated_input -- --ignored --test-threads=1 --nocapture
grep -Fx 'fixture matched True' "$scratch/entry"
grep -Fx 'newline matched True' "$scratch/editor"
grep -Fx 'target within two pixels True' "$scratch/target"
INNER
