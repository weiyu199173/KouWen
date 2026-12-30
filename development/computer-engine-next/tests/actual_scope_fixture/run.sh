#!/usr/bin/env bash
# Opt-in, no real desktop or browser profile. Local HTTP only.
set -eu
umask 077
fixture=$(cd -- "$(dirname -- "$0")" && pwd -P)
: "${KOUWEN_OWNER_FIXTURE_BIN:?Set to the exact verified installed native binary}"
: "${KOUWEN_OWNER_FIXTURE_PYTHON:?Set to its installed python with websockets}"
xvfb=${KOUWEN_FIXTURE_XVFB:-/usr/bin/Xvfb}
browser=${KOUWEN_FIXTURE_EDGE:-/usr/bin/microsoft-edge}
[[ -x "$xvfb" && -x "$browser" && -x "$KOUWEN_OWNER_FIXTURE_BIN" && -x "$KOUWEN_OWNER_FIXTURE_PYTHON" ]]
[[ ! -e /tmp/.X11-unix/X154 && ! -e /tmp/.X154-lock ]]
sandbox=$(mktemp -d)
cd "$sandbox";cp "$fixture/probe.py" "$fixture/entry.py" .
mkdir home profile runtime
export XDG_RUNTIME_DIR=$PWD/runtime HOME=$PWD/home XDG_CONFIG_HOME=$PWD/home/config XDG_CACHE_HOME=$PWD/home/cache XDG_DATA_HOME=$PWD/home/data
export NO_AT_BRIDGE=1 KOUWEN_ACTUAL_SCOPE_FIXTURE=isolated
unset AT_SPI_BUS_ADDRESS XAUTHORITY WAYLAND_DISPLAY
"$xvfb" :154 -screen 0 1440x900x24 -nolisten tcp -ac >xvfb.log 2>&1 & XP=$!
cleanup(){ kill "${BP:-999999}" "$XP" 2>/dev/null || true; }
trap cleanup EXIT
export DISPLAY=:154
sleep 1
kill -0 "$XP"
"$browser" --user-data-dir="$PWD/profile" --no-first-run --no-default-browser-check --disable-background-networking --disable-features=DesktopPWAsRunOnOsLogin,WebAppEnableSystemMediaControls --password-store=basic --disable-sync --disable-component-update --disable-gpu --host-resolver-rules='MAP * ~NOTFOUND, EXCLUDE 127.0.0.1' --no-proxy-server about:blank >edge.log 2>&1 & BP=$!
sleep 7
timeout 70s "$KOUWEN_OWNER_FIXTURE_PYTHON" -u probe.py
