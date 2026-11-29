#!/usr/bin/env bash
# Checks the EFFECTIVE Compose configuration of both modes (spec 016, Y1/Y2).
#
#   bash tests/startup/check_exposure.sh [output]
#
# `docker compose config` resolves .env and would print the passwords, so its
# output is ONLY ever piped straight into the python3 filter below: it is never
# stored in a variable or a file and never printed (research R12). The filter
# lets through service name, profiles, published ports and the names in
# depends_on, nothing else.
#
# Two views are needed per mode, because `docker compose config` leaves out
# every service whose profile is not enabled:
#   * default      what `docker compose up` really starts
#   * all profiles what is declared, to inspect the profiled services
# Writes a Markdown report (default docs/evidence/016/y1-y2-exposure.md).
# Exit code is non-zero if any check fails.
set -euo pipefail

output="${1:-docs/evidence/016/y1-y2-exposure.md}"

cd "$(git rev-parse --show-toplevel)"
mkdir -p "$(dirname "$output")"

profiles=(--profile tools --profile notebook --profile tunnel --profile local-db)

# Reads the JSON of `docker compose config` on stdin and prints one line per
# service: name|profiles(comma)|ports(comma, host:published->target)|depends_on(comma)
filter() {
    python3 -c '
import json, sys
config = json.load(sys.stdin)
for name, svc in sorted(config.get("services", {}).items()):
    profiles = ",".join(sorted(svc.get("profiles") or []))
    ports = []
    for p in svc.get("ports") or []:
        if isinstance(p, dict):
            host = p.get("host_ip") or ""
            ports.append("%s:%s->%s" % (host, p.get("published", ""), p.get("target", "")))
        else:
            ports.append(str(p))
    deps = svc.get("depends_on") or {}
    deps = sorted(deps.keys() if isinstance(deps, dict) else deps)
    print("%s|%s|%s|%s" % (name, profiles, ",".join(ports), ",".join(deps)))
'
}

# The raw JSON goes directly from docker compose into the filter.
local_default="$(docker compose -f compose.yaml config --format json | filter)"
local_all="$(docker compose -f compose.yaml "${profiles[@]}" config --format json | filter)"
remote_default="$(docker compose -f compose.yaml -f compose.remote-db.yaml config --format json | filter)"
remote_all="$(docker compose -f compose.yaml -f compose.remote-db.yaml "${profiles[@]}" config --format json | filter)"

failures=0
report=()

# field TABLE SERVICE N -> Nth field (1 name, 2 profiles, 3 ports, 4 depends_on)
# Fails when the service is absent from that view.
field() {
    printf '%s\n' "$1" | awk -F'|' -v s="$2" -v n="$3" '$1 == s { print $n; found = 1 } END { if (!found) exit 1 }'
}

has_service() { printf '%s\n' "$1" | awk -F'|' -v s="$2" '$1 == s { found = 1 } END { exit found ? 0 : 1 }'; }

dependents_of() {
    printf '%s\n' "$1" | awk -F'|' -v s="$2" '{
        n = split($4, a, ","); for (i = 1; i <= n; i++) if (a[i] == s) print $1 }'
}

publishes_5432() {
    printf '%s\n' "$1" | awk -F'|' '{
        n = split($3, a, ","); for (i = 1; i <= n; i++) {
            if (a[i] ~ /:5432->/ || a[i] ~ /->5432$/) { found = 1 }
        } } END { exit found ? 0 : 1 }'
}

check() {
    local label="$1" ok="$2"
    if [[ "$ok" == "yes" ]]; then
        report+=("| $label | SUPERADA |")
    else
        report+=("| $label | FALLIDA |")
        failures=$((failures + 1))
    fi
}

yesno() { if [[ "$1" == "true" ]]; then echo yes; else echo no; fi; }

# (a) nothing publishes 5432 in any of the four views
all_clear=true
for table in "$local_default" "$local_all" "$remote_default" "$remote_all"; do
    if publishes_5432 "$table"; then all_clear=false; fi
done
check "(a) Ningún servicio publica el 5432, en ninguno de los dos modos ni con todos los perfiles activos" "$(yesno "$all_clear")"

# (b) remote: db-tunnel is started by default and publishes nothing
tunnel_ok=false
if has_service "$remote_default" db-tunnel && [[ -z "$(field "$remote_default" db-tunnel 3)" ]]; then
    tunnel_ok=true
fi
check "(b) En modo remoto db-tunnel arranca por omisión y no publica ningún puerto" "$(yesno "$tunnel_ok")"

# (c) remote: postgres is not started at all, and nothing depends on it
pg_absent=false
if ! has_service "$remote_default" postgres; then pg_absent=true; fi
check "(c1) En modo remoto postgres no está en la configuración efectiva: no lo arranca nadie" "$(yesno "$pg_absent")"
pg_profile="$(field "$remote_all" postgres 2 || true)"
check "(c2) En modo remoto postgres queda declarado con el perfil local-db" \
    "$(yesno "$([[ "$pg_profile" == "local-db" ]] && echo true || echo false)")"
