"""Cost benchmark of the dashboard queries (spec 017, research.md R10, quickstart Q16; extended in spec 018).

    docker compose -f compose.yaml -f compose.dev.yaml run --rm tests \
        python -m tests.benchmark.dashboard_benchmark [--sizes 10000 100000 1000000]

Same method as tests/benchmark/index_benchmark.py (spec 008): a disposable schema
"bench" in the LOCAL database, the median of 5 EXPLAIN (ANALYZE, BUFFERS, FORMAT
JSON) runs after one warm-up run, and "bench" dropped at the end, also on failure.

bench.event_current, event_version, extraction and quarantine are created with
CREATE TABLE ... (LIKE core.<t> INCLUDING ALL), so they carry the indexes that
exist today: the "without new index" measurement is the current state of the model.
The 22 queries of db/queries/dashboard.sql are rewritten from core.<t> to bench.<t>
for those four tables only; dim_country and dim_date are read from core.
phenomenon-summary is measured twice: with the default session (no dash.* variables)
and with PARAM_VARIANTS (dash.window_hours=720, dash.min_mag=4, one country taken from
the loaded data), set with set_config(..., false) on the connection.

Index rule, fixed before measuring: a query is a candidate when, at the largest size,
its plan has a Seq Scan on a table of more than 100 000 rows AND it takes more than
50 ms. An index is kept when a candidate query is at least KEEP_RATIO (2.0) times
faster with it; otherwise the measurement is documented and the index is not created.

Never run it against the cloud database: the host is checked and the run is refused
unless it is a local one.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import psycopg

from tests.benchmark.index_benchmark import (
    KEEP_RATIO,
    RUNS,
    conninfo,
    decimal,
    environment,
    integer,
    plan_nodes,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
QUERIES_FILE = REPO_ROOT / "db" / "queries" / "dashboard.sql"
EVIDENCE_DIR = REPO_ROOT / "docs" / "evidence" / "018"   # the 017 evidence is not overwritten
SCHEMA = "bench"
SIZES = (10_000, 100_000, 1_000_000)
TABLES = ("event_current", "event_version", "extraction", "quarantine")
SEQ_SCAN_ROWS = 100_000   # candidate rule: Seq Scan on a table of more than this many rows
SLOW_MS = 50.0            # candidate rule: and slower than this at the largest size
EXPECTED_QUERIES = 22
# Extra measurements: "<query>@<label>" runs <query> with these dash.* session variables.
# A None value is replaced at run time by the country with most events in bench.event_current.
PARAM_VARIANTS = {
    "phenomenon-summary@720h-m4-country": (
        "phenomenon-summary",
        {"dash.window_hours": "720", "dash.min_mag": "4", "dash.country": None},
    ),
}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "postgres"}


@dataclass(frozen=True)
class Candidate:
    key: str
    table: str
    ddl: str
    name: str


CANDIDATES = (
    Candidate(
        "extraction_source_purpose_requested",
        "extraction",
        "CREATE INDEX ix_bench_extraction_spr ON bench.extraction (source, purpose, requested_at)",
        "ix_bench_extraction_spr",
    ),
    # Added after the first run: the source-* queries scan event_current by design (their
    # baseline is the whole earlier feed), so the rule makes them candidates too.
    Candidate(
        "event_current_source_event_time",
        "event_current",
        "CREATE INDEX ix_bench_event_current_set ON bench.event_current (source, event_time)",
        "ix_bench_event_current_set",
    ),
    Candidate(
        "quarantine_quarantined_at",
        "quarantine",
        "CREATE INDEX ix_bench_quarantine_at ON bench.quarantine (quarantined_at)",
        "ix_bench_quarantine_at",
    ),
)


@dataclass
class Measurement:
    size: int
    query: str
    index: str | None          # None = only the indexes that exist today
    median_ms: float
    runs_ms: list[float]
    shared_hit: int            # shared hit / read blocks of the top plan node, median run
    shared_read: int
    plan_nodes: list[str] = field(default_factory=list)
    seq_scans: list[dict] = field(default_factory=list)   # [{"table": ..., "rows": table rows}]
    index_bytes: int | None = None


def refuse_remote() -> None:
    host = os.environ.get("PGHOST", "")
    extra = {h.strip() for h in os.environ.get("BENCH_LOCAL_HOSTS", "").split(",") if h.strip()}
    if host not in LOCAL_HOSTS | extra:
        raise SystemExit(
            f"Refusing to run: PGHOST={host!r} is not a local database. "
            "The benchmark fills a million rows and must never touch the cloud."
        )


def load_queries() -> dict[str, str]:
    """Split dashboard.sql on its '-- name:' markers and rewrite the four filled tables."""
    text = QUERIES_FILE.read_text(encoding="utf-8")
    pattern = re.compile(r"\bcore\.(" + "|".join(TABLES) + r")\b")
    queries: dict[str, str] = {}
    for part in re.split(r"^-- name: ", text, flags=re.MULTILINE)[1:]:
        name, _, body = part.partition("\n")
        statement = body.rsplit(";", 1)[0].strip()   # drops the trailing section comments
        queries[name.strip()] = pattern.sub(rf"{SCHEMA}.\1", statement)
    if not queries:
        raise SystemExit(f"No '-- name:' queries found in {QUERIES_FILE}")
    if len(queries) != EXPECTED_QUERIES:
        raise SystemExit(f"Expected {EXPECTED_QUERIES} queries in {QUERIES_FILE}, found {len(queries)}")
    for variant, (base, _) in PARAM_VARIANTS.items():
        queries[variant] = queries[base]
    return queries


def tables_of(sql: str) -> set[str]:
    return {t for t in TABLES if f"{SCHEMA}.{t}" in sql}


def create_schema(conn: psycopg.Connection) -> None:
    conn.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
    conn.execute(f"CREATE SCHEMA {SCHEMA}")
    for table in TABLES:
        conn.execute(f"CREATE TABLE {SCHEMA}.{table} (LIKE core.{table} INCLUDING ALL)")


def load(conn: psycopg.Connection, size: int) -> dict[str, int]:
    """Fill bench for `size` events; returns the row count of each table.

    One event and one feed request per minute, the last ones at the anchor instant
    (now() when the load starts), so the "last 24 hours" style windows have data.
    The proportions are the ones of data-model.md ("Medición de coste"); the ones
    the plan does not give are marked as assumptions in the report.
    """
    anchor = conn.execute("SELECT now()").fetchone()[0].isoformat()
    n = int(size)
    conn.execute(f"TRUNCATE {', '.join(f'{SCHEMA}.{t}' for t in TABLES)} RESTART IDENTITY")
    conn.execute("SELECT setseed(0.42)")
    # Events: uniform in time, oldest 70 % from the catalog and the rest from the feed;
    # 2 % without magnitude, 1 % without depth, 40 % at the default 10 km, 30 % without
    # country, 3 % synthetic (half by the event_id prefix, half by the quality flag).
    # Magnitudes follow Gutenberg-Richter with b = 1 from M1, capped at M8.
    conn.execute(
        f"""
        INSERT INTO {SCHEMA}.event_current
            (event_id, source, event_time, updated_at, magnitude, mag_type, longitude, latitude,
             depth_km, place, country_id, quality_flags, first_ingested_at, ingested_at)
        SELECT CASE WHEN r.syn < 0.015 THEN 'synthetic-' || g ELSE 'bench' || g END,
               CASE WHEN g <= {n} * 0.7 THEN 'usgs_catalog' ELSE 'usgs_feed' END,
               t.at,
               t.ingested,
               CASE WHEN r.null_mag < 0.02 THEN NULL
                    ELSE round(least(8.0, 1.0 - log(1.0 - r.mag))::numeric, 2)::double precision END,
               'ml',
               -180 + r.lon * 360,
               -90 + r.lat * 180,
               CASE WHEN r.null_depth < 0.01 THEN NULL
                    WHEN r.ten_km < 0.4 THEN 10.0
                    ELSE round((r.depth ^ 3 * 700)::numeric, 2)::double precision END,
               NULL,
               CASE WHEN r.country < 0.3 THEN NULL
                    ELSE c.countries[1 + floor(r.country_pick * cardinality(c.countries))::int] END,
               CASE WHEN r.flag < 0.015 AND r.syn >= 0.015 THEN ARRAY['synthetic'] ELSE '{{}}'::text[] END,
               t.ingested,
               t.ingested
        FROM generate_series(1, {n}) AS g
        CROSS JOIN LATERAL (
            SELECT random() AS syn, random() AS mag, random() AS null_mag, random() AS lon,
                   random() AS lat, random() AS null_depth, random() AS ten_km, random() AS depth,
                   random() AS country, random() AS country_pick, random() AS flag, random() AS lag
        ) AS r
        CROSS JOIN LATERAL (
            SELECT timestamptz '{anchor}' - ({n} - g) * interval '1 minute' AS at
        ) AS base
        CROSS JOIN LATERAL (
            SELECT base.at AS at,
                   least(timestamptz '{anchor}',
                         CASE WHEN g <= {n} * 0.7 THEN base.at + interval '1 day'
                              ELSE base.at + (60 + r.lag * 480) * interval '1 second' END) AS ingested
        ) AS t
        CROSS JOIN (SELECT array_agg(country_id ORDER BY country_id) AS countries FROM core.dim_country) AS c
        """
    )
    # One version per event plus a revision for about 2 % of them.
    conn.execute(
        f"""
        INSERT INTO {SCHEMA}.event_version
            (event_id, updated_at, source, event_time, magnitude, mag_type, depth_km,
             longitude, latitude, payload, kafka_topic, kafka_partition, kafka_offset)
        SELECT e.event_id, v.updated_at, e.source, e.event_time, e.magnitude, e.mag_type, e.depth_km,
               e.longitude, e.latitude,
               jsonb_build_object('type', 'Feature', 'id', e.event_id,
                                  'properties', jsonb_build_object('mag', e.magnitude, 'time', e.event_time,
                                                                   'updated', v.updated_at, 'type', 'earthquake'),
                                  'geometry', jsonb_build_object('type', 'Point',
                                      'coordinates', jsonb_build_array(e.longitude, e.latitude, e.depth_km))),
               'earthquakes.live', 0, row_number() OVER (ORDER BY e.event_time, v.updated_at)
        FROM {SCHEMA}.event_current e
        CROSS JOIN LATERAL (
            SELECT e.updated_at AS updated_at
            UNION ALL
            SELECT e.updated_at - interval '4 minutes' WHERE (hashtext(e.event_id) & 2147483647) % 50 = 0
        ) AS v
        """
    )
    # One request per minute ending at the anchor. 0.5 % catalog requests; outcomes
    # 88 % ok, 10 % not_modified, 1.5 % http_error, 0.3 % timeout, 0.2 % invalid_json;
    # attempt_count 1 (98 %), 2 (1.5 %) or 3 (0.5 %).
    conn.execute(
        f"""
        INSERT INTO {SCHEMA}.extraction
            (source, purpose, request_url, requested_at, duration_ms, attempt_count, http_status, outcome)
        SELECT CASE WHEN r.kind < 0.005 THEN 'usgs_catalog' ELSE 'usgs_feed' END,
               CASE WHEN r.kind < 0.005 THEN 'gap_recovery' ELSE 'live' END,
               'https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson',
               timestamptz '{anchor}' - ({n} - g) * interval '1 minute',
               CASE WHEN r.outcome >= 0.998 THEN 100 WHEN r.outcome >= 0.995 THEN 30000
                    ELSE (200 + r.duration * 1300)::int END,
               CASE WHEN r.attempts < 0.98 THEN 1 WHEN r.attempts < 0.995 THEN 2 ELSE 3 END,
               CASE WHEN r.outcome < 0.88 THEN 200 WHEN r.outcome < 0.98 THEN 304
                    WHEN r.outcome < 0.995 THEN 503 ELSE NULL END,
               CASE WHEN r.outcome < 0.88 THEN 'ok' WHEN r.outcome < 0.98 THEN 'not_modified'
                    WHEN r.outcome < 0.995 THEN 'http_error' WHEN r.outcome < 0.998 THEN 'timeout'
                    ELSE 'invalid_json' END
        FROM generate_series(1, {n}) AS g
        CROSS JOIN LATERAL (
            SELECT random() AS kind, random() AS outcome, random() AS duration, random() AS attempts
        ) AS r
        """
    )
    # N / 1000 quarantined messages spread over the same period.
    quarantined = max(1, n // 1000)
    conn.execute(
        f"""
        INSERT INTO {SCHEMA}.quarantine
            (kafka_topic, kafka_partition, kafka_offset, event_id, reason_codes, reason_detail,
             raw_text, quarantined_at)
        SELECT 'earthquakes.live', 0, g, 'bench-q' || g, ARRAY['invalid_json'], 'synthetic benchmark row',
               'not json', timestamptz '{anchor}' - ({quarantined} - g) * ({n}::numeric / {quarantined}) * interval '1 minute'
        FROM generate_series(1, {quarantined}) AS g
        """
    )
    for table in TABLES:
        conn.execute(f"VACUUM (ANALYZE) {SCHEMA}.{table}")
    return {t: conn.execute(f"SELECT count(*) FROM {SCHEMA}.{t}").fetchone()[0] for t in TABLES}


def storage(conn: psycopg.Connection) -> dict[str, dict]:
    """Size of each bench table (with its indexes and TOAST) and of each index."""
    out: dict[str, dict] = {}
    for table in TABLES:
        total, heap = conn.execute(
            f"SELECT pg_total_relation_size('{SCHEMA}.{table}'), pg_relation_size('{SCHEMA}.{table}')"
        ).fetchone()
        indexes = conn.execute(
            "SELECT indexname, pg_relation_size(format('%%I.%%I', schemaname, indexname)::regclass) "
            "FROM pg_indexes WHERE schemaname = %s AND tablename = %s ORDER BY indexname",
            (SCHEMA, table),
        ).fetchall()
        out[table] = {"total_bytes": total, "heap_bytes": heap, "indexes": {name: size for name, size in indexes}}
    return out


def seq_scans(node: dict, rows: dict[str, int]) -> list[dict]:
    found = []
    if node["Node Type"] in ("Seq Scan", "Parallel Seq Scan") and node.get("Relation Name") in rows:
        found.append({"table": node["Relation Name"], "rows": rows[node["Relation Name"]]})
    for child in node.get("Plans", []):
        found.extend(seq_scans(child, rows))
    return found


def measure(conn: psycopg.Connection, sql: str, rows: dict[str, int]):
    """Median of RUNS EXPLAIN (ANALYZE, BUFFERS) runs after one warm-up (as in the 008)."""
    explain = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql
    conn.execute(explain)  # warm-up
    runs = []
    for _ in range(RUNS):
        (plan_json,) = conn.execute(explain).fetchone()
        result = plan_json[0] if isinstance(plan_json, list) else json.loads(plan_json)[0]
        top = result["Plan"]
        runs.append(
            (
                float(result["Execution Time"]),
                int(top.get("Shared Hit Blocks", 0)),
                int(top.get("Shared Read Blocks", 0)),
                plan_nodes(top),
                seq_scans(top, rows),
            )
        )
    times = [run[0] for run in runs]
    median = statistics.median(times)
    closest = min(runs, key=lambda run: abs(run[0] - median))
    return median, times, closest[1], closest[2], closest[3], closest[4]


def run_size(conn: psycopg.Connection, size: int, queries: dict[str, str]) -> tuple[list[Measurement], dict]:
    started = time.monotonic()
    rows = load(conn, size)
    print(f"[{size:>9,}] loaded in {time.monotonic() - started:.1f} s; rows {rows}", flush=True)
    results: list[Measurement] = []
    country = conn.execute(
        f"SELECT country_id FROM {SCHEMA}.event_current WHERE country_id IS NOT NULL "
        "GROUP BY country_id ORDER BY count(*) DESC, country_id LIMIT 1"
    ).fetchone()[0]

    def set_params(name: str) -> None:
        # Session-level (is_local = false) so the value survives each autocommit statement.
        settings = PARAM_VARIANTS[name][1] if name in PARAM_VARIANTS else {}
        for key in ("dash.window_hours", "dash.min_mag", "dash.country"):
            value = settings.get(key, "") if name in PARAM_VARIANTS else ""
            conn.execute("SELECT set_config(%s, %s, false)", (key, country if key in settings and value is None else value))

    def run_all(index: str | None, only_tables: set[str] | None, index_bytes: int | None = None) -> None:
        for name, sql in queries.items():
            if only_tables is not None and not (tables_of(sql) & only_tables):
                continue
            set_params(name)
            median, times, hit, read, nodes, scans = measure(conn, sql, rows)
            set_params("")
            results.append(Measurement(size, name, index, median, times, hit, read, nodes, scans, index_bytes))
            print(
                f"[{size:>9,}] {name:<30} {index or 'current indexes':<38} {median:10.3f} ms  "
                f"hit {hit:>8} read {read:>8}",
                flush=True,
            )

    run_all(None, None)
    sizes = storage(conn)
    for candidate in CANDIDATES:
        conn.execute(candidate.ddl)
        conn.execute(f"ANALYZE {SCHEMA}.{candidate.table}")
        index_bytes = conn.execute(f"SELECT pg_relation_size('{SCHEMA}.{candidate.name}')").fetchone()[0]
        run_all(candidate.key, {candidate.table}, index_bytes)
        conn.execute(f"DROP INDEX {SCHEMA}.{candidate.name}")
    return results, {"rows": rows, "storage": sizes}


def decisions(results: list[Measurement], queries: dict[str, str]) -> dict:
    largest = max(m.size for m in results)
    by_key = {(m.size, m.query, m.index): m for m in results}
    slow = []
    for name in queries:
        base = by_key[(largest, name, None)]
        big = [s for s in base.seq_scans if s["rows"] > SEQ_SCAN_ROWS]
        slow.append(
            {
                "query": name,
                "median_ms": base.median_ms,
                "seq_scan_tables": sorted({s["table"] for s in big}),
                "candidate": bool(big) and base.median_ms > SLOW_MS,
            }
        )
    candidate_queries = {row["query"]: row for row in slow}
    verdicts = []
    for candidate in CANDIDATES:
        ratios = {}
        for name, sql in queries.items():
            if candidate.table not in tables_of(sql):
                continue
            base = by_key[(largest, name, None)]
            with_index = by_key[(largest, name, candidate.key)]
            ratios[name] = base.median_ms / with_index.median_ms if with_index.median_ms else float("inf")
        eligible = {
            name: ratio
            for name, ratio in ratios.items()
            if candidate_queries[name]["candidate"] and candidate.table in candidate_queries[name]["seq_scan_tables"]
        }
        if not eligible:
            verdict, reason = "descartar", "ninguna consulta cumple la regla de candidata (Seq Scan sobre más de 100.000 filas y más de 50 ms)"
        else:
            best = max(eligible.values())
            if best >= KEEP_RATIO:
                verdict, reason = "conservar", f"la mejor consulta candidata es ×{decimal(best, 1)} más rápida (umbral ×{KEEP_RATIO:g})"
            else:
                verdict, reason = "descartar", f"la mejor consulta candidata solo es ×{decimal(best, 1)} más rápida (umbral ×{KEEP_RATIO:g})"
        verdicts.append(
            {
                "index": candidate.key,
                "ddl": candidate.ddl,
                "ratios": ratios,
                "eligible_queries": sorted(eligible),
                "verdict": verdict,
                "reason": reason,
            }
        )
    return {"largest_size": largest, "slow_queries": slow, "indexes": verdicts}


def mib(value: int) -> str:
    return f"{decimal(value / 1_048_576, 2)} MiB"


def markdown(env: dict[str, str], meta: dict[int, dict], results: list[Measurement], verdict: dict,
             queries: dict[str, str]) -> str:
    largest = verdict["largest_size"]
    lines = [
        "# Medición del coste de las consultas del cuadro de mando (Q16)",
        "",
        f"- Fecha (UTC): {env['date_utc']}",
        f"- Servidor: {env['postgres']}; shared_buffers {env['shared_buffers']}, work_mem {env['work_mem']}",
        f"- Cliente: {env['client']}; {env['cpus']} CPU y {env['memory']} visibles en el contenedor",
    ]
    if env["host_note"]:
        lines.append(f"- Equipo: {env['host_note']}")
    lines += [
        "- Orden: `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests python -m tests.benchmark.dashboard_benchmark`",
        "- Base: la **local**; el banco rechaza cualquier otro servidor y no toca la nube.",
        "",
        "## Procedimiento",
        "",
        "1. Se crea el esquema desechable `bench` con `CREATE TABLE bench.<t> (LIKE core.<t> INCLUDING ALL)` para "
        "`event_current`, `event_version`, `extraction` y `quarantine`; así hereda los índices que existen hoy y "
        "«sin índice nuevo» es el estado actual del modelo.",
        "2. Las 22 consultas de `db/queries/dashboard.sql` se reescriben de `core.<tabla>` a `bench.<tabla>` solo para "
        "esas cuatro tablas; `dim_country` y `dim_date` se leen de `core`.",
        "3. Para cada tamaño (" + ", ".join(integer(s) for s in sorted(meta)) + " eventos) se cargan datos sintéticos "
        "generados en SQL, con el último dato en el instante de arranque de la carga: un evento y una consulta del "
        "feed por minuto; el 70 % más antiguo de los eventos del catálogo y el resto del feed; un 2 % sin magnitud "
        "(Gutenberg-Richter con b = 1 desde M1, tope en M8), un 1 % sin profundidad y un 40 % con profundidad de 10 km; "
        "un 30 % sin país; un 3 % sintéticos (mitad por el prefijo del identificador y mitad por la marca de calidad); "
        "`first_ingested_at` de 1 a 9 minutos tras el evento en los del feed y un día tras el evento en los del catálogo; "
        "una versión por evento más una revisión para el 2 %; `extraction` con un 0,5 % de peticiones de catálogo, "
        "88 % `ok`, 10 % `not_modified`, 1,5 % `http_error`, 0,3 % `timeout` y 0,2 % `invalid_json`, y "
        "`attempt_count` 1 (98 %), 2 (1,5 %) o 3 (0,5 %); `quarantine` con N / 1.000 filas repartidas en el periodo. "
        "Las proporciones de origen, de resultados y de intentos no vienen fijadas por el modelo de datos y son una "
        "suposición de este banco. Después, `VACUUM (ANALYZE)`.",
        f"4. Cada consulta se ejecuta con `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`: un calentamiento y {RUNS} "
        "medidas; se anota la mediana del tiempo y los búferes compartidos `hit` (en caché) y `read` (leídos) del nodo "
        "superior de la ejecución mediana. El tamaño de cada tabla (con sus índices) y de cada índice sale de "
        "`pg_total_relation_size` y `pg_relation_size`.",
        "5. Primero con los índices actuales; después se crea cada candidato "
        "(`extraction (source, purpose, requested_at)` y `quarantine (quarantined_at)`), se analiza la tabla, se miden "
        "las consultas que leen esa tabla y se elimina.",
        f"6. Regla fijada antes de medir (research R10): una consulta es candidata si con el tamaño mayor su plan tiene "
        f"`Seq Scan` sobre una tabla de más de {integer(SEQ_SCAN_ROWS)} filas y tarda más de {integer(int(SLOW_MS))} ms; "
        f"el índice se conserva si es al menos {KEEP_RATIO:g} veces más rápida con él.",
        "7. El esquema `bench` se elimina al terminar, también si la medición falla.",
        "",
        f"## Consultas candidatas con {integer(largest)} eventos",
        "",
        "| Consulta | Mediana (ms) | Seq Scan sobre más de 100.000 filas | Candidata |",
        "|---|---:|---|---|",
    ]
    for row in verdict["slow_queries"]:
        scans = ", ".join(f"`{t}`" for t in row["seq_scan_tables"]) or "—"
        lines.append(f"| `{row['query']}` | {decimal(row['median_ms'], 3)} | {scans} | {'sí' if row['candidate'] else 'no'} |")
    lines += [
        "",
        f"## Decisión de índices con {integer(largest)} eventos",
        "",
        "| Índice | Consultas | Sin índice / con índice | Decisión |",
        "|---|---|---|---|",
    ]
    for row in verdict["indexes"]:
        ratios = "; ".join(f"`{q}` ×{decimal(r, 1)}" for q, r in row["ratios"].items()) or "—"
        lines.append(f"| `{row['index']}` | {', '.join(f'`{q}`' for q in row['ratios'])} | {ratios} | {row['verdict']}: {row['reason']} |")
    lines += ["", "## Tamaño de tablas e índices", ""]
    for size in sorted(meta):
        lines += [
            f"### {integer(size)} eventos",
            "",
            "| Tabla | Filas | Tabla con índices y TOAST | Solo la tabla | Índices |",
            "|---|---:|---:|---:|---|",
        ]
        for table in TABLES:
            info = meta[size]["storage"][table]
            indexes = "; ".join(f"`{n}` {mib(b)}" for n, b in info["indexes"].items()) or "—"
            lines.append(
                f"| `{table}` | {integer(meta[size]['rows'][table])} | {mib(info['total_bytes'])} | {mib(info['heap_bytes'])} | {indexes} |"
            )
        lines.append("")
    lines += ["## Mediciones", ""]
    for name, sql in queries.items():
        lines += [
            f"### `{name}`",
            "",
            "| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |",
            "|---:|---|---:|---:|---:|---:|---|",
        ]
        for m in (m for m in results if m.query == name):
            size = mib(m.index_bytes) if m.index_bytes is not None else "—"
            label = "índices actuales" if m.index is None else f"`{m.index}`"
            plan = " → ".join(dict.fromkeys(m.plan_nodes))
            lines.append(
                f"| {integer(m.size)} | {label} | {decimal(m.median_ms, 3)} | {integer(m.shared_hit)} | "
                f"{integer(m.shared_read)} | {size} | {plan} |"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sizes", type=int, nargs="+", default=list(SIZES))
    parser.add_argument("--output", type=Path, default=EVIDENCE_DIR / "dashboard-benchmark.md")
    args = parser.parse_args(argv)
    refuse_remote()
    queries = load_queries()
    print(f"{len(queries)} queries loaded from {QUERIES_FILE.name}", flush=True)
    meta: dict[int, dict] = {}
    results: list[Measurement] = []
    with psycopg.connect(conninfo(), autocommit=True) as conn:
        try:
            create_schema(conn)
            for size in args.sizes:
                measured, info = run_size(conn, size, queries)
                results.extend(measured)
                meta[size] = info
            env = environment(conn)
        finally:
            conn.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
            print(f"schema {SCHEMA} dropped", flush=True)

    verdict = decisions(results, queries)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(markdown(env, meta, results, verdict, queries), encoding="utf-8", newline="\n")
    args.output.with_suffix(".json").write_text(
        json.dumps(
            {
                "environment": env,
                "sizes": {str(size): info for size, info in meta.items()},
                "results": [asdict(m) for m in results],
                "decisions": verdict,
            },
            indent=2,
        ),
        encoding="utf-8",
        newline="\n",
    )
    print(f"written {args.output} and {args.output.with_suffix('.json').name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
