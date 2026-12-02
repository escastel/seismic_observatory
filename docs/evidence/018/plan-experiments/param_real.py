# Experiment D (spec 018 plan): the phenomenon queries parameterised with session settings (dash.*).
# 1) with NO setting they must give the 017 results (19/19 identical to the truth);
# 2) with filters they must match independent pandas counts over the same snapshot.
import datetime as dt
import json
import re
import tempfile

import pandas as pd
import pgserver
import psycopg

from common import load_queries, norm, report

SNAP = "/snap"
ref = open(f"{SNAP}/ref.txt").read().strip()
expected = json.load(open(f"{SNAP}/expected.json"))

# ------------------------------------------------------------------ the parameterised SQL (prototype)
P = """p AS (
    SELECT coalesce(nullif(current_setting('dash.window_hours', true), '')::integer, 24) AS hours,
           nullif(current_setting('dash.window_end', true), '')::timestamptz AS end_set,
           nullif(current_setting('dash.min_mag', true), '')::double precision AS min_mag,
           nullif(current_setting('dash.country', true), '') AS country,
           nullif(current_setting('dash.sel_start', true), '')::timestamptz AS sel_start,
           nullif(current_setting('dash.sel_end', true), '')::timestamptz AS sel_end,
           nullif(current_setting('dash.mag_lo', true), '')::double precision AS mag_lo,
           nullif(current_setting('dash.mag_hi', true), '')::double precision AS mag_hi
),
w AS (
    SELECT x.period_end - make_interval(hours => x.hours) AS period_start, x.period_end, x.hours
    FROM (SELECT p.hours,
                 coalesce(p.end_set, CASE WHEN p.hours = 24
                                          THEN date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
                                          ELSE date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' END) AS period_end
          FROM p) x
)"""
REAL = "NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))"
F_COUNTRY = "(p.country IS NULL OR (p.country = '__none__' AND ev.country_id IS NULL) OR ev.country_id = p.country)"
F_SEL = "(p.sel_start IS NULL OR (ev.event_time >= p.sel_start AND ev.event_time < p.sel_end))"
F_MINMAG = "(p.min_mag IS NULL OR ev.magnitude >= p.min_mag)"
F_INTERVAL = "((p.mag_lo IS NULL OR ev.magnitude >= p.mag_lo) AND (p.mag_hi IS NULL OR ev.magnitude < p.mag_hi))"
IN_WINDOW = "ev.event_time >= w.period_start AND ev.event_time < w.period_end"


def ev(*filters, extra=""):
    parts = [IN_WINDOW, REAL] + list(filters)
    return f"ev_f AS (SELECT ev.* FROM core.event_current ev CROSS JOIN w CROSS JOIN p WHERE {' AND '.join(parts)}{extra})"


BLOCKS = {}
BLOCKS["phenomenon-summary"] = f"""WITH {P},
e AS (
    SELECT ev.*, ({F_MINMAG} AND {F_INTERVAL}) AS mag_ok
    FROM core.event_current ev CROSS JOIN w CROSS JOIN p
    WHERE {IN_WINDOW} AND {REAL} AND {F_COUNTRY} AND {F_SEL}
)
SELECT w.period_start, w.period_end,
       count(e.event_id) FILTER (WHERE e.mag_ok) AS events,
       count(e.event_id) FILTER (WHERE e.mag_ok AND e.magnitude >= 4) AS events_m4,
       count(e.event_id) FILTER (WHERE e.magnitude IS NULL) AS magnitude_null,
       count(e.event_id) FILTER (WHERE e.mag_ok AND e.depth_km IS NULL) AS depth_null,
       count(e.event_id) FILTER (WHERE e.mag_ok AND e.country_id IS NULL) AS no_country,
       round(100.0 * count(e.event_id) FILTER (WHERE e.mag_ok AND e.country_id IS NULL)
             / nullif(count(e.event_id) FILTER (WHERE e.mag_ok), 0), 2) AS no_country_pct,
       max(e.magnitude) FILTER (WHERE e.mag_ok) AS max_magnitude,
       coalesce(replace(to_char(max(e.magnitude) FILTER (WHERE e.mag_ok), 'FM990.0'), '.', ','), 'ND') AS max_magnitude_display
FROM w LEFT JOIN e ON true
GROUP BY w.period_start, w.period_end;"""

