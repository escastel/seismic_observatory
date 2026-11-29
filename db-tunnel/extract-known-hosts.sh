#!/usr/bin/env bash
# Writes secrets/db_tunnel_known_hosts from the entry your own SSH client
# already verified (spec 016, quickstart step 2).
#
#   bash db-tunnel/extract-known-hosts.sh
#
# The host key you accepted on your first `ssh` to the machine — after checking
# its SHA256 against the one printed by the cloud console, out of band — lives in
# ~/.ssh/known_hosts. This copies that one entry to the file the container
# mounts, so nothing is ever asked of the network: `ssh-keyscan` would just ask
# whoever answers, which verifies nothing.
#
# ~/.ssh is only READ, never modified. DB_TUNNEL_HOST and DB_TUNNEL_PORT are
# read from .env and never printed: the output names the key type and how many
# entries were copied, nothing else.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

[[ -f .env ]] || { echo "no .env found in $(pwd)" >&2; exit 1; }

# Reads one key out of .env WITHOUT executing it: Compose accepts values with
# spaces, parentheses or quotes that `source` would try to run as commands.
# Only the three keys below are ever read, and none of them is printed.
value_of() {
    sed -n "s/^[[:space:]]*$1=//p" .env | tail -1 \
        | sed -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'\$/\1/"
}

# Subshell: the values stay here and are never echoed.
(
    DB_TUNNEL_HOST="$(value_of DB_TUNNEL_HOST)"
    : "${DB_TUNNEL_HOST:?set DB_TUNNEL_HOST in .env}"
    port="$(value_of DB_TUNNEL_PORT)"
    port="${port:-22}"
    known_hosts="${HOME}/.ssh/known_hosts"
    output="$(value_of DB_TUNNEL_KNOWN_HOSTS)"
    output="${output:-./secrets/db_tunnel_known_hosts}"

    [[ -f "$known_hosts" ]] || {
        echo "no $known_hosts: connect to the machine with ssh once first" >&2
        exit 1
    }

    # Non-default ports are stored as [host]:port.
    if [[ "$port" == "22" ]]; then
        lookup="$DB_TUNNEL_HOST"
    else
        lookup="[${DB_TUNNEL_HOST}]:${port}"
    fi

    if ! ssh-keygen -F "$lookup" -f "$known_hosts" | grep -v '^#' > "$output"; then
        rm -f "$output"
        echo "no entry for that host in $known_hosts: connect with ssh once and" >&2
        echo "accept the key only if its SHA256 matches the cloud console output" >&2
        exit 1
    fi

    count="$(wc -l < "$output" | tr -d '[:space:]')"
    types="$(awk '{ print $2 }' "$output" | sort -u | tr '\n' ' ')"
    echo "written $output"
    echo "entries: $count; key types: $types"
    echo "The tunnel verifies this file with StrictHostKeyChecking=yes: if it did"
    echo "not match the machine, db-tunnel would stay unhealthy instead of connecting."
)
