#!/usr/bin/env bash
# Run the panel tests in a clean Linux image with the pins of the hosted panel (specs 018 and 021).
#
#   bash tests/dashboard/run_app_tests.sh                       # every panel test file that exists
#   bash tests/dashboard/run_app_tests.sh test_aggregate.py -k x  # only that file (name relative to tests/dashboard)
#   bash tests/dashboard/run_app_tests.sh -x                     # every file, extra pytest arguments
#
# Streamlit 1.68.0 does not fit the `tests` image, so the panel tests have an image of their own:
# python:3.12-slim + streamlit_app/requirements.txt + pytest + nodejs (Debian package, only to compare
# dashboard/aggregate.py with the notebook's JavaScript, spec 021). The repository is mounted read-only
# in /repo and the container has no network: the synthetic snapshot is built by the tests and the panel
# reads it through DASHBOARD_SNAPSHOT_BASE_URL=file://. When a local snapshot exists in data/snapshots/
# (ignored by Git), PANEL_REAL_SNAPSHOT points to the newest one so the tests can also check real data.
# Exit code 0 only if every test passes.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
IMAGE="observatory-panel-tests:clean"
PANEL_TESTS=(test_app.py test_aggregate.py test_panel_queries.py test_panel_data.py)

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
    'RUN apt-get update && apt-get install -y --no-install-recommends nodejs && rm -rf /var/lib/apt/lists/*' \
    'COPY requirements.txt /tmp/requirements.txt' \
    'RUN pip install --no-cache-dir -r /tmp/requirements.txt pytest==8.3.4' \
    'RUN useradd --uid 1000 --no-create-home app' \
    > "$CONTEXT/Dockerfile"
docker build --quiet -t "$IMAGE" "$(native "$CONTEXT")" > /dev/null

# Test files: the ones named first on the command line, or every panel test file that exists.
targets=()
while [ $# -gt 0 ] && [[ "$1" == test_*.py* ]]; do
    targets+=("/repo/tests/dashboard/$1")
    shift
done
if [ ${#targets[@]} -eq 0 ]; then
    for name in "${PANEL_TESTS[@]}"; do
        [ -f "$ROOT/tests/dashboard/$name" ] && targets+=("/repo/tests/dashboard/$name")
    done
fi

# Newest local snapshot, if any (folder names sort by date: YYYYMMDD-HHMM).
real=""
if [ -d "$ROOT/data/snapshots" ]; then
    newest="$(cd "$ROOT/data/snapshots" && ls -d 2*/ 2>/dev/null | sort | tail -n 1 || true)"
    newest="${newest%/}"
    if [ -n "$newest" ] && [ -f "$ROOT/data/snapshots/$newest/dashboard-snapshot.tar.gz" ]; then
        real="/repo/data/snapshots/$newest/dashboard-snapshot.tar.gz"
    fi
fi

# No -e DB_*: the panel must start without any database variable. pgserver refuses to run as root
# and the repository is read-only, so the user is unprivileged and the caches go to /tmp.
docker run --rm --network none --user app \
    -v "$(native "$ROOT"):/repo:ro" \
    -e PYTHONPATH=/repo \
    -e PYTHONDONTWRITEBYTECODE=1 \
    -e HOME=/tmp \
    -e PANEL_REAL_SNAPSHOT="$real" \
    -e PANEL_TEST_IMAGE=1 \
    -w /tmp \
    "$IMAGE" \
    python -m pytest -p no:cacheprovider "${targets[@]}" "$@"
