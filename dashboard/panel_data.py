"""Data of the pages "Calidad del dato" and "Tubería" of the panel (spec 021, T009).

No Streamlit here: plain functions that take the frames loaded by load_frames() (one pandas DataFrame
per query of db/queries/panel.sql, days as datetime.date) and return dicts or DataFrames the pages
only have to draw. Every figure is a sum over the days of the chosen period, so it can be recounted
from the CSV of the snapshot filtered by date.

References (research R5): catalogue metrics (10 km, magnitude types) are compared with the same dates
of the previous year ("año anterior"); live-feed metrics, quarantine and pipeline figures with the
previous period of the same kind ("periodo anterior": the previous month, or the previous year for a
year). Change is None (ND) when the reference has nothing to compare with.
"""

import datetime as dt
import math

from dashboard import delivery, queries as queries_module

WEEKLY_AFTER_DAYS = 62  # periods longer than this draw weekly sparklines
STALE_AFTER_DAYS = 7
YEAR_AGO, PREVIOUS = "año anterior", "periodo anterior"

PANEL_QUERIES = ("panel-quality-daily", "panel-mag-types-daily", "panel-quarantine-daily", "panel-profile",
                 "panel-profile-totals", "panel-extractions-daily", "panel-ingestion-daily",
                 "panel-pipeline-totals", "source-depth-10km-by-magnitude")

# Fixed decisions per field of the profile (contracts/panel-ui.md).
DECISIONS = {
    "event_id": "Última versión",
    "event_time": "Fecha UTC; día y mes",
    "magnitude": "Se conservan; sin magnitud = ND",
    "mag_type": "Se muestran tal cual",
    "depth_km": "Se conservan y se marcan; 3 bandas",
    "latitude": "Para el mapa",
    "longitude": "Para el mapa",
    "country_id": "En el mar (sin país)",
}
DISTINCT_FIELDS = ("event_id", "mag_type", "country_id")  # range shown as "N distintos"

# Texts of the pipeline boxes that need no figure (R6).
NO_REQUESTS_TEXT = ("El registro de consultas empieza el {start}; este periodo no tiene consultas registradas")


# --- loading ---------------------------------------------------------------------------------------

def _day(value):
    return dt.date.fromisoformat(value[:10]) if isinstance(value, str) else value


