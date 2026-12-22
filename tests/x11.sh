#!/bin/sh
# Run only on a disposable X11 test display, e.g. xvfb-run -a tests/x11.sh.
set -eu
cd "$(dirname "$0")/.."
work=$(mktemp -d)
export AURALIS_HOME="$work/data" XDG_RUNTIME_DIR="$work" QT_QPA_PLATFORM=xcb XDG_SESSION_TYPE=x11
unset WAYLAND_DISPLAY AURALIS_TEST_SCREEN
cleanup() {
  ./auralis quit >/dev/null 2>&1 || true
  wait "$daemon" || true
  rm -rf "$work"
}
./auralis daemon >"$work/log" 2>&1 &
daemon=$!
trap cleanup EXIT
uid=$(./auralis import examples/2)
./auralis apply "$uid"
sleep 3
./auralis status | /usr/bin/python3 -c 'import json,sys; j=json.load(sys.stdin)["jobs"]; assert j and all(i["pid"] and not i["error"] for i in j.values()),j'
wid=$(xwininfo -root -tree | awk '/Auralis .*Umlaufbahn/ {print $1;exit}')
test -n "$wid"
xprop -id "$wid" _NET_WM_WINDOW_TYPE | grep _NET_WM_WINDOW_TYPE_DESKTOP
./auralis pause
./auralis stop
