#!/usr/bin/env bash
# Run the still_playable node harnesses against a pinned GH Arcade upstream
# served by its own installed Vite on a loopback port.
set -u

EXPECTED_HEAD="ef5c1bf377b7f4392a6d44e0c3350238815b27b0"
HERE="$(cd "$(dirname "$0")" && pwd)"

fail() { echo "still_playable_upstream: $*" >&2; exit 1; }

UPSTREAM="${1:-}"
PORT="${2:-}"
[ -n "$UPSTREAM" ] || fail "missing argument 1: GH Arcade checkout"
[ -n "$PORT" ] || fail "missing argument 2: port"
case "$PORT" in ''|*[!0-9]*) fail "port must be numeric";; esac
[ "$PORT" -ge 1 ] && [ "$PORT" -le 65535 ] || fail "port out of range"
[ -d "$UPSTREAM" ] || fail "checkout not a directory: $UPSTREAM"
UPSTREAM="$(cd "$UPSTREAM" && pwd)"

[ -n "${PLAYWRIGHT_PACKAGE:-}" ] || fail "set PLAYWRIGHT_PACKAGE"
case "$PLAYWRIGHT_PACKAGE" in /*) ;; *) fail "PLAYWRIGHT_PACKAGE must be absolute";; esac
[ -d "$PLAYWRIGHT_PACKAGE" ] || fail "PLAYWRIGHT_PACKAGE dir missing: $PLAYWRIGHT_PACKAGE"

head_rev="$(git -C "$UPSTREAM" rev-parse HEAD 2>/dev/null)" || fail "not a git checkout: $UPSTREAM"
[ "$head_rev" = "$EXPECTED_HEAD" ] || fail "unexpected upstream HEAD $head_rev"
[ -z "$(git -C "$UPSTREAM" status --porcelain)" ] || fail "upstream checkout has tracked changes"
[ -x "$UPSTREAM/node_modules/.bin/vite" ] || fail "missing node_modules/.bin/vite in $UPSTREAM"
[ -f "$UPSTREAM/node_modules/vite/bin/vite.js" ] || fail "missing vite.js entry"

# Require an unbound port so we never attach to an unrelated service.
node -e 'const p=Number(process.argv[1]);const s=require("net").createServer();
s.on("error",()=>process.exit(1));s.listen(p,"127.0.0.1",()=>s.close(()=>process.exit(0)));' "$PORT" \
    || fail "port $PORT already bound"

VITE_PID=""
cleanup() {
    if [ -n "$VITE_PID" ] && kill -0 "$VITE_PID" 2>/dev/null; then
        kill "$VITE_PID" 2>/dev/null
        wait "$VITE_PID" 2>/dev/null
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

(cd "$UPSTREAM" && exec node node_modules/vite/bin/vite.js --host 127.0.0.1 --port "$PORT" --strictPort) >&2 &
VITE_PID=$!

deadline=$(( $(date +%s) + 30 ))
ready=""
while [ "$(date +%s)" -lt "$deadline" ]; do
    if ! kill -0 "$VITE_PID" 2>/dev/null; then
        fail "vite exited during startup"
    fi
    if curl -sf --max-time 1 -o /dev/null "http://127.0.0.1:$PORT/GH-Arcade/games/crates/"; then
        ready=1
        break
    fi
    sleep 0.5
done
[ -n "$ready" ] || fail "vite did not become ready on port $PORT within 30s"

CRATES_LOOPBACK_URL="http://127.0.0.1:$PORT/GH-Arcade/games/crates/" \
    node "$HERE/still_playable_crates.cjs" || fail "crates harness failed"

LANDER_LOOPBACK_URL="http://127.0.0.1:$PORT/GH-Arcade/games/lander/" \
    node "$HERE/still_playable_lander.cjs" --feedback || fail "lander --feedback harness failed"
