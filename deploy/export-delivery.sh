#!/usr/bin/env bash
# Run notebooks/03-entrega.ipynb and leave the delivery copy in data/exports/ (spec 020, research R9).
#
#   bash deploy/export-delivery.sh [--remote | --local-oneoff]
#
# Default: the `jupyter` service of the local stack must be running (docker compose --profile notebook).
# --remote: the same with compose.remote-db.yaml (the database in use, through the tunnel).
# --local-oneoff: a single-use container (`run --rm --no-deps`) against the local postgres, without
#   switching the stack.
#
# deploy/export-delivery.py runs inside the container (python -I -), executes the notebook in memory,
# applies checker points 2, 4 and 5 and, only if they pass, returns a tar on stdout. The host extracts it
# into data/exports/ (the container does not mount data/). No environment variable is ever printed.
# Optional: CHECK_FORBIDDEN_WORDS (comma separated) is passed through to the container.
#
# Exit codes: 0 correct (the three paths are printed); 1 the execution failed; 2 a secret or an
# external resource appeared (nothing is written); 3 the container is not running.

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
MODE="exec"
FILES=(-f compose.yaml)
case "${1:-}" in
    "") ;;
    --remote) FILES=(-f compose.yaml -f compose.remote-db.yaml) ;;
    --local-oneoff) MODE="oneoff" ;;
    *) echo "Uso: bash deploy/export-delivery.sh [--remote | --local-oneoff]" >&2; exit 64 ;;
esac

# Container paths must not be rewritten by Git Bash.
export MSYS_NO_PATHCONV=1
COMPOSE=(docker compose "${FILES[@]}" --profile notebook)

if [ "$MODE" = "exec" ]; then
    if [ -z "$("${COMPOSE[@]}" ps --status running -q jupyter 2>/dev/null)" ]; then
        echo "El servicio jupyter no está en marcha. Levántalo con: docker compose ${FILES[*]} --profile notebook up -d jupyter" >&2
        exit 3
    fi
    RUN=("${COMPOSE[@]}" exec -T -e CHECK_FORBIDDEN_WORDS jupyter python -I -)
else
    RUN=("${COMPOSE[@]}" run --rm --no-deps -T -e DB_HOST=postgres -e DB_PORT=5432 -e CHECK_FORBIDDEN_WORDS jupyter python -I -)
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

"${RUN[@]}" < "$ROOT/deploy/export-delivery.py" > "$TMP/delivery.tar"
STATUS=$?
if [ "$STATUS" -ne 0 ]; then
    case "$STATUS" in
        1|2) exit "$STATUS" ;;
        *) echo "El contenedor terminó con el código $STATUS." >&2; exit 1 ;;
    esac
fi

mkdir -p "$ROOT/data/exports"
NAMES="$(tar -tf "$TMP/delivery.tar")"
tar -xf "$TMP/delivery.tar" -C "$ROOT/data/exports"
while IFS= read -r name; do
    echo "data/exports/$name"
done <<< "$NAMES"
