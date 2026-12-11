#!/usr/bin/env bash
# Daily refresh of the public snapshot (spec 019, contracts/daily-refresh.md).
#
# Steps: preflight -> catalog -> wait_consumer -> generate -> verify -> publish -> prune.
# Run from anywhere; the script moves to the repository root itself.
#
#   bash deploy/daily/refresh.sh
#   DAILY_REFRESH_DRY_PUBLISH=1 bash deploy/daily/refresh.sh   # everything but calling gh
#
# Exit codes: 0 ok, 2 published but the catalog step failed, 10 another run in progress,
# 11 Docker or stack not ready, 12 no GitHub session, 30 consumer lag not drained,
# 40 snapshot generation failed, 41 verification failed, 50 publication failed.
#
# Guarantees: never runs `down`, never starts or restarts services, never prints secrets.
#
# Test-only variables (used by tests/daily/run_refresh_checks.sh):
#   DAILY_REFRESH_CATALOG_URL            overrides USGS_CATALOG_URL for the loader
#   DAILY_REFRESH_CORRUPT_AFTER_GENERATE=1   damages the archive before the verify step
#   DAILY_REFRESH_LAG_TIMEOUT_S          maximum wait for the consumer (default 900)

set -euo pipefail
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

RELEASE_TAG="snapshot-v2"
ARCHIVE_NAME="dashboard-snapshot.tar.gz"
MANIFEST_NAME="dashboard-snapshot.manifest.json"
KEEP_FILE="deploy/daily/keep-snapshots.txt"
LOG_DIR="data/logs/daily-refresh"
LOCK_DIR="$LOG_DIR/.lock"
LAG_TIMEOUT_S="${DAILY_REFRESH_LAG_TIMEOUT_S:-900}"
DRY="${DAILY_REFRESH_DRY_PUBLISH:-0}"
RUN_ID="$(date +%Y%m%d-%H%M%S)"
LOG_FILE="$LOG_DIR/$RUN_ID.log"

mkdir -p "$LOG_DIR"
: > "$LOG_FILE"

