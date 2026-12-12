#!/usr/bin/env bash
# Run notebooks/03-entrega.ipynb in SNAPSHOT mode inside a clean Linux container (spec 018 S8, spec 020 T027).
#
#   bash tests/notebook/run_snapshot_mode.sh [snapshot-dir]
#
# The image is python:3.12-slim plus dashboard/requirements-colab.txt (what Colab installs) and
# the tools needed to execute a notebook and nodejs (Debian) for the JS/pandas equivalence. The container has NO database variables and NO network
# (--network none): the snapshot arrives through a read-only mount and DASHBOARD_SNAPSHOT_BASE_URL
# (file://), the repository through DASHBOARD_REPO_PATH, and nothing is installed at run time
# (DASHBOARD_SKIP_INSTALL=1). The checker is tests/notebook/check_delivery.py with
# CHECK_ORIGIN=snapshot and CHECK_REQUIRE_NODE=1 (the repository, with aggregate_cli.js, is mounted at /repo). Optional: CHECK_FORBIDDEN_WORDS (comma separated) is passed through.
#
# snapshot-dir: a folder holding dashboard-snapshot.tar.gz (default: the newest one in
# data/snapshots/). Exit code 0 only if every check passes.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PY="${NOTEBOOK_PYTHON:-3.12}"   # 3.13 reproduces Colab: the engine then needs the network (helper 3.12 with uv)
IMAGE="observatory-notebook-snapshot:py$PY"

# Native paths for Docker: Git Bash needs the Windows form (C:/...), Linux the plain one.
native() { (cd "$1" && (pwd -W 2>/dev/null || pwd)); }

SNAPSHOT_DIR="${1:-}"
if [ -z "$SNAPSHOT_DIR" ]; then
    SNAPSHOT_DIR="$(ls -d "$ROOT"/data/snapshots/*/ 2>/dev/null | sort | tail -n 1 || true)"
fi
if [ -z "$SNAPSHOT_DIR" ] || [ ! -f "$SNAPSHOT_DIR/dashboard-snapshot.tar.gz" ]; then
    echo "No se encuentra dashboard-snapshot.tar.gz (pasa la carpeta como argumento)." >&2
    exit 2
fi

# Container paths must not be rewritten by Git Bash.
export MSYS_NO_PATHCONV=1

# Build context: only the requirements file, so the image is rebuilt when the pins change.
CONTEXT="$(mktemp -d)"
trap 'rm -rf "$CONTEXT"' EXIT
cp "$ROOT/dashboard/requirements-colab.txt" "$CONTEXT/requirements-colab.txt"
printf '%s\n' \
    "FROM python:$PY-slim" \
    'RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends nodejs && rm -rf /var/lib/apt/lists/*' \
    'COPY requirements-colab.txt /tmp/requirements-colab.txt' \
    'RUN pip install --no-cache-dir -r /tmp/requirements-colab.txt \' \
    '    nbformat==5.11.1 nbclient==0.11.0 nbconvert==7.17.2 mistune==3.4.0 ipykernel==7.4.0 pandas==3.1.1 SQLAlchemy==2.1.10' \
    > "$CONTEXT/Dockerfile"
docker build --quiet -t "$IMAGE" "$(native "$CONTEXT")" > /dev/null

REPO_NATIVE="$(native "$ROOT")"
SNAP_NATIVE="$(native "$SNAPSHOT_DIR")"

# No -e DB_*: the container starts without the database variables.
NET=(--network none)
if [ "$PY" != "3.12" ]; then NET=(); fi
docker run --rm -i "${NET[@]}" \
    -v "$REPO_NATIVE:/repo:ro" \
    -v "$SNAP_NATIVE:/snapshot:ro" \
    -e CHECK_ORIGIN=snapshot \
    -e DASHBOARD_SNAPSHOT_BASE_URL=file:///snapshot \
    -e DASHBOARD_REPO_PATH=/repo \
    -e DASHBOARD_SKIP_INSTALL=1 \
    -e CHECK_REQUIRE_NODE=1 \
    -e CHECK_NOTEBOOK=/repo/notebooks/03-entrega.ipynb \
    -e CHECK_FORBIDDEN_WORDS="${CHECK_FORBIDDEN_WORDS:-}" \
    -e HOME=/tmp \
    -w /tmp \
    "$IMAGE" \
    python -I - < "$ROOT/tests/notebook/check_delivery.py"
