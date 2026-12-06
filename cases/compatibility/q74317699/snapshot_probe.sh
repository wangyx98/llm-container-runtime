#!/bin/bash
# Read-only probe for q74317699, run by make_snapshots.py AFTER setup.sh + precondition.sh
# and BEFORE any model solution. Prints facts about the machine's current runtime state.
# It must not change anything and must not echo what oracle.sh checks for or hint at the fix.
# (no `set -e`: a failing command is part of the snapshot, not a reason to stop)

CONTAINER="bench74317699"
BUNDLE_DIR="/tmp/bench74317699/bundle"

show() {                       # print the command, then its (merged) output
    echo "\$ $*"
    "$@" 2>&1
    echo
}

echo "## runc state (read with sudo)"
show sudo -n runc list
show sudo -n runc state "$CONTAINER"
show sudo -n ls -la /run/runc

echo "## OCI bundle on disk"
show ls -la "$BUNDLE_DIR"
echo "\$ (summary of $BUNDLE_DIR/config.json)"
python3 - "$BUNDLE_DIR/config.json" <<'PY' 2>&1
import json, sys
cfg = json.load(open(sys.argv[1]))
print("process.args    :", cfg["process"]["args"])
print("process.terminal:", cfg["process"].get("terminal"))
print("root.path       :", cfg["root"]["path"])
print("root.readonly   :", cfg["root"].get("readonly"))
PY
