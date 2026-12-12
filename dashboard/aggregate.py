"""Pure aggregation for the delivery dashboard: a literal translation of dashboard/assets/delivery_aggregate.js.

Same keys, same list order and same values (None where JavaScript gives null); contract in
specs/021-streamlit-pages/contracts/aggregate.md. Standard library only. Keep it in step with the JS file:
tests/dashboard/test_aggregate.py compares both.
"""

import datetime as dt
import math
from decimal import ROUND_HALF_UP, Decimal

DAY = 86400
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MINUS = "−"
BAND_LABELS = ["< 70 km", "70–300 km", "> 300 km"]
_UTC = dt.timezone.utc


def _to_fixed(x, decimals):
    """Number.prototype.toFixed for a non-negative finite x: exact decimal value, ties go up."""
    q = Decimal(1).scaleb(-decimals)
    return format(Decimal(x).quantize(q, rounding=ROUND_HALF_UP), "f")


def _group_thousands(digits):
    out = []
    while len(digits) > 3:
        out.append(digits[-3:])
        digits = digits[:-3]
    out.append(digits)
    return ".".join(reversed(out))


def fmt(x, decimals=0):
    """Spanish number format: comma decimal, dot thousands, ND when missing."""
    if x is None or not math.isfinite(x):
        return "ND"
    s = _to_fixed(abs(x), decimals or 0)
    whole, _, frac = s.partition(".")
    neg = x < 0 and float(s) != 0
    return (MINUS if neg else "") + _group_thousands(whole) + ("," + frac if frac else "")


def signed(x, decimals=0):
    s = fmt(x, decimals)
    if s == "ND":
        return s
    if s[0] == MINUS:
        return s
    return s if float(_to_fixed(abs(x), decimals or 0)) == 0 else "+" + s


def _shift_year(sec):
    d = dt.datetime.fromtimestamp(sec, _UTC)
    day = d.day
    if d.month == 2 and day == 29:
        day = 28  # same clamp as pandas DateOffset(years=1)
    return dt.datetime(d.year - 1, d.month, day, d.hour, d.minute, d.second, tzinfo=_UTC).timestamp()


