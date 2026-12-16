#!/bin/bash
# Run the Darwin/mu 0.1.0 release verification gate against built artifacts.
set -euo pipefail
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
OUT=${1:-$ROOT/release/0.1.0/evidence}
mkdir -p "$OUT"

[ -x "$ROOT/host/vzprobe/vzprobe" ] || { echo "missing host/vzprobe/vzprobe (run host/vzprobe/build.sh)" >&2; exit 1; }
[ -x "$ROOT/experiments/apple-container-runtime/darwin-mu/bin/darwin-mu" ] || { echo "missing guest controller" >&2; exit 1; }
[ -x "$ROOT/experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime" ] || { echo "missing runtime plugin (run scripts/build-plugin.sh)" >&2; exit 1; }
[ -f "$ROOT/build/darwin-mu-vz.img" ] || { echo "missing build/darwin-mu-vz.img" >&2; exit 1; }
[ -f "$ROOT/build/kernel.development.vzgeneric" ] || { echo "missing build/kernel.development.vzgeneric (run scripts/build-kernel.sh)" >&2; exit 1; }
if strings "$ROOT/build/kernel.development.vzgeneric" | grep -q 'xnu-.*-dirty'; then
  echo "kernel provenance check failed: dirty XNU banner" >&2; exit 1
fi

python3 -m unittest discover -s "$ROOT/tests" -p 'test_*.py' -q > "$OUT/tests.log" 2>&1
cat "$OUT/tests.log"
shasum -a 256 "$ROOT/build/darwin-mu-vz.img" "$ROOT/build/kernel.development.vzgeneric" \
  "$ROOT/host/vzprobe/vzprobe" \
  "$ROOT/experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime" \
  > "$OUT/artifacts.sha256"

: > "$OUT/workload.log"
"$ROOT/experiments/apple-container-runtime/darwin-mu/bin/darwin-mu" \
  --workload --image "$ROOT/build/darwin-mu-vz.img" --log "$OUT/workload.log" \
  --serial-log "$OUT/serial-workload.log" \
  > "$OUT/workload.stdout"
python3 "$ROOT/scripts/check-transcript.py" "$OUT/workload.log" > "$OUT/transcript-check.log" 2>&1
cat "$OUT/transcript-check.log"
python3 - "$OUT/serial-workload.log" <<'PY'
import sys
raw = open(sys.argv[1], 'rb').read()
assert b'Darwin Kernel Version' in raw, 'raw serial lacks kernel banner'
assert b'-dirty' not in raw, 'raw serial has dirty kernel banner'
assert b'__MU_RC_' in raw, 'raw serial lacks command exit-status markers'
assert b'arm64' in raw, 'raw serial lacks arm64 uname output'
assert b'Invalid argument' not in raw, 'raw serial contains the historical uname/sysctl failure'
print('SERIAL_RAW_CHECK_OK', len(raw))
PY
swiftc -typecheck "$ROOT/tests/plugin_client.swift"

python3 "$ROOT/scripts/benchmark-boots.py" --runs 20 \
  --image "$ROOT/build/darwin-mu-vz.img" --out "$OUT/benchmark.json" \
  > "$OUT/benchmark.log" 2>&1
cat "$OUT/benchmark.log"

python3 - "$OUT/benchmark.json" <<'PY'
import json, sys
data = json.load(open(sys.argv[1]))
assert data['runs_requested'] == 20, data
assert data['runs_passed'] == 20, data
assert data['runs_failed'] == 0, data
print('BENCHMARK_GATE_OK', data['runs_passed'], data['median_seconds'], data['p95_seconds'])
PY

"$ROOT/experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime" \
  selftest --image "$ROOT/build/darwin-mu-vz.img" > "$OUT/plugin-selftest.log" 2>&1
grep -q 'PLUGIN_SELFTEST_RC=0' "$OUT/plugin-selftest.log"

ROUTE_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/darwin-mu-routes.XXXXXX")
trap 'rm -rf "$ROUTE_ROOT"' EXIT
cat > "$ROUTE_ROOT/runtime-configuration.json" <<'JSON'
{"runtimeData": null, "containerConfiguration": {"id": "mu-test-routes", "initProcess": {"executable": "/bin/uname", "arguments": ["-a"], "environment": [], "workingDirectory": "/"}}}
JSON
"$ROOT/experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime" \
  selftest-routes --root "$ROUTE_ROOT" --uuid mu-test-routes \
  > "$OUT/plugin-routes-selftest.log" 2>&1
grep -q 'PLUGIN_ROUTES_RC=0' "$OUT/plugin-routes-selftest.log"
echo "RELEASE_VERIFICATION_PASSED"
