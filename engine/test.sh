#!/usr/bin/env bash
# Runs every test of the engine: bash engine/test.sh
# Independent parts run side by side, with at most 4 threads. Everything it writes goes to a temporary
# folder, which is kept only if something fails. BLENDER can point to another Blender 5.2.2.
set -u
source "$(dirname "${BASH_SOURCE[0]}")/../tools/win-env.sh"
cd engine
export SOURCE_DATE_EPOCH=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
BLENDER="${BLENDER:-D:/GameDevTools/blender.exe}"
OUT="$(cygpath -m "$(mktemp -d)")"
export TMP="$OUT" TEMP="$OUT"
started=$SECONDS
names=() pids=()

part() { # name, command...
    local name="$1"; shift
    ( t=$SECONDS; "$@" >"$OUT/$name.log" 2>&1; code=$?; echo "$((SECONDS - t))" >"$OUT/$name.time"; exit $code ) &
    names+=("$name") pids+=($!)
}
finish() { # waits for the parts started since the last call
    local ok=0 i
    for i in "${!pids[@]}"; do
        if wait "${pids[$i]}"; then
            echo "PASS ${names[$i]} ($(cat "$OUT/${names[$i]}.time") s)"
            grep -aE '^(pass|test [45]:|ok listed)' "$OUT/${names[$i]}.log" | sed 's/^/     /'
        else
            ok=1; echo "FAIL ${names[$i]}"; tail -n 60 "$OUT/${names[$i]}.log" | sed 's/^/     /'
        fi
    done
    names=() pids=()
    return $ok
}

failed=0
BLOOD_JOBS=4 BLOOD_THREADS=4 part build bash -c 'blood check --all-errors && blood build bb.main -o "$0/bloody.exe"' "$OUT"
if finish; then
    BLOOD_JOBS=2 BLOOD_THREADS=2 part blood blood test --show-output
    part mcp python tests/mcp_test.py "$OUT/bloody.exe"
    part blender python tests/blender_test.py "$OUT/bloody.exe" "$BLENDER"
    finish || failed=1
else
    failed=1
fi
if [ $failed = 0 ]; then rm -rf "$OUT"; echo "ALL PASSED in $((SECONDS - started)) s"
else echo "FAILED after $((SECONDS - started)) s; logs are in $OUT"; fi
exit $failed
