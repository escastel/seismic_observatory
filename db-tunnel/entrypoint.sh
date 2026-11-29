#!/usr/bin/env bash
# Entrypoint of the db-tunnel container: validates its inputs, installs the
# key and the pinned known_hosts under ~/.ssh and runs autossh in the foreground.
#
# The mounts in /run/secrets are read-only and, on Docker Desktop for Windows,
# have open permissions that OpenSSH refuses, so they are copied (research R5).
set -euo pipefail

key_src=/run/secrets/db_tunnel_key
hosts_src=/run/secrets/db_tunnel_known_hosts

missing=()
[[ -f "$key_src" ]] || missing+=("private key file $key_src (set DB_TUNNEL_KEY)")
[[ -f "$hosts_src" ]] || missing+=("known_hosts file $hosts_src (set DB_TUNNEL_KNOWN_HOSTS)")
[[ -n "${DB_TUNNEL_HOST:-}" ]] || missing+=("environment variable DB_TUNNEL_HOST")
if (( ${#missing[@]} > 0 )); then
    echo "db-tunnel: cannot start, missing:" >&2
    printf 'db-tunnel:   - %s\n' "${missing[@]}" >&2
    exit 1
fi

mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
cp "$key_src" "$HOME/.ssh/id_tunnel"
chmod 600 "$HOME/.ssh/id_tunnel"
cp "$hosts_src" "$HOME/.ssh/known_hosts"
chmod 644 "$HOME/.ssh/known_hosts"

echo "db-tunnel: opening tunnel to port ${DB_TUNNEL_PORT:-22} of the configured host"

exec autossh -M 0 -N \
    -i "$HOME/.ssh/id_tunnel" \
    -L 0.0.0.0:5432:127.0.0.1:5432 \
    -p "${DB_TUNNEL_PORT:-22}" \
    -o ExitOnForwardFailure=yes \
    -o StrictHostKeyChecking=yes \
    -o UserKnownHostsFile="$HOME/.ssh/known_hosts" \
    -o IdentitiesOnly=yes \
    -o BatchMode=yes \
    -o ServerAliveInterval="${DB_TUNNEL_ALIVE_INTERVAL:-30}" \
    -o ServerAliveCountMax="${DB_TUNNEL_ALIVE_COUNT:-3}" \
    "${DB_TUNNEL_USER:-tunnel}@${DB_TUNNEL_HOST}"