def _parse(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def period_bounds(payload, period_id):
    """Bounds [start, end) in Unix seconds of the chosen period and of its reference (one year earlier)."""
    p = None
    for item in payload["periods"]:
        if item["id"] == period_id:
            p = item
    if p is None:
        raise ValueError("Unknown period: " + str(period_id))
    start = _parse(p["start"])
    end = _parse(p["end"])
    return {"start": start, "end": end, "rstart": _shift_year(start), "rend": _shift_year(end)}


def _iso_day(sec):
    return dt.datetime.fromtimestamp(sec, _UTC).strftime("%Y-%m-%d")


def _iso_time(sec):
    return dt.datetime.fromtimestamp(sec, _UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _area_index(payload, area):
    if area == "all":
        return None
    if area == "sea":
        return -1
    for i, country in enumerate(payload["countries"]):
        if country[0] == area:
            return i
    return -2  # unknown country: matches nothing


def _select(payload, filters, start, end):
    """Indices of the events inside [start, end) that pass the magnitude and area filters."""
    ev = payload["events"]
    lo = filters["mag_lo"]
    hi = filters["mag_hi"]
    area = _area_index(payload, filters["area"])
    out = []
    for i, t in enumerate(ev["t"]):
        if t < start or t >= end:
            continue
        m = ev["m"][i]
        if m is None or m < 4:
            continue  # dashboard scope
        if m < lo:
            continue
        if hi < 9 and m >= hi:
            continue  # hi = 9.0 includes 9.0 and above
        if area is not None and ev["c"][i] != area:
            continue
        out.append(i)
    return out


def _daily_series(payload, idx, start, end):
    ev = payload["events"]
    n = math.floor((end - start) / DAY + 0.5)  # Math.round
    counts = [0] * n
    max_mag = [None] * n
    sea_count = [0] * n
    strong = [0] * n
    days = [_iso_day(start + k * DAY) for k in range(n)]
    for i in idx:
        d = math.floor((ev["t"][i] - start) / DAY)
        if d < 0 or d >= n:
            continue
        counts[d] += 1
        if max_mag[d] is None or ev["m"][i] > max_mag[d]:
            max_mag[d] = ev["m"][i]
        if ev["m"][i] >= 6:
            strong[d] += 1
        if ev["c"][i] == -1:
            sea_count[d] += 1
    run = 0
    strong_cum = []
    sea_pct = []
    for k in range(n):
        run += strong[k]
        strong_cum.append(run)
        sea_pct.append(sea_count[k] / counts[k] * 100 if counts[k] > 0 else None)
    return {"n": n, "days": days, "counts": counts, "maxMag": max_mag, "strongCum": strong_cum, "seaPct": sea_pct}


def _summary(payload, idx):
    ev = payload["events"]
    strong = sea = no_depth = 0
    top = None
    for i in idx:
        if ev["m"][i] >= 6:
            strong += 1
        if ev["c"][i] == -1:
            sea += 1
        if top is None or ev["m"][i] > top:
            top = ev["m"][i]
        if ev["d"][i] is None:
            no_depth += 1
    return {
        "events": len(idx),
        "strong": strong,
        "max_magnitude": top,
        "sea": sea,
        "sea_pct": sea / len(idx) * 100 if len(idx) > 0 else None,
        "no_depth": no_depth,
    }


def _change(kind, cur, prev):
    if cur is None or prev is None:
        return None
    if kind == "pct":
        return None if prev == 0 else (cur - prev) / prev * 100
    return cur - prev


def _display(kind, kpi, value):
    if value is None:
        return "ND"
    if kind == "pct":
        return signed(value, 1) + " %"
    if kind == "pp":
        return signed(value, 1) + " pp"
    return signed(value, 1 if kpi == "max_magnitude" else 0)


def _depth_band(d):
    if d < 70:
        return 0
    if d <= 300:
        return 1
    return 2


def _bin_label(b):
    return fmt(b, 1) + "–" + fmt(b + 0.5, 1)


def aggregate(payload, filters):
    """aggregate(payload, filters) -> dict; same shape as the JavaScript aggregate()."""
    ev = payload["events"]
    pb = period_bounds(payload, filters["period"])
    cur = _select(payload, filters, pb["start"], pb["end"])
    prev = _select(payload, filters, pb["rstart"], pb["rend"])
    sc = _summary(payload, cur)
    sp = _summary(payload, prev)

    # kpis
    kpis = {"kpi": [], "current": [], "previous": [], "change": [], "change_kind": [], "change_display": []}
    for name, kind in [("events", "pct"), ("strong", "abs"), ("max_magnitude", "abs"), ("sea_pct", "pp")]:
        ch = _change(kind, sc[name], sp[name])
        kpis["kpi"].append(name)
        kpis["current"].append(sc[name])
        kpis["previous"].append(sp[name])
        kpis["change"].append(ch)
        kpis["change_kind"].append(kind)
        kpis["change_display"].append(_display(kind, name, ch))

    # daily (aligned by position; the shorter period is padded with None)
    dc = _daily_series(payload, cur, pb["start"], pb["end"])
    dp = _daily_series(payload, prev, pb["rstart"], pb["rend"])
    size = max(dc["n"], dp["n"])

    def pad(a, n, k):
        return a[k] if k < n else None

    daily = {key: [] for key in (
        "position", "day_current", "events_current", "max_mag_current", "strong_cum_current", "sea_pct_current",
        "day_previous", "events_previous", "max_mag_previous", "strong_cum_previous", "sea_pct_previous")}
    for k in range(size):
        daily["position"].append(k + 1)
        daily["day_current"].append(pad(dc["days"], dc["n"], k))
        daily["events_current"].append(pad(dc["counts"], dc["n"], k))
        daily["max_mag_current"].append(pad(dc["maxMag"], dc["n"], k))
        daily["strong_cum_current"].append(pad(dc["strongCum"], dc["n"], k))
        daily["sea_pct_current"].append(pad(dc["seaPct"], dc["n"], k))
        daily["day_previous"].append(pad(dp["days"], dp["n"], k))
        daily["events_previous"].append(pad(dp["counts"], dp["n"], k))
        daily["max_mag_previous"].append(pad(dp["maxMag"], dp["n"], k))
        daily["strong_cum_previous"].append(pad(dp["strongCum"], dp["n"], k))
        daily["sea_pct_previous"].append(pad(dp["seaPct"], dp["n"], k))

    # map_points (current period only, payload order)
    points = {key: [] for key in (
        "longitude", "latitude", "magnitude", "depth_km", "place", "event_time", "is_strong")}
    for i in cur:
        points["longitude"].append(ev["lon"][i])
        points["latitude"].append(ev["lat"][i])
        points["magnitude"].append(ev["m"][i])
        points["depth_km"].append(ev["d"][i])
        points["place"].append(ev["p"][i] or "")
        points["event_time"].append(_iso_time(ev["t"][i]))
        points["is_strong"].append(ev["m"][i] >= 6)

    # countries: non-sea, current > 0, sorted by current desc then country_id ASCII asc, top 8
    cc, cp = {}, {}
    for x in cur:
        if ev["c"][x] >= 0:
            cc[ev["c"][x]] = cc.get(ev["c"][x], 0) + 1
    for x in prev:
        if ev["c"][x] >= 0:
            cp[ev["c"][x]] = cp.get(ev["c"][x], 0) + 1
    rows = []
    for key, count in cc.items():
        c = payload["countries"][key]
        rows.append({"id": c[0], "label": c[1], "cur": count, "prev": cp.get(key, 0)})
    rows.sort(key=lambda r: (-r["cur"], r["id"]))
    rows = rows[:8]
    countries = {
        "country_id": [r["id"] for r in rows],
        "country_label": [r["label"] for r in rows],
        "events_current": [r["cur"] for r in rows],
        "events_previous": [r["prev"] for r in rows],
        "rank": [n + 1 for n in range(len(rows))],
    }

    # magnitude_hist: bins mag_lo, mag_lo+0.5, ... while b < mag_hi and b <= 8.0; above 8.5 falls in the 8.0 bin
    def bin_of(m):
        return min(math.floor(m * 2) / 2, 8)

    bins_c, bins_p = {}, {}
    for x in cur:
        b = bin_of(ev["m"][x])
        bins_c[b] = bins_c.get(b, 0) + 1
    for x in prev:
        b = bin_of(ev["m"][x])
        bins_p[b] = bins_p.get(b, 0) + 1
    hist = {"mag_bin": [], "label": [], "events_current": [], "events_previous": []}
    b = filters["mag_lo"]
    while b < filters["mag_hi"] and b <= 8.0:
        hist["mag_bin"].append(b)
        hist["label"].append(_bin_label(b))
        hist["events_current"].append(bins_c.get(b, 0))
        hist["events_previous"].append(bins_p.get(b, 0))
        b += 0.5

    # depth_bands (events without depth are not counted; see missing)
    bands_c, bands_p = [0, 0, 0], [0, 0, 0]
    for x in cur:
        if ev["d"][x] is not None:
            bands_c[_depth_band(ev["d"][x])] += 1
    for x in prev:
        if ev["d"][x] is not None:
            bands_p[_depth_band(ev["d"][x])] += 1
    depth = {"depth_band": list(BAND_LABELS), "events_current": bands_c, "events_previous": bands_p}

    return {
        "kpis": kpis,
        "daily": daily,
        "map_points": points,
        "countries": countries,
        "sea": {"sea_current": sc["sea"], "sea_previous": sp["sea"]},
        "magnitude_hist": hist,
        "depth_bands": depth,
        "missing": {
            "no_depth_current": sc["no_depth"],
            "no_depth_previous": sp["no_depth"],
            "out_of_scope": payload.get("out_of_scope") or 0,
        },
        "meta": {
            "start": _iso_time(pb["start"]),
            "end": _iso_time(pb["end"]),
            "ref_start": _iso_time(pb["rstart"]),
            "ref_end": _iso_time(pb["rend"]),
            "days_current": dc["n"],
            "days_previous": dp["n"],
        },
    }
