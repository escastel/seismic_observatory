#!/usr/bin/env bash
# Run tests/dashboard/test_app.py in a clean Linux image with the pins of the hosted panel (spec 018, T021).
#
#   bash tests/dashboard/run_app_tests.sh [extra pytest arguments]
#
# Streamlit 1.68.0 does not fit the `tests` image, so the panel tests have an image of their own:
# python:3.12-slim + streamlit_app/requirements.txt + pytest. The repository is mounted read-only
# in /repo and the container has no network: the snapshot is built in memory by the tests and the
# panel reads it through DASHBOARD_SNAPSHOT_BASE_URL=file://. Exit code 0 only if every test passes.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
IMAGE="observatory-panel-tests:clean"

# Native paths for Docker: Git Bash needs the Windows form (C:/...), Linux the plain one.
native() { (cd "$1" && (pwd -W 2>/dev/null || pwd)); }

# Container paths must not be rewritten by Git Bash.
export MSYS_NO_PATHCONV=1

# Build context: only the requirements file, so the image is rebuilt when the pins change.
CONTEXT="$(mktemp -d)"
trap 'rm -rf "$CONTEXT"' EXIT
cp "$ROOT/streamlit_app/requirements.txt" "$CONTEXT/requirements.txt"
printf '%s\n' \
    'FROM python:3.12-slim' \
    'COPY requirements.txt /tmp/requirements.txt' \
    'RUN pip install --no-cache-dir -r /tmp/requirements.txt pytest==8.3.4'     'RUN useradd --uid 1000 --no-create-home app'     > "$CONTEXT/Dockerfile"
docker build --quiet -t "$IMAGE" "$(native "$CONTEXT")" > /dev/null

# No -e DB_*: the panel must start without any database variable. pgserver refuses to run as root
# and the repository is read-only, so the user is unprivileged and the caches go to /tmp.
docker run --rm --network none --user app \
    -v "$(native "$ROOT"):/repo:ro" \
    -e PYTHONPATH=/repo \
    -e PYTHONDONTWRITEBYTECODE=1 \
    -e HOME=/tmp \
    -w /tmp \
    "$IMAGE" \
    python -m pytest -p no:cacheprovider /repo/tests/dashboard/test_app.py "$@"