BLOCKS["phenomenon-vs-2025"] = f"""WITH {P},
recent AS (
    SELECT count(*) AS n FROM core.event_current ev CROSS JOIN w CROSS JOIN p
    WHERE {IN_WINDOW} AND ev.magnitude >= 4 AND {REAL} AND {F_COUNTRY} AND {F_SEL} AND {F_MINMAG} AND {F_INTERVAL}
),
baseline AS (
    SELECT count(*) AS n FROM core.event_current ev CROSS JOIN p
    WHERE ev.event_time >= timestamptz '2025-01-01 00:00:00+00' AND ev.event_time < timestamptz '2026-01-01 00:00:00+00'
      AND ev.magnitude >= 4 AND {REAL} AND {F_COUNTRY} AND {F_MINMAG} AND {F_INTERVAL}
)
SELECT w.period_start AS recent_start, w.period_end AS recent_end, recent.n AS recent_m4,
       2025 AS baseline_year, baseline.n AS baseline_events, 365 AS baseline_days,
       round(baseline.n / 365.0, 2) AS daily_mean,
       CASE WHEN p.sel_start IS NOT NULL OR baseline.n = 0 THEN NULL
            ELSE round((recent.n / (w.hours / 24.0)) / (baseline.n / 365.0), 2) END AS ratio,
       CASE WHEN p.sel_start IS NOT NULL THEN 'no disponible'
            WHEN baseline.n = 0 THEN 'ND'
            ELSE replace(to_char(round((recent.n / (w.hours / 24.0)) / (baseline.n / 365.0), 2), 'FM9999990.00'), '.', ',') END AS ratio_display,
       'Magnitud ≥ 4 en los dos periodos; solo terremotos; sin sintéticos; '
         || CASE WHEN p.country IS NULL THEN 'todo el mundo' WHEN p.country = '__none__' THEN 'sin país asignado'
                 ELSE 'país ' || p.country END AS filters_display
FROM w CROSS JOIN p CROSS JOIN recent CROSS JOIN baseline;"""

BLOCKS["phenomenon-hourly"] = f"""WITH {P},
h AS (
    SELECT gs AS window_start, gs + interval '1 hour' AS window_end
    FROM w, generate_series(w.period_start, w.period_end - interval '1 hour', interval '1 hour') AS gs
),
{ev(F_COUNTRY, F_MINMAG, F_INTERVAL)}
SELECT h.window_start, h.window_end, count(ev_f.event_id) AS events
FROM h LEFT JOIN ev_f ON ev_f.event_time >= h.window_start AND ev_f.event_time < h.window_end
GROUP BY h.window_start, h.window_end
ORDER BY h.window_start;"""

BLOCKS["phenomenon-daily"] = f"""WITH {P},
d AS (
    SELECT gs AS day_start, gs + interval '1 day' AS day_end
    FROM w, generate_series(w.period_start, w.period_end - interval '1 day', interval '1 day') AS gs
),
{ev(F_COUNTRY, F_MINMAG, F_INTERVAL)}
SELECT d.day_start, d.day_end, count(ev_f.event_id) AS events
FROM d LEFT JOIN ev_f ON ev_f.event_time >= d.day_start AND ev_f.event_time < d.day_end
GROUP BY d.day_start, d.day_end
ORDER BY d.day_start;"""

BLOCKS["phenomenon-by-country"] = f"""WITH {P},
{ev(F_SEL, F_MINMAG, F_INTERVAL)},
counts AS (SELECT ev_f.country_id, count(*) AS events FROM ev_f GROUP BY ev_f.country_id),
ranked AS (
    SELECT c.country_id, c.events, row_number() OVER (ORDER BY c.events DESC, c.country_id) AS rn
    FROM counts c WHERE c.country_id IS NOT NULL
),
labelled AS (
    SELECT coalesce(d.name_es, r.country_id) AS country, r.events, false AS is_no_country, false AS is_other
    FROM ranked r LEFT JOIN core.dim_country d ON d.country_id = r.country_id WHERE r.rn <= 10
    UNION ALL
    SELECT 'Otros países', sum(r.events)::bigint, false, true FROM ranked r WHERE r.rn > 10 HAVING count(*) > 0
    UNION ALL
    SELECT 'Sin país asignado', coalesce((SELECT c.events FROM counts c WHERE c.country_id IS NULL), 0), true, false
)
SELECT row_number() OVER (ORDER BY l.is_other, l.events DESC, l.country) AS sort_order,
       l.country, l.events, l.is_no_country, l.is_other
FROM labelled l ORDER BY sort_order;"""

