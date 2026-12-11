#!/usr/bin/env bash
# Checks of deploy/daily/refresh.sh against the LOCAL stack (spec 019, task T018).
#
# Requires the local stack up and healthy (docker compose up -d). Every run uses
# DAILY_REFRESH_DRY_PUBLISH=1, so nothing is published. Never run it against the
# remote-database mode: the catalog step writes to the database through Kafka.
#
#   bash tests/daily/run_refresh_checks.sh
set -uo pipefail
export MSYS_NO_PATHCONV=1

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

LOG_DIR="data/logs/daily-refresh"
REFRESH="deploy/daily/refresh.sh"
FAILED=0
CONSUMER_STOPPED=0

pass() { echo "OK   $*"; }
fail() { echo "FALLO $*"; FAILED=$(( FAILED + 1 )); }

latest_log() { ls -1t "$LOG_DIR"/*.log 2>/dev/null | head -n1; }
count_publish_lines() { grep -c 'gh release upload' "$1" || true; }

restore_consumer() {
  if [[ $CONSUMER_STOPPED -eq 1 ]]; then
    docker compose start consumer >/dev/null 2>&1 || true
    CONSUMER_STOPPED=0
  fi
}
trap restore_consumer EXIT

if [[ -n $(docker ps --filter label=com.docker.compose.service=db-tunnel --filter status=running -q 2>/dev/null) ]]; then
  echo "El stack está en modo remoto: estas pruebas solo se ejecutan en modo local. Abortado."
  exit 2
fi

run_refresh() { # run_refresh [VAR=value ...]; prints the exit code, sets LOG
  env DAILY_REFRESH_DRY_PUBLISH=1 "$@" bash "$REFRESH" >/dev/null 2>&1
  local rc=$?
  LOG="$(latest_log)"
  return "$rc"
}

# 1. Normal run in simulation: exit 0 and every step ok.
start=$(date +%s)
run_refresh; rc=$?
elapsed=$(( $(date +%s) - start ))
if [[ $rc -eq 0 ]] && grep -q '^generate: ok' "$LOG" && grep -q '^publish: ok' "$LOG" && grep -q '^prune: ok' "$LOG"; then
  pass "1. Ejecución normal en simulación: salida 0 y pasos ok (${elapsed}s)"
else
  fail "1. Ejecución normal: salida $rc, registro $LOG"
fi
NORMAL_LOG="$LOG"

# 2. No .env value in the log (compared in memory, never printed).
leaked=0
if [[ -f .env ]]; then
  while IFS= read -r line || [[ -n $line ]]; do
    line=${line%$'\r'}
    [[ $line =~ ^[[:space:]]*# ]] && continue
    [[ $line == *=* ]] || continue
    value=${line#*=}; value=${value#\"}; value=${value%\"}; value=${value#\'}; value=${value%\'}
    (( ${#value} >= 6 )) || continue
    if grep -rqF -- "$value" "$LOG_DIR" 2>/dev/null; then leaked=$(( leaked + 1 )); fi
  done < .env
fi
if [[ $leaked -eq 0 ]]; then pass "2. Ningún valor de .env aparece en los registros"; else fail "2. $leaked valores de .env aparecen en los registros"; fi

# 3. Consumer stopped: exit 11 and zero publications.
docker compose stop consumer >/dev/null 2>&1; CONSUMER_STOPPED=1
run_refresh; rc=$?
if [[ $rc -eq 11 && $(count_publish_lines "$LOG") -eq 0 ]]; then
  pass "3. Con el consumidor parado: salida 11 y 0 publicaciones"
else
  fail "3. Consumidor parado: salida $rc"
fi
docker compose start consumer >/dev/null 2>&1; CONSUMER_STOPPED=0
for _ in $(seq 1 30); do
  [[ $(docker compose ps --format json consumer 2>/dev/null) == *'"Health":"healthy"'* ]] && break
  sleep 5
done

# 4. Corrupted snapshot: exit 41 and zero publications.
run_refresh DAILY_REFRESH_CORRUPT_AFTER_GENERATE=1; rc=$?
if [[ $rc -eq 41 && $(count_publish_lines "$LOG") -eq 0 ]]; then
  pass "4. Instantánea dañada: salida 41 y 0 publicaciones"
else
  fail "4. Instantánea dañada: salida $rc"
fi

# 5. Two runs at once: the second one exits with 10.
env DAILY_REFRESH_DRY_PUBLISH=1 bash "$REFRESH" >/dev/null 2>&1 &
first=$!
sleep 3
env DAILY_REFRESH_DRY_PUBLISH=1 bash "$REFRESH" >/dev/null 2>&1; rc=$?
wait "$first" || true
if [[ $rc -eq 10 ]]; then pass "5. Dos ejecuciones a la vez: la segunda sale con 10"; else fail "5. Segunda ejecución: salida $rc"; fi

# 6. USGS unreachable: catalog fails, publication is simulated, exit 2.
run_refresh DAILY_REFRESH_CATALOG_URL=http://127.0.0.1:9/fdsnws/event/1 USGS_MAX_ATTEMPTS=1; rc=$?
if [[ $rc -eq 2 ]] && grep -q '^catalog: failed' "$LOG" && grep -q '^publish: ok' "$LOG"; then
  pass "6. USGS inalcanzable: catálogo fallido, publicación simulada, salida 2"
else
  fail "6. USGS inalcanzable: salida $rc"
fi

echo
if [[ $FAILED -eq 0 ]]; then echo "Todas las comprobaciones han pasado."; else echo "$FAILED comprobaciones han fallado."; fi
exit "$FAILED"