def _instant(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value


def load_frames(eng, queries_dir):
    """Run the nine queries of the panel on the engine; returns {name: DataFrame} (day columns as dates)."""
    import pandas as pd  # noqa: PLC0415 - lazy, like delivery.pack

    sources = {}
    for name in ("panel.sql", "dashboard.sql"):
        sources.update(queries_module.load_queries(queries_dir / name))
    frames = {}
    with eng.connect() as conn:
        for name in PANEL_QUERIES:
            columns, rows = queries_module.run(conn, sources, name)
            frame = pd.DataFrame(rows, columns=columns)
            if "day" in frame:
                frame["day"] = [_day(d) for d in frame["day"]]
            frames[name] = frame
    return frames


def load_events(eng, queries_dir):
    """The payload of the phenomenon page: delivery-events through delivery.pack (research R3)."""
    import pandas as pd  # noqa: PLC0415

    sources = queries_module.load_queries(queries_dir / "delivery.sql")
    with eng.connect() as conn:
        columns, rows = queries_module.run(conn, sources, "delivery-events")
    events = pd.DataFrame(rows, columns=columns)
    events["event_time"] = pd.to_datetime(events["event_time"], format="ISO8601", utc=True)
    return delivery.pack(events, eng.reference_time, "snapshot")


# --- periods ---------------------------------------------------------------------------------------

def _years_ago(day):
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # 29 February
        return day.replace(year=day.year - 1, day=28)


def period_info(reference_time, period_id):
    """Dates of a period of delivery.periods() and of its two references; intervals are [start, end)."""
    found = [p for p in delivery.periods(reference_time) if p["id"] == period_id]
    if not found:
        raise ValueError(f"Periodo desconocido: {period_id}")
    item = found[0]
    start, end = _day(item["start"]), _day(item["end"])
    kind = item.get("kind", "month" if len(period_id) == 7 else "year")
    if kind == "recent":  # the same number of days just before
        previous = (start - (end - start), start)
    elif kind == "month":  # the month before
        previous = ((start - dt.timedelta(days=1)).replace(day=1), start)
    else:  # a year or the year to date: the whole year before
        previous = (dt.date(start.year - 1, 1, 1), dt.date(start.year, 1, 1))
    return {"id": period_id, "kind": kind, "label": item["label"], "ref_label": item.get("ref_label", item["label"]),
            "start": start, "end": end,
            "year_ago": (_years_ago(start), _years_ago(end)), "previous": previous,
            "weekly": (end - start).days > WEEKLY_AFTER_DAYS}


def _window(frame, bounds):
    start, end = bounds
    return frame[(frame["day"] >= start) & (frame["day"] < end)]


def _bins(frame, bounds, weekly, column):
    """Sums of a column per day (or per 7 days from the start), None where the period has no data at all."""
    start, end = bounds
    size = 7 if weekly else 1
    totals = [0.0] * math.ceil((end - start).days / size)
    for day, value in zip(frame["day"], frame[column]):
        if start <= day < end and value == value:
            totals[(day - start).days // size] += float(value)
    return totals


# --- one KPI ---------------------------------------------------------------------------------------

def _kpi(key, label, info, kind, frame, num, den=None, label_kind=None):
    """A KPI of a daily frame. den=None: count; den given: percentage num/den (change in pp)."""
    bounds = info["year_ago"] if kind == YEAR_AGO else info["previous"]
    weekly = info["weekly"]
    out = {"key": key, "label": label, "reference_kind": kind, "percent": den is not None,
           "reference_period": bounds, "step": "semana" if weekly else "día"}
    for side, window in (("current", (info["start"], info["end"])), ("reference", bounds)):
        part = _window(frame, window)
        n = float(part[num].sum())
        d = float(part[den].sum()) if den else None
        if den:
            out[side] = 100.0 * n / d if d else None
        else:
            out[side] = n
        spark_n = _bins(frame, window, weekly, num)
        if den:
            spark_d = _bins(frame, window, weekly, den)
            out[f"spark_{side}"] = [100.0 * a / b if b else None for a, b in zip(spark_n, spark_d)]
        else:
            out[f"spark_{side}"] = spark_n
    cur, ref = out["current"], out["reference"]
    if den:  # points
        out["change"] = cur - ref if cur is not None and ref is not None else None
        out["change_unit"] = "pp"
    else:  # relative, ND when the reference is 0
        out["change"] = 100.0 * (cur - ref) / ref if ref else None
        out["change_unit"] = "%"
    return out


def quality_kpis(frames, reference_time, period_id):
    """The four KPI of "Calidad del dato" (list of dicts, in page order).

    Keys: key, label, current, reference, reference_kind, reference_period (start, end), change (pp or %
    or None = ND), change_unit, percent, step ("día"/"semana"), spark_current, spark_reference.
    """
    info = period_info(reference_time, period_id)
    daily = frames["panel-quality-daily"]
    quarantine = frames["panel-quarantine-daily"]
    return [
        _kpi("depth10", "Profundidad = 10 km (M ≥ 4)", info, YEAR_AGO, daily, "depth10_m4", "events_m4"),
        _kpi("revised", "Eventos revisados (feed)", info, PREVIOUS, daily, "feed_revised", "feed_events"),
        _kpi("negative_depth", "Profundidad negativa (feed)", info, PREVIOUS, daily, "feed_negative_depth"),
        _kpi("quarantine", "En cuarentena", info, PREVIOUS, quarantine, "entries"),
    ]


# --- weekly 10 km line, magnitude types, profile -----------------------------------------------------

def depth10_weekly(frames, reference_time, period_id):
    """ISO weeks (Monday UTC) of the share of 10 km depths among M >= 4, for the year of the period and the one before.

    Returns {"year", "weeks": [1..], "current": [pct|None], "previous": [pct|None], "last_week", "last_value"}.
    """
    info = period_info(reference_time, period_id)
    year = info["start"].year
    sums = {}
    for day, n, d in zip(*(frames["panel-quality-daily"][c] for c in ("day", "depth10_m4", "events_m4"))):
        iso = day.isocalendar()
        acc = sums.setdefault((iso[0], iso[1]), [0, 0])
        acc[0] += n
        acc[1] += d
    weeks = list(range(1, 54))

    def line(y):
        return [100.0 * sums[(y, w)][0] / sums[(y, w)][1] if sums.get((y, w), (0, 0))[1] else None for w in weeks]

    current = line(year)
    seen = [w for w, v in zip(weeks, current) if v is not None]
    return {"year": year, "weeks": weeks, "current": current, "previous": line(year - 1),
            "last_week": seen[-1] if seen else None, "last_value": current[seen[-1] - 1] if seen else None}


def mag_types(frames, reference_time, period_id):
    """Share (%) of each magnitude type among M >= 4 events, period vs the same dates a year earlier.

    A list of dicts sorted by current share: mag_type, current, reference (None when that side has no
    events), current_events, reference_events.
    """
    info = period_info(reference_time, period_id)
    counts = {}
    for side, window in (("current", (info["start"], info["end"])), ("reference", info["year_ago"])):
        part = _window(frames["panel-mag-types-daily"], window)
        for kind, n in zip(part["mag_type"], part["events"]):
            counts.setdefault(kind, {"current": 0, "reference": 0})[side] += int(n)
    totals = {side: sum(c[side] for c in counts.values()) for side in ("current", "reference")}
    rows = [{"mag_type": kind,
             "current": 100.0 * c["current"] / totals["current"] if totals["current"] else None,
             "reference": 100.0 * c["reference"] / totals["reference"] if totals["reference"] else None,
             "current_events": c["current"], "reference_events": c["reference"]}
            for kind, c in counts.items()]
    return sorted(rows, key=lambda r: (-(r["current"] or 0), -(r["reference"] or 0), r["mag_type"]))


def profile(frames):
    """Rows of the quality profile with their fixed decision, plus the totals of the snapshot.

    Returns {"rows": [dict(field, data_type, total, missing, highlight, range_text, anomaly_count,
    anomaly_text, decision)], "totals": dict of panel-profile-totals}.
    """
    rows = []
    for r in frames["panel-profile"].to_dict("records"):
        field = r["field"]
        if field in DISTINCT_FIELDS:
            range_text = f"{int(r['distinct_values'])} distintos"
        elif not isinstance(r["min_text"], str):
            range_text = "—"
        else:
            cut = (lambda s: s[:10]) if field == "event_time" else (lambda s: s)
            range_text = f"{cut(r['min_text'])} – {cut(r['max_text'])}"
        count = int(r["anomaly_count"])
        label = (r["anomaly_label"] if isinstance(r["anomaly_label"], str) else "").split(" (")[0]
        rows.append({"field": field, "data_type": r["data_type"], "total": int(r["total"]),
                     "missing": int(r["missing"]), "highlight": int(r["missing"]) > 0,
                     "range_text": range_text, "anomaly_count": count,
                     "anomaly_text": f"{count} {label}" if count and label else "—",
                     "decision": DECISIONS.get(field, "")})
    totals = frames["panel-profile-totals"].to_dict("records")
    return {"rows": rows, "totals": totals[0] if totals else {}}


def depth10_by_magnitude(frames):
    """The three bands of source-depth-10km-by-magnitude as a list of dicts (band, events, pct_10km)."""
    return frames["source-depth-10km-by-magnitude"][["band", "events", "pct_10km"]].to_dict("records")


# --- pipeline --------------------------------------------------------------------------------------

def _extraction_figures(frame, bounds):
    part = _window(frame, bounds)
    requests = int(part["requests"].sum())
    return {"requests": requests, "succeeded": int(part["succeeded"].sum()), "failed": int(part["failed"].sum()),
            "retried": int(part["retried"].sum()), "no_duration": int(part["no_duration"].sum()),
            # Exact mean over the requests that recorded a duration (sum of durations / number of them).
            "mean_ms": _mean_ms(part["duration_ms_sum"].sum(), requests - int(part["no_duration"].sum()))}


def _mean_ms(total, n):
    return float(total) / n if n else None


def pipeline_kpis(frames, reference_time, period_id):
    """The four KPI of "Tubería" (same shape as quality_kpis, reference always "periodo anterior"), plus
    the flag of a period with no request records.

    Returns {"kpis": [requests, success_pct, mean_ms, retried], "no_duration": int, "has_requests": bool, "registry_start": date|None,
    "no_requests_text": str|None}.
    """
    info = period_info(reference_time, period_id)
    frame = frames["panel-extractions-daily"]
    cur = _extraction_figures(frame, (info["start"], info["end"]))
    ref = _extraction_figures(frame, info["previous"])

    def relative(a, b):
        return 100.0 * (a - b) / b if a is not None and b else None

    def pct(f):
        return 100.0 * f["succeeded"] / f["requests"] if f["requests"] else None

    def kpi(key, label, current, reference, change, unit, spark):
        return {"key": key, "label": label, "current": current, "reference": reference, "reference_kind": PREVIOUS,
                "reference_period": info["previous"], "change": change, "change_unit": unit,
                "percent": key == "success_pct", "step": "semana" if info["weekly"] else "día",
                "spark_current": spark(info["start"], info["end"]), "spark_reference": spark(*info["previous"])}

    def spark(column):
        return lambda a, b: _bins(frame, (a, b), info["weekly"], column)

    def mean_spark(a, b):
        sums = _bins(frame, (a, b), info["weekly"], "duration_ms_sum")
        timed = [r - n for r, n in zip(_bins(frame, (a, b), info["weekly"], "requests"),
                                       _bins(frame, (a, b), info["weekly"], "no_duration"))]
        return [s_ / t if t else None for s_, t in zip(sums, timed)]

    cur_pct, ref_pct = pct(cur), pct(ref)
    kpis = [
        kpi("requests", "Consultas a USGS", cur["requests"], ref["requests"], relative(cur["requests"], ref["requests"]),
            "%", spark("requests")),
        kpi("success_pct", "Correctas (%)", cur_pct, ref_pct,
            cur_pct - ref_pct if cur_pct is not None and ref_pct is not None else None, "pp", spark("succeeded")),
        kpi("mean_ms", "Duración media (ms)", cur["mean_ms"], ref["mean_ms"],
            relative(cur["mean_ms"], ref["mean_ms"]), "%", mean_spark),
        kpi("retried", "Con reintento", cur["retried"], ref["retried"], relative(cur["retried"], ref["retried"]),
            "%", spark("retried")),
    ]
    first = _instant(frames["panel-pipeline-totals"]["first_request"].iloc[0]) if len(frames["panel-pipeline-totals"]) else None
    start = first.date() if first is not None and first == first else None
    has_requests = cur["requests"] > 0
    text = None
    if not has_requests:
        text = NO_REQUESTS_TEXT.format(start=f"{start.day} {delivery.MONTHS_ES_SHORT[start.month - 1]} {start.year}") if start else \
            "No hay consultas registradas"
    return {"kpis": kpis, "has_requests": has_requests, "registry_start": start, "no_requests_text": text,
            "no_duration": cur["no_duration"]}


def requests_per_day(frames, reference_time, period_id):
    """Requests per day of the period, correct and failed, every day of the period (0 when none).

    A list of dicts (day, succeeded, failed).
    """
    info = period_info(reference_time, period_id)
    bounds = (info["start"], info["end"])
    frame = frames["panel-extractions-daily"]
    ok, bad = _bins(frame, bounds, False, "succeeded"), _bins(frame, bounds, False, "failed")
    return [{"day": info["start"] + dt.timedelta(days=i), "succeeded": int(o), "failed": int(f)}
            for i, (o, f) in enumerate(zip(ok, bad))]


def pipeline_totals(frames, reference_time, period_id):
    """Figures under the boxes of the diagram: those of the period and the snapshot totals.

    Keys: requests, events_ingested (first ingested in the period), quarantine (entries in the period),
    versions_total, events_total, quarantine_total, first_request, last_request.
    """
    info = period_info(reference_time, period_id)
    window = (info["start"], info["end"])
    totals = frames["panel-pipeline-totals"].to_dict("records")[0]
    return {"requests": _extraction_figures(frames["panel-extractions-daily"], window)["requests"],
            "events_ingested": int(_window(frames["panel-ingestion-daily"], window)["events"].sum()),
            "quarantine": int(_window(frames["panel-quarantine-daily"], window)["entries"].sum()),
            "versions_total": int(totals["versions"]), "events_total": int(totals["events"]),
            "quarantine_total": int(totals["quarantine"]),
            "first_request": totals["first_request"], "last_request": totals["last_request"]}


def freshness(reference_time, generated_at, now=None):
    """{"reference_time", "generated_at" (datetimes), "age_days" (whole days since generation), "stale" (> 7 days)}."""
    now = now or dt.datetime.now(dt.timezone.utc)
    generated = _instant(generated_at or reference_time)
    age = (now - generated).days
    return {"reference_time": _instant(reference_time), "generated_at": generated, "age_days": age,
            "stale": age > STALE_AFTER_DAYS}