check "(c3) En modo remoto ningún servicio declara depender de postgres" \
    "$(yesno "$([[ -z "$(dependents_of "$remote_all" postgres)" ]] && echo true || echo false)")"

# (d) local: postgres starts, has no profile and the services still depend on it
pg_local_ok=false
if has_service "$local_default" postgres \
    && [[ -z "$(field "$local_default" postgres 2)" ]] \
    && [[ -n "$(dependents_of "$local_default" postgres)" ]]; then
    pg_local_ok=true
fi
check "(d) En modo local postgres arranca, no tiene perfil y los servicios siguen dependiendo de él" "$(yesno "$pg_local_ok")"

# (e) jupyter: only declared under its profile, published on the loopback only
jupyter_ok=true
for table in "$local_all" "$remote_all"; do
    [[ "$(field "$table" jupyter 3 || echo missing)" == "127.0.0.1:8888->8888" ]] || jupyter_ok=false
    [[ "$(field "$table" jupyter 2 || echo missing)" == "notebook" ]] || jupyter_ok=false
done
for table in "$local_default" "$remote_default"; do
    if has_service "$table" jupyter; then jupyter_ok=false; fi
done
check "(e) jupyter publica solo 127.0.0.1:8888, tiene perfil notebook y no arranca sin pedirlo" "$(yesno "$jupyter_ok")"

# (f) the API still publishes only 127.0.0.1:8000, in both modes
api_ok=true
for table in "$local_default" "$remote_default"; do
    [[ "$(field "$table" api 3 || echo missing)" == "127.0.0.1:8000->8000" ]] || api_ok=false
done
check "(f) La API sigue publicando solo 127.0.0.1:8000 (ambos modos)" "$(yesno "$api_ok")"

# (g) local mode starts exactly the five services of the constitution
expected_five="api consumer kafka postgres producer"
started_local="$(printf '%s\n' "$local_default" | awk -F'|' '{ print $1 }' | sort | tr '\n' ' ' | sed 's/ $//')"
check "(g) El modo local sigue arrancando exactamente los cinco servicios obligatorios" \
    "$(yesno "$([[ "$started_local" == "$expected_five" ]] && echo true || echo false)")"

{
    echo "# Exposición de puertos en los dos modos (Y1 e Y2, spec 016)"
    echo
    bash .claude/skills/verify-stack/scripts/evidence-header.sh
    echo "- Orden: \`bash tests/startup/check_exposure.sh\`"
    echo
    echo "Se consulta la configuración efectiva de Compose (\`config --format json\`), canalizada a un"
    echo "filtro que solo deja pasar servicio, perfiles, puertos y dependencias. La salida en crudo"
    echo "no se muestra ni se guarda porque contiene las contraseñas de \`.env\`."
    echo
    echo "De cada modo se miran dos vistas, porque \`docker compose config\` **omite** los servicios"
    echo "cuyo perfil no está activo: la vista **por omisión** es lo que arranca \`docker compose up\`,"
    echo "y la vista **con todos los perfiles** sirve para inspeccionar los servicios con perfil."
    echo
    for view in "local por omisión" "local con todos los perfiles" "remoto por omisión" "remoto con todos los perfiles"; do
        case "$view" in
            "local por omisión") table="$local_default"; command_line="docker compose -f compose.yaml" ;;
            "local con todos los perfiles") table="$local_all"; command_line="docker compose -f compose.yaml ${profiles[*]}" ;;
            "remoto por omisión") table="$remote_default"; command_line="docker compose -f compose.yaml -f compose.remote-db.yaml" ;;
            *) table="$remote_all"; command_line="docker compose -f compose.yaml -f compose.remote-db.yaml ${profiles[*]}" ;;
        esac
        echo "## Modo $view"
        echo
        echo "\`$command_line config\`"
        echo
        echo "| Servicio | Perfiles | Puertos publicados | Depende de |"
        echo "|---|---|---|---|"
        printf '%s\n' "$table" | awk -F'|' '{
            for (i = 2; i <= 4; i++) if ($i == "") $i = "-"
            printf "| %s | %s | %s | %s |\n", $1, $2, $3, $4 }'
        echo
    done
    echo "## Comprobaciones"
    echo
    echo "| Comprobación | Resultado |"
    echo "|---|---|"
    printf '%s\n' "${report[@]}"
    echo
    if (( failures == 0 )); then
        echo "Resultado: SUPERADA. Las ${#report[@]} comprobaciones pasan."
    else
        echo "Resultado: FALLIDA. Fallan $failures de ${#report[@]} comprobaciones."
    fi
} > "$output"

echo "written $output"
if (( failures > 0 )); then
    echo "fallan $failures comprobaciones" >&2
    exit 1
fi