# ---------------------------------------------------------------- secrets filter
# Values of .env are read into memory only; they are replaced by *** in anything written.
SECRETS=()
if [[ -f .env ]]; then
  while IFS= read -r line || [[ -n $line ]]; do
    line=${line%$'\r'}
    [[ $line =~ ^[[:space:]]*# ]] && continue
    [[ $line == *=* ]] || continue
    value=${line#*=}
    value=${value#\"}; value=${value%\"}
    value=${value#\'}; value=${value%\'}
    if (( ${#value} >= 6 )); then SECRETS+=("$value"); fi
  done < .env
fi

redact() {
  local s=$1 v
  for v in "${SECRETS[@]+"${SECRETS[@]}"}"; do
    s=${s//"$v"/***}
  done
  printf '%s\n' "$s" | sed -E 's/(gh[pousr]_[A-Za-z0-9_]{10,}|github_pat_[A-Za-z0-9_]{10,})/***/g'
}

log() {
  local step=$1; shift
  local line
  line="$(date -u +%Y-%m-%dT%H:%M:%SZ) [$step] $*"
  redact "$line" >> "$LOG_FILE"
  redact "$line"
}

# Runs a command, appends its filtered output to the log, returns its exit code.
run_cmd() {
  local step=$1; shift
  local out rc=0
  out=$("$@" 2>&1) || rc=$?
  if [[ -n $out ]]; then
    local ts; ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    redact "$out" | sed "s/^/$ts [$step]   /" >> "$LOG_FILE"
  fi
  return "$rc"
}

# ---------------------------------------------------------------- step bookkeeping
STEPS=(preflight catalog wait_consumer generate verify publish prune)
declare -A STATUS
for s in "${STEPS[@]}"; do STATUS[$s]="skipped"; done
EXIT_CODE=0
LOCK_OWNED=0
DB_MODE="local"
SNAPSHOT_INFO=""
CATALOG_FAILED=0

finish() {
  local rc=$?
  [[ $EXIT_CODE -ne 0 ]] && rc=$EXIT_CODE
  {
    echo "--- Resumen ($RUN_ID) ---"
    for s in "${STEPS[@]}"; do echo "$s: ${STATUS[$s]}"; done
    [[ -n $SNAPSHOT_INFO ]] && echo "snapshot: $SNAPSHOT_INFO"
    echo "modo de base: $DB_MODE"
    echo "exit_code: $rc"
  } | while IFS= read -r l; do redact "$l" >> "$LOG_FILE"; done
  if [[ $LOCK_OWNED -eq 1 ]]; then rmdir "$LOCK_DIR" 2>/dev/null || true; fi
  exit "$rc"
}
trap finish EXIT

die() { # die CODE STEP MESSAGE
  local code=$1 step=$2; shift 2
  STATUS[$step]="failed"
  log "$step" "$*"
  EXIT_CODE=$code
  exit "$code"
}

# ---------------------------------------------------------------- lock
# A lock older than 2 h is stale (the scheduled task is limited to 1 h).
if [[ -d $LOCK_DIR ]] && [[ -n $(find "$LOCK_DIR" -maxdepth 0 -mmin +120 2>/dev/null) ]]; then
  rmdir "$LOCK_DIR" 2>/dev/null || true
fi
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  die 10 preflight "Ya hay otra ejecución en curso (cerrojo $LOCK_DIR). No se hace nada."
fi
LOCK_OWNED=1
log preflight "Inicio de la ejecución $RUN_ID"

# ---------------------------------------------------------------- preflight
if ! docker info >/dev/null 2>&1; then
  die 11 preflight "Docker no responde. Abre Docker Desktop y espera a que esté en marcha; después vuelve a ejecutar la tarea."
fi

COMPOSE=(docker compose)
if [[ -n $(docker ps --filter label=com.docker.compose.service=db-tunnel --filter status=running -q 2>/dev/null) ]]; then
  DB_MODE="remote"
  COMPOSE=(docker compose -f compose.yaml -f compose.remote-db.yaml)
  START_HINT="docker compose -f compose.yaml -f compose.remote-db.yaml up -d"
  DB_SERVICE="db-tunnel"
else
  START_HINT="docker compose up -d"
  DB_SERVICE="postgres"
fi
log preflight "Modo de base: $([[ $DB_MODE == remote ]] && echo remoto || echo local)"

for svc in "$DB_SERVICE" kafka consumer producer; do
  ps_json=$("${COMPOSE[@]}" ps --format json "$svc" 2>/dev/null || true)
  if [[ $ps_json != *'"Health":"healthy"'* ]]; then
    die 11 preflight "El servicio $svc no está sano. Arranca el stack con: docker compose up -d (o, en modo remoto, docker compose -f compose.yaml -f compose.remote-db.yaml up -d)."
  fi
done

if [[ $DRY != 1 ]]; then
  if ! command -v gh >/dev/null 2>&1 || ! gh auth status >/dev/null 2>&1; then
    die 12 preflight "No hay sesión de GitHub CLI. Ejecuta una vez: gh auth login. No se ha publicado nada."
  fi
fi
STATUS[preflight]="ok"
log preflight "Comprobaciones previas correctas."

# ---------------------------------------------------------------- catalog
log catalog "Descargando el hueco del catálogo (M >= 4, terremotos) con --since-last."
LOADER_ENV=()
if [[ -n ${DAILY_REFRESH_CATALOG_URL:-} ]]; then
  LOADER_ENV=(-e "USGS_CATALOG_URL=$DAILY_REFRESH_CATALOG_URL")
fi
if run_cmd catalog "${COMPOSE[@]}" --profile tools run --rm --no-deps "${LOADER_ENV[@]+"${LOADER_ENV[@]}"}" catalog-loader --since-last; then
  STATUS[catalog]="ok"
  log catalog "Catálogo al día."
else
  STATUS[catalog]="failed"
  CATALOG_FAILED=1
  log catalog "La descarga del catálogo falló (código interno 20). Se sigue con lo que hay; los huecos quedan para la próxima ejecución."
fi

# ---------------------------------------------------------------- wait_consumer
group=$("${COMPOSE[@]}" exec -T consumer printenv KAFKA_GROUP_ID 2>/dev/null | tr -d '\r' || true)
topic=$("${COMPOSE[@]}" exec -T consumer printenv KAFKA_TOPIC_CATALOG 2>/dev/null | tr -d '\r' || true)
group=${group:-observatory-consumer}
topic=${topic:-earthquakes.catalog}

# True when every partition row of the topic shows LAG 0 (and there is at least one row).
lag_is_zero() {
  local out
  out=$("${COMPOSE[@]}" exec -T kafka kafka-consumer-groups --bootstrap-server localhost:9092 --describe --group "$group" 2>/dev/null | tr -d '\r') || return 1
  printf '%s\n' "$out" | awk -v t="$topic" '
    $2 == t { rows++; if ($6 != "0") bad++ }
    END { exit (rows > 0 && bad == 0) ? 0 : 1 }'
}

log wait_consumer "Esperando a que el consumidor vacíe $topic (máximo ${LAG_TIMEOUT_S}s)."
waited=0
until lag_is_zero; do
  if (( waited >= LAG_TIMEOUT_S )); then
    die 30 wait_consumer "El consumidor no ha vaciado $topic en ${LAG_TIMEOUT_S}s. No se genera ni se publica nada."
  fi
  sleep 10
  waited=$(( waited + 10 ))
done
STATUS[wait_consumer]="ok"
log wait_consumer "Lag 0 tras ${waited}s."

# ---------------------------------------------------------------- generate
STAMP="$(date +%Y%m%d-%H%M)"
HOST_SNAP_ROOT="$ROOT/data/snapshots"
if HOST_PWD=$(pwd -W 2>/dev/null); then HOST_SNAP_ROOT="$HOST_PWD/data/snapshots"; fi
mkdir -p "data/snapshots/$STAMP"
SNAP_DIR="data/snapshots/$STAMP"

RUN_USER=()
if [[ $(uname -s) == Linux ]]; then RUN_USER=(--user "$(id -u):$(id -g)"); fi

snapshot_cmd() { # snapshot_cmd ARGS... ; runs python -m dashboard snapshot ARGS in a one-off jupyter container
  "${COMPOSE[@]}" --profile notebook run --rm --no-deps -w /opt/observatory \
    "${RUN_USER[@]+"${RUN_USER[@]}"}" -v "$HOST_SNAP_ROOT:/tmp/snapshots" \
    jupyter python -m dashboard snapshot "$@"
}

log generate "Generando la instantánea en $SNAP_DIR."
if ! run_cmd generate snapshot_cmd generate --out "/tmp/snapshots/$STAMP"; then
  die 40 generate "La generación de la instantánea falló. No se publica nada."
fi
ARCHIVE="$SNAP_DIR/$ARCHIVE_NAME"
MANIFEST="$SNAP_DIR/$MANIFEST_NAME"
if [[ ! -s $ARCHIVE || ! -s $MANIFEST ]]; then
  die 40 generate "La generación terminó sin dejar el archivo o el manifiesto en $SNAP_DIR."
fi
STATUS[generate]="ok"

# ---------------------------------------------------------------- verify
if [[ ${DAILY_REFRESH_CORRUPT_AFTER_GENERATE:-0} == 1 ]]; then
  printf 'x' >> "$ARCHIVE"
  log verify "(prueba) archivo dañado a propósito antes de verificar."
fi
if ! run_cmd verify snapshot_cmd verify "/tmp/snapshots/$STAMP/$ARCHIVE_NAME" "/tmp/snapshots/$STAMP/$MANIFEST_NAME"; then
  die 41 verify "La verificación de la instantánea falló. No se publica nada."
fi
STATUS[verify]="ok"
SIZE_BYTES=$(wc -c < "$ARCHIVE" | tr -d ' ')
SHA=$(sha256sum "$ARCHIVE" | cut -d' ' -f1)
SNAPSHOT_INFO="$STAMP, ${SIZE_BYTES} bytes, sha256 $SHA"
log verify "Instantánea correcta: $SNAPSHOT_INFO"

# ---------------------------------------------------------------- publish
ref_line=$(grep -o '"reference_time"[[:space:]]*:[[:space:]]*"[^"]*"' "$MANIFEST" | head -n1 || true)
ref_date=$(printf '%s' "$ref_line" | sed -E 's/.*"([0-9]{4})-([0-9]{2})-([0-9]{2}).*/\1\2\3/')
[[ $ref_date =~ ^[0-9]{8}$ ]] || ref_date=$(date -u +%Y%m%d)
DATED_NAME="dashboard-snapshot-$ref_date.tar.gz"
cp -f "$ARCHIVE" "$SNAP_DIR/$DATED_NAME"

gh_run() { # gh_run ARGS...: real call, or a log line in simulation
  if [[ $DRY == 1 ]]; then
    log publish "(simulación) gh $*"
    return 0
  fi
  run_cmd publish gh "$@"
}

log publish "Subiendo a $RELEASE_TAG: copia con fecha, archivo y, al final, el manifiesto."
for f in "$SNAP_DIR/$DATED_NAME" "$ARCHIVE" "$MANIFEST"; do
  if ! gh_run release upload "$RELEASE_TAG" "$f" --clobber; then
    die 50 publish "La subida de $(basename "$f") falló. No se poda nada; la próxima ejecución lo reintenta."
  fi
done
STATUS[publish]="ok"
log publish "Publicado ($DATED_NAME)."

# ---------------------------------------------------------------- prune
PRUNE_FAILED=0
cutoff=$(date -u -d "14 days ago" +%Y%m%d)
keep_list=""
if [[ -f $KEEP_FILE ]]; then
  keep_list=$(tr -d '\r' < "$KEEP_FILE" | sed -E 's/#.*//; s/^[[:space:]]+//; s/[[:space:]]+$//' | grep -v '^$' || true)
fi

if [[ $DRY == 1 ]]; then
  log prune "(simulación) se listarían los activos de $RELEASE_TAG y se borrarían las copias con fecha anteriores a $cutoff que no estén en $KEEP_FILE."
  STATUS[prune]="ok"
else
  assets=$(gh release view "$RELEASE_TAG" --json assets --jq '.assets[].name' 2>/dev/null | tr -d '\r') || assets=""
  if [[ -z $assets ]]; then
    PRUNE_FAILED=1
    log prune "No se pudo listar los activos de $RELEASE_TAG (código interno 60)."
  else
    while IFS= read -r name; do
      [[ $name =~ ^dashboard-snapshot-([0-9]{8})\.tar\.gz$ ]] || continue
      day=${BASH_REMATCH[1]}
      (( day < cutoff )) || continue
      if printf '%s\n' "$keep_list" | grep -Fxq "$name"; then
        log prune "Se conserva $name (está en keep-snapshots.txt)."
        continue
      fi
      if run_cmd prune gh release delete-asset "$RELEASE_TAG" "$name" --yes; then
        log prune "Borrada la copia $name."
      else
        PRUNE_FAILED=1
        log prune "No se pudo borrar $name (código interno 60)."
      fi
    done <<< "$assets"
  fi
  if (( PRUNE_FAILED )); then STATUS[prune]="failed"; else STATUS[prune]="ok"; fi
fi

# Own logs older than 30 days: the only thing this script deletes, only inside its folder.
find "$LOG_DIR" -maxdepth 1 -type f -name '*.log' -mtime +30 -delete 2>/dev/null || true

if (( CATALOG_FAILED )); then
  EXIT_CODE=2
  log prune "Publicado, pero la descarga del catálogo falló: quedan huecos pendientes (salida 2)."
else
  log prune "Ejecución terminada correctamente."
fi
exit "$EXIT_CODE"