BLOCKS["phenomenon-magnitude-bins"] = f"""WITH {P},
{ev(F_COUNTRY, F_SEL, F_MINMAG, extra=" AND ev.magnitude IS NOT NULL")},
b AS (SELECT floor(ev_f.magnitude * 2) / 2 AS bin_from FROM ev_f)
SELECT b.bin_from, b.bin_from + 0.5 AS bin_to,
       replace(to_char(b.bin_from, 'FM990.0'), '.', ',') || '–' || replace(to_char(b.bin_from + 0.5, 'FM990.0'), '.', ',') AS bin_display,
       count(*) AS events
FROM b GROUP BY b.bin_from ORDER BY b.bin_from;"""

queries = load_queries()
pass  # real file under test, no prototype override

# ------------------------------------------------------------------ server + data
srv = pgserver.get_server(tempfile.mkdtemp(prefix="pgdata_"))
conn = psycopg.connect(srv.get_uri(), autocommit=True)
conn.execute("""
CREATE SCHEMA core;
CREATE TABLE core.event_current (event_id text, source text, event_time timestamptz, magnitude double precision,
  mag_type text, depth_km double precision, country_id text, quality_flags text[], first_ingested_at timestamptz);
CREATE TABLE core.event_version (event_id text);
CREATE TABLE core.extraction (extraction_id bigint, source text, purpose text, requested_at timestamptz, outcome text,
  duration_ms integer, attempt_count smallint, window_start timestamptz, window_end timestamptz);
CREATE TABLE core.quarantine (is_synthetic boolean, quarantined_at timestamptz);
CREATE TABLE core.dim_country (country_id text, name_es text);
CREATE SCHEMA snap;""")
for tbl in ("event_current", "event_version", "extraction", "quarantine", "dim_country"):
    with open(f"{SNAP}/{tbl}.csv", "rb") as fh, conn.cursor().copy(f"COPY core.{tbl} FROM STDIN WITH CSV HEADER") as cp:
        cp.write(fh.read())
conn.execute(f"CREATE FUNCTION snap.now() RETURNS timestamptz LANGUAGE sql STABLE AS $$ SELECT timestamptz '{ref}' $$")
conn.execute("SET search_path = snap, pg_catalog")


def run(name):
    cur = conn.execute(queries[name])
    cols = [c.name for c in cur.description]
    return [{c: norm(v) for c, v in zip(cols, r)} for r in cur.fetchall()]


# ------------------------------------------------------------------ 1) defaults == 017
actual, errors = {}, {}
for name in expected:
    try:
        actual[name] = run(name)
    except Exception as exc:  # noqa: BLE001
        errors[name] = exc
print("== 1) no setting: parameterised file vs 017 truth")
report(expected, actual, errors)

# ------------------------------------------------------------------ 2) filters vs pandas
ec = pd.read_csv(f"{SNAP}/event_current.csv")
ec["event_time"] = pd.to_datetime(ec["event_time"], utc=True, format="ISO8601")
REF = pd.Timestamp(ref)


def setting(**kw):
    for k in ("window_hours", "window_end", "min_mag", "country", "sel_start", "sel_end", "mag_lo", "mag_hi"):
        conn.execute("SELECT set_config(%s, %s, false)", (f"dash.{k}", "" if kw.get(k) is None else str(kw[k])))


def expect(hours=24, end=None, min_mag=None, country=None, sel=None, mag_lo=None, mag_hi=None, skip=()):
    end = end if end is not None else (REF.floor("h") if hours == 24 else REF.floor("D"))
    start = end - pd.Timedelta(hours=hours)
    d = ec[(ec.event_time >= start) & (ec.event_time < end)]
    if "country" not in skip and country is not None:
        d = d[d.country_id.isna()] if country == "__none__" else d[d.country_id == country]
    if "sel" not in skip and sel is not None:
        d = d[(d.event_time >= sel[0]) & (d.event_time < sel[1])]
    if "mag" not in skip:
        if min_mag is not None:
            d = d[d.magnitude >= min_mag]
        if mag_lo is not None:
            d = d[d.magnitude >= mag_lo]
        if mag_hi is not None:
            d = d[d.magnitude < mag_hi]
    return d


