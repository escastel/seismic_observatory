"""Delivery dashboard component (spec 020, contracts/delivery-page.md).

pack() turns the prepared events into the columnar JSON payload (data model section 6); periods() and
default_filters() describe the filter state (section 4); render() builds the self-contained HTML
(inline plotly.js, CSS, JS, world outline and payload; nothing external); make_engine() gives the
SQLAlchemy engine for both modes (research R3).

No network access. SQLAlchemy and plotly are imported lazily, inside the functions that need them.
"""

import datetime as dt
import json
import os
import unicodedata
import uuid
from pathlib import Path

SCHEMA = 1
MAG_LO, MAG_HI = 4.0, 9.0
FIRST_YEAR = 2025
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
SEA_INDEX = -1
RECENT_ID, RECENT_DAYS = "last-30d", 30  # opening period of the panel and the notebook (spec 022)

MONTHS_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
             "octubre", "noviembre", "diciembre"]
MONTHS_ES_SHORT = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

READER_USER = "observatory_reader"


def _utc(value):
    """A timezone-aware UTC datetime from a datetime, ISO string or pandas Timestamp."""
    if isinstance(value, str):
        value = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if hasattr(value, "to_pydatetime"):
        value = value.to_pydatetime()
    if value.tzinfo is None:
        return value.replace(tzinfo=dt.timezone.utc)
    return value.astimezone(dt.timezone.utc)


def _month_start(year, month):
    return dt.datetime(year, month, 1, tzinfo=dt.timezone.utc)


def _next_month(year, month):
    return (year + 1, 1) if month == 12 else (year, month + 1)


def _previous_year_label(label):
    """The label with its first four-digit year minus one ("noviembre de 2026" -> "noviembre de 2025")."""
    for i in range(len(label) - 3):
        chunk = label[i:i + 4]
        if chunk.isdigit() and chunk.isascii():
            return label[:i] + str(int(chunk) - 1) + label[i + 4:]
    return label


def _item(period_id, kind, label, start, end, ref_label=None):
    return {"id": period_id, "kind": kind, "label": label,
            "ref_label": ref_label if ref_label is not None else _previous_year_label(label),
            "start": start.isoformat(), "end": end.isoformat()}


def periods(reference_time):
    """Selectable periods: the last RECENT_DAYS complete UTC days (first, the default), each complete UTC
    month since 2025-01, each complete year since 2025 and the current year to date (ending at the last
    complete UTC day). Intervals are [start, end); every item has id, kind, label, ref_label, start, end."""
    ref = _utc(reference_time)
    today = ref.replace(hour=0, minute=0, second=0, microsecond=0)
    last_day = today - dt.timedelta(days=1)
    recent_start = today - dt.timedelta(days=RECENT_DAYS)
    items = [_item(RECENT_ID, "recent",
                   f"Últimos {RECENT_DAYS} días (hasta el {last_day.day} {MONTHS_ES_SHORT[last_day.month - 1]})",
                   recent_start, today, ref_label=f"mismas fechas de {recent_start.year - 1}")]
    year, month = FIRST_YEAR, 1
    while _next_month(year, month) <= (ref.year, ref.month):
        ny, nm = _next_month(year, month)
        items.append(_item(f"{year:04d}-{month:02d}", "month", f"{MONTHS_ES[month - 1]} de {year}",
                           _month_start(year, month), _month_start(ny, nm)))
        year, month = ny, nm
    for y in range(FIRST_YEAR, ref.year):
        items.append(_item(str(y), "year", str(y), _month_start(y, 1), _month_start(y + 1, 1)))
    start = _month_start(ref.year, 1)
    if today > start:
        items.append(_item(f"{ref.year}-ytd", "ytd",
                           f"{ref.year} hasta el {last_day.day} {MONTHS_ES_SHORT[last_day.month - 1]}", start, today))
    return items


def default_filters(reference_time):
    """The filters on opening: the last RECENT_DAYS complete UTC days (spec 022; before, the last month)."""
    del reference_time  # the recent period always exists
    return {"period": RECENT_ID, "mag_lo": MAG_LO, "mag_hi": MAG_HI, "area": "all"}


def _sort_key(name):
    plain = unicodedata.normalize("NFD", name)
    return "".join(c for c in plain if unicodedata.category(c) != "Mn").casefold(), name


def _full(values):
    return [None if v != v else float(v) for v in values]


def _rounded(values, digits):
    return [None if v != v else round(float(v), digits) for v in values]


def pack(events, reference_time, origin):
    """The columnar payload (data model section 6) from the prepared events (a pandas DataFrame).

    Only events in scope (magnitude >= 4). No event_id and nothing the public snapshot does not carry.
    """
    import pandas as pd  # noqa: PLC0415 - lazy: render() and periods() do not need it

    df = events
    mask = df["magnitude"].notna() & (df["magnitude"] >= 4)
    if "in_scope" in df.columns:
        mask &= df["in_scope"].fillna(False).astype(bool)
    df = df[mask].sort_values("event_time", kind="stable")
    names = {}
    for cid, cname in zip(df["country_id"], df["country_name"]):
        if isinstance(cid, str) and cid:
            names.setdefault(cid, cname if isinstance(cname, str) and cname else cid)
    countries = sorted(([cid, name] for cid, name in names.items()), key=lambda c: _sort_key(c[1]))
    index = {cid: i for i, (cid, _) in enumerate(countries)}
    times = pd.to_datetime(df["event_time"], utc=True)
    seconds = [int(t.timestamp()) for t in times]
    return {
        "schema": SCHEMA,
        "reference_time": _utc(reference_time).isoformat(),
        "origin": origin,
        "default": default_filters(reference_time),
        "periods": periods(reference_time),
        "countries": countries,
        "events": {
            "t": seconds,
            # Magnitude and depth keep full precision: the page aggregates them and must give exactly the
            # notebook's numbers (a 5.96 rounded to 6.0 would become "strong"). Coordinates only draw.
            "m": _full(df["magnitude"]),
            "d": _full(df["depth_km"]),
            "lat": _rounded(df["latitude"], 2),
            "lon": _rounded(df["longitude"], 2),
            "c": [index.get(c, SEA_INDEX) if isinstance(c, str) else SEA_INDEX for c in df["country_id"]],
            "p": [p if isinstance(p, str) else "" for p in df["place"]],
        },
    }


def _read_asset(directory, name, default=""):
    path = Path(directory) / name
    return path.read_text(encoding="utf-8") if path.exists() else default


def _json_for_script(value):
    """JSON safe inside <script>: no '<', so no </script> or <!-- can be written by the data."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026") \
               .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def _script_text(code):
    return code.replace("</script", "<\\/script")


def render(payload, *, standalone, assets_dir=None, title="Terremotos del mundo"):
    """HTML of the dashboard: a fragment (notebook cell) or a complete document (standalone).

    Everything is inline, with a random uid per call so two outputs in one notebook do not collide.
    The data (place, country names) goes in as JSON text and is drawn as text by delivery.js.
    delivery.js mounts every `.dlv-root` that is not ready yet, reading the JSON blocks
    `dlv-data-<uid>` and `dlv-outline-<uid>` (uid in the root's data-uid).
    """
    from plotly.offline import get_plotlyjs  # noqa: PLC0415 - lazy

    directory = Path(assets_dir) if assets_dir is not None else ASSETS_DIR
    uid = uuid.uuid4().hex[:12]
    outline = _read_asset(directory, "world_outline.json", "null").strip() or "null"
    outline = outline.replace("<", "\\u003c")
    body = "\n".join([
        f"<style>{_read_asset(directory, 'delivery.css')}</style>",
        f'<div class="dlv-root" id="dlv-root-{uid}" data-uid="{uid}"></div>',
        f'<script type="application/json" id="dlv-data-{uid}">{_json_for_script(payload)}</script>',
        f'<script type="application/json" id="dlv-outline-{uid}">{outline}</script>',
        f"<script>{_script_text(get_plotlyjs())}</script>",
        f"<script>{_script_text(_read_asset(directory, 'delivery_aggregate.js'))}</script>",
        f"<script>{_script_text(_read_asset(directory, 'delivery.js'))}</script>",
    ])
    if not standalone:
        return body
    return ('<!DOCTYPE html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{_escape(title)}</title>\n</head>\n<body>\n{body}\n</body>\n</html>\n")


def _escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _base_engine(read_only):
    from sqlalchemy import create_engine  # noqa: PLC0415 - lazy
    from sqlalchemy.engine import URL  # noqa: PLC0415

    missing = [n for n in ("DB_HOST", "POSTGRES_DB", "DB_READER_PASSWORD") if not os.environ.get(n)]
    if missing:
        raise RuntimeError("Faltan variables de entorno para conectar con la base: " + ", ".join(missing))
    url = URL.create("postgresql+psycopg", username=READER_USER, password=os.environ["DB_READER_PASSWORD"],
                     host=os.environ["DB_HOST"], port=int(os.environ.get("DB_PORT", "5432")),
                     database=os.environ["POSTGRES_DB"])
    connect_args = {"connect_timeout": 10}
    if read_only:
        connect_args["options"] = "-c default_transaction_read_only=on"
    return create_engine(url, connect_args=connect_args)


def make_engine(mode, snapshot_engine=None):
    """SQLAlchemy engine for 'base' (the observatory database, read-only) or 'snapshot' (the embedded
    engine of spec 018, which already hands out read-only connections). The URL is never printed."""
    if mode == "base":
        return _base_engine(read_only=True)
    if mode == "snapshot":
        if snapshot_engine is None:
            raise ValueError("El modo snapshot necesita el motor de la instantánea")
        from sqlalchemy import create_engine  # noqa: PLC0415

        return create_engine("postgresql+psycopg://", creator=snapshot_engine.connect)
    raise ValueError(f"Modo desconocido: {mode!r} (se esperaba 'base' o 'snapshot')")


def make_write_probe_engine():
    """Like make_engine('base') but WITHOUT the read-only option: it proves that the role itself has no
    write privilege (a DELETE must fail with InsufficientPrivilege, not with read-only transaction)."""
    return _base_engine(read_only=False)