top_country = ec[ec.event_time >= REF - pd.Timedelta(days=30)].country_id.value_counts().index[0]
hour_sel = (REF.floor("h") - pd.Timedelta(hours=5), REF.floor("h") - pd.Timedelta(hours=4))
CASES = [
    dict(hours=24), dict(hours=168), dict(hours=720), dict(hours=720, min_mag=4), dict(hours=168, min_mag=2.5),
    dict(hours=168, country=top_country), dict(hours=168, country="__none__"),
    dict(hours=168, mag_lo=1.0, mag_hi=2.0), dict(hours=720, mag_lo=4.0, mag_hi=4.5),
    dict(hours=24, sel=hour_sel), dict(hours=168, country=top_country, min_mag=2.5, mag_lo=3.0, mag_hi=5.0),
    dict(hours=168, end=pd.Timestamp("2026-11-20", tz="UTC")), dict(hours=720, end=pd.Timestamp("2026-06-01", tz="UTC"), min_mag=4),
]
bad = 0
print("== 2) filters vs independent pandas counts")
for c in CASES:
    setting(window_hours=c["hours"], window_end=c.get("end"), min_mag=c.get("min_mag"), country=c.get("country"),
            sel_start=c["sel"][0] if c.get("sel") else None, sel_end=c["sel"][1] if c.get("sel") else None,
            mag_lo=c.get("mag_lo"), mag_hi=c.get("mag_hi"))
    kw = {k: c.get(k) for k in ("hours", "end", "min_mag", "country", "sel", "mag_lo", "mag_hi")}
    full = expect(**kw)
    summ = run("phenomenon-summary")[0]
    hourly = run("phenomenon-hourly")
    daily = run("phenomenon-daily")
    bycountry = run("phenomenon-by-country")
    bins = run("phenomenon-magnitude-bins")
    vs = run("phenomenon-vs-2025")[0]
    checks = {
        "summary.events": (summ["events"], len(full)),
        "summary.events_m4": (summ["events_m4"], int((full.magnitude >= 4).sum())),
        "summary.no_country": (summ["no_country"], int(full.country_id.isna().sum())),
        "hourly sum (all but sel)": (sum(r["events"] for r in hourly), len(expect(**{**kw, "skip": ("sel",)}))),
        "hourly rows": (len(hourly), c["hours"]),
        "by-country sum (all but country)": (sum(r["events"] for r in bycountry), len(expect(**{**kw, "skip": ("country",)}))),
        "bins sum (all but interval)": (sum(r["events"] for r in bins), int(expect(**{**kw, "mag_lo": None, "mag_hi": None}).magnitude.notna().sum()) if c.get("sel") is None or True else 0),
    }
    if c["hours"] >= 168:
        checks["daily sum (all but sel)"] = (sum(r["events"] for r in daily), len(expect(**{**kw, "skip": ("sel",)})))
        checks["daily rows"] = (len(daily), c["hours"] // 24)
    # vs-2025 recent = M>=4 events with every filter
    m4 = full[full.magnitude >= 4]
    checks["vs.recent_m4"] = (vs["recent_m4"], len(m4))
    base = ec[(ec.event_time >= "2025-01-01") & (ec.event_time < "2026-01-01") & (ec.magnitude >= 4)]
    if c.get("country"):
        base = base[base.country_id.isna()] if c["country"] == "__none__" else base[base.country_id == c["country"]]
    for lo, hi, mn in ((c.get("mag_lo"), c.get("mag_hi"), c.get("min_mag")),):
        if mn is not None: base = base[base.magnitude >= mn]
        if lo is not None: base = base[base.magnitude >= lo]
        if hi is not None: base = base[base.magnitude < hi]
    checks["vs.baseline_events"] = (vs["baseline_events"], len(base))
    label = {k: (str(v)[:16] if v is not None else None) for k, v in c.items() if v is not None}
    fails = [(k, a, b) for k, (a, b) in checks.items() if a != b]
    bad += len(fails)
    print(("OK   " if not fails else "FAIL ") + str(label) + ("" if not fails else f"  {fails}")
          + f"  | events={summ['events']} ratio={vs['ratio_display']}")
print("TOTAL mismatches:", bad)
